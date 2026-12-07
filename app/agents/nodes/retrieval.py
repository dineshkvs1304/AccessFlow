import logging

from app.agents.contracts import (
    AgentFailure,
    FailureSource,
)
from app.agents.dependencies import AgentDependencies
from app.agents.state import AgentState

logger = logging.getLogger(__name__)


async def retrieve_policy_evidence(
    state: AgentState,
    dependencies: AgentDependencies,
) -> AgentState:
    request = state["request"]

    resource = state["resource"]

    interpretation = state["interpretation"]

    query = (
        f"{resource.environment} "
        f"{resource.classification} "
        f"{request.permission} access "
        f"for {request.duration_days} days. "
        f"{interpretation.search_query}"
    )

    try:
        evidence = await dependencies.retriever.search(
            query=query,
            top_k=dependencies.top_k,
        )

        if not evidence:
            return {
                "failures": [
                    *state.get("failures", []),
                    AgentFailure(
                        node="retrieve_policy_evidence",
                        source=FailureSource.DATA,
                        code="POLICY_EVIDENCE_MISSING",
                        message=("No supporting policy documents were retrieved."),
                    ),
                ]
            }

        return {
            "evidence": evidence,
            "completed_nodes": [
                *state.get("completed_nodes", []),
                "retrieve_policy_evidence",
            ],
        }

    except Exception as exc:
        logger.warning(
            "Policy retrieval failed: %s",
            type(exc).__name__,
        )

        return {
            "failures": [
                *state.get("failures", []),
                AgentFailure(
                    node="retrieve_policy_evidence",
                    source=FailureSource.TOOL,
                    code="POLICY_RETRIEVAL_FAILED",
                    message=("Policy evidence could not be retrieved."),
                ),
            ]
        }
