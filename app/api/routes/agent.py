import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.agents.contracts import AgentReport
from app.security.dependencies import CurrentEmployee, Database
from app.services.agent_service import (
    AgentContextError,
    AgentRequestConflictError,
    AgentRequestNotFoundError,
    AgentService,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/agent",
    tags=["Agent Orchestration"],
)


@router.post(
    "/evaluate/{request_id}",
    response_model=AgentReport,
)
async def evaluate_request(
    request_id: Annotated[int, Path(gt=0)],
    session: Database,
    actor: CurrentEmployee,
) -> AgentReport:
    service = AgentService(session)

    try:
        async with asyncio.timeout(180):
            return await service.evaluate(
                request_id=request_id,
                actor=actor,
            )

    except AgentRequestNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except AgentRequestConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except AgentContextError as exc:
        raise HTTPException(
            status_code=500,
            detail="Invalid enterprise request context.",
        ) from exc

    except TimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="Agent evaluation timed out.",
        ) from exc

    except Exception as exc:
        logger.error(
            "Agent execution unavailable: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=503,
            detail="Agent evaluation is unavailable.",
        ) from exc
