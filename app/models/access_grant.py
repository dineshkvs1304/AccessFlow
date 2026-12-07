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
from app.models.enums import GrantStatus


class AccessGrant(Base):
    __tablename__ = "access_grants"

    __table_args__ = (
        CheckConstraint(
            "expires_at > granted_at",
            name="ck_grant_expiration",
        ),
        CheckConstraint(
            "permission IN ('read', 'write', 'admin')",
            name="ck_grant_permission",
        ),
        CheckConstraint(
            "status IN ('active', 'expired', 'revoked')",
            name="ck_grant_status",
        ),
        CheckConstraint(
            "provisioning_mode = 'simulation'",
            name="ck_grant_simulation_only",
        ),
        CheckConstraint(
            "(status = 'active' AND ended_at IS NULL) "
            "OR "
            "(status IN ('expired', 'revoked') "
            "AND ended_at IS NOT NULL)",
            name="ck_grant_termination",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    run_id: Mapped[str] = mapped_column(
        ForeignKey("agent_runs.id"),
        nullable=False,
        unique=True,
    )

    request_id: Mapped[int] = mapped_column(
        ForeignKey("access_requests.id"),
        nullable=False,
        unique=True,
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
        index=True,
    )

    resource_id: Mapped[int] = mapped_column(
        ForeignKey("resources.id"),
        nullable=False,
        index=True,
    )

    permission: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=GrantStatus.ACTIVE.value,
        server_default=GrantStatus.ACTIVE.value,
        index=True,
    )

    provisioning_mode: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="simulation",
        server_default="simulation",
    )

    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    termination_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
