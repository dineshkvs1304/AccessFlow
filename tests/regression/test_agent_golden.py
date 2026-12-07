from pathlib import Path

import pytest

from app.evaluation.agent_eval import GoldenCase, evaluate, load_cases
from app.knowledge.ontology.graph import load_ontology
from app.knowledge.ontology.validator import PolicyValidator

CASES = load_cases(Path("data/golden/agent_cases.json"))


@pytest.fixture(scope="module")
def golden_validator() -> PolicyValidator:
    return PolicyValidator(load_ontology(Path("data/ontology")))


@pytest.mark.asyncio
@pytest.mark.parametrize("case", CASES, ids=[case.case_id for case in CASES])
async def test_golden_case(case: GoldenCase, golden_validator: PolicyValidator) -> None:
    result = await evaluate(case, golden_validator)
    assert result.passed, result.model_dump_json()
