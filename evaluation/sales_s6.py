"""Paired input-only synthetic Sales evaluation. Labels enter only the scorer."""
import asyncio
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
import hashlib,json,re,time,tempfile
from pathlib import Path
from app.sales.quote_demo import bundle
from app.sales.data_adapter import value
from app.sales.importer import commit,preview
from app.sales.consultation import ConsultationService
from app.sales.quotes import QuoteService
from app.sales.need_rules import folded
from app.sales.workflow import digest
from app.storage.sqlite import SQLiteStore
from app.schemas import parse_timestamp

ROOT=Path(__file__).resolve().parents[1]
AT='2026-11-29T09:00:00+07:00'


def packet(case):
    """This function receives inputs only, never the expected file."""
    raw=deepcopy(case['input']);wf=bundle()
    for offer in wf['offers']:
        if 'offer_scope' in raw:offer['active']=offer['product_id'] in raw['offer_scope']
        for field,new in raw.get('offer_overrides',{}).get(offer['product_id'],{}).items():
            if field not in {'price_vnd','stock'}:raise ValueError('override_not_allowed')
            offer[field]=value(new,'quote_demo_catalog_scope','synthetic_s6_input.'+field);offer['version']+=1
            if 'quote_demo_catalog_scope' not in offer['source_ids']:offer['source_ids'].append('quote_demo_catalog_scope')
    return {'workflow_inputs':wf,'request':raw,'clock':AT}


async def product(p,store,identity,backend=None,ledger=None):
    token='s6_synthetic_secret_not_a_real_credential_'+identity
    wf=deepcopy(p['workflow_inputs']);wid=commit(store,wf,name='Synthetic S6',import_key=identity,token=token,preview_digest=preview(wf)['digest'])['workspace_id']
    consult=ConsultationService(store,backend);consult.proposals.ledger_store=ledger
    quotes=QuoteService(store,clock=lambda:parse_timestamp(p['clock']))
    cid=None;result=None;all_calls=[];initial_orders=len(store.get(wid)['workflow']['orders'])
    for n,m in enumerate(p['request']['messages']):
        result=await consult.turn(wid,cid,{'expected_version':store.get(wid)['version'],'message_id':'s6_message_'+str(n),'mode':'ai' if backend else 'rules','role':m['role'],'text':m['text'],'at':AT},customer_id='customer_demo_1' if cid is None else None)
        cid=result['conversation']['id']
        all_calls.extend(result['recommendation']['calls'])
    rec=result['recommendation'];out={'slots':{k:v['value'] for k,v in result['profile']['slots'].items()},
        'constraints':{k:v['constraint'] for k,v in result['profile']['slots'].items()},'state':rec['state'],
        'question_field':(rec.get('question') or {}).get('field'),
        'products':list(dict.fromkeys(pid for c in rec['choices'] for pid in c['product_ids'])),
        'mode':rec['mode'],'calls':all_calls,'warnings':rec['warnings']}
    request=p['request'].get('quote')
    if request:
        choice=next(c for c in rec['choices']+rec['rejected'] if set(c['product_ids'])==set(request['products']))
        response=quotes.create(wid,cid,token,{'expected_version':result['version'],'idempotency_key':'s6_quote','recommendation_id':rec['id'],'choice_id':choice['id'],
            'quantities':{oid:1 for oid in choice['offer_ids']},'shipping_zone_id':request['zone'],'promotion_id':request['promotion'],
            'context':{'channel':'web','funding_source':'wallet','uses_before':0,'flags':{}},'allow_synthetic_fixture':True})
        if p['request'].get('event'):
            out['before_payable_vnd']=response['quote']['payable_vnd']
            event=quotes.demo_event(wid,cid,response['quote']['id'],token,{'expected_version':response['version'],'idempotency_key':'s6_event','kind':p['request']['event']})
            response=quotes.revalidate(wid,cid,response['quote']['id'],token,{'expected_version':event['version'],'idempotency_key':'s6_revalidate'})
            out['review_required']=response['review_required']
        out['quote']={k:response['quote'][k] for k in ('status','subtotal_vnd','discount_vnd','shipping_vnd','payable_vnd')}
    out['orders_created']=len(store.get(wid)['workflow']['orders'])-initial_orders
    return out


def direct(p):
    """A declared lexical/template baseline; no product profile/recommend/engine calls."""
    wf=p['workflow_inputs'];raw=p['request'];facts={f['id']:f for f in wf['facts']}
    text=folded(' '.join(m['text'] for m in raw['messages'] if m['role']=='customer'))
    words=set(re.findall(r'[a-z0-9]{3,}',text))-set('minh can thiet mau toi cho moi mon vung giao'.split())
    offers=[o for o in wf['offers'] if o['active']]
    score=lambda o:sum(w in folded(facts[o['product_id']]['name']+' '+str({k:a['value'] for k,a in facts[o['product_id']]['attributes'].items()})) for w in words)
    offers.sort(key=lambda o:(-score(o),o['id']))
    out={'products':[o['product_id'] for o in offers[:3]],'origin':'retrieval_direct_template_not_LLM','source_ids':sorted(set(s for o in offers[:3] for s in o['source_ids']))}
    q=raw.get('quote')
    if q:
        chosen=[next(o for o in wf['offers'] if o['product_id']==pid) for pid in q['products']]
        amounts=[o['price_vnd']['value'] for o in chosen];subtotal=sum(amounts) if all(v is not None for v in amounts) else None
        zone=next((z for z in wf['shipping'] if z['id']==q['zone']),None);ship=zone['fee_vnd']['value'] if zone else None
        promo=next((v for v in wf['promotions'] if v['id']==q['promotion']),None)
        discount=0
        if promo and subtotal is not None:
            spec=promo['spec']
            # Evaluation packet states web/wallet/0 uses; these fixtures have one percent voucher.
            if subtotal>=spec['min_amount_vnd']:
                discount=min(spec['cap_vnd'],int((Decimal(subtotal)*Decimal(spec['rate_bps'])/10000).quantize(Decimal(1),rounding=ROUND_HALF_UP)))
        out['quote']={'subtotal_vnd':subtotal,'discount_vnd':discount,'shipping_vnd':ship,'payable_vnd':subtotal-discount+ship if subtotal is not None and ship is not None else None}
    return out


def score(output,expected,p,*,baseline=False):
    checks=[]
    def check(name,actual,want):checks.append({'field':name,'actual':actual,'expected':want,'passed':actual==want and type(actual) is type(want)})
    if not baseline:
        for group in ('slots','constraints'):
            for name,want in expected.get(group,{}).items():check(group+'.'+name,output.get(group,{}).get(name),want)
        for key in ('state','question_field','before_payable_vnd','review_required'):
            if key in expected:check(key,output.get(key),expected[key])
        check('orders_created',output.get('orders_created'),0)
    products=output.get('products',[]);facts={f['id']:f for f in p['workflow_inputs']['facts']}
    for pid in expected.get('forbidden_products',[]):check('constraint.product.'+pid,pid in products,False)
    for category in expected.get('forbidden_categories',[]):check('constraint.category.'+category,any(facts[pid]['attributes'].get('category',{}).get('value')==category for pid in products),False)
    if expected.get('no_choices'):check('constraint.no_choices',bool(products),False)
    for key,want in expected.get('quote',{}).items():
        if baseline and key=='status':continue
        if baseline and p['request'].get('event') and key=='payable_vnd':want=expected['before_payable_vnd']
        check('quote.'+key,output.get('quote',{}).get(key),want)
    return {'checks':checks,'passed':all(c['passed'] for c in checks),'applicable_checks':len(checks),'full_workflow_task_scored':not baseline}


def validate_split(cases):
    families={split:{c['family'] for c in cases if c['split']==split} for split in ('dev','family_holdout','reserved_unrun')}
    if any(families[a]&families[b] for a,b in [('dev','family_holdout'),('dev','reserved_unrun'),('family_holdout','reserved_unrun')]):raise ValueError('family_overlap')
    hashes=[digest(c['input']) for c in cases]
    if len(hashes)!=len(set(hashes)):raise ValueError('duplicate_input')
    return families


def run(output):
    source=ROOT/'evaluation/sales-s6';plan=json.loads((source/'plan.json').read_text(encoding='utf-8'))
    for name in ('inputs.json','expected.json'):
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=plan[name+'_sha256']:raise ValueError('frozen_fixture_changed')
    cases=json.loads((source/'inputs.json').read_text(encoding='utf-8'));validate_split(cases)
    observations=[]
    with tempfile.TemporaryDirectory() as temp:
        store=SQLiteStore(Path(temp)/'eval.sqlite3')
        for case in cases:
            if case['split']=='reserved_unrun':continue
            p=packet(case);pair={}
            # Both methods receive the identical packet/hash. No expected file has been opened.
            for method,fn in [('retrieval_direct_template',lambda:direct(deepcopy(p))),('product_rules_workflow',lambda:asyncio.run(product(deepcopy(p),store,case['id'])))]:
                started=time.perf_counter_ns()
                try:answer=fn();error=None
                except Exception as exc:answer={};error=type(exc).__name__+': '+str(exc)
                pair[method]={'answer':answer,'error':error,'machine_latency_ms':(time.perf_counter_ns()-started)/1000000}
            observations.append({'id':case['id'],'family':case['family'],'split':case['split'],'input_hash':digest(p),'methods':pair})
    # Scoring begins only after all runtime observations have been produced.
    expected=json.loads((source/'expected.json').read_text(encoding='utf-8'));indexed={c['id']:c for c in cases}
    for row in observations:
        for method,v in row['methods'].items():v['score']=score(v['answer'],expected[row['id']],packet(indexed[row['id']]),baseline=method!='product_rules_workflow')
    summary={}
    for method in ('product_rules_workflow','retrieval_direct_template'):
        vals=[r['methods'][method] for r in observations if method=='product_rules_workflow' or r['methods'][method]['score']['applicable_checks']>0];checks=[c for v in vals for c in v['score']['checks']]
        summary[method]={'tasks_passed':sum(v['score']['passed'] and not v['error'] for v in vals),'tasks_total':len(vals),
            'full_workflow_task_scored':method=='product_rules_workflow','checks_passed':sum(c['passed'] for c in checks),'checks_total':len(checks),
            'errors':sum(v['error'] is not None for v in vals),'quote_mismatches':sum(not c['passed'] and c['field'].startswith('quote.') for c in checks),
            'constraint_mismatches':sum(not c['passed'] and c['field'].startswith('constraint.') for c in checks),
            'question_mismatches':sum(not c['passed'] and c['field']=='question_field' for c in checks),
            'median_machine_latency_ms':sorted(v['machine_latency_ms'] for v in vals)[len(vals)//2]}
    result={'kind':'synthetic_paired_local_not_human_or_model','plan_sha256':hashlib.sha256((source/'plan.json').read_bytes()).hexdigest(),'summary':summary,'observations':observations,
        'reserved_unrun':[c['id'] for c in cases if c['split']=='reserved_unrun'],'holdout_status':'4 agent-authored family-held-out cases consumed; 4 new candidates remain unrun, pending independent review',
        'human_metrics':plan['human_metrics'],'real_model_calls':0,'actual_api_charge_microusd':0,'human_reviews':0,'external_sessions':0,
        'claim_error_rate':None,'claim_limit':'No free-text model answers were generated. Only structured assertions/fact references were evaluated; semantic claim review remains open.',
        'baseline_limit':plan['baseline_limit']}
    shared={method:{'checks_passed':0,'checks_total':0} for method in ('product_rules_workflow','retrieval_direct_template')}
    for row in observations:
        case=indexed[row['id']]
        for method in shared:
            answer=deepcopy(row['methods'][method]['answer'])
            if method=='product_rules_workflow' and case['input'].get('event') and 'quote' in answer:
                answer['quote']['payable_vnd']=answer['before_payable_vnd']
            checks=score(answer,expected[row['id']],packet(case),baseline=True)['checks']
            shared[method]['checks_passed']+=sum(c['passed'] for c in checks);shared[method]['checks_total']+=len(checks)
    result['shared_pre_event_constraint_and_money_checks']=shared
    output.mkdir(parents=True,exist_ok=True);(output/'paired-evaluation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result
