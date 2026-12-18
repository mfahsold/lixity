"""Native PDF downloads for manuscripts and saved research dossiers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .. import pdf_export
from ..io import FileUtils
from ..pdf_document import PdfError, SampleLengthError
from ..research.dossier_pdf import compose_dossier_pdf
from ..research.models import Reference
from ..submissions import Activity, EditionProof, Requirements, ReviewTasks, SubmissionHistory
from ..workspace import slugify
from ..workspace_labels import workspace_labels_for
from ._base import ResponseMixin
from .constants import MAX_DASHBOARD_SOURCE_BYTES
from .middleware import SelectedManuscriptContext, load_selected_project_config
from .pdf_context import manuscript_pdf_token

DOSSIER_PDF_PATH = "/api/research/dossier-pdf"


def _manuscript_bytes(
    ctx: SelectedManuscriptContext, text: str, layout: str, sample: int | None, identity: dict[str, Any],
) -> bytes:
    return pdf_export.compose_pdf(
        text, manuscript=ctx.source, layout=layout, language=ctx.language,
        project_config={**identity, **ctx.analysis_overrides}, title=ctx.title, identity_config=identity,
        thresholds=ctx.thresholds, require_prose=True, sample_pages=sample,
    )


def _attachment_pdf(language: str, part: str, text: str | None) -> bytes | None:
    if text is None:
        return None
    return pdf_export.compose_pdf(
        text, manuscript=f"{part}.md", layout="document",
        title=workspace_labels_for(language)[f"submission_{part}"], language=language, require_prose=True,
    )


class PdfRoutesMixin(ResponseMixin):
    """Compose selected documents in memory and download their PDF bytes."""

    def _handle_manuscript_pdf(self, payload: dict[str, Any]) -> None:
        layout, expected_token = payload.get("layout"), payload.get("project_token")
        sample = payload.get("sample_pages")
        fields = {"layout", "project_token"}
        if "sample_pages" in payload:
            fields.update(("sample_pages", "source_sha256"))
            digest = payload.get("source_sha256")
            if (type(sample) is not int or sample < 1 or layout != "sheet"
                    or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
                self._error("A sheet sample requires a positive page count and the displayed source digest", 400)
                return
        if (set(payload) != fields
                or layout not in pdf_export.PDF_LAYOUTS
                or not isinstance(expected_token, str)
                or not re.fullmatch(r"[0-9a-f]{64}", expected_token)):
            self._error("A PDF layout and selected project token are required", 400)
            return

        ctx = self._capture_manuscript_context(
            expected_token,
            require_readable=True,
            stale_message="The selected project changed; reload before downloading",
        )
        if ctx is None:
            return

        try:
            with self._workspace_lock:
                if sample is None:
                    text = FileUtils.read_file(ctx.source)
                else:
                    text, revision = FileUtils.read_source_snapshot(ctx.source)
                    if revision != payload["source_sha256"]:
                        self._error("Reload the changed manuscript before sampling", 409)
                        return
                if not text.strip():
                    raise ValueError("The selected manuscript is empty")
                identity = load_selected_project_config(
                    ctx.source,
                    project_root=ctx.root,
                    strict_warnings=True,
                )
            content = _manuscript_bytes(ctx, text, layout, sample, identity)
        except SampleLengthError as exc:
            self._error(str(exc), 400, error_code="sample_too_long")
            return
        except (OSError, ValueError, RuntimeError, PdfError, UserWarning) as exc:
            self._error(str(exc), 400)
            return

        if not self._manuscript_context_still_current(
            ctx, stale_message="The selected project changed; reload before downloading"
        ):
            return
        filename = f"{slugify(Path(ctx.source).stem)}-{layout}.pdf"
        if sample is not None:
            filename = f"manuscript-sample-{sample}.pdf"
        self._send_pdf(content, filename)

    def _handle_submission_preview(self) -> None:
        query = self._parse_query(
            required=("id", "part", "project_token"), error_message="Choose one submission document",
        )
        if query is not None:
            self._handle_submission({**query, "action": "download"}, inline=True)

    def _handle_submission(self, payload: dict[str, Any], *, inline: bool = False) -> None:
        token = payload.get("project_token")
        if not isinstance(token, str) or not re.fullmatch(r"[a-f0-9]{64}", token):
            self._error("Select a project before preparing a submission", 400)
            return
        ctx = self._capture_manuscript_context(token)
        if ctx is None:
            return
        try:
            history = SubmissionHistory(Path(ctx.root), Path(ctx.source))
            fields = set(payload) - {"project_token", "action"}
            if payload.get("action") == "history" and not fields:
                entries, more = history.entries()
                if self._manuscript_context_still_current(ctx):
                    self._json({"ok": True, "entries": entries, "more": more})
            elif payload.get("action") in ("proof_lookup", "proof_save", "proof_summary", "proof_compare", "proof_tasks"):
                self._edition_proof(ctx, history, payload, fields)
            elif payload.get("action") == "activity":
                self._submission_activity(ctx, history, payload, fields)
            elif payload.get("action") == "download" and fields == {"id", "part"}:
                key, part = payload["id"], payload["part"]
                if not isinstance(key, str) or not isinstance(part, str):
                    raise ValueError("Invalid submission document")
                data = history.download(key, part)
                if self._manuscript_context_still_current(ctx):
                    self._send_pdf(data, f"{part}-{key[:12]}.pdf", inline=inline)
            elif payload.get("action") == "prepare" and fields - {"bio"} == {"requirements", "source_sha256", "synopsis"}:
                self._prepare_submission(ctx, history, payload)
            else:
                self._error("Unknown submission request", 400)
        except SampleLengthError as exc:
            self._error(str(exc), 400, error_code="sample_too_long")
        except (OSError, ValueError, RuntimeError, PdfError, UserWarning):
            self._error("Check the submission details, documents and local project storage", 400)

    def _edition_proof(
        self, ctx: SelectedManuscriptContext, history: SubmissionHistory, payload: dict[str, Any], fields: set[str],
    ) -> None:
        action = payload["action"]
        key = {"proof_summary": "source_sha256", "proof_tasks": "review"}.get(action, "proof")
        if fields != {key}:
            raise ValueError("Invalid edition proof request")
        tasks = ReviewTasks.model_validate(payload[key]) if key == "review" else None
        proof = EditionProof.model_validate(payload[key]) if key == "proof" else None
        revision = tasks.source_sha256 if tasks else proof.source_sha256 if proof else payload[key]
        with self._workspace_lock:
            if not self._manuscript_context_still_current(ctx):
                return
            if FileUtils.read_source_snapshot(ctx.source, maximum=MAX_DASHBOARD_SOURCE_BYTES)[1] != revision:
                self._error("The manuscript changed during review", 409)
                return
            def receipt_token(*, legacy: bool) -> str:
                return manuscript_pdf_token(
                    ctx.source, project_root=ctx.root, language=ctx.language, title=ctx.title,
                    thresholds=ctx.thresholds, portable_receipt=True, legacy_portable=legacy,
                )

            identity = receipt_token(legacy=False)
            previous = receipt_token(legacy=True)
            if tasks:
                self._json({"ok": True, **history.review_tasks(tasks, identity, previous, ctx.token)})
                return
            if proof is None or action == "proof_compare":
                review = history.proof_review(revision, {identity, previous, ctx.token}, proof)
                self._json({"ok": True, **review})
                return
            save = action == "proof_save"
            found = history.edition_proof(proof, identity, save=save)
            if not found:
                # Older receipts used raw configuration bytes or the absolute selection token.
                found = any(history.edition_proof(proof, token, save=False) for token in (previous, ctx.token))
        self._json({"ok": True, "found": found})

    def _submission_activity(
        self, ctx: SelectedManuscriptContext, history: SubmissionHistory, payload: dict[str, Any], fields: set[str],
    ) -> None:
        key = payload.get("id")
        if not isinstance(key, str):
            raise ValueError("Invalid submission identifier")
        with self._workspace_lock:
            if not self._manuscript_context_still_current(ctx):
                return
            if fields == {"id", "event"}:
                history.record(key, Activity.model_validate(payload["event"]))
            elif fields == {"id", "remove"} and isinstance(payload["remove"], str):
                history.remove_activity(key, payload["remove"])
            elif fields != {"id"}:
                raise ValueError("Invalid submission activity")
            events = history.activity(key)
        self._json({"ok": True, "events": events})

    def _prepare_submission(
        self, ctx: SelectedManuscriptContext, history: SubmissionHistory, payload: dict[str, Any],
    ) -> None:
        if not isinstance(payload["source_sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", payload["source_sha256"]):
            raise ValueError("Invalid source revision")
        requirements = Requirements.model_validate(payload["requirements"])
        synopsis = payload["synopsis"]
        if synopsis is None and requirements.synopsis_required:
            raise ValueError("Missing synopsis")
        bio = payload.get("bio")
        for value, limit in ((synopsis, 100_000), (bio, 5_000)):
            if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > limit):
                raise ValueError("Invalid submission text")
        text, revision = FileUtils.read_source_snapshot(ctx.source, maximum=MAX_DASHBOARD_SOURCE_BYTES)
        if revision != payload["source_sha256"]:
            self._error("Reload the changed manuscript before preparing a submission", 409)
            return
        identity = load_selected_project_config(ctx.source, project_root=ctx.root, strict_warnings=True)
        sample = _manuscript_bytes(ctx, text, "sheet", requirements.pages, identity)
        summary = _attachment_pdf(ctx.language, "synopsis", synopsis)
        biography = _attachment_pdf(ctx.language, "bio", bio)
        with self._workspace_lock:
            if not self._manuscript_context_still_current(ctx):
                return
            if FileUtils.read_source_snapshot(ctx.source, maximum=MAX_DASHBOARD_SOURCE_BYTES)[1] != revision:
                self._error("The manuscript changed during preparation", 409)
                return
            key = history.retain(requirements, revision, ctx.token, sample, summary, biography)
        self._json({"ok": True, "id": key})

    def _handle_research_dossier_pdf(self) -> None:
        query = self._parse_query(required=("id", "revision", "research_token"))
        if query is None:
            return
        try:
            revision = int(query["revision"])
        except ValueError:
            self._error("Revision must be a positive integer", 400)
            return
        ref = self._validate_model(Reference, {"id": query["id"], "revision": revision})
        if ref is None:
            return
        token = query["research_token"]
        with self._workspace_lock:
            if not self._research_context_matches(token):
                return
            root = self._require_research_root()
            if root is None:
                return
            root = root.resolve()
        try:
            result = compose_dossier_pdf(root, ref)
        except (OSError, ValueError, RuntimeError, PdfError, UserWarning) as exc:
            self._research_error(exc)
            return
        with self._workspace_lock:
            if not self._research_context_matches(token):
                return
            registry = getattr(self.server, "workspaces", None)
            if registry is not None and not registry.contains(type(self)):
                self._error("Workspace expired; reopen the project from the app home.", 410, error_code="stale-context")
                return
        if result is None:
            self._error("Dossier revision unavailable", 404)
            return
        title, content = result
        self._send_pdf(content, f"{slugify(title, fallback='dossier')[:120]}-v{ref.revision}.pdf")

    def _send_pdf(self, content: bytes, filename: str, *, inline: bool = False) -> None:
        disposition = "inline" if inline else "attachment"
        headers = {"Content-Disposition": f'{disposition}; filename="{filename}"'}
        if inline:
            headers["Content-Security-Policy"] = "frame-ancestors 'self'"
            headers["X-Frame-Options"] = "SAMEORIGIN"
        self._send(200, content, "application/pdf", headers=headers)
