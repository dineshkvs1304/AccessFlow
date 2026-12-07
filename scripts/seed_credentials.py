import argparse
from getpass import getpass

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.employee import Employee
from app.models.enums import AccountRole
from app.security.passwords import hash_password

ACCOUNT_ROLES = {
    "EMP001": AccountRole.EMPLOYEE,
    "EMP002": AccountRole.SECURITY_ADMIN,
    "EMP003": AccountRole.EMPLOYEE,
    "EMP004": AccountRole.MANAGER,
    "EMP005": AccountRole.EMPLOYEE,
    "EMP006": AccountRole.SECURITY_ADMIN,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Configure local demonstration accounts.")

    parser.add_argument(
        "--reset-passwords",
        action="store_true",
        help="Replace existing demonstration password hashes.",
    )

    args = parser.parse_args()

    password = getpass("Enter local demo password: ")
    confirmation = getpass("Confirm local demo password: ")

    if password != confirmation:
        raise ValueError("Passwords do not match.")

    if len(password) < 12:
        raise ValueError("Demo password must contain at least 12 characters.")

    updated = 0
    passwords_updated = 0

    with SessionLocal.begin() as session:
        for employee_code, account_role in ACCOUNT_ROLES.items():
            employee = session.scalar(
                select(Employee).where(Employee.employee_code == employee_code)
            )

            if employee is None:
                raise RuntimeError(f"Missing seed employee: {employee_code}")

            employee.account_role = account_role.value

            if employee.password_hash is None or args.reset_passwords:
                employee.password_hash = hash_password(password)
                passwords_updated += 1

            updated += 1

    print(f"Employee accounts configured: {updated}")
    print(f"Password hashes updated: {passwords_updated}")
    print("Credential configuration completed successfully.")


if __name__ == "__main__":
    main()
