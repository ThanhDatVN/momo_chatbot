"""Invented policy sources on new disposable stores only; approvals are fixtures, not human review."""
import asyncio
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from app.sales.data_adapter import starter_bundle
from app.sales.importer import commit,preview
from app.sales.consultation import ConsultationService

CONDITIONAL='Chỉ đổi trong 7 ngày khi hàng chưa sử dụng và còn hóa đơn. Không đổi hàng đã tháo tem; hàng đặt riêng không áp dụng. Phí giao khi đổi do khách chịu.'
TEXTS={'returns':CONDITIONAL,'warranty':'Bảo hành lỗi kỹ thuật trong 12 tháng khi có thông tin đơn mua. Không bảo hành rơi vỡ, vào nước hoặc tự sửa chữa.',
    'shipping':'Phí giao tính theo vùng nhận và được xác nhận trong báo giá. Ngày lễ hoặc khu vực ngoài tuyến cần kiểm tra lại; chưa cam kết thời gian giao.'}
QUESTIONS={'returns':'Mình mua 8 ngày rồi, đã tháo tem và mất hóa đơn. Có đổi trả miễn phí được không?',
    'warranty':'Mình đã làm rơi sản phẩm, chính sách bảo hành thế nào?',
    'shipping':'Chính sách giao hàng và phí ship tới vùng A thế nào?'}


def setup_policy_case(store,case='conditional',topic='returns'):
    secret='policy_fixture_secret_'+case*5;bundle=starter_bundle()
    imported=commit(store,bundle,name='Invented policy '+case,import_key='policy_'+case,token=secret,preview_digest=preview(bundle)['digest'])
    wid=imported['workspace_id'];doc=store.get(wid);at=datetime.now(timezone.utc)
    policy=next(p for p in doc['workflow']['policies'] if p['topic']==topic)
    policy.update(text=TEXTS[topic],effective_from=(at-timedelta(days=1)).isoformat(),effective_to=(at+timedelta(days=1)).isoformat())
    policy['review']={'status':'approved','reviewer':'Synthetic fixture, not human review','reviewed_at':at.isoformat()}
    if case=='pending':policy['review']={'status':'pending','reviewer':None,'reviewed_at':None}
    elif case=='expired':policy['effective_to']=(at-timedelta(hours=1)).isoformat()
    elif case=='future':policy['effective_from']=(at+timedelta(hours=1)).isoformat()
    elif case=='oversized':policy['text']=(CONDITIONAL+' Điều kiện bổ sung phải được đọc đầy đủ; không bỏ ngoại lệ. '*80)[:3900]
    elif case=='multiple':
        other=deepcopy(policy);other['id']='policy_additional_returns';other['version']=2
        other['text']='Nguồn thứ hai: đổi trong 3 ngày, chỉ hàng nguyên hộp. Không áp dụng hàng đã dùng.'
        doc['workflow']['policies'].append(other)
    doc['audit'].append({'kind':'setup_synthetic_policy_fixture','at':at.isoformat(),'actor':'test_fixture'})
    version=store.put(wid,doc,expected_version=doc['version'])
    detail=asyncio.run(ConsultationService(store).turn(wid,None,{'expected_version':version,'message_id':'policy_question',
        'role':'customer','text':QUESTIONS[topic],'mode':'rules'},customer_id='customer_demo_1'))
    return wid,detail['conversation']['id'],secret,detail
