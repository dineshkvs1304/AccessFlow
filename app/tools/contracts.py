from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class FailureCategory(StrEnum):
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    NOT_FOUND = "not_found"
    TIMEOUT = "timeout"
    CONNECTION = "connection"
    RATE_LIMIT = "rate_limit"
    UPSTREAM = "upstream"
    VALIDATION = "validation"
    INTERNAL = "internal"


class ToolErrorDetail(BaseModel):
    category: FailureCategory
    message: str
    retryable: bool = False


class ToolResult(BaseModel):
    success: bool
    tool_name: str

    data: dict[str, Any] | None = None
    error: ToolErrorDetail | None = None

    attempts: int = Field(default=1, ge=1)
    duration_ms: float = Field(default=0, ge=0)


class EmployeeRecord(BaseModel):
    employee_code: str
    department: str
    role: str
    account_role: str
    is_active: bool


class ResourceRecord(BaseModel):
    resource_code: str
    name: str
    environment: str
    classification: str
    owner_department: str


class RequestRecord(BaseModel):
    id: int
    employee_code: str
    resource_code: str
    permission: str
    duration_days: int
    status: str
