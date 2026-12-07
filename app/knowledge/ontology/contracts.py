from enum import StrEnum

from pydantic import BaseModel, Field

from app.models.enums import (
    Classification,
    Environment,
    Permission,
)


class ApprovalRole(StrEnum):
    RESOURCE_OWNER = "resource_owner"
    INFORMATION_SECURITY = "information_security"
    SECURITY_ADMINISTRATOR = "security_administrator"
    BUSINESS_SPONSOR = "business_sponsor"


class ValidationDecision(StrEnum):
    ELIGIBLE = "eligible"
    DENIED = "denied"
    MANUAL_REVIEW = "manual_review"


class PolicyRule(BaseModel):
    rule_id: str
    policy_id: str
    description: str
    max_duration_days: int | None = None
    required_approvals: list[ApprovalRole] = Field(default_factory=list)
    requires_manual_review: bool = False


class ValidationContext(BaseModel):
    employee_code: str
    employee_active: bool
    employee_department: str
    employee_role: str

    resource_code: str
    resource_environment: Environment
    resource_classification: Classification
    resource_owner_department: str

    permission: Permission
    duration_days: int = Field(ge=1, le=90)
    justification: str = Field(
        min_length=10,
        max_length=2000,
    )

    is_emergency: bool = False
    incident_id: str | None = None


class PolicyViolation(BaseModel):
    code: str
    policy_id: str
    message: str


class PolicyValidationResult(BaseModel):
    employee_code: str
    resource_code: str
    decision: ValidationDecision
    required_approvals: list[ApprovalRole]
    applicable_policy_ids: list[str]
    matched_rules: list[str]
    max_duration_days: int
    violations: list[PolicyViolation]
    review_reasons: list[str]
