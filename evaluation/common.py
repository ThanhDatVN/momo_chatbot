import hashlib
import json
import math
from pathlib import Path
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def write_rows(path, values):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(v, ensure_ascii=False, sort_keys=True, allow_nan=False)+"\n" for v in values), encoding="utf-8")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def timestamp():
    return datetime.now(timezone(timedelta(hours=7))).isoformat()


def ratio(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "rate": numerator / denominator if denominator else None}


def latency(values_ns):
    ordered = sorted(values_ns)
    return {"count": len(ordered), "unit": "ms", "method": "nearest rank, no warm-up excluded",
            "p50": ordered[max(0, math.ceil(len(ordered)*.50)-1)]/1_000_000 if ordered else None,
            "p95": ordered[max(0, math.ceil(len(ordered)*.95)-1)]/1_000_000 if ordered else None,
            "maximum": ordered[-1]/1_000_000 if ordered else None}
