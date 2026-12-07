from app.agents.contracts import AgentOutcome
from app.agents.state import AgentState


def mark_denied(
    state: AgentState,
) -> AgentState:
    return {
        "outcome": AgentOutcome.DENIED,
        "completed_nodes": [
            *state.get("completed_nodes", []),
            "mark_denied",
        ],
    }


def mark_manual_review(
    state: AgentState,
) -> AgentState:
    return {
        "outcome": AgentOutcome.MANUAL_REVIEW,
        "completed_nodes": [
            *state.get("completed_nodes", []),
            "mark_manual_review",
        ],
    }


def mark_approval_required(
    state: AgentState,
) -> AgentState:
    return {
        "outcome": AgentOutcome.APPROVAL_REQUIRED,
        "completed_nodes": [
            *state.get("completed_nodes", []),
            "mark_approval_required",
        ],
    }


def mark_eligible(
    state: AgentState,
) -> AgentState:
    return {
        "outcome": AgentOutcome.ELIGIBLE,
        "completed_nodes": [
            *state.get("completed_nodes", []),
            "mark_eligible",
        ],
    }


def mark_failed(
    state: AgentState,
) -> AgentState:
    return {
        "outcome": AgentOutcome.FAILED,
        "completed_nodes": [
            *state.get("completed_nodes", []),
            "mark_failed",
        ],
    }


def generate_report(
    state: AgentState,
) -> AgentState:
    outcome = state["outcome"]

    validation = state.get("validation")

    if outcome == AgentOutcome.DENIED:
        violations = validation.violations if validation else []

        summary = "The request violates mandatory enterprise policy restrictions. " + " ".join(
            item.message for item in violations
        )

    elif outcome == AgentOutcome.FAILED:
        summary = "The workflow could not complete. No access has been granted."

    elif outcome == AgentOutcome.MANUAL_REVIEW:
        summary = "Additional policy evidence or human verification is required."

    elif outcome == AgentOutcome.APPROVAL_REQUIRED:
        summary = (
            "The request satisfies modeled restrictions but requires authorized human approval."
        )

    else:
        summary = (
            "The request satisfies modeled eligibility "
            "restrictions. Business justification and "
            "least privilege must still be verified."
        )

    return {
        "summary": summary,
        "completed_nodes": [
            *state.get("completed_nodes", []),
            "generate_report",
        ],
    }
