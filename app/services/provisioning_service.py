from datetime import UTC, datetime, timedelta

from langchain_core.runnables import RunnableConfig
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.approval_workflow import (
    build_approval_workflow,
)
from app.agents.checkpoints import (
    synchronous_checkpoint_store,
)
from app.agents.contracts import AgentReport
from app.agents.nodes.provisioning import (
    validate_provisioning_policy,
    verify_approval_coverage,
)
from app.core.config import get_settings
from app.knowledge.ontology.contracts import (
    ApprovalRole,
    ValidationContext,
)
from app.knowledge.ontology.fingerprint import (
    get_policy_fingerprint,
)
from app.knowledge.ontology.graph import load_ontology
from app.knowledge.ontology.validator import PolicyValidator
from app.models.access_grant import AccessGrant
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.employee import Employee
from app.models.enums import (
    AgentRunStatus,
    ApprovalStatus,
    Classification,
    Environment,
    GrantStatus,
    Permission,
    RequestStatus,
)
from app.models.resource import Resource
from app.security.approval_permissions import (
    can_approve_role,
)
from app.security.provisioning_permissions import (
    can_provision_access,
)
from app.services.approval_service import (
    required_human_roles,
)
from app.services.audit_service import record_event
from app.services.workflow_service import (
    build_request_snapshot,
)


class ProvisioningNotFoundError(LookupError):
    pass


class ProvisioningAuthorizationError(PermissionError):
    pass


class ProvisioningConflictError(ValueError):
    pass


class ProvisioningService:
    def __init__(
        self,
        session: Session,
    ) -> None:
        self.session = session

    def _verify_checkpoint(
        self,
        run: AgentRun,
        required_roles: set[str],
    ) -> None:
        config: RunnableConfig = {
            "configurable": {
                "thread_id": run.thread_id,
            }
        }

        with synchronous_checkpoint_store() as saver:
            graph = build_approval_workflow().compile(checkpointer=saver)

            snapshot = graph.get_state(config)

            if snapshot.next:
                raise ProvisioningConflictError("Approval checkpoint is incomplete.")

            values = snapshot.values

            if values.get("run_id") != run.id:
                raise ProvisioningConflictError("Checkpoint workflow identity mismatch.")

            if values.get("request_id") != run.request_id:
                raise ProvisioningConflictError("Checkpoint request identity mismatch.")

            if values.get("decision") != "approved":
                raise ProvisioningConflictError("Checkpoint approval is missing.")

            if values.get("stage") != "ready_for_revalidation":
                raise ProvisioningConflictError("Checkpoint is not ready for provisioning.")

            if set(values.get("required_roles", [])) != required_roles:
                raise ProvisioningConflictError("Checkpoint approval roles mismatch.")

    def provision(
        self,
        run_id: str,
        actor: Employee,
    ) -> AccessGrant:
        try:
            settings = get_settings()

            if settings.workflow_provisioning_mode != "simulation":
                raise ProvisioningConflictError("Only simulated provisioning is supported.")

            run = self.session.scalar(
                select(AgentRun)
                .where(AgentRun.id == run_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )

            if run is None:
                raise ProvisioningNotFoundError("Workflow not found.")

            request = self.session.scalar(
                select(AccessRequest)
                .where(AccessRequest.id == run.request_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )

            if request is None:
                raise ProvisioningConflictError("Access request is missing.")

            tasks = list(
                self.session.scalars(
                    select(ApprovalTask)
                    .where(ApprovalTask.run_id == run.id)
                    .order_by(ApprovalTask.id)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                ).all()
            )

            employee_ids = {
                actor.id,
                request.employee_id,
            }

            employee_ids.update(task.decided_by for task in tasks if task.decided_by is not None)

            employees = {
                employee.id: employee
                for employee in self.session.scalars(
                    select(Employee)
                    .where(Employee.id.in_(employee_ids))
                    .order_by(Employee.id)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                ).all()
            }

            current_actor = employees.get(actor.id)

            if current_actor is None or not can_provision_access(current_actor):
                raise ProvisioningAuthorizationError("Provisioning is not authorized.")

            existing_grant = self.session.scalar(
                select(AccessGrant).where(AccessGrant.run_id == run.id)
            )

            if existing_grant is not None:
                if run.status != AgentRunStatus.COMPLETED.value:
                    raise ProvisioningConflictError("Existing grant state is inconsistent.")

                self.session.commit()

                return existing_grant

            if run.status != AgentRunStatus.APPROVED.value:
                raise ProvisioningConflictError("Workflow is not approved.")

            if request.status != RequestStatus.APPROVED.value:
                raise ProvisioningConflictError("Access request is not approved.")

            requester = employees.get(request.employee_id)

            resource = self.session.scalar(
                select(Resource)
                .where(Resource.id == request.resource_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )

            if requester is None or resource is None:
                raise ProvisioningConflictError("Enterprise context is unavailable.")

            if not requester.is_active:
                raise ProvisioningConflictError("Requester is inactive.")

            if current_actor.id == requester.id:
                raise ProvisioningAuthorizationError("Self-provisioning is not permitted.")

            current_snapshot = build_request_snapshot(
                request,
                requester,
                resource,
            )

            if run.request_snapshot != current_snapshot:
                raise ProvisioningConflictError("Enterprise request facts have changed.")

            fingerprint = get_policy_fingerprint()

            if run.policy_fingerprint is None or run.policy_fingerprint != fingerprint:
                raise ProvisioningConflictError("Policy version has changed or is missing.")

            if run.report is None:
                raise ProvisioningConflictError("Agent evaluation report is missing.")

            report = AgentReport.model_validate(run.report)

            if report.request_id != request.id:
                raise ProvisioningConflictError("Agent report identity mismatch.")

            original_roles = {role.value for role in required_human_roles(report)}

            context = ValidationContext(
                employee_code=requester.employee_code,
                employee_active=requester.is_active,
                employee_department=requester.department,
                employee_role=requester.role,
                resource_code=resource.resource_code,
                resource_environment=Environment(resource.environment),
                resource_classification=Classification(resource.classification),
                resource_owner_department=(resource.owner_department),
                permission=Permission(request.permission),
                duration_days=request.duration_days,
                justification=request.justification,
            )

            from pathlib import Path

            validator = PolicyValidator(load_ontology(Path(settings.ontology_directory)))

            validation = validator.validate(context)

            required_roles = validate_provisioning_policy(validation)

            if required_roles != original_roles:
                raise ProvisioningConflictError("Current approval requirements have changed.")

            if not tasks:
                raise ProvisioningConflictError("Human approval records are missing.")

            approved_roles: set[str] = set()

            approver_ids: set[int] = set()

            for task in tasks:
                if (
                    task.status != ApprovalStatus.APPROVED.value
                    or task.decided_by is None
                    or task.decided_at is None
                    or not task.decision_reason
                ):
                    raise ProvisioningConflictError("Incomplete human approval record.")

                if task.decided_by in approver_ids:
                    raise ProvisioningConflictError("Separation of duties violated.")

                approver = employees.get(task.decided_by)

                if approver is None:
                    raise ProvisioningConflictError("Approver identity is unavailable.")

                if not can_approve_role(
                    approver,
                    requester,
                    resource,
                    ApprovalRole(task.required_role),
                ):
                    raise ProvisioningConflictError("Approver is no longer authorized.")

                if run.approval_deadline is None or task.decided_at > run.approval_deadline:
                    raise ProvisioningConflictError("Approval was recorded after its deadline.")

                approver_ids.add(task.decided_by)

                approved_roles.add(task.required_role)

            verify_approval_coverage(
                required_roles,
                approved_roles,
            )

            self._verify_checkpoint(
                run,
                required_roles,
            )

            if get_policy_fingerprint() != fingerprint:
                raise ProvisioningConflictError("Policies changed during revalidation.")

            now = datetime.now(UTC)

            grant = AccessGrant(
                run_id=run.id,
                request_id=request.id,
                employee_id=requester.id,
                resource_id=resource.id,
                permission=request.permission,
                status=GrantStatus.ACTIVE.value,
                provisioning_mode="simulation",
                granted_at=now,
                expires_at=(now + timedelta(days=request.duration_days)),
            )

            self.session.add(grant)

            self.session.flush()

            run.status = AgentRunStatus.COMPLETED.value

            run.completed_at = now

            request.status = RequestStatus.PROVISIONED.value

            record_event(
                self.session,
                request_id=request.id,
                event_type="access.provisioned",
                actor=current_actor.employee_code,
                details={
                    "run_id": run.id,
                    "grant_id": grant.id,
                    "mode": "simulation",
                    "permission": grant.permission,
                    "policy_fingerprint": fingerprint,
                    "approved_roles": sorted(approved_roles),
                    "expires_at": (grant.expires_at.isoformat()),
                },
            )

            self.session.commit()

            return grant

        except Exception:
            self.session.rollback()

            raise
