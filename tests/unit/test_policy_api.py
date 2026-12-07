from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import policy
from app.db.session import get_db
from app.knowledge.ontology.contracts import (
    PolicyValidationResult,
    ValidationDecision,
)
from app.main import create_app
from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.resource import Resource
from app.security.dependencies import get_current_employee
from app.services.policy_service import (
    PolicyRequestNotFoundError,
    PolicyService,
)


@pytest.fixture
def application() -> FastAPI:
    return create_app()


@pytest.fixture
def client(
    application: FastAPI,
) -> TestClient:
    return TestClient(application)


def authorize(
    application: FastAPI,
) -> None:
    application.dependency_overrides[get_current_employee] = lambda: SimpleNamespace(
        id=1,
        employee_code="EMP001",
        department="platform_engineering",
        account_role="employee",
        is_active=True,
    )

    application.dependency_overrides[get_db] = lambda: Mock()


def test_rules_require_authentication(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/policy/rules")

    assert response.status_code == 401


def test_authenticated_rule_discovery(
    application: FastAPI,
    client: TestClient,
) -> None:
    authorize(application)

    response = client.get("/api/v1/policy/rules")

    assert response.status_code == 200
    assert len(response.json()) == 9


def test_validation_requires_authentication(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/policy/validate/1")

    assert response.status_code == 401


def test_invalid_request_identifier(
    application: FastAPI,
    client: TestClient,
) -> None:
    authorize(application)

    response = client.get("/api/v1/policy/validate/0")

    assert response.status_code == 422


def test_missing_request_returns_404(
    application: FastAPI,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authorize(application)

    service = Mock()

    service.validate_request.side_effect = PolicyRequestNotFoundError("Access request not found.")

    monkeypatch.setattr(
        policy,
        "PolicyService",
        lambda session: service,
    )

    response = client.get("/api/v1/policy/validate/999")

    assert response.status_code == 404


def test_validation_returns_decision(
    application: FastAPI,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authorize(application)

    service = Mock()

    service.validate_request.return_value = PolicyValidationResult(
        employee_code="EMP001",
        resource_code="RES001",
        decision=ValidationDecision.DENIED,
        required_approvals=[],
        applicable_policy_ids=["PROD-001"],
        matched_rules=["ProductionWriteRule"],
        max_duration_days=7,
        violations=[],
        review_reasons=[],
    )

    monkeypatch.setattr(
        policy,
        "PolicyService",
        lambda session: service,
    )

    response = client.get("/api/v1/policy/validate/1")

    assert response.status_code == 200

    assert response.json()["decision"] == "denied"


def test_service_denies_unrelated_employee() -> None:
    session = Mock()

    request = AccessRequest(
        id=1,
        employee_id=1,
        resource_id=1,
        permission="read",
        duration_days=5,
        justification="Investigate production service failures.",
    )

    requester = Employee(
        id=1,
        employee_code="EMP001",
        department="platform_engineering",
        account_role="employee",
        is_active=True,
    )

    actor = Employee(
        id=3,
        employee_code="EMP003",
        department="finance",
        account_role="employee",
        is_active=True,
    )

    session.get.side_effect = [
        request,
        requester,
    ]

    service = PolicyService(session)

    with pytest.raises(PolicyRequestNotFoundError):
        service.validate_request(
            request_id=1,
            actor=actor,
        )


def test_service_uses_enterprise_records() -> None:
    session = Mock()

    employee = Employee(
        id=1,
        employee_code="EMP001",
        department="platform_engineering",
        role="software_engineer",
        account_role="employee",
        is_active=True,
    )

    request = AccessRequest(
        id=1,
        employee_id=1,
        resource_id=1,
        permission="write",
        duration_days=15,
        justification="Investigate production service failures.",
    )

    resource = Resource(
        id=1,
        resource_code="RES001",
        name="Production PostgreSQL",
        environment="production",
        classification="restricted",
        owner_department="platform_engineering",
    )

    session.get.side_effect = [
        request,
        employee,
        resource,
    ]

    service = PolicyService(session)

    result = service.validate_request(
        request_id=1,
        actor=employee,
    )

    assert result.decision == ValidationDecision.DENIED

    assert result.max_duration_days == 7
