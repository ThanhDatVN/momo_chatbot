"""Durable ingress limits on disposable stores; no production traffic or paid calls."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.request_limits import RequestLimits, RequestQuota
from app.storage.sqlite import SQLiteStore


class RequestLimitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/'limits.sqlite3'; self.store = SQLiteStore(self.path)
        self.now = 100.0
        self.limits = RequestLimits()

    def client(self, **limits):
        app = create_app(store=SQLiteStore(self.path), provider=None,
                         request_limits=replace(self.limits, **limits), quota_clock=lambda: self.now)
        client = TestClient(app); self.addCleanup(client.close); return client

    def create(self, client, key='test_shop'):
        return client.post('/api/sales/shops/'+key, json={'name':'Invented shop','source':'Invented limit test'},
                           headers={'Authorization':'Bearer '+'test_secret_'*4})

    def test_creation_limits_persist_across_instances_and_reset_after_window(self):
        client = self.client(creations_per_minute=1)
        self.assertEqual(self.create(client).status_code,200)
        before = self.store.get('not_here')
        response = self.create(self.client(creations_per_minute=1), 'next')
        self.assertEqual(response.status_code,429);self.assertEqual(response.headers['retry-after'],'20')
        self.assertTrue(response.json()['detail']['retryable']);self.assertEqual(response.headers['cache-control'],'no-store')
        self.assertEqual(len(response.headers['x-request-id']),32)
        self.now = 120;self.assertEqual(self.create(client,'next').status_code,200)
        self.assertIsNone(before)

    def test_hour_limit_is_not_reset_by_new_minute_or_another_route(self):
        client=self.client(creations_per_hour=1)
        self.assertEqual(self.create(client).status_code,200);self.now=160
        for path,body in [('/api/sales',{'name':'Other','demo':False}),('/api/projects',{'text':'Synthetic input'}),
                          ('/api/samples/fixed/projects',{})]:
            response=client.post(path,json=body)
            self.assertEqual(response.status_code,429,response.text)
        self.now=3600;self.assertEqual(self.create(client,'after_hour').status_code,200)

    def test_all_quota_buckets_commit_atomically_and_concurrently(self):
        quota=RequestQuota(self.store,clock=lambda:self.now)
        limits=[('global','all',60,5),('peer','one',60,5)]
        with ThreadPoolExecutor(max_workers=10) as pool:
            outcomes=list(pool.map(lambda _:RequestQuota(SQLiteStore(self.path),clock=lambda:self.now).reserve(limits),range(20)))
        self.assertEqual(outcomes.count(0),5)
        with self.store.connect() as db:
            self.assertEqual([r[0] for r in db.execute('SELECT used FROM http_quotas')],[5,5])
        self.assertGreater(quota.reserve(limits),0)
        self.now=120;self.assertEqual(quota.reserve(limits),0)
        with self.store.connect() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM http_quotas').fetchone()[0],2)

    def test_forwarded_headers_do_not_change_peer_identity(self):
        client=self.client(public_per_minute=1)
        self.assertEqual(client.get('/api/sales/imports/starter',headers={'X-Forwarded-For':'192.0.2.1'}).status_code,200)
        response=client.get('/api/sales/imports/starter',headers={'X-Forwarded-For':'192.0.2.99','X-Real-IP':'192.0.2.100'})
        self.assertEqual(response.status_code,429)

    def test_bad_tokens_cannot_spend_authenticated_workspace_quota(self):
        client=self.client(workspace_per_minute=1)
        wid=self.create(client).json()['workspace_id'];path='/api/sales/'+wid
        self.assertEqual(client.get(path,headers={'Authorization':'Bearer wrong'}).status_code,404)
        response=client.get(path,headers={'Authorization':'Bearer '+'test_secret_'*4})
        self.assertEqual(response.status_code,200)
        self.assertEqual(client.get(path,headers={'Authorization':'Bearer '+'test_secret_'*4}).status_code,429)

    def test_mutation_limit_does_not_mutate_document_or_block_reads(self):
        client=self.client(mutations_per_minute=1)
        wid=self.create(client).json()['workspace_id'];path='/api/sales/'+wid
        headers={'Authorization':'Bearer '+'test_secret_'*4}
        request={'expected_version':1,'data':{'source':'Invented data','customers':[{'id':'c','name':'C','phone':None,'email':None,'can_contact':None}]}}
        self.assertEqual(client.post(path+'/data/preview',headers=headers,json=request).status_code,200)
        before=self.store.get(wid)
        self.assertEqual(client.post(path+'/data/preview',headers=headers,json=request).status_code,429)
        self.assertEqual(client.get(path+'/data',headers=headers).status_code,200)
        self.assertEqual(before,self.store.get(wid))

    def test_declared_and_chunked_large_bodies_never_reach_business_routes(self):
        client=self.client(max_body_bytes=128)
        before=hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.assertEqual(client.post('/api/sales',content=b'x'*129).status_code,413)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),before)
        response=client.post('/api/sales',content=iter([b'x'*60,b'x'*70]))
        self.assertEqual(response.status_code,413)
        with self.store.connect() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM projects').fetchone()[0],0)

    def test_normal_streamed_body_is_parsed_once(self):
        client=self.client(max_body_bytes=128)
        response=client.post('/api/sales',content=iter([b'{"name":"Stream',b' test","demo":false}']),headers={'Content-Type':'application/json'})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['name'],'Stream test')

    def test_slow_body_times_out_without_business_write(self):
        app=create_app(store=self.store,provider=None,request_limits=replace(self.limits,body_timeout_seconds=.01))
        messages=[]
        async def receive():
            await asyncio.sleep(1)
            return {'type':'http.request','body':b'{}'}
        async def send(message):messages.append(message)
        scope={'type':'http','method':'POST','path':'/api/sales','raw_path':b'/api/sales','headers':[],
               'client':('127.0.0.1',1234),'server':('test',80),'scheme':'http','http_version':'1.1','query_string':b''}
        asyncio.run(app(scope,receive,send))
        self.assertEqual(messages[0]['status'],408)
        self.assertIn(b'request_body_timeout',messages[1]['body'])
        with self.store.connect() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM projects').fetchone()[0],0)

    def test_health_static_and_ready_remain_available_at_quota(self):
        client=self.client(global_per_minute=1)
        self.assertEqual(client.get('/api/sales/imports/starter').status_code,200)
        self.assertEqual(client.get('/api/sales/imports/starter').status_code,429)
        for path in ('/ready','/health','/sales-data','/assets/sales-data.js'):
            self.assertEqual(client.get(path).status_code,200)

    def test_denials_and_quota_storage_do_not_echo_private_values(self):
        client=self.client(public_per_minute=1)
        secret='private_fixture_do_not_log'
        with self.assertLogs('promotion.requests',level='INFO') as captured:
            client.get('/api/sales/'+secret,headers={'Authorization':'Bearer '+secret})
            response=client.get('/api/sales/'+secret+'?token='+secret)
        self.assertEqual(response.status_code,429)
        self.assertNotIn(secret,response.text+'\n'.join(captured.output))
        with self.store.connect() as db:
            serialized=str([tuple(r) for r in db.execute('SELECT * FROM http_quotas')])
        self.assertNotIn(secret,serialized);self.assertNotIn('testclient',serialized)

    def test_invalid_config_cannot_disable_or_unbound_limits(self):
        for changes in ({'public_per_minute':0},{'creations_per_hour':-1},{'max_body_bytes':True},{'body_timeout_seconds':float('inf')}):
            with self.assertRaises(ValueError):replace(self.limits,**changes)


if __name__=='__main__':unittest.main()
