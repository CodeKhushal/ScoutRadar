from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlencode

import httpx
import jwt

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError, BadRequestError, UnauthorizedError

OAuthProviderName = Literal["google", "github"]
SUPPORTED_OAUTH_PROVIDERS = ("google", "github")
OAUTH_STATE_ISSUER = "scoutradar-oauth-state"

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

GITHUB_AUTH_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"
GITHUB_EMAILS_URL = "https://api.github.com/user/emails"


@dataclass(frozen=True)
class OAuthProfile:
    provider: OAuthProviderName
    subject: str
    email: str
    name: str


def _validate_provider(provider: str) -> OAuthProviderName:
    normalized = provider.strip().lower()
    if normalized == "google":
        return "google"
    if normalized == "github":
        return "github"
    raise BadRequestError(
        f"Unsupported OAuth provider '{provider}'",
        code="UNSUPPORTED_OAUTH_PROVIDER",
    )


def get_oauth_provider_status(settings: Settings | None = None) -> dict[str, bool]:
    cfg = settings or get_settings()
    return {
        "google": bool(cfg.google_client_id and cfg.google_client_secret),
        "github": bool(cfg.github_client_id and cfg.github_client_secret),
    }


def _callback_url(provider: OAuthProviderName, settings: Settings) -> str:
    base = settings.oauth_redirect_base_url.rstrip("/")
    return f"{base}/api/v1/auth/oauth/{provider}/callback"


def create_oauth_state(provider: OAuthProviderName, *, settings: Settings | None = None) -> str:
    cfg = settings or get_settings()
    now = datetime.now(tz=UTC)
    payload = {
        "iss": OAUTH_STATE_ISSUER,
        "provider": provider,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=cfg.oauth_state_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, cfg.jwt_secret_key, algorithm=cfg.jwt_algorithm)


def verify_oauth_state(
    state: str,
    expected_provider: OAuthProviderName,
    *,
    settings: Settings | None = None,
) -> None:
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(
            state,
            cfg.jwt_secret_key,
            algorithms=[cfg.jwt_algorithm],
            issuer=OAUTH_STATE_ISSUER,
            options={"require": ["iss", "provider", "iat", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError(
            "Invalid or expired OAuth state", code="INVALID_OAUTH_STATE"
        ) from exc

    if payload.get("provider") != expected_provider:
        raise UnauthorizedError("OAuth state provider mismatch", code="INVALID_OAUTH_STATE")


def build_authorization_url(
    provider: str,
    *,
    settings: Settings | None = None,
) -> tuple[OAuthProviderName, str]:
    cfg = settings or get_settings()
    name = _validate_provider(provider)
    status_map = get_oauth_provider_status(cfg)
    if not status_map[name]:
        env_prefix = name.upper()
        raise AppError(
            code="OAUTH_NOT_CONFIGURED",
            message=(
                f"{name.title()} OAuth is not configured. "
                f"Set {env_prefix}_CLIENT_ID and {env_prefix}_CLIENT_SECRET."
            ),
            status_code=503,
        )

    state = create_oauth_state(name, settings=cfg)
    redirect_uri = _callback_url(name, cfg)

    if name == "google":
        params = {
            "client_id": cfg.google_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "access_type": "online",
            "prompt": "select_account",
        }
        return name, f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    params = {
        "client_id": cfg.github_client_id,
        "redirect_uri": redirect_uri,
        "scope": "read:user user:email",
        "state": state,
    }
    return name, f"{GITHUB_AUTH_URL}?{urlencode(params)}"


async def exchange_code_for_profile(
    provider: str,
    *,
    code: str,
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> OAuthProfile:
    cfg = settings or get_settings()
    name = _validate_provider(provider)
    redirect_uri = _callback_url(name, cfg)

    if name == "google":
        return await _exchange_google(
            code=code,
            redirect_uri=redirect_uri,
            settings=cfg,
            transport=transport,
        )
    return await _exchange_github(
        code=code,
        redirect_uri=redirect_uri,
        settings=cfg,
        transport=transport,
    )


async def _exchange_google(
    *,
    code: str,
    redirect_uri: str,
    settings: Settings,
    transport: httpx.AsyncBaseTransport | None,
) -> OAuthProfile:
    if not settings.google_client_id or not settings.google_client_secret:
        raise AppError(
            code="OAUTH_NOT_CONFIGURED",
            message="Google OAuth is not configured.",
            status_code=503,
        )

    async with httpx.AsyncClient(timeout=15, transport=transport) as client:
        token_resp = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code >= 400:
            raise UnauthorizedError(
                "Failed to exchange Google authorization code", code="OAUTH_EXCHANGE_FAILED"
            )
        access_token = token_resp.json().get("access_token")
        if not access_token:
            raise UnauthorizedError(
                "Google response missing access token", code="OAUTH_EXCHANGE_FAILED"
            )

        info_resp = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if info_resp.status_code >= 400:
            raise UnauthorizedError(
                "Failed to fetch Google user profile", code="OAUTH_PROFILE_FAILED"
            )
        info = info_resp.json()

    email = str(info.get("email") or "").strip().lower()
    email_verified = bool(info.get("email_verified"))
    subject = str(info.get("sub") or "").strip()
    name = str(info.get("name") or email.split("@")[0] or "User").strip()[:120]

    if not subject or not email or not email_verified:
        raise UnauthorizedError(
            "Google account must provide a verified email address",
            code="OAUTH_UNVERIFIED_EMAIL",
        )

    return OAuthProfile(provider="google", subject=subject, email=email, name=name)


async def _exchange_github(
    *,
    code: str,
    redirect_uri: str,
    settings: Settings,
    transport: httpx.AsyncBaseTransport | None,
) -> OAuthProfile:
    if not settings.github_client_id or not settings.github_client_secret:
        raise AppError(
            code="OAUTH_NOT_CONFIGURED",
            message="GitHub OAuth is not configured.",
            status_code=503,
        )

    async with httpx.AsyncClient(timeout=15, transport=transport) as client:
        token_resp = await client.post(
            GITHUB_TOKEN_URL,
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
        )
        if token_resp.status_code >= 400:
            raise UnauthorizedError(
                "Failed to exchange GitHub authorization code", code="OAUTH_EXCHANGE_FAILED"
            )
        access_token = token_resp.json().get("access_token")
        if not access_token:
            raise UnauthorizedError(
                "GitHub response missing access token", code="OAUTH_EXCHANGE_FAILED"
            )

        auth_headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "ScoutRadar",
        }
        user_resp = await client.get(GITHUB_USER_URL, headers=auth_headers)
        if user_resp.status_code >= 400:
            raise UnauthorizedError(
                "Failed to fetch GitHub user profile", code="OAUTH_PROFILE_FAILED"
            )
        user_data = user_resp.json()

        emails_resp = await client.get(GITHUB_EMAILS_URL, headers=auth_headers)
        emails = emails_resp.json() if emails_resp.status_code == 200 else []

    subject = str(user_data.get("id") or "").strip()
    verified_email = ""
    if isinstance(emails, list):
        # Prefer verified primary email, otherwise first verified email.
        primary = next(
            (e.get("email") for e in emails if e.get("primary") and e.get("verified")),
            None,
        )
        fallback = next((e.get("email") for e in emails if e.get("verified")), None)
        verified_email = str(primary or fallback or "").strip().lower()

    name = str(
        user_data.get("name") or user_data.get("login") or verified_email.split("@")[0] or "User"
    ).strip()[:120]

    if not subject or not verified_email:
        raise UnauthorizedError(
            "GitHub account must have a verified email address",
            code="OAUTH_UNVERIFIED_EMAIL",
        )

    return OAuthProfile(provider="github", subject=subject, email=verified_email, name=name)
