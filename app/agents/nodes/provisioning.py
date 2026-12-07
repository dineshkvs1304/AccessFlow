from app.knowledge.ontology.contracts import (
    ApprovalRole,
    PolicyValidationResult,
    ValidationDecision,
)


class ProvisioningValidationError(ValueError):
    pass


def validate_provisioning_policy(
    result: PolicyValidationResult,
) -> set[str]:
    if result.decision != ValidationDecision.ELIGIBLE:
        raise ProvisioningValidationError("Current policy does not permit provisioning.")

    if result.violations:
        raise ProvisioningValidationError("Current policy violations exist.")

    required_roles = {role.value for role in result.required_approvals}

    required_roles.add(ApprovalRole.RESOURCE_OWNER.value)

    return required_roles


def verify_approval_coverage(
    required_roles: set[str],
    approved_roles: set[str],
) -> None:
    if required_roles != approved_roles:
        raise ProvisioningValidationError("Human approvals do not match current policy.")
