"""Structural field/locator scoring. Semantic citation support needs independent review."""
from collections import Counter, defaultdict

from pydantic import TypeAdapter, ValidationError

from app.schemas import ExtractionDraft, PromotionSpec
from app.extraction.validation import FIELD_PATHS
from app.verification.models import content_hash
from evaluation.common import ratio


def normalized_value(path, value):
    if value is None:
        return None
    adapter = TypeAdapter(PromotionSpec.model_fields[path].rebuild_annotation())
    parsed = adapter.validate_python(value)
    result = adapter.dump_python(parsed, mode="json")
    if path == "funding_sources":
        return sorted(set(result))
    if path == "required_flags":
        # Exact prose equality is not a semantic test. Scope/description support is reviewed separately.
        return sorted(item["key"] for item in result)
    return result


def predicted_scope(draft):
    if draft.unsupported:
        return "unsupported"
    values = {"schema_version": "promotion-app-0.1", **{f.path: f.value for f in draft.fields}}
    try:
        PromotionSpec.model_validate(values)
        if any(f.semantic_status == "external_dependency" or
               (f.semantic_status in {"not_stated", "ambiguous"} and f.path != "rounding") for f in draft.fields):
            return "indeterminate"
        return "supported"
    except ValidationError:
        return "indeterminate"


def score_extractions(observations, targets):
    counts = Counter(); by_field = defaultdict(Counter); failures = []; seen = set()
    for row in observations:
        if row.get("model_result") is not True:
            counts["excluded_non_model_records"] += 1
            continue
        document_id = row.get("document_id")
        if document_id not in targets or document_id in seen:
            failures.append({"document_id":document_id,"issue":"unknown_or_duplicate_document"})
            continue
        seen.add(document_id)
        target = targets[document_id]
        counts["attempted_documents"] += 1
        draft = None
        try:
            draft = ExtractionDraft.model_validate(row["draft"])
            counts["parsed_documents"] += 1
        except (KeyError, ValidationError):
            counts["failed_documents"] += 1
        actual_scope = predicted_scope(draft) if draft else "error"
        counts["scope_total"] += 1
        counts["scope_correct"] += actual_scope == target["scope"]
        if actual_scope != target["scope"]:
            failures.append({"document_id": row["document_id"], "issue": "scope", "actual": actual_scope, "target": target["scope"]})
        fields = {f.path: f for f in draft.fields} if draft else {}
        if draft and (draft.source_id != document_id or len(fields) != len(draft.fields)):
            counts["invalid_draft_identity_or_duplicates"] += 1
            failures.append({"document_id":document_id,"issue":"draft_identity_or_duplicate_fields"})
            fields = {}
        for f in fields.values():
            if f.semantic_status == "stated":
                counts["stated_fields"] += 1
                counts["stated_fields_with_citation"] += bool(f.evidence)
            for evidence in f.evidence:
                counts["citations"] += 1
                valid = (evidence.source_id == row["document_id"] and evidence.end <= len(target["text"]) and
                         target["text"][evidence.start:evidence.end] == evidence.quote)
                counts["citation_locators_correct"] += valid
                if not valid:
                    failures.append({"document_id":document_id,"field":f.path,"issue":"invalid_citation_locator",
                                     "source_id":evidence.source_id,"start":evidence.start,"end":evidence.end})
        if target["spec"] is None:
            continue  # Scope controls lack a full independently labelled field target.
        expected_spec = target["spec"]
        for path in FIELD_PATHS:
            expected = expected_spec[path]
            expected_status = "not_applicable" if expected is None else "stated"
            if path == "rounding" and expected_spec["reward_kind"] == "percentage_capped" and expected is None:
                expected_status = "not_stated"
            counts["fields"] += 1; by_field[path]["total"] += 1
            actual = fields.get(path)
            correct = False
            if actual:
                try:
                    correct = content_hash(normalized_value(path, actual.value)) == content_hash(normalized_value(path, expected))
                except (ValueError, TypeError):
                    pass
                counts["field_status_correct"] += actual.semantic_status == expected_status
                if expected_status == "not_stated":
                    counts["unknown_fields_expected"] += 1
                    counts["unknown_fields_correct"] += actual.value is None and actual.semantic_status == "not_stated"
                elif expected_status == "stated":
                    counts["known_fields"] += 1
                    counts["unnecessary_unknown"] += actual.semantic_status in {"not_stated", "ambiguous", "external_dependency"}
            else:
                counts["missing_fields"] += 1
                counts["unknown_fields_expected"] += expected_status == "not_stated"
                counts["known_fields"] += expected_status == "stated"
            counts["field_values_correct"] += correct
            by_field[path]["correct"] += correct
            if not correct:
                failures.append({"document_id": row["document_id"], "field": path, "issue": "field_value", "target_status": expected_status})
    return {"counts": dict(counts), "field_structural_exact": ratio(counts["field_values_correct"], counts["fields"]),
            "field_structural_error":ratio(counts["fields"]-counts["field_values_correct"],counts["fields"]),
            "field_status_exact": ratio(counts["field_status_correct"], counts["fields"]),
            "scope_identification": ratio(counts["scope_correct"], counts["scope_total"]),
            "citation_locator_validity": ratio(counts["citation_locators_correct"], counts["citations"]),
            "citation_locator_error":ratio(counts["citations"]-counts["citation_locators_correct"],counts["citations"]),
            "stated_field_citation_coverage": ratio(counts["stated_fields_with_citation"],counts["stated_fields"]),
            "citation_semantic_support": {**ratio(0,0), "status": "not_measured_independent_support_reviews_required"},
            "unknown_field_retention": ratio(counts["unknown_fields_correct"], counts["unknown_fields_expected"]),
            "unnecessary_unknown_on_known_fields": ratio(counts["unnecessary_unknown"], counts["known_fields"]),
            "by_field": {key:{**dict(value), "exact":ratio(value["correct"],value["total"])} for key,value in by_field.items()},
            "failures": failures, "limits": "Synthetic structural targets only; predicate key-set exact is not semantic scope/description correctness"}
