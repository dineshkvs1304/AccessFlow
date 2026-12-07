from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.access_grant import AccessGrant
from app.models.employee import Employee
from app.models.enums import GrantStatus
from app.security.provisioning_permissions import can_provision_access
from app.services.audit_service import record_event


class GrantLifecycleError(ValueError):
    pass


class GrantNotFoundError(LookupError):
    pass


class ExpirationService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _end(
        self, grant: AccessGrant, status: GrantStatus, reason: str, actor: str, now: datetime
    ) -> None:
        grant.status = status.value
        grant.ended_at = now
        grant.termination_reason = reason
        record_event(
            self.session,
            request_id=grant.request_id,
            event_type=f"access.{status.value}",
            actor=actor,
            details={"grant_id": grant.id, "run_id": grant.run_id, "reason": reason},
        )

    def expire_due(self) -> int:
        try:
            now = datetime.now(UTC)
            grants = list(
                self.session.scalars(
                    select(AccessGrant)
                    .where(
                        AccessGrant.status == GrantStatus.ACTIVE.value,
                        AccessGrant.expires_at <= now,
                    )
                    .order_by(AccessGrant.id)
                    .with_for_update(skip_locked=True)
                    .execution_options(populate_existing=True)
                ).all()
            )
            for grant in grants:
                self._end(
                    grant, GrantStatus.EXPIRED, "Scheduled access duration elapsed.", "system", now
                )
            self.session.commit()
            return len(grants)
        except Exception:
            self.session.rollback()
            raise

    def revoke(self, grant_id: int, actor: Employee, reason: str) -> AccessGrant:
        try:
            current = self.session.get(
                Employee, actor.id, populate_existing=True, with_for_update=True
            )
            if current is None or not can_provision_access(current):
                raise PermissionError("Revocation is not authorized.")
            grant = self.session.scalar(
                select(AccessGrant)
                .where(AccessGrant.id == grant_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if grant is None:
                raise GrantNotFoundError("Access grant not found.")
            if grant.status == GrantStatus.REVOKED.value and grant.termination_reason == reason:
                self.session.commit()
                return grant
            if grant.status != GrantStatus.ACTIVE.value:
                raise GrantLifecycleError("Grant is no longer active.")
            now = datetime.now(UTC)
            if grant.expires_at <= now:
                raise GrantLifecycleError("Grant has expired; run expiration reconciliation.")
            self._end(grant, GrantStatus.REVOKED, reason, current.employee_code, now)
            self.session.commit()
            return grant
        except Exception:
            self.session.rollback()
            raise
