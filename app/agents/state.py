from typing import TypedDict

from app.agents.contracts import (
    AgentFailure,
    AgentOutcome,
    AgentRequest,
    RequestInterpretation,
)
from app.knowledge.ontology.contracts import (
    PolicyValidationResult,
)
from app.knowledge.rag.contracts import RetrievedChunk
from app.tools.contracts import (
    EmployeeRecord,
    RequestRecord,
    ResourceRecord,
)


class AgentState(TypedDict, total=False):
    run_id: str

    request: AgentRequest

    interpretation: RequestInterpretation

    employee: EmployeeRecord

    resource: ResourceRecord

    enterprise_request: RequestRecord

    evidence: list[RetrievedChunk]

    validation: PolicyValidationResult

    outcome: AgentOutcome

    missing_policy_evidence: list[str]

    failures: list[AgentFailure]

    completed_nodes: list[str]

    summary: str
