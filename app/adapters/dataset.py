"""No generation/oracle imports. Callers must explicitly identify synthetic v0.1."""
from pydantic import StrictBool, TypeAdapter

from app.schemas import Predicate, PromotionSpec, SCHEMA_VERSION, Transaction

DATASET_VERSION = "promotion-data-0.1"
SYNTHETIC_FLAG = "synthetic_customer_is_new"
_SPEC_KEYS = {
    "currency", "reward_kind", "fixed_amount_vnd", "rate_bps", "cap_vnd", "rounding",
    "min_amount_vnd", "min_comparison", "channel", "funding_sources", "max_uses",
    "start_at", "end_at_exclusive", "reward_never_exceeds_order", "new_customer_only",
}
_TX_KEYS = {"currency", "amount_vnd", "funding_source", "channel", "new_customer", "uses_before", "at"}


def check_version(version):
    if version != DATASET_VERSION:
        raise ValueError("only explicitly synthetic promotion-data-0.1 is supported")


def spec_from_corpus(raw: dict, *, dataset_version: str) -> PromotionSpec:
    check_version(dataset_version)
    if set(raw) != _SPEC_KEYS:
        raise ValueError("synthetic spec must have exactly the v0.1 keys; public seeds use another adapter")
    new_only = TypeAdapter(StrictBool).validate_python(raw["new_customer_only"])
    values = {k: v for k, v in raw.items() if k != "new_customer_only"}
    values.update(schema_version=SCHEMA_VERSION, calculation_basis="transaction_amount",
                  reward_application="discount", required_flags=[])
    if new_only:
        values["required_flags"] = [Predicate(
            key=SYNTHETIC_FLAG, description="Customer is new under synthetic corpus convention",
            scope="Synthetic mock customer; not first use of any real MoMo service",
        ).model_dump()]
    return PromotionSpec.model_validate(values)


def transaction_from_corpus(raw: dict, *, dataset_version: str) -> Transaction:
    check_version(dataset_version)
    if set(raw) - _TX_KEYS:
        raise ValueError("unknown synthetic transaction keys")
    values = {k: v for k, v in raw.items() if k != "new_customer"}
    if "new_customer" in raw:
        values["flags"] = {SYNTHETIC_FLAG: raw["new_customer"]}
    return Transaction.model_validate(values)
