import pytest

from app.knowledge.ontology.contracts import ApprovalRole
from app.models.employee import Employee
from app.models.resource import Resource
from app.security.approval_permissions import (
    can_approve_role,
    has_separation_of_duties,
)


def make_employee(
    employee_id: int = 1,
    account_role: str = "employee",
    department: str = "platform_engineering",
    active: bool = True,
) -> Employee:
    return Employee(
        id=employee_id,
        employee_code=f"EMP{employee_id:03}",
        name=f"Employee {employee_id}",
        email=f"employee{employee_id}@example.com",
        department=department,
        role="software_engineer",
        account_role=account_role,
        is_active=active,
    )


@pytest.fixture
def requester() -> Employee:
    return make_employee()


@pytest.fixture
def resource() -> Resource:
    return Resource(
        id=1,
        resource_code="RES001",
        name="Production PostgreSQL",
        environment="production",
        classification="restricted",
        owner_department="platform_engineering",
    )


def test_resource_owner_allowed(
    requester: Employee,
    resource: Resource,
) -> None:
    manager = make_employee(
        employee_id=4,
        account_role="manager",
    )

    assert can_approve_role(
        manager,
        requester,
        resource,
        ApprovalRole.RESOURCE_OWNER,
    )


def test_other_department_manager_denied(
    requester: Employee,
    resource: Resource,
) -> None:
    manager = make_employee(
        employee_id=4,
        account_role="manager",
        department="finance",
    )

    assert not can_approve_role(
        manager,
        requester,
        resource,
        ApprovalRole.RESOURCE_OWNER,
    )


def test_regular_employee_denied(
    requester: Employee,
    resource: Resource,
) -> None:
    actor = make_employee(employee_id=3)

    assert not can_approve_role(
        actor,
        requester,
        resource,
        ApprovalRole.RESOURCE_OWNER,
    )


@pytest.mark.parametrize(
    "role",
    [
        ApprovalRole.INFORMATION_SECURITY,
        ApprovalRole.SECURITY_ADMINISTRATOR,
    ],
)
def test_security_administrator_allowed(
    requester: Employee,
    resource: Resource,
    role: ApprovalRole,
) -> None:
    actor = make_employee(
        employee_id=2,
        account_role="security_admin",
        department="security",
    )

    assert can_approve_role(
        actor,
        requester,
        resource,
        role,
    )


def test_manager_cannot_approve_security(
    requester: Employee,
    resource: Resource,
) -> None:
    manager = make_employee(
        employee_id=4,
        account_role="manager",
    )

    assert not can_approve_role(
        manager,
        requester,
        resource,
        ApprovalRole.INFORMATION_SECURITY,
    )


def test_security_admin_not_resource_owner(
    requester: Employee,
    resource: Resource,
) -> None:
    actor = make_employee(
        employee_id=2,
        account_role="security_admin",
    )

    assert not can_approve_role(
        actor,
        requester,
        resource,
        ApprovalRole.RESOURCE_OWNER,
    )


def test_inactive_approver_denied(
    requester: Employee,
    resource: Resource,
) -> None:
    manager = make_employee(
        employee_id=4,
        account_role="manager",
        active=False,
    )

    assert not can_approve_role(
        manager,
        requester,
        resource,
        ApprovalRole.RESOURCE_OWNER,
    )


def test_self_approval_denied(
    resource: Resource,
) -> None:
    manager = make_employee(
        employee_id=4,
        account_role="manager",
    )

    assert not can_approve_role(
        manager,
        manager,
        resource,
        ApprovalRole.RESOURCE_OWNER,
    )


def test_unverified_sponsor_denied(
    requester: Employee,
    resource: Resource,
) -> None:
    manager = make_employee(
        employee_id=4,
        account_role="manager",
    )

    assert not can_approve_role(
        manager,
        requester,
        resource,
        ApprovalRole.BUSINESS_SPONSOR,
    )


def test_distinct_approver_allowed(
    requester: Employee,
) -> None:
    actor = make_employee(employee_id=6)

    assert has_separation_of_duties(
        actor,
        requester,
        {2, 4},
    )


def test_repeated_approver_denied(
    requester: Employee,
) -> None:
    actor = make_employee(employee_id=2)

    assert not has_separation_of_duties(
        actor,
        requester,
        {2, 4},
    )


def test_requester_separation_violation(
    requester: Employee,
) -> None:
    assert not has_separation_of_duties(
        requester,
        requester,
        set(),
    )


def test_inactive_actor_separation_violation(
    requester: Employee,
) -> None:
    actor = make_employee(
        employee_id=6,
        active=False,
    )

    assert not has_separation_of_duties(
        actor,
        requester,
        set(),
    )
