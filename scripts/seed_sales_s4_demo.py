"""Persist a native S4 case/packet/reopen demo; synthetic actions, no model."""
import json
from pathlib import Path
import secrets
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def main():
    from app.sales.care_demo import bundle
    from app.sales.care import CareService
    from app.sales.care_models import CaseCreate,CaseAction,GapCreate,ManualTask,ManualEvent
    from app.sales.importer import commit,preview
    from app.storage.sqlite import SQLiteStore
    from sales_s4_restart import stable_packet
    access_path=ROOT/'.runtime/sales-s4-demo-access.json';access_path.parent.mkdir(exist_ok=True)
    if access_path.exists():access=json.loads(access_path.read_text(encoding='utf-8'))
    else:
        access={'key':secrets.token_hex(24),'token':secrets.token_urlsafe(36)}
        with access_path.open('x',encoding='utf-8') as file:json.dump(access,file)
    store=SQLiteStore(ROOT/'.runtime/sales-s4-demo.sqlite3');inputs=bundle()
    imported=commit(store,inputs,name='Demo bàn giao S4',import_key=access['key'],token=access['token'],preview_digest=preview(inputs)['digest'])
    wid,cid=imported['workspace_id'],'care_demo';care=CareService(store)
    def request(model,key,**fields):
        return model(expected_version=store.get(wid)['version'],idempotency_key=key,actor='Nhân viên demo synthetic',**fields).model_dump(mode='json')
    message=next(c for c in inputs['conversations'] if c['id']==cid)['messages'][0]
    span={'message_id':message['id'],'start':0,'end':len(message['text'])}
    staff=next(c for c in inputs['conversations'] if c['id']==cid)['messages'][1]
    created=care.create(wid,cid,access['token'],request(CaseCreate,'s4_demo_create',order_id='order_demo_1',issue_kind='refund',
        issue='Khách báo sạc lỗi và muốn hoàn tiền',request=span,shop_agreements=[{'message_id':staff['id'],'start':0,'end':len(staff['text'])}],
        next_action='Đối chiếu policy lúc mua và ảnh lỗi, giao người duyệt',handoff_reason='Hoàn tiền cần người có quyền quyết định',unknowns=['Chưa có ảnh lỗi được đối chiếu']))
    case_id=created['case']['id']
    def action(kind,key,**fields):
        return care.action(wid,cid,case_id,access['token'],request(CaseAction,key,action=kind,reason=fields.pop('reason',key),**fields))
    action('assign','s4_demo_assign',owner='Lan · demo')
    action('waiting_customer','s4_demo_wait_customer',next_action='Khách gửi ảnh lỗi',reason='Cần xác minh lỗi trước quyết định')
    action('record_action','s4_demo_checked',reason='Đã đối chiếu returns_v1 lúc mua và phân biệt v2 hiện tại')
    action('waiting_shop','s4_demo_wait_shop',next_action='Người phụ trách shop kiểm tra ảnh',reason='Cần người duyệt quyền lợi')
    action('resolve','s4_demo_resolve',work_confirmed=True,reason='Thao tác demo: người phụ trách xác nhận công việc đã giải quyết; không thực hiện hoàn tiền')
    action('reopen','s4_demo_reopen',next_action='Lan đối chiếu thông tin lỗi bổ sung',reason='Khách bổ sung lỗi mới trong demo')
    care.event(wid,cid,'order_demo_1',access['token'],request(ManualEvent,'s4_demo_manual_event',
        at='2026-11-27T11:00:00+07:00',kind='customer_report',source='Nhân viên ghi thông tin giả lập',note='Khách báo lại đã nhận; không là tracking hãng vận chuyển'))
    care.gap(wid,cid,case_id,access['token'],request(GapCreate,'s4_demo_gap',entity_type='policy',entity_id='returns_v1',
        field='fault_evidence',question='Cần bằng chứng lỗi nào trước khi xét?',evidence=span,dependency='Quyết định quyền lợi',owner='Lan · demo'))
    care.manual_task(wid,cid,case_id,access['token'],request(ManualTask,'s4_demo_manual_task',title='Đối chiếu ảnh lỗi bổ sung',
        owner='Lan · demo',due_at='2026-11-29T16:00:00+07:00',evidence=span))
    access.update(workspace_id=wid,conversation_id=cid,case_id=case_id)
    access_path.write_text(json.dumps(access,indent=2)+'\n',encoding='utf-8')
    readback=CareService(SQLiteStore(store.path)).get(wid,cid,case_id,access['token'])
    out=ROOT/'evaluation/results/sales-workflow';out.mkdir(parents=True,exist_ok=True)
    (out/'s4-demo-handoff.json').write_text(json.dumps(readback,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    result={'database':'.runtime/sales-s4-demo.sqlite3','workspace_id':wid,'case_id':case_id,
        'status':readback['case']['status'],'history_events':len(readback['case']['history']),
        'readback_same_stored_case_and_packet_context':stable_packet(readback)==stable_packet(care.get(wid,cid,case_id,access['token'])),
        'purchase_policy':readback['handoff']['policy_at_handoff']['basis'],'manual_task_count':len(readback['tasks']),
        'proposed_gap_count':len(readback['gaps']),'origin':'synthetic_native_manual_no_human_approval',
        'f10_extraction':False,'real_model_calls':0,'actual_api_charge_microusd':0}
    (out/'s4-demo.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2));return 0


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');raise SystemExit(main())
