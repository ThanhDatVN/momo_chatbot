"""Test harness: interrupt a disposable turn between append and derive.

Invoked only by freshness_dom.cjs with a runner-owned DB in the OS temp dir.
There is no injection endpoint in the application.
"""
from pathlib import Path
import os
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from app.sales.consultation import ConsultationService
from app.storage.sqlite import SQLiteStore


if __name__ == '__main__':
    path = Path(os.environ['FRESHNESS_TEST_DB']).resolve()
    if not path.is_relative_to(Path(tempfile.gettempdir()).resolve()) or not os.environ.get('PROMOTION_TEST_URL', '').startswith('http://127.0.0.1:'):
        raise RuntimeError('disposable_test_database_required')
    wid, cid, text, role = sys.argv[1:]
    store = SQLiteStore(path)
    ConsultationService(store).append(wid, cid, {'expected_version': store.get(wid)['version'],
        'message_id': 'interrupted_' + uuid.uuid4().hex, 'text': text, 'role': role, 'mode': 'rules'})
    print(store.get(wid)['version'])
