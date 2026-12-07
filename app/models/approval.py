from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import ApprovalStatus


class ApprovalTask(Base):
    __tablename__ = "approval_tasks"

    __table_args__ = (
        UniqueConstraint(
            "run_id",
            "required_role",
            name="uq_approval_run_role",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled', 'expired')",
            name="ck_approval_task_status",
        ),
        CheckConstraint(
            "("
            "status IN ('approved', 'rejected') "
            "AND decided_by IS NOT NULL "
            "AND decided_at IS NOT NULL "
            "AND decision_reason IS NOT NULL"
            ") OR ("
            "status IN ('pending', 'cancelled', 'expired') "
            "AND decided_by IS NULL "
            "AND decided_at IS NULL "
            "AND decision_reason IS NULL"
            ")",
            name="ck_approval_decision_fields",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    run_id: Mapped[str] = mapped_column(
        ForeignKey("agent_runs.id"),
        nullable=False,
        index=True,
    )

    required_role: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=ApprovalStatus.PENDING.value,
        server_default=ApprovalStatus.PENDING.value,
        index=True,
    )

    decided_by: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id"),
        nullable=True,
    )

    decision_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
