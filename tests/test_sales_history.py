from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.operations import backup_database, restore_database, verify_database
from app.request_limits import RequestLimits
from app.revision_history import apply_changes, changes, read_revision, verify_history
from app.storage.sqlite import SQLiteStore
from test_sales_shop_data import shop_input


class SalesHistoryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.path=Path(temp.name)
        self.store=SQLiteStore(self.path/'history.sqlite3')
        self.client=TestClient(create_app(store=self.store,provider=None,request_limits=replace(RequestLimits(),mutations_per_minute=100000,workspace_per_minute=100000,global_per_minute=100000)))
        self.addCleanup(self.client.close);self.headers={'Authorization':'Bearer '+'history_test_only_'*3};self.n=0
        r=self.client.post('/api/sales/shops/history',headers=self.headers,json={'name':'Invented history shop','source':'Invented initial source'})
        self.assertEqual(r.status_code,200,r.text);self.wid=r.json()['workspace_id'];self.base='/api/sales/'+self.wid

    def doc(self):return self.store.get(self.wid)
    def edit(self,payload):
        body={'data':payload,'expected_version':self.doc()['version']}
        r=self.client.post(self.base+'/data/preview',headers=self.headers,json=body);self.assertEqual(r.status_code,200,r.text[:1200])
        p=r.json();self.n+=1
        body|={'data':p['data'],'preview_digest':p['digest'],'idempotency_key':'history_edit_'+str(self.n)}
        r=self.client.post(self.base+'/data/commit',headers=self.headers,json=body);self.assertEqual(r.status_code,200,r.text[:1200])
        return body

    def test_more_than_300_edits_keep_active_provenance_bounded_and_all_versions_readable(self):
        self.edit(shop_input());first=deepcopy(self.doc())
        for i in range(305):
            product=shop_input()['products'][0]|{'price_vnd':150001+i}
            self.edit({'source':'Invented price revision '+str(i),'products':[product]})
        final=self.doc();wf=final['workflow']
        self.assertLess(len(wf['sources']),20);self.assertLessEqual(max(len(r['source_ids']) for r in wf['facts']+wf['offers']),2)
        with self.store.connect() as db:
            old,_=read_revision(db,'business',self.wid,first['version']);self.assertEqual(old,first)
            current,_=read_revision(db,'business',self.wid,final['version']);self.assertEqual(current,final)
            self.assertEqual(verify_history(db)['history_entries'],final['version'])
            kinds={r[0] for r in db.execute('SELECT DISTINCT payload_kind FROM revision_history')};self.assertEqual(kinds,{'snapshot','delta'})
        self.assertEqual(wf['offers'][0]['price_vnd']['value'],150305)

    def test_catalog_edit_retires_choices_but_keeps_old_quote_snapshot_exact(self):
        self.edit(shop_input());data=self.doc();wf=data['workflow']
        # This test covers retention, not permission/review acceptance.
        for group in ('shop','facts','offers','policies','shipping'):
            rows=[wf['shop']] if group=='shop' else wf[group]
            for row in rows:row['review']={'status':'approved','reviewer':'Invented fixture reviewer','reviewed_at':'2026-11-28T00:00:00Z'}
        self.store.put(self.wid,data,expected_version=data['version'])
        r=self.client.post(self.base+'/consult',headers=self.headers,json={'expected_version':self.doc()['version'],
            'customer_id':'test_customer','message_id':'history_turn','role':'customer','mode':'rules',
            'text':'Cần sạc cơ bản cho Test Phone 42, đã có cáp C-C, tối đa 350k cả ship, nhận tại shop.'});self.assertEqual(r.status_code,200,r.text)
        detail=r.json();cid=detail['conversation']['id'];rec=detail['recommendation'];choice=rec['choices'][0]
        r=self.client.post(self.base+'/consult/'+cid+'/quotes',headers=self.headers,json={'expected_version':detail['version'],
            'recommendation_id':rec['id'],'choice_id':choice['id'],'quantities':{o:1 for o in choice['offer_ids']},
            'shipping_zone_id':'pickup','promotion_id':None,'context':{},'allow_synthetic_fixture':False});self.assertEqual(r.status_code,200,r.text)
        before=deepcopy(self.doc());quote=before['workflow']['quotes'][0]
        self.edit({'source':'New invented price','products':[shop_input()['products'][0]|{'price_vnd':200000}]})
        current=self.doc();self.assertEqual(current['workflow']['quotes'][0],quote)
        self.assertEqual(current['workflow']['recommendations'][-1]['choices'],[])
        view=self.client.get(self.base+'/consult/'+cid,headers=self.headers).json();self.assertTrue(view['recommendation']['stale'])
        historical=self.client.get(self.base+'/history/'+str(before['version']),headers=self.headers).json()['workspace']
        self.assertEqual(historical,before);self.assertTrue(historical['workflow']['recommendations'][-1]['choices'])

    def test_replay_and_preview_do_not_append_business_history(self):
        body=self.edit(shop_input())
        before=self.doc();report=verify_database(self.store.path)
        r=self.client.post(self.base+'/data/commit',headers=self.headers,json=body);self.assertTrue(r.json()['replayed'])
        self.client.post(self.base+'/data/preview',headers=self.headers,json={'expected_version':before['version'],'data':shop_input()})
        self.assertEqual(verify_database(self.store.path)['history_entries'],report['history_entries']);self.assertEqual(self.doc(),before)

    def test_delta_preserves_json_types_through_nested_replacements_and_array_edits(self):
        before={'a':[True,{'value':1},3,4],'b':{'gone':True},'same':None}
        after={'a':[1,{'value':True}],'b':{'new':[1,2]},'same':None,'added':'text'}
        reconstructed=apply_changes(before,changes(before,after))
        self.assertEqual(json.dumps(reconstructed,sort_keys=True),json.dumps(after,sort_keys=True))
        self.assertEqual(apply_changes(reconstructed,changes(after,before)),before)

    def test_history_is_scoped_paginated_read_only_and_excludes_access_secrets(self):
        for i in range(4):self.edit({'source':'Invented source','customers':[shop_input()['customers'][0]|{'name':'Name '+str(i)}]})
        self.assertEqual(self.client.get(self.base+'/history').status_code,404)
        r=self.client.get(self.base+'/history?limit=2',headers=self.headers);self.assertEqual(r.status_code,200)
        page=r.json();self.assertEqual(len(page['entries']),2);self.assertIsNotNone(page['next_before_version'])
        nextpage=self.client.get(self.base+'/history',params={'limit':2,'before_version':page['next_before_version']},headers=self.headers).json()
        self.assertGreater(page['entries'][-1]['version'],nextpage['entries'][0]['version'])
        before=self.doc();r=self.client.get(self.base+'/history/1',headers=self.headers)
        self.assertEqual(r.status_code,200);self.assertTrue(r.json()['read_only']);self.assertNotIn('token_hash',r.text);self.assertEqual(self.doc(),before)

    def test_archive_insert_failure_rolls_back_business_write(self):
        before=self.doc()
        with self.store.connect() as db:
            db.execute("CREATE TRIGGER injected_history_failure BEFORE INSERT ON revision_history WHEN NEW.version=2 BEGIN SELECT RAISE(ABORT,'injected'); END")
        changed=deepcopy(before);changed['name']='must roll back'
        with self.assertRaises(sqlite3.IntegrityError):self.store.put(self.wid,changed,expected_version=before['version'])
        self.assertEqual(self.doc(),before)

    def test_history_rows_cannot_be_updated_or_deleted(self):
        for query in ('UPDATE revision_history SET document_hash=\'bad\'','DELETE FROM revision_history'):
            with self.assertRaises(sqlite3.IntegrityError):
                with self.store.connect() as db:db.execute(query)

    def test_old_database_gets_explicit_baseline_at_first_new_write(self):
        legacy=SQLiteStore(self.path/'legacy.sqlite3')
        # Represent a database written before this feature existed.
        with legacy.connect() as db:
            doc=self.doc()|{'version':12}
            db.execute('INSERT INTO projects VALUES(?,?,?)',(self.wid,12,json.dumps(doc)))
        changed=deepcopy(doc);changed['name']='First tracked update'
        legacy.put(self.wid,changed,expected_version=12)
        with legacy.connect() as db:
            self.assertIsNone(read_revision(db,'business',self.wid,11))
            baseline,row=read_revision(db,'business',self.wid,12);self.assertEqual(baseline,doc)
            self.assertEqual(json.loads(row['metadata'])['kind'],'baseline_existing_state')

    def test_backup_restore_keeps_history_and_verification_rejects_corruption(self):
        self.edit(shop_input());backup=self.path/'backup.sqlite3';restored=self.path/'restored.sqlite3'
        report=backup_database(self.store.path,backup);self.assertEqual(report['history_entries'],2)
        restore_database(backup,restored);self.assertEqual(verify_database(restored)['history_entries'],2)
        with SQLiteStore(restored).connect() as db:
            db.execute('DROP TRIGGER revision_history_no_update')
            db.execute("UPDATE revision_history SET payload='{}' WHERE version=1")
        with self.assertRaisesRegex(ValueError,'invalid_revision_history'):verify_database(restored)
