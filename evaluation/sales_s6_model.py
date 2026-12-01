"""Operator-gated Sales model integration using the canonical project ledger."""
import json,os,sqlite3
from pathlib import Path
from datetime import datetime,timezone
from app.extraction.providers import configured_backend
from app.extraction.models import ExtractionError
from app.storage.sqlite import SQLiteStore


class EvaluationLedger:
    def __init__(self,store,*,evaluation_ceiling=1500000,demo_reserve=2000000):
        self.store=store
        spent=store.budget()['charged_or_reserved_microusd']
        self.ceiling=min(spent+evaluation_ceiling,5000000-demo_reserve)
    def reserve(self,**kwargs):
        kwargs['budget_microusd']=min(kwargs.get('budget_microusd',5000000),self.ceiling)
        return self.store.reserve(**kwargs)
    def settle(self,*args,**kwargs):return self.store.settle(*args,**kwargs)
    def budget(self):return self.store.budget()


def configured(attestation_path=None):
    """No key values, no paid request and no ledger migration on the probe path."""
    try:backend=configured_backend()
    except (ExtractionError,ValueError) as exc:return {'status':'NOT_RUN','reason':getattr(exc,'code','provider_config_invalid')},None,None
    if attestation_path is None:return {'status':'NOT_RUN','reason':'current_model_price_attestation_required'},None,None
    note=json.loads(Path(attestation_path).read_text(encoding='utf-8'))
    fp=backend.fingerprint()
    valid=(note.get('status')=='VERIFIED_BY_OPERATOR' and note.get('model_snapshot')==backend.model and
        note.get('provider')==backend.provider and str(note.get('input_usd_per_million'))==fp['input_rate'] and
        str(note.get('output_usd_per_million'))==fp['output_rate'] and note.get('operator') and
        all(str(note.get(k,'')).startswith('https://') for k in ('model_source_url','price_source_url')))
    try:valid=valid and 0<=(datetime.now(timezone.utc)-datetime.fromisoformat(note['checked_at'])).total_seconds()<86400
    except (ValueError,KeyError,TypeError):valid=False
    ledger=Path(os.environ.get('PROMOTION_LEDGER_DB','')).resolve() if os.environ.get('PROMOTION_LEDGER_DB') else None
    if not valid or ledger is None or not ledger.is_file() or str(ledger)!=str(Path(note.get('canonical_ledger_db') or '').resolve()):
        return {'status':'NOT_RUN','reason':'attestation_or_existing_canonical_ledger_invalid'},None,None
    # A new/demo DB is not accepted as a way to reopen an already-used budget.
    store=SQLiteStore(ledger);budget=store.budget()
    if budget['charged_or_reserved_microusd']>=3000000:return {'status':'NOT_RUN','reason':'demo_reserve_protected','budget':budget},None,None
    return {'status':'CONFIGURED_NOT_YET_CALLED','model':fp,'budget':budget},backend,EvaluationLedger(store)
