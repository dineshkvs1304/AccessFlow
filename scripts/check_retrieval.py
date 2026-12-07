import argparse

from app.knowledge.rag.retriever import PolicyRetriever


def main() -> None:
    parser = argparse.ArgumentParser(description="Search enterprise policies.")

    parser.add_argument(
        "query",
        nargs="?",
        default=("Who must approve production write access?"),
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
    )

    args = parser.parse_args()

    retriever = PolicyRetriever()

    result = retriever.search(
        query=args.query,
        top_k=args.top_k,
    )

    print(f"Query: {result.query}")
    print(f"Model: {result.model_name}")
    print(f"Latency: {result.duration_ms:.2f} ms")

    for rank, chunk in enumerate(
        result.results,
        start=1,
    ):
        print(f"\nResult {rank}")
        print(f"Policy: {chunk.policy_id}")
        print(f"Section: {chunk.section}")
        print(f"Source: {chunk.source}")
        print(f"Version: {chunk.version}")
        print(f"Distance: {chunk.distance:.4f}")
        print(f"Content: {chunk.content}")


if __name__ == "__main__":
    main()
