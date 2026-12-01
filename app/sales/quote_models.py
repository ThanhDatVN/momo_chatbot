"""Sales quote requests: IDs/context only. Client money is never trusted."""
from typing import Annotated
from pydantic import Field, StrictBool
from app.schemas import StrictModel,Token,Counter

Version=Annotated[int,Field(strict=True,ge=1)]
Quantity=Annotated[int,Field(strict=True,ge=1,le=999)]


class Eligibility(StrictModel):
    channel: Token | None = None
    funding_source: Token | None = None
    uses_before: Counter | None = None
    flags: Annotated[dict[Token,StrictBool|None],Field(max_length=32)] | None = None


class QuoteCreate(StrictModel):
    expected_version: Version
    idempotency_key: Token | None = None
    recommendation_id: Token
    choice_id: Token
    quantities: Annotated[dict[Token,Quantity],Field(min_length=1,max_length=30)]
    shipping_zone_id: Token | None
    promotion_id: Token | None
    context: Eligibility
    allow_synthetic_fixture: StrictBool = False


class Revalidate(StrictModel):
    expected_version: Version
    idempotency_key: Token | None = None


class Confirm(Revalidate):
    quote_version: Version
    idempotency_key: Token
    acknowledged_snapshot_hash: Annotated[str,Field(pattern=r'^[a-f0-9]{64}$')]


class ContextEdit(Revalidate):
    context: Eligibility
    shipping_zone_id: Token | None


class QuoteRevision(ContextEdit):
    promotion_id: Token | None
    quantities: Annotated[dict[Token,Quantity],Field(min_length=1,max_length=30)]
    allow_synthetic_fixture: StrictBool = False


class DemoEvent(Revalidate):
    kind: Annotated[str,Field(pattern=r'^(price|stock|policy|promotion)$')]


class CompareQuotes(Revalidate):
    quote_ids: Annotated[list[Token],Field(min_length=2,max_length=3)]
