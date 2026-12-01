"""A1.5 runs the prior source-completeness and natural-language real case suite."""
from check_sales_ai_quality_model import main,CASES,ROOT
from check_sales_ai_language_model import NATURAL_CASES
if __name__=='__main__':
    raise SystemExit(main(case_inputs=CASES+NATURAL_CASES,version='sales-0.3.0-ai-a1.5',
        default_output=ROOT/'evaluation/results/sales-ai-policy/real-regression',
        expected_constraints={'word_budget':{'budget_vnd':'hard','preference':'preference'},
            'approximate_budget':{'budget_vnd':'preference','preference':'preference'}},
        expected_statuses={'word_price_negation':{'use_case':'conflict'},'declined_preference':{'preference':'unknown'},
            'unsupported_slang':{'budget_vnd':'conflict'}}))
