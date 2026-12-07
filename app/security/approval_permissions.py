from app.knowledge.ontology.contracts import ApprovalRole
from app.models.employee import Employee
from app.models.enums import AccountRole
from app.models.resource import Resource


def can_approve_role(
    actor: Employee,
    requester: Employee,
    resource: Resource,
    required_role: ApprovalRole,
) -> bool:
    if not actor.is_active:
        return False

    if actor.id == requester.id:
        return False

    if required_role == ApprovalRole.RESOURCE_OWNER:
        return (
            actor.account_role == AccountRole.MANAGER.value
            and actor.department == resource.owner_department
        )

    if required_role in {
        ApprovalRole.INFORMATION_SECURITY,
        ApprovalRole.SECURITY_ADMINISTRATOR,
    }:
        return actor.account_role == AccountRole.SECURITY_ADMIN.value

    if required_role == ApprovalRole.BUSINESS_SPONSOR:
        # A verified sponsorship relationship is required.
        # The current enterprise dataset does not contain one.
        return False

    return False


def has_separation_of_duties(
    actor: Employee,
    requester: Employee,
    previous_approver_ids: set[int],
) -> bool:
    if not actor.is_active:
        return False

    if actor.id == requester.id:
        return False

    if actor.id in previous_approver_ids:
        return False

    return True
