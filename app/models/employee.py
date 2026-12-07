from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import AccountRole


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_code: Mapped[str] = mapped_column(String(30), unique=True, index=True)

    name: Mapped[str] = mapped_column(String(120))

    email: Mapped[str] = mapped_column(String(255), unique=True)

    department: Mapped[str] = mapped_column(String(100), index=True)

    role: Mapped[str] = mapped_column(String(100))

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)

    account_role: Mapped[str] = mapped_column(
        String(30),
        default=AccountRole.EMPLOYEE.value,
        server_default=AccountRole.EMPLOYEE.value,
    )
