"""Shared research CLI field names and explicit file/inline input readers."""

import json
from pathlib import Path
from typing import Any

from .limits import MAX_RESEARCH_OBJECT_BYTES

REVISION_FIELDS = {
    "dossier": ("title", "language", "tags", "evidence", "file", "body", "geography"),
    "claim": (
        "title",
        "statement",
        "confidence",
        "time_period",
        "place",
        "actors",
        "dossier_id",
        "dossier_revision",
        "tags",
    ),
    "link-evidence": (
        "claim_id",
        "claim_revision",
        "passage_id",
        "relation",
        "rationale",
        "reviewer",
    ),
    "decision": (
        "title",
        "rationale",
        "claim_id",
        "claim_revision",
        "deviation_from_fact",
        "impact_on_plot",
        "dossier_id",
        "dossiers",
        "dossier_revisions",
    ),
    "relate": (
        "from_claim_id",
        "to_claim_id",
        "from_claim_revision",
        "to_claim_revision",
        "relation",
        "state",
        "rationale",
    ),
}


def _read_cli_file(path: str | Path) -> bytes:
    """Read one bounded, stable regular file supplied explicitly to the CLI."""
    from ..io import FileUtils

    return FileUtils.read_bounded_regular_bytes(
        path, maximum=MAX_RESEARCH_OBJECT_BYTES, nofollow=False, verify_stable=True
    )[0]


def _read_json_file(path: str | Path) -> Any:
    return json.loads(_read_cli_file(path).decode("utf-8"))


def _json_payload(value: str) -> Any:
    """Read inline JSON before probing paths, including values over filename limits."""
    if value.lstrip().startswith(("{", "[", '"')) or value.strip() in ("null", "true", "false"):
        return json.loads(value)
    path = Path(value)
    return _read_json_file(path) if path.is_file() else json.loads(value)


def _json_object(value: str, what: str) -> dict[str, Any]:
    """Read a JSON object from an inline value or a local file."""
    from .repository import ResearchError

    payload = _json_payload(value)
    if not isinstance(payload, dict):
        raise ResearchError(f"{what} must be a JSON object")
    return payload


def _source_context(value: str | None) -> dict[str, Any] | None:
    """Read a source criticism JSON object from an inline value or local file."""
    if value is None:
        return None
    return _json_object(value, "Source context")


def _geography(value: str | None) -> dict[str, Any] | None:
    """Read the optional structured geography object, with explicit null for clearing."""
    from .repository import ResearchError

    if value is None:
        return None
    payload = _json_payload(value)
    if payload is not None and not isinstance(payload, dict):
        raise ResearchError("Geography must be a GeoJSON FeatureCollection object or null")
    return payload


def _dossier_content(*, file: str | None, body: str | None) -> str | None:
    """Keep explicit UTF-8 file input distinct from literal authored text."""
    from ..io import FileSizeLimitError
    from .repository import ResearchError

    if file is not None and body is not None:
        raise ResearchError("Choose --file PATH or --body TEXT, not both")
    if file is None:
        return body
    try:
        content = _read_cli_file(file)
    except FileSizeLimitError as error:
        raise ResearchError("Dossier --file exceeds the supported byte size") from error
    except OSError as error:
        raise ResearchError(
            f"Cannot read --file {file!r}: {error.strerror or error}. "
            "Use --body TEXT for literal authored content"
        ) from error
    try:
        return content.decode("utf-8")
    except UnicodeError as error:
        raise ResearchError(f"Dossier --file {file!r} must contain valid UTF-8") from error
