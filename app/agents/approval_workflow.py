from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.agents.nodes.human_approval import (
    HumanApprovalState,
    mark_approval_complete,
    mark_approval_terminated,
    wait_for_human_approval,
)


def route_approval_decision(
    state: HumanApprovalState,
) -> Literal["approval_complete", "approval_terminated"]:
    decision = state.get("decision")

    if decision == "approved":
        return "approval_complete"

    if decision in {"rejected", "expired"}:
        return "approval_terminated"

    raise ValueError("Approval decision is missing or invalid.")


def build_approval_workflow() -> StateGraph:
    builder = StateGraph(HumanApprovalState)

    builder.add_node(
        "human_approval",
        wait_for_human_approval,
    )

    builder.add_node(
        "approval_complete",
        mark_approval_complete,
    )

    builder.add_node(
        "approval_terminated",
        mark_approval_terminated,
    )

    builder.add_edge(
        START,
        "human_approval",
    )

    builder.add_conditional_edges(
        "human_approval",
        route_approval_decision,
        {
            "approval_complete": "approval_complete",
            "approval_terminated": "approval_terminated",
        },
    )

    builder.add_edge(
        "approval_complete",
        END,
    )

    builder.add_edge(
        "approval_terminated",
        END,
    )

    return builder
