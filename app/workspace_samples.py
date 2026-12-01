"""Curated synthetic examples, never a model response or public-policy gold."""
import json
import hashlib
from pathlib import Path

from app.schemas import ExtractionDraft, FieldReview, SCHEMA_VERSION

ROOT = Path(__file__).resolve().parents[1]


def get_sample(sample_id):
    if sample_id not in {"fixed", "percentage", "missing"}:
        raise KeyError("sample_not_found")
    data = json.loads((ROOT / f"examples/{'percentage' if sample_id == 'missing' else sample_id}.json").read_text(encoding="utf-8"))
    spec = dict(data["reference"])
    clauses = {
        "basis": "Giảm trực tiếp bằng VND trên giá trị giao dịch. Số tiền giảm không vượt giá trị đơn hàng.",
        "minimum": "Áp dụng cho giao dịch từ 20.000 đồng trở lên, bao gồm đúng 20.000 đồng.",
        "channel": "Kênh áp dụng: app.", "funding": "Nguồn tiền được chấp nhận: wallet.",
        "audience": "Không có ràng buộc nhóm đối tượng trong bản mô phỏng này.",
        "usage": "Tối đa 1 lượt mỗi người dùng; số lượt đã dùng được cung cấp trước giao dịch.",
        "window": "Thời gian áp dụng: từ 2026-11-01T00:00:00+07:00 (bao gồm) đến 2026-12-01T00:00:00+07:00 (không bao gồm).",
        "reward": "Giảm cố định 10.000 đồng; tỷ lệ, trần và làm tròn không áp dụng." if sample_id == "fixed" else
                  "Giảm 10% (1.000 bps), tối đa 30.000 đồng. Số tiền giảm cố định không áp dụng.",
    }
    if sample_id != "fixed":
        clauses["rounding"] = ("Làm tròn HALF_UP đến đồng trước khi áp trần và giới hạn theo giá trị đơn hàng."
                                if sample_id == "percentage" else "Tài liệu chưa nêu quy tắc làm tròn.")
    text = "THỂ LỆ TỔNG HỢP — chỉ dùng thử sandbox, không phải chương trình MoMo thật.\n" + "\n".join(clauses.values())
    path_clause = {"currency": "basis", "calculation_basis": "basis", "reward_application": "basis",
                   "reward_never_exceeds_order": "basis", "min_amount_vnd": "minimum", "min_comparison": "minimum",
                   "channel": "channel", "funding_sources": "funding", "required_flags": "audience",
                   "max_uses": "usage", "start_at": "window", "end_at_exclusive": "window",
                   "reward_kind": "reward", "fixed_amount_vnd": "reward", "rate_bps": "reward", "cap_vnd": "reward",
                   "rounding": "reward" if sample_id == "fixed" else "rounding"}
    fields = []
    for path, value in spec.items():
        if path == "schema_version":
            continue
        clause = clauses[path_clause[path]]
        evidence = [{"source_id": "sample_source", "start": text.index(clause), "end": text.index(clause)+len(clause), "quote": clause}]
        status = "not_applicable" if value is None else "stated"
        if sample_id == "missing" and path == "rounding":
            value, status = None, "not_stated"
        fields.append({"path": path, "value": value, "semantic_status": status, "evidence": evidence,
                       "reviewer_decision": "pending", "assumption": None})
    return {"id": sample_id, "title": {"fixed": "Giảm cố định", "percentage": "Phần trăm có trần", "missing": "Thiếu quy tắc làm tròn"}[sample_id],
            "text": text, "source_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(), "fields": fields,
            "candidate": data["reference"] if sample_id == "missing" else data["candidate"],
            "unresolved": ["rounding:not_stated"] if sample_id == "missing" else []}


def sample_draft(sample, source):
    fields = json.loads(json.dumps(sample["fields"], ensure_ascii=False))
    for field in fields:
        for evidence in field["evidence"]:
            evidence["source_id"] = source.id
    return ExtractionDraft(schema_version=SCHEMA_VERSION, source_id=source.id,
                           model_version="curated-sample-not-ai", prompt_version="none",
                           fields=[FieldReview.model_validate(f) for f in fields], unresolved=sample["unresolved"], unsupported=[])
