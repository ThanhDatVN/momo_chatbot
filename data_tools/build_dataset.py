"""Build a deterministic, team-authored promotion dataset without any LLM/API.

This is a dataset oracle, not a production promotion engine. Public MoMo drafts
are deliberately excluded: their business interpretation still needs review.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "promotion-data-0.1"
SPLITS = {"train": 60, "validation": 20, "test": 20}
FORMATS = {"train": ("sections", "checklist"),
           "validation": ("operator_note",),
           "test": ("handover", "qa_spec")}


def uid(*parts):
    return hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()[:16]


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def decide(spec, tx):
    """Integer oracle; validate_dataset implements a separate Decimal oracle."""
    checks = []
    checks.append(None if tx["currency"] is None else tx["currency"] == "VND")
    # A supplied foreign currency is outside this dataset's supported engine.
    if tx["currency"] not in (None, "VND"):
        return {"decision": "unsupported", "reward_vnd": None}
    amount = tx["amount_vnd"]
    checks.append(None if amount is None else
                  (amount >= spec["min_amount_vnd"] if spec["min_comparison"] == "gte"
                   else amount > spec["min_amount_vnd"]))
    checks.append(None if tx["funding_source"] is None else
                  tx["funding_source"] in spec["funding_sources"])
    checks.append(None if tx["channel"] is None else tx["channel"] == spec["channel"])
    if spec["new_customer_only"]:
        checks.append(tx["new_customer"])
    checks.append(None if tx["uses_before"] is None else
                  tx["uses_before"] < spec["max_uses"])
    if tx["at"] is None:
        checks.append(None)
    else:
        at = datetime.fromisoformat(tx["at"])
        checks.append(datetime.fromisoformat(spec["start_at"]) <= at <
                      datetime.fromisoformat(spec["end_at_exclusive"]))
    if False in checks:
        return {"decision": "ineligible", "reward_vnd": 0}
    if None in checks:
        return {"decision": "indeterminate", "reward_vnd": None}
    if spec["reward_kind"] == "fixed":
        reward = spec["fixed_amount_vnd"]
    else:
        numerator = amount * spec["rate_bps"]
        if numerator % 10000 and spec["rounding"] is None:
            return {"decision": "indeterminate", "reward_vnd": None}
        offset = 5000 if spec["rounding"] == "HALF_UP" else 0
        reward = (numerator + offset) // 10000
        reward = min(reward, spec["cap_vnd"])
    return {"decision": "eligible", "reward_vnd": min(amount, reward)}


def make_spec(rng, i):
    start = datetime.fromisoformat(f"2026-{rng.randint(1, 9):02d}-{rng.randint(1, 15):02d}T00:00:00+07:00")
    percentage = i % 2 == 1
    return {
        "currency": "VND",
        "reward_kind": "percentage_capped" if percentage else "fixed",
        "fixed_amount_vnd": None if percentage else rng.choice([5000, 10000, 20000, 50000]),
        "rate_bps": rng.choice([700, 1000, 1500, 2000, 3000]) if percentage else None,
        "cap_vnd": rng.choice([10000, 30000, 50000, 100000]) if percentage else None,
        "min_amount_vnd": rng.choice([0, 20000, 67500, 100000, 200000, 399000]),
        "min_comparison": "gte",
        "rounding": (None if i % 6 == 1 else rng.choice(["HALF_UP", "FLOOR"])) if percentage else None,
        "funding_sources": ["wallet", "bank_card"] if i % 3 == 0 else ["wallet"],
        "channel": rng.choice(["app", "web", "qr"]),
        "new_customer_only": bool(i % 2 == 0 or i % 3 == 0),
        "max_uses": rng.choice([1, 2, 3]),
        "start_at": start.isoformat(),
        "end_at_exclusive": (start + timedelta(days=rng.choice([7, 14, 30]))).isoformat(),
        "reward_never_exceeds_order": True,
    }


def money(n):
    return f"{n:,}".replace(",", ".") + " đồng"


def render(spec, style, variant):
    """Explicit team-written wording; format holdout is not real-world prose."""
    if spec["reward_kind"] == "fixed":
        reward = "Giảm trực tiếp " + money(spec["fixed_amount_vnd"]) + "."
    else:
        rate = spec["rate_bps"] // 100
        reward = f"Giảm {rate}% giá trị giao dịch, tối đa {money(spec['cap_vnd'])}."
    threshold = "Giá trị giao dịch phải từ " + money(spec["min_amount_vnd"]) + " trở lên."
    funding = "Nguồn tiền được chấp nhận: " + ", ".join(spec["funding_sources"]) + "."
    audience = ("Chỉ dành cho khách hàng mới." if spec["new_customer_only"]
                else "Không yêu cầu người tham gia là khách hàng mới.")
    rounding = ("Tỷ lệ lẻ được làm tròn đến đồng gần nhất, phần nửa đồng làm tròn lên."
                if spec["rounding"] == "HALF_UP" else
                "Tỷ lệ lẻ được làm tròn xuống đến đơn vị đồng."
                if spec["rounding"] == "FLOOR" else
                "Chưa xác định cách làm tròn: nếu phép tính phần trăm có phần lẻ thì yêu cầu làm rõ trước khi áp trần.")
    clauses = [
        reward, threshold, funding, audience,
        f"Chỉ áp dụng cho kênh {spec['channel']}.",
        f"Tối đa {spec['max_uses']} lượt cho mỗi người trong chương trình; so với số lượt trước giao dịch.",
        f"Áp dụng từ {spec['start_at']} và trước {spec['end_at_exclusive']}; mốc kết thúc không được tính.",
        "Đơn vị VND. Số tiền giảm không vượt giá trị giao dịch. Chỉ tính một ưu đãi.",
    ]
    if spec["reward_kind"] == "percentage_capped":
        clauses.append(rounding)
    if variant:
        clauses = clauses[2:] + clauses[:2]
    prefixes = {
        "sections": "THỂ LỆ MÔ PHỎNG\nCác điều kiện áp dụng:\n",
        "checklist": "BẢNG QUY ƯỚC MÔ PHỎNG\nNgười cấu hình cần tuân thủ từng mục:\n",
        "operator_note": "GHI CHÚ VẬN HÀNH MÔ PHỎNG\nCác yêu cầu cần được cấu hình đầy đủ như sau.\n",
        "handover": "BIÊN BẢN BÀN GIAO MÔ PHỎNG\nBên triển khai nhận các điều kiện sau để đối chiếu:\n",
        "qa_spec": "ĐẶC TẢ KIỂM TRA MÔ PHỎNG\nKết quả kỳ vọng được xác định theo các mệnh đề:\n",
    }
    return prefixes[style] + "\n".join(f"{i+1}. {v}" for i, v in enumerate(clauses))


def make_transactions(spec, policy_id):
    start = datetime.fromisoformat(spec["start_at"])
    end = datetime.fromisoformat(spec["end_at_exclusive"])
    amount = ((max(spec["min_amount_vnd"], 1000000) + 9999) // 10000) * 10000
    baseline = {"currency": "VND", "amount_vnd": amount, "funding_source": "wallet",
                "channel": spec["channel"], "new_customer": True, "uses_before": 0,
                "at": (start + timedelta(hours=1)).isoformat()}
    probes = [("ordinary", {})]
    threshold = spec["min_amount_vnd"]
    for n in sorted({max(0, threshold-1), threshold, threshold+1}):
        probes.append(("amount_boundary", {"amount_vnd": n}))
    if spec["reward_kind"] == "percentage_capped":
        crossing = (spec["cap_vnd"] * 10000 + spec["rate_bps"] - 1) // spec["rate_bps"]
        high_integral = ((max(amount, crossing*2)+9999)//10000)*10000
        for n in sorted({max(0, crossing-1), crossing, crossing+1, high_integral}):
            probes.append(("cap_boundary", {"amount_vnd": n}))
        probes.append(("fractional_amount", {"amount_vnd": max(threshold, 100000)+5}))
    else:
        probes.append(("discount_clamp", {"amount_vnd": max(threshold, spec["fixed_amount_vnd"]-1)}))
    probes.extend([
        ("wrong_funding", {"funding_source": "other_bank"}),
        ("wrong_channel", {"channel": "web" if spec["channel"] != "web" else "app"}),
        ("not_new", {"new_customer": False}),
        ("last_use", {"uses_before": spec["max_uses"]-1}),
        ("limit_reached", {"uses_before": spec["max_uses"]}),
        ("over_limit", {"uses_before": spec["max_uses"]+1}),
        ("before_start", {"at": (start-timedelta(seconds=1)).isoformat()}),
        ("at_start", {"at": start.isoformat()}),
        ("before_end", {"at": (end-timedelta(seconds=1)).isoformat()}),
        ("at_end", {"at": end.isoformat()}),
        ("after_end", {"at": (end+timedelta(seconds=1)).isoformat()}),
        ("foreign_currency", {"currency": "USD"}),
    ])
    for field in baseline:
        probes.append(("missing_"+field, {field: None}))
    if threshold:
        probes.append(("known_false_with_unknown", {"amount_vnd": threshold-1, "funding_source": None}))
    rows = []
    for i, (bucket, changes) in enumerate(probes):
        tx = dict(baseline)
        tx.update(changes)
        rows.append(({"id": "t_"+uid(policy_id, i), "policy_id": policy_id, "input": tx}, bucket))
    return rows


def candidates(spec):
    yield "control_correct", copy.deepcopy(spec), "equivalent"
    reordered = copy.deepcopy(spec)
    reordered["funding_sources"].reverse()
    yield "control_reordered_set", reordered, "equivalent"
    changes = [
        ("exclusive_threshold", "min_comparison", "gt"),
        ("threshold_changed", "min_amount_vnd", spec["min_amount_vnd"]+1000),
        ("funding_overbroad", "funding_sources", spec["funding_sources"]+["other_bank"]),
        ("audience_flipped", "new_customer_only", not spec["new_customer_only"]),
        ("usage_limit_changed", "max_uses", spec["max_uses"]+1),
        ("wrong_channel", "channel", "web" if spec["channel"] != "web" else "app"),
        ("end_extended", "end_at_exclusive",
         (datetime.fromisoformat(spec["end_at_exclusive"])+timedelta(seconds=1)).isoformat()),
    ]
    if spec["reward_kind"] == "percentage_capped":
        changes.extend([("rate_changed", "rate_bps", max(1, spec["rate_bps"]//10)),
                        ("cap_weakened", "cap_vnd", spec["cap_vnd"]+100000)])
    else:
        changes.append(("fixed_amount_changed", "fixed_amount_vnd", spec["fixed_amount_vnd"]+1000))
    for name, key, value in changes:
        altered = copy.deepcopy(spec)
        altered[key] = value
        yield name, altered, "behavior_change"


CONTROL_TEXTS = {
    "train": [
        ("unsupported", "Chương trình mô phỏng tích tem qua ba nhóm nhiệm vụ liên tiếp; mở nhóm sau khi hoàn thành nhóm trước. Đủ mười tem được đổi một phần quà."),
        ("unsupported", "Chương trình mô phỏng giới thiệu bạn: hoàn thưởng khi đơn đầu của người được mời hợp lệ; thu hồi thưởng nếu đơn bị trả lại."),
        ("indeterminate", "Chương trình mô phỏng giảm tới 50.000 đồng cho một số khách hàng. Mức hưởng cụ thể xem tại thẻ quà trong ứng dụng."),
        ("indeterminate", "Ưu đãi mô phỏng chỉ dành cho sản phẩm và cửa hàng trong danh mục được duyệt. Chi tiết xem phụ lục danh mục đính kèm."),
    ],
    "validation": [
        ("unsupported", "Đặc tả mô phỏng: người tham gia thu thập bốn dấu ở hai giai đoạn rồi đổi quà; giai đoạn hai chỉ mở sau khi đủ hai dấu ở giai đoạn một."),
        ("unsupported", "Quy tắc mô phỏng thưởng người mời sau đơn hợp lệ của người được mời, sau đó đảo thưởng nếu người được mời hoàn đơn hàng."),
        ("indeterminate", "Bản nháp mô phỏng hứa ưu đãi đến 30 nghìn đồng cho nhóm thành viên được mời. Quyền lợi cụ thể được công bố trên màn hình quà của từng thành viên."),
        ("indeterminate", "Tài liệu mô phỏng giới hạn danh sách chi nhánh và mặt hàng theo phụ lục. Giao dịch ngoài danh mục không được ưu đãi."),
    ],
    "test": [
        ("unsupported", "Hồ sơ mô phỏng yêu cầu hoàn thành bước mua ba nhãn hàng trước khi mở nhiệm vụ tiếp theo; đạt mốc cuối mới được bấm đổi phần thưởng."),
        ("unsupported", "Bản bàn giao mô phỏng có cặp người giới thiệu và người nhận lời mời; tiền thưởng chỉ được xác nhận sau giao hàng và bị đảo khi có trả hàng."),
        ("indeterminate", "Trong đề nghị mô phỏng, mức giảm tối đa là 80.000 đồng và chỉ một nhóm được hưởng. Mức giảm và nhóm áp dụng theo thông báo cá nhân trong ứng dụng."),
        ("indeterminate", "Phiếu chương trình mô phỏng áp dụng cho danh mục cửa tiệm được chọn tại đường dẫn phụ lục riêng. Các cửa tiệm ngoài danh mục không tham gia."),
    ],
}


def build_rows(seed=20261126):
    all_rows = {}
    counts = {}
    for split_index, (split, size) in enumerate(SPLITS.items()):
        rng = random.Random(seed + split_index*100003)
        docs, configs, txs, refs, expected, config_labels = [], [], [], [], [], []
        for i in range(size):
            pid = "p_"+uid(seed, split, i)
            spec = make_spec(rng, i)
            doc_ids = []
            for variant in range(2):
                did = "d_"+uid(pid, variant)
                doc_ids.append(did)
                style = FORMATS[split][variant % len(FORMATS[split])]
                docs.append({"id": did, "policy_id": pid, "origin": "team_authored_synthetic",
                             "text": render(spec, style, variant)})
            refs.append({"policy_id": pid, "document_ids": doc_ids,
                         "review_status": "synthetic_closed_world_not_business_reviewed",
                         "scope": "supported", "reference": spec})
            probes = make_transactions(spec, pid)
            for row, bucket in probes:
                txs.append(row)
                expected.append({"transaction_id": row["id"], "policy_id": pid,
                                 "probe_family": bucket, "result": decide(spec, row["input"])})
            for cidx, (name, candidate, kind) in enumerate(candidates(spec)):
                cid = "c_"+uid(pid, cidx)
                configs.append({"id": cid, "policy_id": pid, "config": candidate})
                witnesses = []
                for row, bucket in probes:
                    left = decide(spec, row["input"])
                    right = decide(candidate, row["input"])
                    if left != right:
                        witnesses.append({"transaction_id": row["id"], "reference": left, "candidate": right})
                if kind == "equivalent" and witnesses:
                    raise AssertionError("Equivalent control differs")
                # A changed rate can be hidden by the cap throughout the probes.
                # Do not invent a positive label, or claim global equivalence.
                if kind == "behavior_change" and not witnesses:
                    kind = "unwitnessed_change"
                config_labels.append({"candidate_id": cid, "policy_id": pid,
                                      "mutation_family": name, "kind": kind, "witnesses": witnesses})
            if i < len(CONTROL_TEXTS[split]):
                scope, text = CONTROL_TEXTS[split][i]
                control_pid = "p_"+uid(pid, "scope")
                control_did = "d_"+uid(pid, "scope")
                docs.append({"id": control_did, "policy_id": control_pid,
                             "origin": "team_authored_synthetic", "text": text})
                refs.append({"policy_id": control_pid, "document_ids": [control_did],
                             "review_status": "synthetic_scope_control",
                             "scope": scope, "reference": None})
        for name, rows in [("inputs/documents", docs), ("inputs/candidate_configs", configs),
                           ("inputs/transactions", txs), ("labels/references", refs),
                           ("labels/expected", expected), ("labels/candidate_labels", config_labels)]:
            category, filename = name.split("/")
            all_rows[f"{category}/{split}/{filename}.jsonl"] = rows
        counts[split] = {
            "supported_policies": size,
            "scope_controls": len(refs)-size,
            "documents": len(docs), "candidate_configs": len(configs), "transactions": len(txs),
            "behavior_changes": sum(c["kind"] == "behavior_change" for c in config_labels),
            "unwitnessed_changes": sum(c["kind"] == "unwitnessed_change" for c in config_labels),
            "equivalent_controls": sum(c["kind"] == "equivalent" for c in config_labels),
            "decisions": dict(Counter(e["result"]["decision"] for e in expected)),
            "format_families": list(FORMATS[split]),
        }
    return all_rows, counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=20261126)
    parser.add_argument("--output", default="data/generated/v1")
    args = parser.parse_args()
    out = (ROOT / args.output).resolve()
    if not out.is_relative_to(ROOT):
        raise SystemExit("Output must stay in the project workspace")
    rows, counts = build_rows(args.seed)
    files = []
    for relative, records in rows.items():
        path = out / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = "".join(dumps(r)+"\n" for r in records).encode("utf-8")
        path.write_bytes(payload)
        files.append({"path": relative, "rows": len(records), "bytes": len(payload),
                      "sha256": hashlib.sha256(payload).hexdigest()})
    manifest = {
        "dataset_version": VERSION, "seed": args.seed,
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "origin": "Entirely team-authored synthetic documents, configurations and transactions",
        "label_method": "Integer oracle; validate_dataset.py cross-checks using an independent Decimal implementation",
        "review_status": "Not a human-reviewed MoMo benchmark; run validate_dataset.py before use",
        "split_policy": "Programs and exact canonical specs separated; format families separated. Vocabulary and rule families overlap.",
        "limitations": ["Finite templates; not real campaign distributions or loss frequencies",
                        "Single-transaction snapshots; no redemption sequences, refunds or concurrency",
                        "Public-policy drafts are excluded; no production MoMo configurations",
                        "Changed configs without a witness are excluded from confirmed-error labels; they are not proven equivalent",
                        "Test labels are on disk and must never enter a model prompt/RAG/training corpus",
                        "Not a sealed final holdout; a fresh human-authored set is still required"],
        "counts": counts, "files": files,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out/"manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(counts, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
