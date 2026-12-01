"""Policy intent and source availability; never decides customer eligibility."""
import re
from app.schemas import parse_timestamp
from app.sales.need_rules import folded

LABELS={'returns':'đổi trả','warranty':'bảo hành','shipping':'giao hàng'}
PATTERNS={'returns':r'\bdoi tra\b|\btra hang\b|\bdoi hang\b|\bhoan tien\b|\bdoi duoc\b',
    'warranty':r'\bbao hanh\b',
    'shipping':r'\bphi (?:ship|giao|van chuyen)\b|\bmien ship\b|\bgiao hang\b|\bchinh sach ship\b'}


def requested_topics(text):
    text=folded(text)
    asking='?' in text or bool(re.search(r'\bchinh sach\b|\bcho.{0,12}hoi\b|\b(?:bao nhieu|bao lau|the nao|may ngay)\b|\b(?:muon|xin).{0,16}(?:doi tra|doi hang|tra hang|hoan tien)\b',text))
    if not asking:return []
    topics=[]
    for topic,pattern in PATTERNS.items():
        for match in re.finditer(pattern,text):
            before=re.split(r'[,.;!?]|\bnhung\b',text[:match.start()])[-1]
            if re.search(r'khong (?:can |muon )?hoi[^,.;!?]{0,24}$',before):continue
            topics.append(topic);break
    return topics


def plan(workflow,topics,at):
    result={'topics':topics,'eligible':[],'items':[],'transitions':[]}
    for topic in topics:
        candidates=[p for p in workflow['policies'] if p['topic']==topic];reasons=[];active=[]
        for policy in candidates:
            if policy['review']['status']!='approved':reasons.append('not_approved');continue
            begin=parse_timestamp(policy['effective_from']) if policy.get('effective_from') else None
            end=parse_timestamp(policy['effective_to']) if policy.get('effective_to') else None
            result['transitions'].extend(t for t in (begin,end) if t and t>at)
            if begin and begin>at:reasons.append('not_yet_effective');continue
            if end and end<=at:reasons.append('expired');continue
            if not policy['text'].strip():reasons.append('empty_text');continue
            active.append(policy)
        if not candidates:reasons.append('missing')
        result['eligible'].extend(active)
        result['items'].append({'topic':topic,'label':LABELS[topic],'active_ids':[p['id'] for p in active],
            'reasons':sorted(set(reasons))})
    return result


def packet(review_plan,cards):
    if not review_plan['topics']:return None
    items=[]
    for item in review_plan['items']:
        selected=[c for c in cards if c['kind']=='policy' and c['value'].get('policy_id') in item['active_ids']]
        omitted=len(item['active_ids'])-len(selected);reasons=list(item['reasons'])
        if omitted:reasons.append('not_in_context')
        items.append({'topic':item['topic'],'label':item['label'],'source_cards':[c['id'] for c in selected],
            'availability':'incomplete' if omitted else 'available' if selected else 'unavailable',
            'reasons':reasons,'multiple_active':len(item['active_ids'])>1,'omitted_count':omitted})
    return {'eligibility':'not_assessed','requested_topics':list(review_plan['topics']),'items':items}
