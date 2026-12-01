"""Populate the user's empty deployment checkout from the audited source ZIP."""
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = (ROOT / ".runtime/deploy-repo-2026-12-01").resolve()
ARCHIVE = ROOT / "output/ban-nop-2026-12-01/nop-bai/04-ma-nguon.zip"


def main():
    assert TARGET.is_relative_to(ROOT) and (TARGET / ".git").is_dir()
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read("SOURCE-MANIFEST.json"))
        assert set(archive.namelist()) == {item["path"] for item in manifest["files"]} | {"SOURCE-MANIFEST.json"}
        for item in manifest["files"]:
            name = PurePosixPath(item["path"])
            assert not name.is_absolute() and ".." not in name.parts
            assert not any(part in {".git", ".runtime", ".aws", ".codex", ".agents", "node_modules", "output"} for part in name.parts)
            assert not name.name.startswith(".env") or name.name.endswith(".example")
            payload = archive.read(str(name))
            assert sha256(payload).hexdigest() == item["sha256"]
            assert not re.search(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", payload), str(name)
            target = TARGET.joinpath(*name.parts)
            assert target.resolve().is_relative_to(TARGET)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
        (TARGET / "SOURCE-MANIFEST.json").write_bytes(archive.read("SOURCE-MANIFEST.json"))
    print(json.dumps({"target": str(TARGET), "source_files": len(manifest["files"]), "hashes_verified": True,
                      "runtime_database_and_credentials_excluded": True}))


if __name__ == "__main__":
    main()
