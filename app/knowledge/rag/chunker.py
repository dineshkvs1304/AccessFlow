import hashlib
import re

from app.knowledge.rag.contracts import (
    PolicyChunk,
    PolicyDocument,
)


def split_text(
    text: str,
    chunk_size: int,
    overlap: int,
) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Overlap must be smaller than chunk size.")

    text = " ".join(text.split())

    chunks: list[str] = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            boundary = text.rfind(" ", start, end)

            if boundary > start + chunk_size // 2:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end == len(text):
            break

        start = max(start + 1, end - overlap)

    return chunks


def extract_sections(
    document: PolicyDocument,
) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []

    parts = re.split(
        r"^## (.+)$",
        document.content,
        flags=re.MULTILINE,
    )

    for index in range(1, len(parts), 2):
        heading = parts[index].strip()
        content = parts[index + 1].strip()

        if content:
            sections.append((heading, content))

    return sections or [(document.title, document.content)]


def chunk_document(
    document: PolicyDocument,
    chunk_size: int = 500,
    overlap: int = 80,
    strategy: str = "section",
) -> list[PolicyChunk]:
    if strategy == "section":
        sections = extract_sections(document)

    elif strategy == "fixed":
        sections = [(document.title, document.content)]

    else:
        raise ValueError(f"Unsupported chunk strategy: {strategy}")

    chunks: list[PolicyChunk] = []

    for section, content in sections:
        for text in split_text(
            content,
            chunk_size,
            overlap,
        ):
            position = len(chunks)

            identity = f"{document.policy_id}:{document.version}:{strategy}:{position}:{text}"

            chunk_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]

            chunks.append(
                PolicyChunk(
                    chunk_id=chunk_id,
                    policy_id=document.policy_id,
                    title=document.title,
                    version=document.version,
                    source=document.source,
                    section=section,
                    content=text,
                )
            )

    return chunks
