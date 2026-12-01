"""Syntactic evidence validation is not proof of semantic support; humans still review."""
from pydantic import TypeAdapter, ValidationError

from app.schemas import ExtractionDraft, FieldReview, PromotionSpec, SCHEMA_VERSION, SourceDocument
from app.extraction.models import ExtractionError, Proposal

FIELD_PATHS = tuple(path for path in PromotionSpec.model_fields if path != "schema_version")


def check_field(field: FieldReview, source: SourceDocument):
    if field.path not in FIELD_PATHS:
        raise ExtractionError("unknown_field_path")
    if field.assumption is not None and not field.assumption.strip():
        raise ExtractionError("blank_assumption")
    for evidence in field.evidence:
        if evidence.source_id != source.id or evidence.end > len(source.text) or source.text[evidence.start:evidence.end] != evidence.quote:
            raise ExtractionError("invalid_evidence_locator")
    if field.semantic_status == "stated" and not field.evidence and not field.assumption:
        raise ExtractionError("stated_field_requires_evidence")
    if field.semantic_status == "stated" and field.value is None:
        raise ExtractionError("stated_null_requires_explicit_unknown_or_not_applicable")
    if field.semantic_status == "not_applicable" and field.value is not None:
        raise ExtractionError("not_applicable_requires_null")
    if field.value is not None:
        adapter = TypeAdapter(PromotionSpec.model_fields[field.path].rebuild_annotation())
        try:
            adapter.validate_python(field.value)
        except ValidationError:
            raise ExtractionError("invalid_field_value:" + field.path) from None
    if field.path == "required_flags" and field.value and source.origin != "synthetic":
        for predicate in field.value:
            if predicate["key"] == "synthetic_customer_is_new":
                raise ExtractionError("synthetic_audience_predicate_in_real_source")
            if predicate["key"] in {"new_customer", "customer_is_new", "new_momo_customer", "new_momo_user"}:
                quotes = " ".join(e.quote.casefold() for e in field.evidence)
                explicit = ("khách hàng momo mới", "người dùng momo mới", "new momo customer", "new momo user")
                if not any(phrase in quotes for phrase in explicit):
                    raise ExtractionError("audience_scope_requires_clarification")


def validate_draft(draft: ExtractionDraft, source: SourceDocument):
    if draft.source_id != source.id:
        raise ExtractionError("wrong_source_id")
    if len({f.path for f in draft.fields}) != len(draft.fields):
        raise ExtractionError("duplicate_field_path")
    for field in draft.fields:
        check_field(field, source)


def parse_proposal(text: str, source: SourceDocument, *, model_version: str, prompt_version: str) -> ExtractionDraft:
    if len(text.encode("utf-8")) > 200_000:
        raise ExtractionError("model_output_too_large")
    proposal = Proposal.model_validate_json(text)
    fields = []
    for item in proposal.fields:
        if item.semantic_status in {"not_stated", "ambiguous", "external_dependency"} and item.value is not None:
            raise ExtractionError("unresolved_model_field_requires_null")
        fields.append(FieldReview(**item.model_dump(), reviewer_decision="pending", assumption=None))
    provided = {field.path for field in fields}
    for path in FIELD_PATHS:
        if path not in provided:
            fields.append(FieldReview(path=path, value=None, semantic_status="not_stated", evidence=[],
                                      reviewer_decision="pending", assumption=None))
    unresolved = list(proposal.unresolved)
    unresolved.extend(f.path + ":" + f.semantic_status for f in fields
                      if f.semantic_status in {"not_stated", "ambiguous", "external_dependency"})
    draft = ExtractionDraft(schema_version=SCHEMA_VERSION, source_id=source.id, model_version=model_version,
                            prompt_version=prompt_version, fields=fields, unresolved=list(dict.fromkeys(unresolved))[:64],
                            unsupported=proposal.unsupported)
    validate_draft(draft, source)
    return draft
