"""Deterministic, side-effect-free sandbox evaluator. No LLM or dataset imports."""
from __future__ import annotations

from typing import Literal

from pydantic import JsonValue, model_validator

from app.schemas import Money, PromotionSpec, StrictModel, Transaction

ENGINE_VERSION = "promotion-engine-0.1.0"


class ConditionTrace(StrictModel):
    field_path: str
    transaction_path: str | None
    expected: JsonValue
    observed: JsonValue
    observed_state: Literal["present", "missing", "null"]
    result: Literal["true", "false", "unknown"]
    reason_code: str


class EvaluationResult(StrictModel):
    decision: Literal["eligible", "ineligible", "indeterminate", "unsupported"]
    reward_vnd: Money | None
    condition_trace: list[ConditionTrace]
    unresolved: list[str]
    engine_version: str

    @model_validator(mode="after")
    def consistent_reward(self):
        if self.decision == "eligible" and self.reward_vnd is None:
            raise ValueError("eligible requires a known reward")
        if self.decision == "ineligible" and self.reward_vnd != 0:
            raise ValueError("ineligible requires zero reward")
        if self.decision in {"indeterminate", "unsupported"} and self.reward_vnd is not None:
            raise ValueError("unknown/unsupported reward must be null")
        return self


def evaluate(spec: PromotionSpec | dict, transaction: Transaction | dict) -> EvaluationResult:
    # Revalidate typed callers too, including instances made with model_copy/construct.
    spec = PromotionSpec.model_validate(spec.model_dump() if isinstance(spec, PromotionSpec) else spec)
    tx = Transaction.model_validate(
        transaction.model_dump(exclude_unset=True) if isinstance(transaction, Transaction) else transaction
    )
    trace: list[ConditionTrace] = []
    unresolved: list[str] = []
    rejected = False

    def record(path, tx_path, expected, observed, state, passed, reason):
        trace.append(ConditionTrace(
            field_path=path, transaction_path=tx_path, expected=expected, observed=observed,
            observed_state=state, result="unknown" if passed is None else ("true" if passed else "false"),
            reason_code=reason,
        ))

    def check(path, tx_field, expected, predicate, reason):
        nonlocal rejected
        value = getattr(tx, tx_field)
        state = "missing" if tx_field not in tx.model_fields_set else ("null" if value is None else "present")
        if value is None:
            passed = None
            unresolved.append("transaction." + tx_field)
            reason = "input_" + state
        else:
            passed = predicate(value)
            rejected |= not passed
        observed = value.isoformat() if tx_field == "at" and value is not None else value
        record(path, tx_field, expected, observed, state, passed, reason)

    check("currency", "currency", "VND", lambda value: value == "VND",
          "currency_supported" if tx.currency in (None, "VND") else "currency_unsupported")
    check("min_amount_vnd", "amount_vnd", {"value": spec.min_amount_vnd, "comparison": spec.min_comparison},
          lambda value: value >= spec.min_amount_vnd if spec.min_comparison == "gte" else value > spec.min_amount_vnd,
          "minimum_amount_comparison")
    check("channel", "channel", spec.channel, lambda value: value == spec.channel, "channel_match")
    check("funding_sources", "funding_source", spec.funding_sources,
          lambda value: value in spec.funding_sources, "funding_membership")
    for flag in spec.required_flags:
        value = None if tx.flags is None else tx.flags.get(flag.key)
        if "flags" not in tx.model_fields_set or (tx.flags is not None and flag.key not in tx.flags):
            state = "missing"
        else:
            state = "null" if value is None else "present"
        if value is None:
            unresolved.append("transaction.flags." + flag.key)
        elif value is False:
            rejected = True
        record("required_flags." + flag.key, "flags." + flag.key, True, value, state, value,
               "required_flag_true" if value is not None else "input_" + state)
    check("max_uses", "uses_before", {"less_than": spec.max_uses},
          lambda value: value < spec.max_uses, "usage_before_transaction")
    check("start_at", "at", {"inclusive": spec.start_at.isoformat()},
          lambda value: value >= spec.start_at, "window_start_inclusive")
    check("end_at_exclusive", "at", {"exclusive": spec.end_at_exclusive.isoformat()},
          lambda value: value < spec.end_at_exclusive, "window_end_exclusive")

    def finish(decision, reward):
        return EvaluationResult(decision=decision, reward_vnd=reward, condition_trace=trace,
                                unresolved=sorted(set(unresolved)), engine_version=ENGINE_VERSION)

    # Unsupported currency has precedence even if another condition rejects the tx.
    if tx.currency is not None and tx.currency != "VND":
        return finish("unsupported", None)
    if rejected:
        return finish("ineligible", 0)
    if unresolved:
        return finish("indeterminate", None)

    amount = tx.amount_vnd
    if spec.reward_kind == "fixed":
        reward = spec.fixed_amount_vnd
        record("fixed_amount_vnd", None, reward, reward, "present", True, "fixed_reward")
    else:
        numerator = amount * spec.rate_bps
        whole, remainder = divmod(numerator, 10_000)
        record("rate_bps", "amount_vnd", {"basis": spec.calculation_basis, "rate_bps": spec.rate_bps},
               {"amount_vnd": amount, "numerator": numerator, "denominator": 10_000,
                "whole_vnd": whole, "remainder": remainder}, "present", True, "integer_percentage")
        if remainder and spec.rounding is None:
            unresolved.append("spec.rounding")
            record("rounding", None, "HALF_UP or FLOOR must be confirmed for fractional reward",
                   None, "null", None, "rounding_required_before_cap")
            return finish("indeterminate", None)
        reward = whole + int(spec.rounding == "HALF_UP" and remainder >= 5_000)
        record("rounding", None, spec.rounding, reward, "present", True,
               "exact_integer_no_rounding_needed" if not remainder else "round_" + spec.rounding.lower())
        before_cap = reward
        reward = min(reward, spec.cap_vnd)
        record("cap_vnd", None, spec.cap_vnd, {"before_vnd": before_cap, "after_vnd": reward},
               "present", True, "cap_after_rounding")
    before_clamp = reward
    reward = min(reward, amount)
    record("reward_never_exceeds_order", "amount_vnd", {"discount_clamp": True, "amount_vnd": amount},
           {"before_vnd": before_clamp, "after_vnd": reward}, "present", True, "discount_clamp_to_order")
    return finish("eligible", reward)
