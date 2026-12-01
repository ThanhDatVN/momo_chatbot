"""Sales 0.2 data contract. No labels, evaluators or business transitions here."""
from __future__ import annotations

import hashlib
import json
from typing import Annotated, Literal

from pydantic import Field, StrictBool, StrictInt, StrictStr, ValidationError, model_validator

from app.schemas import StrictModel, Money, Timestamp, Token, PromotionSpec, Transaction
from app.sales.models import Name, Text

VERSION = "sales-workflow-0.2"
Revision = Annotated[int, Field(strict=True, ge=1)]
Origin = Literal["public", "shop", "synthetic", "legacy"]
Scalar = StrictBool | StrictInt | StrictStr | None


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class Review(StrictModel):
    status: Literal["pending", "approved", "rejected"] = "pending"
    reviewer: Name | None = None
    reviewed_at: Timestamp | None = None

    @model_validator(mode="after")
    def actual_review(self):
        if self.status != "pending" and (self.reviewer is None or self.reviewed_at is None):
            raise ValueError("completed review requires a real reviewer and timestamp")
        if self.status == "pending" and (self.reviewer is not None or self.reviewed_at is not None):
            raise ValueError("pending review must not name a reviewer")
        return self


class Source(StrictModel):
    id: Token
    origin: Origin
    locator: Text
    sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")] | None = None
    observed_at: Timestamp | None


class Evidence(StrictModel):
    source_id: Token
    locator: Text


class Value(StrictModel):
    value: Scalar
    status: Literal["known", "unknown", "conflict"]
    evidence: Annotated[list[Evidence], Field(min_length=1, max_length=16)]
    review: Review = Field(default_factory=Review)

    @model_validator(mode="after")
    def null_is_unknown(self):
        if (self.status == "known") == (self.value is None):
            raise ValueError("known needs a value; unknown/conflict must keep null")
        return self


class MoneyValue(Value):
    value: Money | None


class BoolValue(Value):
    value: StrictBool | None


class StockValue(Value):
    value: Annotated[int, Field(strict=True, ge=0, le=1_000_000)] | None


class Record(StrictModel):
    id: Token
    shop_id: Token
    origin: Origin
    source_ids: Annotated[list[Token], Field(min_length=1, max_length=16)]
    review: Review = Field(default_factory=Review)


class Fact(Record):
    entity_type: Literal["product", "device"]
    name: Name
    family: Token | None = None
    variant: Token | None = None
    attributes: Annotated[dict[Token, Value], Field(max_length=80)]
    restrictions: Annotated[list[Text], Field(max_length=20)] = Field(default_factory=list)


class Offer(Record):
    product_id: Token
    version: Revision
    branch_id: Token
    stock_basis: Literal["sellable", "physical", "unmanaged", "unknown"]
    observed_at: Timestamp | None
    price_vnd: MoneyValue
    stock: StockValue
    active: StrictBool


class Policy(Record):
    version: Revision
    topic: Token
    text: Text
    effective_from: Timestamp | None
    effective_to: Timestamp | None

    @model_validator(mode="after")
    def interval(self):
        if self.effective_from and self.effective_to and self.effective_from >= self.effective_to:
            raise ValueError("effective_to must be after effective_from (exclusive)")
        return self


class Shipping(Record):
    version: Revision
    fee_vnd: MoneyValue
    policy_id: Token


class Promotion(Record):
    version: Revision
    basis: Literal["items_subtotal"]
    spec: PromotionSpec


class Customer(Record):
    name: Name
    phone: Text | None
    email: Text | None
    can_contact: BoolValue


class Message(StrictModel):
    id: Token
    role: Literal["customer", "staff", "assistant_draft", "system"]
    at: Timestamp
    text: Text
    source_id: Token | None = None
    received_at: Timestamp | None = None
    request_hash: str | None = None
    confirmed_updates: dict[Token, "ConfirmedSlot"] = Field(default_factory=dict)
    proposal_updates: list["AcceptedSlotUpdate"] | None = None


class ConfirmedSlot(StrictModel):
    value: Scalar
    status: Literal["known", "unknown", "conflict"]
    constraint: Literal["hard", "preference", "context"]


class Conversation(Record):
    customer_id: Token
    order_id: Token | None
    messages: Annotated[list[Message], Field(min_length=1, max_length=300)]


class Span(StrictModel):
    message_id: Token
    start: Annotated[int, Field(strict=True, ge=0)]
    end: Annotated[int, Field(strict=True, ge=1)]


class AcceptedSlotUpdate(ConfirmedSlot):
    field: Token
    evidence: list[Span]
    correction: StrictBool = False


class Slot(StrictModel):
    value: Scalar
    status: Literal["known", "unknown", "conflict"]
    constraint: Literal["hard", "preference", "context"]
    evidence: Annotated[list[Span], Field(min_length=1, max_length=16)]
    supersedes_revision: Revision | None = None
    alternatives: list[Scalar] = Field(default_factory=list)

    @model_validator(mode="after")
    def null_is_unknown(self):
        if (self.status == "known") == (self.value is None):
            raise ValueError("slot status and null disagree")
        return self


class Profile(Record):
    conversation_id: Token
    customer_id: Token
    revision: Revision
    slots: dict[Token, Slot]
    previous_profile_id: Token | None = None
    # Future corrections append prior revisions; no model-written customer facts.
    invalidated_quote_ids: list[Token] = Field(default_factory=list)
    revised_at: Timestamp | None = None
    changed_fields: list[Token] = Field(default_factory=list)
    through_message_id: Token | None = None


class QuoteLine(StrictModel):
    offer_id: Token
    offer_version: Revision
    quantity: Annotated[int, Field(strict=True, ge=1, le=999)]
    unit_price_vnd: Money | None


class Quote(Record):
    conversation_id: Token
    customer_id: Token
    profile_id: Token
    profile_revision: Revision
    version: Revision
    status: Literal["needs_clarification", "ready_for_draft", "blocked", "stale"]
    created_at: Timestamp
    expires_at: Timestamp
    lines: Annotated[list[QuoteLine], Field(min_length=1, max_length=30)]
    policy_ids: list[Token]
    promotion_id: Token | None
    promotion_version: Revision | None = None
    policy_versions: dict[Token, Revision] = Field(default_factory=dict)
    eligibility_context: Transaction = Field(default_factory=Transaction)
    input_versions: dict[Token, Annotated[int, Field(strict=True, ge=0)]] = Field(default_factory=dict)
    subtotal_vnd: Money | None
    shipping_vnd: Money | None
    discount_vnd: Money | None
    payable_vnd: Money | None
    reasons: list[Text]
    stock_reserved: Literal[False] = False
    series_id: Token | None = None
    replaces_quote_id: Token | None = None
    recommendation_id: Token | None = None
    context_id: Token | None = None
    shipping_zone_id: Token | None = None
    allow_synthetic_fixture: StrictBool = False
    other_charges_vnd: Money | None = None
    input_fingerprint: str | None = None
    snapshot_hash: str | None = None
    snapshot: dict | None = None
    policy_snapshots: list[Policy] = Field(default_factory=list)
    confirmed_order_id: Token | None = None

    @model_validator(mode="after")
    def valid_snapshot(self):
        if self.expires_at <= self.created_at and self.status!='stale':
            raise ValueError("quote expiry must follow creation")
        if self.status == "ready_for_draft":
            if any(v is None for v in (self.subtotal_vnd,self.shipping_vnd,self.discount_vnd,self.payable_vnd)):
                raise ValueError("ready quote requires every amount")
            if self.payable_vnd != self.subtotal_vnd - self.discount_vnd + self.shipping_vnd + (self.other_charges_vnd or 0):
                raise ValueError("quote amounts do not balance")
        return self


class HistoricalLine(StrictModel):
    product_id: Token
    quantity: Annotated[int, Field(strict=True, ge=1, le=999)]
    unit_price_vnd: Money


class OrderEvent(StrictModel):
    at: Timestamp
    kind: Token
    source: Text
    # Legacy events retain unknown provenance. Only trusted importers may supply
    # provider events; the care API always records manual events.
    id: Token | None = None
    origin: Literal["unknown", "synthetic", "manual", "carrier", "payment_provider"] = "unknown"
    recorded_at: Timestamp | None = None
    actor: Name | None = None
    note: Text | None = None
    source_id: Token | None = None


class Order(Record):
    customer_id: Token | None
    kind: Literal["historical_synthetic", "historical_shop", "legacy_draft", "quote_draft"]
    created_at: Timestamp
    status: Token
    quote_id: Token | None
    policy_id: Token | None
    lines: list[HistoricalLine]
    payment_status: Token
    stock_reserved: Literal[False]
    events: list[OrderEvent]
    quote_snapshot: Quote | None = None
    confirmation_actor: Name | None = None
    confirmed_at: Timestamp | None = None
    amount_basis: Literal["items_only_legacy", "quote_snapshot", "historical_record"] = "historical_record"
    payable_vnd: Money | None = None
    purchase_policy_snapshots: list[Policy] = Field(default_factory=list)


class CaseEvent(StrictModel):
    at: Timestamp
    actor: Name
    status: Literal["new", "assigned", "waiting_customer", "waiting_shop", "resolved"]
    reason: Text
    action: Token = "status"
    previous_status: Token | None = None
    owner: Name | None = None
    next_action: Text | None = None
    work_confirmed: StrictBool = False


class Case(Record):
    customer_id: Token
    conversation_id: Token
    order_id: Token | None
    policy_ids: list[Token]
    status: Literal["new", "assigned", "waiting_customer", "waiting_shop", "resolved"]
    owner: Name | None
    issue: Text
    next_action: Text
    unknowns: list[Text]
    evidence: Annotated[list[Span], Field(min_length=1)]
    actions_taken: list[Text] = Field(default_factory=list)
    history: list[CaseEvent] = Field(default_factory=list)
    issue_kind: Literal["policy", "order_status", "returns", "warranty", "refund", "human"] = "human"
    created_at: Timestamp | None = None
    updated_at: Timestamp | None = None
    customer_request: Text = ""
    shop_agreements: list[Span] = Field(default_factory=list)
    handoff_reason: Text = ""
    escalation_reasons: list[Token] = Field(default_factory=list)
    order_snapshot: Order | None = None
    policy_context: dict = Field(default_factory=dict)
    resolution: Text | None = None


class GapEvent(StrictModel):
    at: Timestamp
    actor: Name
    status: Literal["proposed", "reviewed", "published"]
    reason: Text


class Gap(Record):
    customer_id: Token
    conversation_id: Token
    case_id: Token
    entity_type: Literal["order", "policy", "product", "customer"]
    entity_id: Token
    field: Token
    question: Name
    evidence: Annotated[list[Span], Field(min_length=1, max_length=20)]
    dependency: Name
    owner: Name
    status: Literal["proposed", "reviewed", "published"] = "proposed"
    observation_ids: list[Token]
    proposed_value: Text | None = None
    reviewed_source_ids: list[Token] = Field(default_factory=list)
    history: list[GapEvent] = Field(default_factory=list)


class Task(Record):
    customer_id: Token
    conversation_id: Token
    case_id: Token | None
    status: Literal["proposed", "confirmed", "done", "cancelled"]
    title: Name
    owner: Name | None
    due_at: Timestamp | None
    due_window: Text | None
    timezone: Literal["Asia/Saigon"]
    internal_only: Literal[True]
    evidence: Annotated[list[Span], Field(min_length=1)]
    confirmed_by: Name | None = None
    confirmed_at: Timestamp | None = None
    source_kind: Literal["staff_commitment", "manual_internal"] = "staff_commitment"
    history: list[dict] = Field(default_factory=list)

    @model_validator(mode="after")
    def confirmed_fields(self):
        if self.status in {"confirmed", "done"} and any(v is None for v in (self.owner,self.due_at,self.confirmed_by,self.confirmed_at)):
            raise ValueError("confirmed task requires owner, due_at and staff confirmation")
        return self


class Shop(Record):
    name: Name
    currency: Literal["VND"]
    prices_include_tax: BoolValue
    other_charges_vnd: MoneyValue


class Recommendation(Record):
    conversation_id: Token
    customer_id: Token
    profile_id: Token
    profile_revision: Revision
    trigger_message_id: Token
    created_at: Timestamp
    data_fingerprint: str
    mode: Literal["rules", "fallback", "ai", "test_double", "manual"]
    model_error: Token | None = None
    calls: list[dict] = Field(default_factory=list)
    pending_fields: list[Token] = Field(default_factory=list)
    changed_fields: list[Token] = Field(default_factory=list)
    state: Literal["needs_information", "needs_verification", "choices", "ready_for_quote", "no_match", "stopped"]
    question: "NextQuestion | None"
    choices: list["RecommendedChoice"]
    rejected: list["RecommendedChoice"]
    no_match_reasons: list[Text]
    warnings: list[Text]


# Reuse wire structures without importing the workflow-dependent proposal module.
class RecommendationRef(StrictModel):
    kind: Literal["fact", "offer", "profile", "shipping", "policy"]
    id: Token
    field: str
    source_ids: list[Token]


class RecommendationCheck(StrictModel):
    field: Token
    status: Literal["pass", "fail", "unknown"]
    hard: StrictBool
    reason: Text
    refs: list[RecommendationRef]


class RecommendedChoice(StrictModel):
    id: Token
    offer_ids: list[Token]
    product_ids: list[Token]
    names: list[Name]
    classification: Literal["matched", "conditional", "rejected"]
    items_subtotal_vnd: Money | None
    payable_vnd: None = None
    checks: list[RecommendationCheck]


class NextQuestion(StrictModel):
    field: Token
    text: Text
    reason: Text


class Workflow(StrictModel):
    schema_version: Literal["sales-workflow-0.2"] = VERSION
    dataset_id: Token
    shop: Shop
    sources: Annotated[list[Source], Field(min_length=1, max_length=300)]
    facts: Annotated[list[Fact], Field(max_length=200)]
    offers: Annotated[list[Offer], Field(max_length=60)]
    policies: Annotated[list[Policy], Field(max_length=100)]
    shipping: list[Shipping]
    promotions: list[Promotion]
    customers: Annotated[list[Customer], Field(max_length=200)]
    conversations: Annotated[list[Conversation], Field(max_length=200)]
    profiles: list[Profile] = Field(default_factory=list)
    quotes: list[Quote] = Field(default_factory=list)
    orders: list[Order]
    cases: list[Case] = Field(default_factory=list)
    tasks: list[Task] = Field(default_factory=list)
    recommendations: Annotated[list[Recommendation], Field(max_length=600)] = Field(default_factory=list)
    quote_contexts: list[dict] = Field(default_factory=list)
    quote_confirmations: list[dict] = Field(default_factory=list)
    quote_idempotency: list[dict] = Field(default_factory=list)
    care_idempotency: list[dict] = Field(default_factory=list)
    quote_mutations: list[dict] = Field(default_factory=list)
    gaps: list[Gap] = Field(default_factory=list)


def validate_workflow(raw):
    """Return safe field paths, including joins. Never echo private input values."""
    forbidden = {"labels", "expected", "expected_slots", "required_actions", "design_case",
                 "forbidden_actions_or_claims", "label_method", "expected_actions", "expected_output"}
    leaked = []
    def check_keys(obj, path=""):
        if isinstance(obj, dict):
            for key, child in obj.items():
                child_path = (path + "." if path else "") + key
                if key in forbidden:
                    leaked.append({"path": child_path, "code": "evaluation_only_field", "message": "evaluation_only_field"})
                check_keys(child, child_path)
        elif isinstance(obj, list):
            for i, child in enumerate(obj):
                check_keys(child, path + "." + str(i))
    check_keys(raw)
    if leaked:
        return None, leaked
    try:
        model = Workflow.model_validate(raw)
    except ValidationError as exc:
        return None, [{"path": ".".join(map(str, e["loc"])), "code": e["type"],
                       "message": e["msg"]} for e in exc.errors(include_input=False)]
    data = model.model_dump(mode="json")
    errors = []

    def error(path, code):
        errors.append({"path": path, "code": code, "message": code})

    groups = ("sources", "facts", "offers", "policies", "shipping", "promotions", "customers",
              "conversations", "profiles", "quotes", "orders", "cases", "tasks", "recommendations", "gaps")
    indexes = {}
    for group in groups:
        indexes[group] = {r["id"]: r for r in data[group]}
        seen = set()
        for i, row in enumerate(data[group]):
            if row["id"] in seen:
                error(f"{group}.{i}.id", "duplicate_id")
            seen.add(row["id"])
    sources = indexes["sources"]
    shop = data["shop"]

    def walk(value, path, origin, declared_sources):
        if isinstance(value, dict):
            if 'origin' in value and 'source_ids' in value:
                origin,declared_sources=value['origin'],value['source_ids']
            if value.get("source_id") is not None:
                source = sources.get(value["source_id"])
                if not source:
                    error(path + ".source_id", "source_not_found")
                elif source["origin"] != origin:
                    error(path + ".source_id", "source_origin_mismatch")
                elif value["source_id"] not in declared_sources:
                    error(path + ".source_id", "source_not_declared_on_record")
            for k, v in value.items():
                walk(v, path + "." + k, origin, declared_sources)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                walk(v, path + "." + str(i), origin, declared_sources)

    def join(row, path, field, group, *, optional=False):
        target = row.get(field)
        if optional and target is None:
            return None
        found = indexes[group].get(target)
        if not found:
            error(path + "." + field, "join_not_found")
        return found

    for group in groups[1:] + ("shop",):
        rows = [shop] if group == "shop" else data[group]
        for i, row in enumerate(rows):
            path = "shop" if group == "shop" else f"{group}.{i}"
            if row["shop_id"] != shop["id"]:
                error(path + ".shop_id", "cross_shop_join")
            if row["origin"] != shop["origin"] and group != "facts":
                error(path + ".origin", "shop_origin_mismatch")
            if row["origin"] == "public" and group != "facts":
                error(path + ".origin", "public_facts_cannot_be_shop_data")
            for j, sid in enumerate(row["source_ids"]):
                if sid not in sources or sources[sid]["origin"] != row["origin"]:
                    error(f"{path}.source_ids.{j}", "source_not_found_or_wrong_origin")
            walk(row, path, row["origin"], row["source_ids"])
            for field, target in (("customer_id", "customers"), ("conversation_id", "conversations"),
                                  ("order_id", "orders"), ("quote_id", "quotes"), ("case_id", "cases"),
                                  ("profile_id", "profiles"), ("previous_profile_id", "profiles"),
                                  ("policy_id", "policies"), ("promotion_id", "promotions")):
                if field in row:
                    related = join(row, path, field, target, optional=True)
                    if related and "customer_id" in related and row.get("customer_id") != related["customer_id"]:
                        error(path + "." + field, "cross_customer_join")
                    if related and "conversation_id" in related and "conversation_id" in row and row["conversation_id"] != related["conversation_id"]:
                        error(path + "." + field, "cross_conversation_join")
            for j, pid in enumerate(row.get("policy_ids", [])):
                if pid not in indexes["policies"]:
                    error(f"{path}.policy_ids.{j}", "join_not_found")
            if group == "offers":
                fact = join(row, path, "product_id", "facts")
                if fact and (fact["entity_type"] != "product" or fact["origin"] != row["origin"]):
                    error(path + ".product_id", "offer_fact_origin_or_type_mismatch")
            if group == "facts" and "fixture_device" in row["attributes"]:
                device_id = row["attributes"]["fixture_device"]["value"]
                device = indexes["facts"].get(device_id)
                if device_id is not None and (not device or device["entity_type"] != "device" or device["origin"] != row["origin"]):
                    error(path + ".attributes.fixture_device", "device_join_not_found")
            for j, line in enumerate(row.get("lines", [])):
                join(line, f"{path}.lines.{j}", "offer_id" if group == "quotes" else "product_id",
                     "offers" if group == "quotes" else "facts")
            if group == "quotes":
                profile = indexes["profiles"].get(row["profile_id"])
                if profile and profile["revision"] != row["profile_revision"]:
                    error(path + ".profile_revision", "profile_revision_mismatch")
                for pid, version in row["policy_versions"].items():
                    if pid not in indexes["policies"] or indexes["policies"][pid]["version"] != version:
                        if not any(p['id']==pid and p['version']==version for p in row['policy_snapshots']):
                            error(path + ".policy_versions." + pid, "policy_version_mismatch")
            if group == 'recommendations':
                profile=indexes['profiles'].get(row['profile_id'])
                conv=indexes['conversations'].get(row['conversation_id'])
                if profile and profile['revision']!=row['profile_revision']:
                    error(path+'.profile_revision','profile_revision_mismatch')
                if not conv or row['trigger_message_id'] not in {m['id'] for m in conv['messages']}:
                    error(path+'.trigger_message_id','message_not_in_conversation')
                for j,choice in enumerate(row['choices']+row['rejected']):
                    for oid in choice['offer_ids']:
                        if oid not in indexes['offers']:error(f'{path}.choices.{j}.offer_ids','offer_not_found')
                    for check in choice['checks']:
                        for ref in check['refs']:
                            group_name={'fact':'facts','offer':'offers','profile':'profiles','shipping':'shipping','policy':'policies'}[ref['kind']]
                            entity=indexes[group_name].get(ref['id'])
                            if not entity or not set(ref['source_ids']).issubset(entity['source_ids']):
                                error(f'{path}.choices.{j}.checks.refs','invalid_fact_reference')
            if group == "profiles":
                previous = indexes["profiles"].get(row["previous_profile_id"])
                if previous and previous["revision"] >= row["revision"]:
                    error(path + ".previous_profile_id", "profile_history_not_earlier")
                for j, qid in enumerate(row["invalidated_quote_ids"]):
                    quote = indexes["quotes"].get(qid)
                    if not quote or quote["conversation_id"] != row["conversation_id"]:
                        error(f"{path}.invalidated_quote_ids.{j}", "quote_dependency_join_invalid")
            if group in {"profiles", "cases", "tasks", "gaps"}:
                conv = indexes["conversations"].get(row["conversation_id"])
                messages = {m["id"]: m for m in conv["messages"]} if conv else {}
                spans = [(f"{path}.evidence.{j}", s) for j, s in enumerate(row.get("evidence", []))]
                if group == "cases":
                    spans += [(f"{path}.shop_agreements.{j}", s) for j, s in enumerate(row["shop_agreements"])]
                    for span in row["shop_agreements"]:
                        if messages.get(span['message_id'], {}).get('role') != 'staff':
                            error(path + '.shop_agreements', 'agreement_requires_staff_evidence')
                    if row['order_snapshot'] and (row['order_snapshot']['id'] != row['order_id'] or row['order_snapshot']['customer_id'] != row['customer_id']):
                        error(path + '.order_snapshot', 'cross_customer_join')
                if group == "profiles":
                    for key, slot in row["slots"].items():
                        spans += [(f"{path}.slots.{key}.evidence.{j}", s) for j, s in enumerate(slot["evidence"])]
                for spath, span in spans:
                    message = messages.get(span["message_id"])
                    if not message or not 0 <= span["start"] < span["end"] <= len(message["text"]):
                        error(spath, "invalid_message_span")
                    elif group == "profiles" and message["role"] not in {"customer", "staff"}:
                        error(spath, "draft_is_not_customer_fact")
                    elif group == "tasks" and row["source_kind"] == 'staff_commitment' and row["status"] != "proposed" and message["role"] != "staff":
                        error(spath, "confirmed_task_requires_staff_evidence")
            if group == "conversations":
                if len({m["id"] for m in row["messages"]}) != len(row["messages"]):
                    error(path + ".messages", "duplicate_message_id")
                for j, message in enumerate(row["messages"]):
                    if message["source_id"] and message["source_id"] not in row["source_ids"]:
                        error(f"{path}.messages.{j}.source_id", "message_source_not_declared")
                    if message["confirmed_updates"] and message["role"] != "staff":
                        error(f"{path}.messages.{j}.confirmed_updates", "only_staff_can_confirm_slots")
    return (data if not errors else None), errors
