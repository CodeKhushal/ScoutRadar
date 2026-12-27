import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.email import EmailSender, OutboundEmail, get_email_sender
from app.core.exceptions import AppError, BadRequestError
from app.modules.auth.models import EmailVerificationCode, User

logger = logging.getLogger(__name__)


def generate_otp_code() -> str:
    """Generate a cryptographically random 6-digit OTP code."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp_code(code: str, *, secret: str) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        code.strip().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


async def issue_verification_code(
    db: AsyncSession,
    *,
    user: User,
    settings: Settings | None = None,
    email_sender: EmailSender | None = None,
    enforce_cooldown: bool = True,
) -> str:
    """Invalidate prior unconsumed OTPs, persist a new hashed OTP, and send email."""
    cfg = settings or get_settings()
    now = datetime.now(tz=UTC)

    if enforce_cooldown:
        latest_stmt = (
            select(EmailVerificationCode)
            .where(EmailVerificationCode.user_id == user.id)
            .order_by(EmailVerificationCode.created_at.desc())
            .limit(1)
        )
        latest = (await db.execute(latest_stmt)).scalar_one_or_none()
        if latest is not None:
            elapsed = (now - latest.created_at).total_seconds()
            if elapsed < cfg.email_otp_resend_cooldown_seconds:
                wait_seconds = int(cfg.email_otp_resend_cooldown_seconds - elapsed) + 1
                raise AppError(
                    code="OTP_COOLDOWN_ACTIVE",
                    message=(
                        f"Please wait {wait_seconds}s before requesting a new verification code."
                    ),
                    status_code=429,
                )

    # Mark any previous unconsumed OTPs as consumed so only the latest code is valid.
    await db.execute(
        update(EmailVerificationCode)
        .where(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )

    code = generate_otp_code()
    record = EmailVerificationCode(
        user_id=user.id,
        code_hash=hash_otp_code(code, secret=cfg.jwt_secret_key),
        expires_at=now + timedelta(minutes=cfg.email_otp_expire_minutes),
        attempts=0,
    )
    db.add(record)
    await db.flush()

    sender = email_sender or get_email_sender(cfg)
    body = (
        f"Hi {user.name},\n\n"
        f"Your ScoutRadar email verification code is: {code}\n\n"
        f"This code expires in {cfg.email_otp_expire_minutes} minutes.\n"
        "If you did not create a ScoutRadar account, you can safely ignore this email."
    )
    try:
        await sender.send(
            OutboundEmail(
                to=user.email,
                subject="Verify your ScoutRadar email",
                text_body=body,
            )
        )
    except Exception:
        logger.exception("Failed to send verification email", extra={"user_id": str(user.id)})
    return code


async def verify_user_email_otp(
    db: AsyncSession,
    *,
    email: str,
    code: str,
    settings: Settings | None = None,
) -> User:
    cfg = settings or get_settings()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None:
        raise BadRequestError("Invalid or expired verification code", code="INVALID_OTP")

    if user.email_verified:
        return user

    latest_stmt = (
        select(EmailVerificationCode)
        .where(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.consumed_at.is_(None),
        )
        .order_by(EmailVerificationCode.created_at.desc())
        .limit(1)
    )
    record = (await db.execute(latest_stmt)).scalar_one_or_none()
    now = datetime.now(tz=UTC)

    if record is None or record.expires_at < now:
        raise BadRequestError("Invalid or expired verification code", code="INVALID_OTP")

    if record.attempts >= cfg.email_otp_max_attempts:
        record.consumed_at = now
        await db.commit()
        raise BadRequestError(
            "Too many failed attempts. Please request a new verification code.",
            code="OTP_MAX_ATTEMPTS",
        )

    expected_hash = record.code_hash
    supplied_hash = hash_otp_code(code, secret=cfg.jwt_secret_key)
    if not hmac.compare_digest(expected_hash, supplied_hash):
        record.attempts += 1
        if record.attempts >= cfg.email_otp_max_attempts:
            record.consumed_at = now
        await db.commit()
        raise BadRequestError("Invalid or expired verification code", code="INVALID_OTP")

    record.consumed_at = now
    user.email_verified = True
    user.email_verified_at = now
    await db.commit()
    await db.refresh(user)
    return user
