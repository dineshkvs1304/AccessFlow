from app.models.access_request import AccessRequest
from app.models.employee import Employee
from app.security.permissions import (
    can_submit_request,
    can_view_employee,
    can_view_request,
)


def make_employee(
    employee_id: int,
    account_role: str = "employee",
    department: str = "engineering",
    active: bool = True,
) -> Employee:
    return Employee(
        id=employee_id,
        account_role=account_role,
        department=department,
        is_active=active,
    )


def test_employee_can_view_own_identity() -> None:
    employee = make_employee(1)

    assert can_view_employee(employee, employee)


def test_employee_cannot_view_another_employee() -> None:
    assert not can_view_employee(
        make_employee(1),
        make_employee(2),
    )


def test_manager_can_view_department_employee() -> None:
    manager = make_employee(1, "manager")
    employee = make_employee(2)

    assert can_view_employee(manager, employee)


def test_manager_cannot_view_other_department() -> None:
    manager = make_employee(1, "manager")
    employee = make_employee(2, department="finance")

    assert not can_view_employee(manager, employee)


def test_security_admin_can_view_all_employees() -> None:
    admin = make_employee(1, "security_admin")
    employee = make_employee(2, department="finance")

    assert can_view_employee(admin, employee)


def test_inactive_admin_has_no_permissions() -> None:
    admin = make_employee(1, "security_admin", active=False)

    assert not can_view_employee(admin, make_employee(2))


def test_employee_can_submit_own_request() -> None:
    assert can_submit_request(make_employee(1), 1)


def test_employee_cannot_impersonate_requester() -> None:
    assert not can_submit_request(make_employee(1), 2)


def test_inactive_employee_cannot_submit_request() -> None:
    assert not can_submit_request(make_employee(1, active=False), 1)


def test_employee_can_view_own_request() -> None:
    employee = make_employee(1)
    request = AccessRequest(employee_id=1)

    assert can_view_request(employee, request, employee)


def test_mismatched_requester_is_rejected() -> None:
    employee = make_employee(1)
    request = AccessRequest(employee_id=2)

    assert not can_view_request(employee, request, employee)
