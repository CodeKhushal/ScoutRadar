from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.core.exceptions import AppError
from app.core.security import create_access_token
from app.modules.auth import oauth, service, verification
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    LoginRequest,
    MessageResponse,
    OAuthProvidersResponse,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    TokenResponse,
    UserRead,
    VerifyEmailRequest,
)
from app.modules.workspaces.schemas import WorkspaceRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> RegisterResponse:
    user, workspace, token = await service.register_user(db, payload)
    return RegisterResponse(
        access_token=token,
        user=UserRead.model_validate(user),
        workspace=WorkspaceRead.model_validate(workspace),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    user, token = await service.authenticate_user(db, payload)
    return TokenResponse(
        access_token=token,
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead)
async def me(current_user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(current_user)


@router.post("/verify-email", response_model=TokenResponse)
async def verify_email(
    payload: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    user = await verification.verify_user_email_otp(
        db,
        email=payload.email,
        code=payload.code,
    )
    token = create_access_token(user.id)
    return TokenResponse(
        access_token=token,
        user=UserRead.model_validate(user),
    )


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification(
    payload: ResendVerificationRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    generic_msg = (
        "If an unverified account exists for that email, a new verification code has been sent."
    )
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if user is None or user.email_verified or not user.is_active:
        return MessageResponse(message=generic_msg)

    await verification.issue_verification_code(db, user=user, enforce_cooldown=True)
    await db.commit()
    return MessageResponse(message=generic_msg)


@router.get("/oauth/providers", response_model=OAuthProvidersResponse)
async def oauth_providers() -> OAuthProvidersResponse:
    status_map = oauth.get_oauth_provider_status()
    return OAuthProvidersResponse(google=status_map["google"], github=status_map["github"])


@router.get("/oauth/{provider}/start")
async def oauth_start(provider: str) -> RedirectResponse:
    _, auth_url = oauth.build_authorization_url(provider)
    return RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)


@router.get("/oauth/{provider}/callback")
async def oauth_callback(
    provider: str,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    settings = get_settings()
    frontend_cb = f"{settings.frontend_url.rstrip('/')}/oauth/callback"

    if error or not code or not state:
        reason = error or "missing_oauth_parameters"
        return RedirectResponse(
            url=f"{frontend_cb}?error={quote(reason)}",
            status_code=status.HTTP_302_FOUND,
        )

    try:
        provider_name = oauth._validate_provider(provider)
        oauth.verify_oauth_state(state, provider_name, settings=settings)
        profile = await oauth.exchange_code_for_profile(provider_name, code=code, settings=settings)
        _, token = await service.upsert_oauth_user(db, profile)
    except AppError as exc:
        return RedirectResponse(
            url=f"{frontend_cb}?error={quote(exc.message)}",
            status_code=status.HTTP_302_FOUND,
        )

    # Deliver token in URL fragment (#token=...) so it is never sent to server logs or Referer.
    return RedirectResponse(
        url=f"{frontend_cb}#token={quote(token)}",
        status_code=status.HTTP_302_FOUND,
    )
