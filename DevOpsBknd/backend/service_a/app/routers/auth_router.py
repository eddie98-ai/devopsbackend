from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User
from ..schemas import UserCreate, UserLogin, Token, ValidateTokenResponse
from ..auth import hash_password, verify_password, create_access_token, verify_token
from ..config import settings
import logging
from redis import Redis
import json

# Setup logging
logger = logging.getLogger(__name__)

# Initialize Redis client
try:
    redis_client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    redis_client.ping()  # Test connection
    redis_available = True
except:
    logger.warning("Redis is not available, proceeding without caching")
    redis_available = False

# Security scheme for Bearer token
security = HTTPBearer()

router = APIRouter()

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if user with phone already exists
    existing_user_by_phone = db.query(User).filter(User.phone == user.phone).first()
    if existing_user_by_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this phone number already exists"
        )

    # Check if user with email already exists
    existing_user_by_email = db.query(User).filter(User.email == user.email).first()
    if existing_user_by_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists"
        )

    # Hash the password
    hashed_password = hash_password(user.password)

    # Create the new user
    db_user = User(
        phone=user.phone,
        email=user.email,
        password=hashed_password
    )

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    logger.info(f"User registered successfully with phone: {user.phone}")

    return {"message": "User registered successfully"}

@router.post("/login", response_model=Token)
def login(user_credentials: UserLogin, db: Session = Depends(get_db)):
    """Login a user and return JWT token"""
    # Find user by phone
    user = db.query(User).filter(User.phone == user_credentials.phone).first()

    if not user or not verify_password(user_credentials.password, user.password):
        logger.warning(f"Login failed for phone: {user_credentials.phone}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone or password"
        )

    # Create token payload
    token_data = {
        "user_id": user.id,
        "phone": user.phone,
        "email": user.email
    }

    # Create JWT token
    access_token = create_access_token(data=token_data)

    logger.info(f"User logged in successfully with phone: {user_credentials.phone}")

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }

@router.get("/validate", response_model=ValidateTokenResponse)
def validate_token(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    """Validate a JWT token"""
    token = credentials.credentials

    # Check if token is in cache
    if redis_available:
        cached_data = redis_client.get(f"token:{token}")
        if cached_data:
            logger.info(f"Token validated from cache: {token[:10]}...")
            cached_payload = json.loads(cached_data)
            return ValidateTokenResponse(valid=True, user=cached_payload)

    # Verify the token
    payload = verify_token(token)

    if payload is None:
        logger.warning(f"Invalid token provided: {token[:10]}...")
        return ValidateTokenResponse(valid=False)

    # Check if user still exists
    user = db.query(User).filter(User.id == payload.get("user_id")).first()
    if not user:
        logger.warning(f"Token valid but user not found: {payload.get('user_id')}")
        return ValidateTokenResponse(valid=False)

    # Cache the valid token if Redis is available
    if redis_available:
        redis_client.setex(
            f"token:{token}",
            settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # Expire in the same time as JWT
            json.dumps(payload)
        )

    logger.info(f"Token validated successfully: {token[:10]}...")
    return ValidateTokenResponse(valid=True, user=payload)