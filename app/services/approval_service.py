from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import AgentOutcome, AgentReport
from app.core.config import get_settings
from app.knowledge.ontology.contracts import (
    ApprovalRole,
    ValidationDecision,
)
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.employee import Employee
from app.models.enums import (
    AgentRunStatus,
    ApprovalDecision,
    ApprovalStatus,
    RequestStatus,
)
from app.models.resource import Resource
from app.schemas.workflow import ApprovalDecisionRequest
from app.security.approval_permissions import (
    can_approve_role,
    has_separation_of_duties,
)
from app.services.audit_service import record_event


class ApprovalNotFoundError(LookupError):
    pass


class ApprovalAuthorizationError(PermissionError):
    pass


class ApprovalConflictError(ValueError):
    pass


class ApprovalContextError(RuntimeError):
    pass


def required_human_roles(
    report: AgentReport,
) -> list[ApprovalRole]:
    if report.outcome not in {
        AgentOutcome.ELIGIBLE,
        AgentOutcome.APPROVAL_REQUIRED,
    }:
        return []

    if report.validation is None:
        raise ApprovalContextError("A validated policy result is required.")

    if report.validation.decision != ValidationDecision.ELIGIBLE:
        raise ApprovalContextError("Policy validation does not permit approval.")

    if report.validation.violations:
        raise ApprovalContextError("Unresolved policy violations exist.")

    if report.failures:
        raise ApprovalContextError("Unresolved agent failures exist.")

    if report.missing_policy_evidence:
        raise ApprovalContextError("Required policy evidence is missing.")

    if report.provisioning_performed:
        raise ApprovalContextError("Unexpected provisioning claim.")

    roles = set(report.required_approvals)

    roles.update(report.validation.required_approvals)

    roles.add(ApprovalRole.RESOURCE_OWNER)

    return sorted(
        roles,
        key=lambda role: role.value,
    )


class ApprovalService:
    def __init__(
        self,
        session: Session,
    ) -> None:
        self.session = session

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
            raise ApprovalNotFoundError("Workflow not found.")

        return run

    def _load_context(
        self,
        run: AgentRun,
    ) -> tuple[AccessRequest, Employee, Resource]:
        request = self.session.scalar(
            select(AccessRequest)
            .where(AccessRequest.id == run.request_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if request is None:
            raise ApprovalContextError("Workflow request is missing.")

        requester = self.session.get(
            Employee,
            request.employee_id,
            populate_existing=True,
        )

        resource = self.session.get(Resource, request.resource_id, populate_existing=True)

        if requester is None or resource is None:
            raise ApprovalContextError("Enterprise context is incomplete.")

        return request, requester, resource

    def _load_tasks(
        self,
        run_id: str,
    ) -> list[ApprovalTask]:
        return list(
            self.session.scalars(
                select(ApprovalTask)
                .where(ApprovalTask.run_id == run_id)
                .order_by(ApprovalTask.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).all()
        )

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

    def _has_distinct_approvers(
        self,
        roles: list[ApprovalRole],
        requester: Employee,
        resource: Resource,
    ) -> bool:
        employees = list(
            self.session.scalars(select(Employee).where(Employee.is_active.is_(True))).all()
        )

        candidates = {
            role: [
                employee.id
                for employee in employees
                if can_approve_role(
                    employee,
                    requester,
                    resource,
                    role,
                )
            ]
            for role in roles
        }

        ordered_roles = sorted(
            roles,
            key=lambda role: len(candidates[role]),
        )

        def assign(
            index: int,
            used: set[int],
        ) -> bool:
            if index == len(ordered_roles):
                return True

            role = ordered_roles[index]

            for employee_id in candidates[role]:
                if employee_id in used:
                    continue

                if assign(
                    index + 1,
                    used | {employee_id},
                ):
                    return True

            return False

        return assign(0, set())

    def create_tasks(
        self,
        run_id: str,
    ) -> list[ApprovalTask]:
        """
        Internal operation.

        Reads the trusted server-persisted agent report.
        The caller owns the database transaction.
        """
        run = self._lock_run(run_id)

        request, requester, resource = self._load_context(run)

        existing = self._load_tasks(run.id)

        if existing:
            return existing

        if run.status != AgentRunStatus.EVALUATING.value:
            raise ApprovalConflictError("Workflow is not ready for approval creation.")

        if request.status != RequestStatus.VALIDATING.value:
            raise ApprovalConflictError("Request is not being validated.")

        if run.report is None:
            raise ApprovalContextError("Persisted evaluation report is missing.")

        report = AgentReport.model_validate(run.report)

        if report.request_id != request.id:
            raise ApprovalContextError("Evaluation report request mismatch.")

        if report.provisioning_performed:
            raise ApprovalContextError("Unexpected provisioning claim in report.")

        roles = required_human_roles(report)

        if not roles:
            raise ApprovalConflictError("Agent outcome does not permit approval tasks.")

        if not requester.is_active:
            raise ApprovalConflictError("Requester is no longer active.")

        if not self._has_distinct_approvers(
            roles,
            requester,
            resource,
        ):
            run.status = AgentRunStatus.MANUAL_REVIEW.value

            run.failure_reason = "Insufficient distinct authorized approvers."

            self._audit(
                request.id,
                "workflow.approver_resolution_failed",
                "system",
                {
                    "run_id": run.id,
                    "required_roles": [role.value for role in roles],
                },
            )

            self.session.flush()

            return []

        now = datetime.now(UTC)

        run.approval_deadline = now + timedelta(
            hours=get_settings().workflow_approval_timeout_hours
        )

        run.status = AgentRunStatus.PENDING_APPROVAL.value

        request.status = RequestStatus.PENDING_APPROVAL.value

        tasks = [
            ApprovalTask(
                run_id=run.id,
                required_role=role.value,
                status=ApprovalStatus.PENDING.value,
            )
            for role in roles
        ]

        self.session.add_all(tasks)

        self.session.flush()

        self._audit(
            request.id,
            "workflow.approvals_created",
            "system",
            {
                "run_id": run.id,
                "required_roles": [role.value for role in roles],
                "approval_deadline": (run.approval_deadline.isoformat()),
            },
        )

        return tasks

    def list_pending_for_actor(
        self,
        actor: Employee,
    ) -> list[ApprovalTask]:
        if not actor.is_active:
            return []

        rows = self.session.execute(
            select(
                ApprovalTask,
                AccessRequest,
                Employee,
                Resource,
            )
            .join(
                AgentRun,
                ApprovalTask.run_id == AgentRun.id,
            )
            .join(
                AccessRequest,
                AgentRun.request_id == AccessRequest.id,
            )
            .join(
                Employee,
                AccessRequest.employee_id == Employee.id,
            )
            .join(
                Resource,
                AccessRequest.resource_id == Resource.id,
            )
            .where(
                ApprovalTask.status == ApprovalStatus.PENDING.value,
                AgentRun.status == AgentRunStatus.PENDING_APPROVAL.value,
                AgentRun.approval_deadline > datetime.now(UTC),
                Employee.is_active.is_(True),
            )
            .order_by(ApprovalTask.created_at)
        ).all()

        available: list[ApprovalTask] = []

        for task, _request, requester, resource in rows:
            if not can_approve_role(
                actor,
                requester,
                resource,
                ApprovalRole(task.required_role),
            ):
                continue

            previous_approvals = set(
                self.session.scalars(
                    select(ApprovalTask.decided_by).where(
                        ApprovalTask.run_id == task.run_id,
                        ApprovalTask.status == ApprovalStatus.APPROVED.value,
                        ApprovalTask.decided_by.is_not(None),
                    )
                ).all()
            )

            if actor.id not in previous_approvals:
                available.append(task)

        return available

    def decide(
        self,
        task_id: int,
        actor: Employee,
        decision: ApprovalDecisionRequest,
    ) -> ApprovalTask:
        """
        Record a human decision in one transaction.

        Lock order:
        workflow -> access request -> approval tasks.
        """
        try:
            run_id = self.session.scalar(
                select(ApprovalTask.run_id).where(ApprovalTask.id == task_id)
            )

            if run_id is None:
                raise ApprovalNotFoundError("Approval task not found.")

            run = self._lock_run(run_id)

            request, requester, resource = self._load_context(run)

            tasks = self._load_tasks(run.id)

            task = next(
                (item for item in tasks if item.id == task_id),
                None,
            )

            if task is None:
                raise ApprovalNotFoundError("Approval task not found.")

            self.session.refresh(actor)

            required_role = ApprovalRole(task.required_role)

            if not can_approve_role(
                actor,
                requester,
                resource,
                required_role,
            ):
                raise ApprovalAuthorizationError("Not authorized to decide this task.")

            if task.status != ApprovalStatus.PENDING.value:
                expected_status = (
                    ApprovalStatus.APPROVED.value
                    if decision.decision == ApprovalDecision.APPROVE
                    else ApprovalStatus.REJECTED.value
                )

                if (
                    task.status == expected_status
                    and task.decided_by == actor.id
                    and task.decision_reason == decision.reason
                ):
                    self.session.commit()

                    return task

                raise ApprovalConflictError("Approval task has already been decided.")

            if run.status != (AgentRunStatus.PENDING_APPROVAL.value):
                raise ApprovalConflictError("Workflow is not awaiting approval.")

            if request.status != (RequestStatus.PENDING_APPROVAL.value):
                raise ApprovalConflictError("Request is not awaiting approval.")

            now = datetime.now(UTC)

            if run.approval_deadline is None or now >= run.approval_deadline:
                raise ApprovalConflictError("Approval deadline has expired.")

            if not requester.is_active:
                raise ApprovalConflictError("Requester is no longer active.")

            previous_approver_ids = {
                item.decided_by
                for item in tasks
                if (item.status == ApprovalStatus.APPROVED.value and item.decided_by is not None)
            }

            if not has_separation_of_duties(
                actor,
                requester,
                previous_approver_ids,
            ):
                raise ApprovalAuthorizationError("Separation of duties violation.")

            task.decided_by = actor.id

            task.decided_at = now

            task.decision_reason = decision.reason

            if decision.decision == ApprovalDecision.REJECT:
                task.status = ApprovalStatus.REJECTED.value

                run.status = AgentRunStatus.REJECTED.value

                run.completed_at = now

                request.status = RequestStatus.REJECTED.value

                for other in tasks:
                    if other.id != task.id and other.status == ApprovalStatus.PENDING.value:
                        other.status = ApprovalStatus.CANCELLED.value

                self._audit(
                    request.id,
                    "workflow.rejected",
                    actor.employee_code,
                    {
                        "run_id": run.id,
                        "task_id": task.id,
                        "required_role": task.required_role,
                        "reason": decision.reason,
                    },
                )

            else:
                task.status = ApprovalStatus.APPROVED.value

                self._audit(
                    request.id,
                    "approval.approved",
                    actor.employee_code,
                    {
                        "run_id": run.id,
                        "task_id": task.id,
                        "required_role": task.required_role,
                        "reason": decision.reason,
                    },
                )

                if all(item.status == ApprovalStatus.APPROVED.value for item in tasks):
                    run.status = AgentRunStatus.APPROVED.value

                    request.status = RequestStatus.APPROVED.value

                    self._audit(
                        request.id,
                        "workflow.approved",
                        "system",
                        {
                            "run_id": run.id,
                            "approval_count": len(tasks),
                        },
                    )

            self.session.commit()

            return task

        except Exception:
            self.session.rollback()

            raise
