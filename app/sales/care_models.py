"""Strict seller-desk requests. No provider events or financial actions."""
from typing import Annotated, Literal
from pydantic import Field, StrictBool, StringConstraints
from app.schemas import StrictModel, Token, Timestamp
from app.sales.models import Name, Text
from app.sales.workflow import Span

RequiredText = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=4000, pattern=r"\S")]


class Mutation(StrictModel):
    expected_version: Annotated[int, Field(strict=True, ge=1)]
    idempotency_key: Token
    actor: Name


class CaseCreate(Mutation):
    order_id: Token | None = None
    issue_kind: Literal['policy', 'order_status', 'returns', 'warranty', 'refund', 'human']
    issue: RequiredText
    request: Span
    shop_agreements: Annotated[list[Span], Field(max_length=16)] = Field(default_factory=list)
    unknowns: Annotated[list[Name], Field(max_length=20)] = Field(default_factory=list)
    next_action: RequiredText
    handoff_reason: RequiredText
    exception_requested: StrictBool = False


class CaseAction(Mutation):
    action: Literal['assign', 'waiting_customer', 'waiting_shop', 'record_action', 'resolve', 'reopen']
    reason: RequiredText
    owner: Name | None = None
    next_action: RequiredText | None = None
    work_confirmed: StrictBool = False


class ManualEvent(Mutation):
    at: Timestamp
    kind: Literal['delivery_report', 'payment_report', 'customer_report', 'shop_note']
    source: Name
    note: RequiredText


class GapCreate(Mutation):
    entity_type: Literal['order', 'policy', 'product', 'customer']
    entity_id: Token
    field: Token
    question: Name
    evidence: Span
    dependency: Name
    owner: Name


class GapAction(Mutation):
    action: Literal['review', 'publish']
    reason: RequiredText
    proposed_value: RequiredText | None = None
    reviewed_source_ids: Annotated[list[Token], Field(max_length=16)] = Field(default_factory=list)


class ManualTask(Mutation):
    title: Name
    owner: Name
    due_at: Timestamp
    evidence: Span


class TaskAction(Mutation):
    action: Literal['done', 'cancelled']
    reason: RequiredText
