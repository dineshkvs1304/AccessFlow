from unittest.mock import Mock

import pytest

from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.resource import Resource
from app.services.agent_service import (
    AgentContextError,
    AgentRequestConflictError,
    AgentRequestNotFoundError,
    AgentService,
)


@pytest.fixture
def employee() -> Employee:
    return Employee(
        id=1,
        employee_code="EMP001",
        department="platform_engineering",
        role="software_engineer",
        account_role="employee",
        is_active=True,
    )


@pytest.fixture
def request_record() -> AccessRequest:
    return AccessRequest(
        id=1,
        employee_id=1,
        resource_id=1,
        permission="write",
        duration_days=5,
        justification="Investigate production service failures.",
        status="submitted",
    )


@pytest.fixture
def resource() -> Resource:
    return Resource(
        id=1,
        resource_code="RES001",
        name="Production PostgreSQL",
        environment="production",
        classification="restricted",
        owner_department="platform_engineering",
    )


def test_missing_request(
    employee: Employee,
) -> None:
    session = Mock()

    session.get.return_value = None

    with pytest.raises(AgentRequestNotFoundError):
        AgentService(session).prepare_request(
            999,
            employee,
        )


def test_unauthorized_employee(
    employee: Employee,
    request_record: AccessRequest,
) -> None:
    actor = Employee(
        id=3,
        employee_code="EMP003",
        department="finance",
        account_role="employee",
        is_active=True,
    )

    session = Mock()

    session.get.side_effect = [
        request_record,
        employee,
    ]

    with pytest.raises(AgentRequestNotFoundError):
        AgentService(session).prepare_request(
            1,
            actor,
        )


def test_prepare_authorized_request(
    employee: Employee,
    request_record: AccessRequest,
    resource: Resource,
) -> None:
    session = Mock()

    session.get.side_effect = [
        request_record,
        employee,
        resource,
    ]

    result = AgentService(session).prepare_request(
        1,
        employee,
    )

    assert result.employee_code == "EMP001"

    assert result.resource_code == "RES001"

    assert result.permission == "write"

    assert result.duration_days == 5


def test_non_submitted_request_rejected(
    employee: Employee,
    request_record: AccessRequest,
) -> None:
    request_record.status = "provisioned"

    session = Mock()

    session.get.side_effect = [
        request_record,
        employee,
    ]

    with pytest.raises(AgentRequestConflictError):
        AgentService(session).prepare_request(
            1,
            employee,
        )


def test_missing_resource_record(
    employee: Employee,
    request_record: AccessRequest,
) -> None:
    session = Mock()

    session.get.side_effect = [
        request_record,
        employee,
        None,
    ]

    with pytest.raises(AgentContextError):
        AgentService(session).prepare_request(
            1,
            employee,
        )
