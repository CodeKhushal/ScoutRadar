from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.auth.models import User
from app.modules.auth.oauth import OAuthProfile
from app.modules.auth.schemas import LoginRequest, RegisterRequest
from app.modules.auth.verification import issue_verification_code
from app.modules.workspaces.models import Workspace
from app.modules.workspaces.service import create_workspace_with_owner


async def register_user(db: AsyncSession, payload: RegisterRequest) -> tuple[User, Workspace, str]:
    existing = await db.execute(select(User.id).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise ConflictError("An account with this email already exists", code="EMAIL_EXISTS")

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            "An account with this email already exists", code="EMAIL_EXISTS"
        ) from exc

    workspace = await create_workspace_with_owner(
        db,
        owner=user,
        name=f"{user.name}'s Workspace",
        commit=False,
    )
    await issue_verification_code(db, user=user, enforce_cooldown=False)
    await db.commit()
    await db.refresh(user)
    await db.refresh(workspace)

    token = create_access_token(user.id)
    return user, workspace, token


async def authenticate_user(db: AsyncSession, payload: LoginRequest) -> tuple[User, str]:
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if (
        user is None
        or user.password_hash is None
        or not verify_password(payload.password, user.password_hash)
    ):
        raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise UnauthorizedError("Account is inactive", code="INACTIVE_USER")

    return user, create_access_token(user.id)


async def upsert_oauth_user(db: AsyncSession, profile: OAuthProfile) -> tuple[User, str]:
    """Sign in an existing OAuth user, link by verified email, or provision a new account."""
    by_subject = await db.execute(
        select(User).where(
            User.auth_provider == profile.provider,
            User.oauth_subject == profile.subject,
        )
    )
    user = by_subject.scalar_one_or_none()

    now = datetime.now(tz=UTC)
    if user is None:
        by_email = await db.execute(select(User).where(User.email == profile.email))
        user = by_email.scalar_one_or_none()
        if user is not None:
            # Link verified OAuth identity to existing account with the same verified email.
            if user.oauth_subject is None:
                user.auth_provider = profile.provider
                user.oauth_subject = profile.subject
            if not user.email_verified:
                user.email_verified = True
                user.email_verified_at = now
            await db.commit()
            await db.refresh(user)
        else:
            user = User(
                name=profile.name,
                email=profile.email,
                password_hash=None,
                auth_provider=profile.provider,
                oauth_subject=profile.subject,
                email_verified=True,
                email_verified_at=now,
            )
            db.add(user)
            await db.flush()
            await create_workspace_with_owner(
                db,
                owner=user,
                name=f"{user.name}'s Workspace",
                commit=False,
            )
            await db.commit()
            await db.refresh(user)

    if not user.is_active:
        raise UnauthorizedError("Account is inactive", code="INACTIVE_USER")

    return user, create_access_token(user.id)
