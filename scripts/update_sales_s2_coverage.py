"""Reconcile measured S2 evidence into coverage; never create human approvals."""
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    result=json.loads((ROOT/'evaluation/results/sales-workflow/s2-checks.json').read_text(encoding='utf-8'))
    if not result['passed']:raise RuntimeError('S2 checks must pass before recording technical coverage')
    path=ROOT/'evaluation/sales-workflow/coverage.json';coverage=json.loads(path.read_text(encoding='utf-8'))
    mapping={
        1:'test_sf01_one_question_model_first_and_sf02_known_budget_not_asked_again',
        2:'test_sf01_one_question_model_first_and_sf02_known_budget_not_asked_again',
        3:'test_sf03_correction_keeps_history_and_invalidates_dependencies',
        4:'test_sf04_budget_scopes_never_turn_unit_price_into_known_total',
        5:'test_sf05_assistant_draft_cannot_become_customer_fact',
        6:'test_sf06_stop_preserves_opt_out_and_does_not_ask_or_recommend',
        7:'test_sf07_hard_fail_case_model_is_excluded_with_evidence',
        8:'test_sf08_unknown_compatibility_not_pass_and_sf11_unknown_stock_not_ready',
        9:'test_sf09_has_cable_prevents_unnecessary_bundle',
        10:'test_sf10_zero_stock_and_inactive_excluded_sf12_no_match_explains_constraint',
        11:'test_sf08_unknown_compatibility_not_pass_and_sf11_unknown_stock_not_ready',
        12:'test_sf10_zero_stock_and_inactive_excluded_sf12_no_match_explains_constraint',
        36:'test_timeout_quota_and_unconfigured_fallback_keep_messages_and_shared_ledger'}
    for number,method in mapping.items():
        case=coverage['cases'][number-1]
        if case['review_status']!='pending' or case['reviewer'] is not None:
            continue # A later real reviewer owns that record; do not overwrite it.
        case['status']='PARTIAL' if number in {4,12,36} else 'TECHNICAL_PASS_REVIEW_PENDING'
        case['supporting_evidence']=['tests/test_consultation.py:ConsultationTests.'+method,
                                     'evaluation/results/sales-workflow/s2-checks.json',
                                     'evaluation/results/sales-workflow/s2-consultation-dom.json']
        case['checked_at']=result['checked_at']
        case['missing_data_or_evidence']=['Independent human review and fresh holdout remain pending; synthetic technical checks do not certify real product compatibility.']
        if number==4:case['missing_data_or_evidence'].append('S3 quote service must calculate discount/fees/final total. S2 asserts scope and payable=null only.')
        if number==12:
            case['missing_data_or_evidence'].append('Original budget fixture lacks scope and includes unknown-price items. The no-match test explicitly uses per_item and deactivates unknown-price offers; review this clarification before claiming the original case fully passed.')
            case['additional_test_inputs']={'budget_scope':'per_item','unknown_price_offers_active':False}
        if number==36:case['missing_data_or_evidence'].append('S6 still needs real provider/latency/quota and integrated reply-draft UX evidence. S2 covers proposal faults, stored messages, local draft reload and 409.')
        if number==11:case['additional_test_inputs']={'known_stock_offers_active':False,'unknown_stock_offers_active':True}
    path.write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    # Generator now preserves existing case inputs/results and the pending review packet.
    subprocess.run([sys.executable,'scripts/prepare_sales_s1_review.py'],cwd=ROOT,check=True)
    current=json.loads(path.read_text(encoding='utf-8'))
    print(json.dumps(current['counts'],indent=2))


if __name__=='__main__':main()
