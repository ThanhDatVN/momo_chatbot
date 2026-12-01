"""Real local HTTP backup/recovery drill, using invented shop records and new DB paths."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys

import httpx
from local_server import local_server

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.sales.workflow import digest
from app.storage.sqlite import SQLiteStore


def quota_rows(path):
    with sqlite3.connect(path) as db:
        return db.execute('SELECT key,expires_at,used FROM http_quotas ORDER BY key').fetchall()


def check(temp, out, *, managed=False):
    sys.path.insert(0,str(ROOT/'tests'))
    from test_sales_shop_data import shop_input
    original=Path(temp)/'r4-original.sqlite3';snapshot=Path(temp)/'r4-backup.sqlite3';restored=Path(temp)/'r4-restored.sqlite3'
    checkpoints={};secret=secrets.token_urlsafe(36);headers={'Authorization':'Bearer '+secret}
    commands=[]
    def cli(command,source,destination=None):
        args=[sys.executable,'-m','app.operations',command,'--source',str(source)]
        if destination is not None:args+=['--destination',str(destination)]
        p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=30)
        if p.returncode:raise AssertionError('recovery_cli_failed_'+command)
        result=json.loads(p.stdout);commands.append({'command':command,'result':result});return result
    with httpx.Client(trust_env=False,timeout=15,headers=headers) as client:
        def post(path,body):
            response=client.post(path,json=body);response.raise_for_status();return response.json()
        with local_server(original) as origin:
            wid=post(origin+'/api/sales/shops/recovery_test',{'name':'Invented recovery shop','source':'Synthetic local recovery drill'})['workspace_id']
            base=origin+'/api/sales/'+wid
            if managed:
                secret=secrets.token_urlsafe(40)
                enabled=post(base+'/access/enable',{'expected_workspace_version':1,'owner_name':'Invented recovery operator',
                    'credential_hash':hashlib.sha256(secret.encode()).hexdigest(),'idempotency_key':'recovery_enable','acknowledged_legacy_key_disabled':True})
                client.headers['Authorization']='Bearer '+secret
                delegated=secrets.token_urlsafe(40)
                from datetime import datetime,timedelta,timezone
                post(base+'/access/grants',{'expected_access_version':enabled['access_version'],'name':'Invented delegated seller','role':'seller',
                    'credential_hash':hashlib.sha256(delegated.encode()).hexdigest(),'idempotency_key':'recovery_grant',
                    'expires_at':(datetime.now(timezone.utc)+timedelta(days=7)).isoformat()})
            preview=post(base+'/data/preview',{'expected_version':1,'data':shop_input()})
            data_payload={'expected_version':1,'data':preview['data'],'preview_digest':preview['digest'],'idempotency_key':'recovery_data'}
            saved=post(base+'/data/commit',data_payload)
            view=client.get(base+'/data').json()
            reviewed=post(base+'/data/review',{'expected_version':saved['version'],
                'targets':[{k:t[k] for k in ('group','id','digest')} for t in view['review_targets']],
                'reviewer':'Invented recovery operator','checked_against_source':True,'idempotency_key':'recovery_review'})
            text='Cần sạc cơ bản cho Test Phone 42, đã có cáp C-C, tối đa 350k cả ship, nhận tại shop.'
            detail=post(base+'/consult',{'customer_id':'test_customer','expected_version':reviewed['version'],
                'text':text,'role':'customer','mode':'rules','message_id':'recovery_message'})
            cid=detail['conversation']['id'];rec=detail['recommendation'];choice=rec['choices'][0]
            quote=post(base+'/consult/'+cid+'/quotes',{'expected_version':detail['version'],
                'recommendation_id':rec['id'],'choice_id':choice['id'],'quantities':{o:1 for o in choice['offer_ids']},
                'shipping_zone_id':'pickup','promotion_id':None,'context':{},'allow_synthetic_fixture':False})
            q=quote['quote'];assert q['status']=='ready_for_draft'
            confirm_payload={'expected_version':quote['version'],'quote_version':q['version'],
                             'acknowledged_snapshot_hash':q['snapshot_hash'],'idempotency_key':'recovery_confirm'}
            confirmed=post(base+'/consult/'+cid+'/quotes/'+q['id']+'/confirm',confirm_payload)
            case_payload={'expected_version':confirmed['version'],'idempotency_key':'recovery_case',
                'actor':'Invented recovery operator','order_id':confirmed['order']['id'],'issue_kind':'policy',
                'issue':'Check draft policy before purchase','request':{'message_id':'recovery_message','start':0,'end':len(text)},
                'next_action':'Review draft with customer','handoff_reason':'Draft is not a purchase'}
            case=post(base+'/care/'+cid+'/cases',case_payload)
            expected=SQLiteStore(original).get(wid);expected_hash=digest(expected)
            first_revision=client.get(base+'/history/1').json()['workspace']
            cli('backup',original,snapshot)
            snapshot_quota=quota_rows(snapshot)
            snapshot_history_count=commands[-1]['result']['history_entries']
            checkpoints['backup_verifies_revision_history']=snapshot_history_count>=expected['version']
            checkpoints['live_backup_sales_graphs_and_auth_verified']=commands[-1]['result']['sales_graphs']=='ok'
            # A later change is deliberately outside the recovery point.
            later=shop_input()['customers'][0]|{'name':'Later change outside snapshot'}
            p=post(base+'/data/preview',{'expected_version':case['version'],'data':{'source':'After backup invented edit','customers':[later]}})
            post(base+'/data/commit',{'expected_version':p['version'],'data':p['data'],
                'preview_digest':p['digest'],'idempotency_key':'recovery_later_edit'})
            checkpoints['original_continues_after_snapshot']=SQLiteStore(original).get(wid)!=expected
        original_hash=hashlib.sha256(original.read_bytes()).hexdigest()
        snapshot_hash=hashlib.sha256(snapshot.read_bytes()).hexdigest()
        restored_report=cli('restore',snapshot,restored)
        checkpoints['quota_counters_preserved_before_new_requests']=quota_rows(restored)==snapshot_quota
        checkpoints['restored_budget_held_without_model_call']=restored_report['charged_or_reserved_microusd']==5_000_000
        checkpoints['snapshot_document_exact_before_restart']=digest(SQLiteStore(restored).get(wid))==expected_hash
        if managed:
            store=SQLiteStore(restored)
            checkpoints['restore_locks_all_managed_keys']=not store.authorized(wid,secret) and not store.authorized(wid,delegated)
            keyfile=Path(temp)/'private-recovered-owner.key'
            args=[sys.executable,'-m','app.access_recovery','--database',str(restored),'--workspace',wid,
                  '--name','Recovered owner','--token-file',str(keyfile)]
            p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=30)
            if p.returncode:raise AssertionError('offline_owner_recovery_failed')
            result=json.loads(p.stdout);commands.append({'command':'recover_owner','result':{'recovered':result['recovered']}})
            replacement=keyfile.read_text(encoding='utf-8').strip();client.headers['Authorization']='Bearer '+replacement
            checkpoints['offline_owner_key_active_old_keys_stay_revoked']=store.authorized(wid,replacement) and not store.authorized(wid,secret) and not store.authorized(wid,delegated)
        verified=cli('verify',restored)
        if managed:
            checkpoints['access_lock_and_new_owner_append_private_history']=verified['history_chains']==2 and verified['history_entries']==snapshot_history_count+2
        with local_server(restored) as origin:
            base=origin+'/api/sales/'+wid
            capabilities=client.get(origin+'/api/workspace').json()
            checkpoints['past_and_snapshot_revisions_survive_restore_exactly']=(client.get(base+'/history/1').json()['workspace']==first_revision
                and client.get(base+'/history/'+str(expected['version'])).json()['workspace']==expected)
            checkpoints['restored_runtime_disables_model_configuration']=capabilities['recovery_reconciliation_required'] and not capabilities['provider_configured']
            response=client.get(base);response.raise_for_status()
            checkpoints['token_and_workspace_survive_restore']=digest(SQLiteStore(restored).get(wid))==expected_hash
            checkpoints['fresh_unauthorized_client_rejected']=httpx.get(base,trust_env=False,timeout=5).status_code==404
            repeat=post(base+'/consult/'+cid+'/quotes/'+q['id']+'/confirm',confirm_payload)
            checkpoints['confirmed_order_replay_is_identical']=repeat['replayed'] and repeat['order']==confirmed['order']
            if managed:
                repeated=client.post(base+'/care/'+cid+'/cases',json=case_payload)
                checkpoints['new_owner_cannot_impersonate_old_care_actor']=repeated.status_code==409
                read_case=client.get(base+'/care/'+cid+'/cases/'+case['case']['id']).json()
                stored_case=next(c for c in expected['workflow']['cases'] if c['id']==case['case']['id'])
                checkpoints['old_care_history_stays_identical']=read_case['case']==stored_case
            else:
                repeat_case=post(base+'/care/'+cid+'/cases',case_payload)
                checkpoints['care_receipt_replays_after_restore']=repeat_case['replayed'] and repeat_case['case']==case['case']
            checkpoints['data_receipt_replays_after_restore']=post(base+'/data/commit',data_payload)['replayed']
            checkpoints['replays_do_not_change_business_document']=digest(SQLiteStore(restored).get(wid))==expected_hash
            checkpoints['care_context_reads_same_customer_and_order']=client.get(base+'/care/'+cid,
                params={'order_id':confirmed['order']['id']}).json()['customer']['id']=='test_customer'
        checkpoints['source_and_backup_files_unchanged_by_restore']=(hashlib.sha256(original.read_bytes()).hexdigest()==original_hash
            and hashlib.sha256(snapshot.read_bytes()).hexdigest()==snapshot_hash)
    result={'passed':all(checkpoints.values()),'checkpoints':checkpoints,'cli':commands,
            'real_model_calls':0,'real_shop_or_reviewer':False,'host_recovery':False,
            'note':'Local disposable HTTP processes and new DB paths only; point-in-time recovery excludes later edits.'}
    Path(out).mkdir(parents=True,exist_ok=True)
    (Path(out)/('managed-recovery-drill.json' if managed else 'recovery-drill.json')).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    return result
