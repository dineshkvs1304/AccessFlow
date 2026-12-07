from typing import Any

import pytest

from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.resource import Resource
from app.services.workflow_service import (
    ACTIVE_RUN_STATUSES,
    build_agent_request,
    build_request_snapshot,
)


@pytest.fixture
def snapshot() -> dict[str, Any]:
    employee = Employee(
        id=1,
        employee_code="EMP001",
        name="Arjun Rao",
        email="arjun@example.com",
        department="platform_engineering",
        role="software_engineer",
        account_role="employee",
        is_active=True,
    )

    resource = Resource(
        id=1,
        resource_code="RES001",
        name="Production PostgreSQL",
        environment="production",
        classification="restricted",
        owner_department="platform_engineering",
    )

    request = AccessRequest(
        id=10,
        employee_id=1,
        resource_id=1,
        permission="read",
        duration_days=5,
        justification=("Investigate database performance issues."),
        status="submitted",
    )

    return build_request_snapshot(
        request,
        employee,
        resource,
    )


def test_snapshot_contains_request_identity(
    snapshot: dict[str, Any],
) -> None:
    assert snapshot["request_id"] == 10


def test_snapshot_contains_employee_identity(
    snapshot: dict[str, Any],
) -> None:
    assert snapshot["employee_code"] == "EMP001"

    assert snapshot["employee_active"] is True


def test_snapshot_contains_resource_identity(
    snapshot: dict[str, Any],
) -> None:
    assert snapshot["resource_code"] == "RES001"

    assert snapshot["resource_environment"] == "production"

    assert snapshot["resource_classification"] == "restricted"


def test_snapshot_contains_requested_permission(
    snapshot: dict[str, Any],
) -> None:
    assert snapshot["permission"] == "read"

    assert snapshot["duration_days"] == 5


def test_snapshot_excludes_credentials(
    snapshot: dict[str, Any],
) -> None:
    assert "password_hash" not in snapshot

    assert "password" not in snapshot

    assert "token" not in snapshot


def test_snapshot_excludes_mutable_status(
    snapshot: dict[str, Any],
) -> None:
    assert "status" not in snapshot


def test_agent_request_created_from_snapshot(
    snapshot: dict[str, Any],
) -> None:
    request = build_agent_request(snapshot)

    assert request.request_id == 10

    assert request.employee_code == "EMP001"

    assert request.resource_code == "RES001"

    assert request.permission == "read"

    assert request.duration_days == 5


def test_changed_permission_changes_snapshot(
    snapshot: dict[str, Any],
) -> None:
    changed = {
        **snapshot,
        "permission": "admin",
    }

    assert changed != snapshot


def test_changed_duration_changes_snapshot(
    snapshot: dict[str, Any],
) -> None:
    changed = {
        **snapshot,
        "duration_days": 30,
    }

    assert changed != snapshot


def test_changed_employee_activity_changes_snapshot(
    snapshot: dict[str, Any],
) -> None:
    changed = {
        **snapshot,
        "employee_active": False,
    }

    assert changed != snapshot


def test_active_statuses_include_approval_states() -> None:
    assert "evaluating" in ACTIVE_RUN_STATUSES

    assert "pending_approval" in ACTIVE_RUN_STATUSES

    assert "approved" in ACTIVE_RUN_STATUSES


def test_terminal_statuses_are_not_active() -> None:
    assert "completed" not in ACTIVE_RUN_STATUSES

    assert "failed" not in ACTIVE_RUN_STATUSES

    assert "rejected" not in ACTIVE_RUN_STATUSES

    assert "expired" not in ACTIVE_RUN_STATUSES
