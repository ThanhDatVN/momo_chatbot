"""Read-only freshness checks for durable input awaiting profile derivation.

Recommendations commit with the profile, and their trigger is an append-order
cursor even when an unchanged profile retains an older through_message_id.
No timestamp comparison or new persisted field/migration is required. Guarded
language slots are also checked against the current parser before using a
previously derived profile, including snapshots from older app versions.
"""

from app.sales.need_rules import rebuild, questions_before_messages
from app.sales.need_language import GUARDED_FIELDS


def pending_message_ids(workflow, conversation):
    cid = conversation['id']
    profile = next((p for p in reversed(workflow['profiles']) if p['conversation_id'] == cid), None)
    rec = next((r for r in reversed(workflow.get('recommendations', []))
                if r['conversation_id'] == cid), None)
    messages = conversation['messages']
    cursor = -1
    if rec and profile and rec['profile_id'] == profile['id']:
        cursor = next((i for i, m in enumerate(messages) if m['id'] == rec.get('trigger_message_id')), -1)
    pending = [m['id'] for m in messages[cursor + 1:] if m['role'] in {'customer', 'staff'}]
    if not pending and profile:
        current = rebuild(conversation, workflow, questions_before_messages(conversation, workflow))
        def business(slot):
            return {k: slot.get(k, [] if k == 'alternatives' else None)
                    for k in ('value', 'status', 'constraint', 'alternatives')} if slot else None
        if any(business(current.get(field)) != business(profile['slots'].get(field)) for field in GUARDED_FIELDS):
            pending = [m['id'] for m in messages if m['role'] in {'customer', 'staff'}]
    return pending
