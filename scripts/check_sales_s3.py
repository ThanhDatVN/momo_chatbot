"""S3 acceptance on temporary DBs/ports; preserve user and prior demo servers."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime,timezone,timedelta

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from check_milestones import run_suite
from local_server import local_server

OUT=ROOT/'evaluation/results/sales-workflow'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def oracle_cases(temp):
    # Imported only after PROMOTION_DB is redirected away from user storage.
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.storage.sqlite import SQLiteStore
    from app.sales.quote_math import calculate
    from app.schemas import parse_timestamp
    from tests.quote_fixtures import cases,setup_case,projection
    from data_tools.validate_sales_starter import decimal_expected
    app=create_app(store=SQLiteStore(Path(temp)/'oracle.sqlite3'),provider=None);rows=[]
    with TestClient(app) as client:
        for case in cases():
            # Expected is computed from inputs by independent Decimal before runtime.
            expected=decimal_expected(case)
            service=app.state.quotes;service.clock=lambda c=case:parse_timestamp(c['at'])
            service.deadline=lambda _,c=case:parse_timestamp(c['expires_at'])
            wid,cid,token,body=setup_case(service.store,case)
            math=calculate(case['lines'],shipping_vnd=case['shipping_fee_vnd'],promotion=case['promotion'],
                context={k:v for k,v in case['context'].items() if k!='currency'},tax_included=True,other_charges_vnd=0,
                budget_vnd=case['budget_vnd'],at=case['at'],expires_at=case['expires_at'])
            r=client.post(f'/api/sales/{wid}/consult/{cid}/quotes',headers={'Authorization':'Bearer '+token},json=body)
            actual=projection(r.json()['quote']) if r.status_code==200 else None
            rows.append({'case_id':case['id'],'input_sha256':hashlib.sha256(json.dumps(case,sort_keys=True).encode()).hexdigest(),
                'expected_decimal':expected,'service_actual':projection(math),'api_actual':actual,'http_status':r.status_code,
                'passed':expected==projection(math)==actual})
    report={'passed':len(rows)==18 and all(r['passed'] for r in rows),'expected_method':'Independent Decimal validator, no runtime or engine calls; computed before output',
        'case_count':len(rows),'cases':rows,'human_review':'pending','holdout':False}
    (OUT/'s3-quote-cases.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return {'passed':report['passed'],'case_count':len(rows),'evidence':'evaluation/results/sales-workflow/s3-quote-cases.json'}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'s3-dom-regression').mkdir(exist_ok=True)
    protected=[ROOT/p for p in ('.runtime/promotion.sqlite3','.runtime/promotion.sqlite3-wal','.runtime/local-server.json',
        '.runtime/sales-s1-demo.sqlite3','.runtime/sales-s1-demo.sqlite3-wal','.runtime/sales-s1-server.json',
        '.runtime/sales-s2-demo.sqlite3','.runtime/sales-s2-demo.sqlite3-wal','.runtime/sales-s2-server.json',
        'evaluation/results/sales-workflow/s1-checks.json','evaluation/results/sales-workflow/s2-checks.json',
        'evaluation/sales-workflow/review-packet.json','data/sales/starter-v1/review-queue.json',
        'evaluation/results/m6/fixed-before-restart.json','evaluation/results/workspace-v2/fixed-before.json')]
    before={p.relative_to(ROOT).as_posix():sha(p) for p in protected}
    with tempfile.TemporaryDirectory() as temp:
        names=('PROMOTION_DB','PROMOTION_PROVIDER','PROMOTION_OLLAMA_MODEL');original={k:os.environ.get(k) for k in names}
        os.environ.update(PROMOTION_DB=str(Path(temp)/'module.sqlite3'),PROMOTION_PROVIDER='ollama');os.environ.pop('PROMOTION_OLLAMA_MODEL',None)
        try:
            suites=[run_suite('tests'),run_suite('data_tools')]
            syntax=[]
            for script in ('app/static/sales-consult.js','app/static/sales-import.js','app/static/sales.js','tests/quotes_dom.cjs'):
                p=subprocess.run(['node','--check',script],cwd=ROOT,capture_output=True,text=True)
                syntax.append({'file':script,'passed':p.returncode==0,'stderr':p.stderr})
            quotes=oracle_cases(temp);dom=[]
            from sales_s3_restart import check
            restart=check(temp,OUT)
            with local_server() as url:
                for script in ('tests/quotes_dom.cjs','tests/consultation_dom.cjs','tests/sales_import_dom.cjs','tests/sales_dom.cjs'):
                    env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(OUT if 'quotes_' in script else OUT/'s3-dom-regression'))
                    p=subprocess.run(['node',script],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=90)
                    dom.append({'command':'node '+script,'passed':p.returncode==0,'stdout':p.stdout,'stderr':p.stderr})
            replay=[]
            for bundle in ('evaluation/results/m6/fixed-before-restart.json','evaluation/results/workspace-v2/fixed-before.json'):
                p=subprocess.run([sys.executable,'scripts/replay_bundle.py',bundle],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
                replay.append({'bundle':bundle,'passed':p.returncode==0,'stdout':p.stdout,'stderr':p.stderr})
            validator=subprocess.run([sys.executable,'data_tools/validate_sales_starter.py'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
            from app.sales.workflow import Workflow
            (ROOT/'schemas/sales-workflow-0.2.schema.json').write_text(json.dumps(Workflow.model_json_schema(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        finally:
            for k,v in original.items():
                if v is None:os.environ.pop(k,None)
                else:os.environ[k]=v
    after={p.relative_to(ROOT).as_posix():sha(p) for p in protected}
    baseline=json.loads((ROOT/'evaluation/results/m6-checks.json').read_text(encoding='utf-8'))
    core={p:sha(ROOT/p)==h for p,h in baseline['source_sha256'].items() if p.startswith(('app/engine/','app/verification/','app/extraction/')) or p=='app/schemas.py'}
    previous={s:json.loads((OUT/f'{s}-checks.json').read_text(encoding='utf-8'))['passed'] for s in ('s1','s2')}
    result={'checked_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),'milestone':'3/S3',
        'passed':all(x['passed'] for x in suites+syntax+dom+replay+[quotes,restart]) and validator.returncode==0 and before==after and all(core.values()) and all(previous.values()),
        'previous_milestone_evidence':previous,'suites':suites,'syntax':syntax,'quote_cases':quotes,'dom':dom,'old_replay':replay,'http_restart':restart,
        'starter_validation':{'passed':validator.returncode==0,'stdout':validator.stdout,'stderr':validator.stderr},
        'protected_before':before,'protected_after':after,'user_and_prior_demo_files_unchanged':before==after,
        'promotion_core_preserved':core,'real_model_calls':0,'actual_api_charge_microusd':0,
        'limits':['Synthetic technical acceptance; independent human review and fresh holdout remain pending',
            'One shop voucher on items subtotal; tax-inclusive price and explicitly known other charges only',
            'No stock reservation, payment, voucher redemption or outbound sending',
            'Real-model, public hosting and full responsive browser QA require separate evidence'],
        'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for folder in ('app','tests','scripts') for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}}
    (OUT/'s3-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':result['passed'],'test_counts':[s['test_methods'] for s in suites],'quote_cases':quotes,
        'dom_passed':[d['passed'] for d in dom],'protected_unchanged':before==after,'old_replay':[r['passed'] for r in replay]},indent=2))
    for item in suites+dom+replay:
        if not item['passed']:print(item.get('log',item.get('stderr','')))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
