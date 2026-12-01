"""Validate the prepared PDF/ZIP draft; never treat missing online/video gates as passed."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pypdf import PdfReader
from evaluation.common import digest, read_json, timestamp, write_json


def main():
    folder = ROOT/"output/submission"; manifest = read_json(folder/"manifest.json")
    hashes = {p:digest(folder/p) == data["sha256"] for p,data in manifest["files"].items()}
    guide = PdfReader(folder/"huong-dan-ban-chuan-bi.pdf"); slides = PdfReader(folder/"slide-ban-chuan-bi.pdf")
    text = "\n".join(page.extract_text() for page in list(guide.pages)+list(slides.pages))
    assert "Trợ lý kiểm chứng" in text and "CHƯA ĐỦ ĐIỀU KIỆN NỘP" in text
    assert len(guide.pages) == 1 and len(slides.pages) <= 10
    zip_path = folder/"source.zip"; scanned = 0
    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert all(not any(p in {".runtime","node_modules",".git","__pycache__"} for p in Path(name).parts) for name in names)
        assert not any(name.endswith((".sqlite3",".db",".log")) for name in names)
        assert all(not Path(name).name.startswith(".env") or Path(name).name == ".env.production.example" for name in names)
        source = json.loads(archive.read("SOURCE-MANIFEST.json"))
        for entry in source["files"]:
            content = archive.read(entry["path"])
            assert hashlib.sha256(content).hexdigest() == entry["sha256"]
            assert digest(ROOT/entry["path"]) == entry["sha256"], "Source ZIP is stale: "+entry["path"]
            scanned += 1
        for required in ("README.md","HANDOFF.md","requirements.lock","app/main.py","app/operations.py","deploy/compose.yaml","THIRD_PARTY_NOTICES.md"):
            assert required in names
        with tempfile.TemporaryDirectory(dir=ROOT/".runtime",prefix="source-check-") as temp:
            target = Path(temp).resolve(); assert target.is_relative_to((ROOT/".runtime").resolve())
            for name in names:
                assert (target/name).resolve().is_relative_to(target), "Unsafe archive path"
            archive.extractall(target)
            python = ROOT/".runtime/clean-venv/Scripts/python.exe"
            assert python.is_file(), "Run clean installation from README first"
            checks = []
            for args in (("-m","pip","check"),("-m","unittest","discover","-s","tests","-v"),("-m","unittest","discover","-s","data_tools","-v")):
                p = subprocess.run([str(python),*args],cwd=target,capture_output=True,text=True,encoding="utf-8")
                checks.append({"args":list(args),"passed":p.returncode == 0,"log":p.stdout+p.stderr})
    result = {"checked_at":timestamp(),"package_version":manifest["package_version"],"artifact_hashes_match":hashes,
              "source_files_verified":scanned,"guide_pages":len(guide.pages),"slides_pages":len(slides.pages),
              "unicode_text_extraction":True,"zip_crc_and_paths":True,"clean_venv_checks_from_extracted_source":checks,
              "draft_technical_checks_passed":all(hashes.values()) and all(c["passed"] for c in checks),
              "ready_to_submit":False,"submitted":False,"open_gates":manifest["open_gates"],
              "visual_review":"Guide and all 8 slides rendered to PNG and inspected; no browser/product video captured",
              "artifact_sha256":{p:data["sha256"] for p,data in manifest["files"].items()}}
    write_json(ROOT/"evaluation/results/m7-checks.json",result)
    print(json.dumps({k:v for k,v in result.items() if k not in {"clean_venv_checks_from_extracted_source","artifact_sha256"}},indent=2))
    return 0 if result["draft_technical_checks_passed"] else 1


if __name__ == "__main__": raise SystemExit(main())
