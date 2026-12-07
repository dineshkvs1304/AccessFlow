from typing import Annotated

from pydantic import Field

from app.tools.contracts import ToolResult
from app.tools.enterprise_client import EnterpriseClient

RequestId = Annotated[
    int,
    Field(
        gt=0,
        description="Database identifier of an access request.",
    ),
]


def lookup_access_request(
    request_id: RequestId,
) -> ToolResult:
    """Retrieve the current status and details of an access request."""

    client = EnterpriseClient()

    try:
        return client.lookup_access_request(request_id)

    finally:
        client.close()
