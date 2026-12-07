from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.security.tokens import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
)


@pytest.fixture(autouse=True)
def configure_test_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        get_settings(),
        "jwt_secret",
        SecretStr("test-signing-secret-" * 4),
    )


def test_token_contains_employee_identity() -> None:
    token = create_access_token("EMP001")
    claims = decode_access_token(token)

    assert claims.sub == "EMP001"


def test_invalid_token_is_rejected() -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token("invalid-token")


def test_modified_signature_is_rejected() -> None:
    token = create_access_token("EMP001")
    header, payload, signature = token.split(".")

    replacement = "A" if signature[0] != "A" else "B"
    modified = replacement + signature[1:]

    with pytest.raises(InvalidTokenError):
        decode_access_token(f"{header}.{payload}.{modified}")


def test_expired_token_is_rejected() -> None:
    settings = get_settings()
    now = datetime.now(UTC)

    token = jwt.encode(
        {
            "sub": "EMP001",
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
            "jti": str(uuid4()),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token)


def test_incorrect_audience_is_rejected() -> None:
    settings = get_settings()
    now = datetime.now(UTC)

    token = jwt.encode(
        {
            "sub": "EMP001",
            "iss": settings.jwt_issuer,
            "aud": "another-service",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
            "jti": str(uuid4()),
        },
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token)
