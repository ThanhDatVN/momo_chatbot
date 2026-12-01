"""Reconcile measured S3 results, without changing review status or original inputs."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    path=ROOT/'evaluation/sales-workflow/coverage.json'
    evidence=json.loads((ROOT/'evaluation/results/sales-workflow/s3-checks.json').read_text(encoding='utf-8'))
    if not evidence['passed']:raise RuntimeError('S3 must pass before updating coverage')
    coverage=json.loads(path.read_text(encoding='utf-8'))
    mapping={4:'test_needs_correction_after_quote_blocks_old_selection_and_over_budget',
        13:'test_fixed_threshold_below_and_exact_have_independent_decimal_totals',14:'test_all_18_cases_at_service_and_api_match_independent_decimal',
        15:'test_unknown_shipping_predicate_and_pending_policy_never_confirm',16:'test_explicit_voucher_removal_creates_reviewable_version_not_unknown_zero',
        17:'test_context_version_tax_fee_unknown_quantity_overflow_and_client_money_rejected',
        18:'test_f07_finite_comparison_uses_payable_and_reports_addon_as_increase',
        19:'test_price_change_at_confirm_creates_new_quote_diff_and_requires_new_ack',
        20:'test_native_consultation_quote_and_unrelated_contact_preserve_business_validity',
        21:'test_stock_policy_expiry_context_and_missing_inputs_are_revalidated',
        22:'test_confirm_is_draft_snapshot_and_replay_before_stale_version_or_expiry',
        23:'test_confirm_is_draft_snapshot_and_replay_before_stale_version_or_expiry',
        24:'test_concurrent_same_key_returns_same_order_and_two_keys_cannot_double_confirm'}
    for n,method in mapping.items():
        case=coverage['cases'][n-1]
        if case['review_status']!='pending' or case['reviewer'] is not None:continue
        case['status']='TECHNICAL_PASS_REVIEW_PENDING';case['checked_at']=evidence['checked_at']
        case['missing_data_or_evidence']=['Independent human review and fresh holdout remain pending; synthetic technical checks do not certify a real shop or product.']
        case['supporting_evidence']=list(dict.fromkeys(case['supporting_evidence']+[
            'tests/test_quotes.py:QuoteTests.'+method,'evaluation/results/sales-workflow/s3-checks.json',
            'evaluation/results/sales-workflow/s3-quote-cases.json','evaluation/results/sales-workflow/s3-quotes-dom.json',
            'evaluation/results/sales-workflow/s3-http-restart.json']))
        if n==13:
            case['additional_test_inputs']={'amounts_vnd':[199999,200000],'threshold_vnd':200000,'fixed_discount_vnd':20000,
                'shipping_vnd':0,'flags':{'shop_member':True},'oracle':'Independent Decimal before service/API output'}
        if n==18:
            case['additional_test_inputs']={'baseline_items_vnd':280000,'optional_item_vnd':60000,'voucher_min_items_vnd':320000,
                'voucher_rate_bps':1000,'voucher_cap_vnd':30000,'shipping_vnd':20000,'arithmetic_only':True}
            case['missing_data_or_evidence'].append('Finite comparison of seller-selected quotes only; arithmetic add-on fixture makes no compatibility claim. No automatic cart optimization.')
    counts={'designed':36,'product_passed':sum(c['status']=='PASSED_REVIEWED' for c in coverage['cases']),
        'technical_passed_review_pending':sum(c['status']=='TECHNICAL_PASS_REVIEW_PENDING' for c in coverage['cases']),
        'partial':sum(c['status']=='PARTIAL' for c in coverage['cases']),
        'not_implemented_0_2':sum(c['status']=='NOT_IMPLEMENTED_0.2' for c in coverage['cases']),
        'P0':sum(c['priority']=='P0' for c in coverage['cases']),'P1':sum(c['priority']=='P1' for c in coverage['cases'])}
    coverage['counts']=counts
    path.write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    labels={'TECHNICAL_PASS_REVIEW_PENDING':'Đạt kỹ thuật, chờ review','PARTIAL':'Một phần, chờ mốc sau','NOT_IMPLEMENTED_0.2':'Chưa triển khai 0.2','PASSED_REVIEWED':'Đã nghiệm thu reviewed'}
    rows=['# Coverage 36 ca Sales','',f"**{counts['technical_passed_review_pending']}/36 đạt kỹ thuật synthetic, {counts['partial']} ca một phần, {counts['not_implemented_0_2']} chưa triển khai; {counts['product_passed']}/36 nghiệm thu reviewed.**",
        '', 'S3 chạy expected Decimal độc lập trước output ở 18 ca service/API, atomic/concurrent confirm, restart HTTP và DOM. [Evidence S3](../results/sales-workflow/s3-checks.json). Inputs/expected/gaps và test mapping giữ ở [coverage.json](coverage.json).',
        '', '| Ca | Nội dung | Mốc | Ưu tiên | Trạng thái |','|---|---|---|---|---|']
    rows += [f"| {c['id']} | {c['title']} | {c['milestone']} | {c['priority']} | {labels.get(c['status'],c['status'])} |" for c in coverage['cases']]
    rows += ['', 'P0: 22/30 đạt kỹ thuật, 2 partial (SF12/SF36), 6 chưa triển khai (S4). P1: 1/6 đạt kỹ thuật (F07 hữu hạn), 5 chưa triển khai. 45 review task gốc vẫn pending, 0 human approved; không dùng synthetic thay review/holdout/visual/model/online.',
        '', 'SF13 bổ sung ca dưới ngưỡng fixed; SF18 dùng fixture số học có ngưỡng 320k và món 60k, không bảo đảm compatibility. SF20 có native S2 → quote A → stock=0 → phân tích lại → quote B 300k → confirm. SF24 gồm cùng key đồng thời, khác key cùng quote, khác payload và rollback giữa commit.',
        '', 'Giữ original inputs/expected của cả 36 dòng. SF12 cần làm rõ scope và unknown price ở fixture gốc; SF36 còn cần S6/provider thật. Các P1 chưa làm không tính pass.']
    (path.parent/'coverage.md').write_text('\n'.join(rows)+'\n',encoding='utf-8')
    print(json.dumps(counts,indent=2))


if __name__=='__main__':main()
