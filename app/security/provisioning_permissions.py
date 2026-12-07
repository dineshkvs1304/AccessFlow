from app.models.employee import Employee
from app.models.enums import AccountRole


def can_provision_access(
    actor: Employee,
) -> bool:
    return actor.is_active and actor.account_role == AccountRole.SECURITY_ADMIN.value
