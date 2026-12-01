"""Actual HTTP process stop/restart against one disposable SQLite database."""
import json
from pathlib import Path
import secrets
import httpx
from local_server import local_server


def check(temp,out):
    database=Path(temp)/'restart.sqlite3';token=secrets.token_urlsafe(36)
    headers={'Authorization':'Bearer '+token}
    with httpx.Client(trust_env=False,timeout=15,headers=headers) as client:
        def post(url,body):
            r=client.post(url,json=body);r.raise_for_status();return r.json()
        with local_server(database) as origin:
            bundle=client.get(origin+'/api/sales/imports/quote-starter').json()['bundle']
            preview=post(origin+'/api/sales/imports/preview',{'bundle':bundle})
            imported=post(origin+'/api/sales/imports/restart_s3',{'bundle':preview['bundle'],'preview_digest':preview['digest'],'name':'Synthetic restart S3'})
            wid=imported['workspace_id'];consult=origin+'/api/sales/'+wid+'/consult'
            turn=post(consult,{'expected_version':1,'customer_id':'customer_demo_1','message_id':'restart_intro','role':'customer','mode':'rules',
                'text':'Mình cần cả sạc và cáp cho thiết bị mẫu C, tối đa 350k cả ship, giao vùng A.'})
            cid=turn['conversation']['id'];choice=next(c for c in turn['recommendation']['choices'] if 'charger_c20_a' in c['product_ids'])
            path='/api/sales/'+wid+'/consult/'+cid+'/quotes'
            quote=post(origin+path,{'expected_version':turn['version'],'recommendation_id':turn['recommendation']['id'],'choice_id':choice['id'],
                'quantities':{o:1 for o in choice['offer_ids']},'shipping_zone_id':'zone_a','promotion_id':'promo_percent',
                'context':{'channel':'web','funding_source':'wallet','uses_before':0},'allow_synthetic_fixture':True})
            q=quote['quote'];payload={'expected_version':quote['version'],'quote_version':q['version'],'idempotency_key':'restart_confirm',
                'acknowledged_snapshot_hash':q['snapshot_hash']}
            first=post(origin+path+'/'+q['id']+'/confirm',payload)
        # The first server has exited. Start a new process, new port, same disk DB.
        with local_server(database) as second:
            replay=post(second+path+'/'+q['id']+'/confirm',dict(payload,expected_version=1))
            readback=client.get(second+path+'/'+q['id']).json()
            assert replay['replayed'] and replay['order']==first['order']==readback['order']
            state=client.get(second+'/api/sales/'+wid).json();wf=state['workflow']
            assert len([o for o in wf['orders'] if o['kind']=='quote_draft'])==len(wf['quote_confirmations'])==len(wf['quote_idempotency'])==1
            assert len([a for a in state['audit'] if a['kind']=='confirm_quote_draft'])==1
            unauthorized=client.post(second+path+'/'+q['id']+'/confirm',headers={'Authorization':'Bearer wrong'},json=payload)
            assert unauthorized.status_code==404
            conflict=client.post(second+path+'/'+q['id']+'/confirm',json=dict(payload,acknowledged_snapshot_hash='0'*64))
            assert conflict.status_code==409
            assert not replay['order']['stock_reserved'] and replay['order']['payment_status']=='not_connected'
    result={'passed':True,'actual_process_restart':True,'new_port_same_database':True,'replay_before_old_expected_version':True,
        'same_order_snapshot':True,'one_order_confirmation_receipt_audit':True,'unauthorized_replay_http':404,'changed_payload_http':409,
        'order_kind':first['order']['kind'],'stock_reserved':False,'payment_status':'not_connected','real_model_calls':0}
    (out/'s3-http-restart.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result
