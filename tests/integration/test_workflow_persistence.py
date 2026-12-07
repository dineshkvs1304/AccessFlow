import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.access_grant import AccessGrant
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.employee import Employee
from app.models.resource import Resource

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_WORKFLOW_TESTS") != "1",
    reason="Requires a seeded PostgreSQL database.",
)


@pytest.fixture
def session() -> Iterator[Session]:
    with SessionLocal() as database:
        try:
            yield database

        finally:
            database.rollback()


@pytest.fixture
def access_request(
    session: Session,
) -> AccessRequest:
    employee = session.scalar(select(Employee).where(Employee.employee_code == "EMP001"))

    resource = session.scalar(select(Resource).where(Resource.resource_code == "RES001"))

    assert employee is not None

    assert resource is not None

    request = AccessRequest(
        employee_id=employee.id,
        resource_id=resource.id,
        permission="read",
        duration_days=1,
        justification="Workflow persistence test request.",
        status="submitted",
    )

    session.add(request)

    session.flush()

    return request


@pytest.fixture
def agent_run(
    session: Session,
    access_request: AccessRequest,
) -> AgentRun:
    run = AgentRun(
        request_id=access_request.id,
        initiated_by=access_request.employee_id,
        thread_id=f"test-{uuid4()}",
        status="created",
    )

    session.add(run)

    session.flush()

    return run


def test_agent_run_persistence(
    session: Session,
    agent_run: AgentRun,
) -> None:
    stored = session.get(
        AgentRun,
        agent_run.id,
    )

    assert stored is not None

    assert stored.status == "created"

    assert stored.thread_id


def test_duplicate_active_run_rejected(
    session: Session,
    access_request: AccessRequest,
    agent_run: AgentRun,
) -> None:
    duplicate = AgentRun(
        request_id=access_request.id,
        initiated_by=access_request.employee_id,
        thread_id=f"test-{uuid4()}",
        status="evaluating",
    )

    session.add(duplicate)

    with pytest.raises(IntegrityError):
        session.flush()


def test_approval_task_persistence(
    session: Session,
    agent_run: AgentRun,
) -> None:
    task = ApprovalTask(
        run_id=agent_run.id,
        required_role="resource_owner",
        status="pending",
    )

    session.add(task)

    session.flush()

    assert task.id > 0

    assert task.decided_by is None


def test_duplicate_approval_role_rejected(
    session: Session,
    agent_run: AgentRun,
) -> None:
    session.add(
        ApprovalTask(
            run_id=agent_run.id,
            required_role="resource_owner",
            status="pending",
        )
    )

    session.flush()

    session.add(
        ApprovalTask(
            run_id=agent_run.id,
            required_role="resource_owner",
            status="pending",
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()


def test_approval_without_actor_rejected(
    session: Session,
    agent_run: AgentRun,
) -> None:
    session.add(
        ApprovalTask(
            run_id=agent_run.id,
            required_role="resource_owner",
            status="approved",
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()


def test_invalid_grant_expiration_rejected(
    session: Session,
    access_request: AccessRequest,
    agent_run: AgentRun,
) -> None:
    now = datetime.now(UTC)

    grant = AccessGrant(
        run_id=agent_run.id,
        request_id=access_request.id,
        employee_id=access_request.employee_id,
        resource_id=access_request.resource_id,
        permission="read",
        status="active",
        provisioning_mode="simulation",
        granted_at=now,
        expires_at=now - timedelta(hours=1),
    )

    session.add(grant)

    with pytest.raises(IntegrityError):
        session.flush()


def test_real_provisioning_mode_rejected(
    session: Session,
    access_request: AccessRequest,
    agent_run: AgentRun,
) -> None:
    now = datetime.now(UTC)

    grant = AccessGrant(
        run_id=agent_run.id,
        request_id=access_request.id,
        employee_id=access_request.employee_id,
        resource_id=access_request.resource_id,
        permission="read",
        status="active",
        provisioning_mode="real",
        granted_at=now,
        expires_at=now + timedelta(days=1),
    )

    session.add(grant)

    with pytest.raises(IntegrityError):
        session.flush()


def test_duplicate_grant_rejected(
    session: Session,
    access_request: AccessRequest,
    agent_run: AgentRun,
) -> None:
    now = datetime.now(UTC)

    def create_grant() -> AccessGrant:
        return AccessGrant(
            run_id=agent_run.id,
            request_id=access_request.id,
            employee_id=access_request.employee_id,
            resource_id=access_request.resource_id,
            permission="read",
            status="active",
            provisioning_mode="simulation",
            granted_at=now,
            expires_at=now + timedelta(days=1),
        )

    session.add(create_grant())

    session.flush()

    session.add(create_grant())

    with pytest.raises(IntegrityError):
        session.flush()
