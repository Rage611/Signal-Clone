from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Nested user shape embedded in token responses
# ---------------------------------------------------------------------------
class UserInToken(BaseModel):
    id: int
    phone_or_username: str
    display_name: str
    avatar_url: Optional[str] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Public-facing user shape (used by /me and future protected routes)
# Never exposes password_hash or otp_code.
# ---------------------------------------------------------------------------
class UserPublic(BaseModel):
    id: int
    phone_or_username: str
    display_name: str
    avatar_url: Optional[str] = None
    is_online: bool
    last_seen_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    phone_or_username: str
    display_name: str
    password: str


class RegisterResponse(BaseModel):
    user_id: int
    phone_or_username: str
    display_name: str
    message: str


# ---------------------------------------------------------------------------
# OTP verification
# ---------------------------------------------------------------------------
class VerifyOTPRequest(BaseModel):
    phone_or_username: str
    otp: str


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    phone_or_username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInToken
