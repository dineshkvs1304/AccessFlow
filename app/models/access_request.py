from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import RequestStatus


class AccessRequest(Base):
    __tablename__ = "access_requests"

    __table_args__ = (
        CheckConstraint(
            "duration_days BETWEEN 1 AND 90",
            name="ck_access_request_duration",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)

    resource_id: Mapped[int] = mapped_column(ForeignKey("resources.id"), index=True)

    permission: Mapped[str] = mapped_column(String(30))

    duration_days: Mapped[int] = mapped_column()

    justification: Mapped[str] = mapped_column(Text)

    status: Mapped[str] = mapped_column(
        String(30),
        default=RequestStatus.SUBMITTED.value,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
