"""Prior A1.3 real cases on the A1.4 completeness contract."""
from check_sales_ai_quality_model import main,CASES,ROOT
from check_sales_ai_language_model import NATURAL_CASES

if __name__=='__main__':
    raise SystemExit(main(case_inputs=CASES+NATURAL_CASES,version='sales-0.3.0-ai-a1.4',
        default_output=ROOT/'evaluation/results/sales-ai-stability/real-regression',
        expected_constraints={'word_budget':{'budget_vnd':'hard','preference':'preference'},
            'approximate_budget':{'budget_vnd':'preference','preference':'preference'}},
        expected_statuses={'word_price_negation':{'use_case':'conflict'},'declined_preference':{'preference':'unknown'},
            'unsupported_slang':{'budget_vnd':'conflict'}}))
