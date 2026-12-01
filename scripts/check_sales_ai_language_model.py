"""A1.3: prior real regressions plus word money and explicitly soft/declined preferences."""
from check_sales_ai_quality_model import main,CASES,ROOT

NATURAL_CASES=(
    ('word_budget','Cần ốp cho thiết bị mẫu C, ngân sách tối đa hai trăm ngàn mỗi món, ưu tiên dễ bỏ túi.',
        'ai',{'budget_vnd':200000,'budget_scope':'per_item','preference':'compact'},True),
    ('word_price_negation','Củ sạc giá ba trăm năm mươi nghìn nhưng ngân sách tối đa một trăm nghìn mỗi món, không cần sạc nhanh.',
        'ai',{'budget_vnd':100000,'budget_scope':'per_item'},True),
    ('half_million','Cần ốp cho thiết bị mẫu C, ngân sách tối đa một triệu rưỡi mỗi món.',
        'ai',{'budget_vnd':1500000},True),
    ('approximate_budget','Cái củ để nạp pin, càng bé càng dễ cất túi, máy iPhone 15, dây hai đầu C đã có, tầm hai trăm ngàn.',
        'ai',{'budget_vnd':200000,'preference':'compact'},True),
    ('declined_preference','Cần ốp cho thiết bị mẫu C, không cần nhỏ gọn, ngân sách tối đa hai trăm nghìn mỗi món.',
        'ai',{'budget_vnd':200000},True),
    ('unsupported_slang','Mẫu giá ba trăm ngàn nhưng ngân sách tối đa một xị mỗi món.',
        'ai',{},True),
)

if __name__=='__main__':
    raise SystemExit(main(case_inputs=CASES+NATURAL_CASES,version='sales-0.3.0-ai-a1.3',
        default_output=ROOT/'evaluation/results/sales-ai-language/real',
        expected_constraints={'word_budget':{'budget_vnd':'hard','preference':'preference'},
            'approximate_budget':{'budget_vnd':'preference','preference':'preference'}},
        expected_statuses={'word_price_negation':{'use_case':'conflict'},'declined_preference':{'preference':'unknown'},
            'unsupported_slang':{'budget_vnd':'conflict'}}))
