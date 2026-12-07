from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import AgentRunStatus


class AgentRun(Base):
    __tablename__ = "agent_runs"

    __table_args__ = (
        CheckConstraint(
            "status IN ("
            "'created', 'evaluating', "
            "'pending_approval', 'manual_review', "
            "'approved', 'rejected', "
            "'provisioning', 'completed', "
            "'failed', 'expired'"
            ")",
            name="ck_agent_run_status",
        ),
        Index(
            "uq_agent_runs_active_request",
            "request_id",
            unique=True,
            postgresql_where=text(
                "status IN ("
                "'created', 'evaluating', "
                "'pending_approval', 'manual_review', "
                "'approved', 'provisioning'"
                ")"
            ),
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    request_id: Mapped[int] = mapped_column(
        ForeignKey("access_requests.id"),
        nullable=False,
        index=True,
    )

    initiated_by: Mapped[int] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
    )

    thread_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=AgentRunStatus.CREATED.value,
        server_default=AgentRunStatus.CREATED.value,
        index=True,
    )

    model_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    report: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    request_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    evaluated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    policy_fingerprint: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    failure_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    approval_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
