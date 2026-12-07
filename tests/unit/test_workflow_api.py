from collections.abc import Iterator
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app
from app.security.dependencies import get_current_employee
from app.services.workflow_service import (
    WorkflowConflictError,
    WorkflowExecutionError,
    WorkflowNotFoundError,
)
from tests.unit.test_approval_permissions import make_employee

RUN_ID = "12345678-1234-1234-1234-123456789012"


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: Mock()

    app.dependency_overrides[get_current_employee] = lambda: make_employee(employee_id=1)

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.clear()


def test_invalid_request_id(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/workflows/start",
        json={"request_id": 0},
    )

    assert response.status_code == 422


def test_missing_request_id(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/workflows/start",
        json={},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (
            WorkflowNotFoundError("Access request not found."),
            404,
        ),
        (
            WorkflowConflictError("An active workflow already exists."),
            409,
        ),
        (
            WorkflowExecutionError("Workflow evaluation failed."),
            503,
        ),
    ],
)
def test_workflow_start_error_mapping(
    client: TestClient,
    error: Exception,
    status_code: int,
) -> None:
    with patch("app.api.routes.workflows.WorkflowService") as service:
        service.return_value.start = AsyncMock(side_effect=error)

        response = client.post(
            "/api/v1/workflows/start",
            json={"request_id": 1},
        )

    assert response.status_code == status_code


def test_invalid_workflow_identifier(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/workflows/invalid")

    assert response.status_code == 422


def test_workflow_not_found(
    client: TestClient,
) -> None:
    with patch("app.api.routes.workflows.WorkflowService") as service:
        service.return_value.get_run.side_effect = WorkflowNotFoundError("Workflow not found.")

        response = client.get(f"/api/v1/workflows/{RUN_ID}")

    assert response.status_code == 404


def test_unauthenticated_workflow_start() -> None:
    app.dependency_overrides[get_db] = lambda: Mock()

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/workflows/start",
                json={"request_id": 1},
            )

        assert response.status_code == 401

    finally:
        app.dependency_overrides.clear()
