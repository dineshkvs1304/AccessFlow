from pathlib import Path

import pytest

from app.knowledge.rag.loader import (
    PolicyFormatError,
    load_policies,
    load_policy,
)

VALID_POLICY = """# Test Policy

Policy ID: TEST-001
Version: 1.0
Owner: Security

## Requirements

All access requires authorization.
"""


def test_load_valid_policy(
    tmp_path: Path,
) -> None:
    path = tmp_path / "policy.md"

    path.write_text(
        VALID_POLICY,
        encoding="utf-8",
    )

    document = load_policy(path)

    assert document.policy_id == "TEST-001"
    assert document.version == "1.0"
    assert document.owner == "Security"
    assert document.source == "policy.md"


def test_missing_metadata_is_rejected(
    tmp_path: Path,
) -> None:
    path = tmp_path / "invalid.md"

    path.write_text(
        "# Invalid Policy\nNo metadata",
        encoding="utf-8",
    )

    with pytest.raises(PolicyFormatError):
        load_policy(path)


def test_duplicate_policy_ids_are_rejected(
    tmp_path: Path,
) -> None:
    for filename in ("first.md", "second.md"):
        (tmp_path / filename).write_text(
            VALID_POLICY,
            encoding="utf-8",
        )

    with pytest.raises(PolicyFormatError):
        load_policies(tmp_path)


def test_empty_policy_directory(
    tmp_path: Path,
) -> None:
    with pytest.raises(PolicyFormatError):
        load_policies(tmp_path)


def test_missing_policy_directory(
    tmp_path: Path,
) -> None:
    with pytest.raises(FileNotFoundError):
        load_policies(tmp_path / "missing")
