from typing import Any

from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent


def record_event(
    session: Session,
    *,
    request_id: int,
    event_type: str,
    actor: str,
    details: dict[str, Any],
) -> AuditEvent:
    event = AuditEvent(
        request_id=request_id,
        event_type=event_type,
        actor=actor,
        details=details,
    )

    session.add(event)

    return event
