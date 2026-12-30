"""Guarded, project-local author decisions; no manuscript edits or task creation."""

from __future__ import annotations

from sqlite3 import DatabaseError
from typing import Any, Literal

from pydantic import TypeAdapter

from ..analysis_review import (
    PassageReviewScope,
    ReviewStatus,
    historical_review,
    passage_history,
    record_analysis_review,
    review_analysis,
)
from ..io import FileUtils
from ..literary_traces import discard_trace_choice, literary_traces, record_trace_choice
from ..quotation_review import review_quotes
from ..research.models import Digest, StrictModel
from ..research.repository import ResearchConflictError
from ..trace_reviews import ApprovalChoice, Choice, Discard
from ._base import ResponseMixin


class ReviewRequest(StrictModel):
    project_token: Digest
    observation_id: Digest
    status: ReviewStatus
    expected_source_sha256: Digest
    expected_analysis_sha256: Digest
    expected_review_sha256: Digest
    scope: PassageReviewScope | None = None


class TracesRequest(StrictModel):
    project_token: Digest
    literary_traces: Literal["read", "save", "discard"]
    choice: Choice | ApprovalChoice | None = None
    discard: Discard | None = None
    base: Digest | None = None


class QuoteRequest(StrictModel):
    project_token: Digest
    quote_review: Literal["list", "save"]
    ids: list[Digest] | None = None
    category: str | None = None
    revision: Digest | None = None


class AnalysisReviewRoutesMixin(ResponseMixin):
    def _handle_voice_review(self, payload: dict[str, Any]) -> None:
        """Compare complete blind sheets without loading a manuscript or retaining ratings."""
        from ..voice_review import compare_sheets

        try:
            if payload.keys() != {"sheets"}:
                raise ValueError("Expected rating sheets only")
            agreement = compare_sheets(payload["sheets"])
        except (ValueError, RecursionError):
            self._error("Check the rating sheets, reviewer codes and matching passages",
                        error_code="invalid-review-sheets")
            return
        self._json({"ok": True, "agreement": agreement})

    def _literary_traces(self, payload: dict[str, Any]) -> None:
        request = self._validate_model(TracesRequest, payload, error_message="Invalid traces request")
        if request is None:
            return
        try:
            with self._workspace_lock:
                ctx = self._capture_manuscript_context(request.project_token)
                if ctx is None:
                    return
                store = self._editor_store()
                expected = ctx.info.get("manuscript_source_sha256") or ""
                if request.literary_traces != "read":
                    if request.base is not None:
                        raise ValueError("Invalid literary review")
                    def check_settings() -> None:
                        if self._editor_store().project_config != store.project_config:
                            raise ResearchConflictError("Refresh the literary evidence")

                    if request.literary_traces == "save" and request.choice is not None and request.discard is None:
                        result = record_trace_choice(store, expected, request.choice, verify_context=check_settings)
                    elif request.literary_traces == "discard" and request.discard is not None and request.choice is None:
                        result = discard_trace_choice(store, expected, request.discard, verify_context=check_settings)
                    else:
                        raise ValueError("Invalid literary review")
                    self._ok(result)
                    return
                if request.choice is not None or request.discard is not None:
                    raise ValueError("Unexpected literary review")
            result = literary_traces(store, expected, request.base)
            with self._workspace_lock:
                if not self._manuscript_context_still_current(ctx, stale_message="Reload the selected manuscript"):
                    return
                if FileUtils.read_source_snapshot(str(store.source))[1] != expected:
                    raise ResearchConflictError("Refresh the manuscript before comparing revisions")
                self._ok(result)
        except (OSError, RuntimeError, ValueError, DatabaseError) as error:
            self._research_error(error, message="Literary analysis unavailable for the selected manuscript")

    def _quotation_review(self, payload: dict[str, Any]) -> None:
        request = self._validate_model(QuoteRequest, payload, error_message="Invalid quote review parameters")
        if request is None:
            return
        with self._workspace_lock:
            ctx = self._capture_manuscript_context(request.project_token)
            if ctx is None:
                return
            try:
                fields = (request.ids, request.category, request.revision)
                if ((request.quote_review == "list" and any(v is not None for v in fields))
                        or (request.quote_review == "save" and any(v is None for v in fields))):
                    raise ValueError("Invalid quote review action")
                result = review_quotes(ctx.root, manuscript=ctx.source, language=ctx.language,
                                       displayed_source=ctx.info.get("manuscript_source_sha256") or "",
                                       ids=request.ids, category=request.category, revision=request.revision)
                if self._manuscript_context_still_current(ctx, stale_message="Reload the selected manuscript"):
                    self._ok(result)
            except (OSError, RuntimeError, ValueError) as error:
                self._research_error(error)

    def _handle_analysis_review(self) -> None:
        if not self._require_same_origin("Cross-origin review forbidden"):
            return
        scope_fields = ("layer", "start_line", "paragraph_sha256")
        query = self._parse_query(required=("project_token",), optional=scope_fields)
        if query is None:
            return
        with self._workspace_lock:
            stale_message = "Selected analysis changed; refresh before reviewing"
            ctx = self._capture_manuscript_context(
                query["project_token"],
                require_readable=False,
                stale_message=stale_message,
            )
            if ctx is None:
                return
            try:
                fields: dict[str, Any] = {key: query[key] for key in scope_fields if key in query}
                if "start_line" in fields:
                    fields["start_line"] = int(fields["start_line"])
                scope = PassageReviewScope.model_validate(fields) if fields else None
                result = review_analysis(
                    ctx.root,
                    manuscript=ctx.source,
                    language=ctx.language,
                    thresholds=ctx.thresholds,
                    tense_model=ctx.analysis_overrides.get("tense_model"),
                    tense_scope=ctx.analysis_overrides.get("tense_scope"),
                    scope=scope,
                )
                if result["source_sha256"] != ctx.info.get("manuscript_source_sha256"):
                    raise ResearchConflictError("Manuscript differs from the displayed analysis; update analysis first")
                if not self._manuscript_context_still_current(ctx, stale_message=stale_message):
                    return
                self._ok(result)
            except (OSError, ValueError, RuntimeError) as error:
                self._log.warning("Analysis review stage=read_failed error=%s", type(error).__name__)
                self._research_error(error)

    def _handle_analysis_review_history(self) -> None:
        if not self._require_same_origin("Cross-origin review forbidden"):
            return
        query = self._parse_query(required=("project_token", "source_sha256"),
                                  optional=("observation_id", "review_sha256", "paragraph_sha256", "start_line", "base"),
                                  error_message="Exact selected source and decision identities are required")
        if query is None:
            return
        try:
            if "paragraph_sha256" in query:
                self._passage_history(query)
                return
            if set(query) != {"project_token", "source_sha256", "observation_id", "review_sha256"}:
                raise ValueError("Both decision identities are required")
            for value in query.values():
                TypeAdapter(Digest).validate_python(value)
            with self._workspace_lock:
                stale = "Selected analysis changed; refresh before reviewing"
                ctx = self._capture_manuscript_context(query["project_token"], require_readable=False,
                                                       stale_message=stale)
                if ctx is None:
                    return
                result = historical_review(self._editor_store(), query["observation_id"],
                                           expected_source_sha256=query["source_sha256"],
                                           expected_review_sha256=query["review_sha256"])
                if self._manuscript_context_still_current(ctx, stale_message=stale):
                    self._ok({"schema_version": "lixity-analysis-review-history/1", **result})
        except (OSError, ValueError, RuntimeError) as error:
            self._research_error(error)

    def _passage_history(self, query: dict[str, str]) -> None:
        start = query.get("start_line", "")
        if ("observation_id" in query or "review_sha256" in query or not start.isascii()
                or not start.isdecimal() or int(start) < 1):
            raise ValueError("Select one current paragraph")
        for key, value in query.items():
            if key != "start_line":
                TypeAdapter(Digest).validate_python(value)
        with self._workspace_lock:
            ctx = self._capture_manuscript_context(query["project_token"])
            if ctx is None:
                return
            store = self._editor_store()
        try:
            result = passage_history(store, start_line=int(start), paragraph_sha256=query["paragraph_sha256"],
                                     source_sha256=query["source_sha256"], base=query.get("base"))
        except DatabaseError:
            self._error("Retained versions unavailable", 400)
            return
        with self._workspace_lock:
            if self._manuscript_context_still_current(ctx, stale_message="Refresh the selected manuscript"):
                if FileUtils.read_source_snapshot(str(store.source))[1] != query["source_sha256"]:
                    raise ResearchConflictError("Manuscript changed")
                self._ok(result)

    def _handle_analysis_review_save(self, payload: dict[str, Any]) -> None:
        if "literary_traces" in payload:
            self._literary_traces(payload)
            return
        if "quote_review" in payload:
            self._quotation_review(payload)
            return
        request = self._validate_model(
            ReviewRequest,
            payload,
            error_message="Exact analysis, source and review identities are required",
        )
        if request is None:
            return
        with self._workspace_lock:
            ctx = self._capture_manuscript_context(
                request.project_token,
                require_readable=False,
                stale_message="Selected analysis changed; refresh before reviewing",
            )
            if ctx is None:
                return
            try:
                result = record_analysis_review(
                    ctx.root,
                    request.observation_id,
                    request.status,
                    manuscript=ctx.source,
                    language=ctx.language,
                    thresholds=ctx.thresholds,
                    tense_model=ctx.analysis_overrides.get("tense_model"),
                    tense_scope=ctx.analysis_overrides.get("tense_scope"),
                    expected_source_sha256=request.expected_source_sha256,
                    expected_analysis_sha256=request.expected_analysis_sha256,
                    expected_review_sha256=request.expected_review_sha256,
                    scope=request.scope,
                )
                self._log.info("Analysis review stage=saved status=%s", request.status)
                self._ok(result)
            except (OSError, ValueError, RuntimeError) as error:
                self._log.warning("Analysis review stage=save_failed error=%s", type(error).__name__)
                self._research_error(error)
