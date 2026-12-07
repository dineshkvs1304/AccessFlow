from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordRequestForm

from app.core.config import get_settings
from app.models.employee import Employee
from app.schemas.auth import IdentityResponse, TokenResponse
from app.security.dependencies import CurrentEmployee, Database
from app.security.tokens import create_access_token
from app.services.auth_service import (
    AuthenticationError,
    AuthService,
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post("/token", response_model=TokenResponse)
def issue_token(
    form: Annotated[
        OAuth2PasswordRequestForm,
        Depends(),
    ],
    db: Database,
    response: Response,
) -> TokenResponse:
    try:
        employee = AuthService(db).authenticate(
            form.username,
            form.password,
        )

    except AuthenticationError as exc:
        raise HTTPException(
            status_code=401,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return TokenResponse(
        access_token=create_access_token(employee.employee_code),
        expires_in=(get_settings().access_token_expire_minutes * 60),
    )


@router.get("/me", response_model=IdentityResponse)
def get_identity(
    employee: CurrentEmployee,
) -> Employee:
    return employee
