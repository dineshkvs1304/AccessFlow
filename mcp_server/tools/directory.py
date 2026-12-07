from typing import Annotated

from pydantic import Field

from app.tools.contracts import ToolResult
from app.tools.enterprise_client import EnterpriseClient

EmployeeCode = Annotated[
    str,
    Field(
        min_length=4,
        max_length=30,
        pattern=r"^EMP[0-9]+$",
        description="Unique enterprise employee code.",
    ),
]


def lookup_employee(
    employee_code: EmployeeCode,
) -> ToolResult:
    """Retrieve an employee's department, role and active status."""

    client = EnterpriseClient()

    try:
        return client.lookup_employee(employee_code)

    finally:
        client.close()
