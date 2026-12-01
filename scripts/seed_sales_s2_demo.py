"""Persistent S2 synthetic conversation, replay and reload proof; no app.main import/model."""
import asyncio
import json
from pathlib import Path
import secrets
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.sales.data_adapter import starter_bundle
from app.sales.importer import commit,preview
from app.sales.consultation import ConsultationService
from app.storage.sqlite import SQLiteStore


async def main():
    access_path=ROOT/'.runtime/sales-s2-demo-access.json';access_path.parent.mkdir(exist_ok=True)
    if access_path.exists():access=json.loads(access_path.read_text(encoding='utf-8'))
    else:
        access={'key':secrets.token_hex(24),'token':secrets.token_urlsafe(36)}
        with access_path.open('x',encoding='utf-8') as file:json.dump(access,file)
    store=SQLiteStore(ROOT/'.runtime/sales-s2-demo.sqlite3');bundle=starter_bundle()
    imported=commit(store,bundle,name='Demo tư vấn S2',import_key=access['key'],token=access['token'],preview_digest=preview(bundle)['digest'])
    wid=imported['workspace_id'];service=ConsultationService(store)
    request={'expected_version':store.get(wid)['version'],'message_id':'s2_synthetic_intro','role':'customer','mode':'rules','at':None,
             'text':'Mình cần sạc cho thiết bị mẫu C, đã có cáp C-C, tối đa 350k cả ship, giao vùng A.'}
    first=await service.turn(wid,None,request,customer_id='customer_demo_1')
    replay=await service.turn(wid,None,request,customer_id='customer_demo_1')
    access.update(workspace_id=wid,conversation_id=first['conversation']['id'])
    access_path.write_text(json.dumps(access,indent=2)+'\n',encoding='utf-8')
    restored=ConsultationService(SQLiteStore(store.path)).view(wid,first['conversation']['id'])
    assert replay['replayed'] and restored['profile']['id']==first['profile']['id']
    result={'database':'.runtime/sales-s2-demo.sqlite3','workspace_id':wid,'conversation_id':first['conversation']['id'],
            'profile_revision':first['profile']['revision'],'slots':{k:{'value':v['value'],'status':v['status']} for k,v in first['profile']['slots'].items()},
            'state':first['recommendation']['state'],'choice_count':len(first['recommendation']['choices']),
            'payable_values':[c['payable_vnd'] for c in first['recommendation']['choices']],
            'replay_without_duplicate':replay['replayed'],'reopened_readback_matches':True,'origin':'synthetic_script_not_real_customer',
            'real_model_calls':0,'human_approved':0}
    out=ROOT/'evaluation/results/sales-workflow/s2-demo.json';out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,ensure_ascii=True,indent=2))


if __name__=='__main__':asyncio.run(main())
