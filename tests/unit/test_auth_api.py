from collections.abc import Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.main import create_app
from app.models.employee import Employee
from app.security.passwords import hash_password
from app.security.tokens import create_access_token


@pytest.fixture
def employee() -> Employee:
    return Employee(
        id=1,
        employee_code="EMP001",
        name="Test Employee",
        email="employee@example.com",
        department="engineering",
        role="software_engineer",
        account_role="employee",
        is_active=True,
        password_hash=hash_password("local-test-password"),
    )


@pytest.fixture
def session() -> MagicMock:
    return MagicMock(spec=Session)


@pytest.fixture
def client(
    session: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    monkeypatch.setattr(
        get_settings(),
        "jwt_secret",
        SecretStr("test-signing-secret-" * 4),
    )

    application = create_app()

    def override_database() -> MagicMock:
        return session

    application.dependency_overrides[get_db] = override_database

    with TestClient(application) as test_client:
        yield test_client

    application.dependency_overrides.clear()


def test_protected_endpoint_requires_token(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/employees")

    assert response.status_code == 401


def test_valid_credentials_issue_token(
    client: TestClient,
    session: MagicMock,
    employee: Employee,
) -> None:
    session.scalar.return_value = employee

    response = client.post(
        "/api/v1/auth/token",
        data={
            "username": "EMP001",
            "password": "local-test-password",
        },
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert "access_token" in response.json()
    assert response.headers["cache-control"] == "no-store"


def test_invalid_password_is_rejected(
    client: TestClient,
    session: MagicMock,
    employee: Employee,
) -> None:
    session.scalar.return_value = employee

    response = client.post(
        "/api/v1/auth/token",
        data={
            "username": "EMP001",
            "password": "incorrect-password",
        },
    )

    assert response.status_code == 401


def test_inactive_employee_cannot_login(
    client: TestClient,
    session: MagicMock,
    employee: Employee,
) -> None:
    employee.is_active = False
    session.scalar.return_value = employee

    response = client.post(
        "/api/v1/auth/token",
        data={
            "username": "EMP001",
            "password": "local-test-password",
        },
    )

    assert response.status_code == 401


def test_identity_endpoint_does_not_expose_password(
    client: TestClient,
    session: MagicMock,
    employee: Employee,
) -> None:
    session.scalar.return_value = employee
    token = create_access_token("EMP001")

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["employee_code"] == "EMP001"
    assert "password_hash" not in response.json()


def test_impersonated_request_is_rejected(
    client: TestClient,
    session: MagicMock,
    employee: Employee,
) -> None:
    session.scalar.return_value = employee
    token = create_access_token("EMP001")

    response = client.post(
        "/api/v1/access-requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "employee_id": 2,
            "resource_id": 1,
            "permission": "read",
            "duration_days": 7,
            "justification": "Temporary incident investigation.",
        },
    )

    assert response.status_code == 403
    session.commit.assert_not_called()


def test_deactivated_identity_cannot_reuse_token(
    client: TestClient,
    session: MagicMock,
    employee: Employee,
) -> None:
    token = create_access_token("EMP001")

    employee.is_active = False
    session.scalar.return_value = employee

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
