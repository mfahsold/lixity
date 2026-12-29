"""Prepare the explicit chapter projection consumed by the optional Rust review service."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ._json import dumps_bytes
from .config import read_explicit_project_config
from .io import FileUtils
from .manuscript_editions import apply_edition_settings, selected_edition
from .markdown_parser import select_chapters, split_chapters
from .models import CorpusConfig
from .pipeline import resolve_document_config
from .research.repository import ResearchConflictError
from .site_contracts import Digest
from .ui.manuscript_document import reader_blocks
from .workspace import resolve_manuscript_target

SCHEMA = "lixity-collaboration-share/1"
MAX_SHARE_BYTES = 4 * 1024 * 1024


class CollaborationSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    enabled: bool = False
    review_url: str = Field(default="", max_length=512)

    @field_validator("review_url")
    @classmethod
    def public_origin(cls, value: str) -> str:
        if not value:
            return ""
        if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value) or any(
                char in value for char in "\\?#@"):
            raise ValueError("Use a review origin without credentials, a path or a query")
        try:
            url = urlsplit(value)
            _ = url.port
        except ValueError:
            raise ValueError("Invalid review origin") from None
        if (not url.hostname or url.path not in ("", "/")
                or not (url.scheme == "https" or (url.scheme == "http" and url.hostname in ("127.0.0.1", "::1")))):
            raise ValueError("Use an HTTPS review origin or a loopback HTTP address")
        return f"{url.scheme}://{url.netloc}/"


class CollaborationExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    project_token: Digest
    expected_source_sha256: Digest
    chapter_numbers: list[int] = Field(min_length=1)
    preflight: bool = False


def projected_body(body: str, config: CorpusConfig) -> str:
    """Keep live chapter comparisons and the exported reader projection identical."""
    return "\n\n".join(block.text for block in reader_blocks(body, config, []))


def prepare_share(project: Path, numbers: list[int], manuscript: str | None = None, *,
                  expected_source_sha256: str | None = None, language: str | None = None,
                  require_enabled: bool = False) -> dict[str, Any]:
    """Project only the selected reader blocks without reading research or recovery data."""
    root = project.expanduser().resolve()
    workspace = resolve_manuscript_target(manuscript, project=root)
    source = Path(workspace.manuscript).resolve(strict=True)
    if not source.is_relative_to(root):
        raise ValueError("Manuscript must remain inside the selected project")
    settings = read_explicit_project_config(root)
    if require_enabled and not CollaborationSettings.model_validate(settings.get("collaboration", {})).enabled:
        raise ValueError("Enable collaborative review in project settings first")
    if edition := selected_edition(root, source, settings):
        settings = apply_edition_settings(settings, edition)
    text, digest = FileUtils.read_source_snapshot(str(source), maximum=64 * 1024 * 1024)
    if expected_source_sha256 is not None and digest != expected_source_sha256:
        raise ResearchConflictError("The manuscript changed; reload before selecting chapters")
    config, _ = resolve_document_config(text, language or settings.get("language", "en"), project_config=settings)
    chapters = select_chapters(split_chapters(text, config), numbers)
    return {
        "schema_version": SCHEMA,
        "chapters": [
            {
                "number": number,
                "title": title,
                "text": projected_body(body, config),
            }
            for number, title, body in chapters
        ],
    }


def share_bytes(share: dict[str, Any]) -> bytes:
    payload = dumps_bytes(share) + b"\n"
    if len(payload) > MAX_SHARE_BYTES:
        raise ValueError("Selected chapters exceed the 4 MiB share limit")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--manuscript")
    parser.add_argument("--chapter", required=True, type=int, action="append")
    args = parser.parse_args()
    try:
        sys.stdout.buffer.write(share_bytes(prepare_share(args.project, args.chapter, args.manuscript)))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Could not prepare review copy: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
