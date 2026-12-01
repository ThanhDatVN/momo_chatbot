"""Quote snapshots, revalidation and atomic idempotent DRAFT confirmation."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone

from app.schemas import parse_timestamp
from app.sales.data_adapter import record
from app.sales.quote_models import QuoteCreate,Confirm,Revalidate,ContextEdit,DemoEvent,QuoteRevision,CompareQuotes
from app.sales.quote_math import calculate
from app.sales.conversation_state import pending_message_ids
from app.sales.recommendations import recommend,data_fingerprint
from app.sales.workflow import digest,validate_workflow
from app.sales.workflow import Order
from app.services.projects import identifier
from app.storage.sqlite import AuthorizationError

NEED_FIELDS={'device_id','product_type','use_case','has_cable','owned_cable','budget_vnd','budget_scope',
             'budget_comparison','quantity','shipping_zone','stopped'}


class QuoteError(Exception):
    def __init__(self,code,status=422):self.code,self.status=code,status;super().__init__(code)


class QuoteService:
    def __init__(self,store,*,clock=None):
        self.store=store;self.clock=clock or (lambda:datetime.now(timezone.utc))
        self.deadline=lambda at:at+timedelta(minutes=10)

    def time(self):return parse_timestamp(self.clock())

    def mutate(self,wid,cid,qid,token,request,operation,change):
        body=request if isinstance(request,dict) else request.model_dump(mode='json')
        key=body.get('idempotency_key')
        if not key:return self.store.atomic_sales(wid,token=token,operation=change)
        fingerprint=digest({'operation':operation,'cid':cid,'qid':qid,
            'payload':{k:v for k,v in body.items() if k not in {'expected_version','idempotency_key'}}})
        def atomic(data):
            wf,_,_=self.scope(data,cid,require_profile=False)
            old=next((r for r in wf.get('quote_mutations',[]) if r['key']==key),None)
            if old:
                if old['fingerprint']!=fingerprint:raise QuoteError('idempotency_payload_conflict',409)
                return deepcopy(old['result'])|{'replayed':True},False
            if len(wf.get('quote_mutations',[]))>=1200:raise QuoteError('quote_mutation_limit_1200')
            result,_=change(data)
            data['workflow'].setdefault('quote_mutations',[]).append({'key':key,'fingerprint':fingerprint,'result':deepcopy(result)})
            self.checked(data,'record_quote_mutation_receipt')
            return result,True
        return self.store.atomic_sales(wid,token=token,operation=atomic)

    def scope(self,data,cid,*,require_profile=True):
        if data.get('kind')!='sales' or 'workflow' not in data:raise QuoteError('workflow_0_2_required')
        wf=data['workflow'];conv=next((c for c in wf['conversations'] if c['id']==cid),None)
        if conv is None:raise QuoteError('conversation_not_found',404)
        profile=next((p for p in reversed(wf['profiles']) if p['conversation_id']==cid),None)
        if profile is None and require_profile:raise QuoteError('need_profile_required')
        return wf,conv,profile

    def quote(self,wf,cid,qid):
        q=next((q for q in wf['quotes'] if q['id']==qid and q['conversation_id']==cid),None)
        if q is None:raise QuoteError('quote_not_found',404)
        return q

    def checked(self,data,kind):
        normalized,errors=validate_workflow(data['workflow'])
        if errors:raise QuoteError('invalid_quote_state')
        data['workflow']=normalized
        data['audit'].append({'kind':kind,'at':self.time().isoformat(),'actor':'workspace_user'})

    def version(self,data,expected):
        if data['version']!=expected:raise QuoteError('stale_workspace_version',409)

    def require_analysis(self,wf,conv):
        if pending_message_ids(wf,conv):raise QuoteError('conversation_analysis_required',409)

    def policies(self,wf,at):
        selected=[]
        for topic in ('shipping','tax','stock','payment','returns','warranty'):
            candidates=[p for p in wf['policies'] if p['topic']==topic and
                        (p['effective_from'] is None or parse_timestamp(p['effective_from'])<=at) and
                        (p['effective_to'] is None or at<parse_timestamp(p['effective_to']))]
            if candidates:
                selected.append(max(candidates,key=lambda p:(parse_timestamp(p['effective_from']) if p['effective_from'] else datetime.min.replace(tzinfo=timezone.utc),p['version'],p['id'])))
        return selected

    def constraints(self,wf,conv,profile,offers,quantities,shipping_zone_id):
        slots=profile['slots'];checks=[]
        if pending_message_ids(wf,conv):
            checks.append({'field':'conversation','status':'unknown','reason':'conversation_analysis_required'})
        for key,slot in slots.items():
            if key in NEED_FIELDS and slot['status']=='conflict':checks.append({'field':key,'status':'unknown','reason':'need_conflict'})
            elif key in NEED_FIELDS and slot['constraint']=='hard' and slot['status']!='known':
                checks.append({'field':key,'status':'unknown','reason':'hard_need_unknown'})
        if slots.get('stopped',{}).get('value') is True:checks.append({'field':'stopped','status':'fail','reason':'customer_stopped'})
        quantity=slots.get('quantity')
        if quantity and quantity['constraint']=='hard':
            if quantity['status']!='known':checks.append({'field':'quantity','status':'unknown','reason':'quantity_unknown'})
            elif any(q!=quantity['value'] for q in quantities.values()):checks.append({'field':'quantity','status':'fail','reason':'quantity_mismatch'})
        zone=slots.get('shipping_zone')
        if zone and zone['status']=='known' and shipping_zone_id is not None and zone['value']!=shipping_zone_id:
            checks.append({'field':'shipping_zone','status':'fail','reason':'shipping_zone_conflicts_profile'})
        kind=slots.get('product_type',{}).get('value')
        if kind is not None:
            subset=deepcopy(wf);subset['offers']=offers
            r=recommend(subset,profile,conv)
            choice=next((c for c in r['choices']+r['rejected'] if set(c['offer_ids'])=={o['id'] for o in offers}),None)
            if choice is None:checks.append({'field':'selection','status':'fail','reason':'selection_conflicts_needs'})
            else:
                for check in choice['checks']:
                    if check['hard'] and check['field'] not in {'budget','stock'}:
                        checks.append({'field':check['field'],'status':check['status'],
                            'reason':'hard_constraint_failed' if check['status']=='fail' else 'compatibility_unknown' if check['status']=='unknown' else 'constraint_pass',
                            'explanation':check['reason'],'refs':check['refs']})
        for o in offers:
            if not o['active']:checks.append({'field':'active','status':'fail','reason':'offer_inactive'})
            if o['stock_basis']!='sellable':checks.append({'field':'stock','status':'unknown','reason':'stock_basis_unknown'})
        return checks

    def make(self,data,cid,selection,ctx,*,previous=None):
        wf,conv,profile=self.scope(data,cid);at=self.time();expiry=self.deadline(at)
        quantities=selection['quantities'];ids=selection['offer_ids']
        if len(set(ids))!=len(ids) or set(quantities)!=set(ids):raise QuoteError('quote_quantities_must_match_selection')
        offers=[next((o for o in wf['offers'] if o['id']==oid),None) for oid in ids]
        if any(o is None for o in offers):raise QuoteError('offer_not_found',404)
        facts={f['id']:f for f in wf['facts']}
        lines=[{'offer_id':o['id'],'offer_version':o['version'],'quantity':quantities[o['id']],
                'unit_price_vnd':o['price_vnd']['value'] if o['price_vnd']['status']=='known' else None} for o in offers]
        money_lines=[{'unit_price_vnd':l['unit_price_vnd'],'quantity':l['quantity'],
                      'stock':o['stock']['value'] if o['stock']['status']=='known' else None} for l,o in zip(lines,offers)]
        zone_id=ctx['shipping_zone_id'];zone=next((z for z in wf['shipping'] if z['id']==zone_id),None)
        if zone_id is not None and zone is None:raise QuoteError('shipping_zone_not_found',404)
        fee=zone['fee_vnd']['value'] if zone and zone['fee_vnd']['status']=='known' else None
        promo=next((p for p in wf['promotions'] if p['id']==selection['promotion_id']),None)
        if selection['promotion_id'] is not None and promo is None:raise QuoteError('promotion_not_found',404)
        active=self.policies(wf,at);tax=wf['shop']['prices_include_tax'];other=wf['shop']['other_charges_vnd']
        slots=profile['slots'];budget=slots.get('budget_vnd',{})
        result=calculate(money_lines,shipping_vnd=fee,promotion=promo['spec'] if promo else None,context=ctx['context'],
            tax_included=tax['value'] if tax['status']=='known' else None,
            other_charges_vnd=other['value'] if other['status']=='known' else None,
            budget_vnd=budget.get('value') if budget.get('status')=='known' else None,
            hard_budget=budget.get('constraint')=='hard',budget_scope=slots.get('budget_scope',{}).get('value'),
            budget_comparison=slots.get('budget_comparison',{}).get('value','lte'),at=at.isoformat(),expires_at=expiry.isoformat())
        checks=self.constraints(wf,conv,profile,offers,quantities,zone_id)
        reasons=list(result['reasons']);blocked=result['status']=='blocked'
        for check in checks:
            if check['status']!='pass':
                if check['reason'] not in reasons:reasons.append(check['reason'])
                blocked|=check['status']=='fail'
        if budget.get('constraint')=='hard' and budget.get('status')!='known':reasons.append('hard_budget_unknown')
        topics={p['topic'] for p in active}
        if not {'shipping','tax','stock','payment'}.issubset(topics):reasons.append('required_policy_missing');blocked=True
        if zone and zone['policy_id'] not in {p['id'] for p in active if p['topic']=='shipping'}:
            reasons.append('shipping_policy_changed');blocked=True
        device_id=slots.get('device_id',{}).get('value')
        relevant_facts=[facts[o['product_id']] for o in offers]+([facts[device_id]] if device_id in facts else [])
        governed=[wf['shop']]+offers+relevant_facts+active+([promo] if promo else [])+([zone] if zone else [])
        fixture=selection['allow_synthetic_fixture'] and data['demo'] and wf['shop']['origin']=='synthetic' and all(r['origin']=='synthetic' for r in governed)
        approved=wf['shop']['origin']=='shop' and all(r['origin']=='shop' and r['review']['status']=='approved' for r in governed)
        policy_mode='synthetic_fixture_not_human_reviewed' if fixture else 'reviewed_shop' if approved else 'review_required'
        if not fixture and not approved:reasons.append('policy_review_required');blocked=True
        status='stale' if at>=expiry else 'blocked' if blocked else 'needs_clarification' if reasons else 'ready_for_draft'
        hard_slots={k:v for k,v in slots.items() if k in NEED_FIELDS}
        # Profile identity/audit/time are not business changes by themselves.
        need_values={k:{f:v.get(f) for f in ('value','status','constraint','alternatives')} for k,v in hard_slots.items()}
        dependencies={'offers':offers,'facts':relevant_facts,'policies':active,'promotion':promo,'zone':zone,
            'context_version':ctx['version'],'context':ctx['context'],'shipping_zone_id':zone_id,'needs':need_values,
            'tax':tax,'other_charges':other,'quantities':quantities,'policy_mode':policy_mode,
            'eligibility_effect':{'decision':result['promotion_decision'],'discount_vnd':result['discount_vnd']},'checks':checks}
        # Keep historical fingerprints byte-compatible once all input is processed.
        pending=pending_message_ids(wf,conv)
        if pending:dependencies['pending_message_ids']=pending
        snapshot={'offer_snapshots':deepcopy(offers),'fact_snapshots':deepcopy(relevant_facts),'policy_snapshots':deepcopy(active),
            'promotion_snapshot':deepcopy(promo),'context_snapshot':deepcopy(ctx),'need_slots':deepcopy(hard_slots),
            'shipping_snapshot':deepcopy(zone),'prices_include_tax':deepcopy(tax),'other_charges':deepcopy(other),
            'money':deepcopy(result),'constraint_checks':checks,'policy_mode':policy_mode,'basis':'items_subtotal',
            'calculated_at':at.isoformat(),'limitations':['Draft only; no stock reserved, payment, redemption or outbound sending.',
                'Synthetic fixture execution is not human policy approval.' if fixture else 'No automatic exceptions or refunds.']}
        source_ids=set(ctx['source_ids'])|set(wf['shop']['source_ids'])
        for obj in governed+([zone] if zone else []):source_ids.update(obj['source_ids'])
        qid=identifier('quote')
        q=record(qid,wf['shop']['id'],next(iter(source_ids)),wf['shop']['origin'])|{
            'source_ids':sorted(source_ids),'conversation_id':cid,'customer_id':conv['customer_id'],'profile_id':profile['id'],
            'profile_revision':profile['revision'],'version':previous['version']+1 if previous else 1,'status':status,
            'created_at':at.isoformat(),'expires_at':expiry.isoformat(),'lines':lines,'policy_ids':[p['id'] for p in active],
            'promotion_id':promo['id'] if promo else None,'promotion_version':promo['version'] if promo else None,
            'policy_versions':{p['id']:p['version'] for p in active},'policy_snapshots':deepcopy(active),
            'eligibility_context':{**ctx['context'],'currency':'VND','amount_vnd':result['subtotal_vnd'],'at':at.isoformat()},
            'input_versions':{**{o['id']:o['version'] for o in offers},**{p['id']:p['version'] for p in active},
                **({promo['id']:promo['version']} if promo else {}),**({zone['id']:zone['version']} if zone else {}),
                profile['id']:profile['revision'],ctx['id']:ctx['version']},
            'subtotal_vnd':result['subtotal_vnd'],'shipping_vnd':fee,'discount_vnd':result['discount_vnd'],'payable_vnd':result['payable_vnd'],
            'other_charges_vnd':other['value'] if other['status']=='known' else None,'reasons':list(dict.fromkeys(reasons)),
            'series_id':previous.get('series_id') or previous['id'] if previous else qid,
            'replaces_quote_id':previous['id'] if previous else None,'recommendation_id':selection.get('recommendation_id'),
            'context_id':ctx['id'],'shipping_zone_id':zone_id,'allow_synthetic_fixture':selection['allow_synthetic_fixture'],
            'input_fingerprint':digest(dependencies),'snapshot_hash':digest(snapshot),'snapshot':snapshot,'stock_reserved':False}
        return q

    def selection(self,q):
        return {'offer_ids':[l['offer_id'] for l in q['lines']],'quantities':{l['offer_id']:l['quantity'] for l in q['lines']},
                'promotion_id':q['promotion_id'],'allow_synthetic_fixture':q['allow_synthetic_fixture'],'recommendation_id':q['recommendation_id']}

    def context(self,wf,q):
        ctx=next((c for c in wf.get('quote_contexts',[]) if c['id']==q['context_id']),None)
        if ctx is None:raise QuoteError('quote_context_missing')
        return ctx

    def diff(self,old,new):
        changes=[]
        for key in ('subtotal_vnd','shipping_vnd','discount_vnd','other_charges_vnd','payable_vnd','status','reasons','policy_versions'):
            if old.get(key)!=new.get(key):changes.append({'field':key,'before':old.get(key),'after':new.get(key)})
        if old['lines']!=new['lines']:changes.append({'field':'lines','before':old['lines'],'after':new['lines']})
        # Business changes still require review when the resulting money is equal.
        for field in ('offer_snapshots','promotion_snapshot','shipping_snapshot','context_snapshot','need_slots',
                      'prices_include_tax','other_charges','constraint_checks','policy_mode'):
            before=old['snapshot'].get(field);after=new['snapshot'].get(field)
            if before!=after:changes.append({'field':field,'before':before,'after':after})
        if self.time()>=parse_timestamp(old['expires_at']):
            changes.append({'field':'expires_at','before':old['expires_at'],'after':new['expires_at']})
        delta=new['payable_vnd']-old['payable_vnd'] if new['payable_vnd'] is not None and old['payable_vnd'] is not None else None
        return {'changes':changes,'payable_delta_vnd':delta,'reason':'price_stock_policy_context_or_need_changed_or_expired'}

    def refresh_in_transaction(self,data,cid,q):
        wf=data['workflow'];ctx=self.context(wf,q);selection=ctx.get('selection') or self.selection(q)
        new=self.make(data,cid,selection,ctx,previous=q)
        if q['status']=='stale' or self.time()>=parse_timestamp(q['expires_at']) or q['input_fingerprint']!=new['input_fingerprint']:
            series=q.get('series_id') or q['id']
            prior_versions=[other for other in wf['quotes'] if (other.get('series_id') or other['id'])==series]
            latest=max(prior_versions,key=lambda other:other['version'])
            if latest['id']!=q['id'] and latest['status']!='stale' and self.time()<parse_timestamp(latest['expires_at']) and latest['input_fingerprint']==new['input_fingerprint']:
                return latest,{'previous_quote':deepcopy(q),'diff':self.diff(q,latest),'review_required':True},False
            if len(wf['quotes'])>=600:raise QuoteError('quote_limit_600')
            if latest['id']!=q['id']:new=self.make(data,cid,selection,ctx,previous=latest)
            before=deepcopy(q);q['status']='stale'
            if 'inputs_changed_or_expired' not in q['reasons']:q['reasons'].append('inputs_changed_or_expired')
            wf['quotes'].append(new)
            return new,{'previous_quote':before,'diff':self.diff(before,new),'review_required':True},True
        return q,{'review_required':False,'diff':{'changes':[],'payable_delta_vnd':0}},False

    def create(self,wid,cid,token,raw):
        request=QuoteCreate.model_validate(raw).model_dump(mode='json',exclude_unset=True)
        def op(data):
            wf,conv,profile=self.scope(data,cid)
            self.require_analysis(wf,conv)
            self.version(data,request['expected_version'])
            if len(wf['quotes'])>=600:raise QuoteError('quote_limit_600')
            rec=next((r for r in wf['recommendations'] if r['id']==request['recommendation_id'] and r['conversation_id']==cid),None)
            if rec is None:raise QuoteError('recommendation_not_found',404)
            if rec['profile_id']!=profile['id'] or rec['data_fingerprint']!=data_fingerprint(wf):raise QuoteError('recommendation_stale',409)
            choice=next((c for c in rec['choices']+rec['rejected'] if c['id']==request['choice_id']),None)
            if choice is None:raise QuoteError('choice_not_found',404)
            source_id=identifier('quote_source');at=self.time().isoformat()
            wf['sources'].append({'id':source_id,'origin':wf['shop']['origin'],'locator':'seller_quote_context:'+cid,'observed_at':at,'sha256':None})
            ctx=record(identifier('quote_context'),wf['shop']['id'],source_id,wf['shop']['origin'])|{'conversation_id':cid,
                'customer_id':conv['customer_id'],'version':1,'context':request['context'],'shipping_zone_id':request['shipping_zone_id'],'observed_at':at,'history':[]}
            wf.setdefault('quote_contexts',[]).append(ctx)
            selected={'offer_ids':choice['offer_ids'],'quantities':request['quantities'],'promotion_id':request['promotion_id'],
                'allow_synthetic_fixture':request.get('allow_synthetic_fixture',False),'recommendation_id':rec['id']}
            ctx['selection']=deepcopy(selected)
            q=self.make(data,cid,selected,ctx);wf['quotes'].append(q);self.checked(data,'create_quote')
            q=self.quote(data['workflow'],cid,q['id'])
            return {'quote':q,'review_required':True},True
        return self.mutate(wid,cid,None,token,request,'create',op)

    def revalidate(self,wid,cid,qid,token,raw):
        request=Revalidate.model_validate(raw)
        def op(data):
            wf,conv,_=self.scope(data,cid,require_profile=False);q=self.quote(wf,cid,qid)
            if self.consumed(wf,q):raise QuoteError('quote_already_confirmed',409)
            self.require_analysis(wf,conv)
            self.version(data,request.expected_version)
            q,extra,changed=self.refresh_in_transaction(data,cid,q)
            if changed:
                self.checked(data,'revalidate_quote');q=self.quote(data['workflow'],cid,q['id'])
            return {'quote':q,**extra},changed
        return self.mutate(wid,cid,qid,token,request,'revalidate',op)

    def confirm(self,wid,cid,qid,token,raw):
        request=Confirm.model_validate(raw)
        payload_hash=digest({'operation':'confirm_quote','conversation_id':cid,'quote_id':qid,
            'quote_version':request.quote_version,'acknowledged_snapshot_hash':request.acknowledged_snapshot_hash})
        def op(data):
            wf,conv,_=self.scope(data,cid,require_profile=False)
            receipt=next((r for r in wf.get('quote_idempotency',[]) if r['key']==request.idempotency_key),None)
            if receipt:
                if receipt['payload_hash']!=payload_hash:raise QuoteError('idempotency_payload_conflict',409)
                order=receipt.get('order_snapshot') or next(o for o in wf['orders'] if o['id']==receipt['order_id'])
                return {'order':deepcopy(order),'replayed':True},False
            q=self.quote(wf,cid,qid)
            if self.consumed(wf,q):raise QuoteError('quote_already_confirmed',409)
            self.require_analysis(wf,conv)
            self.version(data,request.expected_version)
            current,extra,changed=self.refresh_in_transaction(data,cid,q)
            if extra.get('review_required'):
                if changed:self.checked(data,'confirm_requires_quote_review');current=self.quote(data['workflow'],cid,current['id'])
                return {'http_status':409,'code':'quote_changed_review_required','quote':current,**extra},changed
            if request.quote_version!=q['version'] or request.acknowledged_snapshot_hash!=q['snapshot_hash']:
                raise QuoteError('quote_acknowledgement_mismatch',409)
            if q['status']!='ready_for_draft':raise QuoteError('quote_not_ready')
            oid=identifier('order');at=self.time().isoformat();snapshot=deepcopy(q)
            offers={o['id']:o for o in q['snapshot']['offer_snapshots']}
            order=record(oid,wf['shop']['id'],q['source_ids'][0],wf['shop']['origin'])|{'source_ids':q['source_ids'],
                'customer_id':q['customer_id'],'kind':'quote_draft','created_at':at,'status':'draft','quote_id':qid,
                'policy_id':next((p['id'] for p in q['policy_snapshots'] if p['topic']=='returns'),None),
                'lines':[{'product_id':offers[l['offer_id']]['product_id'],'quantity':l['quantity'],'unit_price_vnd':l['unit_price_vnd']} for l in q['lines']],
                'payment_status':'not_connected','stock_reserved':False,'events':[{'at':at,'kind':'draft_confirmed','source':'workspace_user'}],
                'quote_snapshot':snapshot,'confirmation_actor':'workspace_user','confirmed_at':at,'amount_basis':'quote_snapshot','payable_vnd':q['payable_vnd']}
            order=Order.model_validate(order).model_dump(mode='json')
            wf['orders'].append(order);q['confirmed_order_id']=oid
            wf.setdefault('quote_confirmations',[]).append({'quote_id':qid,'quote_version':q['version'],'order_id':oid,'at':at,'snapshot_hash':q['snapshot_hash'],'actor':'workspace_user'})
            wf.setdefault('quote_idempotency',[]).append({'key':request.idempotency_key,'payload_hash':payload_hash,'order_id':oid,
                'operation':'confirm_quote','order_snapshot':deepcopy(order)})
            self.checked(data,'confirm_quote_draft')
            order=next(o for o in data['workflow']['orders'] if o['id']==oid)
            return {'order':order,'replayed':False},True
        return self.store.atomic_sales(wid,token=token,operation=op)

    def consumed(self,wf,q):
        series=q.get('series_id') or q['id']
        return next((other for other in wf['quotes'] if other.get('confirmed_order_id') and
            (other.get('series_id') or other['id'])==series),None)

    def compare(self,wid,cid,token,raw):
        request=CompareQuotes.model_validate(raw)
        def op(data):
            wf,conv,_=self.scope(data,cid)
            self.require_analysis(wf,conv)
            self.version(data,request.expected_version)
            originals=[self.quote(wf,cid,qid) for qid in request.quote_ids]
            if len({q.get('series_id') or q['id'] for q in originals})!=len(originals):
                raise QuoteError('comparison_requires_distinct_baskets')
            if any(self.consumed(wf,q) for q in originals):raise QuoteError('quote_already_confirmed',409)
            current=[];changed=False
            for q in originals:
                fresh,extra,mutated=self.refresh_in_transaction(data,cid,q)
                changed|=mutated;current.append((fresh,extra))
            if changed:self.checked(data,'compare_revalidated_quotes')
            baseline=current[0][0];rows=[]
            for q,extra in current:
                comparable=q['status']=='ready_for_draft' and baseline['status']=='ready_for_draft'
                delta=q['payable_vnd']-baseline['payable_vnd'] if comparable else None
                rows.append({'quote':q,'payable_delta_vnd':delta,'comparable':comparable,
                    'direction':None if delta is None else 'increase' if delta>0 else 'decrease' if delta<0 else 'same',
                    'review_required':extra['review_required'],'diff':extra['diff']})
            return {'baseline_quote_id':baseline['id'],'comparisons':rows,'finite_candidates':True,
                'limitations':['Only the selected baskets, with current constraints; no automatic added items or global optimum.']},changed
        return self.mutate(wid,cid,None,token,request,'compare',op)

    def get(self,wid,cid,qid,token):
        if not self.store.authorized(wid,token):raise AuthorizationError('workspace_not_found')
        data=self.store.get(wid);wf,conv,_=self.scope(data,cid,require_profile=False);q=deepcopy(self.quote(wf,cid,qid))
        consumed=self.consumed(wf,q)
        if consumed:
            order=next(o for o in wf['orders'] if o['id']==consumed['confirmed_order_id'])
            return {'quote':deepcopy(consumed),'order':deepcopy(order),'version':data['version']}
        if not q.get('confirmed_order_id') and q.get('input_fingerprint'):
            ctx=self.context(wf,q);current=self.make(data,cid,ctx.get('selection') or self.selection(q),ctx,previous=q)
            if q['input_fingerprint']!=current['input_fingerprint'] or self.time()>=parse_timestamp(q['expires_at']):
                q['status']='stale';q['reasons']=list(dict.fromkeys(q['reasons']+['inputs_changed_or_expired']))
            if pending_message_ids(wf,conv):
                q['status']='stale';q['reasons']=list(dict.fromkeys(q['reasons']+['conversation_analysis_required']))
        order=next((o for o in wf['orders'] if o['id']==q.get('confirmed_order_id')),None)
        return {'quote':q,'order':order,'version':data['version']}

    def edit_context(self,wid,cid,qid,token,raw):
        request=ContextEdit.model_validate(raw).model_dump(mode='json',exclude_unset=True)
        def op(data):
            self.version(data,request['expected_version']);wf,_,_=self.scope(data,cid,require_profile=False);q=self.quote(wf,cid,qid)
            if self.consumed(wf,q):raise QuoteError('quote_already_confirmed',409)
            ctx=self.context(wf,q);previous=deepcopy({k:v for k,v in ctx.items() if k!='history'})
            if request['shipping_zone_id'] is not None and not any(z['id']==request['shipping_zone_id'] for z in wf['shipping']):
                raise QuoteError('shipping_zone_not_found',404)
            ctx['history'].append(previous);ctx.update(context=request['context'],shipping_zone_id=request['shipping_zone_id'],version=ctx['version']+1,observed_at=self.time().isoformat())
            self.checked(data,'edit_quote_context')
            return {'context_version':ctx['version'],'review_required':True},True
        return self.mutate(wid,cid,qid,token,request,'edit_context',op)

    def revise(self,wid,cid,qid,token,raw):
        request=QuoteRevision.model_validate(raw).model_dump(mode='json',exclude_unset=True)
        def op(data):
            wf,conv,_=self.scope(data,cid,require_profile=False);q=self.quote(wf,cid,qid)
            self.require_analysis(wf,conv)
            self.version(data,request['expected_version'])
            series=q.get('series_id') or q['id']
            if any(other.get('confirmed_order_id') and (other.get('series_id') or other['id'])==series for other in wf['quotes']):
                raise QuoteError('quote_already_confirmed',409)
            ctx=self.context(wf,q)
            ctx['history'].append(deepcopy({k:v for k,v in ctx.items() if k!='history'}))
            ctx.update(context=request['context'],shipping_zone_id=request['shipping_zone_id'],version=ctx['version']+1,observed_at=self.time().isoformat())
            selected=self.selection(q);selected.update(quantities=request['quantities'],promotion_id=request['promotion_id'],
                allow_synthetic_fixture=request.get('allow_synthetic_fixture',False));ctx['selection']=selected
            current,extra,_=self.refresh_in_transaction(data,cid,q)
            self.checked(data,'revise_quote_inputs')
            return {'quote':self.quote(data['workflow'],cid,current['id']),**extra},True
        return self.mutate(wid,cid,qid,token,request,'revise',op)

    def demo_event(self,wid,cid,qid,token,raw):
        request=DemoEvent.model_validate(raw)
        def op(data):
            self.version(data,request.expected_version);wf,_,_=self.scope(data,cid,require_profile=False);q=self.quote(wf,cid,qid)
            if not data['demo'] or wf['shop']['origin']!='synthetic':raise QuoteError('synthetic_demo_only')
            sid=identifier('event_source');at=self.time().isoformat()
            wf['sources'].append({'id':sid,'origin':'synthetic','locator':'synthetic_demo_event:'+request.kind,'sha256':None,'observed_at':at})
            if request.kind in {'price','stock'}:
                target=next(o for o in wf['offers'] if o['id']==q['lines'][0]['offer_id'])
                field='price_vnd' if request.kind=='price' else 'stock'
                value=target[field]['value']+10000 if request.kind=='price' and target[field]['value'] is not None else 0 if request.kind=='stock' else None
                if value is None:raise QuoteError('price_unknown')
                target[field].update(value=value,status='known',evidence=[{'source_id':sid,'locator':field}]);target['source_ids'].append(sid)
                target['version']+=1;target['observed_at']=at
            elif request.kind=='policy':
                target=next(p for p in wf['policies'] if p['id'] in q['policy_ids'] and p['topic']=='tax')
                target['version']+=1;target['text']+=' [Synthetic revision]';target['source_ids'].append(sid)
            else:
                if not q['promotion_id']:raise QuoteError('promotion_not_selected')
                target=next(p for p in wf['promotions'] if p['id']==q['promotion_id']);target['version']+=1
                target['spec']['end_at_exclusive']=at;target['source_ids'].append(sid)
            data['catalog_version']+=1
            self.checked(data,'inject_synthetic_quote_event')
            return {'event':request.kind,'review_required':True},True
        return self.mutate(wid,cid,qid,token,request,'demo_event',op)
