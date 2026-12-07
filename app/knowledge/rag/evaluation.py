import json
import math
from pathlib import Path
from statistics import mean

from pydantic import BaseModel, TypeAdapter

from app.knowledge.rag.contracts import RetrievalCase
from app.knowledge.rag.retriever import PolicyRetriever


class CaseEvaluation(BaseModel):
    case_id: str
    query: str
    expected_policies: list[str]
    retrieved_policies: list[str]
    recall: float
    precision: float
    reciprocal_rank: float
    hit: bool
    latency_ms: float


class EvaluationReport(BaseModel):
    model_name: str
    chunk_strategy: str
    top_k: int
    total_cases: int
    recall_at_k: float
    precision_at_k: float
    mrr: float
    hit_rate: float
    mean_latency_ms: float
    p95_latency_ms: float
    cases: list[CaseEvaluation]


def load_retrieval_cases(
    path: Path,
) -> list[RetrievalCase]:
    raw = json.loads(path.read_text(encoding="utf-8"))

    adapter = TypeAdapter(list[RetrievalCase])

    cases = adapter.validate_python(raw)

    if not cases:
        raise ValueError("Evaluation dataset is empty.")

    case_ids = [case.case_id for case in cases]

    if len(case_ids) != len(set(case_ids)):
        raise ValueError("Duplicate evaluation case identifiers.")

    if any(not case.relevant_policy_ids for case in cases):
        raise ValueError("Every case must contain relevant policies.")

    return cases


def evaluate_case(
    case: RetrievalCase,
    retrieved_policies: list[str],
    latency_ms: float,
) -> CaseEvaluation:
    expected = set(case.relevant_policy_ids)

    retrieved = list(dict.fromkeys(retrieved_policies))

    relevant = expected.intersection(retrieved)

    recall = len(relevant) / len(expected) if expected else 0.0

    precision = len(relevant) / len(retrieved) if retrieved else 0.0

    reciprocal_rank = 0.0

    for rank, policy_id in enumerate(
        retrieved,
        start=1,
    ):
        if policy_id in expected:
            reciprocal_rank = 1.0 / rank
            break

    return CaseEvaluation(
        case_id=case.case_id,
        query=case.query,
        expected_policies=case.relevant_policy_ids,
        retrieved_policies=retrieved,
        recall=recall,
        precision=precision,
        reciprocal_rank=reciprocal_rank,
        hit=bool(relevant),
        latency_ms=latency_ms,
    )


def percentile_95(
    values: list[float],
) -> float:
    if not values:
        return 0.0

    ordered = sorted(values)

    index = math.ceil(len(ordered) * 0.95) - 1

    return ordered[index]


def evaluate_retriever(
    retriever: PolicyRetriever,
    cases: list[RetrievalCase],
    top_k: int = 5,
) -> EvaluationReport:
    if not cases:
        raise ValueError("No evaluation cases supplied.")

    results: list[CaseEvaluation] = []

    for case in cases:
        response = retriever.search(
            query=case.query,
            top_k=top_k,
        )

        results.append(
            evaluate_case(
                case=case,
                retrieved_policies=[chunk.policy_id for chunk in response.results],
                latency_ms=response.duration_ms,
            )
        )

    latencies = [result.latency_ms for result in results]

    return EvaluationReport(
        model_name=retriever.model_name,
        chunk_strategy=retriever.strategy,
        top_k=top_k,
        total_cases=len(results),
        recall_at_k=mean(result.recall for result in results),
        precision_at_k=mean(result.precision for result in results),
        mrr=mean(result.reciprocal_rank for result in results),
        hit_rate=mean(int(result.hit) for result in results),
        mean_latency_ms=mean(latencies),
        p95_latency_ms=percentile_95(latencies),
        cases=results,
    )
