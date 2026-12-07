from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.schemas.workflow import (
    WorkflowResponse,
    WorkflowStartRequest,
)
from app.security.dependencies import CurrentEmployee, Database
from app.services.workflow_service import (
    WorkflowConflictError,
    WorkflowExecutionError,
    WorkflowNotFoundError,
    WorkflowService,
)

router = APIRouter(
    prefix="/workflows",
    tags=["Persistent Workflows"],
)


@router.post(
    "/start",
    response_model=WorkflowResponse,
    status_code=201,
)
async def start_workflow(
    payload: WorkflowStartRequest,
    session: Database,
    actor: CurrentEmployee,
) -> WorkflowResponse:
    service = WorkflowService(session)

    try:
        run = await service.start(
            payload.request_id,
            actor,
        )

    except WorkflowNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except WorkflowConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except WorkflowExecutionError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    return WorkflowResponse.model_validate(run)


@router.get(
    "/{run_id}",
    response_model=WorkflowResponse,
)
def get_workflow(
    run_id: Annotated[
        str,
        Path(
            min_length=36,
            max_length=36,
        ),
    ],
    session: Database,
    actor: CurrentEmployee,
) -> WorkflowResponse:
    service = WorkflowService(session)

    try:
        run = service.get_run(
            run_id,
            actor,
        )

    except WorkflowNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found.",
        ) from exc

    return WorkflowResponse.model_validate(run)
