import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.knowledge.ontology.contracts import ApprovalRole
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.audit_event import AuditEvent
from app.models.employee import Employee
from app.models.enums import ApprovalDecision
from app.models.resource import Resource
from app.schemas.workflow import ApprovalDecisionRequest
from app.services.approval_service import (
    ApprovalAuthorizationError,
    ApprovalConflictError,
    ApprovalService,
)
from tests.unit.test_approval_service import make_report

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_WORKFLOW_TESTS") != "1",
    reason="Requires seeded PostgreSQL database.",
)


@pytest.fixture
def workflow() -> Iterator[tuple[str, int]]:
    with SessionLocal() as session:
        employee = session.scalar(select(Employee).where(Employee.employee_code == "EMP001"))

        resource = session.scalar(select(Resource).where(Resource.resource_code == "RES001"))

        assert employee is not None
        assert resource is not None

        request = AccessRequest(
            employee_id=employee.id,
            resource_id=resource.id,
            permission="write",
            duration_days=5,
            justification=("Synthetic approval lifecycle integration test."),
            status="validating",
        )

        session.add(request)

        session.flush()

        report = make_report(
            roles=[
                ApprovalRole.RESOURCE_OWNER,
                ApprovalRole.INFORMATION_SECURITY,
            ]
        )

        report.request_id = request.id

        run = AgentRun(
            request_id=request.id,
            initiated_by=employee.id,
            thread_id=f"approval-test-{uuid4()}",
            status="evaluating",
            model_name="test-model",
            report=report.model_dump(mode="json"),
        )

        session.add(run)

        session.flush()

        run_id = run.id

        request_id = request.id

        service = ApprovalService(session)

        tasks = service.create_tasks(run_id)

        assert len(tasks) == 2

        session.commit()

    try:
        yield run_id, request_id

    finally:
        with SessionLocal.begin() as session:
            session.execute(delete(ApprovalTask).where(ApprovalTask.run_id == run_id))

            session.execute(delete(AuditEvent).where(AuditEvent.request_id == request_id))

            session.execute(delete(AgentRun).where(AgentRun.id == run_id))

            session.execute(delete(AccessRequest).where(AccessRequest.id == request_id))


def decide(
    run_id: str,
    employee_code: str,
    role: ApprovalRole,
    decision: ApprovalDecision = ApprovalDecision.APPROVE,
) -> str:
    with SessionLocal() as session:
        actor = session.scalar(select(Employee).where(Employee.employee_code == employee_code))

        task = session.scalar(
            select(ApprovalTask).where(
                ApprovalTask.run_id == run_id,
                ApprovalTask.required_role == role.value,
            )
        )

        assert actor is not None

        assert task is not None

        result = ApprovalService(session).decide(
            task.id,
            actor,
            ApprovalDecisionRequest(
                decision=decision,
                reason="Verified integration test decision.",
            ),
        )

        return result.status


def get_run_status(run_id: str) -> str:
    with SessionLocal() as session:
        run = session.get(AgentRun, run_id)

        assert run is not None

        return run.status


def test_initial_pending_state(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    assert get_run_status(run_id) == "pending_approval"


def test_task_creation_idempotent(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    with SessionLocal() as session:
        tasks = ApprovalService(session).create_tasks(run_id)

        assert len(tasks) == 2

        session.rollback()


def test_partial_approval_remains_pending(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    assert (
        decide(
            run_id,
            "EMP004",
            ApprovalRole.RESOURCE_OWNER,
        )
        == "approved"
    )

    assert get_run_status(run_id) == "pending_approval"


def test_all_approvals_complete(
    workflow: tuple[str, int],
) -> None:
    run_id, request_id = workflow

    decide(
        run_id,
        "EMP004",
        ApprovalRole.RESOURCE_OWNER,
    )

    decide(
        run_id,
        "EMP002",
        ApprovalRole.INFORMATION_SECURITY,
    )

    assert get_run_status(run_id) == "approved"

    with SessionLocal() as session:
        request = session.get(
            AccessRequest,
            request_id,
        )

        assert request is not None

        assert request.status == "approved"


def test_rejection_cancels_pending_tasks(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    decide(
        run_id,
        "EMP004",
        ApprovalRole.RESOURCE_OWNER,
        ApprovalDecision.REJECT,
    )

    assert get_run_status(run_id) == "rejected"

    with SessionLocal() as session:
        tasks = session.scalars(select(ApprovalTask).where(ApprovalTask.run_id == run_id)).all()

        assert {task.status for task in tasks} == {"rejected", "cancelled"}


def test_requester_cannot_approve(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    with pytest.raises(ApprovalAuthorizationError):
        decide(
            run_id,
            "EMP001",
            ApprovalRole.RESOURCE_OWNER,
        )


def test_wrong_role_cannot_approve(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    with pytest.raises(ApprovalAuthorizationError):
        decide(
            run_id,
            "EMP004",
            ApprovalRole.INFORMATION_SECURITY,
        )


def test_identical_decision_is_idempotent(
    workflow: tuple[str, int],
) -> None:
    run_id, request_id = workflow

    for _ in range(2):
        assert (
            decide(
                run_id,
                "EMP004",
                ApprovalRole.RESOURCE_OWNER,
            )
            == "approved"
        )

    with SessionLocal() as session:
        events = session.scalars(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.event_type == "approval.approved",
            )
        ).all()

        assert len(events) == 1


def test_conflicting_decision_rejected(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    decide(
        run_id,
        "EMP004",
        ApprovalRole.RESOURCE_OWNER,
    )

    with pytest.raises(ApprovalConflictError):
        decide(
            run_id,
            "EMP004",
            ApprovalRole.RESOURCE_OWNER,
            ApprovalDecision.REJECT,
        )


def test_expired_deadline_blocks_approval(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    with SessionLocal.begin() as session:
        run = session.get(AgentRun, run_id)

        assert run is not None

        run.approval_deadline = datetime.now(UTC) - timedelta(minutes=1)

    with pytest.raises(ApprovalConflictError):
        decide(
            run_id,
            "EMP004",
            ApprovalRole.RESOURCE_OWNER,
        )


def test_pending_tasks_visible_to_manager(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    with SessionLocal() as session:
        manager = session.scalar(select(Employee).where(Employee.employee_code == "EMP004"))

        assert manager is not None

        tasks = ApprovalService(session).list_pending_for_actor(manager)

        matching = [task for task in tasks if task.run_id == run_id]

        assert len(matching) == 1

        assert matching[0].required_role == "resource_owner"


def test_pending_tasks_hidden_from_requester(
    workflow: tuple[str, int],
) -> None:
    run_id, _ = workflow

    with SessionLocal() as session:
        requester = session.scalar(select(Employee).where(Employee.employee_code == "EMP001"))

        assert requester is not None

        tasks = ApprovalService(session).list_pending_for_actor(requester)

        assert not any(task.run_id == run_id for task in tasks)
