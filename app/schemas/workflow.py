from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.models.enums import (
    AgentRunStatus,
    ApprovalDecision,
    ApprovalStatus,
    GrantStatus,
    Permission,
)


class WorkflowStartRequest(BaseModel):
    request_id: int = Field(gt=0)


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalDecision

    reason: str = Field(
        min_length=10,
        max_length=2000,
    )

    @field_validator("reason")
    @classmethod
    def validate_reason(
        cls,
        value: str,
    ) -> str:
        value = value.strip()

        if len(value) < 10:
            raise ValueError("A meaningful decision reason is required.")

        return value


class ApprovalTaskResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int

    run_id: str

    required_role: str

    status: ApprovalStatus

    decided_by: int | None

    decision_reason: str | None

    decided_at: datetime | None

    created_at: datetime


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: str

    request_id: int

    initiated_by: int

    status: AgentRunStatus

    model_name: str | None

    report: dict[str, Any] | None

    failure_reason: str | None

    approval_deadline: datetime | None

    created_at: datetime

    updated_at: datetime

    completed_at: datetime | None


class AccessGrantResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int

    run_id: str

    request_id: int

    employee_id: int

    resource_id: int

    permission: Permission

    status: GrantStatus

    provisioning_mode: str

    granted_at: datetime

    expires_at: datetime

    ended_at: datetime | None

    termination_reason: str | None


class RevokeAccessRequest(BaseModel):
    reason: str = Field(
        min_length=10,
        max_length=2000,
    )

    @field_validator("reason")
    @classmethod
    def validate_reason(
        cls,
        value: str,
    ) -> str:
        value = value.strip()

        if len(value) < 10:
            raise ValueError("A meaningful revocation reason is required.")

        return value
