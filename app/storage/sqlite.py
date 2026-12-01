"""One durable local SQLite store with CAS, cache and an atomic global cost ledger."""
import hashlib
import hmac
import json
import sqlite3
import uuid
from copy import deepcopy
from contextlib import contextmanager
from pathlib import Path

from app.extraction.models import CallRecord, ExtractionError


class ConflictError(Exception):
    pass


class AuthorizationError(Exception):
    pass


class SQLiteStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, version INTEGER NOT NULL, document TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS access_tokens(project_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS extraction_cache(key TEXT PRIMARY KEY, draft TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS calls(id TEXT PRIMARY KEY, provider TEXT, model TEXT, model_result INTEGER,
              prompt_hash TEXT, status TEXT, latency_ms INTEGER, input_tokens INTEGER, output_tokens INTEGER,
              charge_microusd INTEGER, usage_known INTEGER);
            """)
            from app.revision_history import initialize_history
            initialize_history(db)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def get(self, project_id):
        with self.connect() as db:
            row = db.execute("SELECT version,document FROM projects WHERE id=?", (project_id,)).fetchone()
        return json.loads(row["document"]) | {"version": row["version"]} if row else None

    def put(self, project_id, document, *, expected_version):
        version = expected_version + 1
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            from app.access_control import commit_identity, attribute_audit
            actor = commit_identity(db, project_id)
            row = db.execute("SELECT version,document FROM projects WHERE id=?", (project_id,)).fetchone()
            if (row[0] if row else 0) != expected_version:
                raise ConflictError("stale_project_version")
            if row:
                previous = json.loads(row["document"])
                for key in ("references", "candidates", "runs", "sources", "audit"):
                    before = previous.get(key, [])
                    if document.get(key, [])[:len(before)] != before:
                        raise ConflictError("immutable_" + key + "_history")
                attribute_audit(document, len(previous.get('audit',[])), actor)
            payload = json.dumps(document | {"version": version}, ensure_ascii=False, allow_nan=False)
            from app.revision_history import record_revision
            record_revision(db,'business',project_id,previous if row else None,document | {'version':version})
            db.execute("INSERT INTO projects VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,document=excluded.document",
                       (project_id, version, payload))
        return version

    def set_token(self, project_id, token):
        with self.connect() as db:
            db.execute("INSERT INTO access_tokens VALUES(?,?)", (project_id, hashlib.sha256(token.encode()).hexdigest()))

    def create_sales_import(self, project_id, document, *, token, payload_hash, compatible_payload_hashes=()):
        """One transaction for records, receipt and authorization; replay never mutates."""
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        payload = json.dumps(document | {"version": 1}, ensure_ascii=False, allow_nan=False)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT document FROM projects WHERE id=?", (project_id,)).fetchone()
            if row:
                auth = db.execute("SELECT token_hash FROM access_tokens WHERE project_id=?", (project_id,)).fetchone()
                previous = json.loads(row[0])
                if not auth or not hmac.compare_digest(auth[0], token_hash):
                    raise ConflictError("import_identity_conflict")
                if previous.get("import_receipt", {}).get("payload_hash") not in (payload_hash,*compatible_payload_hashes):
                    raise ConflictError("import_key_payload_conflict")
                return False
            db.execute("INSERT INTO projects VALUES(?,?,?)", (project_id, 1, payload))
            db.execute("INSERT INTO access_tokens VALUES(?,?)", (project_id, token_hash))
            from app.revision_history import record_revision
            record_revision(db,'business',project_id,None,document | {'version':1})
            if db.execute("SELECT document FROM projects WHERE id=?", (project_id,)).fetchone()[0] != payload:
                raise RuntimeError("import_readback_failed")
        return True

    def migrate_sales(self, document, original, *, expected_version):
        """Backup and CAS migration commit together, with readback before commit."""
        from app.sales.workflow import digest
        backup = json.dumps(original, ensure_ascii=False, allow_nan=False)
        payload = json.dumps(document | {"version": expected_version + 1}, ensure_ascii=False, allow_nan=False)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT version,document FROM projects WHERE id=?", (document["id"],)).fetchone()
            if not row or row[0] != expected_version or digest(json.loads(row[1])) != digest(original):
                raise ConflictError("stale_workspace_version")
            db.execute("CREATE TABLE IF NOT EXISTS sales_migration_backups(workspace_id TEXT, version INTEGER, sha256 TEXT, document TEXT, PRIMARY KEY(workspace_id,version))")
            db.execute("INSERT INTO sales_migration_backups VALUES(?,?,?,?)", (document["id"], expected_version, digest(original), backup))
            db.execute("UPDATE projects SET version=?,document=? WHERE id=?", (expected_version + 1, payload, document["id"]))
            from app.revision_history import record_revision
            record_revision(db,'business',document['id'],original,document | {'version':expected_version+1})
            saved = db.execute("SELECT document FROM projects WHERE id=?", (document["id"],)).fetchone()[0]
            copied = db.execute("SELECT document FROM sales_migration_backups WHERE workspace_id=? AND version=?", (document["id"], expected_version)).fetchone()[0]
            if saved != payload or copied != backup:
                raise RuntimeError("migration_readback_failed")
        return digest(original)

    def authorized(self, project_id, token):
        from app.access_control import identity
        with self.connect() as db:
            return identity(db, project_id, token) is not None

    def atomic_sales(self, project_id, *, token, operation):
        """Auth/read/revalidate/order/receipt/audit under one SQLite write lock."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            from app.access_control import identity, commit_identity, attribute_audit
            if identity(db, project_id, token) is None:
                raise AuthorizationError('workspace_not_found')
            actor = commit_identity(db, project_id)
            row=db.execute('SELECT version,document FROM projects WHERE id=?',(project_id,)).fetchone()
            if not row:raise AuthorizationError('workspace_not_found')
            data=json.loads(row['document'])|{'version':row['version']}
            original_document=deepcopy(data)
            original_audit=deepcopy(data.get('audit',[]))
            result,changed=operation(data)
            if changed:
                if data.get('audit',[])[:len(original_audit)]!=original_audit:raise ConflictError('immutable_audit_history')
                attribute_audit(data, len(original_audit), actor)
                version=row['version']+1
                payload=json.dumps(data|{'version':version},ensure_ascii=False,allow_nan=False)
                from app.revision_history import record_revision
                record_revision(db,'business',project_id,original_document,data | {'version':version})
                db.execute('UPDATE projects SET version=?,document=? WHERE id=?',(version,payload,project_id))
                result['version']=version
            else:result['version']=row['version']
        return result

    def cached(self, key):
        with self.connect() as db:
            row = db.execute("SELECT draft FROM extraction_cache WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def cache(self, key, draft):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO extraction_cache VALUES(?,?)", (key, json.dumps(draft, ensure_ascii=False)))

    def reserve(self, *, provider, model, model_result, prompt_hash, maximum_microusd, budget_microusd=5_000_000):
        call_id = "call_" + uuid.uuid4().hex
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            spent = db.execute("SELECT COALESCE(SUM(charge_microusd),0) FROM calls").fetchone()[0]
            if spent + maximum_microusd > min(budget_microusd, 5_000_000):
                raise ExtractionError("global_api_budget_exhausted")
            db.execute("INSERT INTO calls VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                       (call_id, provider, model, int(model_result), prompt_hash, "reserved", 0, None, None, maximum_microusd, 0))
        return call_id

    def settle(self, call_id, *, status, latency_ms, input_tokens=None, output_tokens=None, actual_microusd=None):
        with self.connect() as db:
            if actual_microusd is None:
                db.execute("UPDATE calls SET status=?,latency_ms=? WHERE id=?", (status, latency_ms, call_id))
            else:
                db.execute("UPDATE calls SET status=?,latency_ms=?,input_tokens=?,output_tokens=?,charge_microusd=?,usage_known=1 WHERE id=?",
                           (status, latency_ms, input_tokens, output_tokens, actual_microusd, call_id))
        return self.call(call_id)

    def call(self, call_id):
        with self.connect() as db:
            row = dict(db.execute("SELECT * FROM calls WHERE id=?", (call_id,)).fetchone())
        row["model_result"], row["usage_known"] = bool(row["model_result"]), bool(row["usage_known"])
        return CallRecord.model_validate(row)

    def budget(self):
        with self.connect() as db:
            row = db.execute("SELECT COALESCE(SUM(charge_microusd),0),COUNT(*) FROM calls").fetchone()
        return {"limit_microusd": 5_000_000, "charged_or_reserved_microusd": row[0], "calls": row[1]}
