"""Inline work-marker routes (``marker-add`` / ``marker-resolve``)."""

from __future__ import annotations

from typing import Any

from ..io import FileSizeLimitError, FileUtils
from ..markers import add_marker, resolve_marker
from ._base import ResponseMixin
from .constants import MAX_DASHBOARD_SOURCE_BYTES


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

        if action == "marker-add":
            kind = str(payload.get("kind") or "pruefen").strip().lower()
            try:
                line = int(payload.get("line") or 0)
            except (TypeError, ValueError, OverflowError):
                line = 0
            note = str(payload.get("note") or "").strip()
            if line < 1:
                self._json({"ok": False, "message": "Valid line number required"}, 400)
                return None

            try:
                new_text, marker = add_marker(text, kind, note, line)
            except ValueError as exc:
                self._json({"ok": False, "message": str(exc)}, 400)
                return None
            try:
                FileUtils.atomic_write_bytes_if_changed(src, new_text.encode("utf-8"))
            except OSError as exc:
                self._json({"ok": False, "message": f"Failed to write manuscript: {exc}"}, 500)
                return None
            return {
                "ok": True,
                "message": f"Marker added: {marker.id} ({kind}) before line {line}",
                "reload": True,
            }

        if action == "marker-resolve":
            marker_id = str(payload.get("id") or "").strip()
            if not marker_id:
                self._json({"ok": False, "message": "Marker ID missing"}, 400)
                return None

            new_text = resolve_marker(text, marker_id)
            try:
                FileUtils.atomic_write_bytes_if_changed(src, new_text.encode("utf-8"))
            except OSError as exc:
                self._json({"ok": False, "message": f"Failed to write manuscript: {exc}"}, 500)
                return None
            return {"ok": True, "message": f"Marker {marker_id} resolved", "reload": True}

        self._json({"ok": False, "message": f"Unknown marker action: {action}"}, 400)
        return None
