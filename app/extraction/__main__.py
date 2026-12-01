"""Probe configured providers or extract one text file. No approval is performed."""
import argparse
import asyncio
import json
import os
from pathlib import Path

from app.extraction.models import ExtractionError
from app.extraction.providers import configured_backend, probe_availability
from app.extraction.service import ExtractionService
from app.schemas import SourceDocument
from app.services.projects import identifier, now
from app.storage.sqlite import SQLiteStore
from app.verification.__main__ import write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--probe", action="store_true")
    group.add_argument("--source", type=Path)
    parser.add_argument("--origin", choices=("synthetic", "public", "user_supplied"), default="user_supplied")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.probe:
            result = asyncio.run(probe_availability())
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.source.stat().st_size > 100_000:
            raise ValueError("source file exceeds 100 KB")
        source = SourceDocument(id=identifier("src"), text=args.source.read_text(encoding="utf-8"), origin=args.origin,
                                url=None, received_at=now())
        store = SQLiteStore(os.getenv("PROMOTION_DB", ".runtime/promotion.sqlite3"))
        receipt = asyncio.run(ExtractionService(configured_backend(), store).extract_with_receipt(source))
        if args.output:
            write_json(args.output, receipt)
            print(json.dumps({"output": str(args.output), "model_result": receipt.model_result, "cache_hit": receipt.cache_hit}))
        else:
            print(receipt.model_dump_json(indent=2))
        return 0
    except ExtractionError as exc:
        print(json.dumps({"error": exc.code, "retryable": exc.retryable, "calls": [c.model_dump() for c in exc.calls]}))
        return 2
    except (ValueError, OSError) as exc:
        parser.exit(2, f"input_invalid: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
