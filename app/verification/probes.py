"""Selected finite probes from BOTH specs. No labels, mutation names, or oracle access."""
from __future__ import annotations

import itertools
import math
import random
from datetime import datetime, timedelta

from app.schemas import MAX_MONEY, MAX_USES, PromotionSpec, Transaction
from app.verification.models import Probe, ProbePlan, content_hash, transaction_data

COMBINATIONS_PER_BASELINE = 24


def _ceil(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def generate_plan(reference: PromotionSpec, candidate: PromotionSpec, *, seed: int,
                  additional_required: list[Transaction] | None = None) -> ProbePlan:
    # Inputs have already passed the existing strict M0 parser.
    specs = (reference, candidate)
    # An amount divisible by this period yields whole VND for BOTH rates. Without
    # it, unknown rounding can hide unrelated eligibility/cap/rate differences.
    exact_step = math.lcm(*(10_000 // math.gcd(s.rate_bps, 10_000)
                            for s in specs if s.reward_kind == "percentage_capped" and s.rate_bps))
    amounts = {0, 1}
    times: set[datetime] = set()
    uses = {0}
    flags = sorted({p.key for spec in specs for p in spec.required_flags})
    funding = sorted({s for spec in specs for s in spec.funding_sources})
    outsider = "probe_other_funding"
    while outsider in funding:
        outsider += "_"
    funding.append(outsider)
    channels = sorted({"app", "web", "qr"})

    def near_amount(value):
        amounts.update(v for v in (value - 1, value, value + 1) if 0 <= v <= MAX_MONEY)

    near_amount(exact_step)

    for spec in specs:
        near_amount(spec.min_amount_vnd)
        effective_min = spec.min_amount_vnd + int(spec.min_comparison == "gt")
        near_amount(min(effective_min, MAX_MONEY))
        near_amount(max(exact_step, _ceil(effective_min, exact_step) * exact_step))
        if spec.reward_kind == "fixed":
            near_amount(spec.fixed_amount_vnd)  # order clamp boundary
        elif spec.rate_bps:
            # Both raw cap crossing and the integer rounding transitions around cap/cap+1.
            for reward in (spec.cap_vnd, spec.cap_vnd + 1):
                near_amount(_ceil(reward * 10_000, spec.rate_bps))
                if spec.rounding == "HALF_UP":
                    near_amount(max(0, _ceil(reward * 10_000 - 5000, spec.rate_bps)))
            step = 10_000 // math.gcd(spec.rate_bps, 10_000)
            near_amount(min(MAX_MONEY, _ceil(effective_min, step) * step))
        for boundary in (spec.start_at, spec.end_at_exclusive):
            times.add(boundary)
            for direction in (-1, 1):
                try:
                    times.add(boundary + timedelta(microseconds=direction))
                except OverflowError:
                    pass
        uses.update(v for v in (spec.max_uses - 1, spec.max_uses, spec.max_uses + 1) if v <= MAX_USES)

    amounts = sorted(amounts)
    times = sorted(times)
    uses = sorted(uses)
    # Each side gets a context satisfying its non-amount conditions. Union flags permits
    # toggling either side's own predicate without silently replacing its meaning.
    baselines = []
    for spec in specs:
        target = spec.min_amount_vnd + int(spec.min_comparison == "gt")
        if spec.reward_kind == "fixed":
            target = max(target, spec.fixed_amount_vnd + 1)
        elif spec.rate_bps:
            target = max(target, _ceil((spec.cap_vnd + 1) * 10_000, spec.rate_bps))
        aligned = _ceil(target, exact_step) * exact_step
        if aligned <= MAX_MONEY:
            target = aligned
        span = spec.end_at_exclusive - spec.start_at
        half_microseconds = ((span.days * 86400 + span.seconds) * 1_000_000 + span.microseconds) // 2
        baselines.append(dict(currency="VND", amount_vnd=min(MAX_MONEY, target),
                              funding_source=spec.funding_sources[0], channel=spec.channel,
                              flags={key: True for key in flags}, uses_before=0,
                              at=spec.start_at + timedelta(microseconds=half_microseconds)))
    overlap_start = max(s.start_at for s in specs)
    overlap_end = min(s.end_at_exclusive for s in specs)
    common_sources = sorted(set(reference.funding_sources) & set(candidate.funding_sources))
    if overlap_start < overlap_end and common_sources and reference.channel == candidate.channel:
        baselines.append(baselines[0] | {
            "amount_vnd": max(b["amount_vnd"] for b in baselines),
            "funding_source": common_sources[0], "at": overlap_start,
        })

    probes: dict[tuple[str, str], Probe] = {}

    def add(raw, family, group="required"):
        tx = Transaction.model_validate(raw)
        digest = content_hash(transaction_data(tx))
        key = (group, digest)
        if key in probes:
            previous = probes[key]
            if family not in previous.families:
                probes[key] = previous.model_copy(update={"families": previous.families + [family]})
        else:
            probes[key] = Probe(id=("r_" if group == "required" else "d_") + digest[:24],
                                group=group, families=[family], transaction=tx)

    rng = random.Random(seed)
    for index, base in enumerate(baselines):
        side = ("reference", "candidate", "overlap")[index]
        add(base, side + ":baseline")
        axes = {
            "amount_vnd": amounts, "at": times, "funding_source": funding,
            "channel": channels, "uses_before": uses,
        }
        for field, values in axes.items():
            for value in values:
                add(base | {field: value}, side + ":" + field)
        for key in flags:
            add(base | {"flags": base["flags"] | {key: False}}, side + ":flag:" + key)
        # Selected two-axis interactions; explicitly not exhaustive pairwise coverage.
        combo_axes = dict(axes)
        if flags:
            combo_axes["flags"] = [base["flags"] | {key: False} for key in flags]
        pairs = list(itertools.combinations(combo_axes, 2))
        for count in range(COMBINATIONS_PER_BASELINE):
            first, second = pairs[count % len(pairs)]
            add(base | {first: rng.choice(combo_axes[first]), second: rng.choice(combo_axes[second])},
                side + ":combination:" + first + "+" + second)
        for first, second in list(itertools.combinations(flags, 2))[:COMBINATIONS_PER_BASELINE]:
            add(base | {"flags": base["flags"] | {first: False, second: False}}, side + ":flag_pair")

    # Group assignment precedes evaluation. Rounding unknown remains in REQUIRED probes.
    for base in baselines[:2]:
        for field in ("currency", "amount_vnd", "funding_source", "channel", "uses_before", "at", "flags"):
            missing = {key: value for key, value in base.items() if key != field}
            add(missing, "missing:" + field, "diagnostic")
            add(base | {field: None}, "null:" + field, "diagnostic")
        add(base | {"currency": "USD"}, "unsupported_currency", "diagnostic")
        for key in flags:
            add(base | {"flags": {k: v for k, v in base["flags"].items() if k != key}},
                "missing_flag:" + key, "diagnostic")
    additional_required = additional_required or []
    for tx in additional_required:
        add(transaction_data(tx), "additional_required")
    # Execute required cases before diagnostic probes, preserving the declared order.
    ordered = sorted(probes.values(), key=lambda p: p.group != "required")
    return ProbePlan(
        seed=seed, probes=ordered, additional_required=additional_required,
        amount_values_vnd=amounts, time_values=[t.isoformat() for t in times],
        funding_values=funding, channel_values=channels, flag_keys=flags,
        uses_before_values=uses, combinations_per_baseline=COMBINATIONS_PER_BASELINE,
        limitations=[
            "Finite selected boundary/interaction probes, not exhaustive Cartesian or pairwise coverage",
            "Threshold, cap, rounding, order clamp, time and usage boundaries come from both specs",
            "Amounts/counters clipped to existing schema bounds; times use one-microsecond neighbors",
            "Missing/null and unsupported-currency probes are predeclared diagnostics; custom required probes remain required",
            "No production customer history, stacking, budget, lifecycle or concurrency is verified",
        ],
    )
