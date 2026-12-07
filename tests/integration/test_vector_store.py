from pathlib import Path

import pytest

from app.knowledge.rag.contracts import PolicyChunk
from app.knowledge.rag.vector_store import (
    PolicyVectorStore,
    collection_name,
)


@pytest.fixture
def chunks() -> list[PolicyChunk]:
    return [
        PolicyChunk(
            chunk_id="chunk-001",
            policy_id="PROD-001",
            title="Production Policy",
            version="1.0",
            source="production.md",
            section="Approval",
            content="Production access requires approval.",
        ),
        PolicyChunk(
            chunk_id="chunk-002",
            policy_id="IAM-001",
            title="Identity Policy",
            version="1.0",
            source="identity.md",
            section="Eligibility",
            content="Employees must be active.",
        ),
    ]


@pytest.fixture
def store(
    tmp_path: Path,
) -> PolicyVectorStore:
    return PolicyVectorStore(
        directory=tmp_path / "chroma",
        name="test_policies",
    )


def test_empty_collection(
    store: PolicyVectorStore,
) -> None:
    assert store.count() == 0
    assert store.search([1.0, 0.0]) == []


def test_upsert_and_search(
    store: PolicyVectorStore,
    chunks: list[PolicyChunk],
) -> None:
    store.upsert(
        chunks,
        [[1.0, 0.0], [0.0, 1.0]],
    )

    assert store.count() == 2

    results = store.search(
        [1.0, 0.0],
        top_k=1,
    )

    assert len(results) == 1
    assert results[0].policy_id == "PROD-001"


def test_repeated_upsert_is_idempotent(
    store: PolicyVectorStore,
    chunks: list[PolicyChunk],
) -> None:
    vectors = [
        [1.0, 0.0],
        [0.0, 1.0],
    ]

    store.upsert(chunks, vectors)
    store.upsert(chunks, vectors)

    assert store.count() == 2


def test_stale_chunk_removal(
    store: PolicyVectorStore,
    chunks: list[PolicyChunk],
) -> None:
    store.upsert(
        chunks,
        [[1.0, 0.0], [0.0, 1.0]],
    )

    removed = store.remove_stale_chunks({"chunk-001"})

    assert removed == 1
    assert store.count() == 1


def test_embedding_count_mismatch(
    store: PolicyVectorStore,
    chunks: list[PolicyChunk],
) -> None:
    with pytest.raises(ValueError):
        store.upsert(
            chunks,
            [[1.0, 0.0]],
        )


def test_persistent_collection(
    tmp_path: Path,
    chunks: list[PolicyChunk],
) -> None:
    directory = tmp_path / "persistent"

    first = PolicyVectorStore(
        directory,
        "persistent_policies",
    )

    first.upsert(
        chunks,
        [[1.0, 0.0], [0.0, 1.0]],
    )

    second = PolicyVectorStore(
        directory,
        "persistent_policies",
    )

    assert second.count() == 2


def test_models_use_separate_collections() -> None:
    first = collection_name(
        "model-a",
        "section",
        500,
        80,
    )

    second = collection_name(
        "model-b",
        "section",
        500,
        80,
    )

    assert first != second
