import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
from datetime import datetime,timedelta,timezone
import unittest

import httpx
from fastapi.testclient import TestClient
from app.main import create_app
from app.access_control import AccessService
from app.access_api import EnableAccess,GrantAccess,RevokeAccess
from app.extraction.models import ExtractionError
from app.operations import backup_database,restore_database,verify_database
from app.sales.ai_context import AIError,build_context,validate_answer
from app.sales.ai_models import AssistRequest
from app.sales.data_adapter import starter_bundle
from app.sales.importer import commit,preview
from app.sales.local_ai import LocalSalesBackend
from app.storage.sqlite import SQLiteStore
from ai_fixtures import LocalAIFake


class SalesAITests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.path=Path(temp.name)
        self.store=SQLiteStore(self.path/'ai.sqlite3');self.backend=LocalAIFake();self.secret='synthetic_ai_secret_'*3
        bundle=starter_bundle();imported=commit(self.store,bundle,name='Invented AI fixture',import_key='ai_fixture',token=self.secret,preview_digest=preview(bundle)['digest'])
        self.wid=imported['workspace_id'];self.base='/api/sales/'+self.wid;self.headers={'Authorization':'Bearer '+self.secret}
        self.app=create_app(store=self.store,provider=None,local_ai_backend=self.backend);self.client=TestClient(self.app);self.addCleanup(self.client.close)
        response=self.client.post(self.base+'/consult',headers=self.headers,json={'expected_version':1,'customer_id':'customer_demo_1','message_id':'ai_message','text':'Mình cần bộ sạc gọn để bỏ túi đi học, tối đa 100k mỗi món.','mode':'rules'})
        self.assertEqual(response.status_code,200,response.text);data=response.json();self.cid=data['conversation']['id'];self.version=data['version']
        self.url=self.base+'/ai/assist/'+self.cid;self.body={'expected_version':self.version,'idempotency_key':'ai_request'}
    def generate(self,body=None,headers=None):return self.client.post(self.url,headers=headers or self.headers,json=body or self.body)
    def test_generation_is_real_model_labeled_preview_without_business_mutation(self):
        before=self.store.get(self.wid);r=self.generate();self.assertEqual(r.status_code,200,r.text);result=r.json()
        self.assertEqual(result['state'],'complete');self.assertFalse(result['run']['model_result']);self.assertTrue(result['run']['human_review_required']);self.assertFalse(result['run']['sent'])
        self.assertEqual(self.store.get(self.wid),before);self.assertEqual(len(self.backend.prompts),1)
        self.assertEqual(result['run']['call']['charge_microusd'],0);self.assertEqual(verify_database(self.store.path)['ai_requests'],1)
    def test_local_need_proposal_uses_source_constraints_without_fallback(self):
        response=self.client.post(self.base+'/consult/'+self.cid+'/messages',headers=self.headers,json={
            'expected_version':self.version,'message_id':'local_needs','text':'Mình dùng thiết bị mẫu C.','mode':'ai'})
        self.assertEqual(response.status_code,200,response.text);detail=response.json()
        self.assertEqual(detail['recommendation']['mode'],'test_double');self.assertIsNone(detail['recommendation'].get('model_error'))
        slot=detail['profile']['slots']['device_id'];self.assertEqual(slot['value'],'device_c');self.assertEqual(slot['constraint'],'hard')
        self.assertEqual(slot['evidence'],[{'message_id':'local_needs','start':0,'end':25}])
    def test_draft_reuses_current_checked_question_and_labels_its_basis(self):
        result=self.generate().json();self.assertEqual(result['state'],'complete')
        question=self.client.get(self.base+'/consult/'+self.cid,headers=self.headers).json()['recommendation']['question']['text']
        run=result['run'];self.assertEqual(run['reply'],question);self.assertEqual(run['next_question'],question)
        self.assertEqual(run['reply_basis'],'clarification');self.assertTrue(any(c['kind']=='decision' and c['id'] in run['citations'] for c in run['source_cards']))
    def test_lost_response_replay_survives_new_app_without_repeating_inference(self):
        first=self.generate().json();self.assertEqual(first['state'],'complete')
        with TestClient(create_app(store=SQLiteStore(self.store.path),provider=None,local_ai_backend=self.backend)) as client:
            repeated=client.post(self.url,headers=self.headers,json=self.body).json()
        self.assertTrue(repeated['replayed']);self.assertEqual(repeated['run'],first['run']);self.assertEqual(len(self.backend.prompts),1)
    def test_same_nonce_different_payload_rejected_before_provider(self):
        self.generate();r=self.generate(self.body|{'expected_version':self.version+1});self.assertEqual(r.status_code,409);self.assertEqual(len(self.backend.prompts),1)
    def test_source_change_while_model_runs_returns_stale_preview(self):
        def change():
            doc=self.store.get(self.wid);doc['workflow']['offers'][0]['active']=False;self.store.put(self.wid,doc,expected_version=doc['version'])
        self.backend.after=change;r=self.generate();self.assertEqual(r.status_code,200,r.text);self.assertTrue(r.json()['stale'])
    def test_invalid_source_quote_is_failed_receipt_without_repeated_call(self):
        self.backend.bad_quote=True;before=self.store.get(self.wid);first=self.generate().json();second=self.generate().json()
        self.assertEqual(first['state'],'failed');self.assertEqual(first['error'],'ai_invalid_suggestion_evidence');self.assertEqual(second['state'],'failed');self.assertEqual(len(self.backend.prompts),1);self.assertEqual(before,self.store.get(self.wid))
    def test_invented_money_and_action_claims_are_blocked(self):
        for n,text in enumerate(('Giá là 999k.','Tổng phải trả 1,5 triệu đồng.','Shop đã thanh toán đơn giúp bạn.')):
            self.backend.reply=text;result=self.generate(self.body|{'idempotency_key':'bad_'+str(n)}).json()
            self.assertEqual(result['state'],'failed',result);self.assertIn(result['error'],{'ai_unsupported_amount','ai_unsupported_action_claim','ai_final_total_without_quote'})
    def test_prompt_excludes_contact_fields_other_customers_and_unsent_drafts(self):
        doc=self.store.get(self.wid);doc['workflow']['customers'][0]['phone']='0912345678';doc['workflow']['customers'][0]['email']='private-ai@example.test'
        self.store.put(self.wid,doc,expected_version=doc['version']);self.body['expected_version']+=1
        result=self.generate().json();self.assertEqual(result['state'],'complete',result)
        prompt=json.dumps(self.backend.prompts[-1],ensure_ascii=False);self.assertNotIn('0912345678',prompt);self.assertNotIn('private-ai@example.test',prompt);self.assertNotIn('customer_demo_2',prompt)
    def test_unauthorized_and_viewer_cannot_generate(self):
        self.assertEqual(self.client.post(self.url,json=self.body).status_code,404)
        access=AccessService(self.store);owner='ai_owner_secret_'*4;viewer='ai_viewer_secret_'*4
        access.enable(self.wid,self.secret,EnableAccess(expected_workspace_version=self.version,owner_name='Invented owner',credential_hash=hashlib.sha256(owner.encode()).hexdigest(),idempotency_key='enable_ai',acknowledged_legacy_key_disabled=True))
        access.grant(self.wid,owner,GrantAccess(expected_access_version=1,name='Invented viewer',role='viewer',credential_hash=hashlib.sha256(viewer.encode()).hexdigest(),expires_at=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat(),idempotency_key='ai_viewer'))
        r=self.generate(headers={'Authorization':'Bearer '+viewer});self.assertEqual(r.status_code,403);self.assertEqual(len(self.backend.prompts),0)
    def test_concurrent_same_nonce_gets_processing_and_one_provider_call(self):
        async def check():
            self.backend.entered=asyncio.Event();self.backend.block=asyncio.Event()
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='http://test') as client:
                task=asyncio.create_task(client.post(self.url,headers=self.headers,json=self.body))
                await self.backend.entered.wait();second=await client.post(self.url,headers=self.headers,json=self.body)
                self.assertEqual(second.status_code,202,second.text);self.assertEqual(len(self.backend.prompts),1)
                self.backend.block.set();first=await task;self.assertEqual(first.json()['state'],'complete')
        asyncio.run(check())
    def test_receipts_cannot_be_rewritten_or_deleted(self):
        self.generate()
        for sql in ("UPDATE sales_ai_requests SET error='changed'",'DELETE FROM sales_ai_requests'):
            with self.assertRaises(sqlite3.IntegrityError):
                with self.store.connect() as db:db.execute(sql)
    def test_backup_restore_preserves_draft_and_hold_prevents_new_inference(self):
        first=self.generate().json();snapshot=self.path/'backup.sqlite3';restored=self.path/'restore.sqlite3'
        backup_database(self.store.path,snapshot);restore_database(snapshot,restored)
        with TestClient(create_app(store=SQLiteStore(restored),provider=None,local_ai_backend=self.backend)) as client:
            old=client.get(self.url,headers=self.headers).json();self.assertEqual(old['run'],first['run'])
            blocked=client.post(self.url,headers=self.headers,json=self.body|{'idempotency_key':'after_restore'})
            self.assertEqual(blocked.status_code,503);self.assertFalse(client.get('/api/sales-ai/status').json()['ready'])
        self.assertEqual(len(self.backend.prompts),1);self.assertEqual(verify_database(restored)['ai_requests'],1)
    def test_offline_and_unconfigured_are_explicit(self):
        with TestClient(create_app(store=self.store,provider=None,local_ai_backend=None)) as client:
            self.assertEqual(client.get('/api/sales-ai/status').json()['reason'],'local_ai_not_configured')
            self.assertEqual(client.post(self.url,headers=self.headers,json=self.body).status_code,503)
    def test_explicit_provider_none_does_not_pick_up_real_local_model_from_environment(self):
        from unittest.mock import patch
        with patch.dict('os.environ',{'PROMOTION_SALES_AI_MODEL':'qwen3:4b','PROMOTION_SALES_AI_DIGEST':'a'*64}):
            app=create_app(store=self.store,provider=None)
        self.assertIsNone(app.state.sales_ai.backend);self.assertIsNone(app.state.consultations.proposals.backend)
    def test_oversized_latest_message_is_not_cropped_to_change_meaning(self):
        doc=self.store.get(self.wid);doc['workflow']['conversations'][-1]['messages'][-1]['text']='Không cần sạc nhanh. '*300
        with self.assertRaisesRegex(AIError,'local_context_too_large'):build_context(doc,self.cid)

    def managed(self):
        access=AccessService(self.store);owner='ai_owner_secret_'*4;seller='ai_seller_secret_'*4
        access.enable(self.wid,self.secret,EnableAccess(expected_workspace_version=self.version,owner_name='Same AI name',credential_hash=hashlib.sha256(owner.encode()).hexdigest(),idempotency_key='ai_enable_managed',acknowledged_legacy_key_disabled=True))
        grant=access.grant(self.wid,owner,GrantAccess(expected_access_version=1,name='Same AI name',role='seller',credential_hash=hashlib.sha256(seller.encode()).hexdigest(),expires_at=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat(),idempotency_key='ai_grant_seller'))
        return access,owner,seller,grant
    def test_same_name_members_cannot_replay_each_others_request(self):
        _,owner,seller,_=self.managed()
        first=self.generate(headers={'Authorization':'Bearer '+owner});self.assertEqual(first.json()['state'],'complete')
        second=self.generate(headers={'Authorization':'Bearer '+seller});self.assertEqual(second.status_code,409)
        read=self.client.get(self.base+'/ai/requests/ai_request',headers={'Authorization':'Bearer '+seller});self.assertEqual(read.status_code,404);self.assertEqual(len(self.backend.prompts),1)
    def test_revoked_key_cannot_receive_model_result_after_await(self):
        access,owner,seller,grant=self.managed()
        self.backend.after=lambda:access.revoke(self.wid,owner,RevokeAccess(expected_access_version=2,credential_id=grant['credential_id'],idempotency_key='revoke_during_ai'))
        result=self.generate(headers={'Authorization':'Bearer '+seller});self.assertEqual(result.status_code,404)
        with self.store.connect() as db:self.assertIsNone(db.execute('SELECT result FROM sales_ai_requests').fetchone()[0])
    def test_expiry_marks_preview_stale_without_mutating_it(self):
        from unittest.mock import patch
        first=self.generate().json()
        with patch('app.sales.ai_service.utc',return_value=datetime.now(timezone.utc)+timedelta(minutes=20)):
            later=self.client.get(self.url,headers=self.headers).json()
        self.assertTrue(later['stale']);self.assertEqual(later['run'],first['run']);self.assertEqual(len(self.backend.prompts),1)
    def test_snapshot_keeps_original_source_even_after_registry_changes(self):
        first=self.generate().json();old=first['run']['sources']
        doc=self.store.get(self.wid);source_id=old[0]['id'];next(s for s in doc['workflow']['sources'] if s['id']==source_id)['locator']='New invented locator'
        self.store.put(self.wid,doc,expected_version=doc['version'])
        later=self.client.get(self.url,headers=self.headers).json();self.assertTrue(later['stale']);self.assertEqual(later['run']['sources'],old)
    def test_assistant_draft_messages_do_not_enter_ai_prompt(self):
        response=self.client.post(self.base+'/consult/'+self.cid+'/messages',headers=self.headers,json={'expected_version':self.version,'message_id':'not_customer_fact','text':'UNSENT_DRAFT_PRIVATE_SENTINEL','role':'assistant_draft','mode':'rules'})
        self.assertEqual(response.status_code,200,response.text);self.body['expected_version']=response.json()['version']
        self.assertEqual(self.generate().json()['state'],'complete');self.assertNotIn('UNSENT_DRAFT_PRIVATE_SENTINEL',json.dumps(self.backend.prompts))
    def test_other_customer_conversation_does_not_invalidate_this_preview(self):
        self.generate();doc=self.store.get(self.wid)
        r=self.client.post(self.base+'/consult',headers=self.headers,json={'expected_version':doc['version'],'customer_id':'customer_demo_2','message_id':'unrelated_customer','text':'Tư vấn cáp cho khách khác.','mode':'rules'})
        self.assertEqual(r.status_code,200,r.text);self.assertFalse(self.client.get(self.url,headers=self.headers).json()['stale'])


class LocalTransportTests(unittest.TestCase):
    def test_schema_thinking_context_usage_and_digest_pin(self):
        seen=[]
        def handler(request):
            if request.method=='GET':return httpx.Response(200,json={'models':[{'name':'qwen3:4b','digest':'a'*64}]})
            if request.url.path=='/api/show':return httpx.Response(200,json={'details':{'format':'gguf'}})
            data=json.loads(request.content);seen.append(data)
            return httpx.Response(200,json={'message':{'content':'{"updates":[]}'},'done':True,'done_reason':'stop','prompt_eval_count':20,'eval_count':5})
        backend=LocalSalesBackend('qwen3:4b','a'*64,transport=httpx.MockTransport(handler))
        result=asyncio.run(backend.complete([{'role':'user','content':'Invented test'}],max_output_tokens=100,timeout_s=3))
        self.assertEqual(result.status,'complete');self.assertFalse(seen[0]['think']);self.assertIsInstance(seen[0]['format'],dict);self.assertEqual(seen[0]['options']['num_ctx'],8192)
        backend.expected_digest='b'*64
        with self.assertRaisesRegex(ExtractionError,'local_model_changed'):asyncio.run(backend.complete([],max_output_tokens=100,timeout_s=3))
        self.assertEqual(len(seen),1)
    def test_cloud_alias_is_blocked_even_if_its_tag_is_not_named_cloud(self):
        calls=[]
        def handler(request):
            calls.append(request.url.path)
            if request.method=='GET':return httpx.Response(200,json={'models':[{'name':'alias:latest','digest':'a'*64}]})
            return httpx.Response(200,json={'remote_host':'https://ollama.com','remote_model':'cloud_example','details':{'format':'gguf'}})
        backend=LocalSalesBackend('alias:latest','a'*64,transport=httpx.MockTransport(handler))
        with self.assertRaisesRegex(ExtractionError,'local_model_not_local'):asyncio.run(backend.complete([],max_output_tokens=100,timeout_s=3))
        self.assertNotIn('/api/chat',calls)
    def test_cloud_models_and_remote_urls_are_not_accepted(self):
        for name in ('qwen3:cloud','https://evil.test/model','qwen3:4b?key=secret'):
            with self.assertRaises(ValueError):LocalSalesBackend(name)


if __name__=='__main__':unittest.main()
