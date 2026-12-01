"""Owner-entered data, separate from synthetic bundles and derived workflow records."""
from typing import Annotated, Literal
from pydantic import Field, StrictBool, model_validator
from app.schemas import StrictModel, Token, Money, Timestamp
from app.sales.models import Name, Text
from app.sales.workflow import Scalar


class ShopSettings(StrictModel):
    name: Name
    prices_include_tax: StrictBool | None
    other_charges_vnd: Money | None


class ProductData(StrictModel):
    id: Token
    name: Name
    attributes: Annotated[dict[Token, Scalar], Field(max_length=80)]
    price_vnd: Money | None
    stock: Annotated[int, Field(strict=True, ge=0, le=1_000_000)] | None
    stock_basis: Literal['sellable', 'physical', 'unmanaged', 'unknown']
    active: StrictBool


class DeviceData(StrictModel):
    id: Token
    name: Name
    attributes: Annotated[dict[Token, Scalar], Field(max_length=80)]


class CustomerData(StrictModel):
    id: Token
    name: Name
    phone: Text | None
    email: Text | None
    can_contact: StrictBool | None


class PolicyData(StrictModel):
    id: Token
    topic: Literal['shipping', 'tax', 'stock', 'payment', 'returns', 'warranty']
    text: Annotated[str, Field(strict=True, min_length=1, max_length=4000, pattern=r'\S')]
    effective_from: Timestamp | None
    effective_to: Timestamp | None


class ShippingData(StrictModel):
    id: Token
    policy_id: Token
    fee_vnd: Money | None


class ShopData(StrictModel):
    format: Literal['sales-shop-data-1'] = 'sales-shop-data-1'
    source: Annotated[str, Field(strict=True, min_length=1, max_length=4000, pattern=r'\S')]
    shop: ShopSettings | None = None
    products: Annotated[list[ProductData], Field(max_length=60)] = Field(default_factory=list)
    devices: Annotated[list[DeviceData], Field(max_length=100)] = Field(default_factory=list)
    customers: Annotated[list[CustomerData], Field(max_length=200)] = Field(default_factory=list)
    policies: Annotated[list[PolicyData], Field(max_length=100)] = Field(default_factory=list)
    shipping: Annotated[list[ShippingData], Field(max_length=100)] = Field(default_factory=list)

    @model_validator(mode='after')
    def nonempty_unique(self):
        groups = ('products', 'devices', 'customers', 'policies', 'shipping')
        if self.shop is None and not any(getattr(self, k) for k in groups):
            raise ValueError('empty_data_change')
        for group in groups:
            ids = [r.id for r in getattr(self, group)]
            if len(ids) != len(set(ids)):
                raise ValueError('duplicate_input_id')
        if {r.id for r in self.products} & {r.id for r in self.devices}:
            raise ValueError('product_device_id_overlap')
        return self


class NewShop(StrictModel):
    name: Name
    source: Annotated[str, Field(strict=True, min_length=1, max_length=4000, pattern=r'\S')]


class Versioned(StrictModel):
    expected_version: Annotated[int, Field(strict=True, ge=1)]


class DataPreview(Versioned):
    data: ShopData


class DataCommit(DataPreview):
    preview_digest: Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]
    idempotency_key: Token


class ReviewTarget(StrictModel):
    group: Literal['shop', 'facts', 'offers', 'policies', 'shipping', 'customers', 'promotions']
    id: Token
    digest: Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]


class DataReview(Versioned):
    targets: Annotated[list[ReviewTarget], Field(min_length=1, max_length=200)]
    reviewer: Name
    checked_against_source: Literal[True]
    idempotency_key: Token
