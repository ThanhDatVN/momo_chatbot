"""Local acceptance server ONLY; fault doubles are never deploy runtime providers."""
import asyncio
import os

from app.extraction.models import ExtractionError
from app.extraction.service import ExtractionService
from app.main import create_app
from app.storage.sqlite import SQLiteStore
from tests.extraction_fakes import ScriptedBackend


class SlowFixtureBackend(ScriptedBackend):
    async def complete(self,*args,**kwargs):
        await asyncio.sleep(1)
        return await super().complete(*args,**kwargs)


store = SQLiteStore(os.environ["PROMOTION_DB"])
mode = os.getenv("PROMOTION_OPS_FIXTURE","disabled")
provider = None
if mode == "timeout":
    provider = ExtractionService(SlowFixtureBackend(),store,timeout_s=.01,retries=1)
elif mode == "quota":
    if store.budget()["charged_or_reserved_microusd"] == 0:
        store.reserve(provider="test_double",model="quota_fixture_not_billed",model_result=False,
                      prompt_hash="operations_fixture",maximum_microusd=5_000_000)
    provider = ExtractionService(ScriptedBackend(paid=True),store)
app = create_app(store=store,provider=provider)
