from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.email import OutboundEmail, SMTPEmailSender
from app.core.exceptions import AppError, BadRequestError
from app.modules.auth.models import EmailVerificationCode, User
from app.modules.auth.oauth import OAuthProfile
from app.modules.auth.service import upsert_oauth_user
from app.modules.auth.verification import (
    hash_otp_code,
    issue_verification_code,
    verify_user_email_otp,
)


async def test_registration_and_email_otp_verification_flow(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    sent_emails: list[OutboundEmail] = []

    class _FakeSender:
        async def send(self, message: OutboundEmail) -> None:
            sent_emails.append(message)

    with patch("app.modules.auth.verification.get_email_sender", return_value=_FakeSender()):
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Ada",
                "email": "verify.ada@example.com",
                "password": "StrongPassword123!",
            },
        )
    assert reg.status_code == 201, reg.text
    body = reg.json()
    assert body["verification_required"] is True
    assert body["user"]["email_verified"] is False
    assert len(sent_emails) == 1
    assert sent_emails[0].subject == "Verify your ScoutRadar email"

    # Extract 6-digit OTP from dispatched email and confirm DB stores only HMAC hash.
    import re

    match = re.search(r"(\d{6})", sent_emails[0].text_body)
    assert match is not None
    otp = match.group(1)

    user = (
        await db_session.execute(select(User).where(User.email == "verify.ada@example.com"))
    ).scalar_one()
    otp_row = (
        await db_session.execute(
            select(EmailVerificationCode).where(EmailVerificationCode.user_id == user.id)
        )
    ).scalar_one()
    assert otp_row.code_hash != otp
    assert len(otp_row.code_hash) == 64

    # Resend immediately hits 60s cooldown (429).
    cooldown = await client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "verify.ada@example.com"},
    )
    assert cooldown.status_code == 429
    assert cooldown.json()["error"]["code"] == "OTP_COOLDOWN_ACTIVE"

    # Unknown email returns generic 200 (no account enumeration).
    unknown = await client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "nobody@example.com"},
    )
    assert unknown.status_code == 200

    # Wrong OTP increments attempts and returns 400.
    wrong_otp = "000000" if otp != "000000" else "999999"
    bad = await client.post(
        "/api/v1/auth/verify-email",
        json={"email": "verify.ada@example.com", "code": wrong_otp},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "INVALID_OTP"

    # Valid OTP verifies email and returns a fresh JWT.
    ok = await client.post(
        "/api/v1/auth/verify-email",
        json={"email": "verify.ada@example.com", "code": otp},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["user"]["email_verified"] is True
    assert ok.json()["access_token"]

    # Already-verified resend returns generic 200 without sending another email.
    after_resend = await client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "verify.ada@example.com"},
    )
    assert after_resend.status_code == 200


async def test_otp_expiry_and_max_attempts_lockout(db_session: AsyncSession) -> None:
    cfg = Settings(
        jwt_secret_key="test-secret-for-otp-at-least-32-chars",
        email_otp_max_attempts=2,
        email_otp_resend_cooldown_seconds=60,
    )
    user = User(name="Lockout", email="lock@example.com", password_hash="hashed")
    db_session.add(user)
    await db_session.commit()

    code = await issue_verification_code(
        db_session, user=user, settings=cfg, enforce_cooldown=False
    )
    await db_session.commit()

    # Cooldown raises AppError 429.
    with pytest.raises(AppError) as exc_info:
        await issue_verification_code(db_session, user=user, settings=cfg, enforce_cooldown=True)
    assert exc_info.value.status_code == 429

    # Fail twice -> code consumed (max attempts reached).
    wrong = "111111" if code != "111111" else "222222"
    with pytest.raises(BadRequestError):
        await verify_user_email_otp(db_session, email="lock@example.com", code=wrong, settings=cfg)
    with pytest.raises(BadRequestError):
        await verify_user_email_otp(db_session, email="lock@example.com", code=wrong, settings=cfg)

    # Correct code is now rejected because record was consumed on lockout.
    with pytest.raises(BadRequestError):
        await verify_user_email_otp(db_session, email="lock@example.com", code=code, settings=cfg)

    # Expired code rejected.
    expired_rec = EmailVerificationCode(
        user_id=user.id,
        code_hash=hash_otp_code("654321", secret=cfg.jwt_secret_key),
        expires_at=datetime.now(tz=UTC) - timedelta(minutes=1),
        attempts=0,
    )
    db_session.add(expired_rec)
    await db_session.commit()
    with pytest.raises(BadRequestError):
        await verify_user_email_otp(
            db_session, email="lock@example.com", code="654321", settings=cfg
        )


async def test_oauth_users_are_marked_email_verified(db_session: AsyncSession) -> None:
    user, _ = await upsert_oauth_user(
        db_session,
        OAuthProfile(
            provider="google",
            subject="g-verified-1",
            email="verified.oauth@example.com",
            name="Verified OAuth",
        ),
    )
    assert user.email_verified is True
    assert user.email_verified_at is not None


async def test_smtp_email_sender_uses_tls_and_auth() -> None:
    sender = SMTPEmailSender(
        host="smtp.example.com",
        port=587,
        from_address="noreply@scoutradar.local",
        username="user@example.com",
        password="app-password",
        use_tls=True,
    )
    mock_smtp = MagicMock()
    mock_smtp.__enter__.return_value = mock_smtp

    with patch("app.core.email.smtplib.SMTP", return_value=mock_smtp):
        await sender.send(
            OutboundEmail(
                to="dev@example.com",
                subject="Verify your ScoutRadar email",
                text_body="Code: 123456",
            )
        )

    mock_smtp.starttls.assert_called_once()
    mock_smtp.login.assert_called_once_with("user@example.com", "app-password")
    mock_smtp.send_message.assert_called_once()
