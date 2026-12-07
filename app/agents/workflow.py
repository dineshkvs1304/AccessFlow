from functools import partial
from time import perf_counter
from typing import Literal
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agents.contracts import (
    AgentOutcome,
    AgentReport,
    AgentRequest,
)
from app.agents.dependencies import AgentDependencies
from app.agents.nodes.enterprise import (
    retrieve_enterprise_context,
)
from app.agents.nodes.interpretation import interpret_request
from app.agents.nodes.reporting import (
    generate_report,
    mark_approval_required,
    mark_denied,
    mark_eligible,
    mark_failed,
    mark_manual_review,
)
from app.agents.nodes.retrieval import retrieve_policy_evidence
from app.agents.nodes.validation import validate_enterprise_policy
from app.agents.state import AgentState
from app.knowledge.ontology.contracts import ValidationDecision


def route_after_node(
    state: AgentState,
) -> Literal["continue", "failed"]:
    if state.get("failures"):
        return "failed"

    return "continue"


def route_policy_decision(
    state: AgentState,
) -> Literal[
    "denied",
    "manual_review",
    "approval_required",
    "eligible",
    "failed",
]:
    if state.get("failures"):
        return "failed"

    validation = state.get("validation")

    if validation is None:
        return "failed"

    if validation.decision == ValidationDecision.DENIED:
        return "denied"

    if validation.decision == ValidationDecision.MANUAL_REVIEW:
        return "manual_review"

    if state.get("missing_policy_evidence"):
        return "manual_review"

    interpretation = state.get("interpretation")

    if interpretation and interpretation.missing_information:
        return "manual_review"

    if validation.required_approvals:
        return "approval_required"

    return "eligible"


def build_workflow(
    dependencies: AgentDependencies,
) -> CompiledStateGraph:
    builder = StateGraph(AgentState)

    builder.add_node(
        "interpret_request",
        partial(
            interpret_request,
            dependencies=dependencies,
        ),
    )

    builder.add_node(
        "retrieve_enterprise_context",
        partial(
            retrieve_enterprise_context,
            dependencies=dependencies,
        ),
    )

    builder.add_node(
        "retrieve_policy_evidence",
        partial(
            retrieve_policy_evidence,
            dependencies=dependencies,
        ),
    )

    builder.add_node(
        "validate_enterprise_policy",
        partial(
            validate_enterprise_policy,
            dependencies=dependencies,
        ),
    )

    builder.add_node("mark_denied", mark_denied)

    builder.add_node(
        "mark_manual_review",
        mark_manual_review,
    )

    builder.add_node(
        "mark_approval_required",
        mark_approval_required,
    )

    builder.add_node("mark_eligible", mark_eligible)
    builder.add_node("mark_failed", mark_failed)
    builder.add_node("generate_report", generate_report)

    builder.add_edge(
        START,
        "interpret_request",
    )

    builder.add_conditional_edges(
        "interpret_request",
        route_after_node,
        {
            "continue": "retrieve_enterprise_context",
            "failed": "mark_failed",
        },
    )

    builder.add_conditional_edges(
        "retrieve_enterprise_context",
        route_after_node,
        {
            "continue": "retrieve_policy_evidence",
            "failed": "mark_failed",
        },
    )

    builder.add_conditional_edges(
        "retrieve_policy_evidence",
        route_after_node,
        {
            "continue": "validate_enterprise_policy",
            "failed": "mark_failed",
        },
    )

    builder.add_conditional_edges(
        "validate_enterprise_policy",
        route_policy_decision,
        {
            "denied": "mark_denied",
            "manual_review": "mark_manual_review",
            "approval_required": "mark_approval_required",
            "eligible": "mark_eligible",
            "failed": "mark_failed",
        },
    )

    for node in (
        "mark_denied",
        "mark_manual_review",
        "mark_approval_required",
        "mark_eligible",
        "mark_failed",
    ):
        builder.add_edge(
            node,
            "generate_report",
        )

    builder.add_edge(
        "generate_report",
        END,
    )

    return builder.compile()


class AccessFlowAgent:
    def __init__(
        self,
        dependencies: AgentDependencies,
    ) -> None:
        self.dependencies = dependencies

        self.graph = build_workflow(dependencies)

    async def run(
        self,
        request: AgentRequest,
    ) -> AgentReport:
        started = perf_counter()

        initial_state: AgentState = {
            "run_id": str(uuid4()),
            "request": request,
            "completed_nodes": [],
            "failures": [],
            "evidence": [],
        }

        result = await self.graph.ainvoke(
            initial_state,
            config={"recursion_limit": 20},
        )

        validation = result.get("validation")

        return AgentReport(
            run_id=initial_state["run_id"],
            request_id=request.request_id,
            outcome=result.get(
                "outcome",
                AgentOutcome.FAILED,
            ),
            interpretation=result.get("interpretation"),
            validation=validation,
            required_approvals=(validation.required_approvals if validation else []),
            evidence=result.get("evidence", []),
            missing_policy_evidence=result.get("missing_policy_evidence", []),
            failures=result.get("failures", []),
            completed_nodes=result.get("completed_nodes", []),
            model_name=self.dependencies.model_name,
            summary=result.get(
                "summary",
                "Workflow did not complete.",
            ),
            duration_ms=(perf_counter() - started) * 1000,
            provisioning_performed=False,
        )
