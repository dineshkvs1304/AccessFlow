import asyncio
from functools import lru_cache

from sqlalchemy.orm import Session

from app.agents.contracts import (
    AgentReport,
    AgentRequest,
)
from app.agents.dependencies import get_agent_dependencies
from app.agents.workflow import AccessFlowAgent
from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.resource import Resource
from app.security.permissions import can_view_request


class AgentRequestNotFoundError(LookupError):
    pass


class AgentRequestConflictError(ValueError):
    pass


class AgentContextError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def get_accessflow_agent() -> AccessFlowAgent:
    return AccessFlowAgent(get_agent_dependencies())


class AgentService:
    def __init__(
        self,
        session: Session,
    ) -> None:
        self.session = session

    def prepare_request(
        self,
        request_id: int,
        actor: Employee,
    ) -> AgentRequest:
        request = self.session.get(
            AccessRequest,
            request_id,
        )

        if request is None:
            raise AgentRequestNotFoundError("Access request not found.")

        employee = self.session.get(
            Employee,
            request.employee_id,
        )

        if employee is None:
            raise AgentContextError("Employee record is missing.")

        if not can_view_request(
            actor,
            request,
            employee,
        ):
            raise AgentRequestNotFoundError("Access request not found.")

        if request.status != "submitted":
            raise AgentRequestConflictError("Only submitted requests can be evaluated.")

        resource = self.session.get(
            Resource,
            request.resource_id,
        )

        if resource is None:
            raise AgentContextError("Resource record is missing.")

        return AgentRequest(
            request_id=request.id,
            employee_code=employee.employee_code,
            resource_code=resource.resource_code,
            permission=request.permission,
            duration_days=request.duration_days,
            justification=request.justification,
        )

    async def evaluate(
        self,
        request_id: int,
        actor: Employee,
    ) -> AgentReport:
        request = self.prepare_request(
            request_id,
            actor,
        )

        agent = await asyncio.to_thread(get_accessflow_agent)

        return await agent.run(request)
