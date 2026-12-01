"""Test-only shop/profile fixtures from INPUTS; no production module imports this."""
from copy import deepcopy
import json
from pathlib import Path
from app.sales.data_adapter import starter_bundle,record,value
from app.sales.importer import commit,preview
from app.sales.workflow import validate_workflow
from app.sales.recommendations import data_fingerprint

ROOT=Path(__file__).resolve().parents[1]


def cases():return json.loads((ROOT/'data/sales/starter-v1/inputs/quote-cases.json').read_text(encoding='utf-8'))


def setup_case(store,case):
    token='synthetic_quote_secret_not_real_'+case['id']
    bundle=starter_bundle()
    imported=commit(store,bundle,name=case['id'],import_key=case['id'],token=token,preview_digest=preview(bundle)['digest'])
    wid=imported['workspace_id'];data=store.get(wid);wf=data['workflow'];sid='quote_case_inputs'
    wf['sources'].append({'id':sid,'origin':'synthetic','locator':'test input quote-cases.json#'+case['id'],'observed_at':case['at'],'sha256':None})
    oids=[];quantities={}
    for n,line in enumerate(case['lines']):
        offer=next(o for o in wf['offers'] if o['product_id']==line['product_id'])
        offer['version']=line['offer_version'];offer['source_ids'].append(sid)
        offer['price_vnd']=value(line['unit_price_vnd'],sid,f'lines.{n}.unit_price_vnd')
        offer['stock']=value(line['stock'],sid,f'lines.{n}.stock')
        oids.append(offer['id']);quantities[offer['id']]=line['quantity']
    zone=record('quote_case_zone','shop_demo',sid)|{'version':1,'policy_id':'shipping_v1','fee_vnd':value(case['shipping_fee_vnd'],sid,'shipping_fee_vnd')}
    wf['shipping'].append(zone)
    promo_id=None
    if case['promotion'] is not None:
        promo_id='quote_case_promo'
        wf['promotions'].append(record(promo_id,'shop_demo',sid)|{'version':1,'basis':'items_subtotal','spec':case['promotion']})
    cid='conv_'+case['id'];pid='profile_'+case['id'];mid='message_'+case['id']
    text='Synthetic arithmetic fixture: seller selected exact SKUs; no device-compatibility claim. Seller-confirmed limits are provided as structured fields.'
    conv=record(cid,'shop_demo',sid)|{'customer_id':'customer_demo_1','order_id':None,'messages':[{'id':mid,'role':'staff','text':text,'at':case['at'],'source_id':sid}]}
    wf['conversations'].append(conv)
    slots={}
    if case['budget_vnd'] is not None:
        for key,v,c in [('budget_vnd',case['budget_vnd'],'hard'),('budget_scope','including_shipping','context')]:
            slots[key]={'value':v,'status':'known','constraint':c,'evidence':[{'message_id':mid,'start':0,'end':len(text)}]}
    # The profile must be reproducible when S2 rebuilds it after a correction.
    conv['messages'][0]['confirmed_updates']={k:{f:s[f] for f in ('value','status','constraint')} for k,s in slots.items()}
    wf['profiles'].append(record(pid,'shop_demo',sid)|{'conversation_id':cid,'customer_id':'customer_demo_1','revision':1,'slots':slots})
    wf,errors=validate_workflow(wf)
    if errors:raise AssertionError(errors)
    rid='rec_'+case['id'];choice_id='choice_'+case['id']
    wf['recommendations'].append(record(rid,'shop_demo',sid)|{'conversation_id':cid,'customer_id':'customer_demo_1','profile_id':pid,
        'profile_revision':1,'trigger_message_id':mid,'created_at':case['at'],'data_fingerprint':data_fingerprint(wf),'mode':'rules',
        'state':'ready_for_quote','question':None,'choices':[{'id':choice_id,'offer_ids':oids,'product_ids':[l['product_id'] for l in case['lines']],
            'names':[l['product_id'] for l in case['lines']],'classification':'conditional','items_subtotal_vnd':None,'checks':[]}],
        'rejected':[],'no_match_reasons':[],'warnings':['Arithmetic-only fixture, separate from S2 compatibility acceptance.']})
    wf,errors=validate_workflow(wf)
    if errors:raise AssertionError(errors)
    data['workflow']=wf;data['audit'].append({'kind':'setup_synthetic_quote_case','at':case['at'],'actor':'test_fixture'})
    version=store.put(wid,data,expected_version=data['version'])
    body={'expected_version':version,'recommendation_id':rid,'choice_id':choice_id,'quantities':quantities,
          'shipping_zone_id':zone['id'],'promotion_id':promo_id,'context':{k:v for k,v in case['context'].items() if k!='currency'},'allow_synthetic_fixture':True}
    return wid,cid,token,body


def projection(quote):
    return {k:quote[k] for k in ('status','subtotal_vnd','discount_vnd','payable_vnd','reasons')}
