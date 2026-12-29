"""Download a static reading website for the explicitly selected project."""

from __future__ import annotations

from logging import INFO, WARNING
from pathlib import Path
from secrets import token_hex
from time import perf_counter
from typing import Any

from pydantic import ValidationError

from ..collaboration import CollaborationExportRequest, prepare_share, share_bytes
from ..config import read_explicit_project_config
from ..manuscript_editions import selected_edition
from ..research.repository import ResearchConflictError
from ..site_contracts import SiteExportReport, SiteExportRequest
from ..site_export import SiteExportLimitError
from ..workspace import slugify
from ._base import ResponseMixin
from .constants import MAX_ARTIFACT_BYTES
from .middleware import format_validation_error


class SiteExportRoutesMixin(ResponseMixin):
    """Assemble an in-memory ZIP without publishing or changing project files."""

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

    def _handle_site_preflight(self, payload: dict[str, Any]) -> None:
        self._handle_site_export(payload, preflight=True)

    def _handle_site_export(self, payload: dict[str, Any], *, preflight: bool = False) -> None:
        export_id = token_hex(16)
        started = perf_counter()
        self._log.debug("Website export id=%s stage=request", export_id)
        try:
            request = SiteExportRequest.model_validate(payload)
        except ValidationError as exc:
            self._log.warning("Website export id=%s stage=validation_failed", export_id)
            self._error(format_validation_error(exc), 400)
            return
        self._log.debug("Website export id=%s stage=validated mode=%s research=%s source_files=%s cap=%s",
                        export_id, request.mode, request.include_research,
                        request.include_source_files, request.max_chapter)
        ctx = self._capture_manuscript_context(
            request.project_token,
            require_readable=True,
            stale_message="The selected project changed; reload before downloading",
        )
        if ctx is None:
            self._log.warning("Website export id=%s stage=context_changed", export_id)
            return
        try:
            with self._workspace_lock:
                research_root = self.get_research_root()
                if (request.include_research and research_root is not None
                        and research_root.resolve() != Path(ctx.root).resolve()):
                    raise ValueError("The selected research belongs to another project; open that project before exporting it")

            from ..site_export import prepare_site

            edition = selected_edition(Path(ctx.root), ctx.source, read_explicit_project_config(ctx.root))
            bundle = prepare_site(
                ctx.root, manuscript=ctx.source, language=ctx.language, title=ctx.title, thresholds=ctx.thresholds,
                **ctx.analysis_overrides,
                expected_source_sha256=request.expected_source_sha256,
                **request.export_options().model_dump(exclude_defaults=True),
            )
            report = bundle.preflight() if preflight else None
            content = b"" if preflight else bundle.to_zip()
            if (report["sizes"]["zip_bytes"] if report is not None else len(content)) > MAX_ARTIFACT_BYTES:
                self._log.warning("Website export id=%s stage=download_limit", export_id)
                self._error("Website ZIP exceeds the download limit; use export-site to a local directory", 413)
                return
        except SiteExportLimitError as exc:
            self._log.warning("Website export id=%s stage=preparation_limit category=%s", export_id,
                              exc.diagnostic["limit"])
            self._error(str(exc), 413, extra={"preflight": exc.diagnostic})
            return
        except ResearchConflictError as exc:
            self._error(str(exc), 409)
            return
        except (OSError, ValueError, RuntimeError) as exc:
            self._log.warning("Website export id=%s stage=preparation_failed error=%s errno=%s",
                              export_id, type(exc).__name__, exc.errno if isinstance(exc, OSError) else None)
            self._error(str(exc), 400)
            return
        if not self._manuscript_context_still_current(
            ctx, stale_message="The selected project changed; reload before downloading"
        ):
            self._log.warning("Website export id=%s stage=context_changed", export_id)
            return
        if preflight:
            self._log.debug("Website export id=%s stage=preflight_prepared duration_ms=%d",
                            export_id, round((perf_counter() - started) * 1000))
            self._ok({"preflight": report})
            return
        suffix = "-" + edition["language"] if edition else ""
        filename = slugify(bundle.manifest["project"]["title"]) + suffix + "-reading-website.zip"
        sent = self._send(200, content, "application/zip",
                          headers={"Content-Disposition": f'attachment; filename="{filename}"',
                                   "X-Lixity-Export-ID": export_id})
        self._log.log(INFO if sent else WARNING, "Website export id=%s stage=%s bytes=%d duration_ms=%d",
                      export_id, "body_written" if sent else "client_disconnected",
                      len(content), round((perf_counter() - started) * 1000))

    def _handle_site_export_report(self, payload: dict[str, Any]) -> None:
        report = self._validate_model(
            SiteExportReport, payload, error_message="Invalid export receipt"
        )
        if report is None:
            return
        self._log.log(WARNING if report.error_name or report.stage == "profiles_invalid" else INFO,
                      "Website export browser receipt id=%s stage=%s error=%s profiles=%s http_status=%s",
                      report.export_id or "none", report.stage, report.error_name or "none",
                      report.profile_count, report.http_status)
        self._ok()
