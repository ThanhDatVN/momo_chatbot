"""Conservative budget/function phrases with offsets into the original message.

This is a bounded parser, not a general language model. Ambiguous constraints
stay unresolved; a product price never silently becomes the customer's budget.
"""
from decimal import Decimal, InvalidOperation
import re
import unicodedata
from app.sales.money_words import WordMoney,mentions as word_mentions

GUARDED_FIELDS = {'budget_vnd', 'budget_scope', 'budget_comparison', 'use_case', 'preference'}
NUMBER = r'\d{1,3}(?:[ . ,\u00a0]\d{3})+|\d+(?:[.,]\d+)*'
MONEY = re.compile(r'(?<![\w])(?P<number>' + NUMBER + r')\s*(?P<unit>trieu\b|tr\b|k\b|nghin\b|ngan\b|vnd\b|dong\b|d\b)?')
CUE = re.compile(r'\b(?:ngan sach|budget|toi da|khong qua|khong vuot(?: qua)?|khong hon|duoi|khoang|tam)\b')
CLAUSE = re.compile(r'[,.;!?\n](?!\d)|\b(?:nhung|tuy nhien)\b')
FUNCTION = re.compile(r'\bsac nhanh\b|\bfast.?charg\w*|\bsac co ban\b|\bxuat hinh\b|\bvideo\b|\bman hinh\b')


def folded_offsets(text):
    chars, offsets = [], []
    for i, char in enumerate(text):
        normalized = ''.join(c for c in unicodedata.normalize('NFD', char.lower().replace('đ', 'd'))
                             if not unicodedata.combining(c))
        if not normalized and offsets:
            offsets[-1] = (offsets[-1][0], i + 1)
        for c in normalized:
            chars.append(c); offsets.append((i, i + 1))
    return ''.join(chars), offsets


def clauses(text):
    start = 0
    for separator in CLAUSE.finditer(text):
        yield start, separator.start()
        start = separator.end()
    yield start, len(text)


def span(message, offsets, start, end):
    return {'message_id': message['id'], 'start': offsets[start][0], 'end': offsets[end - 1][1]}


def amount(match):
    if isinstance(match,WordMoney):return match.value
    raw, unit = match['number'], match['unit'] or ''
    if unit not in {'k', 'nghin', 'ngan', 'tr', 'trieu'} and re.fullmatch(r'\d{1,3}(?:[ .,\u00a0]\d{3})+', raw):
        raw = re.sub(r'[ .,\u00a0]', '', raw)
    else:
        raw = raw.replace(' ', '').replace('\u00a0', '').replace(',', '.')
    try:
        value = Decimal(raw) * (1000000 if unit in {'tr', 'trieu'} else 1000 if unit in {'k', 'nghin', 'ngan'} else 1)
    except InvalidOperation:
        return None
    return int(value) if value == value.to_integral_value() and 0 <= value <= 1_000_000_000_000 else None


def budget_updates(message, last_question, correction):
    text, offsets = folded_offsets(message['text'])
    correction = correction or last_question == 'budget_vnd'
    candidates = []
    relevant_spans = []
    ambiguous = False
    for start, end in clauses(text):
        clause = text[start:end]
        cues = [cue for cue in CUE.finditer(clause) if not (cue.group()=='tam' and
            unicodedata.normalize('NFC',message['text'][offsets[start+cue.start()][0]:offsets[start+cue.end()-1][1]]).lower()=='tám')]
        # A ceiling for the shipping charge is not the customer's whole budget.
        shipping_charge=re.search(r'\b(?:phi ship|tien ship|phi giao|phi van chuyen)\b', clause)
        if shipping_charge and cues and shipping_charge.start()<cues[0].start() and not re.search(r'ngan sach|budget', clause):
            continue
        monies = sorted([*MONEY.finditer(clause),*word_mentions(clause,message['text'],offsets[start:end])],key=lambda m:m.start())
        explicit = bool(cues)
        short_answer = last_question == 'budget_vnd' and len(monies)==1 and bool(
            re.fullmatch(r'\s*(?:tam|khoang)?\s*',clause[:monies[0].start()]) and
            re.fullmatch(r'\s*(?:ca ship|gom ship|moi mon|ca gio)?\s*(?:nhe|thoi|a)?\s*',clause[monies[0].end():]))
        if not explicit and not short_answer:
            if candidates and monies and (re.match(r'\s*(?:hoac|hay|thuc ra|sua lai|chi con|chi co|con)\b', clause)
                                         or not clause[:monies[0].start()].strip()):
                relevant_spans.append(span(message, offsets, start, end))
                ambiguous = True
            continue
        relevant_spans.append(span(message, offsets, start, end))
        if any(quote in clause for quote in ('"', '“', '”', '«', '»')):
            # Quoted budgets may belong to a different speaker. Ask rather than
            # promoting a quoted amount to the current customer's constraint.
            ambiguous = True
        selected = []
        for i, money in enumerate(monies):
            previous_end = monies[i - 1].end() if i else 0
            anchors = [cue for cue in cues if previous_end <= cue.start() and cue.end() <= money.start()]
            if not anchors and not short_answer:
                # An unlabelled alternative after a budget cannot be guessed.
                if selected and not re.search(r'\b(?:gia|phi|mau|bo|san pham)\b', clause[previous_end:money.start()]):
                    ambiguous = True
                continue
            anchor_start = anchors[0].start() if anchors else money.start()
            prefix = clause[anchor_start:money.start()]
            context = clause[previous_end:money.start()]
            if (len(prefix) > 65 or re.search(r'khong phai|khong co|chua co|chua biet|khong biet|[<>?]|[-–]', context)
                    or re.search(r'khong duoi|toi thieu|it nhat|\b(?:tren|hon)\b', context) and not re.search(r'khong hon', context)):
                ambiguous = True
                continue
            value = amount(money)
            if value is None or re.match(r'\s*(?:usd\b|eur\b|do la\b|euro\b|[$€¥])',clause[money.end():]):
                ambiguous = True
                continue
            preference = bool(re.search(r'\b(?:khoang|tam)\b', prefix)) and not re.search(r'toi da|khong qua|khong vuot|khong hon|duoi', prefix)
            selected.append({'value': value, 'constraint': 'preference' if preference else 'hard',
                             'comparison': 'lt' if re.search(r'\bduoi\b', prefix) else 'lte',
                             'evidence': [span(message, offsets, start + anchor_start, start + money.end())]})
        if not selected:
            ambiguous = True
        candidates.extend(selected)
    if not relevant_spans:
        return []
    explicit_unknown = bool(re.search(r'(?:ngan sach|budget).{0,20}(?:chua biet|khong biet)|(?:chua biet|khong biet).{0,20}(?:ngan sach|budget)', text))
    different = {(c['value'], c['constraint'], c['comparison']) for c in candidates}
    if ambiguous or len(different) != 1:
        return [{'field': 'budget_vnd', 'value': None, 'status': 'unknown' if explicit_unknown else 'conflict',
                 'constraint': 'hard', 'evidence': relevant_spans[-8:], 'correction': correction}]
    candidate = candidates[0]
    evidence = candidate['evidence']
    result = [{'field': 'budget_vnd', 'value': candidate['value'], 'status': 'known',
               'constraint': candidate['constraint'], 'evidence': evidence, 'correction': correction},
              {'field': 'budget_comparison', 'value': candidate['comparison'], 'status': 'known',
               'constraint': 'context', 'evidence': evidence, 'correction': correction}]
    # Scope is context, not a reason to treat a separate product price as budget.
    scopes = [('including_shipping', r'ca ship|ca phi giao|gom ship|gom phi giao'),
              ('per_item', r'moi mon|tung mon|moi cai'),
              ('items_total', r'ca gio|tong gio|tien hang|ca bo|tong hang')]
    found = [(value, re.search(pattern, text)) for value, pattern in scopes]
    found = [(value, match) for value, match in found if match]
    scope = found[0][0] if len(found) == 1 else 'unknown'
    scope_evidence = [span(message, offsets, found[0][1].start(), found[0][1].end())] if len(found) == 1 else evidence
    result.append({'field': 'budget_scope', 'value': scope, 'status': 'known',
                   'constraint': 'context', 'evidence': scope_evidence, 'correction': correction})
    return result


def preference_updates(message,correction):
    text,offsets=folded_offsets(message['text']);found=[]
    pattern=re.compile(r'\bgon nhe\b|\bnho gon\b|\bde (?:bo|cat|mang) (?:vao )?tui\b')
    for start,end in clauses(text):
        clause=text[start:end]
        for match in pattern.finditer(clause):
            before=re.split(r'\b(?:va|ma|chi)\b',clause[:match.start()])[-1];after=clause[match.end():]
            negative=bool(re.search(r'\b(?:khong|chua|dung)\b[^,.;!?]{0,40}$',before) or
                re.match(r'\s*(?:thi\s+)?(?:khong can|khong quan trong|chua biet|chua ro)',after) or
                any(mark in clause for mark in ('"','“','”','«','»')) or end<len(text) and text[end]=='?')
            found.append((not negative,span(message,offsets,start,end)))
    if not found:return []
    states={positive for positive,_ in found}
    positive=found[-1][0] if correction else states=={True}
    status='known' if positive else 'conflict' if len(states)>1 and not correction else 'unknown'
    return [{'field':'preference','value':'compact' if positive else None,'status':status,
        'constraint':'preference','correction':correction,'evidence':[e for _,e in found][-8:]}]


def function_updates(message, correction):
    text, offsets = folded_offsets(message['text'])
    positives, mentions = [], []
    for start, end in clauses(text):
        clause = text[start:end]
        for match in FUNCTION.finditer(clause):
            before, after = clause[:match.start()], clause[match.end():]
            evidence = span(message, offsets, start, start + match.end())
            mentions.append(evidence)
            # Consider the current phrase, not a negation in the previous one.
            before = re.split(r'\b(?:va|ma|chi)\b', before)[-1]
            if re.search(r'\b(?:khong|chua|chang|dung)\b', before) or re.match(r'\s*(?:thi\s+)?(?:khong can|khong muon|khong dung)', after):
                continue
            name = match.group()
            value = 'fast_charging' if name.startswith(('sac nhanh', 'fast')) else 'basic_charging' if name == 'sac co ban' else 'video'
            positives.append((value, evidence))
    if not mentions:
        return []
    distinct = {value for value, _ in positives}
    value = positives[0][0] if len(distinct) == 1 else None
    return [{'field': 'use_case', 'value': value, 'status': 'known' if value else 'conflict',
             'constraint': 'hard', 'correction': correction,
             'evidence': [e for _, e in positives][-8:] if value else mentions[-8:]}]
