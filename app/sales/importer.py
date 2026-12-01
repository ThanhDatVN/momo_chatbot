"""Preview without store access; atomic create-only import into a fresh demo workspace."""
import hashlib
from copy import deepcopy

from app.sales.data_adapter import legacy_projection
from app.sales.workflow import VERSION, digest, validate_workflow
from app.services.projects import now
from app.storage.sqlite import ConflictError


def pre_s5_bundle(bundle):
    compatible=deepcopy(bundle)
    if compatible.get('quote_mutations')==[]:compatible.pop('quote_mutations')
    return compatible


def pre_s4_bundle(bundle):
    """S3 fingerprint before empty care defaults. Never strip nonempty input."""
    compatible=pre_s5_bundle(bundle)
    for key in ('care_idempotency','gaps'):
        if compatible.get(key)==[]:compatible.pop(key)
    for order in compatible['orders']:
        if order.get('purchase_policy_snapshots')==[]:order.pop('purchase_policy_snapshots')
        for event in order['events']:
            for key in ('id','recorded_at','actor','note','source_id'):
                if event.get(key) is None:event.pop(key,None)
            if event.get('origin')=='unknown':event.pop('origin')
    return compatible


def pre_s3_bundle(bundle):
    compatible=pre_s4_bundle(bundle)
    for key in ('quote_contexts','quote_confirmations','quote_idempotency'):
        if compatible.get(key)==[]:compatible.pop(key)
    for order in compatible['orders']:
        if order.get('payable_vnd') is None:order.pop('payable_vnd',None)
    return compatible


def pre_s2_digest(bundle):
    """S1's 0.2 fingerprint before additive, empty S2 defaults existed."""
    compatible=pre_s3_bundle(bundle)
    if compatible.get('recommendations')==[]:compatible.pop('recommendations')
    for conv in compatible['conversations']:
        for message in conv['messages']:
            for key in ('source_id','received_at','request_hash','confirmed_updates','proposal_updates'):
                if message.get(key) is None or message.get(key)=={}:message.pop(key,None)
    return digest(compatible)


def preview(raw):
    bundle, errors = validate_workflow(raw)
    if errors:
        return {"valid": False, "errors": errors, "writes": 0}
    if bundle["shop"]["origin"] != "synthetic":
        return {"valid": False, "errors": [{"path": "shop.origin", "code": "demo_requires_synthetic_shop",
                "message": "Shop imports require a separate owner-approved workflow; demo must be synthetic."}], "writes": 0}
    derived = [key for key in ("profiles", "quotes", "cases", "tasks", "recommendations",'quote_contexts','quote_confirmations','quote_idempotency','care_idempotency','quote_mutations','gaps') if bundle[key]]
    if derived:
        return {"valid": False, "errors": [{"path": key,"code":"derived_records_require_service",
                "message":"S2-S4 must create derived records from runtime inputs."} for key in derived],"writes":0}
    for i,order in enumerate(bundle['orders']):
        if order['kind']=='quote_draft' or order['quote_id'] is not None or order['quote_snapshot'] is not None or order['confirmed_at'] is not None:
            return {'valid':False,'writes':0,'errors':[{'path':f'orders.{i}',
                'code':'quote_order_requires_atomic_confirmation','message':'Quote draft orders must be confirmed by the quote service.'}]}
    for i,conversation in enumerate(bundle['conversations']):
        for j,message in enumerate(conversation['messages']):
            if message['proposal_updates'] is not None:
                return {'valid':False,'writes':0,'errors':[{'path':f'conversations.{i}.messages.{j}.proposal_updates',
                    'code':'server_proposal_requires_service','message':'Accepted model proposals cannot be supplied through import.'}]}
    return {"valid": True, "errors": [], "writes": 0, "digest": digest(bundle), "bundle": bundle,
            "counts": {k: len(v) for k, v in bundle.items() if isinstance(v, list)},
            "warnings": ["Demo synthetic; pending review is retained.",
                         "Profiles, quotes, cases and task services belong to S2-S4.",
                         "No inventory reservation, payment or outbound sending."]}


def commit(store, raw, *, name, import_key, token, preview_digest):
    result = preview(raw)
    if not result["valid"]:
        return result
    if preview_digest != result["digest"]:
        raise ConflictError("preview_changed")
    # Caller-generated Bearer secret scopes idempotency. No supplied target workspace ID.
    wid = "sales_import_" + hashlib.sha256((import_key + ":" + token).encode()).hexdigest()[:32]
    payload_hash = digest({"bundle_digest": result["digest"], "name": name})
    workflow = result["bundle"]
    document = {"id": wid, "kind": "sales", "schema_version": VERSION, "name": name, "demo": True,
        "version": 0, "catalog_version": 1, "workflow": workflow,
        "drafts": [], "orders": [], "followups": [], "audit": [{"kind": "import_demo", "at": now(), "actor": "workspace_user"}],
        "business_versions": {"catalog": 1, "policy": 1, "profiles": 0},
        "import_receipt": {"key_sha256": digest(import_key), "bundle_digest": result["digest"], "payload_hash": payload_hash},
        **legacy_projection(workflow)}
    compatible_hash=digest({'bundle_digest':pre_s2_digest(workflow),'name':name})
    s2_hash=digest({'bundle_digest':digest(pre_s3_bundle(workflow)),'name':name})
    s3_hash=digest({'bundle_digest':digest(pre_s4_bundle(workflow)),'name':name})
    s4_hash=digest({'bundle_digest':digest(pre_s5_bundle(workflow)),'name':name})
    created = store.create_sales_import(wid, document, token=token, payload_hash=payload_hash,
                                      compatible_payload_hashes=(compatible_hash,s2_hash,s3_hash,s4_hash))
    return {"valid": True, "created": created, "replayed": not created, "workspace_id": wid,
            "bundle_digest": result["digest"], "counts": result["counts"]}


def migrate(store, workspace, *, expected_version):
    from app.sales.data_adapter import legacy_workflow
    if workspace.get("schema_version") == VERSION:
        return {"migrated": False, "already_current": True, "workspace_id": workspace["id"]}
    if workspace["version"] != expected_version:
        raise ConflictError("stale_workspace_version")
    original = deepcopy(workspace)
    workflow, errors = validate_workflow(legacy_workflow(original))
    if errors:
        return {"migrated": False, "errors": errors}
    document = deepcopy(original)
    document.update(schema_version=VERSION, workflow=workflow,
                    business_versions={"catalog": max(1, original["catalog_version"]), "policy": 1, "profiles": 0})
    document["audit"].append({"kind": "migrate_sales_0.2", "at": now(), "actor": "workspace_user"})
    backup_hash = store.migrate_sales(document, original, expected_version=expected_version)
    return {"migrated": True, "workspace_id": original["id"], "backup_sha256": backup_hash,
            "legacy_orders": len(original["orders"]), "legacy_followups": len(original["followups"])}
