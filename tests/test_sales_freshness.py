"""A durable but unprocessed customer turn must never authorize an old quote."""
from copy import deepcopy
import asyncio
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
from app.main import create_app
from app.schemas import parse_timestamp
from app.storage.sqlite import SQLiteStore
from app.extraction.models import ExtractionError
from app.sales.quotes import QuoteService
from tests.quote_fixtures import cases, setup_case


class ConversationFreshnessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.store = SQLiteStore(Path(temp.name) / 'freshness.sqlite3')
        self.wid, self.cid, self.token, self.body = setup_case(self.store, cases()[0])
        self.app = create_app(store=self.store, provider=None)
        self.client = TestClient(self.app); self.addCleanup(self.client.close)
        self.app.state.quotes.clock = lambda: parse_timestamp(cases()[0]['at'])
        self.headers = {'Authorization': 'Bearer ' + self.token}
        self.base = f'/api/sales/{self.wid}/consult/{self.cid}'

    def append_only(self, text='Mình đổi ngân sách tối đa 100k cả ship.', role='customer', **extra):
        # Deliberate interruption after the durable write, before derive/model output.
        request = {'expected_version': self.store.get(self.wid)['version'],
                   'message_id': 'pending_' + str(self.store.get(self.wid)['version']),
                   'text': text, 'role': role, 'mode': 'rules'} | extra
        self.app.state.consultations.append(self.wid, self.cid, request)
        return request

    def create_quote(self):
        r = self.client.post(self.base + '/quotes', headers=self.headers, json=self.body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()['quote']

    def confirm(self, q, key='freshness_confirm'):
        return self.client.post(self.base + '/quotes/' + q['id'] + '/confirm', headers=self.headers,
            json={'expected_version': self.store.get(self.wid)['version'], 'quote_version': q['version'],
                  'acknowledged_snapshot_hash': q['snapshot_hash'], 'idempotency_key': key})

    def test_pending_customer_turn_blocks_confirmation_before_model_finishes(self):
        q = self.create_quote(); self.append_only()
        response = self.confirm(q)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()['detail']['code'], 'conversation_analysis_required')
        self.assertFalse(any(o['kind'] == 'quote_draft' for o in self.store.get(self.wid)['workflow']['orders']))

    def test_pending_turn_marks_consultation_quote_and_queue_and_blocks_new_quote(self):
        q = self.create_quote(); self.append_only('Dừng tư vấn giúp mình.')
        detail = self.client.get(self.base, headers=self.headers).json()
        self.assertTrue(detail['analysis_pending']); self.assertTrue(detail['recommendation']['stale'])
        current = self.client.get(self.base + '/quotes/' + q['id'], headers=self.headers).json()['quote']
        self.assertEqual(current['status'], 'stale')
        self.assertIn('conversation_analysis_required', current['reasons'])
        row = next(r for r in self.client.get(f'/api/sales/{self.wid}/desk', headers=self.headers).json()['rows']
                   if r['conversation_id'] == self.cid)
        self.assertEqual((row['state'], row['action']), ('needs_analysis', 'analyze'))
        body = self.body | {'expected_version': self.store.get(self.wid)['version']}
        response = self.client.post(self.base + '/quotes', headers=self.headers, json=body)
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()['detail']['code'], 'conversation_analysis_required')

    def analyze(self):
        response = self.client.post(self.base + '/analyze', headers=self.headers,
            json={'expected_version': self.store.get(self.wid)['version'], 'mode': 'rules'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()['analysis_pending'])
        return response.json()

    def test_recovery_applies_lower_budget_then_revalidation_blocks_draft(self):
        q = self.create_quote(); self.append_only()
        detail = self.analyze()
        self.assertEqual(detail['profile']['slots']['budget_vnd']['value'], 100000)
        response = self.confirm(q)
        self.assertEqual(response.status_code, 409, response.text[:300])
        fresh = response.json()['quote']
        self.assertEqual(fresh['status'], 'blocked'); self.assertIn('hard_budget_exceeded', fresh['reasons'])
        self.assertEqual(self.confirm(fresh).status_code, 422)

    def test_noop_analysis_cursor_clears_pending_without_invalidating_business_quote(self):
        q = self.create_quote(); self.append_only('Cảm ơn shop.')
        before = deepcopy(self.store.get(self.wid)['workflow']['profiles'][-1])
        detail = self.analyze()
        self.assertEqual(detail['profile'], before)
        current = self.client.get(self.base + '/quotes/' + q['id'], headers=self.headers).json()['quote']
        self.assertEqual(current, q)
        self.assertEqual(self.confirm(q).status_code, 200)

    def test_replay_of_committed_order_precedes_new_pending_input_and_survives_restart(self):
        q = self.create_quote(); first = self.confirm(q)
        self.assertEqual(first.status_code, 200)
        self.append_only()
        restarted = QuoteService(SQLiteStore(self.store.path))
        replay = restarted.confirm(self.wid, self.cid, q['id'], self.token,
            {'expected_version': 1, 'quote_version': q['version'], 'idempotency_key': 'freshness_confirm',
             'acknowledged_snapshot_hash': q['snapshot_hash']})
        self.assertTrue(replay['replayed']); self.assertEqual(replay['order'], first.json()['order'])

    def test_pending_gate_is_read_only_atomic_and_cannot_be_bypassed_by_revise_or_revalidate(self):
        q = self.create_quote(); self.append_only()
        before = self.store.get(self.wid)
        body = {'expected_version': before['version'], 'idempotency_key': 'pending_attempt'}
        for suffix, extra in [('revalidate', {}), ('revise', {k: self.body[k] for k in
            ('quantities', 'promotion_id', 'shipping_zone_id', 'context', 'allow_synthetic_fixture')})]:
            response = self.client.post(self.base + '/quotes/' + q['id'] + '/' + suffix,
                headers=self.headers, json=body | extra)
            self.assertEqual(response.status_code, 409, response.text)
            self.assertEqual(response.json()['detail']['code'], 'conversation_analysis_required')
        self.client.get(self.base, headers=self.headers)
        self.client.get(self.base + '/quotes/' + q['id'], headers=self.headers)
        self.client.get(f'/api/sales/{self.wid}/desk', headers=self.headers)
        self.assertEqual(self.store.get(self.wid), before)

    def test_assistant_draft_is_not_customer_input_and_other_case_does_not_block_quote(self):
        q = self.create_quote(); self.append_only('Khách muốn dừng và ngân sách là 0.', role='assistant_draft')
        detail = self.client.get(self.base, headers=self.headers).json()
        self.assertFalse(detail['analysis_pending']); self.assertFalse(detail['recommendation']['stale'])
        other = self.store.get(self.wid)['workflow']['conversations'][0]['id']
        self.app.state.consultations.append(self.wid, other, {'expected_version': self.store.get(self.wid)['version'],
            'message_id': 'other_case_pending', 'role': 'customer', 'text': 'Dừng tư vấn.', 'mode': 'rules'})
        self.assertEqual(self.confirm(q).status_code, 200)

    def test_staff_correction_pending_uses_append_order_even_with_backdated_customer_time(self):
        q = self.create_quote()
        request = {'expected_version': self.store.get(self.wid)['version'], 'message_id': 'pending_correction',
            'field': 'budget_vnd', 'value': 0, 'status': 'known', 'constraint': 'hard', 'note': 'Khách sửa ngân sách.'}
        self.app.state.consultations.append(self.wid, self.cid, request, correction=True)
        self.assertEqual(self.confirm(q).status_code, 409)
        self.analyze()
        self.append_only('Dừng tư vấn.', at='2000-01-01T00:00:00+07:00')
        self.assertEqual(self.confirm(q).json()['detail']['code'], 'conversation_analysis_required')

    def test_inflight_model_and_quota_failure_keep_quote_blocked_until_rules_recovery(self):
        q = self.create_quote(); self.append_only('Dừng tư vấn giúp mình.')
        service = self.app.state.consultations
        async def scenario():
            entered, release = asyncio.Event(), asyncio.Event()
            async def delayed_proposal(*args):
                entered.set(); await release.wait()
                raise ExtractionError('global_api_budget_exhausted')
            service.proposals.propose = delayed_proposal
            task = asyncio.create_task(service.process(self.wid, self.cid, mode='ai'))
            await entered.wait()
            try:
                response = await asyncio.to_thread(self.confirm, q)
                self.assertEqual(response.status_code, 409, response.text[:300])
                self.assertEqual(response.json()['detail']['code'], 'conversation_analysis_required')
            finally:
                release.set()
            result = await task
            self.assertFalse(result['analysis_pending'])
            self.assertEqual(result['recommendation']['mode'], 'fallback')
            self.assertEqual(result['recommendation']['state'], 'stopped')
        asyncio.run(scenario())
        self.assertFalse(any(o['kind'] == 'quote_draft' for o in self.store.get(self.wid)['workflow']['orders']))

    def test_unprocessed_turn_survives_reopened_store_and_stale_client_version(self):
        q = self.create_quote(); self.append_only()
        before = self.store.get(self.wid)
        with TestClient(create_app(store=SQLiteStore(self.store.path), provider=None)) as client:
            result = client.post(self.base + '/quotes/' + q['id'] + '/confirm', headers=self.headers,
                json={'expected_version': 1, 'quote_version': q['version'], 'idempotency_key': 'restart_pending',
                      'acknowledged_snapshot_hash': q['snapshot_hash']})
            self.assertEqual(result.status_code, 409)
            self.assertEqual(result.json()['detail']['code'], 'conversation_analysis_required')
            self.assertTrue(client.get(self.base, headers=self.headers).json()['analysis_pending'])
        self.assertEqual(self.store.get(self.wid), before)


if __name__ == '__main__':
    unittest.main()
