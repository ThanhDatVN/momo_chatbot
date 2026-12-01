"""python -m app.sales.import_cli preview|commit. Preview never initializes SQLite."""
import argparse
import json
from pathlib import Path
import secrets

from pydantic import TypeAdapter
from app.sales.data_adapter import starter_bundle
from app.sales.importer import preview, commit
from app.sales.models import Name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "commit"])
    parser.add_argument("--bundle", type=Path, help="0.2 JSON; omitted uses allowlisted starter inputs")
    parser.add_argument("--db", type=Path, help="Required for commit; use a separate demo DB")
    parser.add_argument("--access", type=Path, help="Private local credentials; reuse to avoid duplicate imports")
    parser.add_argument("--name", default="Demo phụ kiện điện thoại S1")
    parser.add_argument("--preview-digest")
    args = parser.parse_args()
    raw = json.loads(args.bundle.read_text(encoding="utf-8")) if args.bundle else starter_bundle()
    result = preview(raw)
    if args.action == "commit":
        if not args.db or not args.access or not args.preview_digest:
            parser.error("commit requires --db, --access and --preview-digest from preview")
        if args.db.resolve() == (Path(__file__).resolve().parents[2]/".runtime/promotion.sqlite3").resolve():
            parser.error("user DB is protected; choose a separate demo DB")
        if not result["valid"]:
            print(json.dumps(result, ensure_ascii=True, indent=2)); return 1
        if args.preview_digest != result["digest"]:
            parser.error("preview digest changed; preview the current bundle again")
        name = TypeAdapter(Name).validate_python(args.name)
        if args.access.exists():
            access = json.loads(args.access.read_text(encoding="utf-8"))
        else:
            access = {"key": secrets.token_hex(24), "token": secrets.token_urlsafe(36)}
            args.access.parent.mkdir(parents=True, exist_ok=True)
            # Exclusive creation avoids clobbering a concurrent caller's retry identity.
            with args.access.open("x", encoding="utf-8") as handle:
                json.dump(access, handle)
        from app.storage.sqlite import SQLiteStore
        result = commit(SQLiteStore(args.db), raw, name=name, import_key=access["key"], token=access["token"],
                        preview_digest=args.preview_digest)
        if result["valid"]:
            access["workspace_id"] = result["workspace_id"]
            args.access.write_text(json.dumps(access, indent=2), encoding="utf-8")
    result.pop("bundle", None)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
