"""Regenerate the checked-in wire schema from the actual parser."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.schemas import PromotionSpec  # noqa: E402


if __name__ == "__main__":
    folder = ROOT / "schemas"
    folder.mkdir(exist_ok=True)
    (folder / "promotion-app-0.1.schema.json").write_text(
        json.dumps(PromotionSpec.model_json_schema(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
