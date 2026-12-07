import csv
import json
from pathlib import Path

from app.core.config import get_settings
from app.knowledge.rag.evaluation import (
    EvaluationReport,
    evaluate_retriever,
    load_retrieval_cases,
)
from app.knowledge.rag.ingestion import ingest_policies
from app.knowledge.rag.retriever import PolicyRetriever

MODELS = (
    "sentence-transformers/all-MiniLM-L6-v2",
    "BAAI/bge-small-en-v1.5",
)

STRATEGIES = (
    "section",
    "fixed",
)

TOP_K_VALUES = (
    1,
    3,
    5,
)


def main() -> None:
    settings = get_settings()

    cases = load_retrieval_cases(Path("data/golden/retrieval_cases.json"))

    output_directory = Path("reports/retrieval")

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    reports: list[EvaluationReport] = []

    for model_name in MODELS:
        for strategy in STRATEGIES:
            print(f"\nEvaluating {model_name} with {strategy} chunking")

            ingestion = ingest_policies(
                policy_directory=Path(settings.rag_policy_directory),
                vector_directory=Path(settings.rag_vector_directory),
                model_name=model_name,
                device=settings.rag_embedding_device,
                chunk_size=settings.rag_chunk_size,
                overlap=settings.rag_chunk_overlap,
                strategy=strategy,
            )

            print(f"Indexed chunks: {ingestion.chunks_indexed}")

            retriever = PolicyRetriever(
                settings=settings,
                model_name=model_name,
                strategy=strategy,
            )

            retriever.search(
                "Enterprise access policy",
                top_k=1,
            )

            for top_k in TOP_K_VALUES:
                report = evaluate_retriever(
                    retriever=retriever,
                    cases=cases,
                    top_k=top_k,
                )

                reports.append(report)

                print(
                    f"K={top_k} | "
                    f"Recall={report.recall_at_k:.4f} | "
                    f"Precision={report.precision_at_k:.4f} | "
                    f"MRR={report.mrr:.4f} | "
                    f"Latency={report.mean_latency_ms:.2f}ms"
                )

    json_path = output_directory / "evaluation_results.json"

    json_path.write_text(
        json.dumps(
            [report.model_dump(mode="json") for report in reports],
            indent=2,
        ),
        encoding="utf-8",
    )

    csv_path = output_directory / "comparison.csv"

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.writer(file)

        writer.writerow(
            [
                "model",
                "strategy",
                "top_k",
                "cases",
                "recall",
                "precision",
                "mrr",
                "hit_rate",
                "mean_latency_ms",
                "p95_latency_ms",
            ]
        )

        for report in reports:
            writer.writerow(
                [
                    report.model_name,
                    report.chunk_strategy,
                    report.top_k,
                    report.total_cases,
                    round(report.recall_at_k, 4),
                    round(report.precision_at_k, 4),
                    round(report.mrr, 4),
                    round(report.hit_rate, 4),
                    round(report.mean_latency_ms, 2),
                    round(report.p95_latency_ms, 2),
                ]
            )

    candidates = [report for report in reports if report.top_k == 5]

    best = max(
        candidates,
        key=lambda report: (
            report.recall_at_k,
            report.mrr,
            report.precision_at_k,
            -report.mean_latency_ms,
        ),
    )

    print("\nHighest-ranked configuration at K=5")
    print(f"Model: {best.model_name}")
    print(f"Strategy: {best.chunk_strategy}")
    print(f"Recall: {best.recall_at_k:.4f}")
    print(f"MRR: {best.mrr:.4f}")
    print(f"\nJSON report: {json_path}")
    print(f"CSV report: {csv_path}")


if __name__ == "__main__":
    main()
