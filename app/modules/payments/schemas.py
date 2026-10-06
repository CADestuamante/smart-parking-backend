from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PaymentResponse(BaseModel):
    id: int
    reservation_id: int
    amount: float
    payment_method: str
    status: str
    transaction_reference: str | None
    confirmed_at: datetime

    model_config = ConfigDict(from_attributes=True)
