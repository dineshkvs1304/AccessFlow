import asyncio

from app.tools.mcp_client import AccessFlowMCPClient


async def main() -> None:
    client = AccessFlowMCPClient()

    print("Discovering enterprise MCP tools...")

    tools = await client.list_tools()

    for tool in tools:
        print(f"  - {tool}")

    calls = [
        (
            "lookup_employee",
            {"employee_code": "EMP001"},
        ),
        (
            "lookup_resource",
            {"resource_code": "RES001"},
        ),
        (
            "lookup_access_request",
            {"request_id": 1},
        ),
        (
            "lookup_employee",
            {"employee_code": "EMP999"},
        ),
    ]

    for name, arguments in calls:
        print(f"\nInvoking {name}")

        result = await client.call_tool(
            name,
            arguments,
        )

        print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
