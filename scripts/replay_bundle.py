"""Replay an exported M4 bundle offline using the existing engine and M2 verifier."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.bundles import replay_bundle  # noqa: E402


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    if args.bundle.stat().st_size > 16 * 1024 * 1024:
        parser.error("bundle exceeds 16 MiB")
    result = replay_bundle(json.loads(args.bundle.read_text(encoding="utf-8")))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["matched"] else 1)
