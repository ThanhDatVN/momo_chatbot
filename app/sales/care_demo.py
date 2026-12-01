"""S4 synthetic INPUTS only, kept separate from expected/review artifacts."""
from app.sales.data_adapter import starter_bundle, record


def bundle():
    wf = starter_bundle()
    wf['dataset_id'] = 'sales-care-s4-demo'
    wf['conversations'].append(record('care_demo', wf['shop']['id'], 'conversations') | {
        'customer_id': 'customer_demo_1', 'order_id': 'order_demo_1', 'messages': [
            {'id': 'care_request', 'role': 'customer', 'at': '2026-11-28T09:00:00+07:00',
             'text': 'Sạc ở đơn order_demo_1 bị lỗi. Mình muốn hoàn tiền, shop kiểm tra giúp nhé.'},
            {'id': 'care_staff', 'role': 'staff', 'at': '2026-11-28T09:05:00+07:00',
             'text': 'Shop đã nhận yêu cầu và sẽ kiểm tra đơn cùng policy lúc mua. Chưa duyệt hoàn tiền.'},
            {'id': 'care_draft', 'role': 'assistant_draft', 'at': '2026-11-28T09:06:00+07:00',
             'text': 'Shop sẽ hoàn tiền ngay và gọi lại chiều mai.'}]})
    return wf
