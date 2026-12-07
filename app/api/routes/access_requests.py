from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.enums import AccountRole
from app.schemas.access_request import (
    AccessRequestCreate,
    AccessRequestResponse,
)
from app.security.dependencies import (
    CurrentEmployee,
    Database,
)
from app.security.permissions import (
    can_submit_request,
    can_view_request,
    is_security_admin,
)
from app.services.access_service import (
    AccessService,
    EmployeeNotFoundError,
    InactiveEmployeeError,
    ResourceNotFoundError,
)

router = APIRouter(
    prefix="/access-requests",
    tags=["Access Requests"],
)


@router.post(
    "",
    response_model=AccessRequestResponse,
    status_code=201,
)
def create_request(
    payload: AccessRequestCreate,
    db: Database,
    actor: CurrentEmployee,
) -> AccessRequest:
    if not can_submit_request(actor, payload.employee_id):
        raise HTTPException(
            status_code=403,
            detail="Cannot submit requests for another employee.",
        )

    try:
        return AccessService(db).create_request(payload)

    except (EmployeeNotFoundError, ResourceNotFoundError) as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except InactiveEmployeeError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc


@router.get("", response_model=list[AccessRequestResponse])
def list_requests(
    db: Database,
    actor: CurrentEmployee,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AccessRequest]:
    statement = select(AccessRequest)

    if is_security_admin(actor):
        pass

    elif actor.account_role == AccountRole.MANAGER.value:
        statement = statement.join(
            Employee,
            AccessRequest.employee_id == Employee.id,
        ).where(Employee.department == actor.department)

    else:
        statement = statement.where(AccessRequest.employee_id == actor.id)

    statement = statement.order_by(AccessRequest.id.desc()).limit(limit).offset(offset)

    return list(db.scalars(statement).all())


@router.get(
    "/{request_id}",
    response_model=AccessRequestResponse,
)
def get_request(
    request_id: int,
    db: Database,
    actor: CurrentEmployee,
) -> AccessRequest:
    request = db.get(AccessRequest, request_id)

    if request is None:
        raise HTTPException(
            status_code=404,
            detail="Access request not found.",
        )

    requester = db.get(Employee, request.employee_id)

    if requester is None or not can_view_request(actor, request, requester):
        raise HTTPException(
            status_code=404,
            detail="Access request not found.",
        )

    return request
