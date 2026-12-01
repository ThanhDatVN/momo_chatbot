"""S4 acceptance on disposable databases/ports; no user data migrations."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
OUT=ROOT/'evaluation/results/sales-workflow'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    OUT.mkdir(parents=True,exist_ok=True)
    regression=OUT/'s4-dom-regression';regression.mkdir(exist_ok=True)
    baseline=ROOT/'tmp/s4-protected-before.json'
    if baseline.exists():initial=json.loads(baseline.read_text(encoding='utf-8'))
    else:
        paths=[p for p in (ROOT/'.runtime').glob('*') if p.is_file() and not p.name.startswith('sales-s4') and (p.suffix in {'.json','.sqlite3'} or p.name.endswith(('-wal','-shm')))]
        paths += [p for folder in ('app/engine','app/verification','app/extraction','data/sales/starter-v1','data/review') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        paths += [ROOT/p for p in ('app/schemas.py','evaluation/sales-workflow/review-packet.json')]
        initial={p.relative_to(ROOT).as_posix():sha(p) for p in paths if p.exists()}
    before={p:sha(ROOT/p) for p in initial}
    commands=[]
    with tempfile.TemporaryDirectory() as temp:
        names=('PROMOTION_DB','PROMOTION_PROVIDER','PROMOTION_OLLAMA_MODEL');old={k:os.environ.get(k) for k in names}
        os.environ.update(PROMOTION_DB=str(Path(temp)/'bootstrap.sqlite3'),PROMOTION_PROVIDER='ollama');os.environ.pop('PROMOTION_OLLAMA_MODEL',None)
        try:
            from check_milestones import run_suite
            from local_server import local_server
            suites=[run_suite('tests'),run_suite('data_tools')]
            print(json.dumps({'completed':'Python/data suites','counts':[s['test_methods'] for s in suites],'passed':[s['passed'] for s in suites]}),flush=True)
            syntax=[]
            for script in ('app/static/sales-care.js','app/static/sales-consult.js','tests/care_dom.cjs'):
                p=subprocess.run(['node','--check',script],cwd=ROOT,capture_output=True,text=True)
                syntax.append({'file':script,'passed':p.returncode==0,'stderr':p.stderr})
            from sales_s4_restart import check
            try:restart=check(temp,OUT)
            except Exception as exc:restart={'passed':False,'error':type(exc).__name__+': '+str(exc)}
            from sales_s3_restart import check as quote_restart
            try:previous_restart=quote_restart(temp,regression)
            except Exception as exc:previous_restart={'passed':False,'error':type(exc).__name__+': '+str(exc)}
            with local_server() as url:
                for script in ('tests/care_dom.cjs','tests/quotes_dom.cjs','tests/consultation_dom.cjs',
                               'tests/sales_import_dom.cjs','tests/sales_dom.cjs','tests/scenarios_dom.cjs'):
                    env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(OUT if 'care_' in script else regression))
                    p=subprocess.run(['node',script],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=90)
                    commands.append({'command':'node '+script,'passed':p.returncode==0,'stdout':p.stdout,'stderr':p.stderr})
            for path in ('evaluation/results/m6/fixed-before-restart.json','evaluation/results/workspace-v2/fixed-before.json'):
                p=subprocess.run([sys.executable,'scripts/replay_bundle.py',path],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
                commands.append({'command':'python scripts/replay_bundle.py '+path,'passed':p.returncode==0,'stdout':p.stdout,'stderr':p.stderr})
            from app.sales.workflow import Workflow
            (ROOT/'schemas/sales-workflow-0.2.schema.json').write_text(json.dumps(Workflow.model_json_schema(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        finally:
            for k,v in old.items():
                if v is None:os.environ.pop(k,None)
                else:os.environ[k]=v
    after={p:sha(ROOT/p) for p in initial}
    previous={name:json.loads((OUT/(name+'-checks.json')).read_text(encoding='utf-8'))['passed'] for name in ('s1','s2','s3')}
    result={'milestone':'4/S4','checked_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),
        'passed':all(r['passed'] for r in suites+syntax+commands+[restart,previous_restart]) and initial==before==after and all(previous.values()),
        'mandatory_scope':'F09 care, authorized order/policy/events, handoff, lifecycle, repeat/reload/restart',
        'implemented_extras':['Manual internal case tasks with owner and explicit due; no F10 extraction',
            'Case-scoped gap observations/dedupe and proposed/reviewed/published workspace notes; no automatic retrieval/policy updates'],
        'f10_extraction_implemented':False,'suites':suites,'syntax':syntax,'commands':commands,'http_restart':restart,
        's3_http_restart_regression':previous_restart,'previous_milestone_evidence':previous,
        'protected_initial':initial,'protected_before':before,'protected_after':after,'protected_unchanged':initial==before==after,
        'real_model_calls':0,'actual_api_charge_microusd':0,'human_review':'pending','holdout':False,
        'limitations':['Synthetic technical checks only; real shop/provider/reviewer/model/public host gates remain open',
            'Workspace bearer authorizes a seller desk; actor/owner names are labels, not separate staff identity or RBAC',
            'No carrier/payment connector, refund/return authorization or outbound sending',
            'Browser visual QA tracked separately; DOM is not a visual substitute',
            'Historical interval policy is evidence from stored versions; undated/missing historical terms escalate'],
        'observed_and_fixed':['UI initially cleared customer-source selection; fixed and DOM regression passed',
            'Repeated successful UI mutations now retain the original key; lost-response retries reconcile before changing payload',
            'Restart comparison initially included live policy evaluation timestamps; now compares all stored data and packet semantic context excluding only those read-time clocks'],
        'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for folder in ('app','tests','scripts') for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}}
    (OUT/'s4-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':result['passed'],'python_data_counts':[s['test_methods'] for s in suites],
        'commands':[{k:v for k,v in c.items() if k in {'command','passed'}} for c in commands],
        'restart':restart['passed'],'s3_restart_regression':previous_restart['passed'],'protected_unchanged':initial==before==after},indent=2))
    for item in suites+commands:
        if not item['passed']:print(item.get('log',item.get('stderr','')))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
