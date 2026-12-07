from functools import lru_cache

from sqlalchemy.orm import Session

from app.knowledge.ontology.contracts import (
    PolicyValidationResult,
    ValidationContext,
)
from app.knowledge.ontology.graph import get_ontology
from app.knowledge.ontology.validator import PolicyValidator
from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.resource import Resource
from app.security.permissions import can_view_request


class PolicyRequestNotFoundError(LookupError):
    pass


class PolicyContextError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def get_policy_validator() -> PolicyValidator:
    return PolicyValidator(get_ontology())


class PolicyService:
    def __init__(
        self,
        session: Session,
    ) -> None:
        self.session = session

    def validate_request(
        self,
        request_id: int,
        actor: Employee,
    ) -> PolicyValidationResult:
        request = self.session.get(
            AccessRequest,
            request_id,
        )

        if request is None:
            raise PolicyRequestNotFoundError("Access request not found.")

        employee = self.session.get(
            Employee,
            request.employee_id,
        )

        if employee is None:
            raise PolicyContextError("Request employee record is missing.")

        if not can_view_request(
            actor,
            request,
            employee,
        ):
            raise PolicyRequestNotFoundError("Access request not found.")

        resource = self.session.get(
            Resource,
            request.resource_id,
        )

        if resource is None:
            raise PolicyContextError("Request resource record is missing.")

        context = ValidationContext.model_validate(
            {
                "employee_code": employee.employee_code,
                "employee_active": employee.is_active,
                "employee_department": employee.department,
                "employee_role": employee.role,
                "resource_code": resource.resource_code,
                "resource_environment": resource.environment,
                "resource_classification": resource.classification,
                "resource_owner_department": resource.owner_department,
                "permission": request.permission,
                "duration_days": request.duration_days,
                "justification": request.justification,
            }
        )

        return get_policy_validator().validate(context)
