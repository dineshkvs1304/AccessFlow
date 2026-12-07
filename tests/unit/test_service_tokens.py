import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.security.service_tokens import (
    InvalidServiceTokenError,
    create_service_token,
    decode_service_token,
    validate_client_credentials,
)
from app.security.tokens import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
)


@pytest.fixture(autouse=True)
def configure_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()

    monkeypatch.setattr(
        settings,
        "jwt_secret",
        SecretStr("test-signing-secret-" * 4),
    )

    monkeypatch.setattr(
        settings,
        "enterprise_client_secret",
        SecretStr("test-client-secret-" * 4),
    )

    monkeypatch.setattr(
        settings,
        "enterprise_client_id",
        "accessflow-mcp",
    )


def test_valid_client_credentials() -> None:
    assert validate_client_credentials(
        "accessflow-mcp",
        "test-client-secret-" * 4,
    )


def test_invalid_client_secret() -> None:
    assert not validate_client_credentials(
        "accessflow-mcp",
        "incorrect-secret",
    )


def test_invalid_client_id() -> None:
    assert not validate_client_credentials(
        "unknown-client",
        "test-client-secret-" * 4,
    )


def test_service_token_contains_read_scope() -> None:
    token = create_service_token("accessflow-mcp")

    claims = decode_service_token(token)

    assert claims.sub == "accessflow-mcp"
    assert claims.scope == "enterprise:read"
    assert claims.token_type == "service"


def test_employee_token_cannot_access_service() -> None:
    token = create_access_token("EMP001")

    with pytest.raises(InvalidServiceTokenError):
        decode_service_token(token)


def test_service_token_cannot_impersonate_employee() -> None:
    token = create_service_token("accessflow-mcp")

    with pytest.raises(InvalidTokenError):
        decode_access_token(token)


def test_unknown_service_identity_is_rejected() -> None:
    token = create_service_token("unknown-client")

    with pytest.raises(InvalidServiceTokenError):
        decode_service_token(token)
