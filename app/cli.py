"""Local evaluation only; this command neither approves nor verifies a campaign."""
import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from app.engine import evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", choices=("fixed", "percentage"))
    parser.add_argument("--spec", type=Path)
    parser.add_argument("--transaction", type=Path)
    args = parser.parse_args()
    if bool(args.demo) == bool(args.spec) or (args.spec and not args.transaction) or (args.demo and args.transaction):
        parser.error("provide --demo OR both --spec and --transaction")
    try:
        if args.demo:
            root = Path(__file__).resolve().parents[1]
            data = json.loads((root / f"examples/{args.demo}.json").read_text(encoding="utf-8"))
            result = {"origin": data["origin"], "review_status": data["review_status"],
                      "reference": evaluate(data["reference"], data["transaction"]).model_dump(mode="json"),
                      "candidate": evaluate(data["candidate"], data["transaction"]).model_dump(mode="json")}
        else:
            spec = json.loads(args.spec.read_text(encoding="utf-8"))
            tx = json.loads(args.transaction.read_text(encoding="utf-8"))
            result = evaluate(spec, tx).model_dump(mode="json")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValidationError, ValueError, OSError) as exc:
        parser.exit(2, f"input_invalid: {exc}\n")


if __name__ == "__main__":
    main()
