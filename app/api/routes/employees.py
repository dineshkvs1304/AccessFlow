from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.models.employee import Employee
from app.models.enums import AccountRole
from app.schemas.employee import EmployeeResponse
from app.security.dependencies import (
    CurrentEmployee,
    Database,
)
from app.security.permissions import (
    can_view_employee,
    is_security_admin,
)

router = APIRouter(
    prefix="/employees",
    tags=["Employees"],
)


@router.get("", response_model=list[EmployeeResponse])
def list_employees(
    db: Database,
    actor: CurrentEmployee,
) -> list[Employee]:
    statement = select(Employee)

    if is_security_admin(actor):
        pass

    elif actor.account_role == AccountRole.MANAGER.value:
        statement = statement.where(Employee.department == actor.department)

    else:
        statement = statement.where(Employee.id == actor.id)

    return list(db.scalars(statement.order_by(Employee.id)).all())


@router.get("/{employee_id}", response_model=EmployeeResponse)
def get_employee(
    employee_id: int,
    db: Database,
    actor: CurrentEmployee,
) -> Employee:
    employee = db.get(Employee, employee_id)

    if employee is None or not can_view_employee(actor, employee):
        raise HTTPException(
            status_code=404,
            detail="Employee not found.",
        )

    return employee
