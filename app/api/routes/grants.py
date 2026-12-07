from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import select

from app.agents.nodes.provisioning import (
    ProvisioningValidationError,
)
from app.models.access_grant import AccessGrant
from app.models.employee import Employee
from app.schemas.workflow import AccessGrantResponse, RevokeAccessRequest
from app.security.dependencies import (
    CurrentEmployee,
    Database,
)
from app.security.permissions import can_view_employee
from app.services.expiration_service import (
    ExpirationService,
    GrantLifecycleError,
    GrantNotFoundError,
)
from app.services.provisioning_service import (
    ProvisioningAuthorizationError,
    ProvisioningConflictError,
    ProvisioningNotFoundError,
    ProvisioningService,
)

router = APIRouter(
    prefix="/grants",
    tags=["Access Grants"],
)


@router.post(
    "/provision/{run_id}",
    response_model=AccessGrantResponse,
)
def provision_access(
    run_id: Annotated[
        str,
        Path(min_length=36, max_length=36),
    ],
    session: Database,
    actor: CurrentEmployee,
) -> AccessGrantResponse:
    try:
        grant = ProvisioningService(session).provision(
            run_id,
            actor,
        )

    except ProvisioningNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found.",
        ) from exc

    except ProvisioningAuthorizationError as exc:
        raise HTTPException(
            status_code=403,
            detail="Provisioning is not authorized.",
        ) from exc

    except (
        ProvisioningConflictError,
        ProvisioningValidationError,
    ) as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return AccessGrantResponse.model_validate(grant)


@router.get(
    "",
    response_model=list[AccessGrantResponse],
)
def list_grants(
    session: Database,
    actor: CurrentEmployee,
) -> list[AccessGrantResponse]:
    rows = session.execute(
        select(
            AccessGrant,
            Employee,
        )
        .join(
            Employee,
            Employee.id == AccessGrant.employee_id,
        )
        .order_by(AccessGrant.id.desc())
    ).all()

    return [
        AccessGrantResponse.model_validate(grant)
        for grant, employee in rows
        if can_view_employee(actor, employee)
    ]


@router.get(
    "/{grant_id}",
    response_model=AccessGrantResponse,
)
def get_grant(
    grant_id: Annotated[int, Path(gt=0)],
    session: Database,
    actor: CurrentEmployee,
) -> AccessGrantResponse:
    grant = session.get(
        AccessGrant,
        grant_id,
    )

    if grant is None:
        raise HTTPException(
            status_code=404,
            detail="Access grant not found.",
        )

    employee = session.get(
        Employee,
        grant.employee_id,
    )

    if employee is None or not can_view_employee(actor, employee):
        raise HTTPException(
            status_code=404,
            detail="Access grant not found.",
        )

    return AccessGrantResponse.model_validate(grant)


@router.post("/{grant_id}/revoke", response_model=AccessGrantResponse)
def revoke_grant(
    grant_id: Annotated[int, Path(gt=0)],
    payload: RevokeAccessRequest,
    session: Database,
    actor: CurrentEmployee,
) -> AccessGrantResponse:
    try:
        grant = ExpirationService(session).revoke(grant_id, actor, payload.reason)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except GrantNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except GrantLifecycleError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return AccessGrantResponse.model_validate(grant)
