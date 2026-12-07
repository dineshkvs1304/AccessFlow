import pytest

from app.knowledge.rag.chunker import (
    chunk_document,
    split_text,
)
from app.knowledge.rag.contracts import PolicyDocument


@pytest.fixture
def document() -> PolicyDocument:
    return PolicyDocument(
        policy_id="TEST-001",
        title="Test Policy",
        version="1.0",
        owner="Security",
        source="test.md",
        content=(
            "# Test Policy\n\n"
            "## Identity\n\n"
            "Employees must be active.\n\n"
            "## Approval\n\n"
            "Production access requires approval."
        ),
    )


def test_chunk_size_limit() -> None:
    text = "Enterprise access policy. " * 100

    chunks = split_text(
        text,
        chunk_size=100,
        overlap=20,
    )

    assert len(chunks) > 1

    assert all(len(chunk) <= 100 for chunk in chunks)


def test_invalid_overlap_is_rejected() -> None:
    with pytest.raises(ValueError):
        split_text(
            "Test content",
            chunk_size=100,
            overlap=100,
        )


def test_empty_text() -> None:
    assert (
        split_text(
            "",
            chunk_size=100,
            overlap=20,
        )
        == []
    )


def test_section_headings_are_preserved(
    document: PolicyDocument,
) -> None:
    chunks = chunk_document(document)

    assert len(chunks) == 2

    assert [chunk.section for chunk in chunks] == [
        "Identity",
        "Approval",
    ]


def test_chunk_ids_are_deterministic(
    document: PolicyDocument,
) -> None:
    first = chunk_document(document)
    second = chunk_document(document)

    assert [chunk.chunk_id for chunk in first] == [chunk.chunk_id for chunk in second]


def test_fixed_chunking(
    document: PolicyDocument,
) -> None:
    chunks = chunk_document(
        document,
        strategy="fixed",
    )

    assert len(chunks) == 1
    assert chunks[0].policy_id == "TEST-001"


def test_unsupported_strategy(
    document: PolicyDocument,
) -> None:
    with pytest.raises(ValueError):
        chunk_document(
            document,
            strategy="unknown",
        )
