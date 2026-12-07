from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.employee import Employee
from app.security.tokens import (
    InvalidTokenError,
    decode_access_token,
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")

Database = Annotated[Session, Depends(get_db)]


def get_current_employee(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Database,
) -> Employee:
    credentials_error = HTTPException(
        status_code=401,
        detail="Invalid or expired credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        claims = decode_access_token(token)

    except InvalidTokenError as exc:
        raise credentials_error from exc

    employee = db.scalar(select(Employee).where(Employee.employee_code == claims.sub))

    if employee is None or not employee.is_active:
        raise credentials_error

    return employee


CurrentEmployee = Annotated[
    Employee,
    Depends(get_current_employee),
]
