"""Strict, bounded wire contracts; incomplete drafts are never execution specs."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, JsonValue,
    StrictBool, StringConstraints, field_validator, model_validator,
)

SCHEMA_VERSION = "promotion-app-0.1"
MAX_MONEY = 1_000_000_000_000
MAX_USES = 1_000_000
Money = Annotated[int, Field(strict=True, ge=0, le=MAX_MONEY)]
Counter = Annotated[int, Field(strict=True, ge=0, le=MAX_USES)]
Token = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=64,
                                        pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")]
Description = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=1000)]


def parse_timestamp(value):
    if isinstance(value, str):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)", value):
            raise ValueError("timestamp must be ISO date-time with seconds and explicit timezone")
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must have an explicit timezone")
    return value.astimezone(timezone.utc)


Timestamp = Annotated[AwareDatetime, BeforeValidator(parse_timestamp)]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, validate_default=True)


class Predicate(StrictModel):
    key: Token
    description: Description
    scope: Description


class PromotionSpec(StrictModel):
    schema_version: Literal["promotion-app-0.1"]
    currency: Literal["VND"]
    reward_kind: Literal["fixed", "percentage_capped"]
    # These keys are required, including explicit null for inapplicable fields.
    fixed_amount_vnd: Money | None
    rate_bps: Annotated[int, Field(strict=True, ge=0, le=10_000)] | None
    cap_vnd: Money | None
    rounding: Literal["HALF_UP", "FLOOR"] | None
    calculation_basis: Literal["transaction_amount"]
    reward_application: Literal["discount"]
    reward_never_exceeds_order: StrictBool
    min_amount_vnd: Money
    min_comparison: Literal["gte", "gt"]
    channel: Literal["app", "web", "qr"]
    funding_sources: Annotated[list[Token], Field(min_length=1, max_length=16)]
    required_flags: Annotated[list[Predicate], Field(max_length=16)]
    max_uses: Annotated[int, Field(strict=True, ge=1, le=MAX_USES)]
    start_at: Timestamp
    end_at_exclusive: Timestamp

    @field_validator("funding_sources")
    @classmethod
    def normalize_sources(cls, value):
        return sorted(set(value))

    @field_validator("required_flags")
    @classmethod
    def normalize_flags(cls, value):
        if len({p.key for p in value}) != len(value):
            raise ValueError("duplicate predicate key")
        return sorted(value, key=lambda p: p.key)

    @model_validator(mode="after")
    def executable_contract(self):
        if not self.reward_never_exceeds_order:
            raise ValueError("this version only supports discount clamped to order")
        if self.start_at >= self.end_at_exclusive:
            raise ValueError("window must satisfy start < end")
        if self.reward_kind == "fixed":
            if self.fixed_amount_vnd is None or any(
                x is not None for x in (self.rate_bps, self.cap_vnd, self.rounding)
            ):
                raise ValueError("fixed requires amount; rate/cap/rounding must be null (not applicable)")
        elif self.fixed_amount_vnd is not None or self.rate_bps is None or self.cap_vnd is None:
            raise ValueError("percentage requires rate and cap; fixed amount must be null")
        return self

    def content_hash(self) -> str:
        # Revalidate even constructed/copied instances before hashing.
        spec = PromotionSpec.model_validate(self.model_dump(mode="python"))
        canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True,
                               ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class Transaction(StrictModel):
    # Missing and explicit null are both unknown, but fields_set retains the distinction.
    currency: Annotated[str, StringConstraints(strict=True, pattern=r"^[A-Z]{3}$")] | None = None
    amount_vnd: Money | None = None
    funding_source: Token | None = None
    channel: Token | None = None
    flags: Annotated[dict[Token, StrictBool | None], Field(max_length=32)] | None = None
    uses_before: Counter | None = None
    at: Timestamp | None = None


class Evidence(StrictModel):
    source_id: Token
    start: Annotated[int, Field(strict=True, ge=0, le=20_000)]
    end: Annotated[int, Field(strict=True, ge=0, le=20_000)]
    quote: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=20_000)]

    @model_validator(mode="after")
    def valid_offsets(self):
        if self.start >= self.end:
            raise ValueError("evidence start must precede end")
        return self


class FieldReview(StrictModel):
    path: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=200)]
    value: JsonValue
    semantic_status: Literal["stated", "not_stated", "ambiguous", "external_dependency", "not_applicable"]
    evidence: Annotated[list[Evidence], Field(max_length=8)]
    reviewer_decision: Literal["pending", "confirmed", "needs_clarification"]
    assumption: Description | None


class SourceDocument(StrictModel):
    id: Token
    text: Annotated[str, StringConstraints(strict=True, min_length=1, max_length=20_000)]
    origin: Literal["synthetic", "public", "user_supplied"]
    url: Annotated[str, StringConstraints(strict=True, max_length=2048)] | None
    received_at: Timestamp

    def content_hash(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


class ExtractionDraft(StrictModel):
    schema_version: Literal["promotion-app-0.1"]
    source_id: Token
    model_version: Token
    prompt_version: Token
    fields: Annotated[list[FieldReview], Field(max_length=64)]
    unresolved: Annotated[list[Description], Field(max_length=64)]
    unsupported: Annotated[list[Description], Field(max_length=32)]
