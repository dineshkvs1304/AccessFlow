import pytest

from app.agents.contracts import AgentOutcome, AgentReport
from app.knowledge.ontology.contracts import (
    ApprovalRole,
    PolicyValidationResult,
    ValidationDecision,
)
from app.services.approval_service import (
    ApprovalContextError,
    required_human_roles,
)


def make_report(
    outcome: AgentOutcome = AgentOutcome.APPROVAL_REQUIRED,
    roles: list[ApprovalRole] | None = None,
    include_validation: bool = True,
) -> AgentReport:
    required_roles = roles or []

    validation = PolicyValidationResult(
        employee_code="EMP001",
        resource_code="RES001",
        decision=ValidationDecision.ELIGIBLE,
        required_approvals=required_roles,
        applicable_policy_ids=[
            "IAM-001",
            "APR-001",
            "PROD-001",
        ],
        matched_rules=["ProductionReadRule"],
        max_duration_days=90,
        violations=[],
        review_reasons=[],
    )

    return AgentReport(
        run_id="test-agent-run",
        request_id=1,
        outcome=outcome,
        interpretation=None,
        validation=(validation if include_validation else None),
        required_approvals=required_roles,
        evidence=[],
        missing_policy_evidence=[],
        failures=[],
        completed_nodes=[],
        model_name="test-model",
        summary="Synthetic approval test.",
        duration_ms=1.0,
        provisioning_performed=False,
    )


def test_eligible_requires_human_owner() -> None:
    report = make_report(
        outcome=AgentOutcome.ELIGIBLE,
    )

    assert required_human_roles(report) == [ApprovalRole.RESOURCE_OWNER]


def test_owner_not_duplicated() -> None:
    report = make_report(
        roles=[ApprovalRole.RESOURCE_OWNER],
    )

    assert required_human_roles(report) == [ApprovalRole.RESOURCE_OWNER]


def test_security_role_preserved() -> None:
    report = make_report(
        roles=[ApprovalRole.INFORMATION_SECURITY],
    )

    assert set(required_human_roles(report)) == {
        ApprovalRole.RESOURCE_OWNER,
        ApprovalRole.INFORMATION_SECURITY,
    }


def test_all_required_roles_preserved() -> None:
    report = make_report(
        roles=[
            ApprovalRole.RESOURCE_OWNER,
            ApprovalRole.INFORMATION_SECURITY,
            ApprovalRole.SECURITY_ADMINISTRATOR,
        ],
    )

    assert len(required_human_roles(report)) == 3


@pytest.mark.parametrize(
    "outcome",
    [
        AgentOutcome.DENIED,
        AgentOutcome.FAILED,
        AgentOutcome.MANUAL_REVIEW,
    ],
)
def test_blocked_outcome_creates_no_tasks(
    outcome: AgentOutcome,
) -> None:
    report = make_report(outcome=outcome)

    assert required_human_roles(report) == []


def test_missing_validation_rejected() -> None:
    report = make_report(
        include_validation=False,
    )

    with pytest.raises(ApprovalContextError):
        required_human_roles(report)


def test_validation_roles_not_omitted() -> None:
    report = make_report(
        roles=[ApprovalRole.INFORMATION_SECURITY],
    )

    report.required_approvals = []

    assert set(required_human_roles(report)) == {
        ApprovalRole.RESOURCE_OWNER,
        ApprovalRole.INFORMATION_SECURITY,
    }


def test_role_order_is_deterministic() -> None:
    report = make_report(
        roles=[
            ApprovalRole.SECURITY_ADMINISTRATOR,
            ApprovalRole.INFORMATION_SECURITY,
        ],
    )

    roles = required_human_roles(report)

    assert roles == sorted(
        roles,
        key=lambda role: role.value,
    )


def test_denied_validation_cannot_create_approvals() -> None:
    report = make_report()

    assert report.validation is not None

    report.validation.decision = ValidationDecision.DENIED

    with pytest.raises(ApprovalContextError):
        required_human_roles(report)


def test_manual_validation_cannot_create_approvals() -> None:
    report = make_report()

    assert report.validation is not None

    report.validation.decision = ValidationDecision.MANUAL_REVIEW

    with pytest.raises(ApprovalContextError):
        required_human_roles(report)


def test_missing_evidence_blocks_approval_creation() -> None:
    report = make_report()

    report.missing_policy_evidence = ["PROD-001"]

    with pytest.raises(ApprovalContextError):
        required_human_roles(report)


def test_provisioning_claim_blocks_approval_creation() -> None:
    report = make_report()

    report.provisioning_performed = True

    with pytest.raises(ApprovalContextError):
        required_human_roles(report)
