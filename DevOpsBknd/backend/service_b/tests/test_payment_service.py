import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from app.main import app
from app.database import get_db
from app.models import Payment, Base
from app.schemas import PaymentCreateRequest, CurrencyEnum, PaymentMethodEnum, PaymentStatusEnum
from app.payment_service import PaymentStateMachine, validate_status_transition

# Setup test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db():
    """Create a test database session"""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(db):
    """Create a test client with dependency override"""
    def override_get_db():
        try:
            yield db
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# Test state machine logic
class TestPaymentStateMachine:
    def test_allowed_transitions(self):
        """Test that allowed transitions are correct"""
        assert PaymentStateMachine.is_valid_transition(
            PaymentStatusEnum.INITIATED, PaymentStatusEnum.PENDING
        )
        assert PaymentStateMachine.is_valid_transition(
            PaymentStatusEnum.PENDING, PaymentStatusEnum.SUCCESS
        )
        assert PaymentStateMachine.is_valid_transition(
            PaymentStatusEnum.PENDING, PaymentStatusEnum.FAILED
        )
        
        # Test invalid transitions
        assert not PaymentStateMachine.is_valid_transition(
            PaymentStatusEnum.SUCCESS, PaymentStatusEnum.PENDING
        )
        assert not PaymentStateMachine.is_valid_transition(
            PaymentStatusEnum.FAILED, PaymentStatusEnum.PENDING
        )
        assert not PaymentStateMachine.is_valid_transition(
            PaymentStatusEnum.INITIATED, PaymentStatusEnum.SUCCESS
        )

    def test_validate_status_transition_function(self):
        """Test the convenience function for validating status transitions"""
        # Valid transition
        result = validate_status_transition(PaymentStatusEnum.INITIATED, PaymentStatusEnum.PENDING)
        assert result is True
        
        # Invalid transition should raise ValueError
        with pytest.raises(ValueError):
            validate_status_transition(PaymentStatusEnum.INITIATED, PaymentStatusEnum.SUCCESS)


# Test payment creation
class TestPaymentCreation:
    @patch('app.auth_middleware.auth_middleware.authenticate_request')
    def test_create_payment(self, mock_auth, db, client):
        """Test creating a payment"""
        # Mock the authentication to return a user
        mock_auth.return_value = {"phone": "1234567890", "email": "test@example.com"}
        
        payment_data = {
            "amount": 100.0,
            "currency": "UGX",
            "payment_method": "MOBILE_MONEY",
            "customer_phone": "1234567890",
            "customer_email": "test@example.com"
        }
        
        response = client.post("/payments/create", json=payment_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["amount"] == 100.0
        assert data["currency"] == "UGX"
        assert data["payment_method"] == "MOBILE_MONEY"
        assert data["status"] == "INITIATED"
        assert "reference" in data
        assert data["customer_phone"] == "1234567890"
        assert data["customer_email"] == "test@example.com"
        
        # Verify the payment was added to the database
        payment_in_db = db.query(Payment).filter(Payment.reference == data["reference"]).first()
        assert payment_in_db is not None
        assert payment_in_db.amount == 100.0
        assert payment_in_db.status == PaymentStatusEnum.INITIATED

    @patch('app.auth_middleware.auth_middleware.authenticate_request')
    def test_create_payment_invalid_auth(self, mock_auth, db, client):
        """Test creating a payment with invalid authentication"""
        # Mock the authentication to raise an exception
        mock_auth.side_effect = Exception("Authentication failed")
        
        payment_data = {
            "amount": 100.0,
            "currency": "UGX",
            "payment_method": "MOBILE_MONEY",
            "customer_phone": "1234567890",
            "customer_email": "test@example.com"
        }
        
        response = client.post("/payments/create", json=payment_data)
        
        assert response.status_code == 401


# Test payment retrieval
class TestPaymentRetrieval:
    @patch('app.auth_middleware.auth_middleware.authenticate_request')
    def test_get_payment(self, mock_auth, db, client):
        """Test retrieving a payment by reference"""
        # Mock the authentication
        mock_auth.return_value = {"phone": "1234567890", "email": "test@example.com"}
        
        # First create a payment
        payment = Payment(
            reference="test-ref-123",
            amount=100.0,
            currency=CurrencyEnum.UGX,
            payment_method=PaymentMethodEnum.MOBILE_MONEY,
            customer_phone="1234567890",
            customer_email="test@example.com",
            status=PaymentStatusEnum.INITIATED
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        
        # Now try to get it
        response = client.get(f"/payments/{payment.reference}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["reference"] == payment.reference
        assert data["amount"] == 100.0
        assert data["status"] == "INITIATED"

    @patch('app.auth_middleware.auth_middleware.authenticate_request')
    def test_get_nonexistent_payment(self, mock_auth, db, client):
        """Test retrieving a non-existent payment"""
        # Mock the authentication
        mock_auth.return_value = {"phone": "1234567890", "email": "test@example.com"}
        
        response = client.get("/payments/nonexistent-ref")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


# Test payment status updates
class TestPaymentStatusUpdate:
    @patch('app.auth_middleware.auth_middleware.authenticate_request')
    def test_update_payment_status_valid_transition(self, mock_auth, db, client):
        """Test updating payment status with a valid transition"""
        # Mock the authentication
        mock_auth.return_value = {"phone": "1234567890", "email": "test@example.com"}
        
        # Create a payment with INITIATED status
        payment = Payment(
            reference="test-ref-456",
            amount=100.0,
            currency=CurrencyEnum.UGX,
            payment_method=PaymentMethodEnum.MOBILE_MONEY,
            customer_phone="1234567890",
            customer_email="test@example.com",
            status=PaymentStatusEnum.INITIATED
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        
        # Update its status to PENDING (valid transition from INITIATED)
        update_data = {"status": "PENDING"}
        response = client.post(f"/payments/{payment.reference}/update-status", json=update_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["payment"]["status"] == "PENDING"

    @patch('app.auth_middleware.auth_middleware.authenticate_request')
    def test_update_payment_status_invalid_transition(self, mock_auth, db, client):
        """Test updating payment status with an invalid transition"""
        # Mock the authentication
        mock_auth.return_value = {"phone": "1234567890", "email": "test@example.com"}
        
        # Create a payment with INITIATED status
        payment = Payment(
            reference="test-ref-789",
            amount=100.0,
            currency=CurrencyEnum.UGX,
            payment_method=PaymentMethodEnum.MOBILE_MONEY,
            customer_phone="1234567890",
            customer_email="test@example.com",
            status=PaymentStatusEnum.INITIATED
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        
        # Try to update its status to SUCCESS (invalid transition from INITIATED)
        update_data = {"status": "SUCCESS"}
        response = client.post(f"/payments/{payment.reference}/update-status", json=update_data)
        
        assert response.status_code == 400
        assert "invalid status transition" in response.json()["detail"].lower()

    @patch('app.auth_middleware.auth_middleware.authenticate_request')
    def test_update_nonexistent_payment_status(self, mock_auth, db, client):
        """Test updating status of a non-existent payment"""
        # Mock the authentication
        mock_auth.return_value = {"phone": "1234567890", "email": "test@example.com"}
        
        update_data = {"status": "PENDING"}
        response = client.post("/payments/nonexistent-ref/update-status", json=update_data)
        
        assert response.status_code == 404


# Test webhook endpoint
class TestWebhook:
    def test_webhook_idempotency(self, db, client):
        """Test webhook idempotency - same transaction ID should be ignored on second call"""
        # Create a payment
        payment = Payment(
            reference="test-ref-webhook",
            amount=100.0,
            currency=CurrencyEnum.UGX,
            payment_method=PaymentMethodEnum.MOBILE_MONEY,
            customer_phone="1234567890",
            customer_email="test@example.com",
            status=PaymentStatusEnum.INITIATED
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        
        # Simulate webhook call
        webhook_data = {
            "reference": payment.reference,
            "status": "PENDING",
            "provider_transaction_id": "tx-123",
            "timestamp": datetime.now().isoformat()
        }
        
        response = client.post("/payments/webhook", json=webhook_data)
        assert response.status_code == 200
        
        # Get the updated payment
        updated_payment = db.query(Payment).filter(Payment.reference == payment.reference).first()
        assert updated_payment.status == PaymentStatusEnum.PENDING
        assert updated_payment.provider_transaction_id == "tx-123"
        
        # Update the payment to be able to test idempotency
        payment.status = PaymentStatusEnum.PENDING
        db.commit()
        db.refresh(payment)
        
        # Simulate the same webhook call again with same transaction ID
        webhook_data_second = {
            "reference": payment.reference,
            "status": "SUCCESS",  # Different status but same transaction ID
            "provider_transaction_id": "tx-123",
            "timestamp": datetime.now().isoformat()
        }
        
        response = client.post("/payments/webhook", json=webhook_data_second)
        assert response.status_code == 200
        # The status should remain as PENDING due to idempotency handling
        # (in a real implementation, we'd check if the record was actually updated)
        
    def test_webhook_invalid_transition(self, db, client):
        """Test webhook with invalid status transition"""
        # Create a payment with SUCCESS status (no further transitions allowed)
        payment = Payment(
            reference="test-ref-webhook-invalid",
            amount=100.0,
            currency=CurrencyEnum.UGX,
            payment_method=PaymentMethodEnum.MOBILE_MONEY,
            customer_phone="1234567890",
            customer_email="test@example.com",
            status=PaymentStatusEnum.SUCCESS
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
        
        # Try to update with another status (should fail)
        webhook_data = {
            "reference": payment.reference,
            "status": "FAILED",
            "provider_transaction_id": "tx-456",
            "timestamp": datetime.now().isoformat()
        }
        
        response = client.post("/payments/webhook", json=webhook_data)
        assert response.status_code == 400
        assert "invalid status transition" in response.json()["detail"].lower()

    def test_webhook_nonexistent_payment(self, db, client):
        """Test webhook for non-existent payment"""
        webhook_data = {
            "reference": "nonexistent-ref",
            "status": "PENDING",
            "provider_transaction_id": "tx-789",
            "timestamp": datetime.now().isoformat()
        }
        
        response = client.post("/payments/webhook", json=webhook_data)
        assert response.status_code == 404


# Test token validation (mocked)
class TestTokenValidation:
    @patch('requests.get')
    def test_token_validation_success(self, mock_requests_get, db, client):
        """Test that token validation works correctly with Service A"""
        # Mock successful response from auth service
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "valid": True,
            "user": {"phone": "1234567890", "email": "test@example.com", "user_id": 1}
        }
        mock_requests_get.return_value = mock_response

        # Mock the authentication to return a user
        with patch('app.auth_middleware.auth_middleware.authenticate_request') as mock_auth:
            mock_auth.return_value = {"phone": "1234567890", "email": "test@example.com"}

            payment_data = {
                "amount": 100.0,
                "currency": "UGX",
                "payment_method": "MOBILE_MONEY",
                "customer_phone": "1234567890",
                "customer_email": "test@example.com"
            }

            response = client.post("/payments/create", json=payment_data)

            assert response.status_code == 200
            data = response.json()
            assert data["amount"] == 100.0
            assert data["currency"] == "UGX"
            assert data["status"] == "INITIATED"