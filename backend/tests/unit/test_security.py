from uuid import uuid4

import pytest

from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_and_verify() -> None:
    pw_hash = hash_password("correct-horse-battery-staple")
    assert pw_hash != "correct-horse-battery-staple"
    assert pw_hash.startswith("$argon2id$")
    assert verify_password("correct-horse-battery-staple", pw_hash) is True
    assert verify_password("wrong-password", pw_hash) is False


def test_jwt_round_trip() -> None:
    user_id = uuid4()
    token = create_access_token(user_id, expires_minutes=15)
    assert decode_access_token(token) == user_id


def test_jwt_expired_rejected() -> None:
    token = create_access_token(uuid4(), expires_minutes=-1)
    with pytest.raises(UnauthorizedError):
        decode_access_token(token)


def test_jwt_tampered_rejected() -> None:
    token = create_access_token(uuid4())
    tampered = token[:-4] + "abcd"
    with pytest.raises(UnauthorizedError):
        decode_access_token(tampered)
