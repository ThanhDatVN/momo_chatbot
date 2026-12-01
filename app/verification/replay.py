"""Replay serialized cases and check versions, domain, traces, witnesses and totals."""
from __future__ import annotations

from pydantic import ValidationError

from app.engine import ENGINE_VERSION, evaluate
from app.schemas import SCHEMA_VERSION
from app.verification.models import PROBE_VERSION, ReplayResult, VerificationReport
from app.verification.probes import generate_plan
from app.verification.probes_v01 import generate_plan as generate_plan_v01
from app.verification.runner import compare_case, summarize


def replay_report(raw: VerificationReport | dict) -> ReplayResult:
    errors = []
    checked = witnesses = 0

    def finish():
        return ReplayResult(matched=not errors, checked_cases=checked, checked_witnesses=witnesses, errors=errors)

    try:
        report = VerificationReport.model_validate(raw.model_dump(mode="json") if isinstance(raw, VerificationReport) else raw)
    except ValidationError:
        errors.append("invalid_report_schema")
        return finish()
    if report.status == "blocked" or report.plan is None or report.reference is None or report.candidate is None:
        errors.append("no_executable_run_to_replay")
        return finish()
    if report.engine_version != ENGINE_VERSION or report.schema_version != SCHEMA_VERSION or report.probe_version not in {PROBE_VERSION, "promotion-probes-0.1.0"}:
        errors.append("version_mismatch")
    if report.reference.content_hash() != report.reference_hash or report.candidate.content_hash() != report.candidate_hash:
        errors.append("spec_hash_mismatch")
    if report.scope is None or report.scope.reference_hash != report.reference_hash:
        errors.append("scope_hash_mismatch")
    if report.plan.probe_version != report.probe_version or report.plan.seed != report.options.seed:
        errors.append("plan_version_or_seed_mismatch")
    if report.plan.digest() != report.plan_hash:
        errors.append("plan_hash_mismatch")
    try:
        generator = generate_plan_v01 if report.probe_version == "promotion-probes-0.1.0" else generate_plan
        expected_plan = generator(report.reference, report.candidate, seed=report.options.seed,
                                      additional_required=report.plan.additional_required)
    except Exception as exc:
        errors.append("replay_plan_error:" + type(exc).__name__)
        return finish()
    if expected_plan != report.plan:
        # Compare serialization too: fields_set (missing versus null) affects trace semantics.
        errors.append("regenerated_plan_mismatch")
    elif expected_plan.model_dump(mode="json") != report.plan.model_dump(mode="json"):
        errors.append("regenerated_plan_serialization_mismatch")
    expected_ids = [p.id for p in report.plan.probes[:len(report.cases)]]
    if [c.probe_id for c in report.cases] != expected_ids or len(report.cases) > report.options.max_cases:
        errors.append("case_order_or_limit_mismatch")
    if errors:
        return finish()
    probes = {p.id: p for p in report.plan.probes}
    for saved in report.cases:
        if saved.error_code:
            errors.append("nonreplayable_execution_error:" + saved.probe_id)
            continue
        tx = probes[saved.probe_id].transaction
        try:
            actual = compare_case(saved.probe_id, evaluate(report.reference, tx), evaluate(report.candidate, tx))
        except Exception as exc:
            errors.append("replay_engine_error:" + type(exc).__name__)
            continue
        checked += 1
        if actual != saved:
            errors.append("case_result_mismatch:" + saved.probe_id)
        if actual.eligibility_mismatch or actual.amount_mismatch:
            witnesses += 1
    status, ids, coverage = summarize(report.plan, report.cases, report.stop_reason)
    if (status, ids, coverage) != (report.status, report.witness_ids, report.coverage):
        errors.append("summary_mismatch")
    if report.stop_reason == "completed" and len(report.cases) != len(report.plan.probes):
        errors.append("incomplete_run_claimed_completed")
    if report.stop_reason == "case_limit" and (len(report.cases) != report.options.max_cases or
                                               len(report.cases) == len(report.plan.probes)):
        errors.append("invalid_case_limit_stop")
    return finish()
