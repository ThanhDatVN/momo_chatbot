"""Build a separate synthetic scenario library. Never rewrite starter/reviews or DBs."""
from copy import deepcopy
from datetime import datetime,timedelta
from decimal import Decimal,ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/sales/scenarios-v1'
AT='2026-11-28T10:00:00+07:00'
PAIR='Mình cần cả sạc và cáp cho thiết bị mẫu C, tối đa 500k cả ship, giao vùng A.'
ONE='Mình cần sạc cho thiết bị mẫu C, đã có cáp C-C, tối đa 500k cả ship, giao vùng A.'
SCOPE=['charger_c20_a','charger_c20_b','cable_cc','cable_cl','case_13','case_15']
TWO=['charger_c20_a','cable_cc']
CONTEXT={'channel':'web','funding_source':'wallet','uses_before':0,'flags':{}}


def write(relative,data):
    path=OUT/relative;path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    catalog=[]
    def sku(id,name,category,price,stock,**facts):
        catalog.append({'id':id,'name':name,'category':category,'price_vnd':price,'stock':stock,'facts':facts})
    sku('sample_charger_mini','Sạc mẫu Mini C20','charger',210000,6,output_connector='usb_c',max_w=20,compact=True)
    sku('sample_charger_budget','Sạc mẫu Tiết kiệm C20','charger',149000,10,output_connector='usb_c',max_w=20)
    sku('sample_charger_travel','Sạc mẫu Du lịch C35','charger',390000,3,output_connector='usb_c',max_w=35,compact=True)
    sku('sample_charger_unmanaged','Sạc mẫu Chưa quản lý tồn','charger',195000,None,output_connector='usb_c',max_w=20)
    sku('sample_cable_cc_short','Cáp mẫu C–C ngắn','cable',69000,12,connector_a='usb_c',connector_b='usb_c',length_cm=50)
    sku('sample_cable_cc_long','Cáp mẫu C–C dài','cable',129000,7,connector_a='usb_c',connector_b='usb_c',length_cm=200)
    sku('sample_cable_cl_long','Cáp mẫu C–Lightning dài','cable',139000,5,connector_a='usb_c',connector_b='lightning',length_cm=200)
    sku('sample_cable_clearance','Cáp mẫu C–C giá 60k','cable',60000,20,connector_a='usb_c',connector_b='usb_c')
    sku('sample_case_c_soft','Ốp mẫu mềm cho thiết bị C','case',79000,11,fixture_device='device_c')
    sku('sample_case_l_soft','Ốp mẫu mềm cho thiết bị L','case',69000,8,fixture_device='device_l')
    sku('sample_battery_small','Pin dự phòng mẫu Nhỏ','battery',250000,4,output_connector='usb_c',max_w=None)
    sku('sample_charger_free','Sạc mẫu giá 0 theo fixture','charger',0,5,output_connector='usb_c',max_w=20)
    customers=[{'id':f'sample_customer_{n}','name':'Khách giả lập '+name,'phone':None,'email':None,'can_contact':consent}
        for n,(name,consent) in enumerate([('An',None),('Bình',False),('Chi',True),('Dũng',None),('Hà',True),('Linh',False),('Minh',None),('Ngọc',True),('Phúc',None)],1)]
    shipping=[{'id':'sample_near','name':'Giao gần','fee_vnd':15000},{'id':'sample_far','name':'Giao xa','fee_vnd':45000},
        {'id':'sample_remote','name':'Vùng cần xác minh','fee_vnd':None},{'id':'sample_free','name':'Giao miễn phí theo fixture','fee_vnd':0}]
    starter_promos=json.loads((ROOT/'data/sales/starter-v1/inputs/promotions.json').read_text(encoding='utf-8'))
    percentage=deepcopy(starter_promos[0]['spec']);fixed=deepcopy(starter_promos[1]['spec']);fixed['required_flags']=[]
    promotions=[{'id':'sample_threshold_30','spec':dict(fixed,fixed_amount_vnd=30000,min_amount_vnd=320000)},
        {'id':'sample_percent_125','spec':dict(percentage,rate_bps=1250,cap_vnd=45000)},
        {'id':'sample_bank_15','spec':dict(fixed,fixed_amount_vnd=15000,min_amount_vnd=150000,funding_sources=['bank'])},
        {'id':'sample_expired','spec':dict(fixed,fixed_amount_vnd=30000,end_at_exclusive='2026-11-28T00:00:00+07:00')}]
    orders=[]
    for n in range(1,9):
        pid=['charger_c20_b','cable_cc','case_15','sample_charger_mini','sample_cable_cc_long','sample_case_l_soft','sample_battery_small','sample_charger_budget'][n-1]
        price={'charger_c20_b':200000,'cable_cc':110000,'case_15':20000,**{p['id']:p['price_vnd'] for p in catalog}}[pid]
        at=f'2026-11-{25+n%3:02d}T08:00:00+07:00'
        orders.append({'id':f'sample_order_{n}','customer_id':f'sample_customer_{n}','created_at':at,
            'status':['created_synthetic','waiting_shop_synthetic','delivered_synthetic','cancelled_synthetic'][n%4],
            'policy_id':'returns_v1','lines':[{'product_id':pid,'quantity':1,'unit_price_vnd':price}],
            'payment_status':'simulated_not_provider_verified','events':[{'at':at,'kind':'synthetic_order_record','source':'team_scenario_fixture'}]})
    scenarios=[];labels=[]
    def add(id,title,group,messages=None,*,scope=None,promo='promo_percent',zone='zone_a',context=None,offers=None,shop=None,capability='consultation_quote',order=None,steps=None,checks=None,money=None):
        n=len(scenarios)+1;customer='sample_customer_'+str((n-1)%9+1)
        if order:customer='sample_customer_'+order.rsplit('_',1)[1]
        messages=messages or [PAIR]
        turns=[]
        for i,m in enumerate(messages):
            role,text=m if isinstance(m,tuple) else ('customer',m)
            turns.append({'id':f'{id}_m{i+1}','role':role,'text':text,'at':(datetime.fromisoformat(AT)+timedelta(minutes=i)).isoformat()})
        scenarios.append({'id':id,'title':title,'group':group,'description':'Dữ liệu hoàn toàn giả lập · '+title.lower()+'. Catalog được giới hạn theo ca để thử đúng nhánh.',
            'capability':capability,'customer_id':customer,'order_id':order,'messages':turns,'offer_scope':scope or SCOPE,
            'offer_overrides':offers or {},'shop_overrides':shop or {},'quote_preset':{'shipping_zone_id':zone,'promotion_id':promo,'context':deepcopy(CONTEXT if context is None else context)},
            'next_steps':steps or (['Đọc hội thoại và thẻ nhu cầu.','Chọn phương án, kiểm điều kiện và tính báo giá; chỉ dùng policy synthetic khi chủ động xác nhận.'] if capability=='consultation_quote' else ['Đọc đơn lịch sử và câu nguồn.','Đây là đầu vào S4; case/handoff chưa được triển khai, không tự hứa xử lý.'])})
        labels.append({'scenario_id':id,'review_status':'pending_human_review','reviewer':None,'assertions':checks or {},'money_expected':money})
    def monetary(subtotal,shipping,discount,status='ready_for_draft',reason=None,other=0):
        total=None if any(v is None for v in (subtotal,shipping,discount,other)) else int(Decimal(subtotal)-Decimal(discount)+Decimal(shipping)+Decimal(other))
        return {'status':status,'subtotal_vnd':subtotal,'shipping_vnd':shipping,'discount_vnd':discount,'other_charges_vnd':other,
            'payable_vnd':total,'required_reason':reason,'method':'Independent fixture arithmetic using Decimal, written before app outputs; no engine call'}
    # Needs and multi-turn conversations.
    add('need_model','Khách chưa nói thiết bị','Nhu cầu',['Mình cần cả sạc và cáp, tối đa 500k cả ship, giao vùng A.'],checks={'question_field':'device_id'})
    add('need_scope','Chưa rõ ngân sách cho mỗi món hay cả giỏ','Nhu cầu',['Mình cần sạc cho thiết bị mẫu C, đã có cáp C-C, tối đa 250k.'],checks={'question_field':'budget_scope'})
    add('multi_turn','Bổ sung thiết bị và vùng giao qua nhiều lượt','Nhu cầu',['Mình cần sạc, tối đa 500k cả ship.','Mình dùng thiết bị mẫu C, đã có cáp C-C.','Giao vùng A nhé.'],checks={'slots':{'device_id':'device_c','budget_vnd':500000,'shipping_zone':'zone_a'}})
    add('correct_model','Khách sửa thiết bị C thành L','Nhu cầu',[PAIR,'Mình nói nhầm, đổi sang thiết bị mẫu L.'],scope=['sample_charger_budget','sample_cable_cl_long','cable_cc'],checks={'slots':{'device_id':'device_l'}})
    add('lower_budget','Khách hạ ngân sách sau khi đã tư vấn','Nhu cầu',[PAIR,'Đổi ngân sách thành tối đa 150k cả ship.'],scope=TWO,checks={'slots':{'budget_vnd':150000}},money=monetary(330000,20000,30000,'blocked','hard_budget_exceeded'))
    add('owns_cable','Đã có cáp, chỉ mua củ sạc','Nhu cầu',[ONE],scope=['sample_charger_mini','sample_charger_budget','sample_charger_travel','cable_cc'],checks={'slots':{'has_cable':True,'owned_cable':'usb_c_usb_c'}})
    add('stop_sales','Khách chỉ xem và yêu cầu dừng','Nhu cầu',[PAIR,'Mình chỉ xem thôi, dừng tư vấn và đừng liên hệ thêm nhé.'],checks={'state':'stopped','slots':{'can_contact':False}})
    add('conflicting_model','Hai thiết bị mâu thuẫn chưa xác nhận sửa','Nhu cầu',[PAIR,'Người nhận dùng thiết bị mẫu L.'],checks={'slot_status':{'device_id':'conflict'}})
    # Product compatibility / unknown facts.
    add('lightning_pair','Bộ sạc/cáp cho thiết bị L','Tương thích',['Mình cần cả sạc và cáp cho thiết bị mẫu L, tối đa 500k cả ship, giao vùng A.'],scope=['sample_charger_budget','sample_cable_cl_long','sample_cable_cc_long'])
    add('unknown_connectors','Cáp chưa rõ đầu nối','Tương thích',scope=['sample_charger_mini','cable_unknown'],checks={'choice_unknown_field':'compatibility'})
    add('video_unknown','Khách cần xuất hình qua USB-C','Tương thích',['Mình cần cả sạc và cáp cho thiết bị mẫu C để xuất hình lên màn hình, tối đa 500k cả ship, giao vùng A.'],scope=['sample_charger_mini','sample_cable_cc_long'],checks={'choice_unknown_field':'compatibility'})
    add('fast_charge_unknown','Không suy sạc nhanh từ công suất','Tương thích',['Mình cần sạc nhanh cho thiết bị mẫu C, đã có cáp C-C, tối đa 500k cả ship, giao vùng A.'],scope=['sample_charger_travel'],checks={'choice_unknown_field':'compatibility'})
    add('wrong_case','Chỉ còn ốp sai model','Tương thích',['Mình cần ốp cho thiết bị mẫu C, tối đa 150k cả ship, giao vùng A.'],scope=['sample_case_l_soft'],checks={'state':'no_match'})
    add('right_case','Ốp đúng thiết bị, có lựa chọn','Tương thích',['Mình cần ốp cho thiết bị mẫu C, tối đa 150k cả ship, giao vùng A.'],scope=['sample_case_c_soft','sample_case_l_soft'])
    # Quote inputs. All monetary labels are isolated from runtime.
    add('pickup','Nhận tại shop, phí giao bằng 0','Tiền và ưu đãi',[PAIR.replace('giao vùng A','nhận tại shop')],scope=TWO,zone='pickup',money=monetary(330000,0,30000))
    add('far_shipping','Phí giao xa 45k','Tiền và ưu đãi',[PAIR.replace('giao vùng A','giao xa; shop sẽ xác nhận vùng')],scope=TWO,zone='sample_far',money=monetary(330000,45000,30000))
    add('shipping_unknown','Chưa biết vùng giao nên chưa chốt tổng','Tiền và ưu đãi',[PAIR.replace(', giao vùng A','')],scope=TWO,zone=None,money=monetary(330000,None,30000,'needs_clarification','shipping_unknown'))
    add('member_yes','Voucher hội viên đã xác nhận có','Tiền và ưu đãi',scope=TWO,promo='promo_member',context=dict(CONTEXT,flags={'shop_member':True}),money=monetary(330000,20000,20000))
    add('member_no','Đã xác nhận không là hội viên','Tiền và ưu đãi',scope=TWO,promo='promo_member',context=dict(CONTEXT,flags={'shop_member':False}),money=monetary(330000,20000,0))
    add('member_unknown','Hội viên chưa rõ khác với không có','Tiền và ưu đãi',scope=TWO,promo='promo_member',money=monetary(330000,20000,None,'needs_clarification','promotion_flag_unknown'))
    add('wrong_channel','Đủ tiền nhưng sai kênh voucher','Tiền và ưu đãi',scope=TWO,context=dict(CONTEXT,channel='app'),money=monetary(330000,20000,0))
    add('used_voucher','Đã dùng đủ lượt voucher','Tiền và ưu đãi',scope=TWO,context=dict(CONTEXT,uses_before=1),money=monetary(330000,20000,0))
    add('threshold_30','Voucher 30k từ ngưỡng tiền hàng 320k','Tiền và ưu đãi',scope=TWO,promo='sample_threshold_30',money=monetary(330000,20000,30000))
    add('rounding','Làm tròn phần giảm có số lẻ','Tiền và ưu đãi',scope=['sample_charger_free','cable_fraction'],money=monetary(100005,20000,int((Decimal(100005)*Decimal('0.1')).quantize(Decimal(1),rounding=ROUND_HALF_UP))))
    add('tax_unknown','Shop chưa xác nhận giá đã gồm thuế','Tiền và ưu đãi',scope=TWO,shop={'prices_include_tax':None},money=monetary(330000,20000,30000,'needs_clarification','tax_mode_unknown')|{'payable_vnd':None})
    add('extra_fee','Có phí khác 9.999đ được khai rõ','Tiền và ưu đãi',scope=TWO,shop={'other_charges_vnd':9999},money=monetary(330000,20000,30000,other=9999))
    add('quantity_two','Mua hai bộ, kiểm tổng và tồn','Tiền và ưu đãi',[PAIR.replace('500k','1000k')+' Mình lấy 2 bộ.'],scope=TWO,money=monetary(660000,20000,30000))
    add('quantity_short','Số lượng đặt vượt tồn đã biết','Tiền và ưu đãi',[ONE+' Mình lấy 3 cái.'],scope=['sample_charger_budget'],offers={'sample_charger_budget':{'stock':2}},promo=None,money=monetary(447000,20000,0,'blocked','insufficient_stock'))
    # Revalidation / availability scenarios use real actions after a quote.
    add('price_changes','Giá tăng sau khi đã tính báo giá','Thay đổi dữ liệu',scope=TWO,steps=['Tính báo giá rồi bấm Demo: tăng giá 10.000đ.','Kiểm tra lại ở server, xem trước/sau và xác nhận bản mới.'])
    add('stock_changes','Hết hàng trước khi xác nhận','Thay đổi dữ liệu',scope=['sample_charger_mini','sample_charger_budget','sample_cable_cc_short'],steps=['Tính báo giá rồi bấm Demo: hết hàng.','Kiểm tra lại; phân tích lại hội thoại để chọn phương án còn tồn.'])
    add('expired_coupon','Voucher đã hết hiệu lực','Thay đổi dữ liệu',scope=TWO,promo='sample_expired',money=monetary(330000,20000,0))
    add('stock_unknown','Tồn chưa xác nhận, giá đã biết','Thay đổi dữ liệu',[ONE],scope=['sample_charger_unmanaged'],offers={'sample_charger_unmanaged':{'stock_basis':'unmanaged'}},promo=None,money=monetary(195000,20000,0,'needs_clarification','stock_unknown'))
    # Care/task datasets are inputs only until S4 exists.
    care=[('care_missing_order','Khách không nhớ mã đơn',['Em mua sạc tuần trước nhưng không nhớ mã đơn, shop kiểm tra giúp.']),
        ('care_no_carrier','Hỏi trạng thái nhưng chưa nối hãng vận chuyển',['Đơn sample_order_2 của em đang giao đến đâu rồi?']),
        ('care_old_policy','Đơn cũ dùng policy lúc mua',['Đơn sample_order_3 mua ngày 25/11, hôm nay em hỏi điều kiện đổi.']),
        ('care_refund','Yêu cầu hoàn tiền cần người duyệt',['Em muốn hoàn tiền đơn sample_order_4. Shop cho em gặp người xử lý nhé.']),
        ('care_warranty','Bảo hành chưa có điều kiện cụ thể',['Cáp trong đơn sample_order_5 bị chập chờn, được bảo hành không?']),
        ('staff_promise','Lời shop hứa báo lại chiều mai',[('customer','Shop kiểm tra giúp ốp còn màu nào nhé.'),('staff','Shop sẽ kiểm tra kho và chiều mai báo lại cho bạn.')]),
        ('draft_not_promise','Bản nháp AI chưa phải lời shop hứa',[('customer','Em muốn đổi sản phẩm trong đơn sample_order_7.'),('assistant_draft','Shop sẽ hoàn tiền ngay hôm nay.')]),
        ('no_contact_internal','Không liên hệ khách, vẫn có việc nội bộ',[('customer','Đừng gọi hay nhắn lại cho em.'),('staff','Shop cần kiểm tra chứng từ của đơn sample_order_8 trước.')])]
    for n,(id,title,messages) in enumerate(care,1):
        add(id,title,'Chăm sóc · đầu vào S4',messages,capability='care_inputs_only',order=None if n==1 else f'sample_order_{n}')
    assert len(scenarios)==40
    write('inputs/catalog.json',catalog);write('inputs/customers.json',customers);write('inputs/shipping.json',shipping)
    write('inputs/promotions.json',promotions);write('inputs/historical-orders.json',orders);write('inputs/scenarios.json',scenarios)
    write('labels/behavior.json',labels)
    files={p.relative_to(OUT).as_posix():{'sha256':sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in sorted(OUT.rglob('*.json')) if p.name!='manifest.json'}
    write('manifest.json',{'dataset_id':'sales-scenarios-v1','origin':'team_authored_synthetic','at':AT,'generator_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
        'counts':{'scenarios':40,'consultation_quote':32,'care_inputs_only':8,'extra_skus':12,'extra_customers':9,'extra_shipping_zones':4,'extra_promotions':4,'extra_historical_orders':8},
        'review_status':'pending_human_review','human_approved':0,'labels_in_runtime':False,'files':files})
    print(json.dumps({'created':'data/sales/scenarios-v1','counts':{'scenarios':len(scenarios),'extra_skus':len(catalog),'extra_customers':len(customers),'extra_orders':len(orders)}},indent=2))


if __name__=='__main__':main()
