import time
from pathlib import Path

from pydantic import BaseModel

from app.knowledge.rag.chunker import chunk_document
from app.knowledge.rag.embeddings import EmbeddingService
from app.knowledge.rag.loader import load_policies
from app.knowledge.rag.vector_store import (
    PolicyVectorStore,
    collection_name,
)


class IngestionReport(BaseModel):
    documents_loaded: int
    chunks_generated: int
    chunks_indexed: int
    stale_chunks_removed: int
    collection: str
    model_name: str
    chunk_strategy: str
    duration_ms: float


def ingest_policies(
    policy_directory: Path,
    vector_directory: Path,
    model_name: str,
    device: str = "cpu",
    chunk_size: int = 500,
    overlap: int = 80,
    strategy: str = "section",
) -> IngestionReport:
    started = time.perf_counter()

    documents = load_policies(policy_directory)

    chunks = [
        chunk
        for document in documents
        for chunk in chunk_document(
            document,
            chunk_size=chunk_size,
            overlap=overlap,
            strategy=strategy,
        )
    ]

    if not chunks:
        raise ValueError("No policy chunks were generated.")

    embedding_service = EmbeddingService(
        model_name=model_name,
        device=device,
    )

    texts = [f"{chunk.title}\n{chunk.section}\n{chunk.content}" for chunk in chunks]

    embeddings = embedding_service.embed_documents(texts)

    name = collection_name(
        model_name,
        strategy,
        chunk_size,
        overlap,
    )

    store = PolicyVectorStore(
        directory=vector_directory,
        name=name,
    )

    store.upsert(
        chunks,
        embeddings,
    )

    removed = store.remove_stale_chunks({chunk.chunk_id for chunk in chunks})

    return IngestionReport(
        documents_loaded=len(documents),
        chunks_generated=len(chunks),
        chunks_indexed=store.count(),
        stale_chunks_removed=removed,
        collection=name,
        model_name=model_name,
        chunk_strategy=strategy,
        duration_ms=(time.perf_counter() - started) * 1000,
    )
