import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_cors_origin_list_parsing() -> None:
    settings = Settings(cors_origins="http://localhost:5173, https://app.scoutradar.dev ,")
    assert settings.cors_origin_list == ["http://localhost:5173", "https://app.scoutradar.dev"]


def test_log_level_is_normalized() -> None:
    settings = Settings(log_level="debug")
    assert settings.log_level == "DEBUG"


def test_invalid_log_level_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(log_level="VERBOSE")


def test_production_rejects_placeholder_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="production",
            debug=False,
            jwt_secret_key="replace-with-short-secret",
        )


def test_production_rejects_private_network_targets() -> None:
    with pytest.raises(ValidationError, match="ALLOW_PRIVATE_NETWORK_TARGETS"):
        Settings(
            app_env="production",
            debug=False,
            jwt_secret_key="a" * 40,
            allow_private_network_targets=True,
        )


def test_production_accepts_safe_config() -> None:
    settings = Settings(
        app_env="production",
        debug=False,
        jwt_secret_key="x" * 48,
        allow_private_network_targets=False,
    )
    assert settings.app_env == "production"
