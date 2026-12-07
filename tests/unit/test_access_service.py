from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.resource import Resource
from app.schemas.access_request import AccessRequestCreate
from app.services.access_service import (
    AccessService,
    EmployeeNotFoundError,
    InactiveEmployeeError,
    ResourceNotFoundError,
)


@pytest.fixture
def payload() -> AccessRequestCreate:
    return AccessRequestCreate(
        employee_id=1,
        resource_id=1,
        permission="read",
        duration_days=7,
        justification="Production incident investigation.",
    )


def test_unknown_employee_is_rejected(
    payload: AccessRequestCreate,
) -> None:
    session = MagicMock(spec=Session)
    session.get.return_value = None

    with pytest.raises(EmployeeNotFoundError):
        AccessService(session).create_request(payload)

    session.commit.assert_not_called()


def test_inactive_employee_is_rejected(
    payload: AccessRequestCreate,
) -> None:
    session = MagicMock(spec=Session)

    session.get.return_value = Employee(
        id=1,
        is_active=False,
    )

    with pytest.raises(InactiveEmployeeError):
        AccessService(session).create_request(payload)

    session.commit.assert_not_called()


def test_unknown_resource_is_rejected(
    payload: AccessRequestCreate,
) -> None:
    session = MagicMock(spec=Session)

    session.get.side_effect = [
        Employee(id=1, is_active=True),
        None,
    ]

    with pytest.raises(ResourceNotFoundError):
        AccessService(session).create_request(payload)

    session.commit.assert_not_called()


def test_valid_request_is_persisted(
    payload: AccessRequestCreate,
) -> None:
    session = MagicMock(spec=Session)

    session.get.side_effect = [
        Employee(
            id=1,
            employee_code="EMP001",
            is_active=True,
        ),
        Resource(
            id=1,
            resource_code="RES001",
        ),
    ]

    request = AccessService(session).create_request(payload)

    assert request.status == "submitted"
    assert request.permission == "read"
    assert request.duration_days == 7

    session.flush.assert_called_once()
    session.commit.assert_called_once()

    assert session.add.call_count == 2


def test_failed_commit_rolls_back_transaction(
    payload: AccessRequestCreate,
) -> None:
    session = MagicMock(spec=Session)

    session.get.side_effect = [
        Employee(
            id=1,
            employee_code="EMP001",
            is_active=True,
        ),
        Resource(
            id=1,
            resource_code="RES001",
        ),
    ]

    session.commit.side_effect = RuntimeError("Database unavailable")

    with pytest.raises(RuntimeError):
        AccessService(session).create_request(payload)

    session.rollback.assert_called_once()
