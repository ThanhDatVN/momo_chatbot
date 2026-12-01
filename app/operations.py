"""Offline operator backup/status; never print project documents, tokens or env values."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from contextlib import closing


def recovery_hold_active(store):
    with store.connect() as db:
        return bool(db.execute("SELECT 1 FROM calls WHERE provider='recovery_hold' AND status='recovery_hold_not_billing' LIMIT 1").fetchone())


def verify_database(source):
    """Read-only Sales graph verification; never return private record IDs or text."""
    source = Path(source).resolve()
    if not source.is_file():
        raise ValueError('existing_source_required')
    from app.sales.workflow import validate_workflow
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('database_integrity_failed')
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'projects', 'access_tokens', 'extraction_cache', 'calls'} <= tables:
            raise ValueError('not_a_promotion_database')
        counts = {'sales_workspaces': 0, 'legacy_sales_workspaces': 0, 'other_projects': 0}
        rows = db.execute('SELECT id,version,document FROM projects').fetchall()
        for wid, version, raw in rows:
            try:
                document = json.loads(raw)
            except (ValueError, TypeError):
                raise ValueError('invalid_project_document') from None
            if not isinstance(document, dict) or document.get('id') != wid or document.get('version') != version:
                raise ValueError('project_identity_or_version_mismatch')
            if document.get('kind') == 'sales' and 'workflow' in document:
                if validate_workflow(document['workflow'])[1]:
                    raise ValueError('invalid_sales_workflow')
                counts['sales_workspaces'] += 1
            elif document.get('kind') == 'sales':
                counts['legacy_sales_workspaces'] += 1
            else:
                counts['other_projects'] += 1
        missing = db.execute('SELECT COUNT(*) FROM projects p LEFT JOIN access_tokens a ON p.id=a.project_id WHERE a.project_id IS NULL').fetchone()[0]
        orphaned = db.execute('SELECT COUNT(*) FROM access_tokens a LEFT JOIN projects p ON a.project_id=p.id WHERE p.id IS NULL').fetchone()[0]
        if missing or orphaned:
            raise ValueError('database_authorization_join_invalid')
        quota_count = 0
        if 'http_quotas' in tables:
            quota_count = db.execute('SELECT COUNT(*) FROM http_quotas').fetchone()[0]
            if db.execute('SELECT COUNT(*) FROM http_quotas WHERE used<1 OR expires_at<0 OR length(key)!=64').fetchone()[0]:
                raise ValueError('invalid_http_quota_state')
        spend = db.execute('SELECT COALESCE(SUM(charge_microusd),0) FROM calls').fetchone()[0]
        from app.revision_history import verify_history, HistoryError
        try: history = verify_history(db)
        except HistoryError: raise ValueError('invalid_revision_history') from None
        from app.sales.ai_service import verify_ai_requests
        ai=verify_ai_requests(db)
        access_count = 0
        if 'sales_access' in tables:
            from app.access_control import validate_access
            for wid, version, raw in db.execute('SELECT workspace_id,version,document FROM sales_access'):
                row = db.execute('SELECT document FROM projects WHERE id=?',(wid,)).fetchone()
                if not row or json.loads(row[0]).get('kind') != 'sales': raise ValueError('access_workspace_join_invalid')
                validate_access(json.loads(raw),wid,version);access_count += 1
    return {'format': 'sales-runtime-verification-1', 'integrity': 'ok', 'projects': len(rows),
            **counts, 'authorization_joins': 'ok', 'sales_graphs': 'ok', 'http_quota_buckets': quota_count,
            'charged_or_reserved_microusd': spend, 'managed_workspaces': access_count, **history, **ai}


def backup_database(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_file() or source == destination:
        raise ValueError("existing_source_and_distinct_destination_required")
    destination.parent.mkdir(parents=True,exist_ok=True)
    # Refuse overwrites; restore into a new path only after stopping the service.
    with destination.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as original:
            with closing(sqlite3.connect(destination)) as copy:
                original.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("backup_integrity_failed")
                tables = {r[0] for r in copy.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not {"projects","access_tokens","extraction_cache","calls"} <= tables:
                    raise ValueError("not_a_promotion_database")
        verified = verify_database(destination)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return {**verified,
            "sha256":hashlib.sha256(destination.read_bytes()).hexdigest(),"bytes":destination.stat().st_size}


def restore_database(source, destination):
    result = backup_database(source, destination)
    destination = Path(destination).resolve()
    try:
        # A snapshot cannot account for paid calls made AFTER it was taken.
        from app.storage.sqlite import SQLiteStore
        store = SQLiteStore(destination)
        remaining = max(0, 5_000_000 - store.budget()['charged_or_reserved_microusd'])
        # Keep a marker even when the snapshot already exhausted its local budget.
        hold = store.reserve(provider='recovery_hold', model='not_a_model_call', model_result=False,
            prompt_hash='offline_restore_reconciliation_required', maximum_microusd=remaining)
        store.settle(hold, status='recovery_hold_not_billing', latency_ms=0)
        from app.access_recovery import lock_restored_access
        access_locked = lock_restored_access(store)
        result.update(verify_database(destination), recovery_budget_hold=True,
                      managed_access_locked=access_locked,
                      sha256=hashlib.sha256(destination.read_bytes()).hexdigest(), bytes=destination.stat().st_size)
    except Exception:
        # Only this call's new file is removed; existing paths fail before this block.
        destination.unlink(missing_ok=True)
        raise
    return result


def main():
    parser = argparse.ArgumentParser(description="Private SQLite backup and restore-to-new-file; never reset the API ledger")
    parser.add_argument("command",choices=("backup","restore","verify"))
    parser.add_argument("--source",type=Path,default=Path(os.getenv("PROMOTION_DB",".runtime/promotion.sqlite3")))
    parser.add_argument("--destination",type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'verify':
            result = verify_database(args.source)
        else:
            if args.destination is None:
                raise ValueError('new_destination_required')
            operation = restore_database if args.command == 'restore' else backup_database
            result = operation(args.source, args.destination)
        print(json.dumps(result,indent=2))
    except (ValueError,OSError,sqlite3.Error):
        print(json.dumps({"error":"backup_or_restore_failed","note":"Verify private paths, source integrity, stopped service for restore, and a NEW destination; existing files are never overwritten"}))
        return 1
    return 0


if __name__ == "__main__": raise SystemExit(main())
