from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.models.access_request import AccessRequest
from app.models.audit_event import AuditEvent
from app.models.employee import Employee
from app.security.dependencies import (
    CurrentEmployee,
    Database,
)
from app.security.permissions import can_view_request

router = APIRouter(tags=["Audit"])


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_id: int
    event_type: str
    actor: str
    details: dict[str, Any]
    created_at: datetime


@router.get(
    "/access-requests/{request_id}/audit",
    response_model=list[AuditEventResponse],
)
def get_audit_trail(
    request_id: int,
    db: Database,
    actor: CurrentEmployee,
) -> list[AuditEvent]:
    request = db.get(AccessRequest, request_id)

    if request is None:
        raise HTTPException(
            status_code=404,
            detail="Access request not found.",
        )

    requester = db.get(Employee, request.employee_id)

    if requester is None or not can_view_request(actor, request, requester):
        raise HTTPException(
            status_code=404,
            detail="Access request not found.",
        )

    statement = (
        select(AuditEvent).where(AuditEvent.request_id == request_id).order_by(AuditEvent.id)
    )

    return list(db.scalars(statement).all())
