"""Versioned shop data with provenance, preview, explicit review and atomic receipts."""
from copy import deepcopy
import hashlib

from app.sales.data_adapter import empty_workflow, legacy_projection, record, value
from app.sales.workflow import VERSION, digest, validate_workflow
from app.services.projects import now
from app.sales.retention import current_sources, retire_choices, prune_sources

GROUPS = ('facts', 'offers', 'policies', 'shipping', 'customers', 'promotions')


class DataError(Exception):
    def __init__(self, code, status=422, errors=None):
        self.code, self.status, self.errors = code, status, errors
        super().__init__(code)


def checked(workflow):
    normalized, errors = validate_workflow(workflow)
    if errors:
        raise DataError('invalid_shop_data', errors=errors)
    return normalized


def rows(workflow):
    yield 'shop', workflow['shop']
    for group in GROUPS:
        for row in workflow[group]:
            yield group, row


class ShopDataService:
    def __init__(self, store):
        self.store = store

    def create(self, key, token, request):
        payload = request.model_dump(mode='json')
        fingerprint = digest(payload)
        wid = 'sales_shop_' + hashlib.sha256((key + ':' + token).encode()).hexdigest()[:32]
        source = {'id': 'shop_created', 'origin': 'shop', 'locator': payload['source'],
                  'sha256': fingerprint, 'observed_at': now()}
        shop = record('shop', 'shop', source['id'], 'shop') | {
            'name': payload['name'], 'currency': 'VND',
            'prices_include_tax': value(None, source['id'], 'prices_include_tax'),
            'other_charges_vnd': value(None, source['id'], 'other_charges_vnd')}
        wf = checked(empty_workflow('shop_data', shop, [source]))
        doc = {'id': wid, 'kind': 'sales', 'schema_version': VERSION, 'name': payload['name'],
               'demo': False, 'version': 0, 'catalog_version': 1, 'workflow': wf,
               'drafts': [], 'orders': [], 'followups': [], 'data_receipts': [],
               'business_versions': {'catalog': 1, 'policy': 1, 'profiles': 0},
               'audit': [{'kind': 'create_shop', 'at': now(), 'actor': 'workspace_user'}],
               'import_receipt': {'key_sha256': digest(key), 'payload_hash': fingerprint},
               **legacy_projection(wf)}
        created = self.store.create_sales_import(wid, doc, token=token, payload_hash=fingerprint)
        return {'workspace_id': wid, 'created': created, 'replayed': not created}

    def scope(self, doc, expected=None):
        if not doc or doc.get('kind') != 'sales':
            raise DataError('workspace_not_found', 404)
        if 'workflow' not in doc:
            raise DataError('explicit_workflow_migration_required', 409)
        if expected is not None and doc['version'] != expected:
            raise DataError('stale_workspace_version', 409)
        return doc['workflow']

    def view(self, wid):
        doc = self.store.get(wid)
        wf = self.scope(doc)
        return {'workspace_id': wid, 'name': doc['name'], 'version': doc['version'],
                'demo': doc['demo'], 'workflow': wf,
                'review_targets': [{'group': group, 'id': row['id'], 'digest': digest(row),
                                    'status': row['review']['status']}
                                   for group, row in rows(wf)],
                'review_identity': 'self_declared_workspace_operator'}

    def apply(self, doc, payload):
        wf = doc['workflow']; origin = wf['shop']['origin']; sid = wf['shop']['id']
        source_id = 'edit_' + digest({'version': doc['version'], 'data': payload})[:32]
        stamp = now()
        wf['sources'].append({'id': source_id, 'origin': origin, 'locator': payload['source'],
                              'sha256': digest(payload), 'observed_at': stamp})
        touched = []

        def save(group, rid, fields):
            collection = [wf['shop']] if group == 'shop' else wf[group]
            old = next((r for r in collection if r['id'] == rid), None)
            if old and old['origin'] != origin:
                raise DataError('cannot_replace_reference_origin')
            if old and group == 'facts' and old['entity_type'] != fields['entity_type']:
                raise DataError('cannot_change_fact_type')
            if old and group == 'policies' and old['topic'] != fields['topic']:
                raise DataError('cannot_change_policy_topic')
            row = (deepcopy(old) if old else record(rid, sid, source_id, origin)) | fields
            row.update(source_ids=current_sources(old,row,source_id), review={'status': 'pending', 'reviewer': None, 'reviewed_at': None})
            if group in {'offers', 'policies', 'shipping'}:
                row['version'] = old['version'] + 1 if old else 1
            if group == 'shop':
                wf['shop'] = row
            elif old is None:
                collection.append(row)
            else:
                collection[collection.index(old)] = row
            touched.append({'group': group, 'id': rid, 'action': 'update' if old else 'create'})

        def val(raw, locator):
            return value(raw, source_id, locator)

        settings = payload['shop']
        if settings is not None:
            save('shop', sid, {'name': settings['name'],
                              'prices_include_tax': val(settings['prices_include_tax'], 'shop.prices_include_tax'),
                              'other_charges_vnd': val(settings['other_charges_vnd'], 'shop.other_charges_vnd')})
            doc['name'] = settings['name']
        for group, entity_type in (('products', 'product'), ('devices', 'device')):
            for item in payload[group]:
                save('facts', item['id'], {'entity_type': entity_type, 'name': item['name'],
                    'attributes': {k: val(v, group + '.' + item['id'] + '.' + k) for k, v in item['attributes'].items()}})
                if group == 'products':
                    existing = [o for o in wf['offers'] if o['product_id'] == item['id']]
                    if len(existing) > 1:
                        raise DataError('multiple_branches_require_offer_specific_editor')
                    oid = existing[0]['id'] if existing else 'offer_' + digest(item['id'])[:32]
                    save('offers', oid, {'product_id': item['id'], 'branch_id': existing[0]['branch_id'] if existing else 'main',
                        'price_vnd': val(item['price_vnd'], 'products.' + item['id'] + '.price_vnd'),
                        'stock': val(item['stock'], 'products.' + item['id'] + '.stock'),
                        'stock_basis': item['stock_basis'], 'active': item['active'], 'observed_at': stamp})
        for item in payload['customers']:
            save('customers', item['id'], {k: item[k] for k in ('name', 'phone', 'email')} |
                 {'can_contact': val(item['can_contact'], 'customers.' + item['id'] + '.can_contact')})
        for item in payload['policies']:
            save('policies', item['id'], {k: item[k] for k in ('topic', 'text', 'effective_from', 'effective_to')})
        for item in payload['shipping']:
            save('shipping', item['id'], {'policy_id': item['policy_id'],
                 'fee_vnd': val(item['fee_vnd'], 'shipping.' + item['id'] + '.fee_vnd')})
        retired=retire_choices(wf,touched)
        removed=prune_sources(wf)
        if len(wf['sources'])>300:
            raise DataError('live_sources_limit_300_requires_case_archival')
        if any(len(row['source_ids'])>16 for _,row in rows(wf)):
            raise DataError('live_record_source_limit_16')
        doc['workflow'] = checked(wf)
        doc['retention_status']={'retired_recommendation_ids':retired,'sources_moved_to_history':len(removed),
                                 'prior_workspace_version':doc['version']}
        doc.update(legacy_projection(doc['workflow']))
        business = doc['business_versions']
        if payload['products'] or payload['devices']:
            business['catalog'] += 1; doc['catalog_version'] += 1
        if settings is not None or payload['policies'] or payload['shipping']:
            business['policy'] += 1
        return touched

    def preview(self, wid, request):
        doc = self.store.get(wid)
        self.scope(doc, request.expected_version)
        payload = request.data.model_dump(mode='json')
        working=deepcopy(doc)
        touched = self.apply(working, payload)
        return {'valid': True, 'writes': 0, 'version': doc['version'], 'changes': touched,
                'data': payload, 'digest': digest({'version': doc['version'], 'data': payload}),
                'review_status': 'pending', 'retention':working['retention_status'],
                'note': 'Every changed record needs explicit review again.'}

    def mutate(self, wid, token, request, operation, change):
        body = request.model_dump(mode='json')
        fingerprint_input = {'operation': operation, 'body': body}
        from app.access_control import REQUEST_ACCESS
        context = REQUEST_ACCESS.get()
        if operation == 'review_shop_data' and context and context['actor']['managed']:
            fingerprint_input['principal_id'] = context['actor']['id']
        fingerprint = digest(fingerprint_input)
        def atomic(doc):
            self.scope(doc)
            receipts = doc.setdefault('data_receipts', [])
            old = next((r for r in receipts if r['key'] == request.idempotency_key), None)
            if old:
                if old['fingerprint'] != fingerprint:
                    raise DataError('idempotency_payload_conflict', 409)
                return deepcopy(old['result']) | {'replayed': True}, False
            self.scope(doc, request.expected_version)
            if len(receipts) >= 1200:
                raise DataError('data_mutation_limit_1200')
            before = digest(doc['workflow'])
            result = change(doc)
            doc['workflow'] = checked(doc['workflow'])
            doc['audit'].append({'kind': operation, 'at': now(), 'actor': 'workspace_user',
                                 'before_digest': before, 'after_digest': digest(doc['workflow'])})
            receipts.append({'key': request.idempotency_key, 'fingerprint': fingerprint, 'result': deepcopy(result)})
            return result | {'replayed': False}, True
        return self.store.atomic_sales(wid, token=token, operation=atomic)

    def commit(self, wid, token, request):
        def change(doc):
            payload = request.data.model_dump(mode='json')
            if request.preview_digest != digest({'version': doc['version'], 'data': payload}):
                raise DataError('preview_changed', 409)
            return {'changes': self.apply(doc, payload), 'workspace_id': wid}
        return self.mutate(wid, token, request, 'edit_shop_data', change)

    def review(self, wid, token, request):
        from app.access_control import REQUEST_ACCESS
        context = REQUEST_ACCESS.get()
        principal = context['actor'] if context and context['actor']['managed'] else None
        def change(doc):
            wf = doc['workflow']
            if wf['shop']['origin'] != 'shop':
                raise DataError('only_shop_data_can_be_owner_reviewed')
            index = {(g, r['id']): r for g, r in rows(wf)}
            if len({(t.group, t.id) for t in request.targets}) != len(request.targets):
                raise DataError('duplicate_review_target')
            reviewed = []
            for target in request.targets:
                row = index.get((target.group, target.id))
                if not row: raise DataError('review_record_not_found', 404)
                if row['origin'] != 'shop': raise DataError('only_shop_data_can_be_owner_reviewed')
                if digest(row) != target.digest: raise DataError('review_data_changed', 409)
                reviewed.append(row)
            stamp = {'status': 'approved', 'reviewer': request.reviewer, 'reviewed_at': now()}
            def approve(obj):
                if isinstance(obj, dict):
                    if 'review' in obj: obj['review'] = deepcopy(stamp)
                    for k, v in obj.items():
                        if k != 'review': approve(v)
                elif isinstance(obj, list):
                    for v in obj: approve(v)
            for row in reviewed: approve(row)
            return {'reviewed': len(reviewed), 'workspace_id': wid, 'reviewer': request.reviewer,
                    'reviewer_principal_id': principal['id'] if principal else None,
                    'reviewed_targets': [{'group':t.group,'id':t.id,'digest':t.digest} for t in request.targets],
                    'review_identity': 'workspace_provisioned_identity' if principal else 'self_declared_workspace_operator'}
        return self.mutate(wid, token, request, 'review_shop_data', change)
