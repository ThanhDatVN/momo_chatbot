"""Research facts stay partial. This function cannot produce an executable spec."""
from app.schemas import ExtractionDraft, FieldReview, SCHEMA_VERSION

# Deliberately no mapping of date-only, audience, channel, or service-use semantics.
_FACT_PATHS = {
    "minimum_order_vnd": "min_amount_vnd", "reward_vnd": "fixed_amount_vnd",
    "rate_bps": "rate_bps", "cap_vnd": "cap_vnd", "uses_per_participant": "max_uses",
}


def draft_from_public_seed(seed: dict) -> ExtractionDraft:
    fields = []
    for key, value in seed["facts"].items():
        fields.append(FieldReview(
            path=_FACT_PATHS.get(key, "research_facts." + key), value=value,
            semantic_status="not_stated" if value is None else "stated", evidence=[],
            reviewer_decision="pending", assumption=None,
        ))
    return ExtractionDraft(
        schema_version=SCHEMA_VERSION, source_id=seed["source_id"],
        model_version="none-public-seed-import", prompt_version="none",
        fields=fields, unresolved=list(seed["unresolved"]) + [
            "Imported research facts have no verified source offsets; human field review required",
            "No executable policy, approval, calculation basis, clamp or missing defaults inferred",
        ], unsupported=[],
    )
