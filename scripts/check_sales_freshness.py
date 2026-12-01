"""Freshness fix acceptance, isolated DB/ports and new evidence directory only."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
OUT = ROOT / 'evaluation/results/sales-freshness'
VERSION = 'sales-0.3.0-conversation-freshness.1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    protected_file = OUT / 'protected-before.json'
    if not protected_file.exists():
        folders = ['app/engine', 'app/extraction', 'app/verification', 'data/sales', 'data/review',
                   'evaluation/results/sales-workflow', 'evaluation/results/sales-s6',
                   'evaluation/results/sales-s7', 'output/sales-s7', 'output/sales-s6-candidate']
        paths = [p for folder in folders for p in (ROOT / folder).rglob('*')
                 if p.is_file() and '__pycache__' not in p.parts]
        paths += [p for p in (ROOT / '.runtime').glob('*') if p.is_file() and
                  (p.suffix in {'.json', '.sqlite3'} or p.name.endswith(('-wal', '-shm')))]
        paths += [ROOT / 'app/schemas.py', ROOT / 'evaluation/sales-workflow/review-packet.json']
        protected_file.write_text(json.dumps({p.relative_to(ROOT).as_posix(): sha(p) for p in paths}, indent=2) + '\n', encoding='utf-8')
    protected = json.loads(protected_file.read_text(encoding='utf-8'))
    commands = []
    def run(name, command, env=None):
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding='utf-8', timeout=240)
        (OUT / (name + '.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
        commands.append({'name': name, 'command': ' '.join(command), 'passed': result.returncode == 0,
                         'log': name + '.log'})
        print(json.dumps(commands[-1]), flush=True)
        if result.returncode: print((result.stdout + result.stderr)[-1800:], flush=True)
        return result.returncode == 0

    # Isolate import-time app creation as well as all test stores and HTTP processes.
    with tempfile.TemporaryDirectory() as temp:
        previous = os.environ.get('PROMOTION_DB')
        os.environ['PROMOTION_DB'] = str(Path(temp) / 'bootstrap.sqlite3')
        try:
            run('base', [sys.executable, 'scripts/check_sales.py', '--output-dir', str(OUT / 'regression')])
            for file in ('app/static/sales-consult.js', 'tests/freshness_dom.cjs'):
                run(Path(file).stem + '-syntax', ['node', '--check', file])
            from scripts.local_server import local_server
            db = Path(temp) / 'http.sqlite3'
            with local_server(db) as url:
                env = os.environ.copy()
                env.update(PROMOTION_TEST_URL=url, PROMOTION_UI_ARTIFACT_DIR=str(OUT / 'dom'),
                           FRESHNESS_TEST_DB=str(db), FRESHNESS_PYTHON=sys.executable)
                for name in ('freshness', 'journey', 'care', 'quotes', 'consultation', 'sales_import', 'scenarios'):
                    run(name + '-dom', ['node', 'tests/' + name + '_dom.cjs'], env)
                import httpx
                with httpx.Client(trust_env=False) as client:
                    asset_matches = client.get(url + '/assets/sales-consult.js').content == (ROOT / 'app/static/sales-consult.js').read_bytes()
            # Existing durable receipt/recovery regressions with the patched code.
            from scripts.sales_s3_restart import check as quote_restart
            from scripts.sales_s4_restart import check as care_restart
            restarts = {'quotes': quote_restart(temp, OUT), 'care': care_restart(temp, OUT)}
            for name, file in [('promotion-replay-1', 'evaluation/results/m6/fixed-before-restart.json'),
                               ('promotion-replay-2', 'evaluation/results/workspace-v2/fixed-before.json')]:
                run(name, [sys.executable, 'scripts/replay_bundle.py', file])
        finally:
            if previous is None: os.environ.pop('PROMOTION_DB', None)
            else: os.environ['PROMOTION_DB'] = previous

    environment = {'env_present': {k: bool(os.getenv(k)) for k in ('OPENAI_API_KEY', 'PROMOTION_OPENAI_MODEL',
                   'PROMOTION_INPUT_USD_PER_MILLION', 'PROMOTION_OUTPUT_USD_PER_MILLION', 'PROMOTION_PUBLIC_URL')},
                   'real_model_calls_this_session': 0, 'public_url': None}
    canonical = ROOT / '.runtime/promotion.sqlite3'
    if canonical.exists():
        with sqlite3.connect(canonical.resolve().as_uri() + '?mode=ro', uri=True) as connection:
            spent, calls = connection.execute('SELECT COALESCE(SUM(charge_microusd),0),COUNT(*) FROM calls').fetchone()
            environment['canonical_ledger_read_only'] = {'charged_or_reserved_microusd': spent, 'calls': calls, 'cap_microusd': 5000000}
    (OUT / 'environment.json').write_text(json.dumps(environment, indent=2) + '\n', encoding='utf-8')
    base = json.loads((OUT / 'regression/sales-checks.json').read_text(encoding='utf-8'))
    dom = {p.name: json.loads(p.read_text(encoding='utf-8')) for p in (OUT / 'dom').glob('*-dom.json')}
    after = {name: sha(ROOT / name) for name in protected}
    # The base runner's 21 legacy UI checks are separate from the seven suites above.
    count = len(base['sales_dom']['scenarios']) + sum(len(r['scenarios']) for r in dom.values())
    report = {'version': VERSION, 'checked_at': datetime.now(timezone(timedelta(hours=7))).isoformat(),
        'passed': base['passed'] and all(c['passed'] for c in commands) and all(r['passed'] for r in restarts.values())
                  and asset_matches and protected == after and len(dom) == 7,
        'commands': commands, 'python_test_counts': [s['test_methods'] for s in base['suites']],
        'dom_scenario_count': count, 'dom': dom, 'restart': restarts, 'http_asset_matches_source': asset_matches,
        'protected_files': len(protected), 'protected_unchanged': protected == after,
        'protected_after': after, 'environment': environment,
        'real_model_calls': 0, 'actual_api_charge_microusd': 0,
        'browser': {'status': 'NOT_VERIFIED', 'attempts': ['cua.getState inventory', 'isolated iab about:blank'],
                    'result': 'browser access host unavailable', 'screenshots': 0},
        'coverage_counts_unchanged': {'technical_full': 30, 'partial': 2, 'F10_not_implemented': 4, 'reviewed': 0},
        'limits': ['Synthetic local HTTP/DOM and unit acceptance, no visual browser or human session',
                   'In-flight model is a controlled coroutine/test double; no real provider call',
                   'No schema migration, no restart/reset of existing user servers or data',
                   'S6/S7 archives remain historical; rebuild and verify a new package before release'],
        'source_sha256': {p.relative_to(ROOT).as_posix(): sha(p) for folder in ('app', 'tests', 'scripts')
                          for p in (ROOT / folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts}}
    (OUT / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('version', 'passed', 'python_test_counts', 'dom_scenario_count',
                                           'protected_files', 'protected_unchanged')}, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
