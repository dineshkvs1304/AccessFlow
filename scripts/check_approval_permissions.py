from sqlalchemy import select

from app.db.session import SessionLocal
from app.knowledge.ontology.contracts import ApprovalRole
from app.models.employee import Employee
from app.models.resource import Resource
from app.security.approval_permissions import can_approve_role


def main() -> None:
    with SessionLocal() as session:
        employees = session.scalars(select(Employee).order_by(Employee.employee_code)).all()

        requester = session.scalar(select(Employee).where(Employee.employee_code == "EMP001"))

        resource = session.scalar(select(Resource).where(Resource.resource_code == "RES001"))

        if requester is None or resource is None:
            raise RuntimeError("Required enterprise seed records are missing.")

        print(f"Requester: {requester.employee_code}")
        print(f"Resource: {resource.resource_code}")
        print()

        for role in ApprovalRole:
            print(f"Approval role: {role.value}")

            authorized = [
                employee.employee_code
                for employee in employees
                if can_approve_role(
                    employee,
                    requester,
                    resource,
                    role,
                )
            ]

            print(f"Authorized approvers: {', '.join(authorized) or 'None'}")
            print()


if __name__ == "__main__":
    main()
