import pytest

from app.knowledge.rag.contracts import RetrievalCase
from app.knowledge.rag.evaluation import (
    evaluate_case,
    percentile_95,
)


@pytest.fixture
def case() -> RetrievalCase:
    return RetrievalCase(
        case_id="RET-TEST",
        query="Production access approval",
        relevant_policy_ids=[
            "PROD-001",
            "DATA-001",
        ],
    )


def test_perfect_retrieval(
    case: RetrievalCase,
) -> None:
    result = evaluate_case(
        case,
        ["PROD-001", "DATA-001"],
        latency_ms=10.0,
    )

    assert result.recall == 1.0
    assert result.precision == 1.0
    assert result.reciprocal_rank == 1.0
    assert result.hit


def test_partial_retrieval(
    case: RetrievalCase,
) -> None:
    result = evaluate_case(
        case,
        ["IAM-001", "PROD-001"],
        latency_ms=10.0,
    )

    assert result.recall == 0.5
    assert result.precision == 0.5
    assert result.reciprocal_rank == 0.5


def test_no_relevant_results(
    case: RetrievalCase,
) -> None:
    result = evaluate_case(
        case,
        ["AUD-001"],
        latency_ms=10.0,
    )

    assert result.recall == 0.0
    assert result.precision == 0.0
    assert result.reciprocal_rank == 0.0
    assert not result.hit


def test_empty_results(
    case: RetrievalCase,
) -> None:
    result = evaluate_case(
        case,
        [],
        latency_ms=10.0,
    )

    assert result.recall == 0.0
    assert result.precision == 0.0


def test_duplicate_policies_do_not_inflate_metrics(
    case: RetrievalCase,
) -> None:
    result = evaluate_case(
        case,
        [
            "PROD-001",
            "PROD-001",
            "DATA-001",
        ],
        latency_ms=10.0,
    )

    assert result.recall == 1.0
    assert result.precision == 1.0
    assert len(result.retrieved_policies) == 2


def test_percentile_calculation() -> None:
    values = [float(value) for value in range(1, 101)]

    assert percentile_95(values) == 95.0


def test_empty_percentile() -> None:
    assert percentile_95([]) == 0.0
