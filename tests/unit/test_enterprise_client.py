import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.tools.contracts import FailureCategory
from app.tools.enterprise_client import EnterpriseClient


@pytest.fixture
def settings() -> Settings:
    return Settings(
        enterprise_base_url="http://enterprise.test/",
        enterprise_client_id="test-client",
        enterprise_client_secret=SecretStr("test-client-secret-" * 4),
        tool_max_attempts=3,
        tool_retry_base_seconds=0,
    )


def token_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "access_token": "test-token",
            "expires_in": 900,
        },
    )


def employee_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "employee_code": "EMP001",
            "department": "engineering",
            "role": "software_engineer",
            "account_role": "employee",
            "is_active": True,
        },
    )


def test_employee_lookup(
    settings: Settings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token":
            return token_response()

        assert request.headers["Authorization"] == "Bearer test-token"

        return employee_response()

    client = EnterpriseClient(
        settings,
        transport=httpx.MockTransport(handler),
    )

    try:
        result = client.lookup_employee("EMP001")

        assert result.success
        assert result.data is not None
        assert result.data["employee_code"] == "EMP001"

    finally:
        client.close()


def test_not_found_is_not_retried(
    settings: Settings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token":
            return token_response()

        return httpx.Response(404)

    client = EnterpriseClient(
        settings,
        transport=httpx.MockTransport(handler),
    )

    try:
        result = client.lookup_employee("EMP999")

        assert not result.success
        assert result.error is not None
        assert result.error.category == FailureCategory.NOT_FOUND
        assert result.attempts == 1

    finally:
        client.close()


def test_server_error_is_retried(
    settings: Settings,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls

        if request.url.path == "/token":
            return token_response()

        calls += 1

        if calls == 1:
            return httpx.Response(503)

        return employee_response()

    client = EnterpriseClient(
        settings,
        transport=httpx.MockTransport(handler),
    )

    try:
        result = client.lookup_employee("EMP001")

        assert result.success
        assert result.attempts == 2
        assert calls == 2

    finally:
        client.close()


def test_timeout_is_classified(
    settings: Settings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout(
            "Simulated timeout",
            request=request,
        )

    client = EnterpriseClient(
        settings,
        transport=httpx.MockTransport(handler),
    )

    try:
        result = client.lookup_employee("EMP001")

        assert not result.success
        assert result.error is not None
        assert result.error.category == FailureCategory.TIMEOUT
        assert result.attempts == 3

    finally:
        client.close()


def test_invalid_response_contract(
    settings: Settings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token":
            return token_response()

        return httpx.Response(
            200,
            json={"unexpected": "response"},
        )

    client = EnterpriseClient(
        settings,
        transport=httpx.MockTransport(handler),
    )

    try:
        result = client.lookup_employee("EMP001")

        assert not result.success
        assert result.error is not None
        assert result.error.category == FailureCategory.VALIDATION
        assert result.attempts == 1

    finally:
        client.close()


def test_token_is_reused(
    settings: Settings,
) -> None:
    token_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_calls

        if request.url.path == "/token":
            token_calls += 1
            return token_response()

        return employee_response()

    client = EnterpriseClient(
        settings,
        transport=httpx.MockTransport(handler),
    )

    try:
        assert client.lookup_employee("EMP001").success
        assert client.lookup_employee("EMP001").success

        assert token_calls == 1

    finally:
        client.close()
