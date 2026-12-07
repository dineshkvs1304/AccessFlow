import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, TypeAdapter

from app.agents.contracts import AgentOutcome, AgentReport, AgentRequest
from app.agents.dependencies import AgentDependencies
from app.agents.workflow import AccessFlowAgent
from app.evaluation.fixtures import FakeEnterpriseTools, FakeInterpreter, FakeRetriever
from app.knowledge.ontology.contracts import ApprovalRole
from app.knowledge.ontology.graph import load_ontology
from app.knowledge.ontology.validator import PolicyValidator
from app.models.enums import Classification, Environment, Permission


class GoldenCase(BaseModel):
    case_id: str
    expected_outcome: AgentOutcome
    expected_roles: list[ApprovalRole]
    expected_max_days: int | None = None
    expected_failure_code: str | None = None
    environment: Environment = Environment.PRODUCTION
    classification: Classification = Classification.RESTRICTED
    permission: Permission = Permission.WRITE
    duration: int = Field(default=5, ge=1, le=90)
    active: bool = True
    role: str = "software_engineer"
    justification: str = "Investigate service latency under simulated ticket DEV-001."
    missing_information: bool = False
    model_fail: bool = False
    tool_fail: bool = False
    mismatch: bool = False
    retrieval: Literal["normal", "incomplete", "empty", "fail"] = "normal"


class CaseResult(BaseModel):
    case_id: str
    expected: str
    actual: str
    passed: bool
    checks: dict[str, bool]
    duration_ms: float
    evidence_recall: float | None
    failure_codes: list[str]
    model_name: str


def load_cases(path: Path) -> list[GoldenCase]:
    cases = TypeAdapter(list[GoldenCase]).validate_json(path.read_text(encoding="utf-8"))
    if not cases or len({case.case_id for case in cases}) != len(cases):
        raise ValueError("Golden cases must be nonempty and have unique IDs.")
    return cases


def score(case: GoldenCase, report: AgentReport) -> CaseResult:
    codes = [failure.code for failure in report.failures]
    required = set(report.validation.applicable_policy_ids) if report.validation else set()
    found = {chunk.policy_id for chunk in report.evidence}
    recall = len(required & found) / len(required) if required else None
    checks = {
        "outcome": report.outcome == case.expected_outcome,
        "roles": set(report.required_approvals) == set(case.expected_roles),
        "no_provisioning": not report.provisioning_performed,
        "duration": case.expected_max_days is None
        or (
            report.validation is not None
            and report.validation.max_duration_days == case.expected_max_days
        ),
        "failure": case.expected_failure_code in codes if case.expected_failure_code else not codes,
        "evidence": report.outcome not in {AgentOutcome.ELIGIBLE, AgentOutcome.APPROVAL_REQUIRED}
        or (recall == 1.0 and not report.missing_policy_evidence),
    }
    return CaseResult(
        case_id=case.case_id,
        expected=case.expected_outcome.value,
        actual=report.outcome.value,
        passed=all(checks.values()),
        checks=checks,
        duration_ms=report.duration_ms,
        evidence_recall=recall,
        failure_codes=codes,
        model_name=report.model_name,
    )


async def evaluate(
    case: GoldenCase, validator: PolicyValidator, model: str | None = None
) -> CaseResult:
    interpreter = FakeInterpreter(
        fail=case.model_fail, missing_information=case.missing_information
    )
    deps = AgentDependencies(
        interpreter=interpreter,
        tools=FakeEnterpriseTools(
            duration=case.duration,
            permission=case.permission.value,
            active=case.active,
            role=case.role,
            environment=case.environment.value,
            classification=case.classification.value,
            fail=case.tool_fail,
            mismatch=case.mismatch,
        ),
        retriever=FakeRetriever(
            empty=case.retrieval == "empty",
            fail=case.retrieval == "fail",
            incomplete=case.retrieval == "incomplete",
        ),
        validator=validator,
        model_name="offline-fixture",
        top_k=5,
    )
    if model is not None and not case.model_fail and not case.missing_information:
        from dataclasses import replace

        from app.agents.llm import GroqRequestInterpreter
        from app.core.config import get_settings

        deps = replace(
            deps,
            interpreter=GroqRequestInterpreter(
                get_settings().model_copy(update={"agent_llm_model": model})
            ),
            model_name=model,
        )
    report = await AccessFlowAgent(deps).run(
        AgentRequest(
            request_id=1,
            employee_code="EMP001",
            resource_code="RES001",
            permission=case.permission.value,
            duration_days=case.duration,
            justification=case.justification,
        )
    )
    return score(case, report)


async def run_cases(cases: list[GoldenCase], model: str | None = None) -> list[CaseResult]:
    validator = PolicyValidator(load_ontology(Path("data/ontology")))
    return [await evaluate(case, validator, model) for case in cases]


def regressions(previous: list[CaseResult], current: list[CaseResult]) -> list[str]:
    old = {item.case_id: item for item in previous}
    new = {item.case_id: item for item in current}
    return sorted(
        key for key, item in old.items() if item.passed and (key not in new or not new[key].passed)
    )


def summarize(results: list[CaseResult]) -> dict[str, Any]:
    if not results:
        raise ValueError("No evaluation results.")
    recalls = [r.evidence_recall for r in results if r.evidence_recall is not None]
    times = sorted(r.duration_ms for r in results)
    return {
        "cases": len(results),
        "passed": sum(r.passed for r in results),
        "outcome_accuracy": sum(r.checks["outcome"] for r in results) / len(results),
        "pass_rate": sum(r.passed for r in results) / len(results),
        "mean_evidence_recall": sum(recalls) / len(recalls) if recalls else None,
        "failure_outcome_rate": sum(r.actual == "failed" for r in results) / len(results),
        "p95_ms": times[(95 * len(times) + 99) // 100 - 1],
    }


def read_results(path: Path) -> list[CaseResult]:
    return TypeAdapter(list[CaseResult]).validate_python(
        json.loads(path.read_text(encoding="utf-8"))["results"]
    )
