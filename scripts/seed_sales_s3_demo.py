"""Persist a native consultation/quote/price-change/draft demo; no labels or model."""
import asyncio
import json
from pathlib import Path
import secrets
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.sales.quote_demo import bundle,INTRO
from app.sales.importer import commit,preview
from app.sales.consultation import ConsultationService
from app.sales.quotes import QuoteService
from app.storage.sqlite import SQLiteStore


async def main():
    access_path=ROOT/'.runtime/sales-s3-demo-access.json';access_path.parent.mkdir(exist_ok=True)
    if access_path.exists():access=json.loads(access_path.read_text(encoding='utf-8'))
    else:
        access={'key':secrets.token_hex(24),'token':secrets.token_urlsafe(36)}
        with access_path.open('x',encoding='utf-8') as file:json.dump(access,file)
    store=SQLiteStore(ROOT/'.runtime/sales-s3-demo.sqlite3');inputs=bundle()
    imported=commit(store,inputs,name='Demo báo giá S3',import_key=access['key'],token=access['token'],preview_digest=preview(inputs)['digest'])
    wid=imported['workspace_id'];consult=ConsultationService(store);service=QuoteService(store)
    result=await consult.turn(wid,None,{'expected_version':store.get(wid)['version'],'message_id':'s3_native_intro',
        'role':'customer','mode':'rules','text':INTRO},customer_id='customer_demo_1')
    cid=result['conversation']['id'];wf=store.get(wid)['workflow']
    existing=next((q for q in wf['quotes'] if q['conversation_id']==cid and q.get('confirmed_order_id')),None)
    if existing:
        q=existing;original=wf['quotes'][0];diff=service.diff(original,q)
    else:
        choice=next(c for c in result['recommendation']['choices'] if 'charger_c20_a' in c['product_ids'])
        created=service.create(wid,cid,access['token'],{'expected_version':store.get(wid)['version'],
            'recommendation_id':result['recommendation']['id'],'choice_id':choice['id'],'quantities':{oid:1 for oid in choice['offer_ids']},
            'shipping_zone_id':'zone_a','promotion_id':'promo_percent','context':{'channel':'web','funding_source':'wallet','uses_before':0},'allow_synthetic_fixture':True})
        original=created['quote']
        event=service.demo_event(wid,cid,original['id'],access['token'],{'expected_version':created['version'],'kind':'price'})
        changed=service.confirm(wid,cid,original['id'],access['token'],{'expected_version':event['version'],'quote_version':original['version'],
            'idempotency_key':'s3_old_quote','acknowledged_snapshot_hash':original['snapshot_hash']})
        assert changed['http_status']==409
        q=changed['quote'];diff=changed['diff']
        done=service.confirm(wid,cid,q['id'],access['token'],{'expected_version':changed['version'],'quote_version':q['version'],
            'idempotency_key':'s3_reviewed_quote','acknowledged_snapshot_hash':q['snapshot_hash']})
        q=service.get(wid,cid,q['id'],access['token'])['quote']
    order=next(o for o in store.get(wid)['workflow']['orders'] if o['id']==q['confirmed_order_id'])
    replay=QuoteService(SQLiteStore(store.path)).confirm(wid,cid,q['id'],access['token'],{'expected_version':1,'quote_version':q['version'],
        'idempotency_key':'s3_reviewed_quote','acknowledged_snapshot_hash':q['snapshot_hash']})
    assert replay['replayed'] and replay['order']==order
    access.update(workspace_id=wid,conversation_id=cid,quote_id=q['id']);access_path.write_text(json.dumps(access,indent=2)+'\n',encoding='utf-8')
    evidence={'database':'.runtime/sales-s3-demo.sqlite3','workspace_id':wid,'conversation_id':cid,'quote_id':q['id'],'order_id':order['id'],
        'before_payable_vnd':original['payable_vnd'],'after_payable_vnd':q['payable_vnd'],'delta_vnd':diff['payable_delta_vnd'],
        'replay_after_reopen':True,'same_order_snapshot':True,'stock_reserved':order['stock_reserved'],'payment_status':order['payment_status'],
        'kind':order['kind'],'amount_basis':order['amount_basis'],'origin':'synthetic_native_rules_not_real_customer','human_approved':0,'real_model_calls':0}
    out=ROOT/'evaluation/results/sales-workflow/s3-demo.json';out.write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(evidence,indent=2))


if __name__=='__main__':asyncio.run(main())
