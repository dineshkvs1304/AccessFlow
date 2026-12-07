import asyncio
import logging

from pydantic import ValidationError

from app.agents.contracts import (
    AgentFailure,
    FailureSource,
)
from app.agents.dependencies import AgentDependencies, FilteredPolicyRetriever
from app.agents.state import AgentState
from app.knowledge.ontology.contracts import ValidationContext

logger = logging.getLogger(__name__)


async def validate_enterprise_policy(
    state: AgentState,
    dependencies: AgentDependencies,
) -> AgentState:
    request = state["request"]
    employee = state["employee"]
    resource = state["resource"]

    try:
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

        validation = await asyncio.to_thread(
            dependencies.validator.validate,
            context,
        )

        evidence = list(state.get("evidence", []))
        retrieved_ids = {chunk.policy_id for chunk in evidence}
        seen = {chunk.chunk_id for chunk in evidence}
        for policy_id in sorted(set(validation.applicable_policy_ids) - retrieved_ids):
            query = f"{policy_id} enterprise access approval identity duration policy"
            if isinstance(dependencies.retriever, FilteredPolicyRetriever):
                extra = await dependencies.retriever.search_policy(
                    query=query, policy_id=policy_id, top_k=dependencies.top_k
                )
            else:
                extra = await dependencies.retriever.search(query=query, top_k=dependencies.top_k)
            for chunk in extra:
                if chunk.policy_id == policy_id and chunk.chunk_id not in seen:
                    evidence.append(chunk)
                    seen.add(chunk.chunk_id)
        retrieved_ids = {chunk.policy_id for chunk in evidence}

        missing_evidence = sorted(set(validation.applicable_policy_ids) - retrieved_ids)

        return {
            "validation": validation,
            "evidence": evidence,
            "missing_policy_evidence": missing_evidence,
            "completed_nodes": [
                *state.get("completed_nodes", []),
                "validate_enterprise_policy",
            ],
        }

    except ValidationError:
        return {
            "failures": [
                *state.get("failures", []),
                AgentFailure(
                    node="validate_enterprise_policy",
                    source=FailureSource.DATA,
                    code="INVALID_POLICY_CONTEXT",
                    message=("Policy validation context is invalid."),
                ),
            ]
        }

    except Exception as exc:
        logger.warning(
            "Policy validation failed: %s",
            type(exc).__name__,
        )

        return {
            "failures": [
                *state.get("failures", []),
                AgentFailure(
                    node="validate_enterprise_policy",
                    source=FailureSource.AGENT,
                    code="POLICY_VALIDATION_FAILED",
                    message=("The deterministic policy validator could not complete."),
                ),
            ]
        }
