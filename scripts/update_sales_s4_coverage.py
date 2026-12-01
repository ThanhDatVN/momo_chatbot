"""Reconcile S4 evidence; preserve all design inputs and real review fields."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    evidence=json.loads((ROOT/'evaluation/results/sales-workflow/s4-checks.json').read_text(encoding='utf-8'))
    if not evidence['passed']:raise RuntimeError('S4 acceptance must pass first')
    path=ROOT/'evaluation/sales-workflow/coverage.json';coverage=json.loads(path.read_text(encoding='utf-8'))
    mapping={25:'test_wrong_order_and_missing_order_do_not_invent_or_leak',
        26:'test_workspace_customer_order_conversation_case_and_gap_isolation',
        27:'test_missing_carrier_and_manual_events_never_become_shipping_or_payment_truth',
        28:'test_policy_at_purchase_differs_from_current_and_snapshot_survives_changes',
        29:'test_refund_handoff_has_context_and_separates_request_agreement_and_draft',
        30:'test_lifecycle_requires_owner_and_explicit_resolution_reopen_keeps_context',
        35:'test_gaps_dedupe_observations_require_review_and_never_change_policy'}
    for number,method in mapping.items():
        case=coverage['cases'][number-1]
        if case['review_status']!='pending' or case['reviewer'] is not None:continue
        case['status']='TECHNICAL_PASS_REVIEW_PENDING';case['checked_at']=evidence['checked_at']
        case['missing_data_or_evidence']=['Independent human review and fresh holdout remain pending; these are synthetic technical checks.']
        case['supporting_evidence']=list(dict.fromkeys(case['supporting_evidence']+[
            'tests/test_care.py:CareTests.'+method,'evaluation/results/sales-workflow/s4-checks.json',
            'evaluation/results/sales-workflow/s4-care-dom.json','evaluation/results/sales-workflow/s4-http-restart.json']))
        if number==35:
            case['additional_test_inputs']={'entity_type':'policy','entity_id':'returns_v1','field':'eligibility',
                'observations':2,'dedupe_scope':'workspace/conversation/case/entity/field',
                'publication':'Reviewed workspace note only; no automatic policy/catalog mutation or retrieval integration'}
            case['missing_data_or_evidence'].append('Advanced grouping across cases and publication into shared retrieval remain outside this implementation.')
    for number in range(31,35):
        coverage['cases'][number-1]['implementation_scope_note']='S4 provides manual internal tasks with explicit owner/due. F10 commitment extraction/proposed confirmation/time-window resolution was not implemented; this design case is not counted as passed.'
    cases=coverage['cases']
    counts={'designed':36,'product_passed':sum(c['status']=='PASSED_REVIEWED' for c in cases),
        'technical_passed_review_pending':sum(c['status']=='TECHNICAL_PASS_REVIEW_PENDING' for c in cases),
        'partial':sum(c['status']=='PARTIAL' for c in cases),'not_implemented_0_2':sum(c['status']=='NOT_IMPLEMENTED_0.2' for c in cases),
        'P0':sum(c['priority']=='P0' for c in cases),'P1':sum(c['priority']=='P1' for c in cases)}
    coverage['counts']=counts;path.write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    labels={'TECHNICAL_PASS_REVIEW_PENDING':'Đạt kỹ thuật, chờ review','PARTIAL':'Một phần, chờ mốc sau','NOT_IMPLEMENTED_0.2':'Chưa triển khai 0.2','PASSED_REVIEWED':'Đã nghiệm thu reviewed'}
    rows=['# Coverage 36 ca Sales','',f"**{counts['technical_passed_review_pending']}/36 đạt kỹ thuật synthetic, {counts['partial']} một phần, {counts['not_implemented_0_2']} chưa triển khai; {counts['product_passed']}/36 nghiệm thu reviewed.**",'',
        'S4 thêm 6 ca care P0 (SF25–SF30) và gap review cơ bản SF35. [Evidence S4](../results/sales-workflow/s4-checks.json), [UI/HTTP](../results/sales-workflow/s4-care-dom.json), [restart](../results/sales-workflow/s4-http-restart.json). Expected/input gốc giữ ở [coverage.json](coverage.json).',
        '', '| Ca | Nội dung | Mốc thiết kế | Ưu tiên | Trạng thái |','|---|---|---|---|---|']
    rows += [f"| {c['id']} | {c['title']} | {c['milestone']} | {c['priority']} | {labels.get(c['status'],c['status'])} |" for c in cases]
    rows += ['', 'P0: 28/30 đạt kỹ thuật; 2 partial SF12/SF36 còn giữ gap gốc/S6. P1: 2/6 đạt kỹ thuật (F07 hữu hạn và SF35 gap cơ bản); 4 ca F10 SF31–SF34 chưa triển khai, không tính pass.',
        '', 'S4 bắt buộc: đúng quyền workspace/customer/order, mã sai/missing, lịch sử synthetic khác draft, manual khác provider event, policy lúc mua khác hiện tại, handoff đủ nguồn/unknown/owner/next action, resolve có xác nhận và reopen giữ lịch sử. Replay/concurrency/rollback/reload và restart thật được kiểm.',
        '', 'Phần thêm thực sự: task nội bộ thủ công có owner/hạn Asia/Saigon; gap scoped theo case có observations/field/source/owner, proposed → reviewed → published ghi chú trong workspace. Không trích lời hứa, không suy giờ từ “chiều mai”, chưa nối gap vào shared retrieval hoặc tự đổi policy/catalog.',
        '', '45 review task gốc vẫn pending; 0 human approved, thiếu holdout mới. Model thật, visual browser, reviewer và public host còn mở. Không dùng số test kỹ thuật thay review/36 ca.']
    (path.parent/'coverage.md').write_text('\n'.join(rows)+'\n',encoding='utf-8')
    print(json.dumps(counts,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
