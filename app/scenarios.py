"""Named user transactions reuse the existing strict M0 transaction schema."""
from typing import Annotated

from pydantic import Field, StringConstraints, field_serializer

from app.schemas import StrictModel, Transaction
from app.verification.models import transaction_data


class RequiredCase(StrictModel):
    name: Annotated[str,StringConstraints(strict=True,min_length=1,max_length=120,pattern=r"\S")]
    transaction: Transaction

    @field_serializer("transaction")
    def preserve_missing_inputs(self, value):
        return transaction_data(value)
