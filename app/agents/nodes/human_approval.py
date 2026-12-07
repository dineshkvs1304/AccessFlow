from typing import Any, Literal, TypedDict

from langgraph.types import interrupt


class HumanApprovalState(TypedDict, total=False):
    run_id: str
    request_id: int
    required_roles: list[str]
    decision: Literal["approved", "rejected", "expired"]
    stage: str


def wait_for_human_approval(
    state: HumanApprovalState,
) -> dict[str, Any]:
    decision = interrupt(
        {
            "type": "human_approval_required",
            "run_id": state["run_id"],
            "request_id": state["request_id"],
            "required_roles": state["required_roles"],
            "message": ("Waiting for authorized human decisions."),
        }
    )

    if decision not in (
        "approved",
        "rejected",
        "expired",
    ):
        raise ValueError("Unsupported approval resume decision.")

    return {
        "decision": decision,
        "stage": "decision_received",
    }


def mark_approval_complete(
    state: HumanApprovalState,
) -> dict[str, str]:
    if state.get("decision") != "approved":
        raise ValueError("Approved decision is required.")

    return {
        "stage": "ready_for_revalidation",
    }


def mark_approval_terminated(
    state: HumanApprovalState,
) -> dict[str, str]:
    if state.get("decision") not in {
        "rejected",
        "expired",
    }:
        raise ValueError("Terminal approval decision is required.")

    return {
        "stage": "terminated",
    }
