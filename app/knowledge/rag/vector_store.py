import hashlib
from pathlib import Path

import chromadb
import numpy as np
from chromadb.api.types import Where

from app.knowledge.rag.contracts import (
    PolicyChunk,
    RetrievedChunk,
)


def collection_name(
    model_name: str,
    strategy: str,
    chunk_size: int,
    overlap: int,
) -> str:
    identity = f"{model_name}:{strategy}:{chunk_size}:{overlap}:v1"

    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]

    return f"policies_{strategy}_{digest}"


class PolicyVectorStore:
    def __init__(
        self,
        directory: Path,
        name: str,
    ) -> None:
        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.client = chromadb.PersistentClient(path=str(directory))

        self.name = name

        self.collection = self.client.get_or_create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def count(self) -> int:
        return self.collection.count()

    def upsert(
        self,
        chunks: list[PolicyChunk],
        embeddings: list[list[float]],
    ) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("Chunk and embedding counts must match.")

        if not chunks:
            return

        embedding_array = np.asarray(
            embeddings,
            dtype=np.float32,
        )

        self.collection.upsert(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=[chunk.content for chunk in chunks],
            embeddings=embedding_array,
            metadatas=[
                {
                    "policy_id": chunk.policy_id,
                    "title": chunk.title,
                    "version": chunk.version,
                    "source": chunk.source,
                    "section": chunk.section,
                }
                for chunk in chunks
            ],
        )

    def remove_stale_chunks(
        self,
        valid_ids: set[str],
    ) -> int:
        existing = self.collection.get(include=[])

        stale_ids = [chunk_id for chunk_id in existing["ids"] if chunk_id not in valid_ids]

        if stale_ids:
            self.collection.delete(ids=stale_ids)

        return len(stale_ids)

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        policy_id: str | None = None,
    ) -> list[RetrievedChunk]:
        if top_k < 1:
            raise ValueError("top_k must be positive.")

        total = self.count()

        if total == 0:
            return []

        query_array = np.asarray(
            [query_embedding],
            dtype=np.float32,
        )

        where: Where | None = {"policy_id": policy_id} if policy_id is not None else None

        response = self.collection.query(
            where=where,
            query_embeddings=query_array,
            n_results=min(top_k, total),
            include=[
                "documents",
                "metadatas",
                "distances",
            ],
        )

        documents = response["documents"]
        metadatas = response["metadatas"]
        distances = response["distances"]

        if documents is None or metadatas is None or distances is None:
            raise RuntimeError("Vector store returned incomplete results.")

        results: list[RetrievedChunk] = []

        for chunk_id, content, metadata, distance in zip(
            response["ids"][0],
            documents[0],
            metadatas[0],
            distances[0],
            strict=True,
        ):
            if metadata is None or content is None:
                continue

            results.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    policy_id=str(metadata["policy_id"]),
                    title=str(metadata["title"]),
                    version=str(metadata["version"]),
                    source=str(metadata["source"]),
                    section=str(metadata["section"]),
                    content=content,
                    distance=float(distance),
                )
            )

        return results
