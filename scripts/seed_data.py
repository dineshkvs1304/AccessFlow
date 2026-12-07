from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.employee import Employee
from app.models.resource import Resource

EMPLOYEES = [
    {
        "employee_code": "EMP001",
        "name": "Arjun Rao",
        "email": "arjun@example.com",
        "department": "platform_engineering",
        "role": "software_engineer",
        "is_active": True,
    },
    {
        "employee_code": "EMP002",
        "name": "Meera Sharma",
        "email": "meera@example.com",
        "department": "security",
        "role": "security_engineer",
        "is_active": True,
    },
    {
        "employee_code": "EMP003",
        "name": "Rahul Verma",
        "email": "rahul@example.com",
        "department": "finance",
        "role": "financial_analyst",
        "is_active": True,
    },
    {
        "employee_code": "EMP004",
        "name": "Ananya Iyer",
        "email": "ananya@example.com",
        "department": "platform_engineering",
        "role": "engineering_manager",
        "is_active": True,
    },
    {
        "employee_code": "EMP005",
        "name": "Vikram Singh",
        "email": "vikram@example.com",
        "department": "platform_engineering",
        "role": "contractor",
        "is_active": False,
    },
    {
        "employee_code": "EMP006",
        "name": "Neha Kapoor",
        "email": "neha@example.com",
        "department": "security",
        "role": "senior_security_engineer",
        "is_active": True,
    },
]

RESOURCES = [
    {
        "resource_code": "RES001",
        "name": "Production PostgreSQL",
        "environment": "production",
        "classification": "restricted",
        "owner_department": "platform_engineering",
    },
    {
        "resource_code": "RES002",
        "name": "Development API Gateway",
        "environment": "development",
        "classification": "internal",
        "owner_department": "platform_engineering",
    },
    {
        "resource_code": "RES003",
        "name": "Financial Reporting Warehouse",
        "environment": "production",
        "classification": "confidential",
        "owner_department": "finance",
    },
    {
        "resource_code": "RES004",
        "name": "Security Event Platform",
        "environment": "production",
        "classification": "restricted",
        "owner_department": "security",
    },
    {
        "resource_code": "RES005",
        "name": "Staging Kubernetes Cluster",
        "environment": "staging",
        "classification": "internal",
        "owner_department": "platform_engineering",
    },
]


def main() -> None:
    employee_count = 0
    resource_count = 0

    with SessionLocal.begin() as session:
        for record in EMPLOYEES:
            existing = session.scalar(
                select(Employee).where(Employee.employee_code == record["employee_code"])
            )

            if existing is None:
                session.add(Employee(**record))
                employee_count += 1

        for record in RESOURCES:
            existing = session.scalar(
                select(Resource).where(Resource.resource_code == record["resource_code"])
            )

            if existing is None:
                session.add(Resource(**record))
                resource_count += 1

    print(f"Employees inserted: {employee_count}")
    print(f"Resources inserted: {resource_count}")
    print("Database seeding complete.")


if __name__ == "__main__":
    main()
