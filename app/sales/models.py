from typing import Annotated, Literal
from pydantic import Field, StrictBool, StringConstraints
from app.schemas import StrictModel, Money, Timestamp, Token

Name = Annotated[str,StringConstraints(strict=True,min_length=1,max_length=120,pattern=r"\S")]
Text = Annotated[str,StringConstraints(strict=True,max_length=4000)]
Short = Annotated[str,StringConstraints(strict=True,max_length=200)]


class ProductInput(StrictModel):
    name: Name
    category: Short = ""
    description: Text = ""
    price_vnd: Money | None = None
    stock: Annotated[int,Field(strict=True,ge=0,le=1_000_000)] | None = None
    source_note: Short = ""
    active: StrictBool = True


class CustomerInput(StrictModel):
    name: Name
    phone: Annotated[str,StringConstraints(strict=True,max_length=40)] = ""
    email: Short = ""
    notes: Text = ""
    can_contact: StrictBool | None = None


class AssistInput(StrictModel):
    expected_version: Annotated[int,Field(strict=True,ge=1)]
    task: Literal["consult","care"]
    message: Annotated[str,StringConstraints(strict=True,min_length=1,max_length=4000,pattern=r"\S")]
    mode: Literal["rules","ai"] = "rules"
    customer_id: Token | None = None
    budget_vnd: Money | None = None
    care_topic: Literal["general","shipping","returns","warranty"] = "general"


class AIProposal(StrictModel):
    reply: Annotated[str,StringConstraints(strict=True,min_length=1,max_length=4000)]
    product_ids: Annotated[list[Token],Field(max_length=5)]
    questions: Annotated[list[Short],Field(max_length=5)] = Field(default_factory=list)
    gaps: Annotated[list[Short],Field(max_length=8)] = Field(default_factory=list)


class OrderLine(StrictModel):
    product_id: Token
    quantity: Annotated[int,Field(strict=True,ge=1,le=999)]


class OrderInput(StrictModel):
    expected_version: Annotated[int,Field(strict=True,ge=1)]
    customer_id: Token | None = None
    lines: Annotated[list[OrderLine],Field(min_length=1,max_length=30)]
    note: Text = ""


class FollowupInput(StrictModel):
    expected_version: Annotated[int,Field(strict=True,ge=1)]
    customer_id: Token
    title: Name
    due_at: Timestamp | None = None
    note: Text = ""
