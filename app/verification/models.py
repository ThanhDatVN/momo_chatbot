"""M2 wire contracts. Monetary totals deliberately have a wider range than one reward."""
from __future__ import annotations

import hashlib
import json
from typing import Annotated, Literal

from pydantic import Field, StrictBool, field_serializer

from app.engine.evaluate import EvaluationResult
from app.schemas import Description, PromotionSpec, StrictModel, Token, Transaction

PROBE_VERSION = "promotion-probes-0.2.0"
REPORT_VERSION = "promotion-verification-0.1"
MAX_CASES = 200
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
RunStatus = Literal["mismatch_found", "no_mismatch_found_in_scope", "inconclusive", "blocked"]
StopReason = Literal["completed", "case_limit", "time_limit", "cancelled", "engine_error", "blocked"]


def content_hash(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def transaction_data(tx: Transaction) -> dict:
    return tx.model_dump(mode="json", exclude_unset=True)


class RunOptions(StrictModel):
    max_cases: Annotated[int, Field(strict=True, ge=1, le=MAX_CASES)] = MAX_CASES
    time_limit_ms: Annotated[int, Field(strict=True, ge=1, le=30_000)] = 2000
    seed: Annotated[int, Field(strict=True, ge=0, le=4_294_967_295)] = 20261126


class SyntheticScope(StrictModel):
    # M3 will supply its own approval service. This is an explicit local sandbox scope only.
    mode: Literal["synthetic_sandbox"] = "synthetic_sandbox"
    reference_hash: Hash
    reference_version: Token = "synthetic-reference-v1"
    candidate_version: Token = "synthetic-candidate-v1"
    limitations: Annotated[list[Description], Field(max_length=32)] = Field(default_factory=list)


class ApprovedScope(StrictModel):
    mode: Literal["approved_scoped"] = "approved_scoped"
    reference_hash: Hash
    reference_version: Token
    candidate_version: Token
    source_hash: Hash
    reference_record_hash: Hash
    reviewer: Description
    limitations: Annotated[list[Description], Field(max_length=32)]


VerificationScope = Annotated[SyntheticScope | ApprovedScope, Field(discriminator="mode")]


class Probe(StrictModel):
    id: Token
    group: Literal["required", "diagnostic"]
    families: list[str]
    transaction: Transaction

    @field_serializer("transaction")
    def serialize_transaction(self, value):
        return transaction_data(value)


class ProbePlan(StrictModel):
    probe_version: str = PROBE_VERSION
    seed: int
    probes: Annotated[list[Probe], Field(max_length=4096)]
    additional_required: Annotated[list[Transaction], Field(max_length=32)]
    amount_values_vnd: list[int]
    time_values: list[str]
    funding_values: list[str]
    channel_values: list[str]
    flag_keys: list[str]
    uses_before_values: list[int]
    combinations_per_baseline: int
    limitations: list[str]

    @field_serializer("additional_required")
    def serialize_additional(self, values):
        return [transaction_data(value) for value in values]

    def digest(self) -> str:
        return content_hash(self.model_dump(mode="json"))


class CaseComparison(StrictModel):
    probe_id: Token
    reference: EvaluationResult | None
    candidate: EvaluationResult | None
    comparable: StrictBool
    eligibility_mismatch: StrictBool
    amount_mismatch: StrictBool
    delta_vnd: int | None
    exclusion_reasons: list[str]
    error_code: str | None


class Coverage(StrictModel):
    planned_required: int = 0
    planned_diagnostics: int = 0
    attempted_required: int = 0
    attempted_diagnostics: int = 0
    comparable_required: int = 0
    comparable_diagnostics: int = 0
    excluded_required: int = 0
    excluded_diagnostics: int = 0
    unexecuted_required: int = 0
    unexecuted_diagnostics: int = 0
    eligibility_mismatches: int = 0
    amount_mismatches: int = 0
    diagnostic_eligibility_mismatches: int = 0
    diagnostic_amount_mismatches: int = 0
    over_vnd: int = 0
    under_vnd: int = 0
    required_over_vnd: int = 0
    required_under_vnd: int = 0
    diagnostic_over_vnd: int = 0
    diagnostic_under_vnd: int = 0


class VerificationReport(StrictModel):
    report_version: Literal["promotion-verification-0.1"] = REPORT_VERSION
    status: RunStatus
    stop_reason: StopReason
    engine_version: str
    probe_version: str = PROBE_VERSION
    schema_version: str
    options: RunOptions
    scope: VerificationScope | None
    reference: PromotionSpec | None
    candidate: PromotionSpec | None
    reference_hash: Hash | None
    candidate_hash: Hash | None
    plan: ProbePlan | None
    plan_hash: Hash | None
    cases: Annotated[list[CaseComparison], Field(max_length=MAX_CASES)]
    witness_ids: list[str]
    coverage: Coverage
    errors: list[str]
    elapsed_ms: int
    limitations: list[str]


class ReplayResult(StrictModel):
    matched: StrictBool
    checked_cases: int
    checked_witnesses: int
    errors: list[str]
