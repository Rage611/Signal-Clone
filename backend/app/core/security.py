from datetime import datetime, timedelta, timezone
from passlib.context import CryptContext
from jose import JWTError, jwt
from app.core.config import settings

# ---------------------------------------------------------------------------
# Password / OTP hashing
# ---------------------------------------------------------------------------
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_secret(plain: str) -> str:
    """Hash a password or OTP using bcrypt."""
    return _pwd_context.hash(plain)


def verify_secret(plain: str, hashed: str) -> bool:
    """Verify a plain-text secret against its bcrypt hash."""
    return _pwd_context.verify(plain, hashed)


# ---------------------------------------------------------------------------
# Custom exception
# ---------------------------------------------------------------------------
class InvalidTokenError(Exception):
    """Raised when a JWT is missing, expired, or has an invalid signature/type."""
    pass


# ---------------------------------------------------------------------------
# JWT token helpers
# ---------------------------------------------------------------------------
def create_access_token(user_id: int) -> str:
    """Create a short-lived access JWT for the given user ID."""
    expire = datetime.now(tz=timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "exp": expire,
        "type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: int) -> str:
    """Create a long-lived refresh JWT for the given user ID."""
    expire = datetime.now(tz=timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "exp": expire,
        "type": "refresh",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """
    Decode and verify a JWT.

    Returns the payload dict on success.
    Raises InvalidTokenError if the token is expired, has a bad signature,
    or is otherwise malformed.  The caller is responsible for checking the
    'type' claim and raising the appropriate HTTP error.
    """
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError as exc:
        raise InvalidTokenError(f"Token validation failed: {exc}") from exc
