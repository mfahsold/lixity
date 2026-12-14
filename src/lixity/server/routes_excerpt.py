"""POST /api/excerpt: one excerpt contract for the interactive reader."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from ..excerpt import (
    ExcerptError,
    ExcerptReason,
    excerpt,
    paragraph_profiles,
    render_excerpt,
    resolve_excerpt_options,
)
from ..io import FileSizeLimitError, FileUtils
from ..research.excerpt import manuscript_marks
from ..research.repository import ResearchConflictError, ResearchError
from ._base import ResponseMixin
from .analysis_cache import ParagraphAnalysisCache
from .constants import MAX_DASHBOARD_SOURCE_BYTES
from .manuscript_context import manuscript_context

_ANALYSIS_CACHE = ParagraphAnalysisCache()

_CONTENT_TYPES = {
    "text": "text/plain; charset=utf-8",
    "markdown": "text/markdown; charset=utf-8",
    "html": "text/html; charset=utf-8",
}


class ExcerptRoutesMixin(ResponseMixin):
    """Read-only excerpt generation over the selected manuscript."""

    def _handle_excerpt(self, payload: dict[str, Any]) -> None:
        allowed = {"project_token", "expected_source_sha256", "selection", "options"}
        if set(payload) - allowed or not isinstance(payload.get("selection"), dict):
            self._error(
                "Excerpt requires a selection object and only project_token, "
                "expected_source_sha256, selection and options",
                400,
            )
            return
        if "options" in payload and not isinstance(payload["options"], dict):
            self._error("options must be an object", 400)
            return
        try:
            root, source, settings = manuscript_context(self, payload.get("project_token"))
        except ResearchConflictError as exc:
            self._error(str(exc), 409, error_code="stale-context")
            return
        except ResearchError as exc:
            self._error(str(exc), 400)
            return

        try:
            raw, _ = FileUtils.read_bounded_regular_bytes(
                source, maximum=MAX_DASHBOARD_SOURCE_BYTES, nofollow=False, verify_stable=True
            )
        except FileSizeLimitError as exc:
            self._error(str(exc), 413)
            return
        except OSError as exc:
            self._error(f"Failed to read manuscript: {exc}", 500)
            return
        source_sha = hashlib.sha256(raw).hexdigest()
        expected = payload.get("expected_source_sha256")
        if expected is not None and expected != source_sha:
            self._error(
                "Manuscript source changed; refresh before creating the excerpt",
                409, error_code="stale-selection",
            )
            return
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            self._error(f"Failed to read manuscript: {exc}", 500)
            return

        try:
            options = resolve_excerpt_options(payload.get("options"), settings)
        except ExcerptError as exc:
            self._error(str(exc), 400, error_code=exc.code)
            return

        research_marks = None
        research_reasons: list[ExcerptReason] = []
        if "research" in options.marks:
            try:
                research_marks, research_reasons = manuscript_marks(
                    root, source, language=options.language, project_config=settings,
                )
            except (OSError, ValueError, ResearchError) as exc:
                self._error(f"Research marks unavailable: {exc}", 400)
                return

        try:
            relative = Path(source).resolve().relative_to(Path(root).resolve())
            source_path = str(relative)
        except ValueError:
            source_path = str(source)
        analysis = None
        if "analysis" in options.marks:
            cache_key = ParagraphAnalysisCache.key(source_sha, options.language, settings)
            analysis = _ANALYSIS_CACHE.get(cache_key)
            if analysis is None:
                analysis = paragraph_profiles(text, options.language, settings)
                _ANALYSIS_CACHE.put(cache_key, analysis)
        try:
            result = excerpt(
                text, payload["selection"], options,
                source_path=source_path, source_sha256=source_sha,
                project_config=settings, analysis=analysis,
                research_marks=research_marks, research_reasons=research_reasons,
            )
        except ExcerptError as exc:
            code = 409 if exc.code == "selection_stale" else 400
            self._error(str(exc), code, error_code=exc.code)
            return

        if options.format == "json":
            self._json(result.model_dump(mode="json"))
            return
        body = render_excerpt(result, options.format).encode("utf-8")
        self._send(
            200, body, _CONTENT_TYPES[options.format],
            headers={"X-Lixity-Excerpt": result.schema_version},
        )
