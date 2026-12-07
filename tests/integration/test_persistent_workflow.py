import os
from collections.abc import Iterator

import pytest
from sqlalchemy import delete, select

from app.agents.contracts import AgentOutcome
from app.db.session import SessionLocal
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.audit_event import AuditEvent
from app.models.employee import Employee
from app.models.resource import Resource
from app.services.workflow_service import (
    WorkflowConflictError,
    WorkflowNotFoundError,
    WorkflowService,
)
from tests.unit.test_approval_service import make_report

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_WORKFLOW_TESTS") != "1",
    reason="Requires seeded PostgreSQL database.",
)


@pytest.fixture
def submitted_request() -> Iterator[int]:
    with SessionLocal.begin() as session:
        employee = session.scalar(select(Employee).where(Employee.employee_code == "EMP001"))

        resource = session.scalar(select(Resource).where(Resource.resource_code == "RES002"))

        assert employee is not None

        assert resource is not None

        request = AccessRequest(
            employee_id=employee.id,
            resource_id=resource.id,
            permission="read",
            duration_days=5,
            justification=("Synthetic persistent workflow integration test."),
            status="submitted",
        )

        session.add(request)

        session.flush()

        request_id = request.id

    try:
        yield request_id

    finally:
        with SessionLocal.begin() as session:
            run_ids = select(AgentRun.id).where(AgentRun.request_id == request_id)

            session.execute(delete(ApprovalTask).where(ApprovalTask.run_id.in_(run_ids)))

            session.execute(delete(AuditEvent).where(AuditEvent.request_id == request_id))

            session.execute(delete(AgentRun).where(AgentRun.request_id == request_id))

            session.execute(delete(AccessRequest).where(AccessRequest.id == request_id))


def create_workflow(
    request_id: int,
) -> str:
    with SessionLocal() as session:
        employee = session.scalar(select(Employee).where(Employee.employee_code == "EMP001"))

        assert employee is not None

        run = WorkflowService(session).create_run(
            request_id,
            employee,
        )

        return run.id


def test_workflow_persisted(
    submitted_request: int,
) -> None:
    run_id = create_workflow(submitted_request)

    with SessionLocal() as session:
        run = session.get(
            AgentRun,
            run_id,
        )

        assert run is not None

        assert run.status == "evaluating"

        assert run.request_snapshot is not None

        assert run.request_snapshot["request_id"] == submitted_request


def test_request_remains_submitted_during_evaluation(
    submitted_request: int,
) -> None:
    create_workflow(submitted_request)

    with SessionLocal() as session:
        request = session.get(
            AccessRequest,
            submitted_request,
        )

        assert request is not None

        assert request.status == "submitted"


def test_duplicate_workflow_rejected(
    submitted_request: int,
) -> None:
    create_workflow(submitted_request)

    with pytest.raises(WorkflowConflictError):
        create_workflow(submitted_request)


def test_unauthorized_employee_cannot_start_workflow(
    submitted_request: int,
) -> None:
    with SessionLocal() as session:
        actor = session.scalar(select(Employee).where(Employee.employee_code == "EMP003"))

        assert actor is not None

        with pytest.raises(WorkflowNotFoundError):
            WorkflowService(session).create_run(
                submitted_request,
                actor,
            )


def test_eligible_report_creates_approval_task(
    submitted_request: int,
) -> None:
    run_id = create_workflow(submitted_request)

    report = make_report(
        outcome=AgentOutcome.ELIGIBLE,
    )

    report.request_id = submitted_request

    assert report.validation is not None

    report.validation.resource_code = "RES002"

    with SessionLocal() as session:
        run = WorkflowService(session).persist_evaluation(
            run_id,
            report,
        )

        assert run.status == "pending_approval"

        assert run.evaluated_at is not None

        assert run.report is not None

    with SessionLocal() as session:
        tasks = session.scalars(select(ApprovalTask).where(ApprovalTask.run_id == run_id)).all()

        assert len(tasks) == 1

        assert tasks[0].required_role == "resource_owner"


def test_manual_review_does_not_create_tasks(
    submitted_request: int,
) -> None:
    run_id = create_workflow(submitted_request)

    report = make_report(
        outcome=AgentOutcome.MANUAL_REVIEW,
    )

    report.request_id = submitted_request

    assert report.validation is not None

    report.validation.resource_code = "RES002"

    with SessionLocal() as session:
        run = WorkflowService(session).persist_evaluation(
            run_id,
            report,
        )

        assert run.status == "manual_review"

        tasks = session.scalars(select(ApprovalTask).where(ApprovalTask.run_id == run_id)).all()

        assert not tasks


def test_changed_request_blocks_report_persistence(
    submitted_request: int,
) -> None:
    run_id = create_workflow(submitted_request)

    with SessionLocal.begin() as session:
        request = session.get(
            AccessRequest,
            submitted_request,
        )

        assert request is not None

        request.duration_days = 10

    report = make_report()

    report.request_id = submitted_request

    with SessionLocal() as session:
        with pytest.raises(WorkflowConflictError):
            WorkflowService(session).persist_evaluation(
                run_id,
                report,
            )


def test_failed_workflow_is_persisted(
    submitted_request: int,
) -> None:
    run_id = create_workflow(submitted_request)

    with SessionLocal() as session:
        WorkflowService(session).mark_failed(
            run_id,
            "Synthetic evaluation failure.",
        )

    with SessionLocal() as session:
        run = session.get(
            AgentRun,
            run_id,
        )

        request = session.get(
            AccessRequest,
            submitted_request,
        )

        assert run is not None

        assert request is not None

        assert run.status == "failed"

        assert request.status == "failed"

        assert run.completed_at is not None
