"""Durable conversation/profile/recommendation workflow. Seller Bearer auth stays at API."""
from copy import deepcopy
from app.extraction.models import ExtractionError
from app.sales.consult_models import valid_value
from app.sales.conversation_state import pending_message_ids
from app.sales.data_adapter import record
from app.sales.need_proposal import NeedProposalClient
from app.sales.need_rules import rebuild,suspicious,extract,questions_before_messages
from app.sales.recommendations import recommend,data_fingerprint
from app.sales.workflow import digest,validate_workflow
from app.services.projects import identifier,now,ReviewError
from app.storage.sqlite import ConflictError

DEPENDENCIES={'device_id','product_type','use_case','has_cable','owned_cable','budget_vnd','budget_scope','budget_comparison','quantity','shipping_zone','stopped'}


class ConsultationService:
    def __init__(self,store,backend=None):
        self.store=store;self.proposals=NeedProposalClient(store,backend,timeout_s=getattr(backend,'timeout_s',15))

    def load(self,wid,expected_version=None):
        data=self.store.get(wid)
        if not data or data.get('kind')!='sales':raise KeyError('workspace_not_found')
        if 'workflow' not in data:raise ReviewError('workflow_0_2_required_use_separate_demo')
        if expected_version is not None and data['version']!=expected_version:raise ConflictError('stale_workspace_version')
        return data

    def conv(self,data,cid):
        found=next((c for c in data['workflow']['conversations'] if c['id']==cid),None)
        if not found:raise KeyError('conversation_not_found')
        return found

    def latest(self,wf,cid):
        return next((p for p in reversed(wf['profiles']) if p['conversation_id']==cid),None)

    def save(self,data,event):
        wf,errors=validate_workflow(data['workflow'])
        if errors:raise ReviewError('invalid_workflow_state')
        data['workflow']=wf
        data['audit'].append({'kind':event,'at':now(),'actor':'workspace_user'})
        data['version']=self.store.put(data['id'],data,expected_version=data['version'])
        return data

    def index(self,wid):
        data=self.load(wid);wf=data['workflow']
        return {'id':wid,'name':data['name'],'version':data['version'],'demo':data['demo'],
                'ai_configured':self.proposals.backend is not None,
                'customers':[{'id':c['id'],'name':c['name']} for c in wf['customers']],
                'conversations':[{'id':c['id'],'customer_id':c['customer_id'],'last_message':c['messages'][-1]['text']} for c in wf['conversations']]}

    def view(self,wid,cid):
        data=self.load(wid);wf=data['workflow'];conv=self.conv(data,cid);profile=self.latest(wf,cid)
        latest=next((r for r in reversed(wf.get('recommendations',[])) if r['conversation_id']==cid),None)
        pending=pending_message_ids(wf,conv)
        result=deepcopy(latest)
        if result:result['stale']=bool(pending) or result['profile_id']!=(profile or {}).get('id') or result['data_fingerprint']!=data_fingerprint(wf)
        return {'workspace_id':wid,'version':data['version'],'conversation':conv,'profile':profile,
                'profile_history':[p for p in wf['profiles'] if p['conversation_id']==cid], 'recommendation':result,
                'ai_configured':self.proposals.backend is not None,'quote_service_ready':True,
                'analysis_pending':bool(pending),'pending_message_ids':pending}

    def validate_slot_ids(self,wf,field,value,status):
        if not valid_value(field,value,status):raise ReviewError('invalid_slot_value')
        if status=='known' and field=='device_id' and not any(f['id']==value and f['entity_type']=='device' for f in wf['facts']):raise ReviewError('device_not_in_workspace')
        if status=='known' and field=='shipping_zone' and not any(z['id']==value for z in wf['shipping']):raise ReviewError('shipping_zone_not_in_workspace')

    def append(self,wid,cid,request,*,customer_id=None,correction=False):
        data=self.load(wid);wf=data['workflow'];payload={k:v for k,v in request.items() if k not in {'expected_version','mode'}}
        receipt=digest(payload)
        if cid is None:
            # New-conversation retry uses the first message ID + customer, scoped to this workspace.
            existing=next((c for c in wf['conversations'] if c['customer_id']==customer_id and any(m['id']==request['message_id'] for m in c['messages'])),None)
            if existing:cid=existing['id']
        conv=self.conv(data,cid) if cid else None
        if conv:
            old=next((m for m in conv['messages'] if m['id']==request['message_id']),None)
            if old:
                if old.get('request_hash')!=receipt:raise ConflictError('message_id_payload_conflict')
                return data,conv,True
        if data['version']!=request['expected_version']:raise ConflictError('stale_workspace_version')
        if conv is None:
            if not any(c['id']==customer_id for c in wf['customers']):raise KeyError('customer_not_found')
            if len(wf['conversations'])>=200:raise ReviewError('conversation_limit_200')
            cid=identifier('conv');sid=identifier('source')
            wf['sources'].append({'id':sid,'origin':wf['shop']['origin'],'locator':'seller_desk:'+cid,'sha256':None,'observed_at':now()})
            conv=record(cid,wf['shop']['id'],sid,wf['shop']['origin'])|{'customer_id':customer_id,'order_id':None,'messages':[]}
            wf['conversations'].append(conv)
        if len(conv['messages'])>=300:raise ReviewError('message_limit_300')
        live_source=next((s for s in wf['sources'] if s['id'] in conv['source_ids'] and s['locator']=='seller_desk:'+conv['id']),None)
        if live_source is None:
            live_source={'id':'live_'+digest(conv['id'])[:24],'origin':wf['shop']['origin'],'locator':'seller_desk:'+conv['id'],
                         'sha256':None,'observed_at':now()}
            wf['sources'].append(live_source);conv['source_ids'].append(live_source['id'])
        if correction:
            self.validate_slot_ids(wf,request['field'],request['value'],request['status'])
            text='Nhân viên xác nhận '+request['field']+': '+str(request['value'])+'. '+request['note']
            confirmed={request['field']:{k:request[k] for k in ('value','status','constraint')}}
            role='staff'
        else:text=request['text'];confirmed={};role=request['role']
        conv['messages'].append({'id':request['message_id'],'role':role,'text':text,'at':request.get('at') or now(),
            'received_at':now(),'source_id':live_source['id'],'request_hash':receipt,'confirmed_updates':confirmed})
        return self.save(data,'record_conversation_message'),conv,False

    async def process(self,wid,cid,*,mode='rules',expected_version=None,manual=False):
        data=self.load(wid,expected_version);wf=data['workflow'];conv=self.conv(data,cid);prior=self.latest(wf,cid)
        if len(wf['profiles'])>=600 or len(wf.get('recommendations',[]))>=600:raise ReviewError('consultation_history_limit_600')
        metadata={'mode':'manual' if manual else 'rules','calls':[],'pending_fields':[]};last=conv['messages'][-1]
        if mode=='ai' and last['role'] in {'customer','staff'} and not last.get('confirmed_updates'):
            try:
                metadata=await self.proposals.propose(conv,wf,prior)
                # A concurrent edit wins; provider output may not overwrite newer state.
                self.load(wid,data['version'])
                for u in metadata['updates']:self.validate_slot_ids(wf,u['field'],u['value'],u['status'])
                required={u['field'] for u in extract(last,wf)}
                missing=required-{u['field'] for u in metadata['updates']}
                if metadata['pending_fields']:
                    metadata['pending_fields']=sorted(set(metadata['pending_fields'])|missing)
                    metadata.update(mode='fallback',model_error='proposal_requires_review')
                elif missing:
                    metadata.update(mode='fallback',model_error='proposal_incomplete',pending_fields=sorted(missing))
                else:last['proposal_updates']=metadata['updates']
            except ExtractionError as exc:
                metadata={'mode':'fallback','model_error':exc.code,'calls':exc.calls,'pending_fields':[]}
        history=questions_before_messages(conv,wf)
        slots=rebuild(conv,wf,history)
        for field,slot in slots.items():self.validate_slot_ids(wf,field,slot['value'],slot['status'])
        old=(prior or {}).get('slots',{})
        def business(s):return {k:s.get(k) for k in ('value','status','constraint','alternatives')}
        changed=[k for k,v in slots.items() if k not in old or business(v)!=business(old[k])]
        for field,s in slots.items():
            s['supersedes_revision']=prior['revision'] if prior and field in changed else old.get(field,{}).get('supersedes_revision')
        revision=(prior or {}).get('revision',0)+1
        p=record(identifier('profile'),wf['shop']['id'],conv['source_ids'][0],wf['shop']['origin'])|{
            'source_ids':list(conv['source_ids']),
            'conversation_id':cid,'customer_id':conv['customer_id'],'revision':revision,'slots':slots,
            'previous_profile_id':prior['id'] if prior else None,'revised_at':now(),'changed_fields':changed,
            'through_message_id':last['id'],'invalidated_quote_ids':[]}
        if set(changed)&DEPENDENCIES:
            for quote in wf['quotes']:
                if quote['conversation_id']==cid and quote['status']!='stale' and not quote.get('confirmed_order_id'):
                    quote['status']='stale';quote['reasons'].append('need_profile_changed');p['invalidated_quote_ids'].append(quote['id'])
        if changed or prior is None:
            wf['profiles'].append(p)
        else:
            p=prior;revision=prior['revision']
        r=record(identifier('recommendation'),wf['shop']['id'],conv['source_ids'][0],wf['shop']['origin'])|{
            'source_ids':list(conv['source_ids']),
            'conversation_id':cid,'customer_id':conv['customer_id'],'profile_id':p['id'],'profile_revision':revision,
            'trigger_message_id':last['id'],'created_at':now(),'data_fingerprint':data_fingerprint(wf),
            'changed_fields':changed,
            **{k:v for k,v in metadata.items() if k!='updates'},**recommend(wf,p,conv)}
        if suspicious(last['text']):r['warnings'].append('Tin chứa chỉ dẫn trái policy; không dùng để cập nhật facts hoặc trạng thái thanh toán.')
        if metadata['pending_fields']:r['warnings'].append('Một số đề xuất chưa đủ bằng chứng ngữ nghĩa; người bán cần kiểm tra và xác nhận thủ công.')
        wf.setdefault('recommendations',[]).append(r)
        if changed or prior is None:
            data.setdefault('business_versions',{})['profiles']=data.get('business_versions',{}).get('profiles',0)+1
        self.save(data,'derive_need_profile')
        return self.view(wid,cid)

    async def turn(self,wid,cid,request,*,customer_id=None,correction=False):
        data,conv,replay=self.append(wid,cid,request,customer_id=customer_id,correction=correction)
        if replay and any(r['conversation_id']==conv['id'] and r['trigger_message_id']==request['message_id'] for r in data['workflow'].get('recommendations',[])):
            return self.view(wid,conv['id'])|{'replayed':True}
        return await self.process(wid,conv['id'],mode=request.get('mode','rules'),expected_version=data['version'],manual=correction)
