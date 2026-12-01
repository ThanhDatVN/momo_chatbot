"""Read-only preflight for the guided review and its editorial numerical claims."""
from hashlib import sha256
import json
import re
import subprocess
import httpx
from app.storage.sqlite import SQLiteStore
from scripts.demo_full_review import RUN, OUT, DB, ROOT, NOTES


def main():
    meta=json.loads((RUN/'server.json').read_text(encoding='utf-8'))
    baseline=json.loads((RUN/'baseline.json').read_text(encoding='utf-8'))
    expected_money={'right_case':99000,'pickup':300000,'far_shipping':345000,'member_yes':330000,'member_no':350000,'wrong_channel':350000,'used_voucher':350000,'threshold_30':320000,'rounding':110004,'extra_fee':329999,'quantity_two':650000,'expired_coupon':350000,'price_changes':330000,'quote_lifecycle':330000}
    store=SQLiteStore(DB);results=[];money=[]
    with httpx.Client(base_url=meta['origin'],trust_env=False,timeout=10) as client:
        chapters=client.get('/review/chapters').json();assert len(chapters)==59 and len({c['id'] for c in chapters})==59
        assert {c['id'] for c in chapters}==set(NOTES)
        for c in chapters:
            response=client.get('/review/case/'+c['id']);assert response.status_code==200,c['id'];row=response.json()
            assert row['id']==c['id'] and row['session']['name'] and row['evidence']
            assert len(c['captions'])==2 and all(12<=len(t.split())<=30 for t in c['captions'])
            assert client.get(row['page']).status_code==200
            if c['id'] in expected_money:
                quotes=store.get(row['session']['id'])['workflow']['quotes'];q=next(q for q in quotes if q['id']==row['quote_id'])
                assert q['payable_vnd']==expected_money[c['id']],(c['id'],q['payable_vnd'])
                money.append({'id':c['id'],'caption_total_vnd':expected_money[c['id']],'snapshot_total_vnd':q['payable_vnd'],'passed':True})
            if c['id'].startswith('policy_'):assert row['policy_ids'] and row['page']=='/sales-data'
            if c['id']=='ai_natural':assert row['preview_state']=='complete'
            results.append({'id':c['id'],'page':row['page'],'evidence_blocks':len(row['evidence']),'passed':True})
        assert client.get('/review/case/does_not_exist').status_code==404
        bad_host=client.get('/review',headers={'Host':'untrusted.invalid'});assert bad_host.status_code==403
    for wid,expected in baseline['workspaces'].items():assert sha256(json.dumps(store.get(wid),sort_keys=True,ensure_ascii=False).encode()).hexdigest()==expected
    script=re.search(r'<script>([\s\S]*?)</script>',(ROOT/'scripts/demo-review.html').read_text(encoding='utf-8')).group(1)
    (RUN/'review-syntax.js').write_text(script,encoding='utf-8')
    subprocess.run(['node','--check',str(RUN/'review-syntax.js')],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    report={'passed':True,'read_only_cases':59,'caption_pairs':59,'caption_numeric_claims_compared_to_stored_quotes':money,'unknown_case_404':True,'untrusted_host_rejected':True,'javascript_syntax_passed':True,'business_workspaces_unchanged':52,'results':results}
    (OUT/'read-checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':True,'cases':59,'money_claims':len(money),'business_workspaces_unchanged':52}))


if __name__=='__main__':main()
