"""Read-only seller queue projected from one authorized workspace snapshot."""
from datetime import datetime, timezone
from fastapi import APIRouter, Header, HTTPException
from app.schemas import Token, parse_timestamp
from app.sales.quotes import QuoteService
from app.sales.conversation_state import pending_message_ids
from app.services.projects import ReviewError


def project(data, consultations, quotes, at):
    wf = data['workflow']; rows = []
    customers = {c['id']: c for c in wf['customers']}
    for conv in wf['conversations']:
        cid = conv['id']
        rec = next((r for r in reversed(wf['recommendations']) if r['conversation_id'] == cid), None)
        profile = consultations.latest(wf, cid)
        quote = next((q for q in reversed(wf['quotes']) if q['conversation_id'] == cid), None)
        cases = [c for c in wf['cases'] if c['conversation_id'] == cid and c['status'] != 'resolved']
        case = cases[-1] if cases else None
        tasks = [t for t in wf['tasks'] if t['conversation_id'] == cid and t['status'] == 'confirmed']
        overdue = [t for t in tasks if t['due_at'] and parse_timestamp(t['due_at']) < at]
        stale = False
        if quote and not quotes.consumed(wf, quote):
            ctx = quotes.context(wf, quote)
            current = quotes.make(data, cid, ctx.get('selection') or quotes.selection(quote), ctx, previous=quote)
            stale = quote['status'] == 'stale' or parse_timestamp(quote['expires_at']) <= at or quote['input_fingerprint'] != current['input_fingerprint']
        state, action, reason = 'new', 'analyze', 'Phân tích tin đã ghi để chuẩn bị nhu cầu và lựa chọn.'
        tags = []
        if rec:
            from app.sales.recommendations import data_fingerprint
            if rec['profile_id'] != (profile or {}).get('id') or rec['data_fingerprint'] != data_fingerprint(wf):
                state, reason = 'needs_analysis', 'Dữ liệu đã đổi. Phân tích lại trước khi chọn hàng.'
            elif rec['state'] == 'stopped':
                state, action, reason = 'stopped', 'view', 'Khách yêu cầu dừng. Giữ lịch sử, không chào bán thêm.'
            elif rec.get('question'):
                state, action, reason = 'missing', 'question', rec['question']['text']
                tags.append('missing')
            elif rec['state'] in {'no_match', 'needs_verification'}:
                state, action, reason = rec['state'], 'handoff', 'Cần shop xác minh hoặc trao đổi lại ràng buộc; chưa có lựa chọn bảo đảm phù hợp.'
                tags.append('missing')
            else:
                state, action, reason = 'choices', 'choices', 'Xem đáp ứng và đánh đổi rồi chọn hàng để tính báo giá.'
        if quote and state != 'stopped':
            if quotes.consumed(wf, quote):
                state, action, reason = 'draft', 'handoff', 'Đã có đơn nháp. Chưa giữ hàng hoặc thanh toán; bàn giao nếu cần theo dõi.'
            elif stale:
                state, action, reason = 'quote_stale', 'quote', 'Giá, tồn, nhu cầu hoặc thời hạn đã đổi. Kiểm tra lại và xem trước/sau.'
                tags.append('quote_stale')
            elif quote['status'] == 'ready_for_draft':
                state, action, reason = 'quote_ready', 'quote', 'Xem tổng, điều kiện và xác nhận đã đọc trước khi tạo đơn nháp.'
            else:
                state, action, reason = 'quote_missing', 'quote', 'Báo giá còn thiếu điều kiện. Mở báo giá để xem phần cần bổ sung.'
                tags.append('missing')
        if case:
            state, action, reason = case['status'], 'care', case['next_action']
            if case['status'] == 'waiting_shop': tags.append('waiting_shop')
        if overdue:
            tags.append('overdue'); state, action = 'overdue', 'care'
            reason = 'Việc quá hạn: ' + overdue[0]['title']
        # A pending turn takes precedence over old quote/stop/care actions. Keep
        # overdue/waiting tags so work remains discoverable in the same queue.
        if pending_message_ids(wf, conv):
            state, action = 'needs_analysis', 'analyze'
            reason = 'Có tin khách hoặc xác nhận của nhân viên chưa phân tích. Cập nhật nhu cầu trước khi dùng báo giá.'
            if 'missing' not in tags: tags.append('missing')
        rows.append({'conversation_id': cid, 'customer_id': conv['customer_id'],
            'customer_name': customers[conv['customer_id']]['name'], 'state': state, 'action': action,
            'reason': reason, 'tags': tags, 'owner': case['owner'] if case else None,
            'case_id': case['id'] if case else (overdue[0]['case_id'] if overdue else None),
            'quote_id': quote['id'] if quote else None,
            'at': (case.get('updated_at') if case else None) or conv['messages'][-1]['at'],
            'due_at': min((t['due_at'] for t in tasks), default=None), 'open_tasks': len(tasks)})
    priority = {'overdue': 0, 'quote_stale': 1, 'waiting_shop': 2, 'missing': 3}
    rows.sort(key=lambda r: (min((priority[t] for t in r['tags']), default=4), r['due_at'] or r['at'], r['conversation_id']))
    return {'version': data['version'], 'as_of': at.isoformat(), 'rows': rows,
        'counts': {tag: sum(tag in r['tags'] for r in rows) for tag in priority}}


def router(consultations):
    routes = APIRouter(tags=['Sales seller desk'])
    @routes.get('/api/sales/{wid}/desk')
    def desk(wid: Token, authorization: str | None = Header(default=None)):
        token = authorization[7:] if authorization and authorization.startswith('Bearer ') else ''
        if not consultations.store.authorized(wid, token):
            raise HTTPException(404, detail={'code': 'workspace_not_found'})
        try:
            data = consultations.load(wid)
            at = datetime.now(timezone.utc)
            return project(data, consultations, QuoteService(consultations.store, clock=lambda: at), at)
        except KeyError:
            raise HTTPException(404, detail={'code': 'record_not_found'}) from None
        except ReviewError as exc:
            raise HTTPException(422, detail={'code': exc.code}) from None
    return routes
