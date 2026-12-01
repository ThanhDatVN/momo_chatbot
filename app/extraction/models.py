"""Model output has no reviewer, assumptions, or approval authority."""
from typing import Annotated, Literal

from pydantic import Field, JsonValue

from app.schemas import Description, Evidence, ExtractionDraft, StrictModel

PROMPT_VERSION = "promotion-extract-0.1.0"


class ProposedField(StrictModel):
    path: str
    value: JsonValue
    semantic_status: Literal["stated", "not_stated", "ambiguous", "external_dependency", "not_applicable"]
    evidence: Annotated[list[Evidence], Field(max_length=8)]


class Proposal(StrictModel):
    fields: Annotated[list[ProposedField], Field(max_length=64)]
    unresolved: Annotated[list[Description], Field(max_length=64)]
    unsupported: Annotated[list[Description], Field(max_length=32)]


class CallRecord(StrictModel):
    id: str
    provider: str
    model: str
    model_result: bool
    prompt_hash: str
    status: str
    latency_ms: int
    input_tokens: int | None
    output_tokens: int | None
    charge_microusd: int
    usage_known: bool


class ExtractionReceipt(StrictModel):
    draft: ExtractionDraft
    provider: str
    model: str
    model_result: bool
    source_hash: str
    cache_hit: bool
    latency_ms: int
    calls: list[CallRecord]
    pricing: dict[str, str] = Field(default_factory=dict)


class ExtractionError(Exception):
    def __init__(self, code: str, *, retryable=False, calls=None):
        self.code, self.retryable, self.calls = code, retryable, calls or []
        super().__init__(code)
