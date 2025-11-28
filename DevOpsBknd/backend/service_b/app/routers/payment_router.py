from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from typing import List
import uuid
import logging
from redis import Redis
import json
from datetime import datetime

from ..database import get_db
from ..models import Payment, PaymentStatusEnum
from ..schemas import (
    PaymentCreateRequest,
    PaymentResponse,
    PaymentUpdateStatusRequest,
    WebhookRequest
)
from ..auth_middleware import auth_middleware
from ..payment_service import validate_status_transition

# Security scheme for documentation
security = HTTPBearer()

# Setup logging
logger = logging.getLogger(__name__)

# Initialize Redis client for caching and idempotency
try:
    redis_client = Redis.from_url("redis://localhost:6379", decode_responses=True)
    redis_client.ping()  # Test connection
    redis_available = True
    logger.info("Redis connection established")
except Exception as e:
    logger.warning(f"Redis is not available: {e}, proceeding without caching")
    redis_available = False

router = APIRouter()


from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi import Security

# Security scheme for Swagger UI
security = HTTPBearer()

def verify_token_security(credentials: HTTPAuthorizationCredentials = Security(security)):
    """Security dependency that verifies token and shows authorize button in Swagger"""
    # Import the Request object for creating a mock request
    from starlette.requests import Request
    from starlette.datastructures import Headers

    # Create a mock request with the authorization header
    headers = Headers({"authorization": f"Bearer {credentials.credentials}"})
    mock_request = Request({"type": "http", "method": "GET", "headers": headers.raw})

    # Call the auth_middleware to authenticate the request
    # This will raise an exception if the token is invalid
    user_info = auth_middleware.authenticate_request(mock_request)
    return user_info


def get_current_user(request: dict = Depends(verify_token_security)):
    return request

@router.post("/create", response_model=PaymentResponse, dependencies=[Depends(verify_token_security)])
def create_payment(
    request: PaymentCreateRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new payment record"""
    try:
        # Generate unique reference
        reference = str(uuid.uuid4())

        # Create payment object
        payment = Payment(
            reference=reference,
            amount=request.amount,
            currency=request.currency,
            payment_method=request.payment_method,
            customer_phone=request.customer_phone,
            customer_email=request.customer_email,
            status=PaymentStatusEnum.INITIATED
        )

        # Add to database
        db.add(payment)
        db.commit()
        db.refresh(payment)

        logger.info(f"Payment created successfully with reference: {reference} by user: {user.get('phone', 'unknown')}")

        return PaymentResponse.from_orm(payment)

    except Exception as e:
        logger.error(f"Error creating payment: {str(e)}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create payment"
        )


@router.get("/{reference}", response_model=PaymentResponse, dependencies=[Depends(verify_token_security)])
def get_payment(
    reference: str,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get payment details by reference"""
    try:
        payment = db.query(Payment).filter(Payment.reference == reference).first()

        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found"
            )

        logger.info(f"Payment retrieved with reference: {reference} by user: {user.get('phone', 'unknown')}")

        return PaymentResponse.from_orm(payment)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving payment: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve payment"
        )


@router.post("/{reference}/update-status", dependencies=[Depends(verify_token_security)])
def update_payment_status(
    reference: str,
    request: PaymentUpdateStatusRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update payment status with state machine validation"""
    try:
        payment = db.query(Payment).filter(Payment.reference == reference).first()

        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found"
            )

        # Validate the state transition
        try:
            validate_status_transition(payment.status, request.status)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )

        # Update the payment status
        payment.status = request.status
        db.commit()
        db.refresh(payment)

        logger.info(f"Payment status updated to {request.status} for reference: {reference} by user: {user.get('phone', 'unknown')}")

        return {
            "message": "Payment status updated successfully",
            "payment": PaymentResponse.from_orm(payment)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating payment status: {str(e)}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update payment status"
        )


@router.post("/webhook")
def payment_webhook(
    request: WebhookRequest,
    db: Session = Depends(get_db)
):
    """Handle payment provider webhook with idempotency"""
    try:
        # Check for idempotency using provider_transaction_id if available
        if request.provider_transaction_id:
            # Check if this transaction ID has been processed before
            if redis_available:
                cache_key = f"webhook:{request.provider_transaction_id}"
                if redis_client.exists(cache_key):
                    logger.info(f"Webhook already processed for transaction ID: {request.provider_transaction_id}")
                    return {"message": "Webhook already processed", "status": "success"}

        # Find the payment by reference
        payment = db.query(Payment).filter(Payment.reference == request.reference).first()

        if not payment:
            logger.warning(f"Payment not found for reference: {request.reference}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found"
            )

        # Validate the state transition
        try:
            validate_status_transition(payment.status, request.status)
        except ValueError as e:
            logger.warning(f"Invalid state transition for payment {request.reference}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )

        # Update payment status and provider transaction ID if provided
        payment.status = request.status
        if request.provider_transaction_id:
            payment.provider_transaction_id = request.provider_transaction_id

        db.commit()
        db.refresh(payment)

        # Store in cache to ensure idempotency
        if request.provider_transaction_id and redis_available:
            cache_data = {
                "reference": request.reference,
                "status": request.status.value,
                "provider_transaction_id": request.provider_transaction_id,
                "timestamp": request.timestamp.isoformat()
            }
            redis_client.setex(cache_key, 3600, json.dumps(cache_data))  # Cache for 1 hour

        logger.info(f"Webhook processed successfully for reference: {request.reference}, status: {request.status}")

        return {"message": "Webhook processed successfully", "status": "success"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing webhook: {str(e)}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process webhook"
        )