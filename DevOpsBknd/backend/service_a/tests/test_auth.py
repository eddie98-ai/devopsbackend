import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch
from app.main import app
from app.models import User
from app.auth import hash_password
from app.config import settings

client = TestClient(app)

# Mock database session for testing
@pytest.fixture
def mock_db_session():
    with patch("app.routers.auth_router.get_db") as mock_get_db:
        mock_session = MagicMock()
        mock_get_db.return_value = mock_session
        yield mock_session

# Test registration endpoint
def test_register_user_success(mock_db_session):
    # Mock user doesn't exist in database
    mock_db_session.query().filter().first.return_value = None

    response = client.post(
        "/auth/register",
        json={
            "phone": "+1234567890",
            "email": "test@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 201
    assert response.json() == {"message": "User registered successfully"}

def test_register_user_phone_exists(mock_db_session):
    # Mock user exists with the same phone
    mock_db_session.query().filter().first.return_value = User(
        id=1,
        phone="+1234567890",
        email="existing@example.com",
        password=hash_password("password123")
    )

    response = client.post(
        "/auth/register",
        json={
            "phone": "+1234567890",
            "email": "new@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]

def test_register_user_email_exists(mock_db_session):
    # Mock user exists with the same email (phone is different)
    mock_db_session.query().filter().first.return_value = None  # No user with same phone
    mock_db_session.query().filter().first.return_value = User(  # User with same email
        id=1,
        phone="+9876543210",
        email="test@example.com",
        password=hash_password("password123")
    )

    response = client.post(
        "/auth/register",
        json={
            "phone": "+1234567890",
            "email": "test@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]

# Test login endpoint
def test_login_success(mock_db_session):
    # Mock user exists in database
    mock_user = User(
        id=1,
        phone="+1234567890",
        email="test@example.com",
        password=hash_password("password123")
    )
    mock_db_session.query().filter().first.return_value = mock_user

    response = client.post(
        "/auth/login",
        json={
            "phone": "+1234567890",
            "password": "password123"
        }
    )

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"

def test_login_invalid_credentials(mock_db_session):
    # Mock user doesn't exist or password doesn't match
    mock_user = User(
        id=1,
        phone="+1234567890",
        email="test@example.com",
        password=hash_password("password123")
    )
    mock_db_session.query().filter().first.return_value = mock_user

    response = client.post(
        "/auth/login",
        json={
            "phone": "+1234567890",
            "password": "wrongpassword"
        }
    )

    assert response.status_code == 401
    assert "Invalid phone or password" in response.json()["detail"]

def test_login_user_not_found(mock_db_session):
    # Mock user doesn't exist in database
    mock_db_session.query().filter().first.return_value = None

    response = client.post(
        "/auth/login",
        json={
            "phone": "+1234567890",
            "password": "password123"
        }
    )

    assert response.status_code == 401
    assert "Invalid phone or password" in response.json()["detail"]

# Test token validation endpoint
def test_validate_token_valid(mock_db_session):
    # Mock a valid token and user exists
    valid_token = "valid_token"

    # Mock the auth.verify_token function to return valid payload
    with patch("app.routers.auth_router.verify_token") as mock_verify_token:
        mock_verify_token.return_value = {
            "user_id": 1,
            "phone": "+1234567890",
            "email": "test@example.com"
        }

        # Mock user exists
        mock_user = User(
            id=1,
            phone="+1234567890",
            email="test@example.com",
            password=hash_password("password123")
        )
        mock_db_session.query().filter().first.return_value = mock_user

        response = client.get(
            "/auth/validate",
            headers={"Authorization": f"Bearer {valid_token}"}
        )

        assert response.status_code == 200
        assert response.json()["valid"] is True
        assert response.json()["user"] is not None

def test_validate_token_invalid(mock_db_session):
    # Mock an invalid token
    invalid_token = "invalid_token"

    # Mock the auth.verify_token function to return None
    with patch("app.routers.auth_router.verify_token") as mock_verify_token:
        mock_verify_token.return_value = None

        response = client.get(
            "/auth/validate",
            headers={"Authorization": f"Bearer {invalid_token}"}
        )

        assert response.status_code == 200  # Returns 200 but with valid=False
        assert response.json()["valid"] is False

def test_validate_token_missing_header():
    response = client.get("/auth/validate")

    assert response.status_code == 401
    assert "Invalid or missing authorization header" in response.json()["detail"]

# Test health check endpoint
def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "auth-service"