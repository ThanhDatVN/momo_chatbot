"""Named local access, role enforcement, revocation races and recovery on invented records."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import create_app
from app.access_control import AccessError, AccessService, REQUEST_ACCESS, access_document
from app.operations import restore_database, verify_database
from app.access_recovery import recover_owner
from app.storage.sqlite import SQLiteStore
from test_sales_shop_data import shop_input


def hashed(secret):return hashlib.sha256(secret.encode()).hexdigest()


class SalesAccessTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.path=Path(temp.name)
        self.store=SQLiteStore(self.path/'access.sqlite3');self.app=create_app(store=self.store,provider=None)
        self.client=TestClient(self.app);self.addCleanup(self.client.close)
        self.root=secrets.token_urlsafe(40);self.owner=secrets.token_urlsafe(40);self.n=0
        created=self.client.post('/api/sales/shops/access_test',headers=self.headers(self.root),json={'name':'Invented access shop','source':'Invented owner test'})
        self.assertEqual(created.status_code,200,created.text);self.wid=created.json()['workspace_id'];self.base='/api/sales/'+self.wid
        self.enable_body={'expected_workspace_version':1,'owner_name':'Test owner','credential_hash':hashed(self.owner),'idempotency_key':'enable_access','acknowledged_legacy_key_disabled':True}

    def headers(self,secret):return {'Authorization':'Bearer '+secret}
    def doc(self):return self.store.get(self.wid)
    def post(self,path,body,secret=None,status=200):
        r=self.client.post(self.base+path,headers=self.headers(secret or self.owner),json=body)
        self.assertEqual(r.status_code,status,r.text[:1800]);return r.json()
    def enable(self):return self.post('/access/enable',self.enable_body,self.root)
    def version(self):return self.client.get(self.base+'/access',headers=self.headers(self.owner)).json()['access_version']
    def grant(self,role,name=None):
        self.n+=1;secret=secrets.token_urlsafe(40)
        result=self.post('/access/grants',{'expected_access_version':self.version(),'idempotency_key':'grant_'+str(self.n),
            'name':name or 'Test '+role,'role':role,'credential_hash':hashed(secret),
            'expires_at':(datetime.now(timezone.utc)+timedelta(days=7)).isoformat()})
        return secret,result
    def edit(self,payload,secret=None,status=200):
        body={'expected_version':self.doc()['version'],'data':payload}
        p=self.post('/data/preview',body,secret,status)
        if status!=200:return p
        self.n+=1
        return self.post('/data/commit',body|{'data':p['data'],'preview_digest':p['digest'],'idempotency_key':'edit_'+str(self.n)},secret)

    def test_legacy_workspace_stays_usable_until_explicit_enable(self):
        me=self.client.get(self.base+'/access/me',headers=self.headers(self.root)).json()
        self.assertFalse(me['managed']);self.assertIn('access_admin',me['permissions'])
        self.assertEqual(self.client.get(self.base,headers=self.headers(self.root)).status_code,200)
        self.assertEqual(self.client.get(self.base+'/access').status_code,404)

    def test_enable_is_atomic_replayable_and_disables_shared_key(self):
        before=deepcopy(self.doc());first=self.enable();self.assertTrue(first['enabled'])
        self.assertEqual(self.doc(),before)
        self.assertEqual(self.client.get(self.base,headers=self.headers(self.root)).status_code,404)
        self.assertTrue(self.post('/access/enable',self.enable_body,self.root)['replayed'])
        self.post('/access/enable',self.enable_body|{'owner_name':'Forged retry'},self.root,409)
        me=self.client.get(self.base+'/access/me',headers=self.headers(self.owner)).json()
        self.assertTrue(me['managed']);self.assertEqual(me['principal']['name'],'Test owner')

    def test_stale_or_reused_root_hash_cannot_enable(self):
        self.post('/access/enable',self.enable_body|{'expected_workspace_version':99},self.root,409)
        self.post('/access/enable',self.enable_body|{'credential_hash':hashed(self.root)},self.root,409)
        self.assertEqual(self.client.get(self.base,headers=self.headers(self.root)).status_code,200)

    def test_role_matrix_blocks_data_review_and_access_escalation(self):
        self.enable();secrets_by_role={role:self.grant(role)[0] for role in ('manager','reviewer','seller','viewer')}
        for role,secret in secrets_by_role.items():
            with self.subTest(role=role):
                self.assertEqual(self.client.get(self.base+'/data',headers=self.headers(secret)).status_code,200)
                self.assertEqual(self.client.get(self.base+'/access',headers=self.headers(secret)).status_code,403)
                self.assertEqual(self.client.get(self.base+'/export',headers=self.headers(secret)).status_code,200 if role=='manager' else 403)
                self.edit({'source':'Role matrix','customers':shop_input()['customers']},secret,200 if role=='manager' else 403)
                self.post('/access/grants',{'expected_access_version':self.version(),'idempotency_key':'escalate','name':'Evil','role':'manager',
                    'credential_hash':'a'*64,'expires_at':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()},secret,403)

    def test_reviewer_name_is_bound_to_key_and_audit_principal(self):
        self.enable();manager,_=self.grant('manager');reviewer,grant=self.grant('reviewer','Assigned reviewer')
        self.edit(shop_input(),manager)
        view=self.client.get(self.base+'/data',headers=self.headers(reviewer)).json()
        body={'expected_version':view['version'],'idempotency_key':'review_bound','reviewer':'Forged owner name','checked_against_source':True,
              'targets':[{k:t[k] for k in ('group','id','digest')} for t in view['review_targets']]}
        self.post('/data/review',body,manager,403)
        result=self.post('/data/review',body,reviewer)
        self.assertEqual(result['reviewer'],'Assigned reviewer');self.assertEqual(result['reviewer_principal_id'],grant['principal']['id'])
        self.assertEqual(result['review_identity'],'workspace_provisioned_identity')
        audit=self.doc()['audit'][-1];self.assertEqual(audit['principal_id'],grant['principal']['id'])
        self.assertEqual(audit['role'],'reviewer');self.assertEqual(self.doc()['workflow']['shop']['review']['reviewer'],'Assigned reviewer')
        self.assertTrue(self.post('/data/review',body,reviewer)['replayed'])
        same_name,_=self.grant('reviewer','Assigned reviewer')
        rejected=self.post('/data/review',body,same_name,409)
        self.assertEqual(rejected['detail']['code'],'idempotency_payload_conflict')

    def test_seller_can_consult_but_cannot_review_or_change_demo_data(self):
        self.enable();self.edit(shop_input());seller,grant=self.grant('seller')
        body={'expected_version':self.doc()['version'],'customer_id':'test_customer','message_id':'access_message','role':'customer','mode':'rules',
              'text':'Cần sạc cơ bản cho Test Phone 42, đã có cáp C-C, tối đa 350k cả ship, nhận tại shop.'}
        result=self.post('/consult',body,seller);cid=result['conversation']['id']
        self.assertEqual(self.doc()['audit'][-1]['principal_id'],grant['principal']['id'])
        self.post('/consult/'+cid+'/quotes/not_here/demo-event',{'expected_version':result['version'],'kind':'price'},seller,403)
        self.post('/care/'+cid+'/gaps/missing/actions',{'action':'review'},seller,403)
        viewer,_=self.grant('viewer');self.post('/consult',body|{'message_id':'reader_write'},viewer,403)

    def test_care_actor_cannot_impersonate_another_member(self):
        self.enable();self.edit(shop_input());seller,grant=self.grant('seller','Assigned seller')
        text='Mình cần hỏi lại chính sách.'
        result=self.post('/consult',{'expected_version':self.doc()['version'],'customer_id':'test_customer','message_id':'care_access',
            'role':'customer','mode':'rules','text':text},seller);cid=result['conversation']['id']
        body={'expected_version':result['version'],'idempotency_key':'care_identity','actor':'Forged admin',
            'issue_kind':'policy','issue':'Check policy','request':{'message_id':'care_access','start':0,'end':len(text)},
            'next_action':'Read policy','handoff_reason':'Needs staff review'}
        created=self.post('/care/'+cid+'/cases',body,seller)
        self.assertEqual(created['case']['history'][0]['actor'],'Assigned seller')
        same_name,_=self.grant('seller','Assigned seller')
        rejected=self.post('/care/'+cid+'/cases',body,same_name,409)
        self.assertEqual(rejected['detail']['code'],'idempotency_payload_conflict')

    def test_seller_quote_and_confirmation_use_managed_token_after_review(self):
        self.enable();self.edit(shop_input());seller,_=self.grant('seller')
        view=self.client.get(self.base+'/data',headers=self.headers(self.owner)).json()
        self.post('/data/review',{'expected_version':view['version'],'idempotency_key':'ready_review','reviewer':'Ignored input',
            'checked_against_source':True,'targets':[{k:t[k] for k in ('group','id','digest')} for t in view['review_targets']]})
        detail=self.post('/consult',{'expected_version':self.doc()['version'],'customer_id':'test_customer','message_id':'managed_quote',
            'role':'customer','mode':'rules','text':'Cần sạc cơ bản cho Test Phone 42, đã có cáp C-C, tối đa 350k cả ship, nhận tại shop.'},seller)
        cid=detail['conversation']['id'];rec=detail['recommendation'];choice=rec['choices'][0]
        quote=self.post('/consult/'+cid+'/quotes',{'expected_version':detail['version'],'recommendation_id':rec['id'],'choice_id':choice['id'],
            'quantities':{o:1 for o in choice['offer_ids']},'shipping_zone_id':'pickup','promotion_id':None,'context':{},'allow_synthetic_fixture':False},seller)
        q=quote['quote'];self.assertEqual(q['status'],'ready_for_draft')
        confirmed=self.post('/consult/'+cid+'/quotes/'+q['id']+'/confirm',{'expected_version':quote['version'],'quote_version':q['version'],
            'idempotency_key':'managed_confirm','acknowledged_snapshot_hash':q['snapshot_hash']},seller)
        self.assertEqual(confirmed['order']['payable_vnd'],150000)

    def test_revoked_and_expired_keys_fail_after_restart(self):
        self.enable();seller,grant=self.grant('seller');self.post('/access/revoke',{'expected_access_version':self.version(),
            'idempotency_key':'revoke_seller','credential_id':grant['credential_id']})
        with TestClient(create_app(store=SQLiteStore(self.store.path),provider=None)) as restarted:
            self.assertEqual(restarted.get(self.base,headers=self.headers(seller)).status_code,404)
        secret,grant=self.grant('viewer')
        with patch('app.access_control.utcnow',return_value=datetime.now(timezone.utc)+timedelta(days=8)):
            self.assertEqual(self.client.get(self.base,headers=self.headers(secret)).status_code,404)

    def test_owner_rotation_never_leaves_last_key_revoked_without_replacement(self):
        self.enable();me=self.client.get(self.base+'/access/me',headers=self.headers(self.owner)).json()
        self.post('/access/revoke',{'expected_access_version':self.version(),'idempotency_key':'bad_revoke','credential_id':me['credential_id']},status=409)
        new=secrets.token_urlsafe(40);body={'expected_access_version':self.version(),'idempotency_key':'rotate_owner',
            'credential_id':me['credential_id'],'credential_hash':hashed(new)}
        result=self.post('/access/rotate',body)
        self.assertEqual(self.client.get(self.base,headers=self.headers(self.owner)).status_code,404)
        self.assertTrue(self.post('/access/rotate',body,new)['replayed']);self.owner=new
        self.assertEqual(self.client.get(self.base,headers=self.headers(new)).status_code,200)
        self.assertNotEqual(result['credential_id'],me['credential_id'])

    def test_lost_grant_response_replays_without_creating_another_member(self):
        self.enable();body={'expected_access_version':1,'idempotency_key':'repeat_grant','name':'One seller','role':'seller',
            'credential_hash':hashed(secrets.token_urlsafe(40)),'expires_at':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}
        first=self.post('/access/grants',body);second=self.post('/access/grants',body)
        self.assertTrue(second['replayed']);self.assertEqual(first['credential_id'],second['credential_id'])
        self.post('/access/grants',body|{'role':'manager'},status=409)
        listing=self.client.get(self.base+'/access',headers=self.headers(self.owner)).json()
        self.assertEqual(len(listing['principals']),2)

    def test_commit_rechecks_revocation_inside_sql_transaction(self):
        self.enable();seller,grant=self.grant('seller')
        actor=self.app.state.access.resolve(self.wid,seller)
        self.post('/access/revoke',{'expected_access_version':self.version(),'idempotency_key':'race_revoke','credential_id':grant['credential_id']})
        token=REQUEST_ACCESS.set({'wid':self.wid,'secret':seller,'actor':actor,'permission':'sell'})
        before=deepcopy(self.doc())
        try:
            changed=deepcopy(before);changed['audit'].append({'kind':'must_not_write'})
            with self.assertRaises(AccessError):self.store.put(self.wid,changed,expected_version=before['version'])
        finally:REQUEST_ACCESS.reset(token)
        self.assertEqual(self.doc(),before)

    def test_cross_workspace_and_unlisted_actions_cannot_bypass_roles(self):
        self.enable();seller,_=self.grant('seller')
        other=self.client.post('/api/sales/shops/other',headers=self.headers(self.root),json={'name':'Other','source':'Test'}).json()['workspace_id']
        self.assertEqual(self.client.get('/api/sales/'+other,headers=self.headers(seller)).status_code,404)
        self.post('/unexpected-future-write',{},seller,403)
        before=deepcopy(self.doc())
        self.assertEqual(self.client.get('/api/projects/'+self.wid,headers=self.headers(seller)).status_code,404)
        self.assertEqual(self.doc(),before)

    def test_access_metadata_and_logs_never_return_secret_or_hash(self):
        self.enable();seller,_=self.grant('seller')
        with self.assertLogs('promotion.requests',level='INFO') as captured:
            result=self.client.get(self.base+'/access',headers=self.headers(self.owner))
            self.client.get(self.base,headers=self.headers(seller))
        text=result.text+'\n'.join(captured.output)
        for secret in (self.root,self.owner,seller,hashed(seller)):self.assertNotIn(secret,text)
        with self.store.connect() as db:
            old=access_document(db,self.wid);tampered=deepcopy(old);tampered['principals'][1]['role']='owner'
            with self.assertRaises(AccessError):self.app.state.access.persist(db,tampered,old)

    def test_managed_restore_locks_all_old_keys_until_offline_owner_recovery(self):
        self.enable();seller,_=self.grant('seller');restored_path=self.path/'restored.sqlite3'
        report=restore_database(self.store.path,restored_path);self.assertEqual(report['managed_access_locked'],1)
        restored=SQLiteStore(restored_path)
        self.assertFalse(restored.authorized(self.wid,self.owner));self.assertFalse(restored.authorized(self.wid,seller))
        keyfile=self.path/'private-owner.key';result=recover_owner(restored,self.wid,'Recovery owner',keyfile)
        secret=keyfile.read_text().strip();self.assertNotIn(secret,str(result))
        self.assertTrue(restored.authorized(self.wid,secret));self.assertFalse(restored.authorized(self.wid,seller))
        self.assertEqual(verify_database(restored_path)['managed_workspaces'],1)
        with TestClient(create_app(store=restored,provider=None)) as client:
            self.assertTrue(client.get('/api/workspace').json()['recovery_reconciliation_required'])
            self.assertEqual(client.get(self.base,headers=self.headers(secret)).status_code,200)

    def test_offline_recovery_never_overwrites_existing_key_file(self):
        self.enable();target=self.path/'existing.key';target.write_text('keep private existing key')
        with self.assertRaises(FileExistsError):recover_owner(self.store,self.wid,'Recovery',target)
        self.assertEqual(target.read_text(),'keep private existing key')


if __name__=='__main__':unittest.main()
