import hashlib
from pathlib import Path

from app.core.config import get_settings


class PolicyFingerprintError(RuntimeError):
    pass


def fingerprint_directory(
    directory: Path,
    suffix: str,
) -> str:
    if not directory.is_dir():
        raise PolicyFingerprintError(f"Policy directory is unavailable: {directory}")

    files = sorted(path for path in directory.rglob(f"*{suffix}") if path.is_file())

    if not files:
        raise PolicyFingerprintError(f"No {suffix} files found in {directory}")

    digest = hashlib.sha256()

    for path in files:
        relative_path = path.relative_to(directory).as_posix()

        content = path.read_bytes()

        digest.update(relative_path.encode("utf-8"))
        digest.update(b"\x00")
        digest.update(str(len(content)).encode("ascii"))
        digest.update(b"\x00")
        digest.update(content)
        digest.update(b"\x00")

    return digest.hexdigest()


def get_policy_fingerprint() -> str:
    settings = get_settings()

    ontology_digest = fingerprint_directory(
        Path(settings.ontology_directory),
        ".ttl",
    )

    policy_digest = fingerprint_directory(
        Path(settings.rag_policy_directory),
        ".md",
    )

    combined = f"accessflow-policy-v1:{ontology_digest}:{policy_digest}"

    return hashlib.sha256(combined.encode("utf-8")).hexdigest()
