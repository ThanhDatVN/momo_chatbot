"""Input-only synthetic scenarios. No label/manifest/evaluation file is read here."""
import json
from hashlib import sha256
from pathlib import Path
from app.sales.quote_demo import bundle as starter
from app.sales.data_adapter import record,value
from app.sales.workflow import validate_workflow

PACK=Path(__file__).resolve().parents[2]/'data/sales/scenarios-v1/inputs'
AT='2026-11-28T10:00:00+07:00'


def read(name):return json.loads((PACK/name).read_text(encoding='utf-8'))


def catalog():
    return [{k:s[k] for k in ('id','title','group','description','capability')} for s in read('scenarios.json')]


def scenario_bundle(scenario_id):
    scenario=next((s for s in read('scenarios.json') if s['id']==scenario_id),None)
    if scenario is None:raise KeyError('scenario_not_found')
    data=starter();data['dataset_id']='sales-scenarios-v1';shop_id=data['shop']['id']
    inputs={name:read(name) for name in ('catalog.json','customers.json','shipping.json','promotions.json','historical-orders.json','scenarios.json')}
    for name in inputs:
        sid='scenarios_'+name.replace('-','_').removesuffix('.json')
        data['sources'].append({'id':sid,'origin':'synthetic','locator':'data/sales/scenarios-v1/inputs/'+name,
            'sha256':sha256((PACK/name).read_bytes()).hexdigest(),'observed_at':AT})
    for p in inputs['catalog.json']:
        sid='scenarios_catalog'
        data['facts'].append(record(p['id'],shop_id,sid)|{'entity_type':'product','name':p['name'],
            'attributes':{k:value(v,sid,p['id']+'.'+k) for k,v in {'category':p['category'],**p['facts']}.items()}})
        data['offers'].append(record('offer_'+p['id'],shop_id,sid)|{'product_id':p['id'],'version':1,'branch_id':'demo_branch',
            'stock_basis':'sellable','observed_at':AT,'active':True,'price_vnd':value(p['price_vnd'],sid,p['id']+'.price_vnd'),
            'stock':value(p['stock'],sid,p['id']+'.stock')})
    for c in inputs['customers.json']:
        data['customers'].append(record(c['id'],shop_id,'scenarios_customers')|{k:c[k] for k in ('name','phone','email')}|
            {'can_contact':value(c['can_contact'],'scenarios_customers',c['id']+'.can_contact')})
    for z in inputs['shipping.json']:
        data['shipping'].append(record(z['id'],shop_id,'scenarios_shipping')|{'version':1,'policy_id':'shipping_v1',
            'fee_vnd':value(z['fee_vnd'],'scenarios_shipping',z['name'])})
    for p in inputs['promotions.json']:
        data['promotions'].append(record(p['id'],shop_id,'scenarios_promotions')|{'version':1,'basis':'items_subtotal','spec':p['spec']})
    for o in inputs['historical-orders.json']:
        data['orders'].append(record(o['id'],shop_id,'scenarios_historical_orders')|o|{'kind':'historical_synthetic','quote_id':None,'stock_reserved':False})
    # Scope is an explicit fixture shop setup, not a claim that all other items sold out.
    for o in data['offers']:
        changes=scenario['offer_overrides'].get(o['product_id'],{})
        o.update(active=o['product_id'] in scenario['offer_scope'],version=o['version']+1)
        o['source_ids'].append('scenarios_scenarios')
        for field,new in changes.items():
            if field not in {'price_vnd','stock','stock_basis'}:raise ValueError('unsupported_scenario_offer_override')
            o[field]=value(new,'scenarios_scenarios',scenario_id+'.'+field) if field in {'price_vnd','stock'} else new
    if set(scenario['offer_scope'])-{o['product_id'] for o in data['offers']}:raise ValueError('scenario_offer_missing')
    if scenario['shop_overrides']:
        data['shop']['source_ids'].append('scenarios_scenarios')
        for field,new in scenario['shop_overrides'].items():
            if field not in {'prices_include_tax','other_charges_vnd'}:raise ValueError('unsupported_scenario_shop_override')
            data['shop'][field]=value(new,'scenarios_scenarios',scenario_id+'.'+field)
    cid='scenario_'+scenario_id
    data['conversations'].append(record(cid,shop_id,'scenarios_scenarios')|{'customer_id':scenario['customer_id'],
        'order_id':scenario['order_id'],'messages':[dict(m,source_id='scenarios_scenarios') for m in scenario['messages']]})
    data,errors=validate_workflow(data)
    if errors:raise ValueError('invalid_scenario_bundle: '+str(errors))
    public={k:scenario[k] for k in ('id','title','group','description','capability','quote_preset','next_steps')}
    public.update(conversation_id=cid,customer_id=scenario['customer_id'])
    return {'scenario':public,'bundle':data}
