"""Read-only business previews with durable, actor-bound inference receipts."""
import asyncio
from datetime import datetime,timedelta,timezone
import json
import time

from pydantic import ValidationError
from app.access_control import commit_identity,identity,PERMISSIONS,AccessError,REQUEST_ACCESS
from app.extraction.models import ExtractionError
from app.operations import recovery_hold_active
from app.sales.ai_context import AIError,build_context,signature,validate_answer
from app.sales.workflow import digest
from app.sales.remote_ai import ZeroGPUBackend


def utc():return datetime.now(timezone.utc)


def initialize(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS sales_ai_requests(
            workspace_id TEXT NOT NULL, request_key TEXT NOT NULL, conversation_id TEXT NOT NULL,
            actor_id TEXT NOT NULL, request_hash TEXT NOT NULL, workspace_version INTEGER NOT NULL,
            started_at TEXT NOT NULL, lease_until TEXT NOT NULL, state TEXT NOT NULL,
            result TEXT, result_hash TEXT, error TEXT, call_id TEXT,
            PRIMARY KEY(workspace_id,request_key));
        CREATE TRIGGER IF NOT EXISTS sales_ai_terminal_immutable BEFORE UPDATE ON sales_ai_requests
            WHEN OLD.state IN ('complete','failed') BEGIN SELECT RAISE(ABORT,'immutable_ai_receipt'); END;
        CREATE TRIGGER IF NOT EXISTS sales_ai_receipt_no_delete BEFORE DELETE ON sales_ai_requests
            BEGIN SELECT RAISE(ABORT,'immutable_ai_receipt'); END;
    ''')


def verify_ai_requests(db):
    exists=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sales_ai_requests'").fetchone()
    if not exists:return {'ai_requests':0}
    count=0
    for row in db.execute('SELECT * FROM sales_ai_requests'):
        project=db.execute('SELECT document FROM projects WHERE id=?',(row['workspace_id'],)).fetchone()
        if not project:raise ValueError('invalid_ai_workspace_join')
        doc=json.loads(project[0])
        if row['conversation_id'] not in {c['id'] for c in doc.get('workflow',{}).get('conversations',[])}:raise ValueError('invalid_ai_conversation_join')
        if row['state'] not in {'running','complete','failed'}:raise ValueError('invalid_ai_request_state')
        if row['state']=='complete':
            run=json.loads(row['result'])
            if digest(run)!=row['result_hash'] or run['workspace_id']!=row['workspace_id'] or run['conversation_id']!=row['conversation_id'] or not run['human_review_required'] or run['sent']:
                raise ValueError('invalid_ai_result')
        elif row['result'] is not None or row['result_hash'] is not None:raise ValueError('invalid_ai_request_state')
        if row['call_id'] and not db.execute('SELECT 1 FROM calls WHERE id=?',(row['call_id'],)).fetchone():raise ValueError('invalid_ai_call_join')
        count+=1
    return {'ai_requests':count}


class SalesAIService:
    def __init__(self,store,backend=None):
        if backend is not None and not getattr(backend,'local_only',False) and not isinstance(backend,ZeroGPUBackend):raise ValueError('local_only_ai_backend_required')
        self.store,self.backend=store,backend
        with store.connect() as db:initialize(db)

    def authorize(self,db,wid,secret,required='read'):
        actor=identity(db,wid,secret)
        if actor is None:raise AIError('workspace_not_found',404)
        if required not in PERMISSIONS[actor['role']]:raise AIError('permission_denied',403)
        if required=='sell':commit_identity(db,wid)
        return actor

    async def status(self):
        if recovery_hold_active(self.store):return {'configured':False,'ready':False,'reason':'recovery_reconciliation_required','local_only':True}
        if self.backend is None:return {'configured':False,'ready':False,'reason':'local_ai_not_configured','local_only':True}
        return await self.backend.status()

    def document(self,db,wid):
        row=db.execute('SELECT document FROM projects WHERE id=?',(wid,)).fetchone()
        if not row:raise AIError('workspace_not_found',404)
        doc=json.loads(row[0])
        if doc.get('kind')!='sales' or 'workflow' not in doc:raise AIError('workflow_0_2_required_use_separate_demo')
        return doc

    def view(self,row,document):
        if row['state']=='failed':return {'state':'failed','error':row['error'],'replayed':True}
        if row['state']=='running':return {'state':'failed','error':'ai_request_expired','replayed':True} if utc()>=datetime.fromisoformat(row['lease_until']) else {'state':'running','replayed':True}
        result=json.loads(row['result'])
        if digest(result)!=row['result_hash']:raise AIError('ai_history_integrity_failed',503)
        stale=result['context_hash']!=signature(document,row['conversation_id']) or utc()>=datetime.fromisoformat(result['valid_until'])
        return {'state':'complete','run':result,'stale':stale,'current_version':document['version'],'replayed':True}

    def get(self,wid,cid,secret):
        with self.store.connect() as db:
            self.authorize(db,wid,secret);doc=self.document(db,wid);signature(doc,cid)
            row=db.execute("SELECT * FROM sales_ai_requests WHERE workspace_id=? AND conversation_id=? AND state='complete' ORDER BY started_at DESC,request_key DESC LIMIT 1",(wid,cid)).fetchone()
            return self.view(row,doc) if row else {'state':'empty'}

    def request(self,wid,key,secret):
        with self.store.connect() as db:
            actor=self.authorize(db,wid,secret);doc=self.document(db,wid)
            row=db.execute('SELECT * FROM sales_ai_requests WHERE workspace_id=? AND request_key=?',(wid,key)).fetchone()
            if not row or row['actor_id']!=(actor['id'] or 'legacy'):raise AIError('ai_request_not_found',404)
            return self.view(row,doc)

    def claim(self,wid,cid,secret,request):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE');actor=self.authorize(db,wid,secret,'sell');doc=self.document(db,wid)
            actor_id=actor['id'] or 'legacy';key=request.idempotency_key
            request_hash=digest({'cid':cid,'version':request.expected_version,'actor':actor_id})
            old=db.execute('SELECT * FROM sales_ai_requests WHERE workspace_id=? AND request_key=?',(wid,key)).fetchone()
            if old:
                if old['actor_id']!=actor_id or old['request_hash']!=request_hash:raise AIError('ai_request_identity_or_payload_conflict',409)
                return self.view(old,doc),None,None
            if doc['version']!=request.expected_version:raise AIError('stale_workspace_version',409)
            if db.execute('SELECT COUNT(*) FROM sales_ai_requests WHERE workspace_id=?',(wid,)).fetchone()[0]>=2000:raise AIError('ai_request_limit_2000')
            snapshot=build_context(doc,cid);at=utc()
            db.execute('INSERT INTO sales_ai_requests VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (wid,key,cid,actor_id,request_hash,request.expected_version,at.isoformat(),(at+timedelta(seconds=180)).isoformat(),'running',None,None,None,None))
            return None,snapshot,doc['workflow']

    def finish(self,wid,key,secret,*,run=None,error=None,call_id=None):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE');self.authorize(db,wid,secret,'sell');doc=self.document(db,wid)
            db.execute("UPDATE sales_ai_requests SET state=?,result=?,result_hash=?,error=?,call_id=? WHERE workspace_id=? AND request_key=? AND state='running'",
                ('complete' if run else 'failed',json.dumps(run,ensure_ascii=False) if run else None,digest(run) if run else None,error,call_id,wid,key))
            row=db.execute('SELECT * FROM sales_ai_requests WHERE workspace_id=? AND request_key=?',(wid,key)).fetchone()
            return self.view(row,doc)

    async def generate(self,wid,cid,secret,request):
        if recovery_hold_active(self.store):raise AIError('recovery_reconciliation_required',503)
        if self.backend is None:raise AIError('local_ai_not_configured',503)
        replay,snapshot,workflow=self.claim(wid,cid,secret,request)
        if replay is not None:return replay
        call_id=None;completion=None;started=time.perf_counter()
        try:
            # Recheck a restore hold immediately before any model call.
            if recovery_hold_active(self.store):raise AIError('recovery_reconciliation_required',503)
            call_id=self.store.reserve(provider=self.backend.provider,model=self.backend.model,model_result=self.backend.model_result,
                prompt_hash=digest(snapshot['prompt']),maximum_microusd=0)
            async with asyncio.timeout(95):
                completion=await self.backend.complete(snapshot['prompt'],schema=snapshot['schema'],max_output_tokens=1024,timeout_s=90)
            if completion.status!='complete':raise AIError('local_model_truncated')
            answer=validate_answer(json.loads(completion.text),snapshot,workflow)
            call=self.store.settle(call_id,status='sales_ai_success',latency_ms=int((time.perf_counter()-started)*1000),
                input_tokens=completion.input_tokens,output_tokens=completion.output_tokens,actual_microusd=0)
            at=utc()
            actor=(REQUEST_ACCESS.get() or {}).get('actor') or {}
            run={'workspace_id':wid,'conversation_id':cid,'workspace_version':request.expected_version,
                 'author':{k:actor.get(k) for k in ('id','credential_id','name','role','managed')},
                 'context_hash':snapshot['context_hash'],'created_at':at.isoformat(),
                 'valid_until':min(at+timedelta(minutes=15),datetime.fromisoformat(snapshot['valid_until'])).isoformat(),
                 'source_cards':snapshot['context']['source_cards'],'sources':snapshot.get('sources',[]),
                 'origin':snapshot['context']['origin'],'omitted_records':snapshot['context']['omitted_records'],
                 'provider':self.backend.provider,'model':self.backend.model,'model_result':self.backend.model_result,
                 'model_fingerprint':self.backend.fingerprint(),'call':call.model_dump(mode='json'),**answer}
            run['prompt_version']='sales-assist-a1.5';run['schema_hash']=digest(snapshot['schema'])
            run['timing']={k:getattr(completion,k,None) for k in ('load_ms','prompt_ms','generation_ms')}
            return self.finish(wid,request.idempotency_key,secret,run=run,call_id=call_id)|{'replayed':False}
        except (AIError,ExtractionError,ValidationError,ValueError,TimeoutError) as exc:
            code=exc.code if isinstance(exc,(AIError,ExtractionError)) else 'local_model_timeout' if isinstance(exc,TimeoutError) else 'ai_invalid_response'
            if call_id:self.store.settle(call_id,status=code,latency_ms=int((time.perf_counter()-started)*1000),
                input_tokens=completion.input_tokens if completion else None,output_tokens=completion.output_tokens if completion else None,
                actual_microusd=0 if completion else None)
            return self.finish(wid,request.idempotency_key,secret,error=code,call_id=call_id)|{'replayed':False}
        except asyncio.CancelledError:
            if call_id:self.store.settle(call_id,status='sales_ai_cancelled_usage_unknown',latency_ms=int((time.perf_counter()-started)*1000))
            self.finish(wid,request.idempotency_key,secret,error='ai_request_cancelled',call_id=call_id)
            raise
        except AccessError:raise
        except Exception:
            if call_id:self.store.settle(call_id,status='local_ai_internal_error',latency_ms=int((time.perf_counter()-started)*1000))
            return self.finish(wid,request.idempotency_key,secret,error='local_ai_internal_error',call_id=call_id)|{'replayed':False}
