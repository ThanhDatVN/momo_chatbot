from typing import Protocol

from app.schemas import ExtractionDraft, SourceDocument
from app.extraction.models import ExtractionReceipt


class ExtractionProvider(Protocol):
    async def extract(self, source: SourceDocument) -> ExtractionDraft: ...


class MeasuredExtractionProvider(ExtractionProvider, Protocol):
    async def extract_with_receipt(self, source: SourceDocument) -> ExtractionReceipt: ...
