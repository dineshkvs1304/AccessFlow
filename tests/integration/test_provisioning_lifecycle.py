import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.agents.checkpoints import (
    synchronous_checkpoint_store,
)
from app.db.session import SessionLocal
from app.knowledge.ontology.fingerprint import get_policy_fingerprint
from app.models.access_grant import AccessGrant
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
from app.services.expiration_service import ExpirationService, GrantLifecycleError
from app.services.provisioning_service import (
    ProvisioningAuthorizationError,
    ProvisioningConflictError,
    ProvisioningService,
)
from app.services.workflow_service import build_request_snapshot
from tests.unit.test_approval_service import make_report

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_WORKFLOW_TESTS") != "1" or os.getenv("RUN_LIVE_PROVISIONING_TESTS") != "1",
    reason="Requires disposable PostgreSQL test database and checkpoint storage.",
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
            request_snapshot=build_request_snapshot(request, employee, resource),
            policy_fingerprint=get_policy_fingerprint(),
            evaluated_at=datetime.now(UTC),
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
                session.execute(delete(AccessGrant).where(AccessGrant.run_id == run_id))
                session.execute(delete(ApprovalTask).where(ApprovalTask.run_id == run_id))

                session.execute(delete(AuditEvent).where(AuditEvent.request_id == request_id))

                session.execute(delete(AgentRun).where(AgentRun.id == run_id))

                session.execute(delete(AccessRequest).where(AccessRequest.id == request_id))


def employee(session: Session, code: str) -> Employee:
    actor = session.scalar(select(Employee).where(Employee.employee_code == code))
    assert actor is not None
    return actor


def approve(session: Session, run_id: str) -> None:
    task = session.scalar(select(ApprovalTask).where(ApprovalTask.run_id == run_id))
    assert task is not None
    ApprovalService(session).decide(
        task.id,
        employee(session, "EMP004"),
        ApprovalDecisionRequest(
            decision=ApprovalDecision.APPROVE, reason="Verified test approval."
        ),
    )
    CheckpointService(session).reconcile(run_id)


def test_pending_cannot_provision(approval_workflow: tuple[str, str, int]) -> None:
    run_id, _, _ = approval_workflow
    with SessionLocal() as session:
        with pytest.raises(ProvisioningConflictError):
            ProvisioningService(session).provision(run_id, employee(session, "EMP006"))


def test_unauthorized_cannot_provision(approval_workflow: tuple[str, str, int]) -> None:
    run_id, _, _ = approval_workflow
    with SessionLocal() as session:
        approve(session, run_id)
        with pytest.raises(ProvisioningAuthorizationError):
            ProvisioningService(session).provision(run_id, employee(session, "EMP001"))


@pytest.mark.parametrize("change", ["policy", "request"])
def test_changed_context_blocks_provisioning(
    approval_workflow: tuple[str, str, int], change: str
) -> None:
    run_id, _, request_id = approval_workflow
    with SessionLocal() as session:
        approve(session, run_id)
        if change == "policy":
            run = session.get(AgentRun, run_id)
            assert run is not None
            run.policy_fingerprint = "0" * 64
        else:
            request = session.get(AccessRequest, request_id)
            assert request is not None
            request.duration_days = 6
        session.commit()
        with pytest.raises(ProvisioningConflictError):
            ProvisioningService(session).provision(run_id, employee(session, "EMP006"))
        assert session.scalar(select(AccessGrant).where(AccessGrant.run_id == run_id)) is None


def test_provision_and_revoke(approval_workflow: tuple[str, str, int]) -> None:
    run_id, _, request_id = approval_workflow
    with SessionLocal() as session:
        approve(session, run_id)
        admin = employee(session, "EMP006")
        service = ProvisioningService(session)
        grant = service.provision(run_id, admin)
        assert grant.status == "active"
        assert grant.provisioning_mode == "simulation"
        assert service.provision(run_id, admin).id == grant.id
        lifecycle = ExpirationService(session)
        with pytest.raises(PermissionError):
            lifecycle.revoke(grant.id, employee(session, "EMP001"), "Unauthorized test revocation.")
        reason = "Verified test revocation."
        assert lifecycle.revoke(grant.id, admin, reason).status == "revoked"
        assert lifecycle.revoke(grant.id, admin, reason).id == grant.id
        with pytest.raises(GrantLifecycleError):
            lifecycle.revoke(grant.id, admin, "Different test reason.")
        events = list(
            session.scalars(select(AuditEvent).where(AuditEvent.request_id == request_id))
        )
        assert sum(e.event_type == "access.provisioned" for e in events) == 1
        assert sum(e.event_type == "access.revoked" for e in events) == 1


def test_expiration(approval_workflow: tuple[str, str, int]) -> None:
    run_id, _, request_id = approval_workflow
    with SessionLocal() as session:
        approve(session, run_id)
        admin = employee(session, "EMP006")
        grant = ProvisioningService(session).provision(run_id, admin)
        grant.granted_at = datetime.now(UTC) - timedelta(days=2)
        grant.expires_at = datetime.now(UTC) - timedelta(days=1)
        session.commit()
        # Reconciliation is global; do not run against a shared database.
        ExpirationService(session).expire_due()
        session.refresh(grant)
        assert grant.status == "expired"
        assert grant.ended_at is not None
        ExpirationService(session).expire_due()
        events = list(
            session.scalars(select(AuditEvent).where(AuditEvent.request_id == request_id))
        )
        assert sum(e.event_type == "access.expired" for e in events) == 1
