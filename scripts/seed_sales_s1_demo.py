"""Reproducible persistent demo import via CLI. Private access stays in .runtime."""
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.sales.data_adapter import starter_bundle
from app.sales.importer import preview
from app.storage.sqlite import SQLiteStore


def has_label(obj):
    if isinstance(obj,dict):
        return any(k in {"labels","expected","design_case","expected_slots","required_actions"} or has_label(v) for k,v in obj.items())
    return isinstance(obj,list) and any(has_label(v) for v in obj)


def main():
    checked=preview(starter_bundle())
    args=[sys.executable,"-m","app.sales.import_cli","commit","--db",".runtime/sales-s1-demo.sqlite3",
          "--access",".runtime/sales-s1-demo-access.json","--preview-digest",checked["digest"]]
    first=json.loads(subprocess.check_output(args,cwd=ROOT,text=True))
    repeat=json.loads(subprocess.check_output(args,cwd=ROOT,text=True))
    access=json.loads((ROOT/".runtime/sales-s1-demo-access.json").read_text(encoding="utf-8"))
    workspace=SQLiteStore(ROOT/".runtime/sales-s1-demo.sqlite3").get(access["workspace_id"])
    result={"database":".runtime/sales-s1-demo.sqlite3","first":first,"repeat":repeat,
        "readback_counts":{k:len(v) for k,v in workspace["workflow"].items() if isinstance(v,list)},
        "labels_in_runtime":has_label(workspace),"human_approved_records":0,"real_model_calls":0}
    assert repeat["replayed"] and first["workspace_id"]==repeat["workspace_id"] and not result["labels_in_runtime"]
    out=ROOT/"evaluation/results/sales-workflow/s1-demo-import.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
