"""Integer VND quote arithmetic + adapter to the UNCHANGED promotion engine."""
from app.engine import evaluate
from app.schemas import MAX_MONEY,parse_timestamp


def calculate(lines,*,shipping_vnd,promotion,context,tax_included,other_charges_vnd,
              budget_vnd=None,budget_scope='including_shipping',hard_budget=True,budget_comparison='lte',
              at,expires_at):
    reasons=[];trace=[];decision='not_selected'
    def result(status,subtotal=None,discount=None,payable=None):
        if parse_timestamp(at)>=parse_timestamp(expires_at):
            status='stale'
            if 'quote_expired' not in reasons:reasons.append('quote_expired')
        return {'status':status,'subtotal_vnd':subtotal,'discount_vnd':discount,'payable_vnd':payable,
                'reasons':reasons,'calculation_trace':trace,'promotion_decision':decision}
    if not lines or len(lines)>30 or any(type(l['quantity']) is not int or not 1<=l['quantity']<=999 for l in lines):
        reasons.append('invalid_quantity');return result('blocked')
    for value,code in ((shipping_vnd,'invalid_shipping_fee'),(other_charges_vnd,'invalid_other_charges'),(budget_vnd,'invalid_budget')):
        if value is not None and (type(value) is not int or not 0<=value<=MAX_MONEY):
            reasons.append(code);return result('blocked')
    if any(l['unit_price_vnd'] is None for l in lines):
        reasons.append('price_unknown');return result('needs_clarification')
    if any(type(l['unit_price_vnd']) is not int or not 0<=l['unit_price_vnd']<=MAX_MONEY for l in lines):
        reasons.append('invalid_price');return result('blocked')
    subtotal=sum(l['unit_price_vnd']*l['quantity'] for l in lines)
    if subtotal>MAX_MONEY:
        reasons.append('amount_overflow');return result('blocked')
    if any(l['stock'] is not None and l['quantity']>l['stock'] for l in lines):reasons.append('insufficient_stock')
    if any(l['stock'] is None for l in lines):reasons.append('stock_unknown')
    discount=0
    if promotion is not None:
        tx={**context,'currency':'VND','amount_vnd':subtotal,'at':at}
        evaluation=evaluate(promotion,tx).model_dump(mode='json')
        decision=evaluation['decision'];discount=evaluation['reward_vnd']
        # Engine's policy expectation is NOT an evaluation label. Keep runtime key distinct.
        trace=[{('policy_value' if k=='expected' else k):v for k,v in row.items()} for row in evaluation['condition_trace']]
        if discount is None:
            for missing in evaluation['unresolved']:
                code='promotion_flag_unknown' if missing.startswith('transaction.flags') else 'rounding_unknown' if missing=='spec.rounding' else 'promotion_input_unknown'
                if code not in reasons:reasons.append(code)
            if not evaluation['unresolved']:reasons.append('promotion_unsupported')
    if shipping_vnd is None:reasons.append('shipping_unknown')
    if tax_included is None:reasons.append('tax_mode_unknown')
    elif tax_included is not True:reasons.append('tax_exclusive_unsupported')
    if other_charges_vnd is None:reasons.append('other_charges_unknown')
    money_known=shipping_vnd is not None and other_charges_vnd is not None and tax_included is True and discount is not None
    payable=subtotal-discount+shipping_vnd+other_charges_vnd if money_known else None
    if payable is not None and not 0<=payable<=MAX_MONEY:
        reasons.append('amount_overflow');payable=None
    if budget_vnd is not None and hard_budget:
        amounts=[l['unit_price_vnd'] for l in lines] if budget_scope=='per_item' else [subtotal-discount] if budget_scope=='items_total' and discount is not None else [payable] if budget_scope=='including_shipping' else [None]
        if any(v is None for v in amounts):
            if budget_scope not in {'per_item','items_total','including_shipping'}:reasons.append('budget_scope_unknown')
        elif any(v>=budget_vnd if budget_comparison=='lt' else v>budget_vnd for v in amounts):reasons.append('hard_budget_exceeded')
    blocked={'insufficient_stock','hard_budget_exceeded','amount_overflow','tax_exclusive_unsupported','promotion_unsupported'}
    status='blocked' if blocked.intersection(reasons) else 'needs_clarification' if reasons else 'ready_for_draft'
    return result(status,subtotal,discount,payable)
