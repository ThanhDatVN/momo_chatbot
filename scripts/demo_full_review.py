"""Local guided review: 59 chapters, real application iframe, captions and read-only evidence."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.demo_kit import RUNTIME, DB, dump
OUT=ROOT/'output/demo-full-2026-12-01'
RUN=RUNTIME/'full-review'

# Editorial captions, not expected labels fed to the model or business engine.
NOTES={
'need_model':('Khách muốn mua nhưng chưa nói thiết bị. Momo giữ phần đã biết và hỏi đúng thông tin còn thiếu.','Cần xác nhận model trước khi bảo đảm tương thích. Con số tham khảo chưa đủ để chốt đơn.'),
'need_scope':('Một mức tiền có thể dành cho mỗi món hoặc cả giỏ. Momo ghi rõ phạm vi ngân sách chưa xác định.','Người bán làm rõ phạm vi trước khi dùng tổng tiền. Hệ thống không tự đoán ý khách.'),
'multi_turn':('Khách bổ sung thiết bị và vùng giao ở nhiều lượt. Hồ sơ nhu cầu tổng hợp các tin, giữ câu nguồn.','Thông tin đã rõ được dùng cho lựa chọn và báo giá. Người bán không cần hỏi lại tất cả từ đầu.'),
'correct_model':('Khách sửa thiết bị C thành L. Hồ sơ mới phản ánh lời sửa, để lựa chọn tiếp theo dùng đúng thiết bị.','Xem câu nguồn và lịch sử khi nhu cầu thay đổi. Báo giá liên quan cần được kiểm tra lại.'),
'lower_budget':('Khách hạ ngân sách sau khi tư vấn. Mức tối đa mới trở thành ràng buộc của ca đang xử lý.','Giỏ đã chuẩn bị vượt ngân sách bị chặn. Người bán cần đổi phương án hoặc hỏi lại khách.'),
'owns_cable':('Khách đã có cáp và chỉ cần củ sạc. Momo giữ nhu cầu này để tránh đề xuất thêm món không cần.','Lựa chọn vẫn cần đối chiếu đầu nối, công suất và dữ liệu sản phẩm đã có nguồn.'),
'stop_sales':('Khách chỉ xem và yêu cầu dừng. Ca chuyển sang trạng thái dừng, không tiếp tục hỏi hoặc chào bán.','Đây là một nhánh chức năng cần kiểm tra, không phải lỗi vì không có sản phẩm được gợi ý.'),
'conflicting_model':('Hai thông tin thiết bị mâu thuẫn nhau nhưng chưa có lời sửa rõ ràng. Momo yêu cầu xác nhận.','Không tự chọn một model rồi khẳng định tương thích. Báo giá còn lý do cần làm rõ.'),
'lightning_pair':('Thiết bị L cần bộ sạc và cáp phù hợp. Các lựa chọn được đối chiếu theo dữ kiện đầu nối trong catalog.','Tổng trong báo giá lưu gồm tiền hàng, phí giao và ưu đãi theo ngữ cảnh đã chọn.'),
'unknown_connectors':('Sản phẩm có giá nhưng chưa rõ đầu nối. Giá đã biết không có nghĩa là tương thích đã xác minh.','Ca cần kiểm tra thêm. Người bán mở dữ kiện nguồn hoặc bổ sung thông số trước khi xác nhận.'),
'video_unknown':('Khách cần xuất hình qua USB-C. Chỉ biết loại cổng chưa đủ để kết luận có hỗ trợ truyền hình ảnh.','Momo giữ khả năng này ở trạng thái chưa rõ và yêu cầu đối chiếu thông số.'),
'fast_charge_unknown':('Khách quan tâm sạc nhanh. Công suất trên nhãn chưa chứng minh thiết bị và phụ kiện cùng hỗ trợ giao thức.','Hệ thống chỉ dùng dữ kiện có nguồn; phần chưa xác minh được trình bày để người bán kiểm tra.'),
'wrong_case':('Cửa hàng chỉ còn ốp sai model. Sản phẩm có sẵn và có giá vẫn không đáp ứng nhu cầu bắt buộc.','Ca không có phương án phù hợp; giỏ sai thiết bị bị chặn tạo đơn nháp.'),
'right_case':('Ca đối chiếu có ốp đúng thiết bị và tồn đã biết. Người bán thấy lựa chọn cùng lý do phù hợp.','Báo giá lưu cho ca này là 99.000đ. Khi dùng lại phải kiểm tra hiệu lực và dữ liệu hiện tại.'),
'pickup':('Khách nhận tại cửa hàng nên phí giao là 0đ. Tiền hàng và giảm giá vẫn được tính riêng.','Tổng báo giá lưu là 300.000đ. Phí bằng không là dữ kiện đã chọn, khác với phí chưa biết.'),
'far_shipping':('Ca giao xa dùng phí vùng 45.000đ. Báo giá tách phí giao khỏi tiền hàng và giảm giá.','Tổng lưu là 345.000đ. Người bán cần kiểm tra vùng giao đúng thực tế trước khi xác nhận.'),
'shipping_unknown':('Chưa biết vùng nhận nên chưa xác định phí giao. Momo giữ tổng cuối ở trạng thái chưa tính được.','Cần bổ sung địa chỉ hoặc vùng giao; không biến một khoản phí chưa rõ thành 0đ.'),
'member_yes':('Khách đã xác nhận là hội viên. Điều kiện này được đưa vào ngữ cảnh kiểm voucher của ca.','Ưu đãi đủ điều kiện cho tổng lưu 330.000đ. Điều kiện phải có căn cứ trước khi áp cho khách thật.'),
'member_no':('Khách đã xác nhận không là hội viên. Hệ thống kiểm điều kiện và không áp giảm giá hội viên.','Tổng lưu là 350.000đ. Voucher không áp dụng được thể hiện riêng với giá hàng.'),
'member_unknown':('Chưa biết khách có là hội viên hay không. Momo giữ điều kiện ở trạng thái chưa xác định.','Tổng cuối chưa chốt. Người bán cần hỏi thêm, thay vì tự coi là có hoặc không có hội viên.'),
'wrong_channel':('Giỏ đủ tiền nhưng kênh mua không đúng điều kiện voucher. Momo đối chiếu cả ngữ cảnh áp dụng.','Mức giảm bằng 0 và tổng lưu 350.000đ. Đạt ngưỡng tiền không thay thế các điều kiện khác.'),
'used_voucher':('Voucher giới hạn số lượt đã dùng. Ca này khai báo khách đã dùng đủ lượt được phép.','Ưu đãi không còn áp dụng; tổng lưu 350.000đ. Đây là dữ liệu giả lập, chưa nối lịch sử ví thật.'),
'threshold_30':('Voucher giảm 30.000đ yêu cầu đạt ngưỡng tiền hàng. Bộ tính kiểm ngưỡng theo đúng cơ sở của ưu đãi.','Báo giá lưu là 320.000đ sau giảm và phí. Người bán có thể mở trace điều kiện để đối chiếu.'),
'rounding':('Giá có số lẻ tạo ra phần giảm cần làm tròn. Phép tính sử dụng quy tắc xác định trong dữ liệu.','Tổng lưu là 110.004đ. Tiền do code tính; mô hình ngôn ngữ không tự tạo ra số tiền này.'),
'tax_unknown':('Cửa hàng chưa xác nhận giá đã bao gồm thuế. Tổng tiền được giữ chưa xác định dù đã biết giá hàng.','Cần người phụ trách bổ sung căn cứ về thuế trước khi chốt. Hệ thống không tự cộng hay bỏ qua thuế.'),
'extra_fee':('Ca có phí khác 9.999đ được khai báo rõ. Báo giá trình bày khoản này bên cạnh hàng, giao và giảm giá.','Tổng lưu 329.999đ giúp người bán kiểm từng khoản, tránh bỏ sót phí đã biết.'),
'quantity_two':('Khách mua hai bộ. Momo nhân số lượng cho từng dòng, kiểm tổng tiền và tồn tương ứng.','Báo giá lưu 650.000đ. Có đủ tồn để tham khảo chưa có nghĩa hệ thống đã giữ hàng.'),
'quantity_short':('Số lượng đặt vượt tồn đã biết. Ca không có phương án đáp ứng số lượng yêu cầu.','Báo giá bị chặn tạo nháp. Người bán cần điều chỉnh số lượng hoặc xác minh nguồn hàng khác.'),
'price_changes':('Giá tăng sau khi báo giá đã được lập. Lần xác nhận bản cũ yêu cầu kiểm lại dữ liệu và sinh bản mới.','Tổng chuyển 320.000 → 330.000đ. Người bán phải xem chênh lệch trước khi xác nhận lại.'),
'stock_changes':('Tồn giảm về hết hàng trước lúc xác nhận. Momo kiểm lại trạng thái hiện tại của dòng hàng.','Bản mới bị chặn dù tiền vẫn tính được. Không tạo đơn dựa vào tồn cũ.'),
'expired_coupon':('Voucher của ca đã hết hiệu lực. Bộ tính kiểm thời gian áp dụng trong dữ liệu ưu đãi.','Giảm giá bằng 0; tổng lưu 350.000đ. Báo giá hết hạn cũng cần kiểm lại trước khi dùng.'),
'stock_unknown':('Giá đã biết nhưng tồn chưa được xác nhận. Tồn chưa rõ khác với bằng không hoặc còn hàng.','Ca cần xác minh tồn và cách quản lý tồn trước khi tạo nháp phù hợp.'),
'care_missing_order':('Khách không nhớ mã đơn. Người bán vẫn có thể lập hồ sơ chăm sóc và giao việc thu thập thêm thông tin.','Không tự ghép một đơn vào khách. Case và task ở đây đã được chuẩn bị bằng thao tác thủ công qua service.'),
'care_no_carrier':('Khách hỏi hàng đang ở đâu, nhưng dự án chưa nối hãng vận chuyển. Thông tin ghi tay được phân biệt với tracking.','Người bán cần xác minh từ nguồn vận chuyển. Không biến trạng thái trong hồ sơ thành sự kiện đã xác nhận.'),
'care_old_policy':('Đơn lịch sử cần đối chiếu chính sách lúc mua. Chính sách hiện tại được trình bày riêng để tham khảo.','Chỉ khi đủ nguồn và điều kiện mới xem xét quyền lợi. Momo chưa tự duyệt đổi hoặc hoàn.'),
'care_refund':('Khách yêu cầu hoàn tiền. Hồ sơ ghi câu khách, lời shop đã xác nhận và các phần còn thiếu.','Chuyển người phụ trách quyết định; không có giao dịch hoàn tiền thật được thực hiện trong demo.'),
'care_warranty':('Khách hỏi bảo hành nhưng điều kiện cụ thể chưa đủ. Người bán lập case và ghi rõ câu hỏi cần xác minh.','Thông tin còn thiếu trở thành việc nội bộ. Hệ thống không tự hứa được bảo hành.'),
'staff_promise':('Nhân viên đã nói sẽ báo lại chiều mai. Câu có vai trò nhân viên được giữ làm bằng chứng riêng.','Case giúp người nhận tiếp hiểu điều đã xác nhận. Việc tạo task trong bộ này là thủ công, chưa có F10 tự trích.'),
'draft_not_promise':('Nháp AI có thể chứa lời hứa nhưng chưa được gửi hoặc người bán xác nhận. Vai trò nháp được giữ riêng.','Phiếu bàn giao không coi câu nháp đó là cam kết của shop. Người nhận đọc đúng nguồn lời nói.'),
'no_contact_internal':('Khách không đồng ý liên hệ. Người bán vẫn có thể giao việc nội bộ để đối chiếu dữ liệu và xử lý hồ sơ.','Không gửi tin hay gọi khách. Quyền liên hệ trong nguồn được hiển thị ngay trong phần chăm sóc.'),
'quote_lifecycle':('Luồng đầy đủ: báo giá 320.000đ, đổi giá, kiểm lại thành 330.000đ rồi xác nhận bản mới.','Đã lưu một đơn nháp; gửi lại cùng mã thao tác trả cùng đơn. Đơn chưa giữ tồn hoặc thanh toán.'),
'care_lifecycle':('Case đã qua nhận việc, chờ khách, chờ shop, giải quyết rồi mở lại. Lịch sử giữ người làm và lý do.','Lan là người phụ trách giả lập; còn việc quá hạn và bước kiểm tra bổ sung. Cần xử lý việc trước khi đóng case.'),
'policy_conditional':('Khách mua tám ngày, tháo tem và mất hóa đơn. Nguồn mẫu chỉ cho đổi trong bảy ngày với điều kiện và ngoại lệ.','Đối chiếu nguyên văn chính sách. Preview AI đã sinh thật vẫn không kết luận khách đủ điều kiện đổi trả.'),
'policy_pending':('Nguồn chính sách còn chờ duyệt. Có một đoạn văn trong kho dữ liệu chưa có nghĩa nó là chính sách đã xác nhận.','Người có quyền cần đối chiếu nguồn rồi duyệt; AI không được tự nâng trạng thái duyệt.'),
'policy_expired':('Chính sách mẫu đã hết khoảng hiệu lực. Phải phân biệt nội dung tồn tại với nội dung đang áp dụng.','Xem ngày hiệu lực và tìm nguồn đúng thời điểm. Quyền lợi của ca chưa được xác định.'),
'policy_future':('Nguồn đã duyệt nhưng chưa tới ngày bắt đầu. Trạng thái này khác với chưa duyệt hoặc đã hết hạn.','Packet nguồn là căn cứ đối chiếu; diễn giải tự do của AI từng nhầm trạng thái này và vẫn cần kiểm tra.'),
'policy_oversized':('Nguồn chính sách dài có thể vượt phần ngữ cảnh được đưa cho AI. Không cắt bỏ ngoại lệ để tạo câu trả lời chắc chắn.','Người bán cần đọc nguyên nguồn. Khi thiếu nội dung trong ngữ cảnh, quyền lợi phải để chưa xác minh.'),
'policy_multiple':('Có nhiều nguồn cùng hiệu lực với điều kiện khác nhau. Mỗi nguồn cần được giữ riêng để đối chiếu.','Không tự gộp thành một quyền lợi thuận lợi cho khách. Người phụ trách quyết định nguồn áp dụng.'),
'policy_warranty':('Nguồn bảo hành có thời hạn và ngoại lệ rơi vỡ, vào nước, tự sửa. Khách đã làm rơi sản phẩm.','Đọc cả điều kiện lẫn ngoại lệ; chưa có kết luận tự động rằng khách được bảo hành.'),
'policy_shipping':('Chính sách giao hàng nêu phí theo vùng và trường hợp ngoài tuyến cần kiểm tra. Ngày lễ có thể cần xác minh thêm.','Báo giá vẫn cần vùng nhận và phí cụ thể; một câu mô tả chính sách chưa xác định lịch giao hàng.'),
'ai_natural':('Khách nói hai trăm ngàn mỗi món và ưu tiên dễ bỏ túi. Hồ sơ giữ mức tiền, phạm vi và câu nguồn.','Qwen3:4b đã sinh preview thật; người bán kiểm tra tóm tắt và nháp. Chưa gửi nội dung tới khách.'),
'data_sources':('Mỗi dữ liệu có nguồn, trạng thái duyệt và phiên bản. Giá mẫu được sửa từ 120.000 lên 135.000đ.','Sửa dữ liệu khiến bản ghi cần duyệt lại. Lịch sử giữ phiên bản trước để đọc và đối chiếu.'),
'access_roles':('Chủ shop quản lý năm vai trò: chủ cửa hàng, quản lý dữ liệu, người duyệt, nhân viên và chỉ xem.','Quyền được kiểm tại máy chủ. Các thành viên trong demo đều giả lập, chưa xác minh danh tính ngoài hệ thống.'),
'today_tasks':('Bàn hôm nay gom các ca và việc cần xử lý. Người bán thấy dữ kiện thiếu, chờ shop và công việc quá hạn.','Chọn ca để tiếp tục đúng hồ sơ và người phụ trách. Việc quá hạn ở đây là việc nội bộ, chưa gửi thông báo ngoài.'),
'role_owner':('Chủ cửa hàng có quyền quản lý thành viên và các thao tác nghiệp vụ. Danh sách khóa không hiển thị bí mật đã cấp.','Tên chủ shop trong demo là giả lập. Đổi hoặc thu hồi quyền cần được thực hiện có chủ đích.'),
'role_manager':('Quản lý dữ liệu có thể nhập và sửa catalog, khách, chính sách cùng các nghiệp vụ bán hàng.','Quyền duyệt riêng được phân biệt với quyền sửa. Thay dữ liệu không tự biến nó thành đã được duyệt.'),
'role_reviewer':('Người duyệt đọc nguồn và đối chiếu bản ghi. Quyền duyệt không đồng nghĩa quyền tùy ý sửa nội dung nguồn.','Bản ghi được sửa phải duyệt lại. Phần duyệt trong bộ mẫu là giả lập, không được tính là nghiệm thu người thật.'),
'role_seller':('Nhân viên bán hàng ghi hội thoại, lập báo giá, đơn nháp và xử lý chăm sóc trong quyền được cấp.','Nhân viên không được sửa dữ liệu cửa hàng ngoài quyền. API đã kiểm chặn thao tác ghi trái quyền.'),
'role_viewer':('Vai trò chỉ xem được đọc hồ sơ và dữ liệu. Các thao tác ghi bị chặn tại giao diện và máy chủ.','Đây là chương cuối của 59 lối mở. Bộ demo giải thích chức năng hiện có; nghiệm thu người bán thật vẫn cần tiếp tục.')}

def create_app():
    os.environ['PROMOTION_DB']=str(DB)
    from scripts.demo_kit import create_demo_app
    from fastapi import Request,HTTPException
    from fastapi.responses import FileResponse,HTMLResponse
    from fastapi.staticfiles import StaticFiles
    app=create_demo_app(); OUT.mkdir(exist_ok=True,parents=True); RUN.mkdir(exist_ok=True)
    private=json.loads((RUNTIME/'private-cases.json').read_text(encoding='utf-8'))
    byid={r['id']:r for r in private['cases']}
    order=['ai_natural']+[r['id'] for r in private['cases'] if r['id']!='ai_natural']
    assert set(NOTES)==set(order) and len(order)==59
    chapters=[{'id':id,'title':byid[id]['title'],'group':byid[id]['group'],'captions':NOTES[id], 'duration_s':16} for id in order]
    dump(OUT/'chapters.json',{'chapters':chapters,'fictional':True,'audio':False,'scope':'59 existing demo entrypoints, not exhaustive real-world behavior'})
    state={'running':False,'finished':False,'index':-1,'phase':0,'id':None,'ready':False}
    @app.get('/review')
    def review(): return FileResponse(ROOT/'scripts/demo-review.html',headers={'Cache-Control':'no-store'})
    @app.get('/review/chapters')
    def listing():return chapters
    @app.get('/review/case/{id}')
    def case(id:str):
        if id not in byid:raise HTTPException(404)
        row=deepcopy(byid[id]);wid=row['session']['id'];doc=app.state.consultations.store.get(wid);wf=doc['workflow'];cid=row['selection'].get('cid')
        evidence=[];focus=['#consult-content','#need-profile']; page=row['page']
        conv=next((c for c in wf['conversations'] if c['id']==cid),None)
        if conv:
            evidence=[{'label':{'customer':'Khách','staff':'Nhân viên','assistant_draft':'Nháp chưa gửi'}.get(m['role'],m['role']),'text':m['text']} for m in conv['messages'][-3:]]
        quotes=[q for q in wf['quotes'] if q['conversation_id']==cid]
        rec=next((r for r in reversed(wf['recommendations']) if r['conversation_id']==cid),None)
        status=rec['state'] if rec else 'Dữ liệu và hồ sơ đã lưu'
        if quotes:
            q=quotes[-1];row['quote_id']=q['id'];status=q['status']
            row['quote_review']=None
            first=next(q0 for q0 in quotes if q0['series_id']==q['series_id'])
            if first['id']!=q['id']:row['quote_review']={'qid':q['id'],'previous_quote':first,'diff':app.state.quotes.diff(first,q),'review_required':True}
            def money(v):return 'Chưa xác định' if v is None else f'{v:,}'.replace(',','.')+'đ'
            evidence += [{'label':'Báo giá đã lưu','text':'Tiền hàng '+money(q['subtotal_vnd'])+' · Phí giao '+money(q['shipping_vnd'])+' · Giảm '+money(q['discount_vnd'])+' · Phí khác '+money(q['other_charges_vnd'])},
                {'label':'Tổng trong snapshot','text':money(q['payable_vnd'])+' · Cần kiểm tra hiệu lực trước khi xác nhận mới.'}]
            focus=['#need-profile','#quote-summary']
        if row.get('case_id'):
            case=app.state.care.get(wid,cid,row['case_id'],row['session']['token'])
            status=case['case']['status'];focus=['#care-content','#care-packet']
            evidence += [{'label':'Bàn giao đang lưu','text':(case['case'].get('owner') or 'Chưa có người nhận')+' · '+case['case'].get('next_action','')},
                {'label':'Việc nội bộ','text':str(len(case['tasks']))+' việc; chưa thực hiện đổi, hoàn hoặc gửi tin.'}]
        if id.startswith('policy_'):
            page='/sales-data';focus=['#data-review','#data-review'];status='Nguồn chính sách · quyền lợi chưa xác minh'
            topic=row['observations']['topic']
            selected=[p for p in wf['policies'] if p['topic']==topic]
            evidence=[{'label':'Câu khách','text':conv['messages'][-1]['text']}]+[{'label':'Nguồn '+p['id']+' · '+p['review']['status'],
                'text':p['text'][:500]+('… [mở nguồn để đọc toàn bộ]' if len(p['text'])>500 else '')} for p in selected[:2]]
            row['policy_ids']=[p['id'] for p in selected]
        if id=='ai_natural':
            focus=['#need-profile','#ai-assistant']
            preview=app.state.sales_ai.get(wid,cid,row['session']['token']);row['preview_state']=preview['state']
            evidence.append({'label':'Preview local đã lưu','text':'Qwen3:4b · '+preview['state']+' · cần đọc nguồn trước khi dùng lại.'})
        if id in ('data_sources',) or id.startswith('role_'):
            focus=['#data-content','#data-review']; status=app.state.access.me(wid,row['session']['token'])['principal']['role']
            evidence=[{'label':'Dữ liệu hiện tại','text':'Túi mẫu hư cấu · giá 135.000đ; trước đó 120.000đ.'},
                {'label':'Trạng thái nguồn','text':'Phiên bản '+str(doc['version'])+' · dữ liệu đã sửa cần duyệt lại.'},
                {'label':'Quyền được cấp','text':', '.join(app.state.access.me(wid,row['session']['token'])['permissions'])}]
        if page=='/sales-access':focus=['main','main'];status='5 vai trò giả lập';evidence=[{'label':'Vai trò','text':'Chủ shop · quản lý · người duyệt · nhân viên bán hàng · chỉ xem.'}]
        if id=='today_tasks':focus=['#today-desk','#today-desk']
        row.update(page=page,evidence=evidence,focus=focus,status=status,version=doc['version'])
        return row
    @app.get('/review/state')
    def getstate():return state
    @app.post('/review/state')
    async def setstate(request:Request):
        body=await request.json()
        if set(body)-{'running','finished','index','phase','id','ready','error','elapsed','visible_target'}:raise HTTPException(422)
        if body.get('id') not in byid and body.get('id') is not None:raise HTTPException(422)
        state.update(body)
        with (RUN/'tour-events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps({'at':datetime.now(timezone.utc).isoformat(),**state},ensure_ascii=False)+'\n')
        return {'ok':True}
    app.mount('/review/files',StaticFiles(directory=OUT),name='full-review-files')
    return app

if __name__=='__main__':
    import subprocess,socket,time,httpx
    RUN.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=os.environ.copy();env['PROMOTION_DB']=str(DB)
    with (RUN/'server.stdout.log').open('a') as out,(RUN/'server.stderr.log').open('a') as err:
        p=subprocess.Popen([sys.executable,'-m','uvicorn','scripts.demo_full_review:create_app','--factory','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=ROOT,env=env,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
    meta={'origin':f'http://127.0.0.1:{port}','url':f'http://127.0.0.1:{port}/review','pid':p.pid}
    for _ in range(100):
        try:
            if httpx.get(meta['url'],trust_env=False,timeout=1).status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.1)
    else:raise RuntimeError('review server failed')
    dump(RUN/'server.json',meta);print(json.dumps(meta))
