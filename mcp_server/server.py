import logging
import sys

from mcp.server.fastmcp import FastMCP

from mcp_server.tools.directory import lookup_employee
from mcp_server.tools.requests import lookup_access_request
from mcp_server.tools.resources import lookup_resource

server = FastMCP(
    "AccessFlow Enterprise Tools",
    instructions=(
        "Read-only enterprise tools for employee identity, "
        "resource metadata and access request context."
    ),
)

server.tool()(lookup_employee)
server.tool()(lookup_resource)
server.tool()(lookup_access_request)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
