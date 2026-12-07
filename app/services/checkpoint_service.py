from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.approval_workflow import (
    build_approval_workflow,
)
from app.agents.checkpoints import (
    synchronous_checkpoint_store,
)
from app.models.access_request import AccessRequest
from app.models.agent_run import AgentRun
from app.models.approval import ApprovalTask
from app.models.enums import (
    AgentRunStatus,
    ApprovalStatus,
    RequestStatus,
)
from app.services.audit_service import record_event

ResumeDecision = Literal[
    "approved",
    "rejected",
    "expired",
]


class CheckpointConflictError(ValueError):
    pass


class CheckpointNotFoundError(LookupError):
    pass


@dataclass(frozen=True)
class CheckpointResult:
    run_id: str
    workflow_status: str
    checkpoint_status: str


def resolve_resume_decision(
    run_status: str,
    task_statuses: list[str],
) -> ResumeDecision | None:
    if run_status == AgentRunStatus.PENDING_APPROVAL.value:
        return None

    if run_status == AgentRunStatus.APPROVED.value:
        if not task_statuses:
            raise CheckpointConflictError("Approved workflow has no approval tasks.")

        if not all(status == ApprovalStatus.APPROVED.value for status in task_statuses):
            raise CheckpointConflictError("Workflow approval state is inconsistent.")

        return "approved"

    if run_status == AgentRunStatus.REJECTED.value:
        if ApprovalStatus.REJECTED.value not in task_statuses:
            raise CheckpointConflictError("Human rejection record is missing.")

        return "rejected"

    if run_status == AgentRunStatus.EXPIRED.value:
        if ApprovalStatus.PENDING.value in task_statuses:
            raise CheckpointConflictError("Expired workflow contains pending tasks.")

        return "expired"

    raise CheckpointConflictError("Workflow cannot resume its approval graph.")


class CheckpointService:
    def __init__(
        self,
        session: Session,
    ) -> None:
        self.session = session

    def reconcile(
        self,
        run_id: str,
    ) -> CheckpointResult:
        try:
            run = self.session.scalar(
                select(AgentRun)
                .where(AgentRun.id == run_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )

            if run is None:
                raise CheckpointNotFoundError("Workflow not found.")

            request = self.session.scalar(
                select(AccessRequest)
                .where(AccessRequest.id == run.request_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )

            if request is None:
                raise CheckpointConflictError("Access request is missing.")

            tasks = list(
                self.session.scalars(
                    select(ApprovalTask)
                    .where(ApprovalTask.run_id == run.id)
                    .order_by(ApprovalTask.id)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                ).all()
            )

            if not tasks:
                raise CheckpointConflictError("Workflow has no human approval tasks.")

            now = datetime.now(UTC)

            if (
                run.status == AgentRunStatus.PENDING_APPROVAL.value
                and run.approval_deadline is not None
                and now >= run.approval_deadline
            ):
                for task in tasks:
                    if task.status == ApprovalStatus.PENDING.value:
                        task.status = ApprovalStatus.EXPIRED.value

                run.status = AgentRunStatus.EXPIRED.value

                run.completed_at = now

                request.status = RequestStatus.EXPIRED.value

                record_event(
                    self.session,
                    request_id=request.id,
                    event_type="workflow.approval_expired",
                    actor="system",
                    details={
                        "run_id": run.id,
                    },
                )

            decision = resolve_resume_decision(
                run.status,
                [task.status for task in tasks],
            )

            config: RunnableConfig = {
                "configurable": {
                    "thread_id": run.thread_id,
                }
            }

            with synchronous_checkpoint_store() as saver:
                graph = build_approval_workflow().compile(checkpointer=saver)

                snapshot = graph.get_state(config)

                if not snapshot.values:
                    graph.invoke(
                        {
                            "run_id": run.id,
                            "request_id": run.request_id,
                            "required_roles": [task.required_role for task in tasks],
                            "stage": "awaiting_human_approval",
                        },
                        config,
                    )

                    snapshot = graph.get_state(config)

                if (
                    snapshot.values.get("run_id") != run.id
                    or snapshot.values.get("request_id") != run.request_id
                ):
                    raise CheckpointConflictError("Checkpoint identity mismatch.")

                expected_roles = sorted(task.required_role for task in tasks)

                checkpoint_roles = sorted(
                    snapshot.values.get(
                        "required_roles",
                        [],
                    )
                )

                if checkpoint_roles != expected_roles:
                    raise CheckpointConflictError("Checkpoint approval roles mismatch.")

                if snapshot.next:
                    if snapshot.next != ("human_approval",):
                        raise CheckpointConflictError("Unexpected checkpoint node.")

                    if decision is None:
                        checkpoint_status = "interrupted"

                    else:
                        graph.invoke(
                            Command(resume=decision),
                            config,
                        )

                        snapshot = graph.get_state(config)

                        if snapshot.next:
                            raise CheckpointConflictError("Approval graph did not complete.")

                        checkpoint_status = "completed"

                else:
                    checkpoint_status = "completed"

                if checkpoint_status == "completed":
                    if decision is None:
                        raise CheckpointConflictError("Checkpoint completed before approval.")

                    if snapshot.values.get("decision") != decision:
                        raise CheckpointConflictError("Checkpoint decision mismatch.")

                    expected_stage = (
                        "ready_for_revalidation" if decision == "approved" else "terminated"
                    )

                    if snapshot.values.get("stage") != expected_stage:
                        raise CheckpointConflictError("Checkpoint terminal stage mismatch.")

            result = CheckpointResult(
                run_id=run.id,
                workflow_status=run.status,
                checkpoint_status=checkpoint_status,
            )

            self.session.commit()

            return result

        except Exception:
            self.session.rollback()

            raise

    def recover_stale_evaluations(
        self,
        stale_after_minutes: int = 15,
    ) -> int:
        if stale_after_minutes < 15:
            raise ValueError("Recovery threshold must be at least 15 minutes.")

        cutoff = datetime.now(UTC) - timedelta(minutes=stale_after_minutes)

        try:
            runs = list(
                self.session.scalars(
                    select(AgentRun)
                    .where(
                        AgentRun.status == AgentRunStatus.EVALUATING.value,
                        AgentRun.created_at < cutoff,
                    )
                    .order_by(AgentRun.created_at)
                    .with_for_update(skip_locked=True)
                ).all()
            )

            recovered = 0

            for run in runs:
                request = self.session.scalar(
                    select(AccessRequest)
                    .where(AccessRequest.id == run.request_id)
                    .with_for_update()
                )

                if request is None:
                    continue

                if request.status not in {
                    RequestStatus.SUBMITTED.value,
                    RequestStatus.VALIDATING.value,
                }:
                    continue

                run.status = AgentRunStatus.FAILED.value

                run.failure_reason = "Stale evaluation recovered after interrupted execution."

                run.completed_at = datetime.now(UTC)

                request.status = RequestStatus.FAILED.value

                record_event(
                    self.session,
                    request_id=request.id,
                    event_type="workflow.stale_execution_recovered",
                    actor="system",
                    details={
                        "run_id": run.id,
                    },
                )

                recovered += 1

            self.session.commit()

            return recovered

        except Exception:
            self.session.rollback()

            raise
