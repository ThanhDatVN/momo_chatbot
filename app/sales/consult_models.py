"""Typed S2 proposals and seller requests. Models never receive write authority."""
from typing import Annotated, Literal
from pydantic import Field, StrictBool, model_validator
from app.schemas import StrictModel, Token, Timestamp
from app.sales.workflow import Scalar, Span

SlotKey = Literal["device_id", "product_type", "use_case", "has_cable", "owned_cable", "budget_vnd",
                  "budget_scope", "budget_comparison", "quantity", "shipping_zone", "preference", "stopped", "can_contact"]
ENUMS = {
    "product_type": {"charger", "cable", "charger_cable", "case", "battery", "accessory"},
    "use_case": {"basic_charging", "fast_charging", "video", "protection"},
    "owned_cable": {"usb_c_usb_c", "usb_c_lightning", "usb_a_usb_c"},
    "budget_scope": {"per_item", "items_total", "including_shipping", "unknown"},
    "budget_comparison": {"lt", "lte"},
}


class ConfirmedValue(StrictModel):
    value: Scalar
    status: Literal["known", "unknown", "conflict"]
    constraint: Literal["hard", "preference", "context"]


def valid_value(field, value, status):
    if status != "known":
        return value is None
    if field in {"has_cable", "stopped", "can_contact"}: return type(value) is bool
    if field == "budget_vnd": return type(value) is int and 0 <= value <= 1_000_000_000_000
    if field == "quantity": return type(value) is int and 1 <= value <= 999
    if field in ENUMS: return type(value) is str and value in ENUMS[field]
    return type(value) is str and 0 < len(value) <= 200


class Update(ConfirmedValue):
    field: SlotKey
    evidence: Annotated[list[Span], Field(min_length=1,max_length=8)]
    correction: StrictBool = False

    @model_validator(mode="after")
    def typed_slot(self):
        if not valid_value(self.field, self.value, self.status):
            raise ValueError("slot value/type/status mismatch")
        return self


class NeedProposal(StrictModel):
    updates: Annotated[list[Update], Field(max_length=16)]


class Versioned(StrictModel):
    expected_version: Annotated[int, Field(strict=True,ge=1)]


class Turn(Versioned):
    message_id: Token
    role: Literal["customer", "staff", "assistant_draft"] = "customer"
    text: Annotated[str, Field(strict=True,min_length=1,max_length=4000,pattern=r"\S")]
    at: Timestamp | None = None
    mode: Literal["rules", "ai"] = "rules"


class StartConversation(Turn):
    customer_id: Token


class Analyze(Versioned):
    mode: Literal["rules", "ai"] = "rules"


class Correction(Versioned):
    message_id: Token
    field: SlotKey
    value: Scalar
    status: Literal["known", "unknown"] = "known"
    constraint: Literal["hard", "preference", "context"] = "hard"
    note: Annotated[str,Field(strict=True,min_length=1,max_length=500,pattern=r"\S")]

    @model_validator(mode="after")
    def typed_slot(self):
        if not valid_value(self.field,self.value,self.status): raise ValueError("slot value/type/status mismatch")
        return self


