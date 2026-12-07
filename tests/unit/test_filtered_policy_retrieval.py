from pathlib import Path
from uuid import uuid4

from app.knowledge.rag.contracts import PolicyChunk
from app.knowledge.rag.vector_store import PolicyVectorStore


def test_metadata_filter(tmp_path: Path) -> None:
    store = PolicyVectorStore(tmp_path, f"test_{uuid4().hex}")
    try:
        chunks = [
            PolicyChunk(
                chunk_id=policy_id,
                policy_id=policy_id,
                title=policy_id,
                version="1",
                source="test.md",
                section="test",
                content=policy_id,
            )
            for policy_id in ("IAM-001", "APR-001")
        ]
        store.upsert(chunks, [[1.0, 0.0], [0.0, 1.0]])
        result = store.search([1.0, 0.0], top_k=1, policy_id="APR-001")
        assert [chunk.policy_id for chunk in result] == ["APR-001"]
        assert store.search([1.0, 0.0], policy_id="UNKNOWN") == []
    finally:
        store.client.delete_collection(store.name)
