"""Sales HTTP recovery on an extracted candidate, without touching user servers."""
from contextlib import contextmanager
from pathlib import Path
import json,os,secrets,socket,subprocess,sys,time,zipfile
import httpx
from app.operations import backup_database
from app.storage.sqlite import SQLiteStore
from app.sales.workflow import digest
from app.extraction.models import ExtractionError


@contextmanager
def server(root,db,log):
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    env=os.environ.copy();env.update(PROMOTION_DB=str(db),PROMOTION_LEDGER_DB=str(db),PROMOTION_PROVIDER='ollama');env.pop('PROMOTION_OLLAMA_MODEL',None)
    with log.open('a',encoding='utf-8') as stream:
        child=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=root,env=env,stdout=stream,stderr=stream,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=20) as c:
            end=time.monotonic()+15
            while True:
                try:
                    if c.get('/ready').status_code==200:break
                except httpx.HTTPError:pass
                if child.poll() is not None or time.monotonic()>end:raise RuntimeError('candidate_server_unavailable')
                time.sleep(.1)
            yield c
    finally:
        child.kill();child.wait(timeout=5)


def execute(temp,archive,out):
    root=Path(temp)/'candidate';root.mkdir();db=Path(temp)/'sales.sqlite3';log=Path(temp)/'sales-requests.log'
    with zipfile.ZipFile(archive) as z:z.extractall(root)
    token=secrets.token_urlsafe(36);headers={'Authorization':'Bearer '+token}
    def get(c,path):
        r=c.get(path,headers=headers);r.raise_for_status();return r.json()
    def post(c,path,body):
        r=c.post(path,headers=headers,json=body);r.raise_for_status();return r.json()
    with server(root,db,log) as c:
        b=get(c,'/api/sales/imports/quote-starter')['bundle'];p=post(c,'/api/sales/imports/preview',{'bundle':b})
        imported=post(c,'/api/sales/imports/s6_candidate',{'bundle':b,'preview_digest':p['digest'],'name':'Synthetic isolated release trial'})
        base='/api/sales/'+imported['workspace_id']
        turn=post(c,base+'/consult',{'expected_version':1,'message_id':'ops_customer','customer_id':'customer_demo_1','role':'customer','mode':'rules','text':'Cần cả sạc và cáp cho thiết bị mẫu C, tối đa 500k cả ship, giao vùng A.'})
        cid=turn['conversation']['id'];qb=base+'/consult/'+cid+'/quotes';care=base+'/care/'+cid
        choice=next(v for v in turn['recommendation']['choices'] if set(v['product_ids'])=={'charger_c20_a','cable_cc'})
        quote=post(c,qb,{'expected_version':turn['version'],'idempotency_key':'candidate_quote','recommendation_id':turn['recommendation']['id'],'choice_id':choice['id'],
            'quantities':{v:1 for v in choice['offer_ids']},'shipping_zone_id':'zone_a','promotion_id':'promo_percent','context':{'channel':'web','funding_source':'wallet','uses_before':0,'flags':{}},'allow_synthetic_fixture':True})
        q=quote['quote'];confirm={'expected_version':quote['version'],'quote_version':q['version'],'idempotency_key':'candidate_confirm','acknowledged_snapshot_hash':q['snapshot_hash']}
        order=post(c,qb+'/'+q['id']+'/confirm',confirm)['order'];assert order['payable_vnd']==320000 and order['payment_status']=='not_connected' and not order['stock_reserved']
        msg=turn['conversation']['messages'][0]
        def mutation(key,**fields):return {'expected_version':get(c,base)['version'],'idempotency_key':key,'actor':'automated_synthetic_ops_not_human_reviewer',**fields}
        case_body=mutation('candidate_case',order_id=order['id'],issue_kind='human',issue='Check draft before follow-up',request={'message_id':msg['id'],'start':0,'end':len(msg['text'])},next_action='Shop checks draft; no message sent',handoff_reason='Manual handoff')
        case=post(c,care+'/cases',case_body)['case'];case_path=care+'/cases/'+case['id']
        post(c,case_path+'/actions',mutation('assign',action='assign',owner='Synthetic operator',reason='Assigned internally'))
        post(c,case_path+'/actions',mutation('waiting',action='waiting_shop',next_action='Verify draft',reason='Waiting for shop'))
        post(c,case_path+'/tasks',mutation('task',title='Verify draft conditions',owner='Synthetic operator',due_at='2026-11-30T15:00:00+07:00',evidence={'message_id':msg['id'],'start':0,'end':len(msg['text'])}))
        assert c.get(base).status_code==404
        scenario_ids=[v['id'] for v in get(c,'/api/sales/imports/scenarios')['scenarios']]
        for sid in scenario_ids:assert c.get('/api/sales/imports/scenarios/'+sid).status_code==200
        assert c.get('/data/sales/reference-facts.json').status_code==404
        snapshot=get(c,base);assert post(c,qb+'/'+q['id']+'/confirm',confirm)['order']==order
    # The owned process was killed. Every acknowledged Sales record must remain.
    store=SQLiteStore(db);store.cache('s6_cache',{'synthetic':True})
    store.reserve(provider='test_double',model='not_billed',model_result=False,prompt_hash='ops_ledger',maximum_microusd=1234)
    with server(root,db,log) as c:
        assert get(c,base)==snapshot
        assert post(c,qb+'/'+q['id']+'/confirm',confirm)['order']==order
        assert post(c,care+'/cases',case_body)['replayed']
        assert get(c,case_path)['case']['status']=='waiting_shop'
        backup=Path(temp)/'backup.sqlite3';backup_info=backup_database(db,backup)
    recovered=Path(temp)/'recovered.sqlite3'
    restore=subprocess.run([sys.executable,'-m','app.operations','restore','--source',str(backup),'--destination',str(recovered)],cwd=root,capture_output=True,text=True,timeout=20)
    assert restore.returncode==0,restore.stderr
    restored=SQLiteStore(recovered);assert restored.cached('s6_cache')=={'synthetic':True}
    assert restored.budget()['charged_or_reserved_microusd']==5000000
    try:restored.reserve(provider='test_double',model='blocked',model_result=False,prompt_hash='blocked',maximum_microusd=1)
    except ExtractionError:pass
    else:raise AssertionError('restore_should_hold_budget')
    with server(root,recovered,log) as c:
        assert get(c,base)==snapshot and c.get(base).status_code==404
        assert post(c,qb+'/'+q['id']+'/confirm',confirm)['order']==order
        assert len(get(c,case_path)['tasks'])==1
    assert token not in log.read_text(encoding='utf-8')
    result={'passed':True,'origin':'actual_local_HTTP_from_extracted_candidate_not_container_or_cloud',
        'scenarios_available':len(scenario_ids),'quote_payable_vnd':320000,'draft_only':True,
        'quote_confirm_case_task_after_kill_restart':True,'auth_after_restore':True,'immutable_confirm_receipt_replay':True,
        'cache_preserved':True,'backup':backup_info,'restore_integrity':json.loads(restore.stdout)['integrity'],
        'restore_budget_hold':True,'synthetic_ledger_reservation_is_billing':False,'token_leaked_in_log':False,
        'workspace_snapshot_sha256':digest(snapshot),'external_person_sessions':0,'public_url':None}
    (out/'candidate-ops.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return result
