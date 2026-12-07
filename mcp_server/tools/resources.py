from typing import Annotated

from pydantic import Field

from app.tools.contracts import ToolResult
from app.tools.enterprise_client import EnterpriseClient

ResourceCode = Annotated[
    str,
    Field(
        min_length=4,
        max_length=50,
        pattern=r"^RES[0-9]+$",
        description="Unique enterprise resource code.",
    ),
]


def lookup_resource(
    resource_code: ResourceCode,
) -> ToolResult:
    """Retrieve resource classification, environment and ownership."""

    client = EnterpriseClient()

    try:
        return client.lookup_resource(resource_code)

    finally:
        client.close()
