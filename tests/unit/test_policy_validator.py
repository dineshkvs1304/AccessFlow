from pathlib import Path

import pytest

from app.knowledge.ontology.contracts import (
    ApprovalRole,
    ValidationDecision,
)
from app.knowledge.ontology.graph import load_ontology
from app.knowledge.ontology.validator import PolicyValidator
from tests.unit.test_ontology import make_context


@pytest.fixture(scope="module")
def validator() -> PolicyValidator:
    return PolicyValidator(load_ontology(Path("data/ontology")))


def test_production_read_is_eligible(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(make_context())

    assert result.decision == ValidationDecision.ELIGIBLE


def test_production_write_duration_limit(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            permission="write",
            duration_days=15,
        )
    )

    assert result.decision == ValidationDecision.DENIED

    assert result.max_duration_days == 7


def test_production_write_boundary(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            permission="write",
            duration_days=7,
        )
    )

    assert result.decision == ValidationDecision.ELIGIBLE


def test_production_admin_one_day(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            permission="admin",
            duration_days=1,
        )
    )

    assert result.decision == ValidationDecision.ELIGIBLE

    assert result.max_duration_days == 1


def test_production_admin_excessive_duration(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            permission="admin",
            duration_days=2,
        )
    )

    assert result.decision == ValidationDecision.DENIED


def test_inactive_employee_is_denied(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(make_context(employee_active=False))

    assert result.decision == ValidationDecision.DENIED

    assert any(violation.code == "INACTIVE_EMPLOYEE" for violation in result.violations)


def test_restricted_data_approvals(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            resource_environment="development",
            resource_classification="restricted",
        )
    )

    assert set(result.required_approvals) == {
        ApprovalRole.RESOURCE_OWNER,
        ApprovalRole.INFORMATION_SECURITY,
    }


def test_confidential_data_approvals(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            resource_environment="development",
            resource_classification="confidential",
        )
    )

    assert result.required_approvals == [ApprovalRole.RESOURCE_OWNER]


def test_internal_development_access(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            resource_environment="development",
            resource_classification="internal",
        )
    )

    assert result.decision == ValidationDecision.ELIGIBLE

    assert result.required_approvals == []


def test_approval_requirements_are_deduplicated(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(make_context(permission="write"))

    assert len(result.required_approvals) == 2


def test_production_admin_combined_approvals(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            permission="admin",
            duration_days=1,
        )
    )

    assert set(result.required_approvals) == {
        ApprovalRole.RESOURCE_OWNER,
        ApprovalRole.INFORMATION_SECURITY,
        ApprovalRole.SECURITY_ADMINISTRATOR,
    }


def test_contractor_requires_manual_review(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(make_context(employee_role="contractor"))

    assert result.decision == ValidationDecision.MANUAL_REVIEW

    assert ApprovalRole.BUSINESS_SPONSOR in result.required_approvals


def test_contractor_admin_requires_review(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            employee_role="contractor",
            permission="admin",
            duration_days=1,
        )
    )

    assert result.decision == ValidationDecision.MANUAL_REVIEW


def test_emergency_without_incident_id(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(make_context(is_emergency=True))

    assert result.decision == ValidationDecision.DENIED

    assert any(violation.code == "MISSING_INCIDENT_ID" for violation in result.violations)


def test_emergency_requires_security_approval(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            is_emergency=True,
            incident_id="INC-001",
        )
    )

    assert result.decision == ValidationDecision.MANUAL_REVIEW

    assert ApprovalRole.SECURITY_ADMINISTRATOR in result.required_approvals


def test_emergency_cannot_override_duration(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            permission="write",
            duration_days=15,
            is_emergency=True,
            incident_id="INC-001",
        )
    )

    assert result.decision == ValidationDecision.DENIED


def test_denial_takes_precedence_over_review(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            employee_role="contractor",
            employee_active=False,
        )
    )

    assert result.decision == ValidationDecision.DENIED


def test_standard_maximum_duration(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(
        make_context(
            resource_environment="development",
            resource_classification="internal",
            duration_days=90,
        )
    )

    assert result.max_duration_days == 90


def test_policy_traceability(
    validator: PolicyValidator,
) -> None:
    result = validator.validate(make_context())

    assert "IAM-001" in result.applicable_policy_ids
    assert "PROD-001" in result.applicable_policy_ids
    assert "DATA-001" in result.applicable_policy_ids
    assert "APR-001" in result.applicable_policy_ids
    assert "TMP-001" in result.applicable_policy_ids
