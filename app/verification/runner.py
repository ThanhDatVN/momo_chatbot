"""Bounded comparison using the shared M1 engine, with honest partial-run status."""
from __future__ import annotations

import time
from collections.abc import Callable

from pydantic import TypeAdapter, ValidationError

from app.engine import ENGINE_VERSION, evaluate
from app.schemas import SCHEMA_VERSION, PromotionSpec, Transaction
from app.verification.models import (
    ApprovedScope, CaseComparison, Coverage, ProbePlan, RunOptions, SyntheticScope, VerificationReport, VerificationScope,
)
from app.verification.probes import generate_plan

LIMITATIONS = [
    "Synthetic sandbox scope only; no human business approval is created by this run",
    "No-mismatch means only no mismatch found in the declared finite probe plan, never universal equivalence or production safety",
    "Over/under totals cover all comparable scenarios, with required/diagnostic subtotals reported separately",
    "Scenario totals are not projected MoMo losses or savings",
    "Time limit is cooperative: checked after bounded planning and before/after each engine pair; not a process-kill deadline",
]


def compare_case(probe_id, reference, candidate, *, error_code=None) -> CaseComparison:
    reasons = []
    for name, result in (("reference", reference), ("candidate", candidate)):
        if result is None:
            reasons.append(name + "_execution_error")
        elif result.decision not in {"eligible", "ineligible"}:
            reasons.append(name + "_" + result.decision)
    comparable = not reasons
    return CaseComparison(
        probe_id=probe_id, reference=reference, candidate=candidate, comparable=comparable,
        eligibility_mismatch=comparable and reference.decision != candidate.decision,
        amount_mismatch=comparable and reference.reward_vnd != candidate.reward_vnd,
        delta_vnd=candidate.reward_vnd - reference.reward_vnd if comparable else None,
        exclusion_reasons=reasons, error_code=error_code,
    )


def summarize(plan: ProbePlan, cases: list[CaseComparison], stop_reason):
    groups = {probe.id: probe.group for probe in plan.probes}
    counts = Coverage().model_dump()
    counts["planned_required"] = sum(group == "required" for group in groups.values())
    counts["planned_diagnostics"] = len(groups) - counts["planned_required"]
    witnesses = []
    for case in cases:
        required = groups[case.probe_id] == "required"
        group = "required" if required else "diagnostics"
        counts["attempted_" + group] += 1
        counts[("comparable_" if case.comparable else "excluded_") + group] += 1
        if case.eligibility_mismatch or case.amount_mismatch:
            witnesses.append(case.probe_id)
        if case.comparable:
            counts["over_vnd"] += max(case.delta_vnd, 0)
            counts["under_vnd"] += max(-case.delta_vnd, 0)
            counts["eligibility_mismatches"] += int(case.eligibility_mismatch)
            counts["amount_mismatches"] += int(case.amount_mismatch)
            prefix = "required_" if required else "diagnostic_"
            counts[prefix + "over_vnd"] += max(case.delta_vnd, 0)
            counts[prefix + "under_vnd"] += max(-case.delta_vnd, 0)
            if not required:
                counts["diagnostic_eligibility_mismatches"] += int(case.eligibility_mismatch)
                counts["diagnostic_amount_mismatches"] += int(case.amount_mismatch)
    for group in ("required", "diagnostics"):
        counts["unexecuted_" + group] = counts["planned_" + group] - counts["attempted_" + group]
    coverage = Coverage.model_validate(counts)
    if witnesses:
        status = "mismatch_found"
    elif stop_reason != "completed" or coverage.unexecuted_required or coverage.excluded_required:
        status = "inconclusive"
    else:
        status = "no_mismatch_found_in_scope"
    return status, witnesses, coverage


def verify(reference: PromotionSpec | dict, candidate: PromotionSpec | dict, *,
           scope: SyntheticScope | ApprovedScope | dict | None = None,
           options: RunOptions | dict | None = None,
           additional_required: list[Transaction | dict] | None = None,
           should_stop: Callable[[], bool] | None = None) -> VerificationReport:
    started = time.monotonic_ns()
    options = RunOptions.model_validate(options.model_dump() if isinstance(options, RunOptions)
                                        else {} if options is None else options)
    valid_reference = valid_candidate = valid_scope = None
    plan = None
    cases = []
    errors = []

    def finish(status, stop_reason, witnesses=None, coverage=None):
        return VerificationReport(
            status=status, stop_reason=stop_reason, engine_version=ENGINE_VERSION, schema_version=SCHEMA_VERSION,
            options=options, scope=valid_scope, reference=valid_reference, candidate=valid_candidate,
            reference_hash=valid_reference.content_hash() if valid_reference else None,
            candidate_hash=valid_candidate.content_hash() if valid_candidate else None,
            plan=plan, plan_hash=plan.digest() if plan else None, cases=cases,
            witness_ids=witnesses or [], coverage=coverage or Coverage(), errors=errors,
            elapsed_ms=max(0, (time.monotonic_ns() - started) // 1_000_000),
            limitations=([line for line in LIMITATIONS if not isinstance(valid_scope, ApprovedScope) or not line.startswith("Synthetic sandbox")]
                         + (valid_scope.limitations if valid_scope else [])),
        )

    for name, raw in (("reference", reference), ("candidate", candidate)):
        try:
            spec = PromotionSpec.model_validate(raw.model_dump() if isinstance(raw, PromotionSpec) else raw)
            if name == "reference":
                valid_reference = spec
            else:
                valid_candidate = spec
        except ValidationError as exc:
            errors.extend(name + ":" + ".".join(map(str, e["loc"])) + ":" + e["type"] for e in exc.errors())
    if errors:
        return finish("blocked", "blocked")
    if scope is None:
        errors.append("reference_not_approved_or_explicitly_scoped_as_synthetic")
        return finish("blocked", "blocked")
    try:
        valid_scope = TypeAdapter(VerificationScope).validate_python(
            scope.model_dump() if isinstance(scope, (SyntheticScope, ApprovedScope)) else scope)
    except ValidationError:
        errors.append("invalid_synthetic_scope")
        return finish("blocked", "blocked")
    if valid_scope.reference_hash != valid_reference.content_hash():
        errors.append("stale_reference_scope_hash")
        return finish("blocked", "blocked")
    try:
        if additional_required is not None and (not isinstance(additional_required, list) or len(additional_required) > 32):
            raise ValueError("additional_required must be a list of at most 32 transactions")
        extra = [Transaction.model_validate(tx.model_dump(exclude_unset=True) if isinstance(tx, Transaction) else tx)
                 for tx in (additional_required or [])]
    except (ValueError, ValidationError):
        errors.append("invalid_additional_required_transactions")
        return finish("blocked", "blocked")

    try:
        plan = generate_plan(valid_reference, valid_candidate, seed=options.seed, additional_required=extra)
    except Exception as exc:
        errors.append("probe_generation_error:" + type(exc).__name__)
        return finish("inconclusive", "engine_error")
    deadline = started + options.time_limit_ms * 1_000_000
    stop_reason = "completed"
    for probe in plan.probes:
        if should_stop is not None and should_stop():
            stop_reason = "cancelled"
            break
        if time.monotonic_ns() >= deadline:
            stop_reason = "time_limit"
            break
        if len(cases) >= options.max_cases:
            stop_reason = "case_limit"
            break
        left = right = None
        try:
            left = evaluate(valid_reference, probe.transaction)
            right = evaluate(valid_candidate, probe.transaction)
        except Exception as exc:
            # Preserve a partial run without returning provider/input secrets in errors.
            code = "engine_error:" + type(exc).__name__
            errors.append(code)
            cases.append(compare_case(probe.id, left, right, error_code=code))
            stop_reason = "engine_error"
            break
        cases.append(compare_case(probe.id, left, right))
        if time.monotonic_ns() >= deadline:
            stop_reason = "time_limit"
            break
    status, witnesses, coverage = summarize(plan, cases, stop_reason)
    return finish(status, stop_reason, witnesses, coverage)
