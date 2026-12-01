"""Finite catalog retrieval + explicit pass/fail/unknown constraints. No final quote."""
from itertools import product
import re
from app.sales.need_rules import folded
from app.sales.workflow import digest


def data_fingerprint(workflow):
    return digest({k:workflow[k] for k in ('shop','facts','offers','policies','shipping','promotions')})


def recommend(workflow,profile,conversation):
    slots=profile['slots'];facts={f['id']:f for f in workflow['facts']}
    def get(key,default=None):
        s=slots.get(key);return s['value'] if s and s['status']=='known' else default
    def question(field,text,reason): return {'field':field,'text':text,'reason':reason}
    warnings=['Dữ liệu demo giả lập, facts/policy còn chờ review.','Tiền hàng chỉ tham khảo; chưa là báo giá, chưa giữ tồn hoặc thanh toán.'] if workflow['shop']['origin']=='synthetic' else ['Facts chưa được duyệt không là bảo đảm sản phẩm thật.']
    if get('stopped') is True:
        return {'state':'stopped','question':None,'choices':[],'rejected':[],'no_match_reasons':[], 'warnings':warnings}
    q=None
    conflicts=[k for k,v in slots.items() if v['status']=='conflict']
    if conflicts: q=question(conflicts[0],'Bạn xác nhận lại thông tin đang mâu thuẫn giúp shop nhé.','Có hai giá trị khác nhau chưa có lời sửa/xác nhận rõ.')
    if 'budget_vnd' in conflicts:
        q=question('budget_vnd','Mức ngân sách bạn muốn áp dụng là bao nhiêu, cho mỗi món, cả giỏ hay gồm phí giao?',
                   'Chưa xác định chắc mức chi của khách từ câu gốc; không dùng giá sản phẩm thay ngân sách.')
    elif 'use_case' in conflicts:
        q=question('use_case','Bạn cần dùng phụ kiện vào việc gì?',
                   'Câu gốc có phủ định hoặc nhiều chức năng; cần xác nhận chức năng thực sự muốn dùng.')
    kind=get('product_type')
    if not q and not kind and 'product_type' not in slots: q=question('product_type','Bạn đang cần sạc, cáp, ốp hay pin dự phòng?','Cần loại hàng để giới hạn catalog phù hợp.')
    requires_device=kind in {'charger','cable','charger_cable','case'}
    if not q and requires_device and not get('device_id') and 'device_id' not in slots:
        q=question('device_id','Bạn dùng model thiết bị nào?','Model quyết định kiểm tra đầu nối hoặc đúng mẫu ốp.')
    if not q and kind=='charger' and get('has_cable') is None and 'has_cable' not in slots:
        q=question('has_cable','Bạn đã có cáp phù hợp chưa?','Giữ món khách đã có và tránh thêm cáp thừa.')
    if not q and kind=='charger' and get('has_cable') is True and not get('owned_cable') and 'owned_cable' not in slots:
        q=question('owned_cable','Cáp bạn đang có là C–C, C–Lightning hay loại nào?','Cần biết đường nối từ củ sạc tới thiết bị; không suy từ chữ có cáp.')
    if not q and get('budget_vnd') is not None and get('budget_scope') in {None,'unknown'} and slots.get('budget_scope',{}).get('status')!='unknown':
        q=question('budget_scope','Ngân sách này cho mỗi món, cả giỏ hay cả phí giao?','Không dùng giá mỗi món thay ngân sách cả giỏ.')
    if not q and get('budget_scope')=='including_shipping' and not get('shipping_zone') and 'shipping_zone' not in slots:
        q=question('shipping_zone','Bạn nhận tại shop hay giao khu vực nào?','Phí chưa xác định phải giữ unknown, không tự bằng 0.')
    if not q and requires_device and not get('use_case') and 'use_case' not in slots:
        q=question('use_case','Bạn cần sạc cơ bản, sạc nhanh hay xuất hình?','Cùng đầu nối không chứng minh mọi chức năng.')
    categories={'charger':['charger'],'charger_cable':['charger','cable'],'cable':['cable'],'case':['case'],'battery':['battery'],'accessory':['accessory']}.get(kind,[])
    if kind=='charger' and get('has_cable') is False: categories=['charger','cable']
    if kind=='charger_cable' and get('has_cable') is True: categories=['charger']
    words=set(re.findall(r'[a-z0-9]{3,}',folded(' '.join(m['text'] for m in conversation['messages'] if m['role']=='customer'))))
    pools=[]
    for category in categories:
        candidates=[o for o in workflow['offers'] if facts[o['product_id']]['attributes'].get('category',{}).get('value')==category]
        candidates.sort(key=lambda o:(-sum(w in folded(facts[o['product_id']]['name']) for w in words),o['id']))
        pools.append(candidates)
    combinations=list(product(*pools))[:200] if pools else []
    results=[];quantity=get('quantity',1)
    device=facts.get(get('device_id'))
    connector=device['attributes'].get('connector',{}).get('value') if device else None
    usecase=get('use_case')
    for combo in combinations:
        checks=[]
        def ref(kind,entity,field): return {'kind':kind,'id':entity['id'],'field':field,'source_ids':entity['source_ids']}
        def check(field,status,reason,refs=None,hard=True): checks.append({'field':field,'status':status,'hard':hard,'reason':reason,'refs':refs or []})
        for offer in combo:
            f=facts[offer['product_id']];attrs=f['attributes'];category=attrs['category']['value']
            check('active','pass' if offer['active'] else 'fail','Đang bán theo dữ liệu đã nhập.' if offer['active'] else 'Shop đã ngừng bán mã này.',[ref('offer',offer,'active')])
            stock=offer['stock']['value'] if offer['stock']['status']=='known' else None
            usable=offer['stock_basis']=='sellable'
            check('stock','unknown' if stock is None or not usable else 'pass' if stock>=quantity else 'fail',
                  'Chưa xác nhận số lượng có thể bán; không hứa có sẵn.' if stock is None or not usable else 'Đủ số lượng theo bản ghi hiện tại.' if stock>=quantity else 'Không đủ tồn đã biết.',[ref('offer',offer,'stock')])
            compatibility='unknown';reason='Chưa có model/use case hoặc facts đủ để xác minh chức năng.'
            references=[ref('fact',f,'attributes')]+([ref('fact',device,'attributes.connector')] if device else [])
            if device and device['origin']!=f['origin']:
                reason='Không gắn sản phẩm fixture với bảo đảm tương thích thiết bị hãng thật.'
            elif category=='case' and device:
                target=attrs.get('fixture_device',{}).get('value')
                compatibility='unknown' if target is None else 'pass' if target==device['id'] else 'fail'
                reason='Đúng model ốp theo dữ kiện đã nhập.' if compatibility=='pass' else 'Ốp thuộc model khác.' if compatibility=='fail' else reason
            elif category in {'charger','cable'} and device and connector and usecase=='basic_charging':
                if category=='cable':
                    a,b=attrs.get('connector_a',{}).get('value'),attrs.get('connector_b',{}).get('value')
                    charger=next((o for o in combo if facts[o['product_id']]['attributes']['category']['value']=='charger'),None)
                    output=facts[charger['product_id']]['attributes'].get('output_connector',{}).get('value') if charger else None
                    compatibility='fail' if b is not None and b!=connector else 'unknown' if a is None or b is None or output is None else 'pass' if a==output else 'fail'
                else:
                    output=attrs.get('output_connector',{}).get('value')
                    cable_offer=next((o for o in combo if facts[o['product_id']]['attributes']['category']['value']=='cable'),None)
                    if cable_offer:
                        ca=facts[cable_offer['product_id']]['attributes'];a=ca.get('connector_a',{}).get('value');b=ca.get('connector_b',{}).get('value')
                    else:
                        owned=get('owned_cable');a,b={'usb_c_usb_c':('usb_c','usb_c'),'usb_c_lightning':('usb_c','lightning'),'usb_a_usb_c':('usb_a','usb_c')}.get(owned,(None,None))
                    compatibility='unknown' if output is None or a is None or b is None else 'pass' if output==a and b==connector else 'fail'
                reason='Đường nối sạc cơ bản khớp dữ kiện đã nhập; không bảo đảm sạc nhanh/video.' if compatibility=='pass' else 'Đầu nối đã biết không khớp nhu cầu.' if compatibility=='fail' else 'Chưa đủ facts cho cả đường nối; cáp mua lẻ cần xác minh đầu ra củ sạc đang dùng.'
            elif category=='battery':
                reason='Thiếu cáp/giao thức cho use case pin dự phòng.'
            elif usecase in {'fast_charging','video'}:
                reason='Thiếu fact giao thức/chức năng; không suy sạc nhanh hoặc video từ USB-C/công suất.'
            check('compatibility',compatibility,reason,references)
        prices=[o['price_vnd']['value'] if o['price_vnd']['status']=='known' else None for o in combo]
        subtotal=sum(p*quantity for p in prices) if all(p is not None for p in prices) else None
        budget=get('budget_vnd');scope=get('budget_scope');budget_status='unknown'
        budget_reason='Chưa có phạm vi/ngân sách để kết luận; giá hiển thị không là tổng cuối.'
        if budget is not None and scope=='per_item' and all(p is not None for p in prices):
            within=all(p<budget if get('budget_comparison')=='lt' else p<=budget for p in prices)
            budget_status='pass' if within else 'fail';budget_reason='Đối chiếu giá đơn vị với ngân sách mỗi món, chưa gồm phí.'
        elif budget is not None and scope in {'items_total','including_shipping'}:
            budget_reason='Ngân sách cả giỏ/cả ship: cần quote S3 có phí, basis và ưu đãi; không thay bằng lọc giá đơn vị.'
        if budget is not None:
            check('budget',budget_status,budget_reason,[ref('profile',profile,'slots.budget_vnd')],slots['budget_vnd']['constraint']=='hard')
        if get('preference'):
            compact=all(facts[o['product_id']]['attributes'].get('compact',{}).get('value') is True for o in combo)
            check('preference','pass' if get('preference')=='compact' and compact else 'unknown',
                'Chỉ xếp ưu tiên gọn nhẹ khi đúng sở thích và fact có nguồn; sở thích khác cần kiểm tra thuộc tính phù hợp.',hard=False)
        classification='rejected' if any(c['hard'] and c['status']=='fail' for c in checks) else 'conditional' if any(c['hard'] and c['status']=='unknown' for c in checks) else 'matched'
        results.append({'id':'choice_'+digest([o['id'] for o in combo])[:16],'offer_ids':[o['id'] for o in combo],
            'product_ids':[o['product_id'] for o in combo],'names':[facts[o['product_id']]['name'] for o in combo],
            'classification':classification,'items_subtotal_vnd':subtotal,'payable_vnd':None,'checks':checks})
    results.sort(key=lambda c:(c['classification']!='matched',sum(x['status']=='unknown' for x in c['checks']),c['items_subtotal_vnd'] is None,c['items_subtotal_vnd'] or 0,c['id']))
    choices=[r for r in results if r['classification']!='rejected'][:3]; rejected=[r for r in results if r['classification']=='rejected']
    reasons=list(dict.fromkeys(c['reason'] for r in rejected for c in r['checks'] if c['hard'] and c['status']=='fail'))
    if not choices and rejected:q=None
    unknown_answer=any(v['status']=='unknown' for v in slots.values())
    critical_unknown=any(check['hard'] and check['status']=='unknown' and check['field']!='budget' for c in choices for check in c['checks'])
    state='needs_information' if q else 'no_match' if not choices and categories else 'needs_verification' if unknown_answer or critical_unknown else 'ready_for_quote' if choices and get('budget_scope') in {'items_total','including_shipping'} else 'choices'
    if not choices and not reasons: reasons=['Catalog đã xét chưa có đủ dữ kiện hoặc loại hàng được yêu cầu.']
    return {'state':state,'question':q,'choices':choices,'rejected':rejected,'no_match_reasons':reasons if not choices else [],'warnings':warnings}
