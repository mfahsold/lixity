"""Share only an explicit reader selection with a project-bound collaboration room."""

from __future__ import annotations

from http.client import HTTPException
from pathlib import Path
from typing import Any

from ..collaboration import (
    CollaborationExportRequest,
    CollaborationSettings,
    prepare_share,
    share_bytes,
)
from ..collaboration_live import LIVE_REQUEST, LiveServiceError, Publish, exchange
from ..config import read_explicit_project_config
from ..research.repository import ResearchConflictError
from ._base import ResponseMixin


class CollaborationRoutesMixin(ResponseMixin):
    def _handle_collaboration_share(self, payload: dict[str, Any]) -> None:
        request = self._validate_model(CollaborationExportRequest, payload, error_message="Invalid review share")
        if request is None:
            return
        context = self._capture_manuscript_context(request.project_token)
        if context is None:
            return
        try:
            share = prepare_share(Path(context.root), request.chapter_numbers, context.source,
                                  expected_source_sha256=request.expected_source_sha256,
                                  language=context.language, require_enabled=True)
            content = share_bytes(share)
        except ResearchConflictError as exc:
            self._error(str(exc), 409)
            return
        except (OSError, ValueError):
            self._error("Could not prepare the selected review chapters", 400)
            return
        if not self._manuscript_context_still_current(context):
            return
        if request.preflight:
            self._ok({"review_share": {"chapter_numbers": [entry["number"] for entry in share["chapters"]],
                                       "byte_length": len(content)}})
        else:
            self._send(200, content, "application/json",
                       headers={"Content-Disposition": 'attachment; filename="lixity-review-share.json"'})

    def _handle_collaboration_live(self, payload: dict[str, Any]) -> None:
        try:
            request = LIVE_REQUEST.validate_python(payload)
            origin = CollaborationSettings.public_origin(request.origin)
        except ValueError:
            self._error("Invalid collaboration request")
            return
        context = self._capture_manuscript_context(request.project_token)
        if context is None:
            return
        root = Path(context.root)
        try:
            config = read_explicit_project_config(root)
            settings = CollaborationSettings.model_validate(config.get("collaboration", {}))
            if not settings.enabled or settings.review_url != origin:
                self._error("Enable collaboration and confirm the saved service address", 403)
                return
            chapters = None
            if isinstance(request, Publish):
                share = prepare_share(root, request.chapter_numbers, context.source,
                                      expected_source_sha256=request.expected_source_sha256,
                                      language=context.language, require_enabled=True)
                chapters = share["chapters"]
        except ResearchConflictError:
            self._error("The manuscript changed before sharing", 409, error_code="stale-context")
            return
        except (OSError, ValueError):
            self._error("Check the collaboration settings and selected chapters")
            return
        stale = "The selected project changed. Reconnect and verify the shared revision."
        if not self._manuscript_context_still_current(context, stale_message=stale):
            return
        # A slow service must not block editing or a change of workspace. Check the
        # context again before returning content or a newly issued invitation.
        try:
            result = exchange(request, chapters)
        except LiveServiceError as exc:
            code = "live-conflict" if exc.status == 409 else "live-service"
            self._error("Collaboration service rejected the request", exc.status, error_code=code)
            return
        except (OSError, HTTPException, ValueError):
            self._error("Could not verify the collaboration service response", 502)
            return
        if self._manuscript_context_still_current(context, stale_message=stale):
            self._ok({"schema_version": "lixity-live/1", "live": result})
