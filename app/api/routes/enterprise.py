from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Response,
)
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBasic,
    HTTPBasicCredentials,
    HTTPBearer,
)
from pydantic import BaseModel
from sqlalchemy import select

from app.core.config import get_settings
from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.resource import Resource
from app.security.dependencies import Database
from app.security.service_tokens import (
    InvalidServiceTokenError,
    ServiceClaims,
    create_service_token,
    decode_service_token,
    validate_client_credentials,
)
from app.tools.contracts import (
    EmployeeRecord,
    RequestRecord,
    ResourceRecord,
)

router = APIRouter(
    prefix="/enterprise",
    tags=["Enterprise Integration"],
)

basic_auth = HTTPBasic()
bearer_auth = HTTPBearer(auto_error=False)


class ServiceTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    scope: str = "enterprise:read"


def require_service_identity(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_auth),
    ],
) -> ServiceClaims:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Service credentials required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return decode_service_token(credentials.credentials)

    except InvalidServiceTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


ServiceIdentity = Annotated[
    ServiceClaims,
    Depends(require_service_identity),
]


@router.post("/token", response_model=ServiceTokenResponse)
def issue_service_token(
    credentials: Annotated[
        HTTPBasicCredentials,
        Depends(basic_auth),
    ],
    grant_type: Annotated[str, Form()],
    response: Response,
) -> ServiceTokenResponse:
    if grant_type != "client_credentials":
        raise HTTPException(
            status_code=400,
            detail="Unsupported grant type.",
        )

    if not validate_client_credentials(
        credentials.username,
        credentials.password,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid client credentials.",
            headers={"WWW-Authenticate": "Basic"},
        )

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return ServiceTokenResponse(
        access_token=create_service_token(credentials.username),
        expires_in=(get_settings().enterprise_token_expire_minutes * 60),
    )


@router.get(
    "/employees/{employee_code}",
    response_model=EmployeeRecord,
)
def lookup_employee(
    employee_code: str,
    db: Database,
    identity: ServiceIdentity,
) -> EmployeeRecord:
    employee = db.scalar(select(Employee).where(Employee.employee_code == employee_code))

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        )

    return EmployeeRecord(
        employee_code=employee.employee_code,
        department=employee.department,
        role=employee.role,
        account_role=employee.account_role,
        is_active=employee.is_active,
    )


@router.get(
    "/resources/{resource_code}",
    response_model=ResourceRecord,
)
def lookup_resource(
    resource_code: str,
    db: Database,
    identity: ServiceIdentity,
) -> ResourceRecord:
    resource = db.scalar(select(Resource).where(Resource.resource_code == resource_code))

    if resource is None:
        raise HTTPException(
            status_code=404,
            detail="Resource not found.",
        )

    return ResourceRecord(
        resource_code=resource.resource_code,
        name=resource.name,
        environment=resource.environment,
        classification=resource.classification,
        owner_department=resource.owner_department,
    )


@router.get(
    "/requests/{request_id}",
    response_model=RequestRecord,
)
def lookup_request(
    request_id: int,
    db: Database,
    identity: ServiceIdentity,
) -> RequestRecord:
    request = db.get(AccessRequest, request_id)

    if request is None:
        raise HTTPException(
            status_code=404,
            detail="Access request not found.",
        )

    employee = db.get(Employee, request.employee_id)
    resource = db.get(Resource, request.resource_id)

    if employee is None or resource is None:
        raise HTTPException(
            status_code=500,
            detail="Request references missing records.",
        )

    return RequestRecord(
        id=request.id,
        employee_code=employee.employee_code,
        resource_code=resource.resource_code,
        permission=request.permission,
        duration_days=request.duration_days,
        status=request.status,
    )
