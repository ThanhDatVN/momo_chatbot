"""S2 acceptance: isolated import-time DB, disposable HTTP and unchanged user databases."""
import asyncio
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
from app.sales.workflow import Workflow
from app.extraction.providers import probe_availability

OUT=ROOT/'evaluation/results/sales-workflow'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    protected=[ROOT/p for p in ('.runtime/promotion.sqlite3','.runtime/promotion.sqlite3-wal','.runtime/local-server.json',
                              '.runtime/sales-s1-demo.sqlite3','.runtime/sales-s1-server.json')]
    before={p.relative_to(ROOT).as_posix():sha(p) for p in protected}
    provider=asyncio.run(probe_availability())
    (ROOT/'schemas/sales-workflow-0.2.schema.json').write_text(json.dumps(Workflow.model_json_schema(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with tempfile.TemporaryDirectory() as temp:
        names=('PROMOTION_DB','PROMOTION_PROVIDER','PROMOTION_OLLAMA_MODEL')
        original={k:os.environ.get(k) for k in names}
        os.environ.update(PROMOTION_DB=str(Path(temp)/'module.sqlite3'),PROMOTION_PROVIDER='ollama');os.environ.pop('PROMOTION_OLLAMA_MODEL',None)
        try:
            suites=[run_suite('tests'),run_suite('data_tools')]
            syntax=[]
            for script in ('app/static/sales-consult.js','app/static/sales-import.js','app/static/sales.js'):
                p=subprocess.run(['node','--check',script],cwd=ROOT,capture_output=True,text=True)
                syntax.append({'file':script,'passed':p.returncode==0,'stderr':p.stderr})
            dom=[]
            with local_server() as url:
                env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(OUT))
                for script in ('tests/consultation_dom.cjs','tests/sales_import_dom.cjs','tests/sales_dom.cjs'):
                    p=subprocess.run(['node',script],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=60)
                    dom.append({'command':'node '+script,'passed':p.returncode==0,'stdout':p.stdout,'stderr':p.stderr})
            validator=subprocess.run([sys.executable,'data_tools/validate_sales_starter.py'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
        finally:
            for k,v in original.items():
                if v is None:os.environ.pop(k,None)
                else:os.environ[k]=v
    after={p.relative_to(ROOT).as_posix():sha(p) for p in protected}
    baseline=json.loads((ROOT/'evaluation/results/m6-checks.json').read_text(encoding='utf-8'))
    core={p:sha(ROOT/p)==h for p,h in baseline['source_sha256'].items() if p.startswith(('app/engine/','app/verification/','app/extraction/')) or p=='app/schemas.py'}
    result={'checked_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),'milestone':'2/S2',
        'passed':all(x['passed'] for x in suites+syntax+dom) and validator.returncode==0 and before==after and all(core.values()),
        'suites':suites,'syntax':syntax,'dom':dom,'starter_validation':{'passed':validator.returncode==0,'stdout':validator.stdout,'stderr':validator.stderr},
        'protected_before':before,'protected_after':after,'user_and_s1_files_unchanged':before==after,
        'promotion_core_preserved':core,'provider_probe':provider,'real_model_calls':0,'actual_api_charge_microusd':0,
        'limits':['Synthetic rules/test-double integration, not human-reviewed gold or real-model quality',
            'No final payable, voucher calculation, quote confirmation, inventory reservation or outbound messages',
            'Compatibility limited to fixture device/cable/charger topology for basic charging and exact case model; video/fast charging remain unknown without facts',
            'Browser visual QA, public hosting, independent reviewer and fresh holdout remain open'],
        'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for folder in ('app','tests','scripts') for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}}
    (OUT/'s2-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':result['passed'],'test_counts':[s['test_methods'] for s in suites],
        'dom_passed':[d['passed'] for d in dom],'user_and_s1_files_unchanged':before==after,'provider':provider},indent=2))
    if not result['passed']:
        for item in suites+dom:
            if not item['passed']:print(item.get('log',item.get('stderr','')))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
