"""
Auth service — pure business logic, no HTTP concerns.

Custom exceptions raised here are caught in the router layer
and translated to the appropriate HTTP status codes.
"""
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.user import User
from app.core.security import hash_secret, verify_secret


# ---------------------------------------------------------------------------
# Custom domain exceptions
# ---------------------------------------------------------------------------
class UserAlreadyExistsError(Exception):
    """Raised when a registration attempt uses a phone/username already taken."""
    pass


class InvalidOTPError(Exception):
    """Raised when the provided OTP doesn't match or the user is not found."""
    pass


class UserNotVerifiedError(Exception):
    """Raised when login is attempted before OTP verification is complete."""
    pass


class InvalidCredentialsError(Exception):
    """Raised when the supplied password doesn't match the stored hash."""
    pass


# ---------------------------------------------------------------------------
# Mock OTP constant — always '123456' for this phase
# ---------------------------------------------------------------------------
MOCK_OTP = "123456"


# ---------------------------------------------------------------------------
# Service functions
# ---------------------------------------------------------------------------
async def register_user(
    db: AsyncSession,
    phone_or_username: str,
    display_name: str,
    password: str,
) -> User:
    """
    Create a new unverified user.

    - Checks uniqueness of phone_or_username (raises UserAlreadyExistsError if taken).
    - Hashes the password and the mock OTP using bcrypt.
    - Persists the row with is_verified=False.
    """
    existing = await db.execute(
        select(User).where(User.phone_or_username == phone_or_username)
    )
    if existing.scalar_one_or_none() is not None:
        raise UserAlreadyExistsError(f"'{phone_or_username}' is already registered")

    user = User(
        phone_or_username=phone_or_username,
        display_name=display_name,
        password_hash=hash_secret(password),
        otp_code=hash_secret(MOCK_OTP),  # hashed even though mocked — good habit
        is_verified=False,
        is_online=False,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def verify_otp(
    db: AsyncSession,
    phone_or_username: str,
    otp: str,
) -> User:
    """
    Verify the mock OTP for a registered user.

    - Looks up user by phone_or_username (raises InvalidOTPError if not found).
    - Verifies the hashed OTP matches (raises InvalidOTPError if wrong).
    - Sets is_verified=True and clears otp_code.
    """
    result = await db.execute(
        select(User).where(User.phone_or_username == phone_or_username)
    )
    user = result.scalar_one_or_none()

    if user is None or user.otp_code is None or not verify_secret(otp, user.otp_code):
        raise InvalidOTPError("Invalid OTP or user not found")

    user.is_verified = True
    user.otp_code = None  # clear after successful verification
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(
    db: AsyncSession,
    phone_or_username: str,
    password: str,
) -> User:
    """
    Authenticate a verified user with their password.

    Raises:
      UserNotVerifiedError  — OTP not yet completed
      InvalidCredentialsError — password mismatch or user not found
    """
    result = await db.execute(
        select(User).where(User.phone_or_username == phone_or_username)
    )
    user = result.scalar_one_or_none()

    # Deliberately use the same error for "not found" and "wrong password"
    # to avoid username enumeration attacks.
    if user is None or not verify_secret(password, user.password_hash):
        raise InvalidCredentialsError("Invalid credentials")

    if not user.is_verified:
        raise UserNotVerifiedError("Account is not yet verified — please complete OTP verification")

    # Update presence fields on successful login
    user.is_online = True
    user.last_seen_at = datetime.now(tz=timezone.utc)
    await db.commit()
    await db.refresh(user)
    return user
