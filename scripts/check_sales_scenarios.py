"""Expanded sample-data acceptance. Preserve starter, reviews and user/S1/S2/S3 stores."""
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

OUT=ROOT/'evaluation/results/sales-workflow/scenarios-v1'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def main():
    sys.stdout.reconfigure(encoding='utf-8');OUT.mkdir(parents=True,exist_ok=True)
    protected=[ROOT/p for p in ('.runtime/promotion.sqlite3','.runtime/promotion.sqlite3-wal','.runtime/local-server.json',
        '.runtime/sales-s1-demo.sqlite3','.runtime/sales-s1-server.json','.runtime/sales-s2-demo.sqlite3','.runtime/sales-s2-server.json',
        '.runtime/sales-s3-demo.sqlite3','.runtime/sales-s3-server.json','evaluation/sales-workflow/review-packet.json',
        'evaluation/sales-workflow/coverage.json','evaluation/results/sales-workflow/s3-checks.json')]
    protected += [p for p in (ROOT/'data/sales/starter-v1').rglob('*') if p.is_file()]
    before={p.relative_to(ROOT).as_posix():sha(p) for p in protected}
    with tempfile.TemporaryDirectory() as temp:
        names=('PROMOTION_DB','PROMOTION_PROVIDER','PROMOTION_OLLAMA_MODEL','PROMOTION_SCENARIO_EVIDENCE');old={k:os.environ.get(k) for k in names}
        os.environ.update(PROMOTION_DB=str(Path(temp)/'module.sqlite3'),PROMOTION_PROVIDER='ollama',PROMOTION_SCENARIO_EVIDENCE=str(OUT/'native-cases.json'));os.environ.pop('PROMOTION_OLLAMA_MODEL',None)
        try:
            suites=[run_suite('tests'),run_suite('data_tools')];dom=[]
            with local_server() as origin:
                env=os.environ.copy();env.update(PROMOTION_TEST_URL=origin,PROMOTION_UI_ARTIFACT_DIR=str(OUT))
                for script in ('tests/scenarios_dom.cjs','tests/quotes_dom.cjs','tests/consultation_dom.cjs','tests/sales_import_dom.cjs','tests/sales_dom.cjs'):
                    p=subprocess.run(['node',script],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=90)
                    dom.append({'command':'node '+script,'passed':p.returncode==0,'stdout':p.stdout,'stderr':p.stderr})
            syntax=subprocess.run(['node','--check','app/static/sales-consult.js'],cwd=ROOT,capture_output=True,text=True)
        finally:
            for k,v in old.items():
                if v is None:os.environ.pop(k,None)
                else:os.environ[k]=v
    after={p.relative_to(ROOT).as_posix():sha(p) for p in protected}
    baseline=json.loads((ROOT/'evaluation/results/m6-checks.json').read_text(encoding='utf-8'))
    core={p:sha(ROOT/p)==h for p,h in baseline['source_sha256'].items() if p.startswith(('app/engine/','app/verification/','app/extraction/')) or p=='app/schemas.py'}
    native=json.loads((OUT/'native-cases.json').read_text(encoding='utf-8')) if (OUT/'native-cases.json').exists() else {'passed':False}
    result={'checked_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),'passed':all(x['passed'] for x in suites+dom) and syntax.returncode==0 and before==after and all(core.values()) and native['passed'],
        'suites':suites,'dom':dom,'javascript_syntax_passed':syntax.returncode==0,'native_case_count':native.get('native_consultation_count'),
        'quote_case_count':native.get('quote_count'),'protected_before':before,'protected_after':after,'protected_unchanged':before==after,
        'promotion_core_preserved':core,'real_model_calls':0,'api_charge_microusd':0,'human_approved':0,'visual_browser_qa':'NOT_VERIFIED',
        'counts':json.loads((ROOT/'data/sales/scenarios-v1/manifest.json').read_text(encoding='utf-8'))['counts'],
        'limits':['Team-authored synthetic dev/demo inputs, not independent holdout or real shop data','Eight care scenarios are S4 inputs only; no care transition claimed',
            'Coupon fixture dates remain explicit; no payment/reservation/outbound sending','DOM/HTTP checks do not substitute browser visual QA'],
        'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for folder in ('app','tests','scripts','data_tools','data/sales/scenarios-v1') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts}}
    (OUT/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':result['passed'],'test_counts':[s['test_methods'] for s in suites],'dom_passed':[s['passed'] for s in dom],
        'native_cases':result['native_case_count'],'quote_cases':result['quote_case_count'],'protected_unchanged':before==after},indent=2))
    for item in suites+dom:
        if not item['passed']:print(item.get('log',item.get('stderr','')))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
