"""Native manuscript editor, bound to the selected project and source."""
from __future__ import annotations

import re
import sqlite3
from typing import Any

from pydantic import field_validator

from ..manuscript_editing import (
    MAX_TEXT_BYTES,
    RECOVERY_TOKEN,
    EditConflict,
    ManuscriptStore,
    RecoveryFull,
)
from ..research.models import StrictModel
from ._base import ResponseMixin

# JSON can use six ASCII bytes for a one-byte UTF-8 character in either editor text.
MAX_EDITOR_COMPARISON_PAYLOAD_BYTES = 2 * 6 * MAX_TEXT_BYTES + 1024


class EditorSaveRequest(StrictModel):
    document: str
    revision: str
    operation: str
    text: str


class EditorDiscardRequest(StrictModel):
    document: str
    id: str
    expected_token: str | None = None

    @field_validator("expected_token")
    @classmethod
    def _valid_token(cls, value: str | None) -> str:
        if value is None or not RECOVERY_TOKEN.fullmatch(value):
            raise ValueError("Invalid recovery token")
        return value


class EditorCompareRequest(StrictModel):
    document: str
    revision: str
    base_text: str
    draft_text: str
    settings_sha256: str | None = None


def _shared_chapter_span(store: ManuscriptStore, text: str, number: int) -> dict[str, Any] | None:
    """Only allow replacing a full chapter body that survived projection verbatim."""
    from ..collaboration import projected_body
    from ..markdown_parser import chapter_body_line_offsets, select_chapters, split_chapters
    from ..pipeline import resolve_document_config

    config, _ = resolve_document_config(text, store.language, project_config=store.project_config)
    [(_, title, body)] = select_chapters(split_chapters(text, config), [number])
    if projected_body(body, config) != body:
        return None
    offset = chapter_body_line_offsets(text, config).get(number)
    if offset is None:
        return None
    # The editor counts LF boundaries. The chapter parser also recognizes other separators.
    if re.search(r"[\v\f\x1c-\x1e\x85\u2028\u2029]", text):
        return None
    return {"number": number, "title": title, "start": offset + 1, "end": offset + body.count("\n") + 1}


class EditingRoutesMixin(ResponseMixin):
    def _handle_editor_view(self) -> None:
        """Render the existing workspace only for an acknowledged source revision."""
        if not self._require_same_origin():
            return
        query = self._parse_query(
            required=("document", "revision"),
            error_message="Expected one document and revision",
        )
        if query is None:
            return
        try:
            with self._workspace_lock, self._document_lock():
                store = self._editor_store()
                opened = store.open()
                if any(query[key] != opened[key] for key in ("document", "revision")):
                    raise EditConflict("Manuscript changed; return to the editor to review")
            view = self.dashboard_for_read()
            with self._workspace_lock, self._document_lock():
                current = self._editor_store().open()
                if (self.dashboard_info.get("manuscript_source_sha256") != opened["revision"]
                        or any(current[key] != opened[key] for key in ("document", "revision"))
                        or self._refresh_needs_validation or view.shell is None
                        or view.info is not self.dashboard_info):
                    raise EditConflict("Analysis does not match the requested manuscript revision")
                shell, language = view.shell, view.language
            self._send_dashboard_shell(
                shell, language=language, has_source=True,
                editor_identity=(opened["document"], opened["revision"]),
            )
        except EditConflict as exc:
            self._error(str(exc), 409)
        except (ValueError, OSError, sqlite3.Error) as exc:
            self._error(str(exc), 400)

    def _handle_editor_open(self) -> None:
        if not self._require_same_origin():
            return
        query = self._parse_query(
            optional=("recovery", "shared_chapter"),
            non_empty=("recovery", "shared_chapter"),
            error_message="Expected one recovery identifier or shared chapter number",
        )
        if query is None:
            return
        if len(query) > 1:
            self._error("A retained copy cannot be used as the current shared chapter", 400)
            return
        try:
            shared_chapter = query.get("shared_chapter")
            if shared_chapter and not re.fullmatch(r"[1-9][0-9]{0,9}", shared_chapter):
                raise ValueError("Invalid shared chapter number")
            with self._workspace_lock:
                store = self._editor_store()
                if not shared_chapter:
                    self._ok(store.recover(query["recovery"]) if "recovery" in query else store.open())
                    return
                context = self._capture_manuscript_context()
                if context is None:
                    return
                result = store.open()
            result["shared_chapter"] = _shared_chapter_span(store, result["text"], int(shared_chapter))
            if self._manuscript_context_still_current(context, stale_message="Reload the project before comparing"):
                self._ok(result)
        except (ValueError, OSError, sqlite3.Error) as exc:
            self._error(str(exc), 400)

    def _handle_editor_save(self, payload: dict[str, Any]) -> None:
        request = self._validate_model(
            EditorSaveRequest,
            payload,
            error_message="Expected document, revision, operation and text strings",
        )
        if request is None:
            return
        try:
            result = self._editor_store().save(
                document=request.document,
                revision=request.revision,
                operation=request.operation,
                text=request.text,
            )
            self._ok(result)
        except EditConflict as exc:
            self._error(str(exc), 409, extra={"conflict": True})
        except RecoveryFull as exc:
            self._error(str(exc), 400, error_code="recovery-full")
        except (ValueError, UnicodeError) as exc:
            self._error(str(exc), 400)
        except (OSError, sqlite3.Error) as exc:
            self._error(str(exc), 500)

    def _handle_editor_discard(self, payload: dict[str, Any]) -> None:
        request = self._validate_model(
            EditorDiscardRequest,
            payload,
            error_message="Expected document, recovery identifier and optional recovery token",
        )
        if request is None:
            return
        try:
            store = self._editor_store()
            if store.document != request.document:
                if request.expected_token is not None:
                    raise EditConflict("Selected manuscript changed")
                raise ValueError("Selected manuscript changed")
            store.discard(request.id, expected_token=request.expected_token)
            self._ok()
        except EditConflict as exc:
            self._error(str(exc), 409, extra={"conflict": True})
        except (ValueError, OSError, sqlite3.Error) as exc:
            self._error(str(exc), 400)

    def _handle_editor_timeline(self) -> None:
        if not self._require_same_origin():
            return
        query = self._parse_query(
            optional=("limit",),
            non_empty=("limit",),
            error_message="Expected at most one non-empty limit parameter",
        )
        if query is None:
            return
        try:
            with self._workspace_lock:
                store = self._editor_store()
                limit = int(query["limit"]) if "limit" in query else 30
                revisions = store.timeline(limit=limit)
                self._ok({"schema_version": "lixity-timeline/1", "document": store.document, "revisions": revisions})
        except (ValueError, OSError, sqlite3.Error) as exc:
            self._error(str(exc), 400)

    def _handle_editor_delta(self) -> None:
        if not self._require_same_origin():
            return
        query = self._parse_query(
            optional=("base", "target", "project_token"),
            non_empty=("base", "target", "project_token"),
            error_message="Expected optional base, target and selected-project token parameters",
        )
        if query is None:
            return
        try:
            with self._workspace_lock:
                token = query.get("project_token")
                context = None
                stale_message = "Selected analysis changed; refresh before comparing"
                if token is not None:
                    context = self._capture_manuscript_context(
                        token, require_readable=False, stale_message=stale_message,
                    )
                    if context is None:
                        return
                store = self._editor_store()
            result = store.delta(
                base_revision=query.get("base"),
                target_revision=query.get("target"),
            )
            if context is not None and not self._manuscript_context_still_current(context, stale_message=stale_message):
                return
            self._ok(result)
        except (ValueError, OSError, sqlite3.Error) as exc:
            self._error(str(exc), 400)

    def _handle_editor_compare(self, payload: dict[str, Any]) -> None:
        request = self._validate_model(
            EditorCompareRequest,
            payload,
            error_message="Expected document, current revision, and comparison texts",
        )
        if request is None:
            return
        try:
            with self._workspace_lock:
                store = self._editor_store()
            if store.document != request.document:
                raise EditConflict("Selected manuscript changed")
            result = store.compare(
                revision=request.revision,
                base_text=request.base_text,
                draft_text=request.draft_text,
                settings_sha256=request.settings_sha256,
            )
            self._ok(result)
        except EditConflict as exc:
            self._error(str(exc), 409, extra={"conflict": True})
        except RecoveryFull as exc:
            self._error(str(exc), 400, error_code="recovery-full")
        except (ValueError, UnicodeError, OSError) as exc:
            self._error(str(exc), 400)

    def _handle_editor_asset(self) -> None:
        scripts = {
            "editor-bootstrap.js": ("vendor/jsdiff-9.0.0.min.js", "manuscript-editor.js"),
            "editor-live.js": ("live-editing.js",),
            "editor-bundle.js": ("vendor/codemirror-editor.js",),
        }
        name = self.path.partition("?")[0].rsplit("/", 1)[-1]
        self._send_packaged_script(scripts[name])
