"""Allowlisted input adapters. This module never opens labels, recipes or review queues."""
from copy import deepcopy
import json
from pathlib import Path

from app.sales.workflow import VERSION, digest, validate_workflow

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_TIME = "2026-11-27T10:00:00+07:00"


def value(raw, source_id, locator):
    return {"value": raw, "status": "unknown" if raw is None else "known",
            "evidence": [{"source_id": source_id, "locator": locator}],
            "review": {"status": "pending", "reviewer": None, "reviewed_at": None}}


def record(rid, shop_id, source, origin="synthetic"):
    return {"id": rid, "shop_id": shop_id, "origin": origin, "source_ids": [source]}


def empty_workflow(dataset_id, shop, sources):
    return {"schema_version": VERSION, "dataset_id": dataset_id, "shop": shop, "sources": sources,
            **{key: [] for key in ("facts", "offers", "policies", "shipping", "promotions", "customers",
                                  "conversations", "profiles", "quotes", "orders", "cases", "tasks")}}


def starter_bundle():
    base = ROOT / "data/sales"
    names = {"shop": "shop.json", "team_demo_spec": "catalog.json", "customers": "customers.json",
             "shipping": "shipping.json", "promotions": "promotions.json", "orders": "historical-orders.json",
             "conversations": "conversations.json"}
    inputs = {}
    sources = []
    for sid, filename in names.items():
        path = base / "starter-v1/inputs" / filename
        raw = path.read_bytes()
        inputs[sid] = json.loads(raw)
        import hashlib
        sources.append({"id": sid, "origin": "synthetic", "locator": "data/sales/starter-v1/inputs/" + filename,
                        "sha256": hashlib.sha256(raw).hexdigest(), "observed_at": FIXTURE_TIME})
    s = inputs["shop"]
    shop_id = s["id"]
    shop = record(shop_id, shop_id, "shop") | {"name": s["name"], "currency": s["currency"],
            "prices_include_tax": value(s["all_prices_include_tax"], "shop", "all_prices_include_tax"),
            "other_charges_vnd": value(s["other_charges_vnd"], "shop", "other_charges_vnd")}
    out = empty_workflow("sales-starter-v1", shop, sources)
    for p in inputs["team_demo_spec"]:
        attrs = {"category": p["category"], "description": p["description"], **p["facts"]}
        out["facts"].append(record(p["id"], shop_id, p["source_id"]) | {
            "entity_type": "product", "name": p["name"],
            "attributes": {key: value(v, p["source_id"], p["id"] + "." + key) for key, v in attrs.items()}})
        out["offers"].append(record("offer_" + p["id"], shop_id, p["source_id"]) | {
            "product_id": p["id"], "version": p["offer_version"], "branch_id": "demo_branch",
            "stock_basis": "sellable", "observed_at": p["observed_at"], "active": p["active"],
            "price_vnd": value(p["price_vnd"], p["source_id"], p["id"] + ".price_vnd"),
            "stock": value(p["stock"], p["source_id"], p["id"] + ".stock")})
    for d in s["devices"]:
        out["facts"].append(record(d["id"], shop_id, "shop") | {"entity_type": "device", "name": d["id"],
            "attributes": {"connector": value(d["connector"], "shop", "devices." + d["id"])}})
    for p in s["policies"]:
        out["policies"].append(record(p["id"], shop_id, "shop") | {"version": int(p["id"].rsplit("_v", 1)[1]),
            "topic": p["id"].rsplit("_v", 1)[0], "text": p["text"],
            "effective_from": p.get("effective_from"), "effective_to": p.get("effective_to")})
    for z in inputs["shipping"]:
        out["shipping"].append(record(z["id"], shop_id, "shipping") | {"version": 1,
            "policy_id": "shipping_v1", "fee_vnd": value(z["fee_vnd"], "shipping", z["id"] + ".fee_vnd")})
    for p in inputs["promotions"]:
        out["promotions"].append(record(p["id"], shop_id, "promotions") | {
            "version": 1, "basis": "items_subtotal", "spec": p["spec"]})
    for c in inputs["customers"]:
        out["customers"].append(record(c["id"], shop_id, "customers") | {
            "name": c["name"], "phone": c["phone"], "email": c["email"],
            "can_contact": value(c["can_contact"], "customers", c["id"] + ".can_contact")})
    for c in inputs["conversations"]:
        out["conversations"].append(record(c["id"], c["shop_id"], "conversations") | {
            "customer_id": c["customer_id"], "order_id": c["order_id"], "messages": [
                {"id": m["id"], "at": m["at"], "role": m["sender"], "text": m["text"]} for m in c["messages"]]})
    for o in inputs["orders"]:
        out["orders"].append(record(o["id"], shop_id, "orders") | {
            "customer_id": o["customer_id"], "kind": "historical_synthetic", "created_at": o["created_at"],
            "status": o["status"], "quote_id": None, "policy_id": o["policy_id"], "lines": o["lines"],
            "payment_status": o["payment_status"], "stock_reserved": o["stock_reserved"], "events": o["events"]})
    registry = json.loads((base / "source-registry.json").read_text(encoding="utf-8"))
    refs = json.loads((base / "reference-facts.json").read_text(encoding="utf-8"))
    for src in registry["sources"]:
        out["sources"].append({"id": src["id"], "origin": "public", "locator": src["url"] + " | " + src["scope"],
            "sha256": None, "observed_at": FIXTURE_TIME})
    for kind, rows in (("product", refs["products"]), ("device", refs["devices"])):
        for p in rows:
            out["facts"].append(record(p["id"], shop_id, p["source_id"], "public") | {
                "entity_type": kind, "name": p["name"], "restrictions": p.get("restrictions", []),
                "attributes": {key: value(v, p["source_id"], p["source_locator"] + ":" + key)
                               for key, v in (p["facts"] | p.get("not_stated", {})).items()}})
    return out


def legacy_workflow(workspace):
    """Read-only projection. Missing stock basis/time/review never become verified."""
    sid, wid = "legacy_workspace", workspace["id"]
    source = {"id": sid, "origin": "legacy", "locator": "sales-workspace-0.1:" + wid,
              "sha256": digest(workspace), "observed_at": None}
    shop = record(wid, wid, sid, "legacy") | {"name": workspace["name"], "currency": "VND",
            "prices_include_tax": value(None, sid, "tax_not_recorded"),
            "other_charges_vnd": value(None, sid, "fees_not_recorded")}
    out = empty_workflow("legacy-" + digest(wid)[:16], shop, [source])
    for p in workspace["products"]:
        attrs = {k: p[k] for k in ("category", "description", "source_note")}
        out["facts"].append(record(p["id"], wid, sid, "legacy") | {"entity_type": "product", "name": p["name"],
            "attributes": {k: value(v, sid, p["id"] + "." + k) for k, v in attrs.items()}})
        out["offers"].append(record("legacy_" + p["id"], wid, sid, "legacy") | {
            "product_id": p["id"], "version": max(1, workspace["catalog_version"]), "branch_id": "unknown",
            "stock_basis": "unknown", "observed_at": None, "active": p["active"],
            "price_vnd": value(p["price_vnd"], sid, p["id"] + ".price_vnd"),
            "stock": value(p["stock"], sid, p["id"] + ".stock")})
    for topic, text in workspace["policies"].items():
        out["policies"].append(record("legacy_" + topic, wid, sid, "legacy") | {"version": 1, "topic": topic,
            "text": text, "effective_from": None, "effective_to": None})
    for c in workspace["customers"]:
        out["customers"].append(record(c["id"], wid, sid, "legacy") | {"name": c["name"], "phone": c["phone"],
            "email": c["email"], "can_contact": value(c["can_contact"], sid, c["id"] + ".can_contact")})
    # Old drafts/followups/orders have insufficient conversation/quote evidence. They stay
    # verbatim in the outer workspace + backup, never synthesized into confirmed 0.2 objects.
    return out


def workflow_view(workspace):
    return deepcopy(workspace["workflow"]) if "workflow" in workspace else legacy_workflow(workspace)


def legacy_projection(workflow):
    """Read-only compatibility fields for catalog browsing; never an order gateway."""
    facts = {f["id"]: f for f in workflow["facts"]}
    products = []
    for offer in workflow["offers"]:
        fact = facts[offer["product_id"]]
        attr = fact["attributes"]
        products.append({"id": fact["id"], "name": fact["name"], "category": attr.get("category", {}).get("value") or "",
            "description": attr.get("description", {}).get("value") or "", "price_vnd": offer["price_vnd"]["value"],
            "stock": offer["stock"]["value"], "active": offer["active"],
            "source_note": offer["origin"] + "; review=" + offer["review"]["status"]})
    return {"products": products, "customers": [{"id": c["id"], "name": c["name"],
             "phone": c["phone"], "email": c["email"], "notes": "", "can_contact": c["can_contact"]["value"]}
             for c in workflow["customers"]], "policies": {"shipping": "", "returns": "", "warranty": ""}}


def checked_bundle(raw):
    normalized, errors = validate_workflow(raw)
    if errors:
        raise ValueError(errors)
    return normalized
