"""Inline work-marker routes (``marker-add``, ``marker-resolve``, ``marker-reopen``, ``marker-remove``)."""

from __future__ import annotations

from hashlib import sha256
from typing import Any

from ..io import FileSizeLimitError, FileUtils, manuscript_write_lock
from ..markers import add_marker, list_markers, remove_marker, reopen_marker, resolve_marker
from ._base import ResponseMixin
from .constants import MAX_DASHBOARD_SOURCE_BYTES


def _marker_change(text: str, action: str, payload: dict[str, Any]) -> tuple[str, str]:
    if action == "marker-add":
        kind = str(payload.get("kind") or "pruefen").strip().lower()
        try:
            line = int(payload.get("line") or 0)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Valid line number required") from exc
        if line < 1:
            raise ValueError("Valid line number required")
        note = str(payload.get("note") or "").strip()
        changed, marker = add_marker(text, kind, note, line)
        return changed, f"Marker added: {marker.id} ({kind}) before line {line}"

    if action == "marker-remove-done":
        completed = [marker for marker in list_markers(text) if marker.state == "done"]
        for marker in completed:
            text = remove_marker(text, marker.id)
        return text, f"Removed {len(completed)} completed marker(s)"

    changes = {"marker-resolve": (resolve_marker, "completed"),
               "marker-reopen": (reopen_marker, "reopened"),
               "marker-remove": (remove_marker, "removed")}
    if action not in changes:
        raise ValueError(f"Unknown marker action: {action}")
    marker_id = str(payload.get("id") or "").strip()
    if not marker_id:
        raise ValueError("Marker ID missing")
    mutate, result = changes[action]
    return mutate(text, marker_id), f"Marker {marker_id} {result}"


class MarkerRoutesMixin(ResponseMixin):
    """Handlers for author work markers stored beside the manuscript."""

    def _handle_marker(self, action: str, payload: dict[str, Any]) -> None:
        with self._workspace_lock, self._document_lock():
            result = self._write_marker(action, payload)
        if result is not None:
            self.dashboard_for_read()
            self._json(result)

    def _write_marker(self, action: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        src = self._require_selected_manuscript(
            readable=True,
            missing_message="No writable manuscript loaded",
        )
        if src is None:
            return None

        if "project_token" in payload:
            expected_token = payload["project_token"]
            if not isinstance(expected_token, str) or not expected_token:
                self._error("A valid project token is required", 400)
                return None
            context = self._capture_manuscript_context()
            if context is None:
                return None
            if context.token != expected_token:
                self._error("The selected project changed; reload before removing markers", 409,
                            error_code="stale-context")
                return None

        try:
            with manuscript_write_lock(src):
                return self._apply_marker(src, action, payload)
        except OSError as exc:
            self._error(f"Failed to write manuscript: {exc}", 500)
            return None

    def _apply_marker(self, src: str, action: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        try:
            raw, _ = FileUtils.read_bounded_regular_bytes(
                src, maximum=MAX_DASHBOARD_SOURCE_BYTES, nofollow=False, verify_stable=True
            )
            text = raw.decode("utf-8")
        except FileSizeLimitError as exc:
            self._error(str(exc), 413)
            return None
        except (OSError, UnicodeDecodeError) as exc:
            self._json({"ok": False, "message": f"Failed to read manuscript: {exc}"}, 500)
            return None

        if "expected_source_sha256" in payload and payload["expected_source_sha256"] != sha256(raw).hexdigest():
            self._error("The manuscript changed; reload before removing markers", 409, error_code="stale-context")
            return None

        try:
            new_text, message = _marker_change(text, action, payload)
            FileUtils.atomic_write_bytes_if_changed(src, new_text.encode("utf-8"))
        except ValueError as exc:
            self._error(str(exc), 400)
            return None
        return {"ok": True, "message": message, "reload": True}
