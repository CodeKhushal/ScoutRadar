from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError, BadRequestError, UnauthorizedError
from app.modules.auth.models import User
from app.modules.auth.oauth import (
    GITHUB_EMAILS_URL,
    GITHUB_TOKEN_URL,
    GITHUB_USER_URL,
    GOOGLE_TOKEN_URL,
    GOOGLE_USERINFO_URL,
    OAuthProfile,
    build_authorization_url,
    create_oauth_state,
    exchange_code_for_profile,
    get_oauth_provider_status,
    verify_oauth_state,
)
from app.modules.auth.service import upsert_oauth_user
from app.modules.workspaces.models import WorkspaceMember


def _settings(**overrides) -> Settings:
    defaults = {
        "jwt_secret_key": "test-oauth-secret-key-at-least-32-bytes-long",
        "oauth_redirect_base_url": "http://localhost:8000",
        "frontend_url": "http://localhost:5173",
        "google_client_id": "g-client-id",
        "google_client_secret": "g-client-secret",
        "github_client_id": "gh-client-id",
        "github_client_secret": "gh-client-secret",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_oauth_state_round_trip_and_mismatch() -> None:
    cfg = _settings()
    state = create_oauth_state("google", settings=cfg)
    verify_oauth_state(state, "google", settings=cfg)

    with pytest.raises(UnauthorizedError, match="mismatch"):
        verify_oauth_state(state, "github", settings=cfg)

    with pytest.raises(UnauthorizedError):
        verify_oauth_state("not-a-valid-state", "google", settings=cfg)


def test_build_authorization_url_for_google_and_github() -> None:
    cfg = _settings()
    provider, g_url = build_authorization_url("google", settings=cfg)
    assert provider == "google"
    g_qs = parse_qs(urlsplit(g_url).query)
    assert g_qs["client_id"] == ["g-client-id"]
    assert g_qs["redirect_uri"] == ["http://localhost:8000/api/v1/auth/oauth/google/callback"]
    assert "state" in g_qs

    provider, gh_url = build_authorization_url("github", settings=cfg)
    assert provider == "github"
    gh_qs = parse_qs(urlsplit(gh_url).query)
    assert gh_qs["client_id"] == ["gh-client-id"]
    assert gh_qs["redirect_uri"] == ["http://localhost:8000/api/v1/auth/oauth/github/callback"]

    with pytest.raises(BadRequestError):
        build_authorization_url("gitlab", settings=cfg)

    unconfigured = _settings(google_client_id="", google_client_secret="")
    assert get_oauth_provider_status(unconfigured) == {"google": False, "github": True}
    with pytest.raises(AppError, match="GOOGLE_CLIENT_ID"):
        build_authorization_url("google", settings=unconfigured)


async def test_exchange_google_code_for_verified_profile() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == GOOGLE_TOKEN_URL:
            return httpx.Response(200, json={"access_token": "g-tok"})
        if url == GOOGLE_USERINFO_URL:
            return httpx.Response(
                200,
                json={
                    "sub": "google-sub-123",
                    "email": "Ada@Example.com",
                    "email_verified": True,
                    "name": "Ada Lovelace",
                },
            )
        return httpx.Response(404)

    profile = await exchange_code_for_profile(
        "google",
        code="auth-code",
        settings=_settings(),
        transport=httpx.MockTransport(handler),
    )
    assert profile == OAuthProfile(
        provider="google",
        subject="google-sub-123",
        email="ada@example.com",
        name="Ada Lovelace",
    )


async def test_exchange_google_rejects_unverified_email() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == GOOGLE_TOKEN_URL:
            return httpx.Response(200, json={"access_token": "g-tok"})
        return httpx.Response(
            200,
            json={
                "sub": "google-sub-123",
                "email": "unverified@example.com",
                "email_verified": False,
            },
        )

    with pytest.raises(UnauthorizedError, match="verified email"):
        await exchange_code_for_profile(
            "google",
            code="auth-code",
            settings=_settings(),
            transport=httpx.MockTransport(handler),
        )


async def test_exchange_github_picks_primary_verified_email() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == GITHUB_TOKEN_URL:
            return httpx.Response(200, json={"access_token": "gh-tok"})
        if url == GITHUB_USER_URL:
            return httpx.Response(200, json={"id": 424242, "login": "octocat", "name": "Octo Cat"})
        if url == GITHUB_EMAILS_URL:
            return httpx.Response(
                200,
                json=[
                    {"email": "alt@example.com", "primary": False, "verified": True},
                    {"email": "primary@example.com", "primary": True, "verified": True},
                ],
            )
        return httpx.Response(404)

    profile = await exchange_code_for_profile(
        "github",
        code="gh-code",
        settings=_settings(),
        transport=httpx.MockTransport(handler),
    )
    assert profile == OAuthProfile(
        provider="github",
        subject="424242",
        email="primary@example.com",
        name="Octo Cat",
    )


async def test_oauth_user_provisioning_linking_and_routes(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # 1. Provision a brand-new OAuth user + personal workspace.
    user, token = await upsert_oauth_user(
        db_session,
        OAuthProfile(
            provider="google",
            subject="g-new-1",
            email="oauth.new@example.com",
            name="OAuth New",
        ),
    )
    assert user.auth_provider == "google"
    assert user.password_hash is None
    assert token

    memberships = (
        (
            await db_session.execute(
                select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )
    assert len(memberships) == 1

    # 2. Password login fails cleanly on OAuth-only account.
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "oauth.new@example.com", "password": "any-password"},
    )
    assert bad_login.status_code == 401

    # 3. Signing in again with same provider + subject returns the same user.
    same_user, _ = await upsert_oauth_user(
        db_session,
        OAuthProfile(
            provider="google",
            subject="g-new-1",
            email="oauth.new@example.com",
            name="OAuth New",
        ),
    )
    assert same_user.id == user.id

    # 4. Existing local user gets linked on verified OAuth email match.
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Local User",
            "email": "link.me@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    linked, _ = await upsert_oauth_user(
        db_session,
        OAuthProfile(
            provider="github",
            subject="gh-999",
            email="link.me@example.com",
            name="Local User",
        ),
    )
    assert str(linked.id) == reg.json()["user"]["id"]
    assert linked.auth_provider == "github"
    assert linked.oauth_subject == "gh-999"

    # 5. Providers endpoint returns configured booleans without leaking secrets.
    prov = await client.get("/api/v1/auth/oauth/providers")
    assert prov.status_code == 200
    assert set(prov.json().keys()) == {"google", "github"}

    # 6. Callback with missing params redirects cleanly to frontend with error query param.
    cb = await client.get("/api/v1/auth/oauth/google/callback", follow_redirects=False)
    assert cb.status_code == 302
    assert "/oauth/callback?error=" in cb.headers["location"]

    # 7. Callback with valid state & mocked exchange returns token in URL fragment (#token=...).
    from unittest.mock import AsyncMock, patch

    cfg = _settings()
    valid_state = create_oauth_state("github", settings=cfg)
    mock_profile = OAuthProfile(
        provider="github",
        subject="gh-cb-1",
        email="cb.user@example.com",
        name="Callback User",
    )
    with (
        patch("app.modules.auth.router.get_settings", return_value=cfg),
        patch(
            "app.modules.auth.router.oauth.exchange_code_for_profile",
            new=AsyncMock(return_value=mock_profile),
        ),
    ):
        cb_ok = await client.get(
            f"/api/v1/auth/oauth/github/callback?code=ok-code&state={valid_state}",
            follow_redirects=False,
        )
    assert cb_ok.status_code == 302
    assert cb_ok.headers["location"].startswith("http://localhost:5173/oauth/callback#token=")
    persisted = (
        await db_session.execute(select(User).where(User.email == "cb.user@example.com"))
    ).scalar_one_or_none()
    assert persisted is not None
