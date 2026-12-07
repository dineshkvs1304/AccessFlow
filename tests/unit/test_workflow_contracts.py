import pytest
from pydantic import ValidationError

from app.models.enums import ApprovalDecision
from app.schemas.workflow import (
    ApprovalDecisionRequest,
    RevokeAccessRequest,
    WorkflowStartRequest,
)


def test_valid_workflow_request() -> None:
    request = WorkflowStartRequest(request_id=1)

    assert request.request_id == 1


def test_invalid_workflow_request() -> None:
    with pytest.raises(ValidationError):
        WorkflowStartRequest(request_id=0)


def test_valid_approval_decision() -> None:
    request = ApprovalDecisionRequest(
        decision=ApprovalDecision.APPROVE,
        reason="Verified business justification.",
    )

    assert request.decision == ApprovalDecision.APPROVE


def test_valid_rejection_decision() -> None:
    request = ApprovalDecisionRequest(
        decision=ApprovalDecision.REJECT,
        reason="Requested permission is excessive.",
    )

    assert request.decision == ApprovalDecision.REJECT


def test_invalid_approval_decision() -> None:
    with pytest.raises(ValidationError):
        ApprovalDecisionRequest.model_validate(
            {
                "decision": "provision",
                "reason": "Attempted invalid decision.",
            }
        )


def test_short_approval_reason() -> None:
    with pytest.raises(ValidationError):
        ApprovalDecisionRequest(
            decision=ApprovalDecision.APPROVE,
            reason="Approved",
        )


def test_whitespace_approval_reason() -> None:
    with pytest.raises(ValidationError):
        ApprovalDecisionRequest(
            decision=ApprovalDecision.APPROVE,
            reason=" " * 20,
        )


def test_approval_reason_normalization() -> None:
    request = ApprovalDecisionRequest(
        decision=ApprovalDecision.APPROVE,
        reason="  Verified business requirements.  ",
    )

    assert request.reason == ("Verified business requirements.")


def test_valid_revocation_reason() -> None:
    request = RevokeAccessRequest(reason="Maintenance activity has completed.")

    assert request.reason


def test_invalid_revocation_reason() -> None:
    with pytest.raises(ValidationError):
        RevokeAccessRequest(reason=" " * 20)
