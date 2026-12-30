"""The Lixity request handler: shared state, routing table and dispatch.

Route groups live in sibling modules and are composed below. Registered path
tables drive both dispatch and the content-free API index.
"""

from __future__ import annotations

import json
import logging
import time
import traceback
from collections.abc import Callable
from hashlib import sha256
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from secrets import token_hex
from typing import Any, ClassVar
from urllib.parse import parse_qs, unquote, urlparse

from ..edition_review import WRITE_ACTIONS as EDITION_REVIEW_WRITE_ACTIONS
from ..env import slow_request_ms
from ..io import FileSizeLimitError, FileUtils
from ..log import diagnostic_scope, log_event
from ..project_structure import MAX_CONFIG_BYTES, project_artifact_path
from ..research import api as research_api
from ..speech_status import native_worker_inventory
from ..speech_trim import MAX_TRIM_REQUEST_BYTES
from ..status import LANGUAGE_CODES
from ..ui.asset_bundle import (
    DIAGRAM_LIBRARY_FILE,
    DIAGRAM_LIBRARY_ROUTE,
    MAP_LIBRARY_FILE,
    MAP_LIBRARY_ROUTE,
    NATIVE_AUDIO_SCRIPTS,
    SPEECH_BUNDLE_ROUTE,
    TELEPROMPTER_BUNDLE_ROUTE,
    TELEPROMPTER_SCRIPTS,
    bundle_assets,
)
from ..ui.metric_reference import METRIC_REFERENCE_PATH, metric_reference_document
from ..workspace_labels import workspace_labels_for
from ._state import RefreshOutcome
from .constants import (
    AUDIO_CAPTURE_ROUTE,
    MAX_ARTIFACT_BYTES,
    MAX_DASHBOARD_SOURCE_BYTES,
    MAX_IMAGE_PAYLOAD_BYTES,
    MAX_MEDIA_PAYLOAD_BYTES,
    MAX_PAYLOAD_BYTES,
    MAX_REFERENCE_SET_PAYLOAD_BYTES,
    MIME_TYPES,
)
from .desktop import DesktopSession, desktop_environment_summary
from .discovery import api_index
from .pdf_context import project_settings_token
from .routes_analysis_intents import AnalysisIntentRoutesMixin
from .routes_analysis_review import AnalysisReviewRoutesMixin
from .routes_collaboration import CollaborationRoutesMixin
from .routes_editing import MAX_EDITOR_COMPARISON_PAYLOAD_BYTES, EditingRoutesMixin
from .routes_excerpt import ExcerptRoutesMixin
from .routes_manuscript_research import ManuscriptResearchRoutesMixin
from .routes_markers import MarkerRoutesMixin
from .routes_motifs import MotifRoutesMixin
from .routes_nda import NdaRoutesMixin
from .routes_pdf import DOSSIER_PDF_PATH, PdfRoutesMixin
from .routes_project import ProjectRoutesMixin
from .routes_site import SiteExportRoutesMixin
from .routes_speech import SpeechRoutesMixin

_AUDIO_POST_ACTIONS = frozenset({
    "audio-audit", "audio-schema", "audio-microphone", "audio-take-trim", "audio-reference-set", "voice-probe", "voice-reference-take",
    "audio-editions", "chapter-recording", "speech-audio-delete", "speech-audio-import", "speech-cancel", "speech-direction", "speech-plan", "speech-render",
})
_MICROPHONE_OPERATIONS = frozenset({
    "status", "set_gain", "calibrate", "save_reference", "record_reference", "list_references",
    "delete_reference",
})


class LixityServerHandler(
    EditingRoutesMixin,
    AnalysisIntentRoutesMixin,
    AnalysisReviewRoutesMixin,
    CollaborationRoutesMixin,
    ProjectRoutesMixin,
    MarkerRoutesMixin,
    MotifRoutesMixin,
    ManuscriptResearchRoutesMixin,
    ExcerptRoutesMixin,
    NdaRoutesMixin,
    PdfRoutesMixin,
    SiteExportRoutesMixin,
    SpeechRoutesMixin,
    BaseHTTPRequestHandler,
):
    """Serves the dashboard and the workspace action endpoints."""

    _audio_request: tuple[str, str, float] | None = None
    _microphone_operation: str | None = None

    #: GET routes: exact path -> handler method name.
    GET_ROUTES: ClassVar[dict[str, str]] = {
        "/api/manuscript-edit": "_handle_editor_open",
        "/api/manuscript-timeline": "_handle_editor_timeline",
        "/api/manuscript-delta": "_handle_editor_delta",
        "/api/submission-preview": "_handle_submission_preview",
        "/api/manuscript-view": "_handle_editor_view",
        "/api/editor-bootstrap.js": "_handle_editor_asset",
        "/api/editor-live.js": "_handle_editor_asset",
        "/api/editor-bundle.js": "_handle_editor_asset",
        DIAGRAM_LIBRARY_ROUTE: "_handle_diagram_library",
        MAP_LIBRARY_ROUTE: "_handle_map_library",
        TELEPROMPTER_BUNDLE_ROUTE: "_handle_teleprompter_bundle",
        SPEECH_BUNDLE_ROUTE: "_handle_speech_bundle",
        AUDIO_CAPTURE_ROUTE: "_handle_audio_capture_asset",
        "/api": "_handle_api_index",
        "/api/": "_handle_api_index",
        "/api/runtime": "_handle_runtime",
        "/api/desktop/environment": "_handle_desktop_environment",
        "/api/speech": "_handle_speech",
        "/api/speech-job": "_handle_speech_job",
        "/api/speech-audio": "_handle_speech_audio",
        "/api/audio-editions": "_handle_audio_editions",
        "/api/audio-edition-export": "_handle_edition_export",
        "/api/audio-edition-take": "_handle_edition_take",
        "/api/speech-audio-artifacts": "_handle_speech_audio_artifacts",
        "/api/audio-microphone": "_handle_audio_microphone",
        "/api/chapter-brief": "_handle_chapter_brief",
        "/api/project-structure": "_handle_project_structure",
        "/api/project-paths": "_handle_project_paths",
        "/api/analysis-intents": "_handle_analysis_intents",
        "/api/analysis-review": "_handle_analysis_review",
        "/api/analysis-review-history": "_handle_analysis_review_history",
        "/api/paragraph-evidence": "_handle_paragraph_evidence",
        "/api/research/status": "_handle_research_status",
        "/api/research/sources": "_handle_research_sources",
        "/api/research/image": "_handle_research_image",
        "/api/research/images": "_handle_research_images",
        "/api/research/media": "_handle_research_media",
        "/api/research/dossiers": "_handle_research_dossiers",
        DOSSIER_PDF_PATH: "_handle_research_dossier_pdf",
        "/api/research/manuscript-dossier-drafts": "_handle_research_manuscript_dossier_drafts",
        "/api/research/dossier-character": "_handle_research_dossier_character",
        "/api/research/claims": "_handle_research_claims",
        "/api/research/timeline": "_handle_research_timeline",
        "/api/research/claim-relations": "_handle_research_claim_relations",
        "/api/research/decisions": "_handle_research_decisions",
        "/api/research/matrix": "_handle_research_matrix",
        "/api/research/record": "_handle_research_record",
        "/api/research/history": "_handle_research_history",
        "/api/research/ocr-status": "_handle_research_ocr_status",
        "/api/research/zotero-status": "_handle_zotero_status",
        "/api/research/decision-impact": "_handle_research_decision_impact",
        "/api/research/review": "_handle_research_review",
        "/api/research/manuscript-review": "_handle_manuscript_claim_review",
        "/api/research/manuscript-terms": "_handle_manuscript_terms_review",
        "/api/research/manuscript-links": "_handle_manuscript_claim_links",
    }

    #: POST actions under /api/ : exact action -> handler method name.
    POST_ROUTES: ClassVar[dict[str, str]] = {
        "manuscript-edit": "_handle_editor_save",
        "manuscript-edit-discard": "_handle_editor_discard",
        "manuscript-compare": "_handle_editor_compare",
        "workspace-close": "_handle_workspace_close",
        "speech-render": "_handle_speech_render",
        "audio-editions": "_handle_audio_editions",
        "chapter-recording": "_handle_chapter_recording",
        "speech-audio-delete": "_handle_speech_audio_delete",
        "speech-audio-import": "_handle_speech_audio_import",
        "speech-plan": "_handle_speech_plan",
        "voice-reference-take": "_handle_voice_reference_take",
        "voice-probe": "_handle_voice_probe",
        "audio-reference-set": "_handle_audio_reference_set",
        "audio-audit": "_handle_audio_audit",
        "audio-schema": "_handle_audio_schema",
        "speech-direction": "_handle_speech_direction",
        "speech-cancel": "_handle_speech_cancel",
        "audio-microphone": "_handle_audio_microphone_post",
        "audio-client-diagnostic": "_handle_audio_client_diagnostic",
        "audio-take-trim": "_handle_audio_take_trim",
        "nda-draft": "_handle_nda_draft",
        "manuscript-pdf": "_handle_manuscript_pdf",
        "submission": "_handle_submission",
        "site-export": "_handle_site_export",
        "collaboration-share": "_handle_collaboration_share",
        "collaboration-live": "_handle_collaboration_live",
        "site-preflight": "_handle_site_preflight",
        "site-export-report": "_handle_site_export_report",
        "analysis-intents": "_handle_analysis_intents_save",
        "analysis-review": "_handle_analysis_review_save",
        "voice-review": "_handle_voice_review",
        "analyze": "_handle_refresh",
        "rebuild": "_handle_refresh",
        "marker-add": "_handle_marker_add",
        "marker-resolve": "_handle_marker_resolve",
        "marker-reopen": "_handle_marker_reopen",
        "marker-remove": "_handle_marker_remove",
        "marker-remove-done": "_handle_marker_remove_done",
        "excerpt": "_handle_excerpt",
        "motif-search": "_handle_motif_search",
        "research-zotero": "_handle_zotero_browse",
        "research-zotero-ingest": "_handle_zotero_capture",
        "word-bank-review": "_handle_word_bank_review",
        "settings": "_handle_settings",
        "load": "_handle_load",
        "project-create": "_handle_project_create",
        "project-open": "_handle_project_open",
        "project-backup": "_handle_project_backup",
        "project-restore": "_handle_project_restore",
        "edition-review": "_handle_edition_review",
        "research-term-profile-preview": "_handle_term_profile_preview",
        "research-init": "_handle_research_init",
        "research-ingest": "_handle_research_ingest",
        "research-image-ingest": "_handle_research_image_ingest",
        "research-passage-suggestions": "_handle_research_passage_suggestions",
        "research-character-refresh": "_handle_research_character_refresh",
        "research-dossier-image": "_handle_research_dossier_image",
        "research-media-ingest": "_handle_research_media_ingest",
        "research-dossier-media": "_handle_research_dossier_media",
        "research-search": "_handle_research_search",
        "research-place-search": "_handle_research_place_search",
        "research-dossier": "_handle_research_dossier",
        "research-dossier-from-manuscript": "_handle_research_dossier_from_manuscript",
        "research-compare": "_handle_research_compare",
        "research-claim-add": "_handle_research_claim_add",
        "research-manuscript-link": "_handle_manuscript_claim_link",
        "research-manuscript-reanchor": "_handle_manuscript_claim_reanchor",
        "research-claim-relation": "_handle_research_claim_relation_add",
        "research-evidence-link": "_handle_research_evidence_link",
        "research-decision-add": "_handle_research_decision_add",
        "research-decision-acknowledge": "_handle_research_decision_acknowledge",
        "research-record-revise": "_handle_research_record_revise",
        "research-record-prepare": "_handle_research_record_prepare",
        "research-revision-batch-prepare": "_handle_research_revision_batch_prepare",
        "research-revision-batch-apply": "_handle_research_revision_batch_apply",
        "manuscript-import-preview": "_handle_manuscript_import_preview",
        "manuscript-import-convert": "_handle_manuscript_import_convert",
    }

    #: Actions deliberately not implemented by the standalone server.
    #: They keep HTTP 501 (not 400) so embedding hosts can distinguish
    #: "known but unsupported here" from a truly unknown route.
    UNSUPPORTED_ACTIONS: ClassVar[frozenset[str]] = frozenset(
        {"export", "sync", "audit", "prune", "gdrive"}
    )

    # Serialize selection/settings commits, manuscript writes and token-bound
    # research requests. PDF composition and unbound research work remain outside.
    WORKSPACE_MUTATING_ACTIONS: ClassVar[frozenset[str]] = frozenset({
        "manuscript-edit", "manuscript-edit-discard",
        "settings", "load", "project-create", "project-open", "project-backup", "project-restore",
        "research-init",
    })

    def _run_request(self, dispatch: Callable[[], None]) -> None:
        started = time.monotonic()
        self._response_status = None
        self._response_bytes = 0
        self._workspace_wait_ms = 0
        self._request_error_id: str | None = None
        with diagnostic_scope() as request_id:
            self._request_id: str | None = request_id
            try:
                dispatch()
            except FileSizeLimitError as exc:
                if self._response_status is None:
                    self._error(str(exc), 413)
                else:
                    self.close_connection = True
            except Exception as exc:  # noqa: BLE001 - catch unexpected errors at the HTTP boundary
                stack = " → ".join(f"{Path(frame.f_code.co_filename).name}:{line}:{frame.f_code.co_name}"
                                   for frame, line in traceback.walk_tb(exc.__traceback__))
                self._request_error_id = self._request_error_id or request_id
                log_event(
                    self._log, "http_handler_failed", logging.ERROR,
                    method=self._safe_debug_method(self.command),
                    route=self._safe_debug_route(self.path),
                    error=type(exc).__name__,
                    stack=stack,
                    request_id=self._request_error_id,
                )
                if self._response_status is None:
                    self._error("Unexpected server error", 500)
                else:
                    self.close_connection = True
            finally:
                if not self._workspace_dispatched:
                    duration_ms = round((time.monotonic() - started) * 1000)
                    method = self._safe_debug_method(self.command)
                    route = self._safe_debug_route(self.path)
                    if self.debug:
                        log_event(self._log, "http_request", logging.DEBUG,
                                  method=method, route=route,
                                  status=self._response_status, response_bytes=self._response_bytes,
                                  duration_ms=duration_ms,
                                  workspace_wait_ms=self._workspace_wait_ms)
                    threshold = slow_request_ms()
                    if threshold > 0 and duration_ms >= threshold:
                        log_event(self._log, "http_slow_request", logging.WARNING,
                                  method=method, route=route,
                                  status=self._response_status, response_bytes=self._response_bytes,
                                  duration_ms=duration_ms,
                                  workspace_wait_ms=self._workspace_wait_ms)

    def do_GET(self) -> None:
        self._run_request(self._dispatch_get)

    def _dispatch_get(self) -> None:
        if not self._trusted_host():
            self._reject_untrusted_host()
            return

        path = self.path.split("?", 1)[0]
        if path == "/_desktop/handshake" and not getattr(self, "_workspace_dispatched", False):
            self._handle_desktop_handshake()
            return

        if not self._require_desktop_session():
            return

        if path == "/_healthz":
            if self._require_same_origin():
                self._ok()
            return

        registry = getattr(self.server, "workspaces", None)
        if registry is not None and not getattr(self, "_workspace_dispatched", False) and registry.dispatch(self, "GET"):
            return
        if path.startswith(METRIC_REFERENCE_PATH) and path.endswith(".html"):
            language = path[len(METRIC_REFERENCE_PATH):-5]
            if language in LANGUAGE_CODES and language != "generic":
                info = self.dashboard_info
                config = info.get("corpus_config") if info.get("manuscript_source_sha256") else None
                guide = (
                    metric_reference_document(language, config, min_chapters=info["style_min_chapters"])
                    if config is not None else metric_reference_document(language)
                )
                self._send(200, guide.encode("utf-8"), "text/html; charset=utf-8",
                           headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"})
                return
        if path in ("/", "/index.html"):
            view = self.dashboard_for_read()
            self._workspace_wait_ms = view.workspace_wait_ms
            if view.shell is None:
                labels = workspace_labels_for(view.language)
                reason = {
                    RefreshOutcome.MISSING: "status_source_missing",
                    RefreshOutcome.UNREADABLE: "status_source_unreadable",
                }.get(view.outcome, "status_refresh_failed")
                self._send(503, labels[reason].encode(), "text/plain; charset=utf-8",
                           headers={"Retry-After": "1"})
                return
            outcome = view.outcome if view.info.get("manuscript_source_sha256") else RefreshOutcome.UNKNOWN
            # Only the current native authoring workspace may request browser capture.
            allow_microphone = bool(
                view.source and view.info.get("manuscript_source_sha256")
                and not view.info.get("is_empty", True)
                and outcome in (RefreshOutcome.CURRENT, RefreshOutcome.REBUILT)
            )
            self._send_dashboard_shell(
                view.shell, freshness=outcome, language=view.language, has_source=bool(view.source),
                allow_microphone=allow_microphone,
            )
            return

        if path.startswith("/artifact/"):
            self._serve_artifact(path[len("/artifact/"):])
            return

        if (path == "/api" or path.startswith("/api/")) and not self._require_same_origin():
            return
        handler_name = self.GET_ROUTES.get(path)
        if handler_name is not None:
            handler = getattr(self, handler_name)
            # These handlers capture and recheck the selected context themselves.
            request_bound_read = handler_name in {
                "_handle_research_dossier_pdf", "_handle_manuscript_claim_review", "_handle_manuscript_terms_review",
            }
            if path.startswith("/api/research/") and not request_bound_read:
                tokens = parse_qs(urlparse(self.path).query, keep_blank_values=True).get("research_token")
                if tokens:
                    with self._workspace_lock:
                        if len(tokens) != 1:
                            self._error("Choose one selected research context token", 400)
                        elif self._research_context_matches(tokens[0]):
                            handler()
                    return
            handler()
            return

        self._json({"ok": False, "message": "Not found"}, 404)

    def _handle_diagram_library(self) -> None:
        self._send_packaged_script((DIAGRAM_LIBRARY_FILE,))

    def _handle_map_library(self) -> None:
        self._send_packaged_script((MAP_LIBRARY_FILE,))

    def _handle_teleprompter_bundle(self) -> None:
        self._send_packaged_script(TELEPROMPTER_SCRIPTS)

    def _handle_speech_bundle(self) -> None:
        self._send_packaged_script(NATIVE_AUDIO_SCRIPTS)

    def _handle_paragraph_evidence(self) -> None:
        query = self._parse_query(
            required=("view", "batch"), optional=("source_sha256",),
            non_empty=("view", "batch", "source_sha256"),
            error_message="Choose one rendered manuscript view and evidence batch",
        )
        if query is None:
            return
        stale = "The manuscript view changed; reopen it to load paragraph evidence"
        with self._workspace_lock:
            info = self.dashboard_info
            current = info.get("paragraph_evidence_view")
            batches = info.get("paragraph_evidence_batches")
            source = self.source_input
        if not current or current != query["view"]:
            self._error(stale, 409)
            return
        expected = query.get("source_sha256")
        if expected is not None and (not source or expected != info.get("manuscript_source_sha256")):
            self._error(stale, 409)
            return
        body = batches.get(query["batch"]) if batches is not None else None
        if expected is not None and source:
            try:
                content, _ = FileUtils.read_bounded_regular_bytes(
                    source, maximum=MAX_DASHBOARD_SOURCE_BYTES, nofollow=False, verify_stable=True,
                )
            except OSError:
                self._error(stale, 409)
                return
            if sha256(content).hexdigest() != expected:
                self._error(stale, 409)
                return
        with self._workspace_lock:
            still_current = self.dashboard_info.get("paragraph_evidence_view") == current and self.source_input == source
        if not still_current:
            self._error(stale, 409)
        elif body is None:
            self._error("Paragraph evidence batch not found", 404)
        else:
            self._send(200, body, "application/json; charset=utf-8")

    def _handle_audio_capture_asset(self) -> None:
        self._send(200, bundle_assets(("audio-capture.js",)).encode("utf-8"), MIME_TYPES[".js"])

    def _handle_workspace_close(self, payload: dict[str, Any]) -> None:
        registry = getattr(self.server, "workspaces", None)
        if registry is None or set(payload) != {"id"} or not isinstance(payload["id"], str):
            self._json({"ok": False, "message": "Choose an open workspace"}, 400)
            return
        if any(job["state"] in ("pending", "running") for job in self._speech_manager().overview()):
            self._json({"ok": False, "message": "Wait for audio jobs before closing workspaces"}, 409)
            return
        try:
            registry.close(payload["id"])
        except ValueError as exc:
            self._json({"ok": False, "message": str(exc)}, 409)
            return
        self._json({"ok": True})

    def _handle_desktop_handshake(self) -> None:
        session = self._desktop_session()
        if session is None:
            self._json({"ok": False, "message": "Not found"}, 404)
            return
        query = self._parse_query(
            required=("nonce",),
            optional=("next",),
            non_empty=("nonce",),
            error_message="Desktop handshake requires a single nonce",
        )
        if query is None:
            return
        try:
            destination = DesktopSession.validate_next_path(query.get("next"))
        except ValueError as exc:
            self._error(str(exc), 400)
            return
        if session.consume_handshake(query["nonce"]) is None:
            self._json({"ok": False, "message": "Invalid or expired desktop handshake"}, 403)
            return
        self._send(
            303,
            b"",
            "text/plain; charset=utf-8",
            headers={
                "Location": destination,
                "Set-Cookie": session.session_cookie_header(),
            },
        )

    def _handle_desktop_nonce(self) -> None:
        session = self._desktop_session()
        if session is None:
            self._json({"ok": False, "message": "Not found"}, 404)
            return
        if not session.is_host_secret(self.headers):
            self._json({"ok": False, "message": "Desktop host secret required"}, 403)
            return
        self._json({"ok": True, "nonce": session.issue_handshake_nonce()})

    def _handle_desktop_environment(self) -> None:
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        probe_zotero = query.get("probe_zotero", ["0"])[0] in ("1", "true")
        probe_ocr = query.get("probe_ocr", ["0"])[0] in ("1", "true")
        self._json(
            desktop_environment_summary(
                desktop_mode=self._desktop_session() is not None,
                probe_zotero=probe_zotero,
                probe_ocr=probe_ocr,
            )
        )

    def _handle_runtime(self) -> None:
        """Observe the app and actual audio workers without exposing manuscript bindings."""
        if not self._require_same_origin():
            return
        registry = getattr(self.server, "workspaces", None)
        manager = self._speech_manager()
        manager.cancel_stale()
        targets = native_worker_inventory()
        self._json({"ok": True, "schema_version": "lixity-runtime-local/1",
                    "app": {"state": "ready"}, "workspaces": registry.items() if registry else [],
                    "audio": {"targets": targets, "jobs": manager.overview()}})

    def _handle_api_index(self) -> None:
        root = self.get_research_root()
        self._json({**api_index(self.GET_ROUTES, self.POST_ROUTES,
                             manuscript_loaded=self.source_input is not None,
                             research_configured=root is not None,
                             research_store_present=bool(root and (root / "research").is_dir()),
                             language=self.language), "api_base": self.api_base})

    def _handle_research_ocr_status(self) -> None:
        probe = parse_qs(urlparse(self.path).query).get("probe", ["0"])[0] in ("1", "true")
        self._json({"ok": True, **research_api.ocr_status(probe=probe)})

    def _handle_research_record(self) -> None:
        self._handle_research_record_read(history=False)

    def _handle_research_history(self) -> None:
        self._handle_research_record_read(history=True)

    def _handle_refresh(self, _payload: dict[str, Any]) -> None:
        try:
            view = self.dashboard_for_read(force=True)
            self._workspace_wait_ms = view.workspace_wait_ms
        except FileSizeLimitError as exc:
            self._error(str(exc), 413)
            return
        except (OSError, ValueError, RuntimeError, UserWarning):
            language = self.dashboard_info.get("language_key", self.language)
            labels = workspace_labels_for(language)
            self._json({"ok": False, "message": labels["status_refresh_error"]}, 500)
            return
        action = self.path.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
        done = "Dashboard analyzed" if action == "analyze" else "Dashboard rebuilt"
        self._json({"ok": True, "message": done, "reload": True})

    def _handle_marker_add(self, payload: dict[str, Any]) -> None:
        self._handle_marker("marker-add", payload)

    def _handle_marker_resolve(self, payload: dict[str, Any]) -> None:
        self._handle_marker("marker-resolve", payload)

    def _handle_marker_reopen(self, payload: dict[str, Any]) -> None:
        self._handle_marker("marker-reopen", payload)

    def _handle_marker_remove(self, payload: dict[str, Any]) -> None:
        self._handle_marker("marker-remove", payload)

    def _handle_marker_remove_done(self, payload: dict[str, Any]) -> None:
        self._handle_marker("marker-remove-done", payload)

    def _handle_zotero_browse(self, payload: dict[str, Any]) -> None:
        self._handle_research_zotero(payload, capture=False)

    def _handle_zotero_capture(self, payload: dict[str, Any]) -> None:
        self._handle_research_zotero(payload, capture=True)

    def _serve_artifact(self, raw_name: str) -> None:
        """Read one contained output with fresh identity and optional context guards."""
        try:
            name = unquote(raw_name, errors="strict")
        except UnicodeError:
            self._json({"ok": False, "message": "Artifact not found"}, 404)
            return
        tokens = parse_qs(urlparse(self.path).query, keep_blank_values=True).get("project_token")
        if tokens is not None and (len(tokens) != 1 or not tokens[0]):
            self._json({"ok": False, "message": "Choose one current project context token"}, 400)
            return
        if not self._require_same_origin():
            return
        with self._workspace_lock:
            selected_root = self.get_author_project_root()
            root = selected_root or Path(self.workspace_root)
            source = self.source_input
            if tokens is not None and (selected_root is None or tokens[0] != project_settings_token(root, source, maximum_config_bytes=MAX_CONFIG_BYTES)):
                self._json({"ok": False, "message": "Project context changed; reopen the project view"}, 409)
                return
        try:
            target = project_artifact_path(root, name, selected_manuscript=source)
            initial = target.lstat()
            content, opened = FileUtils.read_bounded_regular_bytes(
                target, maximum=MAX_ARTIFACT_BYTES, verify_stable=True,
            )
            checked = project_artifact_path(root, name, selected_manuscript=source)
            final = checked.lstat()
            # Windows can use different ctime clocks for the path and descriptor.
            if checked != target or initial.st_ctime_ns != final.st_ctime_ns or any(
                getattr(observed, field) != getattr(final, field)
                for observed in (initial, opened)
                for field in ("st_dev", "st_ino", "st_size", "st_mtime_ns")
            ):
                raise ValueError("Artifact identity changed")
        except FileSizeLimitError:
            self._json({"ok": False, "message": "Artifact exceeds the serving limit"}, 413)
            return
        except (OSError, RuntimeError, ValueError):
            self._json({"ok": False, "message": "Artifact not found or no longer available"}, 404)
            return
        if tokens is not None:
            with self._workspace_lock:
                current_root = self.get_author_project_root()
                if current_root != root or tokens[0] != project_settings_token(current_root, self.source_input, maximum_config_bytes=MAX_CONFIG_BYTES):
                    self._json({"ok": False, "message": "Project context changed; reopen the project view"}, 409)
                    return
        ctype = MIME_TYPES.get(target.suffix.lower(), "application/octet-stream")
        headers = (
            {"Content-Security-Policy": "sandbox; default-src 'none'"}
            if target.suffix.lower() == ".html"
            else None
        )
        self._send(200, content, ctype, headers=headers)

    def do_POST(self) -> None:
        self._run_request(self._route_post)

    def _route_post(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/_desktop/nonce" and not getattr(self, "_workspace_dispatched", False):
            if not self._trusted_host():
                self._reject_untrusted_host()
                return
            self._handle_desktop_nonce()
            return

        if not self._trusted_host():
            self._reject_untrusted_host()
            return
        if not self._require_desktop_session():
            return

        registry = getattr(self.server, "workspaces", None)
        if registry is not None and not getattr(self, "_workspace_dispatched", False):
            if not self._same_origin():
                self._json({"ok": False, "message": "Untrusted request"}, 403)
                return
            if registry.dispatch(self, "POST"):
                return
        if not path.startswith("/api/"):
            self._json({"ok": False, "message": "Not found"}, 404)
            return
        if not self._require_same_origin():
            return

        action = path[len("/api/"):].strip("/")
        if action in _AUDIO_POST_ACTIONS:
            with diagnostic_scope() as identifier:
                self._audio_request = (identifier, action, time.monotonic())
                try:
                    self._dispatch_post(action)
                finally:
                    self._audio_request = None
                    self._microphone_operation = None
        else:
            self._dispatch_post(action)

    def _dispatch_post(self, action: str) -> None:
        maximum = (512 if action == "audio-client-diagnostic"
                   else 138 * 1024**2 if action == "audio-audit"
                   else MAX_REFERENCE_SET_PAYLOAD_BYTES if action == "audio-reference-set"
                   else MAX_TRIM_REQUEST_BYTES if action == "audio-take-trim"
                   else 2 * 1024**2 if action == "chapter-recording"
                   else MAX_MEDIA_PAYLOAD_BYTES if action in {"research-media-ingest", "research-dossier-media", "speech-audio-import"}
                   else MAX_IMAGE_PAYLOAD_BYTES if action in {"research-image-ingest", "research-dossier-image"}
                   else MAX_EDITOR_COMPARISON_PAYLOAD_BYTES if action == "manuscript-compare"
                   else MAX_PAYLOAD_BYTES)
        payload = self._read_json_body(maximum=maximum)
        if payload is None:
            return
        if action == "audio-microphone":
            operation = payload.get("action", "status")
            self._microphone_operation = (
                operation if isinstance(operation, str) and operation in _MICROPHONE_OPERATIONS else "unknown"
            )

        handler_name = self.POST_ROUTES.get(action)
        if handler_name is not None:
            relation_write = (action == "research-claim-relation"
                              or (action == "research-record-revise" and payload.get("kind") == "claim_relation")
                              or (action == "research-revision-batch-apply" and isinstance(payload.get("operations"), list)
                                  and any(isinstance(op, dict) and op.get("kind") == "claim_relation"
                                          for op in payload["operations"])))
            dossier_withdrawal = action == "research-dossier" and payload.get("action") == "withdraw"
            bound_research = action not in {"research-place-search", "research-passage-suggestions", "research-term-profile-preview"} and action.startswith("research-") and (
                "research_token" in payload or relation_write or dossier_withdrawal
            )
            edition_write = action == "edition-review" and payload.get("action") in EDITION_REVIEW_WRITE_ACTIONS
            if action in self.WORKSPACE_MUTATING_ACTIONS or bound_research or edition_write:
                lock_requested = time.monotonic()
                with self._workspace_lock:
                    self._workspace_wait_ms = round((time.monotonic() - lock_requested) * 1000)
                    if bound_research and not self._research_context_matches(payload.get("research_token")):
                        return
                    getattr(self, handler_name)(payload)
            else:
                getattr(self, handler_name)(payload)
            return

        if action.startswith("marker-"):
            self._handle_marker(action, payload)
            return
        if action.startswith("research-zotero"):
            self._handle_research_zotero(payload, capture=action.endswith("-ingest"))
            return
        if action in self.UNSUPPORTED_ACTIONS:
            self._json(
                {"ok": False, "message": f"Action '{action}' is not supported by the standalone server"},
                501,
            )
            return

        self._json({"ok": False, "message": f"Unknown action: {action}"}, 400)

    def _read_json_body(self, *, maximum: int = MAX_PAYLOAD_BYTES) -> dict[str, Any] | None:
        """Validate the request envelope and return the decoded JSON object.

        Responds with the appropriate 4xx status and returns ``None`` when the
        body cannot be used, so callers can simply bail out.
        """
        content_type = self.headers.get("Content-Type", "")
        if not content_type.startswith("application/json"):
            self._json({"ok": False, "message": "Content-Type application/json required"}, 415)
            return None
        if self.headers.get("Transfer-Encoding"):
            self._json({"ok": False, "message": "Transfer-Encoding not supported"}, 400)
            return None
        lengths = self.headers.get_all("Content-Length", [])
        raw_length = lengths[0].strip() if len(lengths) == 1 else ""
        if not raw_length.isascii() or not raw_length.isdecimal():
            self._json({"ok": False, "message": "Invalid Content-Length"}, 400)
            return None
        try:
            length = int(raw_length)
        except ValueError:
            self._json({"ok": False, "message": "Invalid Content-Length"}, 400)
            return None
        if not 0 <= length <= maximum:
            self._json({"ok": False, "message": "Payload too large or invalid"}, 413)
            return None

        self.connection.settimeout(15)
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Incomplete JSON body")
            payload = json.loads(body or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("JSON object required")
        except (ValueError, UnicodeError, TimeoutError):
            self._json({"ok": False, "message": "Invalid JSON body"}, 400)
            return None
        return payload

    def send_response(self, code: int, message: str | None = None) -> None:
        self._response_status = code
        super().send_response(code, message)
        request_id = getattr(self, "_request_id", None)
        if 500 <= code < 600:
            identifier = getattr(self, "_request_error_id", None) or request_id or token_hex(8)
            self._request_error_id = identifier
            self.send_header("X-Lixity-Request-Id", identifier)
            log_event(self._log, "http_server_error", logging.WARNING, request_id=identifier,
                      method=self._safe_debug_method(self.command or ""),
                      route=self._safe_debug_route(getattr(self, "path", "")), status=code)
        elif self.debug and request_id:
            self.send_header("X-Lixity-Request-Id", request_id)
        if self._audio_request is None:
            return
        identifier, route, started = self._audio_request
        self.send_header("X-Lixity-Diagnostic-Id", identifier)
        quiet = route == "speech-plan" or self._microphone_operation in ("status", "list_references")
        level = logging.WARNING if code >= 400 else logging.DEBUG if quiet else logging.INFO
        log_event(self._log, "audio_operation", level, route=route, operation=self._microphone_operation,
                  status=code, duration_ms=round((time.monotonic() - started) * 1000))

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        """Access-log only a controlled route, method and status."""
        if not self.debug:
            return
        method, _, remainder = self.requestline.partition(" ")
        path, _, _version = remainder.partition(" ")
        status = str(code) if isinstance(code, int) and 100 <= code <= 599 else "unknown"
        self._debug_log(f"{self._safe_debug_method(method)} {self._safe_debug_route(path)} {status}")

    def log_message(self, format: str, *args: Any) -> None:
        """Record HTTP transport errors without untrusted formatted arguments."""
        if not self.debug:
            return
        self._debug_log("HTTP transport message")
