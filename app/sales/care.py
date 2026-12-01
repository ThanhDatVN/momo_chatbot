"""Authorized support cases, source-aware handoffs and append-only lifecycle.

All writes (including replay receipts) commit under SQLite's single write lock.
Care never changes a quote receipt, approves a refund or creates provider events.
"""
from copy import deepcopy
from datetime import datetime, timezone

from app.schemas import parse_timestamp
from app.sales.data_adapter import record
from app.sales.workflow import digest, validate_workflow
from app.services.projects import identifier
from app.storage.sqlite import AuthorizationError


class CareError(Exception):
    def __init__(self, code, status=422):
        self.code, self.status = code, status
        super().__init__(code)


class CareService:
    def __init__(self, store, *, clock=None):
        self.store = store
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def time(self):
        return parse_timestamp(self.clock())

    def scope(self, data, cid):
        if data.get('kind') != 'sales' or 'workflow' not in data:
            raise CareError('workflow_0_2_required')
        wf = data['workflow']
        conv = next((c for c in wf['conversations'] if c['id'] == cid), None)
        if not conv:
            raise CareError('record_not_found', 404)
        return wf, conv

    def load(self, wid, cid, token):
        if not self.store.authorized(wid, token):
            raise AuthorizationError('workspace_not_found')
        data = self.store.get(wid)
        if not data:
            raise AuthorizationError('workspace_not_found')
        self.scope(data, cid)
        return data

    def order(self, wf, conv, oid):
        order = next((o for o in wf['orders'] if o['id'] == oid and o['customer_id'] == conv['customer_id']), None)
        if not order:
            raise CareError('record_not_found', 404)
        return order

    def case(self, wf, conv, case_id):
        case = next((c for c in wf['cases'] if c['id'] == case_id and c['conversation_id'] == conv['id'] and c['customer_id'] == conv['customer_id']), None)
        if not case:
            raise CareError('record_not_found', 404)
        return case

    def span(self, conv, span, role=None):
        message = next((m for m in conv['messages'] if m['id'] == span['message_id']), None)
        if not message or not 0 <= span['start'] < span['end'] <= len(message['text']):
            raise CareError('invalid_message_span')
        if role and message['role'] != role:
            raise CareError('request_requires_customer' if role == 'customer' else 'agreement_requires_staff')
        return {'span': deepcopy(span), 'role': message['role'], 'at': message['at'],
                'source_id': message.get('source_id'), 'conversation_source_ids': conv['source_ids'],
                'text': message['text'][span['start']:span['end']]}

    def sources(self, wf, conv, actor):
        sid = 'care_source_' + digest(conv['id'])[:24]
        if not any(s['id'] == sid for s in wf['sources']):
            wf['sources'].append({'id': sid, 'origin': wf['shop']['origin'],
                'locator': 'seller_desk_manual:' + conv['id'], 'observed_at': self.time().isoformat(), 'sha256': None})
        return sid

    def checked(self, data, operation, actor):
        normalized, errors = validate_workflow(data['workflow'])
        if errors:
            raise CareError('invalid_care_state')
        data['workflow'] = normalized
        data['audit'].append({'kind': operation, 'actor': actor, 'at': self.time().isoformat()})

    def mutate(self, wid, cid, token, operation, body, change):
        def atomic(data):
            wf, conv = self.scope(data, cid)
            fingerprint_input = {'operation': operation, 'conversation_id': cid,
                'payload': {k: v for k, v in body.items() if k not in {'expected_version', 'idempotency_key'}}}
            from app.access_control import REQUEST_ACCESS
            context = REQUEST_ACCESS.get()
            if context and context['actor']['managed']:
                fingerprint_input['principal_id'] = context['actor']['id']
            fingerprint = digest(fingerprint_input)
            receipts = wf.setdefault('care_idempotency', [])
            old = next((r for r in receipts if r['key'] == body['idempotency_key']), None)
            if old:
                if old['fingerprint'] != fingerprint:
                    raise CareError('idempotency_payload_conflict', 409)
                return deepcopy(old['result']) | {'replayed': True}, False
            if data['version'] != body['expected_version']:
                raise CareError('stale_workspace_version', 409)
            result = change(data, wf, conv)
            result['replayed'] = False
            receipts.append({'key': body['idempotency_key'], 'fingerprint': fingerprint, 'result': deepcopy(result)})
            self.checked(data, operation, body['actor'])
            return result, True
        return self.store.atomic_sales(wid, token=token, operation=atomic)

    def order_view(self, order):
        events = []
        for e in order['events']:
            origin = e.get('origin', 'unknown')
            # A synthetic importer cannot promote its own event to a real
            # carrier/provider simply by setting the origin field.
            if order['origin'] == 'synthetic' and origin != 'manual':
                origin = 'synthetic'
            elif origin == 'unknown' and 'synthetic' in e['kind']:
                origin = 'synthetic'
            events.append(deepcopy(e) | {'display_origin': origin})
        draft = order['kind'] in {'quote_draft', 'legacy_draft'}
        # Raw order status and manual reports are never provider verification.
        def verified(origin, kinds):
            rows = [e for e in events if e['display_origin'] == origin and e['kind'] in kinds and
                    parse_timestamp(e['at']) <= self.time()]
            if draft or order['origin'] != 'shop' or not rows:
                return None
            return max(rows, key=lambda e: parse_timestamp(e['at']))
        return {'id': order['id'], 'kind': order['kind'], 'origin': order['origin'],
            'created_at': order['created_at'], 'recorded_status': order['status'],
            'recorded_payment_status': order['payment_status'], 'source_ids': order['source_ids'],
            'shipping_verified': verified('carrier', {'shipped', 'in_transit', 'delivered', 'delivery_failed'}),
            'payment_verified': verified('payment_provider', {'paid', 'refunded', 'payment_failed'}),
            'events': events, 'is_purchase': not draft, 'stock_reserved': False}

    def policies(self, wf, order, topic):
        current_at = self.time()
        def active(p, at):
            return (not p['effective_from'] or parse_timestamp(p['effective_from']) <= at) and (not p['effective_to'] or at < parse_timestamp(p['effective_to']))
        current = [p for p in wf['policies'] if p['topic'] == topic and active(p, current_at)]
        basis, applicable, at = 'current_reference_only', [], current_at
        if order and order['kind'] in {'historical_shop', 'historical_synthetic'}:
            at = parse_timestamp(order['created_at'])
            snapshots = [p for p in order.get('purchase_policy_snapshots', []) if p['topic'] == topic and active(p, at)]
            if snapshots:
                basis, applicable = 'purchase_snapshot', snapshots
            else:
                # An undated policy cannot prove the terms at purchase. A linked
                # historical version with an explicit interval can be referenced.
                applicable = [p for p in wf['policies'] if p['topic'] == topic and p['effective_from'] and active(p, at)
                              and (topic != 'returns' or p['id'] == order.get('policy_id'))]
                basis = 'historical_interval' if applicable else 'purchase_policy_missing'
        elif order:
            basis = 'draft_reference_only'
        else:
            applicable = current
        return {'topic': topic, 'basis': basis, 'at': at.isoformat(), 'captured_at': current_at.isoformat(),
            'applicable': deepcopy(applicable), 'current_reference': deepcopy(current),
            'human_decision_required': not applicable or any(p['review']['status'] != 'approved' or p['origin'] != 'shop' for p in applicable)}

    def context(self, wid, cid, token, order_id=None, issue_kind='returns'):
        data = self.load(wid, cid, token)
        wf, conv = self.scope(data, cid)
        order = self.order(wf, conv, order_id) if order_id else None
        topic = {'refund': 'returns', 'order_status': 'shipping', 'human': 'returns', 'policy': 'returns'}.get(issue_kind, issue_kind)
        relevant_sources = set(conv['source_ids'])
        for r in wf['policies'] + wf['facts'] + [o for o in wf['orders'] if o['customer_id'] == conv['customer_id']]:
            relevant_sources.update(r['source_ids'])
        relevant_sources.add('care_source_' + digest(conv['id'])[:24])
        return {'version': data['version'], 'customer': next(c for c in wf['customers'] if c['id'] == conv['customer_id']),
            'conversation': conv, 'orders': [self.order_view(o) for o in wf['orders'] if o['customer_id'] == conv['customer_id']],
            'order': self.order_view(order) if order else None, 'policy_context': self.policies(wf, order, topic),
            'cases': [c for c in wf['cases'] if c['conversation_id'] == cid and c['customer_id'] == conv['customer_id']],
            'sources': [s for s in wf['sources'] if s['id'] in relevant_sources], 'manual_tasks_only': True, 'outbound_connected': False}

    def create(self, wid, cid, token, body):
        def change(data, wf, conv):
            order = self.order(wf, conv, body['order_id']) if body['order_id'] else None
            request = self.span(conv, body['request'], 'customer')
            for span in body['shop_agreements']:
                self.span(conv, span, 'staff')
            topic = {'refund': 'returns', 'order_status': 'shipping', 'human': 'returns', 'policy': 'returns'}.get(body['issue_kind'], body['issue_kind'])
            policy = self.policies(wf, order, topic)
            reasons, unknowns = [], list(body['unknowns'])
            if not order:
                reasons.append('order_missing'); unknowns.append('Chưa có đơn được đối chiếu; cần hỏi mã đơn nếu xử lý sau mua.')
            elif order['kind'] in {'quote_draft', 'legacy_draft'}:
                reasons.append('draft_not_purchase'); unknowns.append('Đơn này là nháp; chưa xác nhận đã mua, giao hoặc thanh toán.')
            if policy['basis'] == 'purchase_policy_missing':
                reasons.append('purchase_policy_missing'); unknowns.append('Thiếu policy đúng lúc mua; người phụ trách cần xác minh quyền lợi cũ.')
            if policy['human_decision_required']:
                reasons.append('policy_review_required'); unknowns.append('Policy cần người phù hợp kiểm tra trước khi quyết định quyền lợi.')
            if body['exception_requested'] or body['issue_kind'] in {'refund', 'human'}:
                reasons.append('human_approval_required')
            if order and not self.order_view(order)['shipping_verified']:
                unknowns.append('Chưa có sự kiện hãng vận chuyển được xác minh.')
            if order and not self.order_view(order)['payment_verified']:
                unknowns.append('Chưa có sự kiện thanh toán từ nhà cung cấp được xác minh.')
            at = self.time().isoformat()
            case = record(identifier('case'), wf['shop']['id'], self.sources(wf, conv, body['actor']), wf['shop']['origin']) | {
                'customer_id': conv['customer_id'], 'conversation_id': cid, 'order_id': order['id'] if order else None,
                'policy_ids': list(dict.fromkeys(p['id'] for p in policy['applicable'])), 'status': 'new', 'owner': None,
                'issue_kind': body['issue_kind'], 'issue': body['issue'], 'customer_request': request['text'],
                'next_action': body['next_action'], 'unknowns': list(dict.fromkeys(unknowns)),
                'evidence': [body['request']] + body['shop_agreements'], 'shop_agreements': body['shop_agreements'],
                'actions_taken': [], 'created_at': at, 'updated_at': at, 'handoff_reason': body['handoff_reason'],
                'escalation_reasons': reasons, 'order_snapshot': deepcopy(order), 'policy_context': policy,
                'history': [{'at': at, 'actor': body['actor'], 'status': 'new', 'reason': body['handoff_reason'],
                    'action': 'create', 'owner': None, 'next_action': body['next_action']}]}
            wf['cases'].append(case)
            return {'case': deepcopy(case)}
        return self.mutate(wid, cid, token, 'create_support_case', body, change)

    def packet(self, wf, conv, case):
        order = self.order(wf, conv, case['order_id']) if case['order_id'] else None
        sources = set(case['source_ids'] + conv['source_ids'])
        for p in case.get('policy_context', {}).get('applicable', []):
            sources.update(p['source_ids'])
        if order:
            sources.update(order['source_ids'])
        evidence = [self.span(conv, s) for s in case['evidence']]
        return {'case_id': case['id'], 'customer_id': case['customer_id'], 'conversation_id': conv['id'],
            'customer_need': case['customer_request'], 'issue': case['issue'], 'issue_kind': case['issue_kind'],
            'shop_agreed': [self.span(conv, s, 'staff') for s in case.get('shop_agreements', [])],
            'evidence': evidence, 'order_at_handoff': case.get('order_snapshot'),
            'order_now': self.order_view(order) if order else None,
            'policy_at_handoff': case.get('policy_context', {}),
            'policy_now': self.policies(wf, order, case.get('policy_context', {}).get('topic', 'returns')),
            'known': ['Đã đối chiếu đơn và khách trong workspace.' if order else 'Chưa đối chiếu được mã đơn.'],
            'actions_taken': case['actions_taken'], 'missing': case['unknowns'], 'handoff_reason': case.get('handoff_reason'),
            'escalation_reasons': case.get('escalation_reasons', []), 'next_action': case['next_action'],
            'owner': case['owner'], 'status': case['status'], 'resolution': case.get('resolution'), 'history': case['history'],
            'sources': [s for s in wf['sources'] if s['id'] in sources],
            'no_refund_or_outbound_action': True}

    def get(self, wid, cid, case_id, token):
        data = self.load(wid, cid, token)
        wf, conv = self.scope(data, cid)
        case = self.case(wf, conv, case_id)
        return {'version': data['version'], 'case': case, 'handoff': self.packet(wf, conv, case),
            'gaps': [g for g in wf.get('gaps', []) if g['case_id'] == case_id],
            'tasks': [t for t in wf['tasks'] if t['case_id'] == case_id]}

    def action(self, wid, cid, case_id, token, body):
        def change(data, wf, conv):
            case = self.case(wf, conv, case_id)
            action, previous = body['action'], case['status']
            if action == 'reopen':
                if previous != 'resolved' or not body['next_action']:
                    raise CareError('reopen_requires_resolved_case_and_next_action')
                case['status'], case['resolution'] = ('assigned' if case['owner'] else 'new'), None
            elif previous == 'resolved':
                raise CareError('resolved_case_requires_reopen', 409)
            elif action == 'assign':
                if not body['owner']:
                    raise CareError('owner_required')
                case['owner'], case['status'] = body['owner'], 'assigned'
            elif action in {'waiting_customer', 'waiting_shop'}:
                if not case['owner'] or not body['next_action']:
                    raise CareError('owner_and_next_action_required')
                case['status'] = action
            elif action == 'resolve':
                if not case['owner'] or not body['work_confirmed']:
                    raise CareError('resolution_requires_owner_and_work_confirmation')
                if any(t['case_id'] == case_id and t['status'] == 'confirmed' for t in wf['tasks']):
                    raise CareError('unresolved_case_tasks')
                case['status'], case['resolution'] = 'resolved', body['reason']
            elif action == 'record_action':
                case['actions_taken'].append(body['reason'])
            if body['next_action']:
                case['next_action'] = body['next_action']
            at = self.time().isoformat()
            case['updated_at'] = at
            case['history'].append({'at': at, 'actor': body['actor'], 'status': case['status'], 'reason': body['reason'],
                'action': action, 'previous_status': previous, 'owner': case['owner'], 'next_action': case['next_action'],
                'work_confirmed': body['work_confirmed'] if action == 'resolve' else False})
            return {'case': deepcopy(case)}
        return self.mutate(wid, cid, token, 'support_case_action:' + case_id, body, change)

    def event(self, wid, cid, oid, token, body):
        def change(data, wf, conv):
            order = self.order(wf, conv, oid)
            if parse_timestamp(body['at']) > self.time():
                raise CareError('event_time_in_future')
            event = {'id': identifier('event'), 'at': body['at'], 'kind': body['kind'], 'source': body['source'],
                'origin': 'manual', 'recorded_at': self.time().isoformat(), 'actor': body['actor'], 'note': body['note']}
            sid = self.sources(wf, conv, body['actor'])
            if sid not in order['source_ids']:
                order['source_ids'].append(sid)
            event['source_id'] = sid
            order['events'].append(event)
            return {'event': event, 'order': self.order_view(order)}
        return self.mutate(wid, cid, token, 'record_manual_order_event:' + oid, body, change)

    def gap(self, wid, cid, case_id, token, body):
        def change(data, wf, conv):
            case = self.case(wf, conv, case_id)
            self.span(conv, body['evidence'])
            entity, kind = body['entity_id'], body['entity_type']
            if kind == 'order':
                self.order(wf, conv, entity)
                if entity != case['order_id']: raise CareError('record_not_found', 404)
            elif kind == 'customer':
                if entity != conv['customer_id']: raise CareError('record_not_found', 404)
            elif not any(r['id'] == entity for r in wf['policies' if kind == 'policy' else 'facts']):
                raise CareError('record_not_found', 404)
            gaps = wf.setdefault('gaps', [])
            existing = next((g for g in gaps if g['case_id'] == case_id and g['entity_type'] == kind and g['entity_id'] == entity
                and g['field'] == body['field'] and g['status'] == 'proposed'), None)
            if existing:
                if body['evidence'] not in existing['evidence']:
                    if len(existing['evidence']) >= 20: raise CareError('gap_evidence_limit')
                    existing['evidence'].append(body['evidence'])
                existing['observation_ids'].append(body['idempotency_key'])
                return {'gap': deepcopy(existing)}
            sid = self.sources(wf, conv, body['actor'])
            gap = record(identifier('gap'), wf['shop']['id'], sid, wf['shop']['origin']) | {
                'customer_id': conv['customer_id'], 'conversation_id': cid, 'case_id': case_id,
                **{k: body[k] for k in ('entity_type', 'entity_id', 'field', 'question', 'dependency', 'owner')},
                'evidence': [body['evidence']], 'status': 'proposed', 'observation_ids': [body['idempotency_key']],
                'history': [{'at': self.time().isoformat(), 'actor': body['actor'], 'status': 'proposed', 'reason': body['question']}]}
            gaps.append(gap)
            return {'gap': deepcopy(gap)}
        return self.mutate(wid, cid, token, 'record_case_gap:' + case_id, body, change)

    def gap_action(self, wid, cid, gid, token, body):
        def change(data, wf, conv):
            gap = next((g for g in wf.get('gaps', []) if g['id'] == gid and g['conversation_id'] == cid and g['customer_id'] == conv['customer_id']), None)
            if not gap: raise CareError('record_not_found', 404)
            if body['action'] == 'review':
                if gap['status'] != 'proposed' or not body['proposed_value'] or not body['reviewed_source_ids']:
                    raise CareError('gap_review_requires_value_and_sources')
                sources = [s for s in wf['sources'] if s['id'] in body['reviewed_source_ids']]
                entity_rows = [r for r in wf['policies' if gap['entity_type'] == 'policy' else 'facts']
                               if r['id'] == gap['entity_id']] if gap['entity_type'] in {'policy', 'product'} else wf['policies'] + wf['facts']
                governed_sources = {sid for r in entity_rows for sid in r['source_ids']}
                if len(sources) != len(set(body['reviewed_source_ids'])) or not set(body['reviewed_source_ids']).issubset(governed_sources) or any(s['locator'].startswith(('seller_desk', 'legacy_workspace')) for s in sources):
                    raise CareError('gap_review_requires_independent_sources')
                gap.update(status='reviewed', proposed_value=body['proposed_value'], reviewed_source_ids=body['reviewed_source_ids'])
            else:
                if gap['status'] != 'reviewed': raise CareError('gap_must_be_reviewed_before_publish')
                gap['status'] = 'published'
            gap['history'].append({'at': self.time().isoformat(), 'actor': body['actor'], 'status': gap['status'], 'reason': body['reason']})
            # Publication records a reviewed workspace note. It never overwrites
            # shop policy/catalog, and is not fed into consultation retrieval.
            return {'gap': deepcopy(gap), 'policy_changed': False, 'retrieval_changed': False}
        return self.mutate(wid, cid, token, 'review_gap:' + gid, body, change)

    def manual_task(self, wid, cid, case_id, token, body):
        def change(data, wf, conv):
            case = self.case(wf, conv, case_id)
            source = self.span(conv, body['evidence'])
            if source['role'] == 'assistant_draft':
                raise CareError('unsent_draft_cannot_source_task')
            if case['status'] == 'resolved':
                raise CareError('resolved_case_requires_reopen', 409)
            at = self.time().isoformat()
            task = record(identifier('task'), wf['shop']['id'], self.sources(wf, conv, body['actor']), wf['shop']['origin']) | {
                'customer_id': conv['customer_id'], 'conversation_id': cid, 'case_id': case_id,
                'status': 'confirmed', 'title': body['title'], 'owner': body['owner'], 'due_at': body['due_at'],
                'due_window': None, 'timezone': 'Asia/Saigon', 'internal_only': True, 'source_kind': 'manual_internal',
                'evidence': [body['evidence']], 'confirmed_by': body['actor'], 'confirmed_at': at,
                'history': [{'action': 'manual_create', 'at': at, 'actor': body['actor']}]}
            wf['tasks'].append(task)
            return {'task': deepcopy(task), 'contact_permission_granted': False}
        return self.mutate(wid, cid, token, 'manual_case_task:' + case_id, body, change)

    def task_action(self, wid, cid, tid, token, body):
        def change(data, wf, conv):
            task = next((t for t in wf['tasks'] if t['id'] == tid and t['conversation_id'] == cid and t['customer_id'] == conv['customer_id']), None)
            if not task: raise CareError('record_not_found', 404)
            if task['status'] != 'confirmed': raise CareError('task_already_closed', 409)
            task['status'] = body['action']
            task['history'].append({'action': body['action'], 'at': self.time().isoformat(), 'actor': body['actor'], 'reason': body['reason']})
            return {'task': deepcopy(task)}
        return self.mutate(wid, cid, token, 'manual_task_action:' + tid, body, change)
