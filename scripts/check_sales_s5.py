"""S5 acceptance; disposable HTTP/DB, separate evidence, preserved prior work."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
OUT=ROOT/'evaluation/results/sales-workflow'
REG=OUT/'s5-regression'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    args=argparse.ArgumentParser();args.add_argument('--reuse-base',action='store_true');args=args.parse_args()
    REG.mkdir(parents=True,exist_ok=True)
    protected_path=ROOT/'tmp/s5-protected-before.json'
    if protected_path.exists():protected=json.loads(protected_path.read_text(encoding='utf-8'))
    else:
        paths=[p for p in (ROOT/'.runtime').glob('*') if p.is_file() and not p.name.startswith('sales-s5') and
            (p.suffix in {'.json','.sqlite3'} or p.name.endswith(('-wal','-shm')))]
        paths += [p for folder in ('app/engine','app/verification','app/extraction','data/sales','data/review') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        paths += [ROOT/'app/schemas.py',ROOT/'evaluation/sales-workflow/review-packet.json']
        protected={p.relative_to(ROOT).as_posix():sha(p) for p in paths if p.exists()}
    commands=[]
    def run(command,env=None):
        p=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=180)
        result={'command':' '.join(command),'passed':p.returncode==0,'stdout':p.stdout,'stderr':p.stderr}
        commands.append(result);print(json.dumps({'command':result['command'],'passed':result['passed']}),flush=True)
        if p.returncode:print(p.stderr[-2200:],flush=True)
        return p
    if not args.reuse_base:run([sys.executable,'scripts/check_sales.py','--output-dir',str(REG)])
    baseline=json.loads((REG/'sales-checks.json').read_text(encoding='utf-8'))
    unit_sources_match=all(sha(ROOT/path)==value for path,value in baseline['source_sha256'].items()
        if path.endswith('.py') and path.startswith(('app/','tests/','data_tools/')))
    if not unit_sources_match:raise RuntimeError('Python source changed since check_sales; rerun without --reuse-base')
    for file in ('app/static/sales-consult.js','app/static/sales-care.js','tests/journey_dom.cjs'):
        run(['node','--check',file])
    with tempfile.TemporaryDirectory() as temp:
        os.environ['PROMOTION_DB']=str(Path(temp)/'bootstrap.sqlite3')
        from local_server import local_server
        with local_server() as url:
            env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(REG))
            for name in ('journey','care','quotes','consultation','sales_import','scenarios'):
                run(['node','tests/'+name+'_dom.cjs'],env)
            import httpx
            with httpx.Client(trust_env=False) as client:
                assets={f:client.get(url+'/assets/'+f).content==(ROOT/'app/static'/f).read_bytes() for f in
                    ('sales-consult.js','sales-consult.css','sales-care.js','sales-care.css','sales-experience.css')}
                routes={route:client.get(url+route).status_code==200 for route in ('/','/sales-consult','/sales-care')}
        from sales_s4_restart import check as care_restart
        from sales_s3_restart import check as quote_restart
        restart={}
        for name,check in (('care',care_restart),('quotes',quote_restart)):
            try:restart[name]=check(temp,REG)
            except Exception as exc:restart[name]={'passed':False,'error':str(exc)}
        for file in ('evaluation/results/m6/fixed-before-restart.json','evaluation/results/workspace-v2/fixed-before.json'):
            run([sys.executable,'scripts/replay_bundle.py',file])
    # Preserve old schema contract defaults; export the additive S5 schema explicitly.
    from app.sales.workflow import Workflow
    (ROOT/'schemas/sales-workflow-0.2.schema.json').write_text(json.dumps(Workflow.model_json_schema(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    after={p:sha(ROOT/p) for p in protected}
    dom_files=('sales-dom-checks.json','sales-import-dom.json','s2-consultation-dom.json','s3-quotes-dom.json','s4-care-dom.json','scenarios-dom.json','s5-journey-dom.json')
    dom={f:json.loads((REG/f).read_text(encoding='utf-8')) for f in dom_files if (REG/f).exists()}
    result={'milestone':'5/S5','status':'TECHNICAL_DONE_REVIEW_BROWSER_PENDING',
        'checked_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),
        'passed':baseline['passed'] and all(c['passed'] for c in commands) and all(assets.values()) and all(routes.values()) and
            all(r['passed'] for r in restart.values()) and protected==after and len(dom)==7,
        'base_command':'python scripts/check_sales.py --output-dir evaluation/results/sales-workflow/s5-regression',
        'suites':[{k:s[k] for k in ('command','passed','test_methods')} for s in baseline['suites']],
        'unit_sources_match_base_evidence':unit_sources_match,
        'commands':commands,'dom':dom,'dom_scenario_count':sum(len(d['scenarios']) for d in dom.values()),
        'http_assets_match_source':assets,'http_routes':routes,'restart':restart,
        'protected_before':protected,'protected_after':after,'protected_unchanged':protected==after,
        'real_model_calls':0,'actual_api_charge_microusd':0,'human_review':'pending','holdout':False,
        'browser_visual_qa':'NOT_VERIFIED: browser access host unavailable',
        'observed_and_fixed':['Import digest compatibility with S1-S4 additive empty fields',
            'Primary action refresh after quote review and initial care restore',
            'Customer selection fallback when returning from an extended scenario to the starter',
            'Selected basket restore before first quote; quote diff restore after reload',
            'First-message retry with edited input reconciles old commit and preserves new text',
            'Vietnamese text encoding checked after local shell edits'],
        'limits':['Synthetic local technical evidence; no reviewer/model/holdout/public hosting approval',
            'DOM focus/status and CSS checks do not prove rendered layout, 200% zoom, screen reader or keyboard behavior in a real browser',
            'F10 extraction, shop voice and merchandise preference remain deferred; facts/policy/hard constraints unchanged',
            'No outbound send, stock reservation, payment, refund or carrier connector; actor names remain seller-desk labels'],
        'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for folder in ('app','tests','scripts') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts}}
    (OUT/'s5-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('passed','suites','dom_scenario_count','protected_unchanged','browser_visual_qa')},indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
