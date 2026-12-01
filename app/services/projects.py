from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone

from pydantic import ValidationError

from app.extraction.models import ExtractionError
from app.extraction.validation import FIELD_PATHS, validate_draft
from app.schemas import ExtractionDraft, FieldReview, PromotionSpec, SCHEMA_VERSION, SourceDocument
from app.storage.sqlite import ConflictError
from app.verification.models import ApprovedScope, content_hash
from app.verification.runner import verify
from app.scenarios import RequiredCase


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier(prefix):
    return prefix + "_" + uuid.uuid4().hex


class ReviewError(Exception):
    def __init__(self, code, paths=None):
        self.code, self.paths = code, paths or []
        super().__init__(code)


def reference_hash(reference):
    return content_hash({key: value for key, value in reference.items() if key != "content_hash"})


class ProjectService:
    def __init__(self, store, provider=None):
        self.store, self.provider = store, provider

    def create(self, *, text, origin="user_supplied", url=None):
        source = SourceDocument(id=identifier("src"), text=text, origin=origin, url=url, received_at=now())
        project_id, token = identifier("project"), secrets.token_urlsafe(32)
        project = {"id": project_id, "version": 0, "sources": [source.model_dump(mode="json")],
                   "draft": None, "draft_revision": 0, "receipts": [], "references": [], "active_reference_id": None,
                   "runs": [], "audit": [], "state": "draft"}
        self.store.put(project_id, project, expected_version=0)
        self.store.set_token(project_id, token)
        return self.view(project_id) | {"project_token": token}

    def load(self, project_id, expected_version=None):
        project = self.store.get(project_id)
        if project is None or project.get("kind") == "sales":
            raise KeyError("project_not_found")
        if expected_version is not None and project["version"] != expected_version:
            raise ConflictError("stale_project_version")
        for reference in project["references"]:
            if reference_hash(reference) != reference["content_hash"]:
                raise ConflictError("reference_integrity_error")
        project.setdefault("candidates", [])
        project.setdefault("active_candidate_id", None)
        project.setdefault("candidate_input", "")
        project.setdefault("sample_id", None)
        project.setdefault("draft_origin", "model" if project.get("receipts") else None)
        project.setdefault("required_cases", [])
        project.setdefault("case_suite_revision", 0)
        return project

    def save(self, project):
        self.store.put(project["id"], project, expected_version=project["version"])
        return self.view(project["id"])

    def view(self, project_id):
        project = self.load(project_id)
        current_source = SourceDocument.model_validate(project["sources"][-1])
        result = {key: value for key, value in project.items() if key != "runs"}
        result["source_hash"] = current_source.content_hash()
        candidate_dirty = False
        if project["active_candidate_id"]:
            current = next(c for c in project["candidates"] if c["id"] == project["active_candidate_id"])
            try:
                candidate_dirty = PromotionSpec.model_validate_json(project["candidate_input"]).content_hash() != current["spec_hash"]
            except (ValidationError, ValueError):
                candidate_dirty = True
        result["candidate_dirty"] = candidate_dirty
        result["runs"] = [{"id": run["id"], "reference_id": run["reference_id"],
                           "candidate_id": run.get("candidate_id"),
                           "status": run["report"]["status"],
                           "stale": run["source_hash"] != result["source_hash"] or run["reference_id"] != project["active_reference_id"] or
                                    run["draft_revision"] != project["draft_revision"] or candidate_dirty or
                                    (bool(project["active_candidate_id"]) and run.get("candidate_id") != project["active_candidate_id"]) or
                                    run.get("case_suite_revision",0) != project["case_suite_revision"]} for run in project["runs"]]
        return result

    def save_required_cases(self, project_id, *, expected_version, cases, actor):
        project = self.load(project_id,expected_version)
        if len(cases)>32:
            raise ReviewError("required_case_limit")
        parsed = [RequiredCase.model_validate(c.model_dump(mode="json") if isinstance(c,RequiredCase) else c).model_dump(mode="json") for c in cases]
        hashes = [content_hash(c["transaction"]) for c in parsed]
        if len(hashes) != len(set(hashes)):
            raise ReviewError("duplicate_required_case")
        if parsed != project["required_cases"]:
            project["required_cases"] = parsed
            project["case_suite_revision"] += 1
            project["audit"].append({"kind":"edit_required_cases","actor":actor,"at":now(),
                                     "revision":project["case_suite_revision"],"count":len(parsed)})
            return self.save(project)
        return self.view(project_id)

    def replace_source(self, project_id, *, expected_version, text, origin, actor, url=None):
        project = self.load(project_id, expected_version)
        source = SourceDocument(id=identifier("src"), text=text, origin=origin, url=url, received_at=now())
        project["sources"].append(source.model_dump(mode="json"))
        project.update(draft=None, draft_origin=None, active_reference_id=None, state="draft", draft_revision=project["draft_revision"]+1)
        project["audit"].append({"kind": "replace_source", "actor": actor, "at": now(), "source_id": source.id})
        return self.save(project)

    async def extract(self, project_id, *, expected_version):
        project = self.load(project_id, expected_version)
        if self.provider is None:
            raise ExtractionError("provider_not_configured")
        source = SourceDocument.model_validate(project["sources"][-1])
        # Failed provider calls do not modify the source/draft or approved snapshots.
        receipt = await self.provider.extract_with_receipt(source)
        draft = ExtractionDraft.model_validate(receipt.draft.model_dump())
        validate_draft(draft, source)
        if any(f.reviewer_decision != "pending" or f.assumption is not None for f in draft.fields):
            raise ReviewError("model_cannot_review_or_assume")
        project.update(draft=draft.model_dump(mode="json"), draft_origin="model" if receipt.model_result else "test_double", active_reference_id=None, state="needs_review",
                       draft_revision=project["draft_revision"]+1)
        project["receipts"].append(receipt.model_dump(mode="json"))
        project["audit"].append({"kind": "extract", "actor": "model" if receipt.model_result else "test_double",
                                 "at": now(), "source_id": source.id})
        return self.save(project)

    def edit(self, project_id, *, expected_version, fields, actor):
        project = self.load(project_id, expected_version)
        if not project["draft"]:
            raise ConflictError("draft_not_extracted")
        draft = ExtractionDraft.model_validate(project["draft"])
        patches = [FieldReview.model_validate(f.model_dump() if isinstance(f, FieldReview) else f) for f in fields]
        if len({f.path for f in patches}) != len(patches):
            raise ReviewError("duplicate_patch_path")
        by_path = {f.path: f for f in draft.fields}
        changed_paths = [f.path for f in patches if f.path not in by_path or
                         f.model_dump(exclude={"reviewer_decision"}) != by_path[f.path].model_dump(exclude={"reviewer_decision"})]
        by_path.update({f.path: f for f in patches})
        # Keep model unresolved notes as historical context; approval recomputes field blockers.
        draft = ExtractionDraft.model_validate(draft.model_dump() | {"fields": [f.model_dump() for f in by_path.values()]})
        validate_draft(draft, SourceDocument.model_validate(project["sources"][-1]))
        project.update(draft=draft.model_dump(mode="json"), active_reference_id=None, state="needs_review",
                       draft_revision=project["draft_revision"]+1)
        project["audit"].append({"kind": "edit_draft", "actor": actor, "at": now(), "paths": [f.path for f in patches],
                                 "changed_paths": changed_paths})
        return self.save(project)

    def approve(self, project_id, *, expected_version, reviewer, limitations, acknowledged_unresolved=None):
        if not isinstance(reviewer, str) or not reviewer.strip() or len(reviewer) > 200:
            raise ReviewError("reviewer_required")
        if not isinstance(limitations, list) or any(not isinstance(item, str) or not item.strip() for item in limitations):
            raise ReviewError("invalid_limitations")
        project = self.load(project_id, expected_version)
        if not project["draft"]:
            raise ConflictError("draft_not_extracted")
        source = SourceDocument.model_validate(project["sources"][-1])
        draft = ExtractionDraft.model_validate(project["draft"])
        validate_draft(draft, source)
        if any(f.assumption for f in draft.fields) and not limitations:
            raise ReviewError("assumptions_require_scoped_limitations")
        if draft.unsupported:
            raise ReviewError("unsupported_policy", draft.unsupported)
        if draft.unresolved and (not limitations or set(draft.unresolved) - set(acknowledged_unresolved or [])):
            raise ReviewError("unresolved_notes_require_acknowledgement", draft.unresolved)
        by_path = {f.path: f for f in draft.fields}
        missing = set(FIELD_PATHS) - set(by_path)
        blockers = list(sorted(missing))
        values = {"schema_version": SCHEMA_VERSION}
        for field in draft.fields:
            if field.reviewer_decision != "confirmed" or field.semantic_status == "external_dependency":
                blockers.append(field.path)
            elif field.semantic_status in {"not_stated", "ambiguous"}:
                rounding_unknown = field.path == "rounding" and field.value is None
                if not limitations or (not rounding_unknown and (field.value is None or not field.assumption)):
                    blockers.append(field.path)
            values[field.path] = field.value
        if blockers:
            raise ReviewError("unresolved_or_unreviewed_fields", sorted(set(blockers)))
        try:
            spec = PromotionSpec.model_validate(values)
        except ValidationError as exc:
            raise ReviewError("nonexecutable_reference", [".".join(map(str, e["loc"])) for e in exc.errors()]) from None
        nonapplicable = {"rate_bps", "cap_vnd", "rounding"} if spec.reward_kind == "fixed" else {"fixed_amount_vnd"}
        for path in nonapplicable:
            if by_path[path].semantic_status != "not_applicable":
                raise ReviewError("explicit_not_applicable_required", [path])
        reference = {"id": identifier("ref"), "version": len(project["references"])+1,
                     "draft_origin": project["draft_origin"],
                     "extraction_metadata": {"model_version": draft.model_version, "prompt_version": draft.prompt_version,
                                             "schema_version": draft.schema_version},
                     "spec": spec.model_dump(mode="json"), "spec_hash": spec.content_hash(),
                     "source_id": source.id, "source_hash": source.content_hash(),
                     "draft_revision": project["draft_revision"], "draft_hash": content_hash(draft.model_dump(mode="json")),
                     "field_reviews": [f.model_dump(mode="json") for f in draft.fields], "reviewer": reviewer.strip(),
                     "approved_at": now(), "limitations": limitations,
                     "unresolved_notes": draft.unresolved, "acknowledged_unresolved": acknowledged_unresolved or [],
                     "assumptions": {f.path: f.assumption for f in draft.fields if f.assumption}}
        reference["content_hash"] = reference_hash(reference)
        project["references"].append(reference)
        project.update(active_reference_id=reference["id"], state="approved_scoped")
        project["audit"].append({"kind": "approve", "actor": reviewer.strip(), "at": now(), "reference_id": reference["id"]})
        return self.save(project)

    def create_sample(self, sample_id):
        import json
        from app.workspace_samples import get_sample
        sample = get_sample(sample_id)
        created = self.create(text=sample["text"], origin="synthetic")
        project = self.load(created["id"])
        project.update(sample_id=sample_id, candidate_input=json.dumps(sample["candidate"], ensure_ascii=False, indent=2))
        return self.save(project) | {"project_token": created["project_token"]}

    def initialize_draft(self, project_id, *, expected_version, mode, actor):
        from app.workspace_samples import get_sample, sample_draft
        project = self.load(project_id, expected_version)
        source = SourceDocument.model_validate(project["sources"][-1])
        if mode == "sample":
            if not project["sample_id"]:
                raise ReviewError("project_has_no_sample")
            sample = get_sample(project["sample_id"])
            if source.text != sample["text"]:
                raise ReviewError("sample_source_changed_use_ai_or_manual")
            draft = sample_draft(sample, source)
            origin = "curated_sample"
        elif mode == "manual":
            fields = [FieldReview(path=path, value=None, semantic_status="not_stated", evidence=[],
                                  reviewer_decision="pending", assumption=None) for path in FIELD_PATHS]
            draft = ExtractionDraft(schema_version=SCHEMA_VERSION, source_id=source.id, model_version="manual-not-ai",
                prompt_version="none", fields=fields, unresolved=[path+":not_stated" for path in FIELD_PATHS], unsupported=[])
            origin = "manual"
        else:
            raise ReviewError("unknown_draft_mode")
        validate_draft(draft, source)
        project.update(draft=draft.model_dump(mode="json"), draft_origin=origin, active_reference_id=None,
                       draft_revision=project["draft_revision"]+1, state="needs_review")
        project["audit"].append({"kind": "initialize_draft", "actor": actor, "mode": mode, "at": now()})
        return self.save(project)

    def save_candidate_input(self, project_id, *, expected_version, text, actor):
        project = self.load(project_id, expected_version)
        project["candidate_input"] = text
        return self.save(project)

    def _candidate(self, project, spec, actor):
        import json
        parsed = PromotionSpec.model_validate(spec)
        digest = parsed.content_hash()
        current = next((c for c in project["candidates"] if c["id"] == project["active_candidate_id"]), None)
        project["candidate_input"] = json.dumps(parsed.model_dump(mode="json"), ensure_ascii=False, indent=2)
        if current and current["spec_hash"] == digest:
            return current
        record = {"id": identifier("candidate"), "version": len(project["candidates"])+1,
                  "spec": parsed.model_dump(mode="json"), "spec_hash": digest,
                  "parent_id": project["active_candidate_id"], "created_at": now(), "actor": actor}
        project["candidates"].append(record)
        project.update(active_candidate_id=record["id"], candidate_input=json.dumps(record["spec"], ensure_ascii=False, indent=2))
        return record

    def save_candidate(self, project_id, *, expected_version, spec, actor):
        project = self.load(project_id, expected_version)
        record = self._candidate(project, spec, actor)
        return {"project": self.save(project), "candidate": record}

    def run(self, project_id, *, expected_version, candidate=None, candidate_id=None, options=None):
        project = self.load(project_id, expected_version)
        if not project["active_reference_id"]:
            raise ConflictError("reference_not_approved_for_current_draft")
        reference = next(r for r in project["references"] if r["id"] == project["active_reference_id"])
        if candidate is not None:
            record = self._candidate(project, candidate, "direct-run-input")
        else:
            record = next((c for c in project["candidates"] if c["id"] == candidate_id), None)
            if record is None:
                raise ReviewError("candidate_version_not_found")
            if candidate_id != project["active_candidate_id"] or self.view(project_id)["candidate_dirty"]:
                raise ConflictError("candidate_has_uncommitted_changes")
        candidate = record["spec"]
        scope = ApprovedScope(reference_hash=reference["spec_hash"], reference_version=reference["id"],
                              candidate_version=record["id"],
                              source_hash=reference["source_hash"], reference_record_hash=reference["content_hash"],
                              reviewer=reference["reviewer"], limitations=reference["limitations"])
        report = verify(reference["spec"], candidate, scope=scope, options=options,
                        additional_required=[c["transaction"] for c in project["required_cases"]])
        run_id = identifier("run")
        project["runs"].append({"id": run_id, "reference_id": reference["id"], "candidate_id": record["id"], "source_hash": reference["source_hash"],
                                "draft_revision": project["draft_revision"], "case_suite_revision":project["case_suite_revision"],
                                "required_cases":project["required_cases"],"report": report.model_dump(mode="json")})
        project["state"] = "tested"
        result = self.save(project)
        return {"project": result, "run_id": run_id, "report": report.model_dump(mode="json")}

    def get_run(self, project_id, run_id):
        project = self.load(project_id)
        run = next((r for r in project["runs"] if r["id"] == run_id), None)
        if run is None:
            raise KeyError("run_not_found")
        summary = next(r for r in self.view(project_id)["runs"] if r["id"] == run_id)
        return run | {"stale": summary["stale"]}

    def export_run(self, project_id, run_id):
        project = self.load(project_id)
        run = self.get_run(project_id, run_id)
        reference = next(r for r in project["references"] if r["id"] == run["reference_id"])
        source = next(s for s in project["sources"] if s["id"] == reference["source_id"])
        candidate = next((c for c in project["candidates"] if c["id"] == run.get("candidate_id")), None)
        if candidate is None:
            candidate = {"id": run["report"]["scope"]["candidate_version"], "version": 0,
                         "spec": run["report"]["candidate"], "spec_hash": run["report"]["candidate_hash"],
                         "parent_id": None, "created_at": reference["approved_at"], "actor": "legacy-run-snapshot"}
        bundle = {"bundle_version": "promotion-bundle-0.1", "exported_at": now(), "project_id": project_id,
                  "source": source, "reference": reference, "candidate": candidate, "run": run,
                  "manifest": {"schema_version": SCHEMA_VERSION, "engine_version": run["report"]["engine_version"],
                               "probe_version": run["report"]["probe_version"],
                               "extraction": reference.get("extraction_metadata", {"status": "legacy_metadata_unavailable"})},
                  "draft_origin": reference.get("draft_origin", "historical_unknown"), "limitations": ["Finite sandbox verification, not production approval",
                    "Export contains only this run's source/reference/candidate; no access token or provider key"]}
        bundle["bundle_hash"] = content_hash(bundle)
        return bundle
