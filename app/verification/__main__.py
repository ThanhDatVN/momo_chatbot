"""CLI for bounded synthetic runs and replay. The M1 single-transaction CLI is unchanged."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from pydantic import ValidationError

from app.schemas import PromotionSpec
from app.verification import RunOptions, SyntheticScope, replay_report, verify

MAX_INPUT_BYTES = 16 * 1024 * 1024


def read_json(path: Path):
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("JSON file exceeds 16 MiB input limit")
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=path.name + ".", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(result.model_dump_json(indent=2) + "\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", choices=("fixed", "percentage"))
    mode.add_argument("--reference", type=Path)
    mode.add_argument("--replay", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--synthetic", action="store_true", help="Explicitly scope custom specs as synthetic; never a human approval")
    parser.add_argument("--corrected", action="store_true", help="Demo only: use a separate corrected candidate equal to reference")
    parser.add_argument("--required", type=Path, help="JSON list of up to 32 additional REQUIRED transactions")
    parser.add_argument("--max-cases", type=int, default=200)
    parser.add_argument("--time-limit-ms", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=20261126)
    parser.add_argument("--reference-version", default="synthetic-reference-v1")
    parser.add_argument("--candidate-version", default="synthetic-candidate-v1")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if bool(args.candidate) != bool(args.reference) or (args.corrected and not args.demo):
        parser.error("--reference requires --candidate; --corrected is only for --demo")
    if args.replay and (args.required or args.synthetic):
        parser.error("--replay cannot take --required or --synthetic")
    try:
        if args.replay:
            result = replay_report(read_json(args.replay))
            code = 0 if result.matched else 4
        else:
            limitations = []
            if args.demo:
                root = Path(__file__).resolve().parents[2]
                data = read_json(root / f"examples/{args.demo}.json")
                reference = data["reference"]
                candidate = data["reference"] if args.corrected else data["candidate"]
                limitations = data["assumptions"] + [data["review_status"]]
            else:
                reference, candidate = read_json(args.reference), read_json(args.candidate)
            scope = None
            if args.demo or args.synthetic:
                try:
                    parsed = PromotionSpec.model_validate(reference)
                    scope = SyntheticScope(reference_hash=parsed.content_hash(),
                                           reference_version=args.reference_version,
                                           candidate_version=args.candidate_version,
                                           limitations=limitations)
                except ValidationError:
                    # Invalid specs still produce the blocked report from the common runner.
                    pass
            result = verify(reference, candidate, scope=scope,
                            options=RunOptions(max_cases=args.max_cases, time_limit_ms=args.time_limit_ms, seed=args.seed),
                            additional_required=read_json(args.required) if args.required else None)
            code = {"no_mismatch_found_in_scope": 0, "mismatch_found": 1, "inconclusive": 2, "blocked": 3}[result.status]
        if args.output:
            write_json(args.output, result)
            summary = {"output": str(args.output), "exit_code": code}
            if args.replay:
                summary.update(result.model_dump())
            else:
                summary.update(status=result.status, stop_reason=result.stop_reason,
                               witnesses=len(result.witness_ids), coverage=result.coverage.model_dump())
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(result.model_dump_json(indent=2))
        return code
    except (ValueError, OSError) as exc:
        parser.exit(2, f"input_invalid: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
