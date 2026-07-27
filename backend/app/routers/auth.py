"""
Auth router — thin HTTP layer. All business logic lives in auth_service.
"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    InvalidTokenError,
)
from app.core.config import settings
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserInToken,
    UserPublic,
    VerifyOTPRequest,
)
from app.services.auth_service import (
    InvalidCredentialsError,
    InvalidOTPError,
    UserAlreadyExistsError,
    UserNotVerifiedError,
    authenticate_user,
    register_user,
    verify_otp,
)
from sqlalchemy import select

router = APIRouter(tags=["auth"])

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_REFRESH_COOKIE_NAME = "refresh_token"
_REFRESH_COOKIE_MAX_AGE = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60  # seconds


def _set_refresh_cookie(response: Response, token: str) -> None:
    is_prod = settings.ENVIRONMENT == "prod"
    response.set_cookie(
        key=_REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=is_prod,        # Secure only in prod (HTTPS); plain HTTP in dev/testing
        samesite="lax",
        max_age=_REFRESH_COOKIE_MAX_AGE,
        path="/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    is_prod = settings.ENVIRONMENT == "prod"
    response.delete_cookie(
        key=_REFRESH_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=is_prod,
        samesite="lax",
    )


# ---------------------------------------------------------------------------
# POST /api/auth/register
# ---------------------------------------------------------------------------
@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    try:
        user = await register_user(db, body.phone_or_username, body.display_name, body.password)
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    return RegisterResponse(
        user_id=user.id,
        phone_or_username=user.phone_or_username,
        display_name=user.display_name,
        message="OTP sent, use 123456 to verify",
    )


# ---------------------------------------------------------------------------
# POST /api/auth/verify-otp
# ---------------------------------------------------------------------------
@router.post("/verify-otp")
async def verify_otp_route(body: VerifyOTPRequest, db: AsyncSession = Depends(get_db)):
    try:
        user = await verify_otp(db, body.phone_or_username, body.otp)
    except InvalidOTPError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return {"message": f"Account verified successfully. Welcome, {user.display_name}!"}


# ---------------------------------------------------------------------------
# POST /api/auth/login
# ---------------------------------------------------------------------------
@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    try:
        user = await authenticate_user(db, body.phone_or_username, body.password)
    except UserNotVerifiedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    _set_refresh_cookie(response, refresh_token)

    return TokenResponse(
        access_token=access_token,
        user=UserInToken.model_validate(user),
    )


# ---------------------------------------------------------------------------
# POST /api/auth/refresh
# ---------------------------------------------------------------------------
@router.post("/refresh", response_model=TokenResponse)
async def refresh(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    refresh_token = request.cookies.get(_REFRESH_COOKIE_NAME)
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token cookie missing",
        )

    try:
        payload = decode_token(refresh_token)
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid or expired",
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    # Rotate: issue a brand-new refresh token (prevents indefinite reuse)
    new_access_token = create_access_token(user.id)
    new_refresh_token = create_refresh_token(user.id)
    _set_refresh_cookie(response, new_refresh_token)

    return TokenResponse(
        access_token=new_access_token,
        user=UserInToken.model_validate(user),
    )


# ---------------------------------------------------------------------------
# POST /api/auth/logout  (requires valid access token)
# ---------------------------------------------------------------------------
@router.post("/logout")
async def logout(
    response: Response,
    _current_user: User = Depends(get_current_user),
):
    """
    Clears the refresh token cookie. The access token is NOT invalidated server-side —
    it will continue to be accepted until it naturally expires (typically 30 minutes).
    This is a known and intentional limitation of stateless JWT-based auth:
    short-lived access tokens are the mitigation strategy. A token blacklist /
    Redis-based revocation list would be needed to invalidate them immediately.
    """
    _clear_refresh_cookie(response)
    return {"message": "Logged out successfully"}


# ---------------------------------------------------------------------------
# GET /api/auth/me  (requires valid access token)
# ---------------------------------------------------------------------------
@router.get("/me", response_model=UserPublic)
async def me(current_user: User = Depends(get_current_user)):
    return UserPublic.model_validate(current_user)
