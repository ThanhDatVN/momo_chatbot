from typing import Annotated,Literal
from pydantic import Field,model_validator
from app.schemas import StrictModel,Token
from app.sales.consult_models import SlotKey,ConfirmedValue,valid_value


class AISuggestion(ConfirmedValue):
    field:SlotKey
    message_id:Token
    quote:Annotated[str,Field(strict=True,min_length=1,max_length=500)]

    @model_validator(mode='after')
    def valid_slot(self):
        if not valid_value(self.field,self.value,self.status):raise ValueError('invalid_suggested_slot')
        return self


class AssistantProposal(StrictModel):
    summary:Annotated[str,Field(strict=True,min_length=1,max_length=500)]
    next_question:Annotated[str,Field(strict=True,max_length=300)]
    reply:Annotated[str,Field(strict=True,min_length=1,max_length=1500)]
    citations:Annotated[list[Token],Field(min_length=1,max_length=8)]
    suggestions:Annotated[list[AISuggestion],Field(max_length=1)]


class AssistRequest(StrictModel):
    expected_version:Annotated[int,Field(strict=True,ge=1)]
    idempotency_key:Token
