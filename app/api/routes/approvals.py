import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.schemas.workflow import (
    ApprovalDecisionRequest,
    ApprovalTaskResponse,
)
from app.security.dependencies import CurrentEmployee, Database
from app.services.approval_service import (
    ApprovalAuthorizationError,
    ApprovalConflictError,
    ApprovalContextError,
    ApprovalNotFoundError,
    ApprovalService,
)
from app.services.checkpoint_service import CheckpointService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/approvals",
    tags=["Human Approvals"],
)


@router.get(
    "/pending",
    response_model=list[ApprovalTaskResponse],
)
def list_pending_approvals(
    session: Database,
    actor: CurrentEmployee,
) -> list[ApprovalTaskResponse]:
    service = ApprovalService(session)

    tasks = service.list_pending_for_actor(actor)

    return [ApprovalTaskResponse.model_validate(task) for task in tasks]


@router.post(
    "/{task_id}/decision",
    response_model=ApprovalTaskResponse,
)
def decide_approval(
    task_id: Annotated[int, Path(gt=0)],
    payload: ApprovalDecisionRequest,
    session: Database,
    actor: CurrentEmployee,
) -> ApprovalTaskResponse:
    service = ApprovalService(session)

    try:
        task = service.decide(
            task_id,
            actor,
            payload,
        )

    except (
        ApprovalNotFoundError,
        ApprovalAuthorizationError,
    ) as exc:
        raise HTTPException(
            status_code=404,
            detail="Approval task not found.",
        ) from exc

    except ApprovalConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except ApprovalContextError as exc:
        raise HTTPException(
            status_code=500,
            detail="Approval context is incomplete.",
        ) from exc

    response = ApprovalTaskResponse.model_validate(task)

    try:
        CheckpointService(session).reconcile(task.run_id)

    except Exception:
        logger.exception(
            "Checkpoint reconciliation failed for workflow %s",
            task.run_id,
        )

        session.rollback()

    return response
