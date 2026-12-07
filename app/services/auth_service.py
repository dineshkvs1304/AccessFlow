from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.security.passwords import (
    DUMMY_HASH,
    verify_password,
)


class AuthenticationError(Exception):
    pass


class AuthService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def authenticate(
        self,
        employee_code: str,
        password: str,
    ) -> Employee:
        employee = self.session.scalar(
            select(Employee).where(Employee.employee_code == employee_code)
        )

        if employee is None or employee.password_hash is None:
            verify_password(password, DUMMY_HASH)

            raise AuthenticationError("Invalid employee code or password.")

        password_valid = verify_password(
            password,
            employee.password_hash,
        )

        if not password_valid or not employee.is_active:
            raise AuthenticationError("Invalid employee code or password.")

        return employee
