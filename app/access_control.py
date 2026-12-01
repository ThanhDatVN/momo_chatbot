"""Workspace-provisioned identities. Bearers are hashed; access history is append-only."""
from contextvars import ContextVar
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import hashlib
import hmac
import json
import re
import uuid

from app.schemas import parse_timestamp
from app.sales.workflow import digest

PERMISSIONS = {
    'owner': {'read', 'sell', 'data_edit', 'data_review', 'export', 'access_admin', 'migrate'},
    'manager': {'read', 'sell', 'data_edit', 'export'},
    'reviewer': {'read', 'data_review'},
    'seller': {'read', 'sell'},
    'viewer': {'read'},
}
REQUEST_ACCESS = ContextVar('sales_request_access', default=None)


def utcnow():
    return datetime.now(timezone.utc)


class AccessError(Exception):
    def __init__(self, code, status=422):
        self.code, self.status = code, status
        super().__init__(code)


def access_document(db, wid):
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sales_access'").fetchone()
    if not exists: return None
    row = db.execute('SELECT document FROM sales_access WHERE workspace_id=?', (wid,)).fetchone()
    return json.loads(row[0]) if row else None


def identity(db, wid, secret):
    if not isinstance(secret, str) or not secret or len(secret) > 200: return None
    hashed = hashlib.sha256(secret.encode()).hexdigest()
    doc = access_document(db, wid)
    if doc is None:
        row = db.execute('SELECT token_hash FROM access_tokens WHERE project_id=?', (wid,)).fetchone()
        return {'id': None, 'credential_id': None, 'name': None, 'role': 'owner', 'managed': False} if row and hmac.compare_digest(row[0], hashed) else None
    if doc['recovery_locked']: return None
    credential = next((c for c in doc['credentials'] if hmac.compare_digest(c['token_hash'], hashed)), None)
    if not credential or credential['revoked_at'] or (credential['expires_at'] and parse_timestamp(credential['expires_at']) <= utcnow()): return None
    person = next((p for p in doc['principals'] if p['id'] == credential['principal_id']), None)
    if person is None: return None
    return {**person, 'credential_id': credential['id'], 'managed': True}


def permission(method, suffix):
    if suffix.startswith('/access'):
        return 'read' if method == 'GET' and suffix == '/access/me' else 'access_admin'
    if method in {'GET', 'HEAD'}:
        return 'export' if suffix.rstrip('/') == '/export' else 'read'
    if suffix in {'/data/preview', '/data/commit'} or re.fullmatch(r'/(products|customers|policies)(/[^/]+)?', suffix): return 'data_edit'
    if suffix == '/data/review' or re.fullmatch(r'/care/[^/]+/gaps/[^/]+/actions', suffix): return 'data_review'
    if suffix == '/workflow/migrate': return 'migrate'
    if re.fullmatch(r'/ai/assist/[^/]+',suffix):return 'sell'
    if re.fullmatch(r'/consult/[^/]+/quotes/[^/]+/demo-event', suffix): return 'data_edit'
    if re.fullmatch(r'/consult(?:/[^/]+/(?:messages|analyze|corrections|compare-quotes|quotes(?:/[^/]+/(?:revalidate|confirm|context|revise))?))?', suffix): return 'sell'
    if re.fullmatch(r'/care/[^/]+/(?:cases(?:/[^/]+/(?:actions|gaps|tasks))?|orders/[^/]+/events|tasks/[^/]+/actions)', suffix): return 'sell'
    if re.fullmatch(r'/(assist|orders|drafts|followups)(/[^/]+)?', suffix): return 'sell'
    return 'access_admin'


def commit_identity(db, wid):
    context = REQUEST_ACCESS.get()
    if access_document(db, wid) is None: return None
    if not context or context['wid'] != wid:
        raise AccessError('managed_write_requires_request_identity', 403)
    actor = identity(db, wid, context['secret'])
    if actor is None: raise AccessError('workspace_not_found', 404)
    if context['permission'] not in PERMISSIONS[actor['role']]: raise AccessError('permission_denied', 403)
    return actor


def attribute_audit(document, start, actor):
    if actor and actor['managed']:
        for event in document.get('audit', [])[start:]:
            event.update(actor=actor['name'], principal_id=actor['id'], credential_id=actor['credential_id'],
                         role=actor['role'], authorization='workspace_provisioned_identity')


def validate_access(doc, wid, version):
    """Used before persistence and by offline verification. No private fields in errors."""
    def require(condition):
        if not condition: raise ValueError('invalid_sales_access_state')
    try:
        require(doc['workspace_id'] == wid and type(doc['version']) is int and doc['version'] == version and type(doc['recovery_locked']) is bool)
        people = {p['id']: p for p in doc['principals']}
        credentials = {c['id']: c for c in doc['credentials']}
        require(len(people) == len(doc['principals']) <= 100)
        require(len(credentials) == len(doc['credentials']) <= 500)
        require(len({c['token_hash'] for c in credentials.values()}) == len(credentials))
        for p in people.values():
            require(p['role'] in PERMISSIONS and isinstance(p['name'], str) and 0 < len(p['name']) <= 120)
            parse_timestamp(p['created_at'])
        active_owner = False
        for c in credentials.values():
            require(c['principal_id'] in people and re.fullmatch('[a-f0-9]{64}', c['token_hash']))
            parse_timestamp(c['created_at'])
            if c['expires_at']: parse_timestamp(c['expires_at'])
            if c['revoked_at']: parse_timestamp(c['revoked_at'])
            if people[c['principal_id']]['role'] == 'owner' and not c['revoked_at'] and not c['expires_at']: active_owner = True
        require(doc['recovery_locked'] or active_owner)
        require(len(doc['receipts']) <= 1200 and len({r['key'] for r in doc['receipts']}) == len(doc['receipts']))
        require(all(re.fullmatch('[a-f0-9]{64}', r['fingerprint']) for r in doc['receipts']))
        require(isinstance(doc['audit'], list) and all(e['actor_id'] is None or e['actor_id'] in people for e in doc['audit']))
    except (AssertionError, KeyError, TypeError, ValueError):
        raise ValueError('invalid_sales_access_state') from None


class AccessService:
    def __init__(self, store):
        self.store = store
        with store.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS sales_access(workspace_id TEXT PRIMARY KEY,version INTEGER NOT NULL,document TEXT NOT NULL)')

    def resolve(self, wid, secret):
        with self.store.connect() as db: return identity(db, wid, secret)

    def me(self, wid, secret):
        with self.store.connect() as db:
            actor = identity(db, wid, secret)
            if actor is None: raise AccessError('workspace_not_found', 404)
            doc = access_document(db, wid)
        return {'managed': actor['managed'], 'principal': {k: actor[k] for k in ('id', 'name', 'role')},
                'credential_id': actor['credential_id'], 'permissions': sorted(PERMISSIONS[actor['role']]),
                'access_version': doc['version'] if doc else 0,
                'identity_basis': 'provisioned_by_workspace_owner' if doc else 'shared_legacy_bearer'}

    def view(self, wid, secret):
        me = self.me(wid, secret)
        if 'access_admin' not in me['permissions']: raise AccessError('permission_denied', 403)
        with self.store.connect() as db: doc = access_document(db, wid)
        if doc is None: return {'managed': False, 'access_version': 0, 'principals': [], 'credentials': [], 'audit': []}
        return {'managed': True, 'access_version': doc['version'], 'principals': doc['principals'],
                'credentials': [{k: v for k, v in c.items() if k != 'token_hash'} for c in doc['credentials']],
                'audit': doc['audit'], 'recovery_locked': doc['recovery_locked']}

    def persist(self, db, doc, old=None):
        if old:
            if doc['audit'][:len(old['audit'])] != old['audit']: raise AccessError('immutable_access_audit', 409)
            if doc['principals'][:len(old['principals'])] != old['principals'] or doc['receipts'][:len(old['receipts'])] != old['receipts']:
                raise AccessError('immutable_access_history', 409)
            if len(doc['credentials']) < len(old['credentials']): raise AccessError('immutable_access_history', 409)
            for before, after in zip(old['credentials'],doc['credentials']):
                fields=('id','principal_id','token_hash','created_at','expires_at')
                if any(before[k]!=after[k] for k in fields) or (before['revoked_at'] and before['revoked_at']!=after['revoked_at']):
                    raise AccessError('immutable_access_history', 409)
        doc['version'] = old['version'] + 1 if old else 1
        validate_access(doc, doc['workspace_id'], doc['version'])
        from app.revision_history import record_revision
        record_revision(db,'access',doc['workspace_id'],old,doc)
        db.execute('INSERT INTO sales_access VALUES(?,?,?) ON CONFLICT(workspace_id) DO UPDATE SET version=excluded.version,document=excluded.document',
                   (doc['workspace_id'], doc['version'], json.dumps(doc, ensure_ascii=False, allow_nan=False)))

    def audit(self, doc, actor, action, target=None):
        doc['audit'].append({'at': utcnow().isoformat(), 'actor_id': actor['id'] if actor else None,
                             'action': action, 'target_id': target})

    def credential(self, doc, principal, hashed, expires=None):
        if any(hmac.compare_digest(c['token_hash'], hashed) for c in doc['credentials']): raise AccessError('credential_hash_already_used', 409)
        with self.store.connect() as db:
            root = db.execute('SELECT token_hash FROM access_tokens WHERE project_id=?', (doc['workspace_id'],)).fetchone()
        if root and hmac.compare_digest(root[0], hashed): raise AccessError('new_credential_must_differ_from_legacy', 409)
        row = {'id': 'key_'+uuid.uuid4().hex, 'principal_id': principal['id'], 'token_hash': hashed,
               'created_at': utcnow().isoformat(), 'expires_at': expires, 'revoked_at': None}
        doc['credentials'].append(row)
        return row

    def enable(self, wid, secret, request):
        body = request.model_dump(mode='json'); fingerprint = digest({'operation': 'enable', 'body': body})
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            root = db.execute('SELECT token_hash FROM access_tokens WHERE project_id=?', (wid,)).fetchone()
            if not root or not hmac.compare_digest(root[0], hashlib.sha256(secret.encode()).hexdigest()): raise AccessError('workspace_not_found', 404)
            old = access_document(db, wid)
            if old:
                receipt = next((r for r in old['receipts'] if r['key'] == request.idempotency_key), None)
                if receipt and receipt['fingerprint'] == fingerprint:
                    return deepcopy(receipt['result']) | {'replayed': True}
                raise AccessError('workspace_access_already_enabled', 409)
            row = db.execute('SELECT document,version FROM projects WHERE id=?', (wid,)).fetchone()
            if not row or json.loads(row[0]).get('kind') != 'sales': raise AccessError('workspace_not_found', 404)
            if 'workflow' not in json.loads(row[0]): raise AccessError('workflow_required_before_access', 409)
            if row[1] != request.expected_workspace_version: raise AccessError('stale_workspace_version', 409)
            doc = {'workspace_id': wid, 'version': 0, 'recovery_locked': False, 'principals': [], 'credentials': [], 'receipts': [], 'audit': []}
            person = {'id': 'person_'+uuid.uuid4().hex, 'name': request.owner_name, 'role': 'owner', 'created_at': utcnow().isoformat()}
            doc['principals'].append(person)
            key = self.credential(doc, person, request.credential_hash)
            result = {'enabled': True, 'access_version': 1, 'principal': person, 'credential_id': key['id']}
            doc['receipts'].append({'key': request.idempotency_key, 'fingerprint': fingerprint, 'result': result})
            self.audit(doc, person, 'enable_workspace_access', key['id']); self.persist(db, doc)
            return result | {'replayed': False}

    def mutate(self, wid, secret, request, operation, change):
        body = request.model_dump(mode='json')
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            actor = identity(db, wid, secret)
            if actor is None: raise AccessError('workspace_not_found', 404)
            if not actor['managed'] or actor['role'] != 'owner': raise AccessError('owner_access_required', 403)
            old = access_document(db, wid); doc = deepcopy(old)
            fingerprint = digest({'operation': operation, 'body': body, 'principal_id': actor['id']})
            receipt = next((r for r in doc['receipts'] if r['key'] == request.idempotency_key), None)
            if receipt:
                if receipt['fingerprint'] != fingerprint: raise AccessError('idempotency_payload_conflict', 409)
                return deepcopy(receipt['result']) | {'replayed': True}
            if doc['version'] != request.expected_access_version: raise AccessError('stale_access_version', 409)
            if len(doc['receipts']) >= 1200: raise AccessError('access_mutation_limit_1200')
            result = change(doc, actor)
            result['access_version'] = old['version'] + 1
            doc['receipts'].append({'key': request.idempotency_key, 'fingerprint': fingerprint, 'result': deepcopy(result)})
            self.audit(doc, actor, operation, result.get('credential_id')); self.persist(db, doc, old)
            return result | {'replayed': False}

    def grant(self, wid, secret, request):
        def change(doc, actor):
            if len(doc['principals']) >= 100 or len(doc['credentials']) >= 500: raise AccessError('access_record_limit')
            expiry = parse_timestamp(request.expires_at)
            if not utcnow() < expiry <= utcnow() + timedelta(days=90): raise AccessError('credential_expiry_must_be_within_90_days')
            person = {'id': 'person_'+uuid.uuid4().hex, 'name': request.name, 'role': request.role, 'created_at': utcnow().isoformat()}
            doc['principals'].append(person); key = self.credential(doc, person, request.credential_hash, expiry.isoformat())
            return {'principal': person, 'credential_id': key['id']}
        return self.mutate(wid, secret, request, 'grant_workspace_access', change)

    def revoke(self, wid, secret, request):
        def change(doc, actor):
            key = next((c for c in doc['credentials'] if c['id'] == request.credential_id), None)
            if not key: raise AccessError('credential_not_found', 404)
            person = next(p for p in doc['principals'] if p['id'] == key['principal_id'])
            if person['role'] == 'owner' and not key['revoked_at']: raise AccessError('rotate_last_owner_credential_instead', 409)
            if not key['revoked_at']: key['revoked_at'] = utcnow().isoformat()
            return {'credential_id': key['id'], 'revoked': True}
        return self.mutate(wid, secret, request, 'revoke_workspace_access', change)

    def rotate(self, wid, secret, request):
        def change(doc, actor):
            key = next((c for c in doc['credentials'] if c['id'] == request.credential_id), None)
            if not key or key['revoked_at']: raise AccessError('active_credential_required', 409)
            if len(doc['credentials']) >= 500: raise AccessError('access_record_limit')
            if key['expires_at'] and parse_timestamp(key['expires_at']) <= utcnow(): raise AccessError('active_credential_required', 409)
            person = next(p for p in doc['principals'] if p['id'] == key['principal_id'])
            replacement = self.credential(doc, person, request.credential_hash, key['expires_at'])
            key['revoked_at'] = utcnow().isoformat()
            return {'credential_id': replacement['id'], 'replaced_credential_id': key['id'], 'principal': person}
        return self.mutate(wid, secret, request, 'rotate_workspace_credential', change)
