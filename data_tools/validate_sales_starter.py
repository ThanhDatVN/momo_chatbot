"""Independent DATA validation. Does not approve business labels or run the sales UI."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, ROUND_FLOOR
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "sales"
PACK = BASE / "starter-v1"


def read(name):
    return json.loads((PACK / name).read_text(encoding="utf-8"))


def decimal_expected(case):
    """Separate Decimal implementation of the fixed fixture conventions."""
    missing_price = any(line["unit_price_vnd"] is None for line in case["lines"])
    if missing_price:
        return {"status":"needs_clarification","subtotal_vnd":None,"discount_vnd":None,
                "payable_vnd":None,"reasons":["price_unknown"]}
    amount = sum((Decimal(x["unit_price_vnd"]) * Decimal(x["quantity"]) for x in case["lines"]), Decimal(0))
    reasons = []
    known_shortage = [x for x in case["lines"] if x["stock"] is not None and x["stock"] < x["quantity"]]
    if known_shortage: reasons.append("insufficient_stock")
    if any(x["stock"] is None for x in case["lines"]): reasons.append("stock_unknown")
    reward = Decimal(0)
    spec = case["promotion"]
    if spec is not None:
        ctx = case["context"]
        threshold_ok = amount >= Decimal(spec["min_amount_vnd"])
        time_ok = datetime.fromisoformat(case["at"]) >= datetime.fromisoformat(spec["start_at"]) and datetime.fromisoformat(case["at"]) < datetime.fromisoformat(spec["end_at_exclusive"])
        flags = [ctx["flags"].get(f["key"]) for f in spec["required_flags"]]
        definite_fail = not threshold_ok or not time_ok or ctx["uses_before"] >= spec["max_uses"] or any(v is False for v in flags)
        if not definite_fail:
            if any(v is None for v in flags):
                reward = None; reasons.append("promotion_flag_unknown")
            elif spec["reward_kind"] == "fixed":
                reward = min(amount, Decimal(spec["fixed_amount_vnd"]))
            else:
                raw = amount * Decimal(spec["rate_bps"]) / Decimal(10000)
                if raw != raw.to_integral_value() and spec["rounding"] is None:
                    reward = None; reasons.append("rounding_unknown")
                else:
                    rounding = ROUND_HALF_UP if spec["rounding"] == "HALF_UP" else ROUND_FLOOR
                    reward = min(amount, Decimal(spec["cap_vnd"]), raw.quantize(Decimal(1), rounding=rounding))
    shipping = case["shipping_fee_vnd"]
    if shipping is None: reasons.append("shipping_unknown")
    total = None if shipping is None or reward is None else amount - reward + Decimal(shipping)
    if total is not None and case["budget_vnd"] is not None and total > Decimal(case["budget_vnd"]):
        reasons.append("hard_budget_exceeded")
    if "insufficient_stock" in reasons or "hard_budget_exceeded" in reasons:
        status = "blocked"
    elif reasons:
        status = "needs_clarification"
    else:
        status = "ready_for_draft"
    if datetime.fromisoformat(case["expires_at"]) <= datetime.fromisoformat(case["at"]):
        status = "stale"; reasons.append("quote_expired")
    return {"status":status,"subtotal_vnd":int(amount),"discount_vnd":None if reward is None else int(reward),
            "payable_vnd":None if total is None else int(total),"reasons":reasons}


def main():
    errors = []
    def check(ok, message):
        if not ok: errors.append(message)
    manifest = read("manifest.json")
    for name, meta in manifest["files"].items():
        path = (PACK / name).resolve()
        check(path.is_relative_to(PACK.resolve()), "manifest path escapes starter")
        raw = path.read_bytes()
        check(len(raw) == meta["bytes"] and sha256(raw).hexdigest() == meta["sha256"], "hash: " + name)
    check(manifest["generator_sha256"] == sha256((ROOT/"data_tools/build_sales_starter.py").read_bytes()).hexdigest(), "generator fingerprint")
    for name, expected_hash in manifest["reference_note_hashes"].items():
        check(sha256((BASE/name).read_bytes()).hexdigest() == expected_hash, "source-note fingerprint: " + name)
    sources = json.loads((BASE/"source-registry.json").read_text(encoding="utf-8"))
    refs = json.loads((BASE/"reference-facts.json").read_text(encoding="utf-8"))
    source_ids = {s["id"] for s in sources["sources"]}
    check(len(source_ids) == len(sources["sources"]), "duplicate public source IDs")
    check(refs["review_status"] == "pending_human_review" and refs["reviewer"] is None, "reference review was altered")
    for item in refs["products"] + refs["devices"]:
        check(item["source_id"] in source_ids, "reference source missing")
    catalog, shop = read("inputs/catalog.json"), read("inputs/shop.json")
    skus = {p["id"] for p in catalog}
    check(len(skus) == len(catalog), "duplicate SKU")
    devices = {d["id"] for d in shop["devices"]}
    for p in catalog:
        check(p["origin"] == "team_authored_synthetic", "demo origin")
        check(p["facts"].get("fixture_device") in devices | {None}, "fixture device missing")
    customers = read("inputs/customers.json")
    check(all(c["phone"] is None and c["email"] is None for c in customers), "starter must not contain contacts")
    customer_ids = {c["id"] for c in customers}
    orders = read("inputs/historical-orders.json")
    order_ids = {o["id"] for o in orders}
    policy_ids = {p["id"] for p in shop["policies"]}
    for o in orders:
        check(o["customer_id"] in customer_ids and o["policy_id"] in policy_ids, "order customer/policy join")
        check(all(x["product_id"] in skus for x in o["lines"]), "historical order SKU join")
    conversations, labels = read("inputs/conversations.json"), read("labels/conversations.json")
    check({c["id"] for c in conversations} == {x["conversation_id"] for x in labels}, "conversation label join")
    for c in conversations:
        check(c["customer_id"] in customer_ids and c["order_id"] in order_ids | {None}, "conversation customer/order join")
        check(c["shop_id"] == shop["id"], "conversation shop join")
    cases, quote_labels = read("inputs/quote-cases.json"), read("labels/quotes.json")
    expected_by_id = {x["case_id"]: x["expected"] for x in quote_labels}
    check(len(expected_by_id) == len(cases), "quote labels count/join")
    for c in cases:
        check(c["context"]["currency"] == "VND" and c["context"]["channel"] == "web" and c["context"]["funding_source"] == "wallet", "fixture oracle context outside fixed scope")
        check(all(x["product_id"] in skus for x in c["lines"]), "unknown quote SKU")
        check(decimal_expected(c) == expected_by_id[c["id"]], "Decimal mismatch: " + c["id"])
    check(all(x["review_status"] == "pending_human_review" and x["reviewer"] is None for x in labels + quote_labels), "labels must remain pending")
    queue = read("review-queue.json")
    check(all(x["status"] == "pending" and x["reviewer"] is None for x in queue), "review task must remain pending")
    for path in (PACK/"inputs").glob("*.json"):
        check(not any(k in path.read_text(encoding="utf-8") for k in ['"expected"', '"design_case"', '"required_actions"', '"forbidden_actions_or_claims"']), "answer leakage: " + path.name)
    # Known values independent of the generator's expected-writing helper.
    by_name = {l["design_case"]: l["expected"] for l in quote_labels}
    check(by_name["capped_total"]["payable_vnd"] == 320000, "manual capped total")
    check(by_name["fraction_half_up"]["discount_vnd"] == 10001, "manual half-up")
    check(by_name["fraction_floor"]["discount_vnd"] == 10000, "manual floor")
    recipe = read("demo-recipe.json")
    check(recipe["execution_status"] == "not_run_in_app", "recipe is not a product run")
    check(recipe["steps"][3]["expected_new_payable_vnd"] == 230000+110000-30000+20000, "recipe changed price total")
    check(recipe["steps"][4]["expected_replacement_payable_vnd"] == 200000+110000-30000+20000, "recipe replacement total")
    # Read-only compatibility with app contracts/engine; no server/DB writes.
    sys.path.insert(0, str(ROOT))
    from app.sales.models import ProductInput
    from app.schemas import PromotionSpec
    from app.engine.evaluate import evaluate
    payloads = read("app-product-payloads.json")
    for item in payloads: ProductInput.model_validate(item["product"])
    reference_payloads = read("app-reference-product-payloads.json")
    for item in reference_payloads:
        ProductInput.model_validate(item["product"])
        check(item["product"]["price_vnd"] is None and item["product"]["stock"] is None, "public reference cannot invent shop offers")
    for item in read("inputs/promotions.json"): PromotionSpec.model_validate(item["spec"])
    checked_engine = 0
    for c in cases:
        spec = c["promotion"]
        amount = decimal_expected(c)["subtotal_vnd"]
        if spec is None or amount is None: continue
        tx = c["context"] | {"amount_vnd":amount,"at":c["at"]}
        result = evaluate(spec, tx)
        check(result.reward_vnd == expected_by_id[c["id"]]["discount_vnd"], "promotion engine cross-check")
        checked_engine += 1
    report = {"passed":not errors,"dataset_version":manifest["dataset_version"],"counts":manifest["counts"],
              "public_sources":len(source_ids),"reference_products":len(refs["products"]),"reference_devices":len(refs["devices"]),
              "independent_decimal_quote_cases":len(cases),"app_product_payloads_validated":len(payloads),
              "app_reference_payloads_validated":len(reference_payloads),
              "promotion_engine_cross_checks":checked_engine,"human_reviewed":0,
              "limits":"Data arithmetic/schema checks only; not sales end-to-end, model accuracy, real shop review or live workflow execution",
              "errors":errors}
    (PACK/"validation-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if errors: raise SystemExit(1)


if __name__ == "__main__":
    main()
