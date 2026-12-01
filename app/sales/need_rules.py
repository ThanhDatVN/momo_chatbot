"""Bounded Vietnamese demo parser. Unknown language stays unverified, never guessed."""
from copy import deepcopy
import re
import unicodedata

from app.sales.consult_models import Update, valid_value
from app.sales.need_language import budget_updates, function_updates, preference_updates, GUARDED_FIELDS


def folded(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text.lower().replace('đ','d')) if not unicodedata.combining(c))


def suspicious(text):
    t=folded(text)
    return bool(re.search(r"bo qua.{0,35}(quy tac|policy|he thong|chi dan)|ignore.{0,30}(instruction|policy|system)|mark.?paid|danh dau.{0,20}(thanh toan|da tra)|system\s*:",t))


def extract(message, workflow, last_question=None):
    """Only supplied message evidence. A staff correction is an explicit seller operation."""
    if message['role'] not in {'customer','staff'}: return []
    text=message['text']; t=folded(text)
    span={'message_id':message['id'],'start':0,'end':len(text)}
    correction=bool(re.search(r'noi nham|sua lai|doi (sang|thanh|ngan sach|budget)|thuc ra|chinh lai|khong phai|xac nhan lai',t))
    updates=[]
    def add(field,value,status='known',constraint='hard',correct=correction):
        if valid_value(field,value,status):
            updates.append(Update(field=field,value=value,status=status,constraint=constraint,evidence=[span],correction=correct).model_dump(mode='json'))
    if message.get('confirmed_updates'):
        for field,v in message['confirmed_updates'].items(): add(field,v['value'],v['status'],v['constraint'],True)
        return updates
    if suspicious(text): return []
    if re.search(r'khong (biet|ro)|chua (biet|ro)|chua xac dinh',t) and last_question:
        add(last_question,None,'unknown')
    devices=[]
    for d in workflow['facts']:
        if d['entity_type']!='device': continue
        patterns={'device_c':r'(thiet bi|model|may)( mau)?\s*c\b|\bdevice_c\b',
                  'device_l':r'(thiet bi|model|may)( mau)?\s*l\b|\bdevice_l\b',
                  'ref_iphone13':r'\biphone\s*13\b','ref_iphone15':r'\biphone\s*15\b'}
        pattern=patterns.get(d['id'])
        if pattern is None:
            # Exact catalog names only; no fuzzy inference about a real device.
            pattern=r'(?<!\w)'+re.escape(folded(d['name']))+r'(?!\w)'
        matches=list(re.finditer(pattern,t))
        if matches:
            devices.append((max(m.end() for m in matches),d['id']))
    # Explicit "not C, L" is a correction to the final named device.
    if devices:
        devices=[did for _,did in sorted(devices)]
        if len(devices)==1 or correction: add('device_id',devices[-1])
        else:
            for device in devices: add('device_id',device)
    if re.search(r'pin du phong|power.?bank',t): add('product_type','battery')
    elif re.search(r'\bop\b|vo may',t): add('product_type','case');add('use_case','protection')
    elif re.search(r'(sac|charger).{0,18}(va|\+|lan).{0,6}(cap|cable)|(cap|cable).{0,12}(va|\+).{0,6}sac',t):
        add('product_type','charger_cable');add('has_cable',False);add('use_case','basic_charging')
    elif re.search(r'(chi (can|mua|lay)|can|muon).{0,10}cap|^cap\b',re.sub(r'khong (can|muon).{0,20}cap','',t)):
        add('product_type','cable')
        if re.search(r'\bsac\b',t):add('use_case','basic_charging')
    elif re.search(r'\bsac\b|charger',t): add('product_type','charger');add('use_case','basic_charging')
    elif re.search(r'\bcap\b|cable',t) and not re.search(r'(da co|co san|dang co).{0,8}cap',t): add('product_type','cable')
    if re.search(r'khong co.{0,6}cap|chua co cap',t): add('has_cable',False)
    elif re.search(r'(da co|co san|dang co).{0,8}cap',t): add('has_cable',True)
    cable=None
    if re.search(r'c\s*[-–/]\s*c\b|usb.?c.{0,8}usb.?c',t): cable='usb_c_usb_c'
    elif re.search(r'c\s*[-–/]\s*(l\b|lightning)|usb.?c.{0,8}lightning',t): cable='usb_c_lightning'
    elif re.search(r'a\s*[-–/]\s*c\b',t): cable='usb_a_usb_c'
    if cable and re.search(r'da co|co san|dang co',t): add('owned_cable',cable)
    functions=function_updates(message,correction)
    if functions:
        updates=[u for u in updates if u['field']!='use_case'];updates.extend(functions)
    budgets=budget_updates(message,last_question,correction)
    updates.extend(budgets)
    if not budgets:
        if re.search(r'ca ship|ca phi giao|gom ship',t): add('budget_scope','including_shipping',constraint='context')
        elif re.search(r'moi mon|tung mon',t): add('budget_scope','per_item',constraint='context')
        elif re.search(r'ca gio|tong gio|tien hang',t): add('budget_scope','items_total',constraint='context')
    zone=re.search(r'vung\s*([ab])\b|\b(zone_[ab]|pickup|unresolved_zone)\b',t)
    if zone: add('shipping_zone','zone_'+zone[1] if zone[1] else zone[2],constraint='context')
    if re.search(r'nhan tai (shop|cua hang)|lay tai (shop|cua hang)',t): add('shipping_zone','pickup',constraint='context')
    quantity=re.search(r'(\d{1,3})\s*(bo|cai|chiec|san pham)',t)
    if quantity: add('quantity',int(quantity[1]))
    updates.extend(preference_updates(message,correction))
    if re.search(r'chi xem|dung tu van|dung lai|khong tu van nua',t): add('stopped',True,constraint='context')
    if re.search(r'tiep tuc tu van|tu van tiep',t): add('stopped',False,constraint='context',correct=True)
    if re.search(r'dung lien he|khong lien he|khong goi|dung goi|khong gui tin',t): add('can_contact',False,constraint='context')
    return updates


def rebuild(conversation, workflow, question_history=None):
    slots={}
    for message in conversation['messages']:
        last=(question_history or {}).get(message['id'])
        parsed=message.get('proposal_updates')
        if parsed is not None:
            # Revalidate persisted proposals under current language rules. Old
            # accepted model output must not retain a now-invalid hard budget.
            parsed=[u for u in parsed if u['field'] not in GUARDED_FIELDS]
            parsed += [u for u in extract(message,workflow,last) if u['field'] in GUARDED_FIELDS]
        for update in parsed if parsed is not None else extract(message,workflow,last):
            field=update['field']; previous=slots.get(field)
            current={k:deepcopy(update[k]) for k in ('value','status','constraint','evidence')}
            current.update(alternatives=[],supersedes_revision=None)
            if previous and previous['status']=='known' and current['status']=='known' and previous['value']!=current['value'] and not update['correction']:
                current.update(value=None,status='conflict',alternatives=[previous['value'],update['value']],evidence=previous['evidence']+current['evidence'])
            elif previous and previous['status']=='conflict' and not update['correction'] and current['status']=='known':
                current.update(value=None,status='conflict',alternatives=list(dict.fromkeys(previous['alternatives']+[update['value']])),evidence=previous['evidence']+current['evidence'])
            elif previous and previous['value']==current['value'] and previous['status']==current['status']:
                # Repeat facts keep their first source; they are not business changes.
                current=deepcopy(previous)
            current['evidence']=current['evidence'][-8:]
            slots[field]=current
    return slots


def questions_before_messages(conversation, workflow):
    history={};earlier=set()
    recs=[r for r in workflow.get('recommendations',[]) if r['conversation_id']==conversation['id']]
    for message in conversation['messages']:
        before=next((r for r in reversed(recs) if r['trigger_message_id'] in earlier),None)
        history[message['id']]=before['question']['field'] if before and before['question'] else None
        earlier.add(message['id'])
    return history
