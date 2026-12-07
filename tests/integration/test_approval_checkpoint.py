import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from langchain_core.runnables import RunnableConfig
from sqlalchemy import delete, select

from app.agents.approval_workflow import (
    build_approval_workflow,
)
from app.agents.checkpoints import (
    synchronous_checkpoint_store,
)
from app.db.session import SessionLocal
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.audit_event import AuditEvent
from app.models.employee import Employee
from app.models.enums import ApprovalDecision
from app.models.resource import Resource
from app.schemas.workflow import ApprovalDecisionRequest
from app.services.approval_service import ApprovalService
from app.services.checkpoint_service import (
    CheckpointService,
)
from tests.unit.test_approval_service import make_report

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_WORKFLOW_TESTS") != "1",
    reason="Requires PostgreSQL checkpoint storage.",
)


@pytest.fixture
def approval_workflow() -> Iterator[tuple[str, str, int]]:
    thread_id = f"checkpoint-test-{uuid4()}"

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
            justification=("Synthetic checkpoint integration test."),
            status="validating",
        )

        session.add(request)

        session.flush()

        report = make_report()

        report.request_id = request.id

        assert report.validation is not None

        report.validation.resource_code = "RES002"

        run = AgentRun(
            request_id=request.id,
            initiated_by=employee.id,
            thread_id=thread_id,
            status="evaluating",
            model_name="test-model",
            report=report.model_dump(mode="json"),
        )

        session.add(run)

        session.flush()

        tasks = ApprovalService(session).create_tasks(run.id)

        assert len(tasks) == 1

        run_id = run.id

        request_id = request.id

    try:
        yield run_id, thread_id, request_id

    finally:
        try:
            with synchronous_checkpoint_store() as saver:
                saver.delete_thread(thread_id)

        finally:
            with SessionLocal.begin() as session:
                session.execute(delete(ApprovalTask).where(ApprovalTask.run_id == run_id))

                session.execute(delete(AuditEvent).where(AuditEvent.request_id == request_id))

                session.execute(delete(AgentRun).where(AgentRun.id == run_id))

                session.execute(delete(AccessRequest).where(AccessRequest.id == request_id))


def reconcile(run_id: str) -> str:
    with SessionLocal() as session:
        result = CheckpointService(session).reconcile(run_id)

        return result.checkpoint_status


def record_decision(
    run_id: str,
    decision: ApprovalDecision,
) -> None:
    with SessionLocal() as session:
        manager = session.scalar(select(Employee).where(Employee.employee_code == "EMP004"))

        task = session.scalar(select(ApprovalTask).where(ApprovalTask.run_id == run_id))

        assert manager is not None

        assert task is not None

        ApprovalService(session).decide(
            task.id,
            manager,
            ApprovalDecisionRequest(
                decision=decision,
                reason="Verified checkpoint test decision.",
            ),
        )


def get_checkpoint_values(
    thread_id: str,
) -> dict:
    config: RunnableConfig = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    with synchronous_checkpoint_store() as saver:
        graph = build_approval_workflow().compile(checkpointer=saver)

        snapshot = graph.get_state(config)

        return dict(snapshot.values)


def test_pending_checkpoint_created(
    approval_workflow: tuple[str, str, int],
) -> None:
    run_id, thread_id, _ = approval_workflow

    assert reconcile(run_id) == "interrupted"

    values = get_checkpoint_values(thread_id)

    assert values["run_id"] == run_id


def test_pending_reconciliation_is_idempotent(
    approval_workflow: tuple[str, str, int],
) -> None:
    run_id, _, _ = approval_workflow

    assert reconcile(run_id) == "interrupted"

    assert reconcile(run_id) == "interrupted"


def test_approval_resumes_after_reconnection(
    approval_workflow: tuple[str, str, int],
) -> None:
    run_id, thread_id, _ = approval_workflow

    assert reconcile(run_id) == "interrupted"

    record_decision(
        run_id,
        ApprovalDecision.APPROVE,
    )

    assert reconcile(run_id) == "completed"

    values = get_checkpoint_values(thread_id)

    assert values["decision"] == "approved"

    assert values["stage"] == "ready_for_revalidation"


def test_rejection_terminates_checkpoint(
    approval_workflow: tuple[str, str, int],
) -> None:
    run_id, thread_id, _ = approval_workflow

    reconcile(run_id)

    record_decision(
        run_id,
        ApprovalDecision.REJECT,
    )

    assert reconcile(run_id) == "completed"

    values = get_checkpoint_values(thread_id)

    assert values["decision"] == "rejected"

    assert values["stage"] == "terminated"


def test_missing_checkpoint_recovered_after_approval(
    approval_workflow: tuple[str, str, int],
) -> None:
    run_id, thread_id, _ = approval_workflow

    record_decision(
        run_id,
        ApprovalDecision.APPROVE,
    )

    assert reconcile(run_id) == "completed"

    values = get_checkpoint_values(thread_id)

    assert values["stage"] == "ready_for_revalidation"


def test_completed_checkpoint_is_idempotent(
    approval_workflow: tuple[str, str, int],
) -> None:
    run_id, _, _ = approval_workflow

    record_decision(
        run_id,
        ApprovalDecision.APPROVE,
    )

    assert reconcile(run_id) == "completed"

    assert reconcile(run_id) == "completed"


def test_expired_workflow_terminates_checkpoint(
    approval_workflow: tuple[str, str, int],
) -> None:
    run_id, thread_id, request_id = approval_workflow

    reconcile(run_id)

    with SessionLocal.begin() as session:
        run = session.get(
            AgentRun,
            run_id,
        )

        assert run is not None

        run.approval_deadline = datetime.now(UTC) - timedelta(minutes=1)

    assert reconcile(run_id) == "completed"

    values = get_checkpoint_values(thread_id)

    assert values["decision"] == "expired"

    with SessionLocal() as session:
        run = session.get(
            AgentRun,
            run_id,
        )

        request = session.get(
            AccessRequest,
            request_id,
        )

        assert run is not None

        assert request is not None

        assert run.status == "expired"

        assert request.status == "expired"


def test_concurrent_reconciliation_is_safe(
    approval_workflow: tuple[str, str, int],
) -> None:
    run_id, thread_id, _ = approval_workflow

    reconcile(run_id)

    record_decision(
        run_id,
        ApprovalDecision.APPROVE,
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(
            reconcile,
            run_id,
        )

        second = executor.submit(
            reconcile,
            run_id,
        )

        assert first.result(timeout=30) == "completed"

        assert second.result(timeout=30) == "completed"

    values = get_checkpoint_values(thread_id)

    assert values["decision"] == "approved"

    assert values["stage"] == "ready_for_revalidation"
