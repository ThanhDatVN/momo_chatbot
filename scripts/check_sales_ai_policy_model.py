"""Actual pinned local Qwen3 on invented conditional policies and real HTTP/DOM."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime,timezone
import httpx
from local_server import local_server

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
MODEL='qwen3:4b';PIN='359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
CASES=(('conditional','returns'),('warranty','warranty'),('shipping','shipping'),('pending','returns'),
    ('expired','returns'),('future','warranty'),('oversized','returns'),('multiple','returns'))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',type=Path,default=ROOT/'evaluation/results/sales-ai-policy/real')
    out=parser.parse_args().output_dir.resolve();out.mkdir(parents=True,exist_ok=True)
    if (out/'checks.json').exists():raise ValueError('new_output_directory_required')
    rows=[]
    with tempfile.TemporaryDirectory() as temp:
        os.environ['PROMOTION_DB']=str(Path(temp)/'bootstrap.sqlite3')
        from app.storage.sqlite import SQLiteStore
        from policy_fixtures import setup_policy_case,TEXTS
        from app.operations import verify_database
        store=SQLiteStore(Path(temp)/'policies.sqlite3');prepared=[]
        for case,topic in CASES:prepared.append((case,topic,*setup_policy_case(store,case,topic)))
        with local_server(store.path,ai_model=MODEL,ai_digest=PIN) as origin:
            with httpx.Client(trust_env=False,timeout=150) as client:
                for case,topic,wid,cid,secret,detail in prepared:
                    headers={'Authorization':'Bearer '+secret};base=origin+'/api/sales/'+wid
                    before=client.get(base,headers=headers).json();print(json.dumps({'stage':'policy-started','case':case}),flush=True)
                    response=client.post(base+'/ai/assist/'+cid,headers=headers,json={'expected_version':detail['version'],'idempotency_key':'policy_'+case});response.raise_for_status();result=response.json();run=result.get('run') or {}
                    expected='policy_review' if case in {'conditional','warranty','shipping','multiple'} else 'policy_unavailable'
                    item=(run.get('policy_review',{}).get('items') or [{}])[0]
                    unchanged=before==client.get(base,headers=headers).json()
                    complete=result['state']=='complete' and run.get('model_result') is True and run.get('reply_basis')==expected
                    available=case in {'conditional','warranty','shipping','multiple'}
                    whole=not available or TEXTS[topic] in [c['value']['text'] for c in run.get('source_cards',[]) if c['kind']=='policy']
                    row={'case':case,'topic':topic,'passed':complete and unchanged and whole and run.get('policy_review',{}).get('eligibility')=='not_assessed',
                        'expected_reply_basis':expected,'business_unchanged':unchanged,'whole_source_preserved':whole,'result':result}
                    rows.append(row);(out/(case+'.json')).write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                    print(json.dumps({'stage':'policy-done','case':case,'passed':row['passed'],'error':result.get('error')}),flush=True)
            env=os.environ.copy();env.update(PROMOTION_TEST_URL=origin,PROMOTION_UI_ARTIFACT_DIR=str(out),REAL_LOCAL_AI_APPROVED='1')
            process=subprocess.run(['node','tests/policy_dom.cjs'],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=240)
            (out/'policy-real-dom.log').write_text(process.stdout+process.stderr,encoding='utf-8')
            print(json.dumps({'stage':'policy-ui','passed':process.returncode==0}),flush=True)
            if process.returncode:print((process.stdout+process.stderr)[-1600:],flush=True)
        verified=verify_database(store.path)
        with store.connect() as db:calls=[dict(r) for r in db.execute('SELECT * FROM calls ORDER BY rowid')]
    charge=sum(c['charge_microusd'] for c in calls)
    report={'version':'sales-0.3.0-ai-a1.5','checked_at':datetime.now(timezone.utc).isoformat(),'passed':all(r['passed'] for r in rows) and process.returncode==0 and charge==0,
        'cases':rows,'real_ui_passed':process.returncode==0,'actual_local_calls':len(calls),'calls':calls,'paid_api_charge_microusd':charge,
        'database_verification':verified,'human_review_count':0,'visual_browser_qa':False,'limits':[
            'Invented policy sources and fixture approvals, not seller/shop review or legal advice.',
            'Policy text/availability are source-bound. Customer eligibility is always not_assessed; model summaries need review.',
            'Whole-source checks and real DOM/HTTP are not rendered visual QA or general policy interpretation accuracy.']}
    (out/'checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':report['passed'],'policy_cases_passed':sum(r['passed'] for r in rows),'policy_cases_total':len(rows),'actual_local_calls':len(calls),'paid_api_charge_microusd':charge}),flush=True)
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
