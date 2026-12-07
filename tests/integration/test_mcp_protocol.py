import os

import pytest

from app.tools.contracts import FailureCategory
from app.tools.mcp_client import AccessFlowMCPClient


@pytest.mark.asyncio
async def test_mcp_tool_discovery() -> None:
    client = AccessFlowMCPClient()

    tools = await client.list_tools()

    assert tools == [
        "lookup_access_request",
        "lookup_employee",
        "lookup_resource",
    ]


@pytest.mark.asyncio
async def test_mcp_rejects_invalid_input() -> None:
    client = AccessFlowMCPClient()

    result = await client.call_tool(
        "lookup_employee",
        {"employee_code": "INVALID"},
    )

    assert not result.success
    assert result.error is not None
    assert result.error.category == FailureCategory.VALIDATION


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_MCP_TESTS") != "1",
    reason="Requires running enterprise API and seeded database.",
)
@pytest.mark.asyncio
async def test_live_employee_lookup() -> None:
    client = AccessFlowMCPClient()

    result = await client.call_tool(
        "lookup_employee",
        {"employee_code": "EMP001"},
    )

    assert result.success
    assert result.data is not None
    assert result.data["employee_code"] == "EMP001"


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_MCP_TESTS") != "1",
    reason="Requires running enterprise API and seeded database.",
)
@pytest.mark.asyncio
async def test_live_resource_lookup() -> None:
    client = AccessFlowMCPClient()

    result = await client.call_tool(
        "lookup_resource",
        {"resource_code": "RES001"},
    )

    assert result.success
    assert result.data is not None
    assert result.data["environment"] == "production"


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_MCP_TESTS") != "1",
    reason="Requires running enterprise API and seeded database.",
)
@pytest.mark.asyncio
async def test_live_missing_employee() -> None:
    client = AccessFlowMCPClient()

    result = await client.call_tool(
        "lookup_employee",
        {"employee_code": "EMP999"},
    )

    assert not result.success
    assert result.error is not None
    assert result.error.category == FailureCategory.NOT_FOUND
    assert result.attempts == 1
