import time
from pathlib import Path

from app.core.config import Settings, get_settings
from app.knowledge.rag.contracts import RetrievalResult
from app.knowledge.rag.embeddings import EmbeddingService
from app.knowledge.rag.vector_store import (
    PolicyVectorStore,
    collection_name,
)


class KnowledgeIndexEmptyError(RuntimeError):
    pass


class PolicyRetriever:
    def __init__(
        self,
        settings: Settings | None = None,
        model_name: str | None = None,
        strategy: str | None = None,
    ) -> None:
        self.settings = settings or get_settings()

        self.model_name = model_name or self.settings.rag_embedding_model

        self.strategy = strategy or self.settings.rag_chunk_strategy

        name = collection_name(
            self.model_name,
            self.strategy,
            self.settings.rag_chunk_size,
            self.settings.rag_chunk_overlap,
        )

        self.store = PolicyVectorStore(
            directory=Path(self.settings.rag_vector_directory),
            name=name,
        )

        self.embeddings = EmbeddingService(
            model_name=self.model_name,
            device=self.settings.rag_embedding_device,
        )

    def search(
        self,
        query: str,
        top_k: int | None = None,
    ) -> RetrievalResult:
        query = query.strip()

        if not query:
            raise ValueError("Search query cannot be empty.")

        limit = self.settings.rag_top_k if top_k is None else top_k

        if not 1 <= limit <= 20:
            raise ValueError("top_k must be between 1 and 20.")

        if self.store.count() == 0:
            raise KnowledgeIndexEmptyError("Policy index is empty. Run ingestion first.")

        started = time.perf_counter()

        vector = self.embeddings.embed_query(query)

        results = self.store.search(
            query_embedding=vector,
            top_k=limit,
        )

        return RetrievalResult(
            query=query,
            model_name=self.model_name,
            results=results,
            duration_ms=(time.perf_counter() - started) * 1000,
        )
