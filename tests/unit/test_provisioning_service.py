from pathlib import Path

import pytest

from app.agents.nodes.provisioning import (
    ProvisioningValidationError,
    validate_provisioning_policy,
    verify_approval_coverage,
)
from app.knowledge.ontology.contracts import (
    ApprovalRole,
    ValidationDecision,
)
from app.knowledge.ontology.fingerprint import (
    PolicyFingerprintError,
    fingerprint_directory,
)
from app.security.provisioning_permissions import (
    can_provision_access,
)
from tests.unit.test_approval_permissions import (
    make_employee,
)
from tests.unit.test_approval_service import make_report


def test_security_admin_can_provision() -> None:
    actor = make_employee(account_role="security_admin")

    assert can_provision_access(actor)


@pytest.mark.parametrize(
    "role",
    ["employee", "manager"],
)
def test_other_roles_cannot_provision(
    role: str,
) -> None:
    actor = make_employee(account_role=role)

    assert not can_provision_access(actor)


def test_inactive_admin_cannot_provision() -> None:
    actor = make_employee(
        account_role="security_admin",
        active=False,
    )

    assert not can_provision_access(actor)


def test_resource_owner_is_mandatory() -> None:
    report = make_report()

    assert report.validation is not None

    roles = validate_provisioning_policy(report.validation)

    assert "resource_owner" in roles


def test_security_approval_is_preserved() -> None:
    report = make_report()

    assert report.validation is not None

    report.validation.required_approvals = [ApprovalRole.INFORMATION_SECURITY]

    assert validate_provisioning_policy(report.validation) == {
        "resource_owner",
        "information_security",
    }


@pytest.mark.parametrize(
    "decision",
    [
        ValidationDecision.DENIED,
        ValidationDecision.MANUAL_REVIEW,
    ],
)
def test_ineligible_policy_blocks_provisioning(
    decision: ValidationDecision,
) -> None:
    report = make_report()

    assert report.validation is not None

    report.validation.decision = decision

    with pytest.raises(ProvisioningValidationError):
        validate_provisioning_policy(report.validation)


def test_complete_approval_coverage() -> None:
    verify_approval_coverage(
        {"resource_owner"},
        {"resource_owner"},
    )


def test_missing_approval_blocks_provisioning() -> None:
    with pytest.raises(ProvisioningValidationError):
        verify_approval_coverage(
            {
                "resource_owner",
                "information_security",
            },
            {"resource_owner"},
        )


def test_unexpected_approval_roles_rejected() -> None:
    with pytest.raises(ProvisioningValidationError):
        verify_approval_coverage(
            {"resource_owner"},
            {
                "resource_owner",
                "security_administrator",
            },
        )


def test_policy_fingerprint_is_deterministic(
    tmp_path: Path,
) -> None:
    path = tmp_path / "policy.md"

    path.write_text(
        "Policy version one",
        encoding="utf-8",
    )

    assert fingerprint_directory(
        tmp_path,
        ".md",
    ) == fingerprint_directory(
        tmp_path,
        ".md",
    )


def test_policy_change_changes_fingerprint(
    tmp_path: Path,
) -> None:
    path = tmp_path / "policy.md"

    path.write_text(
        "Policy version one",
        encoding="utf-8",
    )

    original = fingerprint_directory(
        tmp_path,
        ".md",
    )

    path.write_text(
        "Policy version two",
        encoding="utf-8",
    )

    updated = fingerprint_directory(
        tmp_path,
        ".md",
    )

    assert original != updated


def test_missing_policy_directory_rejected(
    tmp_path: Path,
) -> None:
    with pytest.raises(PolicyFingerprintError):
        fingerprint_directory(
            tmp_path / "missing",
            ".md",
        )


def test_empty_policy_directory_rejected(
    tmp_path: Path,
) -> None:
    with pytest.raises(PolicyFingerprintError):
        fingerprint_directory(
            tmp_path,
            ".md",
        )
