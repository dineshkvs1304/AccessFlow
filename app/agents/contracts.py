from enum import StrEnum

from pydantic import BaseModel, Field

from app.knowledge.ontology.contracts import (
    ApprovalRole,
    PolicyValidationResult,
)
from app.knowledge.rag.contracts import RetrievedChunk


class AgentOutcome(StrEnum):
    ELIGIBLE = "eligible"
    DENIED = "denied"
    APPROVAL_REQUIRED = "approval_required"
    MANUAL_REVIEW = "manual_review"
    FAILED = "failed"


class FailureSource(StrEnum):
    AGENT = "agent"
    TOOL = "tool"
    DATA = "data"


class AgentFailure(BaseModel):
    node: str
    source: FailureSource
    code: str
    message: str
    retryable: bool = False


class RequestInterpretation(BaseModel):
    business_purpose: str = Field(
        min_length=1,
        max_length=500,
    )

    search_query: str = Field(
        min_length=1,
        max_length=500,
    )

    missing_information: list[str] = Field(
        default_factory=list,
        max_length=10,
    )


class AgentRequest(BaseModel):
    request_id: int = Field(gt=0)
    employee_code: str
    resource_code: str
    permission: str
    duration_days: int = Field(ge=1, le=90)
    justification: str


class AgentReport(BaseModel):
    run_id: str
    request_id: int
    outcome: AgentOutcome

    interpretation: RequestInterpretation | None = None

    validation: PolicyValidationResult | None = None

    required_approvals: list[ApprovalRole] = Field(default_factory=list)

    evidence: list[RetrievedChunk] = Field(default_factory=list)

    missing_policy_evidence: list[str] = Field(default_factory=list)

    failures: list[AgentFailure] = Field(default_factory=list)

    completed_nodes: list[str] = Field(default_factory=list)

    model_name: str

    summary: str

    duration_ms: float = Field(ge=0)

    provisioning_performed: bool = False
