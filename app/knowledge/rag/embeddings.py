from functools import lru_cache
from typing import cast

from sentence_transformers import SentenceTransformer


@lru_cache(maxsize=2)
def load_embedding_model(
    model_name: str,
    device: str = "cpu",
) -> SentenceTransformer:
    return cast(
        SentenceTransformer,
        SentenceTransformer(
            model_name,
            device=device,
        ),
    )


class EmbeddingService:
    def __init__(
        self,
        model_name: str,
        device: str = "cpu",
    ) -> None:
        self.model_name = model_name
        self.device = device

        self.model = load_embedding_model(
            model_name,
            device,
        )

    def embed_documents(
        self,
        documents: list[str],
    ) -> list[list[float]]:
        if not documents:
            return []

        vectors = self.model.encode(
            documents,
            batch_size=16,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )

        return [[float(value) for value in vector] for vector in vectors]

    def embed_query(
        self,
        query: str,
    ) -> list[float]:
        query = query.strip()

        if not query:
            raise ValueError("Search query cannot be empty.")

        if "bge-" in self.model_name.lower():
            query = "Represent this sentence for searching relevant passages: " + query

        return self.embed_documents([query])[0]

    @property
    def dimension(self) -> int:
        dimension = self.model.get_sentence_embedding_dimension()

        if dimension is None:
            raise RuntimeError("Embedding dimension is unavailable.")

        return int(dimension)
