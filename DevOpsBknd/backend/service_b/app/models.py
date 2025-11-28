from sqlalchemy import Column, Integer, String, Float, DateTime, Enum as SQLEnum
from sqlalchemy.sql import func
from .database import Base
from enum import Enum
from datetime import datetime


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


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    reference = Column(String, unique=True, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    currency = Column(SQLEnum(CurrencyEnum), nullable=False)
    payment_method = Column(SQLEnum(PaymentMethodEnum), nullable=False)
    customer_phone = Column(String, nullable=False)
    customer_email = Column(String, nullable=False)
    status = Column(SQLEnum(PaymentStatusEnum), nullable=False, default=PaymentStatusEnum.INITIATED)
    provider_transaction_id = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())