import asyncio
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import ValidationError

from app.tools.contracts import (
    FailureCategory,
    ToolErrorDetail,
    ToolResult,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class AccessFlowMCPClient:
    def __init__(
        self,
        timeout_seconds: float = 45.0,
    ) -> None:
        self.timeout_seconds = timeout_seconds

        self.parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.server"],
            cwd=str(PROJECT_ROOT),
        )

    async def list_tools(self) -> list[str]:
        async with asyncio.timeout(self.timeout_seconds):
            async with stdio_client(self.parameters) as streams:
                read_stream, write_stream = streams

                async with ClientSession(
                    read_stream,
                    write_stream,
                ) as session:
                    await session.initialize()

                    result = await session.list_tools()

                    return sorted(tool.name for tool in result.tools)

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
    ) -> ToolResult:
        try:
            async with asyncio.timeout(self.timeout_seconds):
                async with stdio_client(self.parameters) as streams:
                    read_stream, write_stream = streams

                    async with ClientSession(
                        read_stream,
                        write_stream,
                    ) as session:
                        await session.initialize()

                        result = await session.call_tool(
                            name,
                            arguments=arguments,
                        )

                        if result.isError:
                            return self._failure(
                                name,
                                FailureCategory.VALIDATION,
                                "MCP tool rejected the invocation.",
                            )

                        if result.structuredContent is not None:
                            return ToolResult.model_validate(result.structuredContent)

                        for item in result.content:
                            if item.type == "text":
                                return ToolResult.model_validate_json(item.text)

                        return self._failure(
                            name,
                            FailureCategory.VALIDATION,
                            "MCP returned no structured tool result.",
                        )

        except TimeoutError:
            return self._failure(
                name,
                FailureCategory.TIMEOUT,
                "MCP invocation timed out.",
                retryable=True,
            )

        except ValidationError:
            return self._failure(
                name,
                FailureCategory.VALIDATION,
                "MCP response did not match the tool contract.",
            )

        except Exception:
            return self._failure(
                name,
                FailureCategory.INTERNAL,
                "MCP communication failed.",
            )

    @staticmethod
    def _failure(
        name: str,
        category: FailureCategory,
        message: str,
        retryable: bool = False,
    ) -> ToolResult:
        return ToolResult(
            success=False,
            tool_name=name,
            error=ToolErrorDetail(
                category=category,
                message=message,
                retryable=retryable,
            ),
        )
