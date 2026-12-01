"""Self-contained export consistency + replay; no project access tokens included."""
from app.schemas import PromotionSpec, SourceDocument
from app.services.projects import reference_hash
from app.extraction.models import ExtractionError
from app.extraction.validation import validate_draft
from app.schemas import ExtractionDraft, SCHEMA_VERSION
from app.verification import replay_report
from app.verification.models import content_hash


def replay_bundle(bundle):
    errors = []
    try:
        if bundle["bundle_version"] != "promotion-bundle-0.1":
            raise ValueError("bundle_version_mismatch")
        saved_hash = bundle["bundle_hash"]
        if content_hash({k: v for k, v in bundle.items() if k != "bundle_hash"}) != saved_hash:
            errors.append("bundle_hash_mismatch")
        source = SourceDocument.model_validate(bundle["source"])
        reference, candidate = bundle["reference"], bundle["candidate"]
        if source.content_hash() != reference["source_hash"] or source.id != reference["source_id"]:
            errors.append("source_reference_mismatch")
        if reference_hash(reference) != reference["content_hash"]:
            errors.append("reference_record_hash_mismatch")
        spec = PromotionSpec.model_validate(reference["spec"])
        candidate_spec = PromotionSpec.model_validate(candidate["spec"])
        if reference["spec_hash"] != spec.content_hash() or candidate["spec_hash"] != candidate_spec.content_hash():
            errors.append("version_spec_hash_mismatch")
        validate_draft(ExtractionDraft(schema_version=SCHEMA_VERSION, source_id=source.id,
            model_version="bundle-review-snapshot", prompt_version="none", fields=reference["field_reviews"],
            unresolved=reference["unresolved_notes"], unsupported=[]), source)
        report = bundle["run"]["report"]
        scope = report["scope"]
        if (report["reference_hash"] != spec.content_hash() or report["candidate_hash"] != candidate_spec.content_hash() or
            scope["reference_record_hash"] != reference["content_hash"] or scope["source_hash"] != source.content_hash() or
            scope["reference_version"] != reference["id"] or scope["candidate_version"] != candidate["id"]):
            errors.append("run_versions_mismatch")
        replay = replay_report(report).model_dump()
        errors.extend(replay["errors"])
        return {"matched": not errors and replay["matched"], "checked_cases": replay["checked_cases"],
                "checked_witnesses": replay["checked_witnesses"], "errors": errors}
    except (KeyError, ValueError, TypeError, ExtractionError):
        return {"matched": False, "checked_cases": 0, "checked_witnesses": 0, "errors": errors + ["invalid_bundle"]}
