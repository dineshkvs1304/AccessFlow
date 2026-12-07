from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.enums import RequestStatus
from app.models.resource import Resource
from app.schemas.access_request import AccessRequestCreate
from app.services.audit_service import record_event


class EmployeeNotFoundError(Exception):
    pass


class ResourceNotFoundError(Exception):
    pass


class InactiveEmployeeError(Exception):
    pass


class AccessService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_request(
        self,
        payload: AccessRequestCreate,
    ) -> AccessRequest:
        employee = self.session.get(Employee, payload.employee_id)

        if employee is None:
            raise EmployeeNotFoundError("Employee not found.")

        if not employee.is_active:
            raise InactiveEmployeeError("Inactive employees cannot request access.")

        resource = self.session.get(Resource, payload.resource_id)

        if resource is None:
            raise ResourceNotFoundError("Resource not found.")

        request = AccessRequest(
            employee_id=employee.id,
            resource_id=resource.id,
            permission=payload.permission.value,
            duration_days=payload.duration_days,
            justification=payload.justification,
            status=RequestStatus.SUBMITTED.value,
        )

        try:
            self.session.add(request)
            self.session.flush()

            record_event(
                self.session,
                request_id=request.id,
                event_type="request.submitted",
                actor=employee.employee_code,
                details={
                    "resource_code": resource.resource_code,
                    "permission": payload.permission.value,
                    "duration_days": payload.duration_days,
                },
            )

            self.session.commit()

        except Exception:
            self.session.rollback()
            raise

        return request

    def get_request(
        self,
        request_id: int,
    ) -> AccessRequest | None:
        return self.session.get(AccessRequest, request_id)

    def list_requests(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AccessRequest]:
        statement = (
            select(AccessRequest).order_by(AccessRequest.id.desc()).limit(limit).offset(offset)
        )

        return list(self.session.scalars(statement).all())
