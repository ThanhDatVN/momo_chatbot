"""Isolated, fictional demonstration kit. Never opens the normal demo databases."""
import argparse
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import html
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RUNTIME = ROOT / '.runtime/demo-kit-2026-12-01'
OUTPUT = ROOT / 'output/demo-2026-12-01'
DB = RUNTIME / 'demo.sqlite3'
PIN = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def rebased(bundle, now):
    """Copy dates relative to fixture clock, with explicit transformation provenance."""
    from app.sales.scenario_data import AT
    delta = now - datetime.fromisoformat(AT)
    def visit(value):
        if isinstance(value, dict):
            return {k: visit(v) for k, v in value.items()}
        if isinstance(value, list):
            return [visit(v) for v in value]
        if isinstance(value, str) and len(value) >= 19 and value[4:5] == '-' and value[10:11] == 'T':
            try:
                dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
                if dt.tzinfo:
                    return (dt + delta).isoformat()
            except ValueError:
                pass
        return value
    result = visit(deepcopy(bundle))
    result['sources'].append({'id': 'demo_clock_transform', 'origin': 'synthetic',
        'locator': 'scripts/demo_kit.py: copied fictional dates shifted from ' + AT + ' to ' + now.isoformat(),
        'sha256': sha256(json.dumps(bundle, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
        'observed_at': now.isoformat()})
    return result


async def seed():
    from app.storage.sqlite import SQLiteStore
    from app.sales.scenario_data import catalog, scenario_bundle
    from app.sales.importer import commit, preview
    from app.sales.consultation import ConsultationService
    from app.sales.quotes import QuoteService
    from app.sales.care import CareService
    from app.sales.care_models import CaseCreate, CaseAction, ManualTask, GapCreate
    from app.sales.quote_demo import bundle as quote_bundle, INTRO
    from app.sales.care_demo import bundle as care_bundle
    from app.sales.data_adapter import starter_bundle

    if (RUNTIME / 'private-cases.json').exists():
        return json.loads((RUNTIME / 'private-cases.json').read_text(encoding='utf-8'))
    if DB.exists():
        raise RuntimeError('Incomplete kit exists; preserve it and use a new explicitly named runtime directory.')
    RUNTIME.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    store = SQLiteStore(DB)
    consult = ConsultationService(store)
    quotes = QuoteService(store)
    care = CareService(store)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    rows = []

    def imported(id, title, group, bundle, description, page='/sales-consult', scenario=None):
        bundle = rebased(bundle, now)
        token = secrets.token_urlsafe(36)
        created = commit(store, bundle, name='Mẫu · ' + title, import_key='demo_kit_' + id,
            token=token, preview_digest=preview(bundle)['digest'])
        row = {'id': id, 'title': title, 'group': group, 'description': description, 'page': page,
            'session': {'id': created['workspace_id'], 'token': token, 'name': 'Mẫu · ' + title},
            'selection': {}, 'observations': {}, 'fixture': True}
        if scenario:
            row['session']['scenario'] = scenario
        rows.append(row)
        return row

    def version(row):
        return store.get(row['session']['id'])['version']

    def request(row, model, key, **fields):
        return model(expected_version=version(row), idempotency_key='demo_' + key,
            actor='Nhân viên giả lập · không phải người duyệt thật', **fields).model_dump(mode='json')

    def make_care(row, cid, *, lifecycle=False):
        wid, token = row['session']['id'], row['session']['token']
        conv = next(c for c in store.get(wid)['workflow']['conversations'] if c['id'] == cid)
        message = next(m for m in reversed(conv['messages']) if m['role'] == 'customer')
        span = {'message_id': message['id'], 'start': 0, 'end': len(message['text'])}
        staff = [{'message_id': m['id'], 'start': 0, 'end': len(m['text'])} for m in conv['messages'] if m['role'] == 'staff']
        result = care.create(wid, cid, token, request(row, CaseCreate, row['id'] + '_create',
            order_id=conv.get('order_id'), issue_kind='refund' if lifecycle else 'human', issue=message['text'],
            request=span, shop_agreements=staff, unknowns=['Quyền lợi chưa được người phụ trách đối chiếu'],
            next_action='Đối chiếu nguồn đơn và chính sách trước khi phản hồi', handoff_reason='Cần người phụ trách kiểm tra'))
        case_id = result['case']['id']
        actions = [('assign', {'owner': 'Lan · giả lập'}), ('waiting_customer', {'next_action': 'Chờ ảnh hoặc mã đơn'})]
        if lifecycle:
            actions += [('waiting_shop', {'next_action': 'Chờ người phụ trách'}),
                ('resolve', {'work_confirmed': True}), ('reopen', {'next_action': 'Kiểm tra thông tin bổ sung'})]
        for i, (action, fields) in enumerate(actions):
            care.action(wid, cid, case_id, token, request(row, CaseAction, row['id'] + '_action_' + str(i),
                action=action, reason='Thao tác mẫu nội bộ; chưa đổi, hoàn hoặc gửi tin', **fields))
        care.manual_task(wid, cid, case_id, token, request(row, ManualTask, row['id'] + '_task',
            title='Đối chiếu yêu cầu khách với nguồn đơn', owner='Lan · giả lập', due_at=(now - timedelta(hours=2)).isoformat(), evidence=span))
        if lifecycle:
            care.gap(wid, cid, case_id, token, request(row, GapCreate, 'care_gap', entity_type='policy', entity_id='returns_v1',
                field='fault_evidence', question='Cần bằng chứng lỗi nào trước khi xét?', evidence=span,
                dependency='Quyết định quyền lợi', owner='Lan · giả lập'))
        readback = care.get(wid, cid, case_id, token)
        row['case_id'] = case_id
        row['observations'] = {'case_status': readback['case']['status'], 'tasks': len(readback['tasks']),
            'f10_extraction': False, 'benefit_approved': False}

    for item in catalog():
        selected = scenario_bundle(item['id'])
        s = selected['scenario']
        is_care = item['capability'] == 'care_inputs_only'
        row = imported(s['id'], s['title'], s['group'], selected['bundle'], s['description'],
            '/sales-care' if is_care else '/sales-consult', s)
        wid, token, cid = row['session']['id'], row['session']['token'], s['conversation_id']
        row['selection'] = {'cid': cid, 'customer': s['customer_id']}
        row['next_steps'] = s['next_steps']
        if is_care:
            make_care(row, cid)
            continue
        result = await consult.process(wid, cid, expected_version=version(row), mode='rules')
        rec = result['recommendation']
        row['observations'] = {'consultation_state': rec['state'], 'choices': len(rec['choices']), 'model_calls': 0}
        scoped = {o['id'] for o in selected['bundle']['offers'] if o['active']}
        choice = next((c for c in rec['choices'] + rec['rejected'] if set(c['offer_ids']).issubset(scoped)), None)
        if choice:
            qty = result['profile']['slots'].get('quantity', {}).get('value') or 1
            q = quotes.create(wid, cid, token, {'expected_version': version(row), 'recommendation_id': rec['id'],
                'choice_id': choice['id'], 'quantities': {oid: qty for oid in choice['offer_ids']},
                **s['quote_preset'], 'allow_synthetic_fixture': True})['quote']
            row['observations'].update(quote_status=q['status'], payable_vnd=q['payable_vnd'], reasons=q['reasons'])

    row = imported('quote_lifecycle', 'Báo giá đổi giá và đơn nháp', 'Luồng giới thiệu', quote_bundle(),
        'Bản gốc → giá thay đổi → kiểm lại → xác nhận bản mới → một đơn nháp, bấm lại không nhân đôi.')
    wid, token = row['session']['id'], row['session']['token']
    result = await consult.turn(wid, None, {'expected_version': version(row), 'message_id': 'intro_quote',
        'role': 'customer', 'mode': 'rules', 'text': INTRO}, customer_id='customer_demo_1')
    cid = result['conversation']['id']; row['selection'] = {'cid': cid, 'customer': 'customer_demo_1'}
    choice = next(c for c in result['recommendation']['choices'] if 'charger_c20_a' in c['product_ids'])
    q = quotes.create(wid, cid, token, {'expected_version': version(row), 'recommendation_id': result['recommendation']['id'],
        'choice_id': choice['id'], 'quantities': {oid: 1 for oid in choice['offer_ids']}, 'shipping_zone_id': 'zone_a',
        'promotion_id': 'promo_percent', 'context': {'channel': 'web', 'funding_source': 'wallet', 'uses_before': 0}, 'allow_synthetic_fixture': True})['quote']
    original = q
    quotes.demo_event(wid, cid, q['id'], token, {'expected_version': version(row), 'kind': 'price'})
    changed = quotes.confirm(wid, cid, q['id'], token, {'expected_version': version(row), 'quote_version': q['version'],
        'idempotency_key': 'kit_old_quote', 'acknowledged_snapshot_hash': q['snapshot_hash']})
    assert changed['http_status'] == 409
    q = changed['quote']
    body = {'expected_version': version(row), 'quote_version': q['version'], 'idempotency_key': 'kit_reviewed_quote', 'acknowledged_snapshot_hash': q['snapshot_hash']}
    done = quotes.confirm(wid, cid, q['id'], token, body)
    replay = quotes.confirm(wid, cid, q['id'], token, body | {'expected_version': 1})
    assert replay['replayed'] and replay['order'] == done['order']
    row['observations'] = {'before_vnd': original['payable_vnd'], 'after_vnd': q['payable_vnd'],
        'revalidation_http_status': 409, 'replay_same_order': True, 'stock_reserved': done['order']['stock_reserved']}

    row = imported('care_lifecycle', 'Bàn giao, mở lại và việc quá hạn', 'Luồng giới thiệu', care_bundle(),
        'Chỉ câu khách và lời nhân viên được làm bằng chứng; nháp AI không thành cam kết.', '/sales-care')
    row['selection'] = {'cid': 'care_demo', 'customer': 'customer_demo_1'}
    make_care(row, 'care_demo', lifecycle=True)

    texts = {
        'returns': 'Chỉ đổi trong 7 ngày khi hàng chưa sử dụng và còn hóa đơn. Không đổi hàng đã tháo tem; hàng đặt riêng không áp dụng. Phí giao khi đổi do khách chịu.',
        'warranty': 'Bảo hành lỗi kỹ thuật trong 12 tháng khi có thông tin đơn mua. Không bảo hành rơi vỡ, vào nước hoặc tự sửa chữa.',
        'shipping': 'Phí giao tính theo vùng nhận và được xác nhận trong báo giá. Ngày lễ hoặc khu vực ngoài tuyến cần kiểm tra lại.'}
    for case in ('conditional', 'pending', 'expired', 'future', 'oversized', 'multiple', 'warranty', 'shipping'):
        topic = case if case in ('warranty', 'shipping') else 'returns'
        row = imported('policy_' + case, 'Chính sách · ' + case, 'Chính sách và AI', starter_bundle(),
            'Nguồn chính sách hư cấu. Đọc nguyên điều kiện, ngoại lệ và hiệu lực; AI chưa quyết định quyền lợi.')
        wid = row['session']['id']; doc = store.get(wid)
        policy = next(p for p in doc['workflow']['policies'] if p['topic'] == topic)
        policy.update(text=texts[topic], effective_from=(now - timedelta(days=1)).isoformat(), effective_to=(now + timedelta(days=14)).isoformat(),
            review={'status': 'approved', 'reviewer': 'Synthetic fixture, not human review', 'reviewed_at': now.isoformat()})
        if case == 'pending': policy['review'] = {'status': 'pending', 'reviewer': None, 'reviewed_at': None}
        if case == 'expired': policy['effective_to'] = (now - timedelta(hours=1)).isoformat()
        if case == 'future': policy['effective_from'] = (now + timedelta(days=1)).isoformat()
        if case == 'oversized': policy['text'] = (texts[topic] + ' Điều kiện bổ sung phải được đọc đầy đủ; không bỏ ngoại lệ. ' * 80)[:3900]
        if case == 'multiple':
            other = deepcopy(policy); other.update(id='policy_additional_returns', version=2, text='Nguồn thứ hai: đổi trong 3 ngày, chỉ hàng nguyên hộp. Không áp dụng hàng đã dùng.')
            doc['workflow']['policies'].append(other)
        doc['audit'].append({'kind': 'setup_synthetic_demo_policy', 'at': now.isoformat(), 'actor': 'fictional_fixture'})
        store.put(wid, doc, expected_version=doc['version'])
        question = {'returns': 'Mình mua 8 ngày rồi, đã tháo tem và mất hóa đơn. Có đổi trả miễn phí được không?',
            'warranty': 'Mình làm rơi sản phẩm, chính sách bảo hành thế nào?', 'shipping': 'Chính sách giao hàng và phí ship tới vùng A thế nào?'}[topic]
        result = await consult.turn(wid, None, {'expected_version': version(row), 'message_id': 'policy_question', 'role': 'customer', 'text': question, 'mode': 'rules'}, customer_id='customer_demo_1')
        row['selection'] = {'cid': result['conversation']['id'], 'customer': 'customer_demo_1'}
        row['observations'] = {'policy_case': case, 'topic': topic, 'human_review': False, 'ai_generated': False}

    row = imported('ai_natural', 'AI local · tiền bằng chữ và sở thích', 'Luồng giới thiệu', quote_bundle(),
        'Bấm Tạo nháp bằng AI để chạy Qwen3:4b thật; seed dùng rules, không chứa câu trả lời AI viết sẵn.')
    result = await consult.turn(row['session']['id'], None, {'expected_version': version(row), 'message_id': 'natural_need',
        'role': 'customer', 'text': 'Mình cần ốp cho thiết bị mẫu C, ngân sách tối đa hai trăm ngàn mỗi món, ưu tiên dễ bỏ túi.', 'mode': 'rules'}, customer_id='customer_demo_1')
    row['selection'] = {'cid': result['conversation']['id'], 'customer': 'customer_demo_1'}
    row['observations'] = {'ai_generated': False, 'seed_mode': 'rules', 'model': 'qwen3:4b'}

    # A second entry on an existing isolated shop provides direct data/history navigation.
    for id, title, page in [('data_sources', 'Dữ liệu, nguồn và lịch sử phiên bản', '/sales-data'),
                             ('access_roles', 'Thành viên và quyền truy cập', '/sales-access'),
                             ('today_tasks', 'Bàn hôm nay · việc quá hạn', '/sales-consult#today-desk')]:
        base = next(r for r in rows if r['id'] == ('care_lifecycle' if id == 'today_tasks' else 'quote_lifecycle'))
        alias = deepcopy(base); alias.update(id=id, title=title, group='Vận hành', page=page,
            description='Mở cùng cửa hàng giả lập để kiểm tra nguồn, lịch sử hoặc công việc. Chưa kích hoạt phân quyền quản lý.')
        rows.append(alias)
    manifest = {'schema': 'sales-demo-kit-1', 'created_at': now.isoformat(), 'fixture_clock_rebased': True,
        'fictional_only': True, 'human_reviewed': 0, 'seed_model_calls': 0,
        'case_count': len(rows), 'unique_workspaces': len({r['session']['id'] for r in rows}), 'cases': rows}
    dump(RUNTIME / 'private-cases.json', manifest)
    public = deepcopy(manifest)
    for r in public['cases']:
        r['workspace_id'] = r.pop('session')['id']
        r['open_path'] = '/demo/open/' + r['id']
    dump(OUTPUT / 'case-matrix.json', public)
    return manifest


def create_demo_app():
    """Separate entrypoint; no demo capability endpoint is added to the product app."""
    if Path(os.environ.get('PROMOTION_DB', '')).resolve() != DB.resolve():
        raise RuntimeError('Dedicated demo database is required')
    from fastapi import HTTPException, Request
    from fastapi.responses import HTMLResponse
    from fastapi.staticfiles import StaticFiles
    from app.main import create_app
    from app.sales.local_ai import configured_local_backend
    from app.storage.sqlite import SQLiteStore
    manifest = json.loads((RUNTIME / 'private-cases.json').read_text(encoding='utf-8'))
    if manifest.get('fictional_only') is not True:
        raise RuntimeError('Fictional kit manifest required')
    app = create_app(store=SQLiteStore(DB), provider=None, local_ai_backend=configured_local_backend())

    @app.middleware('http')
    async def demo_host(request: Request, call_next):
        if request.url.hostname not in ('127.0.0.1', 'localhost', 'testserver'):
            return HTMLResponse('Local demo only', status_code=403)
        response = await call_next(request)
        if request.url.path.startswith('/demo'):
            response.headers.update({'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY'})
        return response

    @app.get('/demo', response_class=HTMLResponse)
    def demo():
        cards = []
        for r in sorted(manifest['cases'], key=lambda v: (v['group'] != 'Luồng giới thiệu', v['group'])):
            cards.append('<article data-group="' + html.escape(r['group']) + '"><small>' + html.escape(r['group']) + '</small><h2>' + html.escape(r['title']) + '</h2><p>' + html.escape(r['description']) + '</p><a href="/demo/open/' + r['id'] + '">Mở tình huống →</a></article>')
        return '<!doctype html><html lang="vi"><meta charset="utf-8"><title>Momo · Bộ demo đầy đủ</title><style>body{margin:0;background:#f3f6f8;color:#142e38;font:17px/1.6 "Segoe UI",sans-serif}main{max-width:1180px;margin:auto;padding:38px}header{background:#103f48;color:white;padding:32px;border-radius:24px}h1{font-size:38px;margin:0}h2{font-size:20px;margin:6px 0}small{color:#54717a}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px}article{background:white;border:1px solid #d4e1e5;padding:22px;border-radius:18px}a{color:#006f68;font-weight:600}header a{color:#a9f4de}input{font:inherit;width:100%;box-sizing:border-box;padding:14px;border-radius:12px;border:1px solid #adc4cb;margin:22px 0}p{margin:8px 0 18px}.tag{display:inline-block;border:1px solid #6c989a;border-radius:30px;padding:4px 14px;margin:14px 8px 0 0}</style><main><header><h1>Momo · Trợ lý bán hàng có căn cứ</h1><p>Từ nhu cầu khách đến báo giá, đơn nháp và bàn giao chăm sóc.</p><span class="tag">' + str(manifest['case_count']) + ' tình huống mở sẵn</span><span class="tag">Dữ liệu hư cấu · AI local 4B</span><p>Quyền lợi cần người phụ trách kiểm tra. Chưa gửi tin, giữ tồn hay thực hiện thanh toán.</p><a href="/demo/files/HUONG-DAN.md">Hướng dẫn</a> · <a href="/demo/files/KICH-BAN.md">Kịch bản giới thiệu</a></header><input aria-label="Tìm tình huống" placeholder="Tìm: ưu đãi, tương thích, chính sách, chăm sóc…" oninput="document.querySelectorAll(\'article\').forEach(a=>a.hidden=!a.textContent.toLocaleLowerCase(\'vi\').includes(this.value.toLocaleLowerCase(\'vi\')))"><section>' + ''.join(cards) + '</section></main></html>'

    @app.get('/demo/open/{case_id}', response_class=HTMLResponse)
    def open_case(case_id: str):
        current = json.loads((RUNTIME / 'private-cases.json').read_text(encoding='utf-8'))
        row = next((deepcopy(r) for r in current['cases'] if r['id'] == case_id), None)
        if not row: raise HTTPException(404)
        cid = row['selection'].get('cid')
        if cid and row['page'].startswith('/sales-consult'):
            workflow = app.state.consultations.store.get(row['session']['id'])['workflow']
            quotes = [q for q in workflow['quotes'] if q['conversation_id'] == cid]
            if quotes:
                last = quotes[-1]; row['quote_id'] = last['id']
                first = next(q for q in quotes if q['series_id'] == last['series_id'])
                if first['id'] != last['id']:
                    row['quote_review'] = {'qid': last['id'], 'previous_quote': first,
                        'diff': app.state.quotes.diff(first,last), 'review_required': True}
        payload = json.dumps(row, ensure_ascii=True).replace('<', '\\u003c')
        return '<!doctype html><meta charset="utf-8"><title>Mở ca mẫu Momo</title><p>Đang mở dữ liệu giả lập…</p><script>const r=' + payload + ';try{const s=r.session,w=s.id;const all=JSON.parse(localStorage.getItem("sales.workflow.sessions")||"[]");localStorage.setItem("sales.workflow.sessions",JSON.stringify([...all.filter(v=>v.id!==w),s]));localStorage.setItem("sales.workflow.active",JSON.stringify(s));for(const k of ["sales.workflow.context.","sales.consult.selection.","sales.care.selection."])localStorage.setItem(k+w,JSON.stringify(r.selection));if(r.case_id)localStorage.setItem("sales.care."+w+"."+r.selection.cid+".selected",JSON.stringify(r.case_id));if(r.quote_id){const k="sales.quote.current."+w+"."+r.selection.cid;if(!localStorage.getItem(k)){localStorage.setItem(k,JSON.stringify(r.quote_id));if(r.quote_review)localStorage.setItem(k+".review",JSON.stringify(r.quote_review));}}location.replace(r.page);}catch(e){document.body.textContent="Không lưu được phiên demo. Cho phép lưu trữ cục bộ rồi mở lại."}</script>'

    app.mount('/demo/files', StaticFiles(directory=OUTPUT), name='demo-files')
    return app


def start():
    manifest = asyncio.run(seed())
    from scripts.prepare_demo_operations import main as prepare_operations
    prepare_operations()
    manifest = json.loads((RUNTIME / 'private-cases.json').read_text(encoding='utf-8'))
    import httpx
    meta_path = RUNTIME / 'server.json'
    with httpx.Client(trust_env=False, timeout=2) as client:
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            try:
                if client.get(meta['url']).status_code == 200:
                    print(json.dumps(meta | {'reused': True})); return
            except httpx.HTTPError:
                pass
        from urllib.parse import urlparse
        prior = urlparse(meta['origin']).port if meta_path.exists() else 0
        prior = prior if prior and 1024 < prior <= 65535 and prior not in (8000,11434) else 0
        with socket.socket() as sock:
            try: sock.bind(('127.0.0.1', prior))
            except OSError: sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        env = os.environ.copy()
        env.update(PROMOTION_DB=str(DB), PROMOTION_SALES_AI_MODEL='qwen3:4b', PROMOTION_SALES_AI_DIGEST=PIN)
        env.pop('PROMOTION_OLLAMA_MODEL', None)
        with (RUNTIME / 'stdout.log').open('a', encoding='utf-8') as out, (RUNTIME / 'stderr.log').open('a', encoding='utf-8') as err:
            child = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'scripts.demo_kit:create_demo_app', '--factory', '--host', '127.0.0.1', '--port', str(port), '--no-access-log', '--no-proxy-headers'],
                cwd=ROOT, env=env, stdout=out, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        for _ in range(100):
            if child.poll() is not None: raise RuntimeError('Demo server exited; inspect dedicated stderr.log')
            try:
                if client.get(f'http://127.0.0.1:{port}/demo').status_code == 200: break
            except httpx.HTTPError:
                pass
            time.sleep(.1)
        else: raise RuntimeError('Demo server did not become ready')
    meta = {'url': f'http://127.0.0.1:{port}/demo', 'origin': f'http://127.0.0.1:{port}', 'pid': child.pid,
        'database': str(DB.relative_to(ROOT)), 'case_count': manifest['case_count'], 'mode': 'fictional_local_ai_zero_paid_api'}
    dump(meta_path, meta); print(json.dumps(meta))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['start', 'seed'], nargs='?', default='start')
    args = parser.parse_args()
    if args.command == 'seed':
        result = asyncio.run(seed()); print(json.dumps({'case_count': result['case_count'], 'unique_workspaces': result['unique_workspaces']}))
    else: start()
