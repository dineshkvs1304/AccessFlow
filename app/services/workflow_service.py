import asyncio
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.contracts import (
    AgentOutcome,
    AgentReport,
    AgentRequest,
)
from app.knowledge.ontology.fingerprint import (
    get_policy_fingerprint,
)
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.employee import Employee
from app.models.enums import AgentRunStatus, RequestStatus
from app.models.resource import Resource
from app.security.permissions import can_view_request
from app.services.agent_service import get_accessflow_agent
from app.services.approval_service import ApprovalService
from app.services.audit_service import record_event
from app.services.checkpoint_service import CheckpointService

logger = logging.getLogger(__name__)


class WorkflowNotFoundError(LookupError):
    pass


class WorkflowConflictError(ValueError):
    pass


class WorkflowExecutionError(RuntimeError):
    pass


ACTIVE_RUN_STATUSES = {
    AgentRunStatus.CREATED.value,
    AgentRunStatus.EVALUATING.value,
    AgentRunStatus.PENDING_APPROVAL.value,
    AgentRunStatus.MANUAL_REVIEW.value,
    AgentRunStatus.APPROVED.value,
    AgentRunStatus.PROVISIONING.value,
}


def build_request_snapshot(
    request: AccessRequest,
    employee: Employee,
    resource: Resource,
) -> dict[str, Any]:
    return {
        "request_id": request.id,
        "employee_id": employee.id,
        "employee_code": employee.employee_code,
        "employee_active": employee.is_active,
        "employee_department": employee.department,
        "employee_role": employee.role,
        "employee_account_role": employee.account_role,
        "resource_id": resource.id,
        "resource_code": resource.resource_code,
        "resource_environment": resource.environment,
        "resource_classification": resource.classification,
        "resource_owner_department": resource.owner_department,
        "permission": request.permission,
        "duration_days": request.duration_days,
        "justification": request.justification,
    }


def build_agent_request(
    snapshot: dict[str, Any],
) -> AgentRequest:
    return AgentRequest(
        request_id=snapshot["request_id"],
        employee_code=snapshot["employee_code"],
        resource_code=snapshot["resource_code"],
        permission=snapshot["permission"],
        duration_days=snapshot["duration_days"],
        justification=snapshot["justification"],
    )


class WorkflowService:
    def __init__(
        self,
        session: Session,
    ) -> None:
        self.session = session

    def _audit(
        self,
        request_id: int,
        event_type: str,
        actor: str,
        details: dict[str, Any],
    ) -> None:
        record_event(
            self.session,
            request_id=request_id,
            event_type=event_type,
            actor=actor,
            details=details,
        )

    def _lock_run(
        self,
        run_id: str,
    ) -> AgentRun:
        run = self.session.scalar(
            select(AgentRun)
            .where(AgentRun.id == run_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if run is None:
            raise WorkflowNotFoundError("Workflow not found.")

        return run

    def _load_context(
        self,
        request_id: int,
        lock: bool = False,
    ) -> tuple[AccessRequest, Employee, Resource]:
        statement = select(AccessRequest).where(AccessRequest.id == request_id)

        if lock:
            statement = statement.with_for_update()

        request = self.session.scalar(statement)

        if request is None:
            raise WorkflowNotFoundError("Access request not found.")

        employee = self.session.get(
            Employee,
            request.employee_id,
            populate_existing=True,
        )

        resource = self.session.get(
            Resource,
            request.resource_id,
            populate_existing=True,
        )

        if employee is None or resource is None:
            raise WorkflowExecutionError("Enterprise context is incomplete.")

        return request, employee, resource

    def get_run(
        self,
        run_id: str,
        actor: Employee,
    ) -> AgentRun:
        run = self.session.get(
            AgentRun,
            run_id,
        )

        if run is None:
            raise WorkflowNotFoundError("Workflow not found.")

        request, employee, _ = self._load_context(run.request_id)

        if not can_view_request(
            actor,
            request,
            employee,
        ):
            raise WorkflowNotFoundError("Workflow not found.")

        return run

    def create_run(
        self,
        request_id: int,
        actor: Employee,
    ) -> AgentRun:
        try:
            request, employee, resource = self._load_context(
                request_id,
                lock=True,
            )

            if not can_view_request(
                actor,
                request,
                employee,
            ):
                raise WorkflowNotFoundError("Access request not found.")

            if not employee.is_active:
                raise WorkflowConflictError("Requester is inactive.")

            if request.status != RequestStatus.SUBMITTED.value:
                raise WorkflowConflictError("Only submitted requests can start workflows.")

            existing = self.session.scalar(
                select(AgentRun).where(
                    AgentRun.request_id == request.id,
                    AgentRun.status.in_(ACTIVE_RUN_STATUSES),
                )
            )

            if existing is not None:
                raise WorkflowConflictError("An active workflow already exists.")

            run_id = str(uuid4())
            policy_fingerprint = get_policy_fingerprint()

            run = AgentRun(
                id=run_id,
                request_id=request.id,
                initiated_by=actor.id,
                thread_id=f"accessflow-{run_id}",
                status=AgentRunStatus.EVALUATING.value,
                policy_fingerprint=policy_fingerprint,
                request_snapshot=build_request_snapshot(
                    request,
                    employee,
                    resource,
                ),
            )

            self.session.add(run)
            self.session.flush()

            self._audit(
                request.id,
                "workflow.started",
                actor.employee_code,
                {
                    "run_id": run.id,
                },
            )

            self.session.commit()
            return run

        except IntegrityError as exc:
            self.session.rollback()
            raise WorkflowConflictError("Workflow creation conflicted with existing data.") from exc

        except Exception:
            self.session.rollback()
            raise

    def persist_evaluation(
        self,
        run_id: str,
        report: AgentReport,
    ) -> AgentRun:
        try:
            run = self._lock_run(run_id)

            if run.status != AgentRunStatus.EVALUATING.value:
                raise WorkflowConflictError("Workflow is not being evaluated.")

            request, employee, resource = self._load_context(
                run.request_id,
                lock=True,
            )

            current_fingerprint = get_policy_fingerprint()
            if (
                getattr(run, "policy_fingerprint", None) is None
                or run.policy_fingerprint != current_fingerprint
            ):
                raise WorkflowConflictError("Policies changed during agent evaluation.")

            if request.status != RequestStatus.SUBMITTED.value:
                raise WorkflowConflictError("Request status changed during evaluation.")

            current_snapshot = build_request_snapshot(
                request,
                employee,
                resource,
            )

            if current_snapshot != run.request_snapshot:
                raise WorkflowConflictError("Request context changed during evaluation.")

            if report.request_id != request.id:
                raise WorkflowExecutionError("Evaluation report request mismatch.")

            if report.provisioning_performed:
                raise WorkflowExecutionError("Evaluation cannot provision access.")

            if report.validation is not None:
                if (
                    report.validation.employee_code != employee.employee_code
                    or report.validation.resource_code != resource.resource_code
                ):
                    raise WorkflowExecutionError("Evaluation context mismatch.")

            run.report = report.model_dump(mode="json")
            run.model_name = report.model_name
            run.evaluated_at = datetime.now(UTC)
            request.status = RequestStatus.VALIDATING.value

            self._audit(
                request.id,
                "workflow.evaluated",
                "system",
                {
                    "run_id": run.id,
                    "agent_run_id": report.run_id,
                    "outcome": report.outcome.value,
                    "model_name": report.model_name,
                },
            )

            if report.outcome == AgentOutcome.DENIED:
                run.status = AgentRunStatus.REJECTED.value
                request.status = RequestStatus.REJECTED.value
                run.completed_at = datetime.now(UTC)

            elif report.outcome == AgentOutcome.FAILED:
                run.status = AgentRunStatus.FAILED.value
                request.status = RequestStatus.FAILED.value
                run.failure_reason = "Agent evaluation failed."
                run.completed_at = datetime.now(UTC)

            elif report.outcome == AgentOutcome.MANUAL_REVIEW:
                run.status = AgentRunStatus.MANUAL_REVIEW.value
                run.failure_reason = "Agent evaluation requires manual review."

            elif report.outcome in {
                AgentOutcome.ELIGIBLE,
                AgentOutcome.APPROVAL_REQUIRED,
            }:
                self.session.flush()
                ApprovalService(self.session).create_tasks(run.id)

            else:
                raise WorkflowExecutionError("Unsupported agent outcome.")

            self._audit(
                request.id,
                "workflow.evaluation_finalized",
                "system",
                {
                    "run_id": run.id,
                    "status": run.status,
                },
            )

            self.session.commit()
            return run

        except Exception:
            self.session.rollback()
            raise

    def mark_failed(
        self,
        run_id: str,
        reason: str,
    ) -> None:
        try:
            run = self._lock_run(run_id)

            if run.status != AgentRunStatus.EVALUATING.value:
                self.session.rollback()
                return

            request, _, _ = self._load_context(
                run.request_id,
                lock=True,
            )

            run.status = AgentRunStatus.FAILED.value
            run.failure_reason = reason
            run.completed_at = datetime.now(UTC)

            if request.status in {
                RequestStatus.SUBMITTED.value,
                RequestStatus.VALIDATING.value,
            }:
                request.status = RequestStatus.FAILED.value

            self._audit(
                request.id,
                "workflow.execution_failed",
                "system",
                {
                    "run_id": run.id,
                    "reason": reason,
                },
            )

            self.session.commit()

        except Exception:
            self.session.rollback()
            raise

    async def start(
        self,
        request_id: int,
        actor: Employee,
    ) -> AgentRun:
        run = self.create_run(
            request_id,
            actor,
        )

        run_id = run.id
        snapshot = run.request_snapshot

        if snapshot is None:
            self.mark_failed(
                run_id,
                "Trusted request snapshot is missing.",
            )
            raise WorkflowExecutionError("Workflow initialization failed.")

        try:
            agent_request = build_agent_request(snapshot)

            async with asyncio.timeout(180):
                agent = await asyncio.to_thread(get_accessflow_agent)
                report = await agent.run(agent_request)

            run = self.persist_evaluation(
                run_id,
                report,
            )

            if run.status == AgentRunStatus.PENDING_APPROVAL.value:
                try:
                    CheckpointService(self.session).reconcile(run.id)
                except Exception:
                    logger.exception(
                        "Checkpoint initialization failed for workflow %s",
                        run.id,
                    )
                    self.session.rollback()
                    self.session.refresh(run)

            return run

        except asyncio.CancelledError:
            self.session.rollback()
            self.mark_failed(
                run_id,
                "Workflow execution was cancelled.",
            )
            raise

        except TimeoutError as exc:
            self.mark_failed(
                run_id,
                "Agent evaluation timed out.",
            )
            raise WorkflowExecutionError("Agent evaluation timed out.") from exc

        except Exception as exc:
            self.mark_failed(
                run_id,
                "Workflow evaluation could not be completed.",
            )
            raise WorkflowExecutionError("Workflow evaluation failed.") from exc
