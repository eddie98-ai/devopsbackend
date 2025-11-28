from pydantic import BaseModel, Field
from typing import Optional

class UserCreate(BaseModel):
    phone: str = Field(..., min_length=10, max_length=15, description="User's phone number")
    email: str = Field(..., min_length=5, max_length=100, description="User's email address")
    password: str = Field(..., min_length=6, max_length=100, description="User's password")

class UserLogin(BaseModel):
    phone: str = Field(..., min_length=10, max_length=15, description="User's phone number")
    password: str = Field(..., min_length=6, max_length=100, description="User's password")

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    user_id: int
    phone: str
    email: str

class ValidateTokenResponse(BaseModel):
    valid: bool
    user: Optional[TokenData] = None