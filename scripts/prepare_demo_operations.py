"""Add fictional data-review/history and five role entries to the dedicated kit."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import secrets
from scripts.demo_kit import RUNTIME, OUTPUT, DB, dump


def main():
    from app.storage.sqlite import SQLiteStore
    from app.sales.shop_data import ShopDataService
    from app.sales.shop_models import NewShop, DataPreview, DataCommit, DataReview
    from app.access_control import AccessService
    from app.access_api import EnableAccess, GrantAccess
    manifest = json.loads((RUNTIME / 'private-cases.json').read_text(encoding='utf-8'))
    if any(r['id'] == 'role_owner' for r in manifest['cases']): return
    store = SQLiteStore(DB); data = ShopDataService(store)
    owner = secrets.token_urlsafe(36)
    made = data.create('fictional_shop_demo', owner, NewShop(name='Cửa hàng hư cấu · nguồn và phân quyền',
        source='Dữ liệu hoàn toàn hư cấu do scripts/prepare_demo_operations.py tạo; không phải cửa hàng hoặc người duyệt thật.'))
    wid = made['workspace_id']
    def save(payload, nonce):
        pre = data.preview(wid, DataPreview(expected_version=store.get(wid)['version'], data=payload))
        return data.commit(wid, owner, DataCommit(expected_version=store.get(wid)['version'], data=payload,
            preview_digest=pre['digest'], idempotency_key=nonce))
    payload = {'source': 'Bảng giá hư cấu · phiên bản 1',
        'shop': {'name': 'Cửa hàng hư cấu · nguồn và phân quyền', 'prices_include_tax': True, 'other_charges_vnd': 0},
        'products': [{'id': 'demo_bag', 'name': 'Túi mẫu · hư cấu', 'attributes': {'category': 'bag', 'color': 'green'},
            'price_vnd': 120000, 'stock': 8, 'stock_basis': 'sellable', 'active': True}],
        'customers': [{'id': 'fictional_customer', 'name': 'Khách hư cấu', 'phone': None, 'email': None, 'can_contact': None}]}
    save(payload, 'fictional_data_v1')
    targets = data.view(wid)['review_targets']
    data.review(wid, owner, DataReview(expected_version=store.get(wid)['version'],
        targets=[{k: t[k] for k in ('group', 'id', 'digest')} for t in targets],
        reviewer='Duyệt giả lập bằng script · không phải người thật', checked_against_source=True, idempotency_key='fictional_review_v1'))
    # Editing a reviewed price makes that record pending again; history retains both versions.
    payload['source'] = 'Bảng giá hư cấu · phiên bản 2; thay đổi giá cần duyệt lại'
    payload['products'][0]['price_vnd'] = 135000
    save(payload, 'fictional_data_v2')
    access = AccessService(store)
    managed_owner = secrets.token_urlsafe(36)
    access.enable(wid, owner, EnableAccess(expected_workspace_version=store.get(wid)['version'], owner_name='Chủ shop · giả lập',
        credential_hash=sha256(managed_owner.encode()).hexdigest(), idempotency_key='enable_demo_roles', acknowledged_legacy_key_disabled=True))
    owner = managed_owner
    base = {'group': 'Dữ liệu và phân quyền', 'fixture': True, 'selection': {}, 'observations': {'human_review': False},
        'description': 'Dữ liệu hư cấu có lịch sử giá 120.000 → 135.000đ. Giá sửa lại đang chờ duyệt; vai trò được kiểm tra ở máy chủ.'}
    for role in ('owner', 'manager', 'reviewer', 'seller', 'viewer'):
        token = owner if role == 'owner' else secrets.token_urlsafe(36)
        if role != 'owner':
            access.grant(wid, owner, GrantAccess(expected_access_version=access.view(wid, owner)['access_version'],
                idempotency_key='grant_demo_' + role, name=role + ' · giả lập', role=role,
                credential_hash=sha256(token.encode()).hexdigest(), expires_at=(datetime.now(timezone.utc) + timedelta(days=14)).isoformat()))
        row = deepcopy(base)
        row.update(id='role_' + role, title='Vai trò · ' + role, page='/sales-access' if role == 'owner' else '/sales-data',
            session={'id': wid, 'token': token, 'name': 'Cửa hàng hư cấu · ' + role})
        row['observations'].update(role=role)
        manifest['cases'].append(row)
    # Replace the previous navigation-only alias with the fully seeded data shop.
    for row in manifest['cases']:
        if row['id'] in ('access_roles', 'data_sources'):
            row.update(session={'id': wid, 'token': owner, 'name': 'Cửa hàng hư cấu · chủ shop'}, selection={},
                description=base['description'], observations={'managed': True, 'human_review': False})
    manifest['case_count'] = len(manifest['cases'])
    manifest['unique_workspaces'] = len({r['session']['id'] for r in manifest['cases']})
    dump(RUNTIME / 'private-cases.json', manifest)
    public = deepcopy(manifest)
    for row in public['cases']:
        row['workspace_id'] = row.pop('session')['id']; row['open_path'] = '/demo/open/' + row['id']
    dump(OUTPUT / 'case-matrix.json', public)
    print(json.dumps({'cases': manifest['case_count'], 'workspaces': manifest['unique_workspaces']}))


if __name__ == '__main__': main()
