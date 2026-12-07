from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.models.enums import AccountRole


def is_security_admin(employee: Employee) -> bool:
    return employee.is_active and employee.account_role == AccountRole.SECURITY_ADMIN.value


def can_view_employee(
    actor: Employee,
    target: Employee,
) -> bool:
    if not actor.is_active:
        return False

    if actor.id == target.id:
        return True

    if is_security_admin(actor):
        return True

    return actor.account_role == AccountRole.MANAGER.value and actor.department == target.department


def can_view_request(
    actor: Employee,
    request: AccessRequest,
    requester: Employee,
) -> bool:
    if request.employee_id != requester.id:
        return False

    return can_view_employee(actor, requester)


def can_submit_request(
    actor: Employee,
    employee_id: int,
) -> bool:
    return actor.is_active and actor.id == employee_id
