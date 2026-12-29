"""Native manual manuscript associations through the shared research API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..research import api as research_api
from ..research.manuscript import ManuscriptLinkExistsError
from ..research.repository import ResearchConflictError, ResearchError
from .manuscript_context import manuscript_context
from .routes_research import ResearchRoutesMixin


class ManuscriptResearchRoutesMixin(ResearchRoutesMixin):
    """Keep displayed selection, archive context and retention explicit."""

    def _manuscript_context(self, token: Any) -> tuple[Path, str, dict[str, Any]]:
        return manuscript_context(self, token, require_research=True)

    def _claim_write_context(self, payload: dict[str, Any]) -> tuple[Path, str, dict[str, Any]] | None:
        """Validate both tokens while the caller holds the workspace lock."""
        if not self._research_context_matches(payload.get("research_token")):
            return None
        try:
            return self._manuscript_context(payload.get("project_token"))
        except ResearchConflictError as exc:
            self._json({"ok": False, "code": "stale-context", "message": str(exc)}, 409)
            return None
        except (ResearchError, OSError, ValueError, TypeError, UserWarning) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)
            return None

    def _handle_manuscript_claim_link(self, payload: dict[str, Any]) -> None:
        allowed = {"project_id", "research_token", "project_token", "expected_snapshot",
                   "expected_source_sha256", "claim_id", "claim_revision", "selection",
                   "allow_retention", "note"}
        if (set(payload) - allowed or payload.get("allow_retention") is not True
                or type(payload.get("claim_revision")) is not int
                or payload["claim_revision"] < 1 or not isinstance(payload.get("selection"), dict)
                or any(not isinstance(payload.get(key), str) or not payload[key].strip()
                       for key in ("project_id", "claim_id", "expected_snapshot", "expected_source_sha256"))
                or (payload.get("note") is not None and not isinstance(payload["note"], str))):
            self._json({"ok": False, "message": "Review the selected text and claim, and permit retaining the quote before saving"}, 400)
            return
        # New routes always require both context tokens, including tokenless callers.
        with self._workspace_lock:
            context = self._claim_write_context(payload)
            if context is None:
                return
            root, source, settings = context
            try:
                result = research_api.link_manuscript_claim(
                    root, source, payload["claim_id"], claim_revision=payload["claim_revision"],
                    selection=payload["selection"], expected_project_id=payload["project_id"],
                    expected_snapshot=payload["expected_snapshot"],
                    expected_source_sha256=payload["expected_source_sha256"], allow_retention=True,
                    note=payload.get("note"), language=self.language, project_config=settings,
                )
                self._json({"ok": True, **result})
            except ManuscriptLinkExistsError as exc:
                self._json({"ok": False, "code": "duplicate-link", "link_id": exc.link_id,
                            "message": str(exc)}, 409)
            except ResearchConflictError as exc:
                self._json({"ok": False, "code": "stale-archive", "message": str(exc)}, 409)
            except (ResearchError, OSError, ValueError, TypeError, UserWarning) as exc:
                self._research_error(exc)

    def _handle_manuscript_claim_review(self) -> None:
        query = self._parse_query(
            required=("research_token", "project_token"),
            error_message="Choose one selected manuscript and research context",
        )
        if query is None:
            return
        with self._workspace_lock:
            if not self._research_context_matches(query["research_token"]):
                return
            try:
                root, source, settings = self._manuscript_context(query["project_token"])
                result = research_api.review_manuscript_links(
                    root, source, language=self.language, project_config=settings, include_context=True,
                )
                self._ok(result)
            except ResearchConflictError as exc:
                self._error(str(exc), 409, error_code="stale-context")
            except (ResearchError, OSError, ValueError, TypeError, UserWarning) as exc:
                self._error(str(exc), 400)

    def _handle_manuscript_terms_review(self) -> None:
        query = self._parse_query(
            required=("research_token", "project_token"),
            optional=("term", "dossier_id"),
            non_empty=("term", "dossier_id"),
            error_message="Choose one selected manuscript and research context",
        )
        if query is None:
            return
        with self._workspace_lock:
            if not self._research_context_matches(query["research_token"]):
                return
            try:
                root, source, settings = self._manuscript_context(query["project_token"])
                result = research_api.review_manuscript_terms(
                    root, source, term=query.get("term"), dossier_id=query.get("dossier_id"),
                    language=self.language, project_config=settings, include_exclusions=True,
                )
                self._ok(result)
            except ResearchConflictError as exc:
                self._error(str(exc), 409, error_code="stale-context")
            except (ResearchError, OSError, ValueError, TypeError, UserWarning) as exc:
                self._error(str(exc), 400)

    def _handle_term_profile_preview(self, payload: dict[str, Any]) -> None:
        term = payload.get("term")
        draft = payload.get("profile")
        if (set(payload) != {"research_token", "project_token", "term", "profile"}
                or not isinstance(term, str) or not term.strip() or not isinstance(draft, dict)):
            self._error("Choose one term and a draft profile", 400)
            return
        with self._workspace_lock:
            context = self._claim_write_context(payload)
            if context is None:
                return
            root, source, settings = context
            try:
                self._ok(research_api.review_manuscript_terms(
                    root, source, term=term, draft_profile=draft, language=self.language, project_config=settings,
                ))
            except (ResearchError, OSError, ValueError, TypeError, UserWarning) as exc:
                self._error(str(exc), 400)

    def _handle_manuscript_claim_reanchor(self, payload: dict[str, Any]) -> None:
        allowed = {"project_id", "research_token", "project_token", "expected_snapshot",
                   "expected_revision", "expected_source_sha256", "link_id", "actor"}
        if (set(payload) - allowed
                or type(payload.get("expected_revision")) is not int or payload["expected_revision"] < 1
                or any(not isinstance(payload.get(key), str) or not payload[key].strip()
                       for key in ("project_id", "link_id", "expected_snapshot", "expected_source_sha256"))):
            self._json({"ok": False, "message": "Review the moved or adjusted anchor before re-pinning it"}, 400)
            return
        with self._workspace_lock:
            context = self._claim_write_context(payload)
            if context is None:
                return
            root, source, settings = context
            try:
                result = research_api.reanchor_manuscript_link(
                    root, source, payload["link_id"],
                    expected_project_id=payload["project_id"],
                    expected_snapshot=payload["expected_snapshot"],
                    expected_revision=payload["expected_revision"],
                    expected_source_sha256=payload["expected_source_sha256"],
                    actor=payload.get("actor", "local-author"),
                    language=self.language, project_config=settings,
                )
                self._json({"ok": True, **result})
            except ResearchConflictError as exc:
                self._json({"ok": False, "code": "stale-archive", "message": str(exc)}, 409)
            except (ResearchError, OSError, ValueError, TypeError, UserWarning) as exc:
                self._research_error(exc)

    def _handle_manuscript_claim_links(self) -> None:
        query = self._parse_query(
            required=("research_token",),
            optional=("claim_id", "include_retracted"),
            error_message="Choose one research context and optional claim filter",
        )
        if query is None:
            return
        retracted = query.get("include_retracted", "false")
        if retracted not in ("true", "false"):
            self._error("Choose one research context and optional claim filter", 400)
            return
        with self._workspace_lock:
            if not self._research_context_matches(query["research_token"]):
                return
            root = self._require_research_root()
            if root is None:
                return
            try:
                self._ok(research_api.list_manuscript_links(
                    root, claim_id=query.get("claim_id"), include_retracted=retracted == "true",
                ))
            except (ResearchError, OSError, ValueError, TypeError) as exc:
                self._error(str(exc), 400)
