from typing import Any

from app.agents.contracts import AgentRequest, RequestInterpretation
from app.knowledge.rag.contracts import RetrievedChunk
from app.tools.contracts import FailureCategory, ToolErrorDetail, ToolResult


class FakeInterpreter:
    def __init__(
        self,
        fail: bool = False,
        missing_information: bool = False,
    ) -> None:
        self.fail = fail
        self.missing_information = missing_information

    async def interpret(
        self,
        request: AgentRequest,
    ) -> RequestInterpretation:
        if self.fail:
            raise RuntimeError("Simulated model failure.")

        return RequestInterpretation(
            business_purpose="Production maintenance",
            search_query="Production access policy",
            missing_information=(["Maintenance ticket"] if self.missing_information else []),
        )


class FakeEnterpriseTools:
    def __init__(
        self,
        *,
        duration: int = 5,
        permission: str = "write",
        active: bool = True,
        role: str = "software_engineer",
        environment: str = "production",
        classification: str = "restricted",
        fail: bool = False,
        mismatch: bool = False,
    ) -> None:
        self.duration = duration
        self.permission = permission
        self.active = active
        self.role = role
        self.environment = environment
        self.classification = classification
        self.fail = fail
        self.mismatch = mismatch

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
    ) -> ToolResult:
        if self.fail:
            return ToolResult(
                success=False,
                tool_name=name,
                error=ToolErrorDetail(
                    category=FailureCategory.TIMEOUT,
                    message="Simulated timeout.",
                    retryable=True,
                ),
                attempts=3,
            )

        records: dict[str, dict[str, Any]] = {
            "lookup_employee": {
                "employee_code": ("EMP999" if self.mismatch else "EMP001"),
                "department": "platform_engineering",
                "role": self.role,
                "account_role": "employee",
                "is_active": self.active,
            },
            "lookup_resource": {
                "resource_code": "RES001",
                "name": "Production PostgreSQL",
                "environment": self.environment,
                "classification": self.classification,
                "owner_department": "platform_engineering",
            },
            "lookup_access_request": {
                "id": 1,
                "employee_code": "EMP001",
                "resource_code": "RES001",
                "permission": self.permission,
                "duration_days": self.duration,
                "status": "submitted",
            },
        }

        return ToolResult(
            success=True,
            tool_name=name,
            data=records[name],
        )


class FakeRetriever:
    def __init__(
        self,
        *,
        empty: bool = False,
        fail: bool = False,
        incomplete: bool = False,
    ) -> None:
        self.empty = empty
        self.fail = fail
        self.incomplete = incomplete

    async def search(
        self,
        query: str,
        top_k: int,
    ) -> list[RetrievedChunk]:
        if self.fail:
            raise RuntimeError("Simulated retrieval failure.")

        if self.empty:
            return []

        policy_ids = [
            "IAM-001",
            "APR-001",
            "TMP-001",
            "PROD-001",
            "DATA-001",
        ]

        if self.incomplete:
            policy_ids = ["PROD-001"]

        return [
            RetrievedChunk(
                chunk_id=f"chunk-{policy_id}",
                policy_id=policy_id,
                title="Test policy",
                version="1.0",
                source=f"{policy_id}.md",
                section="Access requirements",
                content="Synthetic policy evidence.",
                distance=0.1,
            )
            for policy_id in policy_ids[:top_k]
        ]
