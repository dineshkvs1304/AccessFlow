import pytest

from app.services.checkpoint_service import (
    CheckpointConflictError,
    resolve_resume_decision,
)


def test_pending_workflow_does_not_resume() -> None:
    assert (
        resolve_resume_decision(
            "pending_approval",
            ["pending"],
        )
        is None
    )


def test_partial_approval_does_not_resume() -> None:
    assert (
        resolve_resume_decision(
            "pending_approval",
            ["approved", "pending"],
        )
        is None
    )


def test_all_approvals_allow_resume() -> None:
    assert (
        resolve_resume_decision(
            "approved",
            ["approved", "approved"],
        )
        == "approved"
    )


def test_approved_workflow_without_tasks_rejected() -> None:
    with pytest.raises(CheckpointConflictError):
        resolve_resume_decision(
            "approved",
            [],
        )


@pytest.mark.parametrize(
    "task_status",
    [
        "pending",
        "rejected",
        "cancelled",
        "expired",
    ],
)
def test_incomplete_approval_blocks_resume(
    task_status: str,
) -> None:
    with pytest.raises(CheckpointConflictError):
        resolve_resume_decision(
            "approved",
            ["approved", task_status],
        )


def test_human_rejection_terminates_graph() -> None:
    assert (
        resolve_resume_decision(
            "rejected",
            ["rejected", "cancelled"],
        )
        == "rejected"
    )


def test_rejection_without_decision_rejected() -> None:
    with pytest.raises(CheckpointConflictError):
        resolve_resume_decision(
            "rejected",
            ["cancelled"],
        )


def test_expiration_terminates_graph() -> None:
    assert (
        resolve_resume_decision(
            "expired",
            ["approved", "expired"],
        )
        == "expired"
    )


def test_expired_workflow_with_pending_tasks_rejected() -> None:
    with pytest.raises(CheckpointConflictError):
        resolve_resume_decision(
            "expired",
            ["pending"],
        )


@pytest.mark.parametrize(
    "run_status",
    [
        "created",
        "evaluating",
        "manual_review",
        "failed",
        "provisioning",
        "completed",
    ],
)
def test_unsupported_workflow_status_rejected(
    run_status: str,
) -> None:
    with pytest.raises(CheckpointConflictError):
        resolve_resume_decision(
            run_status,
            ["approved"],
        )
