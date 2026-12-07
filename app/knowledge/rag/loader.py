import re
from pathlib import Path

from app.knowledge.rag.contracts import PolicyDocument


class PolicyFormatError(ValueError):
    pass


def read_metadata(content: str, key: str) -> str:
    match = re.search(
        rf"^{re.escape(key)}:\s*(.+)$",
        content,
        flags=re.MULTILINE,
    )

    if match is None:
        raise PolicyFormatError(f"Missing policy metadata: {key}")

    return match.group(1).strip()


def load_policy(path: Path) -> PolicyDocument:
    content = path.read_text(encoding="utf-8").strip()

    title_match = re.search(
        r"^# (.+)$",
        content,
        flags=re.MULTILINE,
    )

    if title_match is None:
        raise PolicyFormatError(f"Missing policy title: {path.name}")

    return PolicyDocument(
        policy_id=read_metadata(content, "Policy ID"),
        title=title_match.group(1).strip(),
        version=read_metadata(content, "Version"),
        owner=read_metadata(content, "Owner"),
        source=path.name,
        content=content,
    )


def load_policies(directory: Path) -> list[PolicyDocument]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Policy directory not found: {directory}")

    documents = [load_policy(path) for path in sorted(directory.glob("*.md"))]

    if not documents:
        raise PolicyFormatError("No policy documents were found.")

    policy_ids = [document.policy_id for document in documents]

    if len(policy_ids) != len(set(policy_ids)):
        raise PolicyFormatError("Duplicate policy identifiers detected.")

    return documents
