import asyncio
import logging

from pydantic import ValidationError

from app.agents.contracts import (
    AgentFailure,
    FailureSource,
)
from app.agents.dependencies import AgentDependencies
from app.agents.state import AgentState
from app.tools.contracts import (
    EmployeeRecord,
    RequestRecord,
    ResourceRecord,
)

logger = logging.getLogger(__name__)


async def retrieve_enterprise_context(
    state: AgentState,
    dependencies: AgentDependencies,
) -> AgentState:
    request = state["request"]

    failures = list(state.get("failures", []))

    try:
        employee_result, resource_result, request_result = await asyncio.gather(
            dependencies.tools.call_tool(
                "lookup_employee",
                {"employee_code": request.employee_code},
            ),
            dependencies.tools.call_tool(
                "lookup_resource",
                {"resource_code": request.resource_code},
            ),
            dependencies.tools.call_tool(
                "lookup_access_request",
                {"request_id": request.request_id},
            ),
        )

        for result in (
            employee_result,
            resource_result,
            request_result,
        ):
            if not result.success:
                error = result.error

                failures.append(
                    AgentFailure(
                        node="retrieve_enterprise_context",
                        source=FailureSource.TOOL,
                        code=(error.category.value if error else "UNKNOWN_TOOL_FAILURE"),
                        message=(f"Enterprise tool failed: {result.tool_name}"),
                        retryable=(error.retryable if error else False),
                    )
                )

        if failures:
            return {"failures": failures}

        employee = EmployeeRecord.model_validate(employee_result.data)

        resource = ResourceRecord.model_validate(resource_result.data)

        enterprise_request = RequestRecord.model_validate(request_result.data)

        matches = (
            employee.employee_code == request.employee_code
            and resource.resource_code == request.resource_code
            and enterprise_request.id == request.request_id
            and enterprise_request.employee_code == request.employee_code
            and enterprise_request.resource_code == request.resource_code
            and enterprise_request.permission == request.permission
            and enterprise_request.duration_days == request.duration_days
            and enterprise_request.status == "submitted"
        )

        if not matches:
            return {
                "failures": [
                    *failures,
                    AgentFailure(
                        node="retrieve_enterprise_context",
                        source=FailureSource.DATA,
                        code="CONTEXT_MISMATCH",
                        message=("Enterprise records do not match the authorized request."),
                    ),
                ]
            }

        return {
            "employee": employee,
            "resource": resource,
            "enterprise_request": enterprise_request,
            "completed_nodes": [
                *state.get("completed_nodes", []),
                "retrieve_enterprise_context",
            ],
        }

    except ValidationError:
        return {
            "failures": [
                *failures,
                AgentFailure(
                    node="retrieve_enterprise_context",
                    source=FailureSource.DATA,
                    code="INVALID_ENTERPRISE_DATA",
                    message=("Enterprise records failed schema validation."),
                ),
            ]
        }

    except Exception as exc:
        logger.warning(
            "Enterprise context retrieval failed: %s",
            type(exc).__name__,
        )

        return {
            "failures": [
                *failures,
                AgentFailure(
                    node="retrieve_enterprise_context",
                    source=FailureSource.TOOL,
                    code="ENTERPRISE_CONTEXT_FAILED",
                    message=("Enterprise context is unavailable."),
                ),
            ]
        }
