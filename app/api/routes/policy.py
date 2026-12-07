from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from pydantic import ValidationError

from app.knowledge.ontology.consistency import (
    OntologyConsistencyError,
)
from app.knowledge.ontology.contracts import (
    PolicyValidationResult,
)
from app.knowledge.ontology.graph import get_ontology
from app.knowledge.ontology.queries import OntologyQueries
from app.security.dependencies import CurrentEmployee, Database
from app.services.policy_service import (
    PolicyContextError,
    PolicyRequestNotFoundError,
    PolicyService,
)

router = APIRouter(
    prefix="/policy",
    tags=["Policy Validation"],
)


@router.get("/rules")
def list_policy_rules(
    actor: CurrentEmployee,
) -> list[dict[str, str]]:
    try:
        return OntologyQueries(get_ontology()).list_rules()

    except (OSError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Policy knowledge is unavailable.",
        ) from exc


@router.get(
    "/validate/{request_id}",
    response_model=PolicyValidationResult,
)
def validate_access_request(
    request_id: Annotated[int, Path(gt=0)],
    session: Database,
    actor: CurrentEmployee,
) -> PolicyValidationResult:
    service = PolicyService(session)

    try:
        return service.validate_request(
            request_id=request_id,
            actor=actor,
        )

    except PolicyRequestNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except (
        PolicyContextError,
        ValidationError,
    ) as exc:
        raise HTTPException(
            status_code=500,
            detail="Invalid enterprise request context.",
        ) from exc

    except (
        OntologyConsistencyError,
        OSError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail="Policy validation is unavailable.",
        ) from exc
