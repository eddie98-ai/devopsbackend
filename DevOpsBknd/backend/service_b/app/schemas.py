from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class CurrencyEnum(str, Enum):
    UGX = "UGX"
    USD = "USD"


class PaymentMethodEnum(str, Enum):
    MOBILE_MONEY = "MOBILE_MONEY"


class PaymentStatusEnum(str, Enum):
    INITIATED = "INITIATED"
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


class PaymentCreateRequest(BaseModel):
    amount: float = Field(..., gt=0, description="Payment amount")
    currency: CurrencyEnum
    payment_method: PaymentMethodEnum
    customer_phone: str = Field(..., min_length=10, max_length=15, description="Customer's phone number")
    customer_email: str = Field(..., min_length=5, max_length=100, description="Customer's email address")


class PaymentResponse(BaseModel):
    id: int
    reference: str
    amount: float
    currency: CurrencyEnum
    payment_method: PaymentMethodEnum
    customer_phone: str
    customer_email: str
    status: PaymentStatusEnum
    provider_transaction_id: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PaymentUpdateStatusRequest(BaseModel):
    status: PaymentStatusEnum


class WebhookRequest(BaseModel):
    reference: str
    status: PaymentStatusEnum
    provider_transaction_id: Optional[str] = None
    timestamp: datetime


class TokenValidationResponse(BaseModel):
    valid: bool
    user: Optional[dict] = None