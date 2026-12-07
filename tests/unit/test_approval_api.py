from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
from app.security.dependencies import get_current_employee
from app.services.approval_service import (
    ApprovalAuthorizationError,
    ApprovalConflictError,
    ApprovalNotFoundError,
)
from tests.unit.test_approval_permissions import make_employee


@pytest.fixture
def client() -> TestClient:
    app.dependency_overrides[get_db] = lambda: Mock()

    app.dependency_overrides[get_current_employee] = lambda: make_employee(
        employee_id=4,
        account_role="manager",
    )

    try:
        yield TestClient(app)

    finally:
        app.dependency_overrides.clear()


def test_pending_approvals_endpoint(
    client: TestClient,
) -> None:
    with patch("app.api.routes.approvals.ApprovalService") as service:
        service.return_value.list_pending_for_actor.return_value = []

        response = client.get("/api/v1/approvals/pending")

    assert response.status_code == 200

    assert response.json() == []


def test_invalid_decision_rejected(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/approvals/1/decision",
        json={
            "decision": "provision",
            "reason": "Invalid workflow operation.",
        },
    )

    assert response.status_code == 422


def test_short_reason_rejected(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/approvals/1/decision",
        json={
            "decision": "approve",
            "reason": "Yes",
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "error",
    [
        ApprovalNotFoundError("Task not found."),
        ApprovalAuthorizationError("Not authorized."),
    ],
)
def test_inaccessible_task_returns_404(
    client: TestClient,
    error: Exception,
) -> None:
    with patch("app.api.routes.approvals.ApprovalService") as service:
        service.return_value.decide.side_effect = error

        response = client.post(
            "/api/v1/approvals/1/decision",
            json={
                "decision": "approve",
                "reason": "Verified business justification.",
            },
        )

    assert response.status_code == 404


def test_conflicting_decision_returns_409(
    client: TestClient,
) -> None:
    with patch("app.api.routes.approvals.ApprovalService") as service:
        service.return_value.decide.side_effect = ApprovalConflictError(
            "Approval deadline has expired."
        )

        response = client.post(
            "/api/v1/approvals/1/decision",
            json={
                "decision": "approve",
                "reason": "Verified business justification.",
            },
        )

    assert response.status_code == 409


def test_unauthenticated_request_rejected() -> None:
    app.dependency_overrides[get_db] = lambda: Mock()

    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/approvals/pending")

        assert response.status_code == 401

    finally:
        app.dependency_overrides.clear()
