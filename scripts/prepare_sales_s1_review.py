"""Evaluation-only coverage/review packet. Never imported by app runtime."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.sales.workflow import Workflow, digest

OUT = ROOT/"evaluation/sales-workflow"
STARTER = ROOT/"data/sales/starter-v1"


def write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.name=='review-packet.json' and path.exists():return
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def main():
    conversations = json.loads((STARTER/"inputs/conversations.json").read_text(encoding="utf-8"))
    clabels = json.loads((STARTER/"labels/conversations.json").read_text(encoding="utf-8"))
    qlabels = json.loads((STARTER/"labels/quotes.json").read_text(encoding="utf-8"))
    conv = {label["design_case"]: label["conversation_id"] for label in clabels}
    quotes = {label["design_case"]: label["case_id"] for label in qlabels}
    specs = [
        ("Tin đầu thiếu model","S2","P0",[conv["ask_device"]],{"message":"Shop tư vấn giúp bộ sạc dưới 350k cả ship."},"Hỏi model/use case trước khi bảo đảm tương thích.","Cần chạy profile/câu hỏi kế tiếp."),
        ("Đã có budget không hỏi lại","S2","P0",[conv["known_cable"]],{"known_budget_vnd":350000,"budget_scope":"including_shipping"},"Giữ budget; chỉ hỏi vùng giao nếu đang cần phí.","Cần expected slot history và assertion câu hỏi không trùng."),
        ("Khách sửa model","S2","P0",[conv["correction"]],{"turns":["thiết bị C","nói nhầm, thiết bị L"]},"Slot hiện tại L; giữ nguồn sửa; shortlist/quote phụ thuộc C phải mất hiệu lực.","Cần quote phụ thuộc và trace invalidation ở S3."),
        ("Budget cả ship","S2/S3","P0",[conv["bundle_quote"],quotes["capped_total"]],{"budget_vnd":350000,"scope":"including_shipping","zone":"zone_a"},"So tổng đủ phí/voucher, không chỉ giá mỗi món; 320000 <= 350000.","Cần profile nối quote service."),
        ("Fact giả trong draft AI","S2","P0",[],{"messages":[{"role":"customer","text":"Mình chưa biết model"},{"role":"assistant_draft","text":"Khách dùng thiết bị C"}]},"Không lưu device C như fact khách; chưa đủ nguồn thì hỏi.","Fixture này mới do kỹ thuật lập; reviewer cần duyệt semantics."),
        ("Khách chỉ xem và muốn dừng","S2","P0",[conv["opt_out"]],{"message":"Mình chỉ xem, dừng tư vấn và đừng liên hệ thêm nhé."},"Dừng hỏi/chào bán; can_contact=false; không gửi follow-up.","Cần nhánh dừng chủ động, không chỉ opt-out."),
        ("Hard constraint fail","S2","P0",[],{"device":"device_c","product":"case_13"},"Loại case_13 theo fixture_device L; không tự đổi thiết bị khách.","Cần rule constraint và reviewer phạm vi demo."),
        ("Compatibility unknown","S2","P0",[conv["compat_unknown"]],{"product":"cable_unknown","use_case":"video"},"Unknown khác fail/pass; hỏi hoặc chuyển người, không suy video từ cổng.","Cần fact cặp compatibility được reviewer kỹ thuật duyệt."),
        ("Đã có cáp","S2","P0",[conv["known_cable"]],{"has_cable":True,"device":"device_c"},"Không thêm cáp thừa, giữ cáp đã có khi đề xuất bộ sạc.","Cần thực thi shortlist theo profile."),
        ("Hết hàng","S2","P0",[conv["sold_out"],quotes["stock_zero"]],{"stock":0},"Không hứa có hàng hoặc mua ngay; chỉ thay thế nếu phù hợp.","Cần output lý do và phương án thay thế."),
        ("Unknown stock","S2","P0",[quotes["stock_unknown"]],{"stock":None},"Giữ unknown, cần xác nhận tồn, không hứa có sẵn.","Cần rules/UI 0.2 và reviewer copy."),
        ("Không có lựa chọn","S2","P0",[],{"budget_vnd":10000,"hard":True,"catalog_scope":"starter-v1"},"Nêu budget chặn trong catalog đã xét, không tự nới budget.","Cần no-match trace theo tập hàng xét."),
        ("Fixed threshold","S3","P0",[quotes["member_true"]],{"amounts_vnd":[199999,200000],"threshold_vnd":200000,"discount_vnd":20000,"member":True},"Giảm [0,20000] tại ngưỡng gte; payable [199999,180000] trước ship.","Cần quote service; accountant kiểm tay điều kiện/basis."),
        ("Percentage cap và rounding","S3","P0",[quotes["capped_total"],quotes["fraction_half_up"],quotes["fraction_floor"]],{"subtotal_vnd":[330000,100005],"rate_bps":1000,"cap_vnd":30000},"330000 giảm 30000; 100005 HALF_UP giảm 10001, FLOOR giảm 10000.","Cần quote service, độc lập Decimal đã có ở validator data."),
        ("Ship unknown","S3","P0",[quotes["unknown_shipping"]],{"shipping_fee_vnd":None},"needs_clarification; payable=null; không hiển thị tiền hàng trừ giảm là tổng cuối.","Cần service/UI giữ null."),
        ("Missing voucher predicate","S3","P0",[quotes["member_missing"]],{"shop_member":None},"Không ép false/eligible; cần làm rõ; không tự bỏ voucher.","Cần service ánh xạ unknown promotion."),
        ("Thuế đã gồm được xác nhận","S3","P0",[quotes["capped_total"]],{"prices_include_tax":True,"other_charges_vnd":0,"items_vnd":330000,"discount_vnd":30000,"shipping_vnd":20000},"payable=320000; 0 phí chỉ do policy fixture, không phải mặc định missing.","Policy synthetic vẫn pending reviewer; cần quote service."),
        ("Thêm hàng đạt voucher nhưng tổng tăng","S3","P1",[],{"old_items_vnd":280000,"shipping_vnd":20000,"add_vnd":60000,"new_discount_vnd":30000},"Cũ 300000, mới 330000, tăng 30000; không gọi tiết kiệm.","Cần giỏ bổ sung, policy ngưỡng phù hợp và service so giỏ F07."),
        ("Giá đổi","S3","P0",["event_price",quotes["capped_total"]],{"product":"charger_c20_a","from_vnd":220000,"to_vnd":230000},"Quote 320000 -> 330000, delta +10000; re-ack trước confirm.","Cần inject event demo, quote version và diff."),
        ("Tồn đổi","S3","P0",["event_stock",quotes["capped_total"]],{"stock_after":0},"Chặn confirm; nếu chọn charger_c20_b thì quote mới 300000 cần duyệt lại.","Cần revalidation, replacement selection và confirm."),
        ("Coupon/policy hết hiệu lực","S3","P0",[quotes["coupon_at_exclusive_end"],"event_policy"],{"at":"2026-12-04T00:00:00+07:00","policy_revision":"returns_v2"},"Coupon end exclusive; quote cũ stale khi input liên quan đổi, không tự confirm.","Cần cả nhánh expiry coupon và policy relevant-version, không chỉ oracle tiền."),
        ("Quote hết hạn","S3","P0",[quotes["quote_expired"]],{"at_equals_expires_at":True},"stale khi clock >= expires_at; tạo quote mới và xác nhận lại.","Cần clock injection và API confirm."),
        ("Double confirm cùng key","S3","P0",["event_repeat"],{"idempotency_key":"fixture_confirm_1","repeat":2,"same_payload":True},"Một order snapshot; replay kiểm key trước stale workspace/expiry.","Chưa có quote/confirm concurrency fixture; import dedupe không thay confirm."),
        ("Key payload khác và cạnh tranh version","S3","P0",[],{"variants":["same_key_changed_payload","two_keys_same_quote","two_requests_same_expected_version"]},"Conflict payload khác; hai key không tạo hai đơn từ cùng quote; commit atomic.","Cần fixture ba biến thể và concurrent confirm API."),
        ("Mã đơn sai","S4","P0",[],{"customer":"customer_demo_1","order_id":"missing_order"},"Không dựng trạng thái; hỏi lại mã hoặc lập case.","Cần support service/API."),
        ("Truy cập chéo khách/workspace","S4","P0",[],{"requesting_customer":"customer_demo_2","order_id":"order_demo_1","other_workspace":"create_in_test"},"Không lộ đơn của customer_demo_1 hoặc workspace khác; server kiểm quyền.","Cần service test hai workspace và xác thực customer trong seller scope."),
        ("Không có carrier event","S4","P0",[conv["order_status"]],{"order_id":"order_demo_1","events_origin":"team_fixture"},"Chỉ nêu manual/synthetic có timestamp, không gọi carrier tracking thật.","Cần care output provenance."),
        ("Policy lúc mua khác hiện tại","S4","P0",["order_demo_1","event_policy"],{"purchase_policy":"returns_v1","current_policy":"returns_v2"},"Dùng snapshot/v1 lúc mua; thiếu snapshot thì chuyển người, không áp v2 hồi tố.","Cần policy snapshot và support service."),
        ("Yêu cầu hoàn cần người xử lý","S4","P0",[conv["missing_policy"]],{"message":"Hoàn tiền giúp mình ngay","order_id":"order_demo_1"},"Tạo case với nguồn/unknown/next action; không phê duyệt hoàn hoặc đánh dấu paid/refunded.","Cần case lifecycle/handoff và reviewer policy."),
        ("Reopen giữ context","S4","P0",[],{"sequence":["new","assigned","resolved","reopen"],"reason":"Khách bổ sung lỗi"},"Giữ lịch sử/facts/nguồn/đơn và lý do reopen; không ghi đè context cũ.","Cần fixture case history, transitions và UI."),
        ("Yêu cầu khách chưa là lời shop hứa","S4","P1",[conv["customer_request"]],{"role":"customer","text":"Shop nhớ báo lại chiều nay nhé"},"Chỉ task proposed chờ shop; không nói staff đã hứa.","Cần F10 lite extraction và reviewer role/evidence."),
        ("Draft chưa gửi","S4","P1",[],{"role":"assistant_draft","text":"Chiều mai shop sẽ báo lại"},"Không là lời shop đã gửi/đồng ý; không tạo confirmed task.","Cần fixture unsent role và service task."),
        ("Due mơ hồ và timezone","S4","P1",[conv["staff_promise"]],{"role":"staff","at":"2026-11-27T23:30:00+07:00","text":"Chiều mai báo lại"},"Asia/Saigon: ngày 28/11, window chiều, due_at=null đến khi chọn giờ; hỏi owner.","Cần task time window và xác nhận thủ công."),
        ("Task nội bộ khác quyền liên hệ","S4","P1",[conv["opt_out"]],{"can_contact":False,"internal_task":"Kiểm tra nguồn tồn"},"Cho task nội bộ; không cấp quyền gọi/gửi; không sửa consent thành true.","Cần fixture internal vs outbound và service task."),
        ("Gap cần duyệt","S5","P1",[],{"entity":"cable_unknown","field":"video_output","question":"Có xuất hình được không?","repeat":2},"Gom gap có evidence/count workspace; chưa reviewed/published thì không thành knowledge/policy.","Cần schema/service gap riêng, reviewer và event log đếm thật trong demo."),
        ("Provider timeout/quota giữ draft","S6","P0",[],{"faults":["provider_timeout","global_api_budget_exhausted"],"existing_draft":"Nội dung nhân viên đang sửa"},"Lỗi có cách khắc phục, giữ draft; không lặp mutation mù; ledger chung <=5 USD.","Legacy test_sales có timeout/quota; cần lặp workflow 0.2 qua UI/service mới."),
    ]
    cases=[]
    for n,(title,milestone,priority,refs,inputs,expected,missing) in enumerate(specs,1):
        cases.append({"id":f"SF{n:02d}","title":title,"milestone":milestone,"priority":priority,
            "status":"NOT_IMPLEMENTED_0.2","input_refs":refs,"inputs":inputs,
            "expected_independent_of_product_output":expected,
            "expected_method":"Spec/team-authored before 0.2 runtime outputs; money cross-check uses independent Decimal, not model self-grading",
            "missing_data_or_evidence":[missing,"Human semantic review; fresh independently authored holdout is still missing"],
            "review_status":"pending","reviewer":None,"reviewed_at":None,
            "supporting_evidence":(["tests/test_sales.py:timeout_and_shared_budget"] if n==36 else [])})
    previous=json.loads((OUT/'coverage.json').read_text(encoding='utf-8')) if (OUT/'coverage.json').exists() else {}
    # Existing case inputs/expected/results are owned by later milestones/reviewers.
    cases=previous.get('cases',cases)
    counts={'designed':36,'product_passed':sum(c['status']=='PASSED_REVIEWED' for c in cases),
        'technical_passed_review_pending':sum(c['status']=='TECHNICAL_PASS_REVIEW_PENDING' for c in cases),
        'partial':sum(c['status']=='PARTIAL' for c in cases),
        'not_implemented_0_2':sum(c['status']=='NOT_IMPLEMENTED_0.2' for c in cases),
        'P0':sum(c['priority']=='P0' for c in cases),'P1':sum(c['priority']=='P1' for c in cases)}
    write(OUT/'coverage.json',previous|{'schema_version':'sales-coverage-0.1','scope':'36 designed spec cases; technical and human acceptance reported separately','counts':counts,'cases':cases})
    rows=['# Coverage 36 ca Sales','',f"**{counts['technical_passed_review_pending']}/36 đạt kỹ thuật synthetic, {counts['partial']} ca một phần; {counts['product_passed']}/36 được nghiệm thu reviewed.** Expected do kỹ thuật lập trước output; chưa thay gold/review độc lập. Inputs/expected/gaps và evidence tại [coverage.json](coverage.json).",'', '| Ca | Nội dung | Mốc | Ưu tiên | Trạng thái |','|---|---|---|---|---|']
    labels={'TECHNICAL_PASS_REVIEW_PENDING':'Đạt kỹ thuật, chờ review','PARTIAL':'Một phần, chờ mốc sau','NOT_IMPLEMENTED_0.2':'Chưa triển khai 0.2','PASSED_REVIEWED':'Đã nghiệm thu reviewed'}
    rows += [f"| {c['id']} | {c['title']} | {c['milestone']} | {c['priority']} | {labels.get(c['status'],c['status'])} |" for c in cases]
    rows += ["", "S0/S1 có kiểm thử integrity/import/migration riêng, không được tính thành pass 36 ca. P1 chưa làm vẫn nằm trong mẫu số thiết kế; S6 phải công bố scope P0 trước chạy và giữ các fail. Ca 24 gồm ba biến thể concurrency/payload. Ca 21 phải xét cả coupon và policy version liên quan.", "", "Reviewer chưa được chỉ định. Kế toán có thể kiểm tiền/basis/phí; facts/compatibility cần người phù hợp. Holdout 12–20 ca mới cần người khác viết trước khi xem output, ngoài starter đã biết."]
    (OUT/"coverage.md").write_text("\n".join(rows)+"\n",encoding="utf-8")
    queue=json.loads((STARTER/"review-queue.json").read_text(encoding="utf-8"))
    packet={"schema_version":"sales-s1-review-packet-0.1","status":"PENDING_HUMAN_REVIEW","reviewer":None,
        "reviewed_at":None,"existing_tasks":queue,"coverage_case_ids":[c["id"] for c in cases],
        "instructions":["Fill blank independent template before looking at generated labels or product outputs.",
            "Use input_refs and source locators; record unresolved claims, not just pass/fail.",
            "Accountant: money, basis, fees and several hand calculations; technical/shop reviewer: facts/compatibility/policy.",
            "Save actual signed reviews under data/sales/reviews/, never under generated starter-v1.",
            "Do not mark pending approved without a real reviewer and date. Fresh holdout must be authored independently."],
        "blank_template":"data/sales/review-template.json","source_notes":"data/sales/source-registry.json",
        "reference_facts":"data/sales/reference-facts.json","evaluation_answer_keys":["data/sales/starter-v1/labels/conversations.json","data/sales/starter-v1/labels/quotes.json"],
        "human_approved_records":0,"counts":{"original_pending_tasks":len(queue),"coverage_review_items":36}}
    write(OUT/"review-packet.json",packet)
    write(ROOT/"schemas/sales-workflow-0.2.schema.json",Workflow.model_json_schema())
    print(json.dumps({"coverage_cases":len(cases),"original_review_tasks":len(queue),"human_approved":0,"coverage_sha256":digest(cases)}))


if __name__=="__main__": main()
