"""Actual HTTP process restart with one disposable S4 database."""
import json
from pathlib import Path
import secrets
import httpx
from copy import deepcopy
from local_server import local_server


def stable_packet(value):
    """Exclude only the read-time clock of the live policy view, not snapshots."""
    result = deepcopy(value)
    policy = result['handoff']['policy_now']
    policy.pop('captured_at', None)
    if policy['basis'] in {'draft_reference_only', 'current_reference_only'}:
        policy.pop('at', None)
    return result


def check(temp, out):
    database = Path(temp)/'restart-s4.sqlite3'
    headers = {'Authorization': 'Bearer '+secrets.token_urlsafe(36)}
    with httpx.Client(trust_env=False, timeout=15, headers=headers) as client:
        def post(url, body):
            r = client.post(url, json=body); r.raise_for_status(); return r.json()
        with local_server(database) as origin:
            inputs = client.get(origin+'/api/sales/imports/care-starter').json()['bundle']
            preview = post(origin+'/api/sales/imports/preview', {'bundle': inputs})
            imported = post(origin+'/api/sales/imports/restart_s4', {'bundle': inputs,'preview_digest':preview['digest'],'name':'Synthetic care restart'})
            path = '/api/sales/'+imported['workspace_id']+'/care/care_demo'
            message = next(c for c in inputs['conversations'] if c['id']=='care_demo')['messages'][0]
            payload = {'expected_version':1,'idempotency_key':'restart_create','actor':'Synthetic staff',
                'order_id':'order_demo_1','issue_kind':'refund','issue':'Synthetic fault report',
                'request':{'message_id':message['id'],'start':0,'end':len(message['text'])},
                'next_action':'Check purchase policy and evidence','handoff_reason':'Requires human decision'}
            first = post(origin+path+'/cases', payload); case_id = first['case']['id']
            def action(action, key, **values):
                version = client.get(origin+path).json()['version']
                return post(origin+path+'/cases/'+case_id+'/actions', {'expected_version':version,'idempotency_key':key,
                    'actor':'Synthetic staff','action':action,'reason':key,**values})
            action('assign','assign',owner='Demo owner')
            action('waiting_customer','wait_customer',next_action='Customer provides fault evidence')
            action('record_action','checked_policy')
            action('waiting_shop','wait_shop',next_action='Shop checks fault')
            action('resolve','confirmed_resolution',work_confirmed=True)
            reopened = action('reopen','new_fault',next_action='Check new fault report')
            prior = client.get(origin+path+'/cases/'+case_id).json()
        with local_server(database) as second:
            readback = client.get(second+path+'/cases/'+case_id).json()
            assert stable_packet(readback) == stable_packet(prior)
            replay = post(second+path+'/cases', payload)
            assert replay['replayed'] and replay['case']==first['case']
            latest = client.get(second+path+'/cases/'+case_id).json()
            assert stable_packet(latest)==stable_packet(prior) and latest['case']['status']=='assigned'
            assert len(client.get(second+path).json()['cases'])==1
            unauthorized = client.post(second+path+'/cases',headers={'Authorization':'Bearer wrong'},json=payload)
            assert unauthorized.status_code==404
            conflict = client.post(second+path+'/cases',json=payload|{'issue':'changed'})
            assert conflict.status_code==409
    result = {'passed':True,'actual_process_restart':True,'new_port_same_database':True,
        'create_replay_before_stale_version':True,'one_case':True,'same_stored_case_and_packet_context_after_restart':True,
        'comparison_excludes':'Only live policy evaluation timestamps; stored case/order/policy/evidence/history remain compared',
        'reopened_status':reopened['case']['status'],'history_events':len(prior['case']['history']),
        'unauthorized_replay_http':404,'changed_payload_http':409,'synthetic':True,'real_model_calls':0}
    (out/'s4-http-restart.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result
