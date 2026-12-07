import argparse
from pathlib import Path

from app.core.config import get_settings
from app.knowledge.rag.ingestion import ingest_policies


def main() -> None:
    settings = get_settings()

    parser = argparse.ArgumentParser(description="Index enterprise policy documents.")

    parser.add_argument(
        "--model",
        default=settings.rag_embedding_model,
    )

    parser.add_argument(
        "--strategy",
        choices=["section", "fixed"],
        default=settings.rag_chunk_strategy,
    )

    parser.add_argument(
        "--chunk-size",
        type=int,
        default=settings.rag_chunk_size,
    )

    parser.add_argument(
        "--overlap",
        type=int,
        default=settings.rag_chunk_overlap,
    )

    args = parser.parse_args()

    report = ingest_policies(
        policy_directory=Path(settings.rag_policy_directory),
        vector_directory=Path(settings.rag_vector_directory),
        model_name=args.model,
        device=settings.rag_embedding_device,
        chunk_size=args.chunk_size,
        overlap=args.overlap,
        strategy=args.strategy,
    )

    print(report.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
