"""Shared validation of the selected manuscript context for API routes."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..research.repository import ResearchConflictError, ResearchError
from .pdf_context import manuscript_pdf_token


def manuscript_context(
    server: Any, token: Any, *, require_research: bool = False,
) -> tuple[Path, str, dict[str, Any]]:
    """Validate one selected-manuscript token and return root, source, settings.

    The token binds the manuscript and its settings; a changed selection or
    configuration is a conflict, never a silent re-read. ``require_research``
    keeps the research routes' explicit archive requirement while plain
    excerpts also work in projects without one.
    """
    if not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{64}", token):
        raise ResearchError("A selected manuscript context token is required")
    root = server.get_research_root()
    if require_research and (root is None or not (root / "research").is_dir()):
        raise ResearchError("Research project not initialized")
    source = server.source_input
    if source is None:
        raise ResearchError("Select a manuscript inside the research project")
    current = manuscript_pdf_token(
        source,
        project_root=server.workspace_root,
        language=server.language,
        title=server.title,
        thresholds=server.thresholds,
    )
    if token != current:
        raise ResearchConflictError("Selected manuscript or settings changed; refresh before continuing")
    project_root = root if root is not None else Path(server.workspace_root)
    return project_root, source, server._research_manuscript_settings(project_root)
