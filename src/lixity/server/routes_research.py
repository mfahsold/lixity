"""Research archive routes: sources, dossiers, claims, evidence, decisions, search.

Every handler delegates the domain work to :mod:`lixity.research.api`; this
module owns only request parsing, response envelopes and the explicit HTTP status
mapping. Storage, revisions and retention rules live in the research package.
"""

from __future__ import annotations

import base64
import binascii
import contextlib
import os
import re
import stat
import tempfile
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import parse_qs, urlparse

from pydantic import Field

from ..io import FileUtils
from ..research import api as research_api
from ..research.character_evidence import (
    CharacterEvidenceChanged,
    character_dossier_text,
    character_evidence,
)
from ..research.dossier_analysis import prepare_character_analysis
from ..research.dossier_metrics import DossierMetricsSource
from ..research.dossiers import (
    DRAFT_CONFIRMATION_ERROR,
    generated_character_binding,
    read_dossier_manuscript,
)
from ..research.limits import (
    MAX_DOSSIER_BODY_CHARS,
    MAX_IMAGE_BYTES,
    MAX_PDF_BYTES,
    MAX_SOURCE_BYTES,
)
from ..research.manuscript_drafts import DRAFT_KIND_CHOICES, DRAFT_KINDS, DraftKind
from ..research.media import MEDIA_TYPES
from ..research.models import (
    CLAIM_RELATION_OPTIONS,
    Digest,
    Reference,
    Source,
    SourceVersion,
    StrictModel,
)
from ..research.repository import Repository, ResearchConflictError, ResearchError
from ..research.timeline import TIMELINE_MODES, TimelineMode
from ..terms import parse_terms
from ._base import ResponseMixin
from .middleware import load_selected_project_config
from .pdf_context import manuscript_pdf_token

RESEARCH_RECORD_KINDS = frozenset(("dossier", "claim", "evidence_link", "decision", "claim_relation", "manuscript_claim_link"))


class CharacterRefreshRequest(StrictModel):
    project_token: Digest
    research_token: Digest
    dossier_id: str
    source_sha256: Digest
    expected_preview_sha256: Digest | None = None


class PassageSuggestionsRequest(StrictModel):
    project_token: Digest
    research_token: Digest
    source_sha256: Digest
    start_line: int = Field(ge=1)
    end_line: int | None = Field(default=None, ge=1)
    kind: Literal["character", "location", "relocation"]
    model: str = Field(min_length=1, max_length=160)


class ResearchRoutesMixin(ResponseMixin):
    """Handlers for the explicit-project research workspace."""

    def _handle_research_place_search(self, payload: dict[str, Any]) -> None:
        from ..local_providers import LocalProviderError, local_provider, search_places

        if set(payload) != {"research_token", "query"}:
            self._error("Supply a research context and a place name", 400)
            return
        if not self._research_context_matches(payload["research_token"]):
            return
        try:
            provider = local_provider("tachyon")
            if provider is None:
                self._error("Tachyon is not configured for this installation", 503, error_code="place-search-unavailable")
                return
            results = search_places(provider, payload["query"], self.language)
        except LocalProviderError as exc:
            self._error(str(exc), 503, error_code="place-search-unavailable")
            return
        except ValueError as exc:
            self._error(str(exc), 400)
            return
        if self._research_context_matches(payload["research_token"]):
            self._json({"ok": True, "snapshot": provider.snapshot, "results": results})

    def _research_manuscript_settings(self, root: Path) -> dict[str, Any]:
        """Use the selected author root for manuscript-backed research."""
        return load_selected_project_config(
            self.source_input, project_root=self.get_author_project_root() or root,
            strict_warnings=True, overrides=self.project_open_overrides,
        )

    def _handle_research_timeline(self) -> None:
        root = self._require_research_root()
        if root is None:
            return
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        modes = query.get("mode", ["calendar"])
        if len(query.get("dossier_id", [])) > 1 or len(modes) != 1 or modes[0] not in TIMELINE_MODES:
            self._json({"ok": False, "message": "Choose one dossier and calendar, story or reading mode"}, 400)
            return
        mode = cast(TimelineMode, modes[0])
        dossier_id = query.get("dossier_id", [None])[0]
        try:
            if mode != "reading":
                self._json({"ok": True, **research_api.timeline(root, dossier_id=dossier_id, mode=mode)})
                return
            with self._workspace_lock:
                if self.get_research_root() != root:
                    raise ResearchConflictError("Selected research project changed; refresh before continuing")
                context = self._capture_manuscript_context(require_readable=False) if self.source_input else None
                settings = self._research_manuscript_settings(root) if context else {}
            data = research_api.timeline(
                root, dossier_id=dossier_id, mode=mode,
                manuscript=context.source if context else None, language=context.language if context else None,
                project_config=settings,
            )
            with self._workspace_lock:
                if self.get_research_root() != root or (context is None and self.source_input):
                    raise ResearchConflictError("Selected research project changed; refresh before continuing")
                if context is not None and not self._manuscript_context_still_current(
                    context, stale_message="The selected manuscript changed. Reopen the timeline.",
                ):
                    return
                self._json({"ok": True, **data})
        except (ResearchError, OSError, ValueError, TypeError) as exc:
            self._research_error(exc)

    def _handle_research_manuscript_dossier_drafts(self) -> None:
        root = self._require_research_root()
        if root is None:
            return
        manuscript = self.source_input
        if not manuscript:
            self._json({"ok": False, "message": "No manuscript loaded"}, 400)
            return
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        kind_raw = query.get("kind", ["all"])[0]
        if kind_raw not in DRAFT_KINDS:
            self._error(f"kind must be {DRAFT_KIND_CHOICES}", 400)
            return
        exclude_existing = query.get("include_existing", ["0"])[0] not in ("1", "true")
        try:
            data = research_api.manuscript_dossier_drafts(
                root,
                manuscript,
                language=query.get("language", [None])[0] or self.language,
                kind=cast(DraftKind, kind_raw),
                exclude_existing=exclude_existing,
                settings_root=self.get_author_project_root(),
            )
            self._json({"ok": True, **data})
        except (ResearchError, OSError, ValueError, TypeError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_passage_suggestions(self, payload: dict[str, Any]) -> None:
        from ..local_providers import local_provider
        from ..research.passage_suggestions import passage_suggestions

        request = self._validate_model(PassageSuggestionsRequest, payload)
        if request is None:
            return
        with self._workspace_lock:
            ctx = self._capture_manuscript_context(request.project_token)
            if ctx is None or not self._research_context_matches(request.research_token):
                return
            if (not ctx.root or request.source_sha256 != ctx.info.get("manuscript_source_sha256")):
                self._error("The selected manuscript changed; reopen the passage before requesting suggestions", 409)
                return
        try:
            provider = local_provider("ollama")
            result = passage_suggestions(
                ctx.root, ctx.source, start_line=request.start_line, end_line=request.end_line,
                kind=request.kind, model=request.model, port=provider.port if provider else 11434,
                language=ctx.language, expected_source_sha256=request.source_sha256,
            )
            with self._workspace_lock:
                if not self._manuscript_context_still_current(ctx) or not self._research_context_matches(
                    request.research_token
                ):
                    return
                if FileUtils.read_source_snapshot(str(ctx.source))[1] != request.source_sha256:
                    raise ResearchConflictError("The manuscript changed while suggestions were being prepared")
                self._ok(result)
        except (ResearchError, ValueError, OSError) as error:
            self._research_error(error)

    def _handle_research_character_refresh(self, payload: dict[str, Any]) -> None:
        request = self._validate_model(CharacterRefreshRequest, payload)
        if request is None:
            return
        with self._workspace_lock:
            ctx = self._capture_manuscript_context(request.project_token)
            if ctx is None or not self._research_context_matches(request.research_token):
                return
            try:
                root = self._require_research_root()
                if root is None:
                    return
                if Path(root).resolve() != Path(ctx.root).resolve():
                    raise ValueError("Choose a dossier in the selected manuscript project")
                if (request.source_sha256 != ctx.info.get("manuscript_source_sha256")
                        or FileUtils.read_source_snapshot(str(ctx.source))[1] != request.source_sha256):
                    raise ResearchConflictError("The selected manuscript changed; refresh before reviewing")
                result = research_api.refresh_character_dossier(
                    root, ctx.source, request.dossier_id, language=ctx.language,
                    expected_preview_sha256=request.expected_preview_sha256,
                )
                if request.expected_preview_sha256 is None and result["source_sha256"] != request.source_sha256:
                    raise ResearchConflictError("The selected manuscript changed; refresh before reviewing")
                self._ok(result)
            except (ResearchError, ValueError, OSError) as error:
                self._research_error(error)

    def _handle_research_dossier_character(self) -> None:
        query = self._parse_query(
            required=("id", "research_token"), optional=("chapter", "offset", "analysis_sha256", "format", "prepare"),
            non_empty=("id", "research_token", "chapter", "offset", "analysis_sha256", "format", "prepare"),
            error_message="Choose one dossier and optionally a chapter and page or the Markdown format",
        )
        if query is None:
            return
        root = self._require_research_root()
        source = self.source_input
        manuscript_root = self.get_author_project_root()
        if root is None:
            return
        if source is None or manuscript_root is None:
            self._error("No manuscript is selected for the dossier", 404)
            return
        try:
            markdown = "format" in query
            if markdown and (query["format"] != "markdown" or {"chapter", "offset", "analysis_sha256"} & query.keys()):
                raise ValueError("Choose the Markdown format without chapter and page filters")
            prepare = "prepare" in query
            if prepare and (not markdown or query["prepare"] != "1"):
                raise ValueError("Choose the Markdown format to prepare a revision")
            for key in ("chapter", "offset"):
                if key in query and (not re.fullmatch(r"[0-9]{1,9}", query[key])):
                    raise ValueError("Choose a valid chapter and page")
            chapter = int(query["chapter"]) if "chapter" in query else None
            offset = int(query.get("offset", "0"))
            expected = query.get("analysis_sha256")
            if (expected is None and offset) or (expected is not None and not re.fullmatch(r"[0-9a-f]{64}", expected)):
                raise ValueError("Choose an accepted character analysis before paging")
            binding = generated_character_binding(root, query["id"])
            if binding is None:
                self._error("No generated character binding is available for this dossier", 404)
                return
            dossier, name, record = binding
            project_id = dossier["project_id"]
            text, source_sha, settings = read_dossier_manuscript(source, manuscript_root)
            if markdown:
                proposal = character_dossier_text(text, source_sha, character=name, language=self.language, settings=settings)
                if not proposal["passage_count"]:
                    self._json({"ok": False, "code": "character-dossier-empty",
                                "message": "No matching passages in the selected manuscript"}, 404)
                    return
                staged_body = prepare_character_analysis(record.body, proposal["body"], record.language) if prepare else None
                if len(staged_body if staged_body is not None else proposal["body"]) > MAX_DOSSIER_BODY_CHARS:
                    self._json({"ok": False, "code": "character-dossier-too-large",
                                "message": "The complete character analysis exceeds the dossier text limit"}, 413)
                    return
                if staged_body is not None:
                    proposal["staged_body"] = staged_body
                self._json({"ok": True, "project_id": project_id, "existing_dossier": dossier,
                            "max_body_chars": MAX_DOSSIER_BODY_CHARS, **proposal})
                return
            data = character_evidence(text, source_sha, character=name, language=self.language, settings=settings,
                                      chapter=chapter, offset=offset, expected_analysis_sha256=expected)
            self._json({"ok": True, "project_id": project_id, **data})
        except CharacterEvidenceChanged as exc:
            self._error(str(exc), 409)
        except (ResearchError, OSError, ValueError, TypeError) as exc:
            self._error(str(exc), 400)

    def _handle_research_dossier_from_manuscript(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root()
        if root is None:
            return
        manuscript = payload.get("manuscript") or self.source_input
        if not manuscript:
            self._json({"ok": False, "message": "No manuscript loaded"}, 400)
            return
        draft_id = str(payload.get("draft_id") or "").strip() or None
        kind_raw = str(payload.get("kind") or "character")
        if kind_raw not in DRAFT_KINDS:
            self._error(f"kind must be {DRAFT_KIND_CHOICES}", 400)
            return
        preview_sha256 = payload.get("preview_sha256")
        if "preview_sha256" in payload and not isinstance(preview_sha256, str):
            self._error(DRAFT_CONFIRMATION_ERROR, 400)
            return
        project_id = payload.get("project_id")
        if project_id is not None and not isinstance(project_id, str):
            self._error("A selected research project ID is required", 400)
            return
        language = str(payload.get("language") or "").strip() or self.language
        actor = str(payload.get("actor") or "local-author").strip() or "local-author"
        try:
            res = research_api.create_dossier_from_manuscript(
                root,
                manuscript,
                draft_id=draft_id,
                kind=cast(DraftKind, kind_raw),
                language=language,
                actor=actor,
                preview_sha256=preview_sha256,
                expected_project_id=project_id,
                settings_root=self.get_author_project_root(),
            )
            self._json({"ok": True, **res})
        except ResearchConflictError as exc:
            self._json({"ok": False, "code": "stale-draft", "message": str(exc)}, 409)
        except (ResearchError, OSError, ValueError, TypeError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_claim_relations(self) -> None:
        root = self._require_research_root()
        if root is None:
            return
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        retracted = query.get("include_retracted", ["false"])
        if len(query.get("claim_id", [])) > 1 or len(retracted) != 1 or retracted[0] not in ("true", "false"):
            self._json({"ok": False, "message": "Choose one claim and include_retracted=true|false"}, 400)
            return
        try:
            data = research_api.list_claim_relations(root, claim_id=query.get("claim_id", [None])[0],
                                                     include_retracted=retracted[0] == "true")
            self._json({"ok": True, **data})
        except (ResearchError, OSError, ValueError, TypeError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_claim_relation_add(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root()
        if root is None:
            return
        allowed = {"project_id", "research_token", "expected_snapshot", "from_claim_id", "to_claim_id",
                   "from_claim_revision", "to_claim_revision", "relation", "rationale", "actor"}
        if (set(payload) - allowed or any(not isinstance(payload.get(key), str) or not payload[key].strip()
                                         for key in ("project_id", "from_claim_id", "to_claim_id"))
                or not isinstance(payload.get("expected_snapshot"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", payload["expected_snapshot"])
                or any(type(payload.get(key)) is not int or payload[key] < 1
                       for key in ("from_claim_revision", "to_claim_revision"))
                or payload.get("relation", "causes") not in CLAIM_RELATION_OPTIONS
                or (payload.get("rationale") is not None and not isinstance(payload["rationale"], str))
                or not isinstance(payload.get("actor", "local-author"), str)
                or not payload.get("actor", "local-author").strip()):
            self._json({"ok": False, "message": "Review two claims, their versions and the archive snapshot before saving"}, 400)
            return
        try:
            data = research_api.create_claim_relation(
                root, payload["from_claim_id"], payload["to_claim_id"],
                from_claim_revision=payload["from_claim_revision"], to_claim_revision=payload["to_claim_revision"],
                expected_snapshot=payload["expected_snapshot"], expected_project_id=payload["project_id"],
                relation=payload.get("relation", "causes"), rationale=payload.get("rationale"),
                actor=payload.get("actor", "local-author"),
            )
            self._json({"ok": True, **data})
        except (ResearchError, OSError, ValueError, TypeError) as exc:
            self._research_error(exc)

    def _handle_research_images(self) -> None:
        root = self._require_research_root()
        if root is None:
            return
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        dossier_id = query.get("dossier_id", [None])[0]
        try:
            limit = int(query.get("limit", ["100"])[0])
            offset = int(query.get("offset", ["0"])[0])
        except (ValueError, TypeError):
            self._json({"ok": False, "message": "Invalid limit or offset"}, 400)
            return
        missing_provenance = query.get("missing_provenance", ["false"])[0].lower() in ("true", "1")
        try:
            result = research_api.list_dossier_images(
                root,
                dossier_id=dossier_id,
                limit=limit,
                offset=offset,
                missing_provenance=missing_provenance,
            )
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError, TypeError) as exc:
            self._research_error(exc)

    def _handle_research_media(self) -> None:
        self._handle_research_image(media=True)

    def _stream_media_range(
        self,
        root: Path,
        *,
        project_id: str,
        source_id: str,
        version_id: str,
        requested: str,
    ) -> None:
        repository = Repository(root)
        snapshot = repository.snapshot()
        if project_id != snapshot.project.id:
            raise ResearchError("Image project does not match the selected research project")
        try:
            source = snapshot.get(Reference(id=source_id), Source)
            version = snapshot.get(Reference(id=version_id), SourceVersion)
        except ValueError as exc:
            raise ResearchError(str(exc)) from None
        if version.source_ref.id != source.id:
            raise ResearchError("Image source version does not belong to the requested source")
        if version.blob.media_type not in MEDIA_TYPES:
            raise ResearchError("Requested source version is not retained PDF/video media")
        length = version.blob.byte_length
        if type(length) is not int or not 0 <= length <= MAX_PDF_BYTES:
            raise ResearchError("Invalid research blob length")
        blob_path = repository.safe(repository.data / "blobs" / version.blob.sha256)
        headers: dict[str, str] = {
            "Cross-Origin-Resource-Policy": "same-origin",
            "Accept-Ranges": "bytes",
        }
        if version.blob.media_type == "application/pdf":
            headers["Content-Disposition"] = 'attachment; filename="document.pdf"'
            headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
        matched = re.fullmatch(r"bytes=(\d{0,12})-(\d{0,12})", requested)
        if not matched or not any(matched.groups()):
            self._send(
                416,
                b"",
                version.blob.media_type,
                headers={**headers, "Content-Range": f"bytes */{length}"},
            )
            return
        first, last = matched.groups()
        start = int(first) if first else max(0, length - int(last))
        end = min(length - 1, int(last)) if first and last else length - 1
        if start >= length or start > end or (not first and int(last) == 0):
            self._send(
                416,
                b"",
                version.blob.media_type,
                headers={**headers, "Content-Range": f"bytes */{length}"},
            )
            return
        flags = (
            os.O_RDONLY
            | getattr(os, "O_NONBLOCK", 0)
            | getattr(os, "O_BINARY", 0)
            | getattr(os, "O_NOFOLLOW", 0)
        )
        fd = os.open(blob_path, flags)
        descriptor: int | None = fd
        try:
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode) or opened.st_size != length:
                raise ResearchError("Research blob length mismatch")
            with os.fdopen(fd, "rb") as stream:
                descriptor = None
                stream.seek(start)
                headers["Content-Range"] = f"bytes {start}-{end}/{length}"
                self._send_stream(
                    206,
                    stream,
                    end - start + 1,
                    version.blob.media_type,
                    headers=headers,
                )
        finally:
            if descriptor is not None:
                os.close(descriptor)

    def _handle_research_image(self, *, media: bool = False) -> None:
        if not self._require_same_origin("Cross-origin image request forbidden"):
            return
        root = self._require_research_root()
        if root is None:
            return
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        if any(len(query.get(name, [])) != 1 for name in ("project_id", "source_id", "version_id")):
            self._json({"ok": False, "message": "An explicit project, source and version are required"}, 400)
            return
        try:
            requested = self.headers.get("Range") if media else None
            if media and requested:
                self._stream_media_range(
                    root,
                    project_id=query["project_id"][0],
                    source_id=query["source_id"][0],
                    version_id=query["version_id"][0],
                    requested=requested,
                )
                return
            read = research_api.read_media if media else research_api.read_image
            result = read(root, project_id=query["project_id"][0],
                                              source_id=query["source_id"][0], version_id=query["version_id"][0])
            content = result["content"]
            headers = {"Cross-Origin-Resource-Policy": "same-origin"}
            if media:
                headers["Accept-Ranges"] = "bytes"
                if result["media_type"] == "application/pdf":
                    headers["Content-Disposition"] = 'attachment; filename="document.pdf"'
                    headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
            self._send(200, content, result["media_type"], headers=headers)
        except (ResearchError, OSError, ValueError) as exc:
            self._log.warning("Retained media read stage=failed error=%s", type(exc).__name__)
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_image_ingest(self, payload: dict[str, Any]) -> None:
        self._handle_research_image_write(payload, attach=False)

    def _handle_research_dossier_image(self, payload: dict[str, Any]) -> None:
        self._handle_research_image_write(payload, attach=True)

    def _handle_research_media_ingest(self, payload: dict[str, Any]) -> None:
        self._handle_research_image_write(payload, attach=False, media=True)

    def _handle_research_dossier_media(self, payload: dict[str, Any]) -> None:
        self._handle_research_image_write(payload, attach=True, media=True)

    def _handle_research_image_write(self, payload: dict[str, Any], *, attach: bool, media: bool = False) -> None:
        category = "Media" if media else "Image"
        self._log.info("%s capture stage=request attach=%s", category, attach)
        root = self._require_research_root()
        if root is None:
            self._log.warning("%s capture stage=rejected reason=research_unavailable", category)
            return
        try:
            from ..research.repository import Repository
            snapshot = Repository(root).snapshot()
            if payload.get("project_id") != snapshot.project.id:
                raise ResearchError("Image project does not match the selected research project")
            if payload.get("allow_retention") is not True:
                raise ResearchError("Explicit retention permission is required (allow_retention: true)")
            encoded = payload.get("content_base64")
            filename = payload.get("filename")
            if (not isinstance(filename, str) or not 1 <= len(filename) <= 255
                    or "/" in filename or "\\" in filename or any(ord(char) < 32 for char in filename)):
                raise ResearchError("Attachment filename must be a local name without a path")
            maximum = MAX_PDF_BYTES if media else MAX_IMAGE_BYTES
            if not isinstance(encoded, str) or len(encoded) > 4 * ((maximum + 2) // 3):
                raise ResearchError(f"Attachment base64 content must encode at most {maximum // (1024 * 1024)} MiB")
            try:
                content = base64.b64decode(encoded, validate=True)
            except (ValueError, binascii.Error):
                raise ResearchError("Invalid image base64 payload") from None
            common = {"filename": filename, "allow_retention": True, "title": payload.get("title"),
                      "context": payload.get("context"), "origin_url": payload.get("origin_url"),
                      "actor": payload.get("actor", "local-author")}
            if attach:
                dossier_id = payload.get("dossier_id")
                expected_snapshot = payload.get("expected_snapshot")
                expected_revision = payload.get("expected_revision")
                if (not isinstance(dossier_id, str) or not dossier_id.strip()
                        or not isinstance(expected_snapshot, str) or not expected_snapshot.strip()
                        or type(expected_revision) is not int or expected_revision < 1):
                    raise ResearchError("Image attachment requires a dossier ID, expected snapshot and positive revision")
                attach_file = research_api.attach_dossier_media if media else research_api.attach_dossier_image
                result = attach_file(
                    root, dossier_id, content,
                    expected_snapshot=expected_snapshot, expected_revision=expected_revision,
                    alt=payload.get("alt", ""), caption=payload.get("caption"), section=payload.get("section"),
                    replace_reference=payload.get("replace_reference"),
                    reason=payload.get("reason"), change_kind=payload.get("change_kind", "supersession"), **common)
            else:
                ingest_file = research_api.ingest_media if media else research_api.ingest_image
                result = ingest_file(root, content, source_id=payload.get("source_id"),
                                                   expected_snapshot=payload.get("expected_snapshot"), **common)
            self._log.info("%s capture stage=saved attach=%s bytes=%d", category, attach, len(content))
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError, TypeError) as exc:
            if isinstance(exc, ResearchConflictError):
                self._log.warning("%s capture stage=conflict attach=%s", category, attach)
            else:
                self._log.warning("%s capture stage=failed attach=%s error=%s errno=%s",
                                  category, attach, type(exc).__name__, exc.errno if isinstance(exc, OSError) else None)
            self._research_error(exc)

    def _handle_zotero_status(self) -> None:
        from ..research.zotero import connection_status

        self._json({"ok": True, **connection_status()})

    def _handle_research_status(self) -> None:
        views = parse_qs(urlparse(getattr(self, "path", "")).query, keep_blank_values=True).get("view")
        if views is not None and views not in (["summary"], ["detail"]):
            self._error("Choose one research status view", 400)
            return
        read = research_api.project_status if views == ["summary"] else research_api.project_overview
        root = self.get_research_root()
        ocr_diag = research_api.ocr_status()
        if not root or not (root / "research").is_dir():
            self._json(
                {
                    "ok": True,
                    "initialized": False,
                    "project_root": str(root or self.workspace_root or ""),
                    "ocr": ocr_diag,
                }
            )
            return
        try:
            self._json(
                {
                    "ok": True,
                    "initialized": True,
                    "project_root": str(root),
                    **read(root),
                    "ocr": ocr_diag,
                }
            )
        except (ResearchError, OSError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 500)

    def _handle_research_sources(self) -> None:
        root = self._require_research_root()
        if root is None:
            return
        source_id = parse_qs(urlparse(self.path).query).get("id", [None])[0]
        try:
            if source_id:
                data = research_api.get_source(root, source_id)
            else:
                data = research_api.list_sources(root)
            self._json({"ok": True, **data})
        except (ResearchError, KeyError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_dossiers(self) -> None:
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        if "project_token" in query:
            tokens = query["project_token"]
            if len(tokens) != 1 or not re.fullmatch(r"[0-9a-f]{64}", tokens[0]):
                self._json({"ok": False, "message": "A valid selected project token is required"}, 400)
                return
            # Bind companion reads to the displayed manuscript while selection
            # commits use the same lock. Legacy reads retain their old contract.
            with self._workspace_lock:
                current_token = manuscript_pdf_token(
                    self.source_input, project_root=self.workspace_root,
                    language=self.language, title=self.title, thresholds=self.thresholds,
                )
                if tokens[0] != current_token:
                    self._json({"ok": False, "message": "The selected project changed; reload before reading"}, 409)
                    return
                self._read_research_dossiers(query)
            return
        self._read_research_dossiers(query)

    def _read_research_dossiers(self, query: dict[str, list[str]]) -> None:
        root = self._require_research_root()
        if root is None:
            return
        dossier_id = query.get("id", [None])[0]
        try:
            if dossier_id:
                revision = None
                if "revision" in query:
                    raw_revision = query["revision"][0]
                    if len(raw_revision) > 9 or not raw_revision.isdecimal() or int(raw_revision) < 1:
                        raise ResearchError("Revision must be a positive integer")
                    revision = int(raw_revision)
                manuscript = query.get("manuscript", [None])[0]
                data = research_api.get_dossier(root, dossier_id,
                    section=query.get("section", [None])[0], revision=revision,
                    manuscript=manuscript, include_character_binding=bool(self.source_input),
                    metrics_source=DossierMetricsSource(
                        manuscript or self.source_input,
                        self.language if manuscript is None and self.source_input else None,
                    ))
                if (self.source_input and revision is None and not data.get("section")
                        and not data.get("availability")):
                    try:
                        if Path(self.source_input).resolve().is_relative_to(root.resolve()):
                            terms = parse_terms(self._research_manuscript_settings(root).get("terms"))
                            available = any(profile.dossier_id == dossier_id for profile in terms.values())
                            data["linked_terms_state"] = "available" if available else "none"
                            if available:
                                data["linked_terms_available"] = True
                    except (OSError, ValueError, UserWarning):
                        data["linked_terms_state"] = "unavailable"
            else:
                collection = query.get("collection", [None])[0]
                data = research_api.list_dossiers(root, collection=collection)
            self._json({"ok": True, **data})
        except (ResearchError, KeyError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_claims(self) -> None:
        root = self._require_research_root()
        if root is None:
            return
        dossier_id = None
        claim_id = None
        if "?" in self.path:
            parsed_qs = parse_qs(urlparse(self.path).query)
            dossier_id = parsed_qs.get("dossier_id", [None])[0]
            claim_id = parsed_qs.get("claim_id", [None])[0]
        try:
            if claim_id:
                data = research_api.list_evidence_links(root, claim_id=claim_id)
            else:
                data = research_api.list_claims(root, dossier_id=dossier_id)
            self._json({"ok": True, **data})
        except (ResearchError, KeyError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_decisions(self) -> None:
        root = self._require_research_root()
        if root is None:
            return
        try:
            data = research_api.list_decisions(root)
            self._json({"ok": True, **data})
        except (ResearchError, KeyError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_matrix(self) -> None:
        root = self._require_research_root()
        if root is None:
            return
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        fmt = query.get("format", ["json"])[0].lower()
        if fmt not in ("json", "md", "csv"):
            fmt = "json"
        try:
            matrix = research_api.claim_matrix_data(root)
            if fmt == "json":
                self._json({"ok": True, **matrix})
                return
            if fmt == "csv":
                rendered = research_api.render_claim_matrix(matrix, format="csv")
                self._send(200, rendered.encode("utf-8"), "text/csv; charset=utf-8")
                return
            rendered = research_api.render_claim_matrix(matrix, format="md")
            self._send(200, rendered.encode("utf-8"), "text/markdown; charset=utf-8")
        except (ResearchError, KeyError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_decision_impact(self) -> None:
        self._handle_research_editorial_read(decision=True)

    def _handle_research_review(self) -> None:
        self._handle_research_editorial_read(decision=False)

    def _handle_research_decision_acknowledge(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root()
        if root is None:
            return
        required_text = ("decision_id", "dossier_id", "expected_snapshot", "status")
        required_revisions = ("expected_decision_revision", "expected_dossier_revision")
        if (any(not isinstance(payload.get(key), str) or not payload[key] for key in required_text)
                or any(type(payload.get(key)) is not int or payload[key] < 1 for key in required_revisions)):
            self._json({"ok": False, "message": "Explicit decision/dossier IDs, status, snapshot and both revision tokens are required"}, 400)
            return
        try:
            result = research_api.acknowledge_decision(root, payload["decision_id"], payload["dossier_id"],
                expected_snapshot=payload["expected_snapshot"], expected_decision_revision=payload["expected_decision_revision"],
                expected_dossier_revision=payload["expected_dossier_revision"], status=payload["status"],
                note=payload.get("note"), actor=payload.get("actor", "local-author"))
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError) as error:
            self._research_error(error)

    def _handle_research_editorial_read(self, *, decision: bool) -> None:
        root = self._require_research_root()
        if root is None:
            return
        decision_id = parse_qs(urlparse(self.path).query).get("id", [""])[0]
        if decision and not decision_id:
            self._json({"ok": False, "message": "A decision ID is required"}, 400)
            return
        try:
            result = (research_api.decision_impact(root, decision_id) if decision
                      else research_api.editorial_review(root))
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError) as error:
            self._json({"ok": False, "message": str(error)}, 400)

    def _handle_research_record_read(self, *, history: bool) -> None:
        root = self._require_research_root()
        if root is None:
            return
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        kind = query.get("kind", [""])[0]
        record_id = query.get("id", [""])[0]
        if kind not in RESEARCH_RECORD_KINDS or not record_id:
            self._json({"ok": False, "message": "A valid kind and record ID are required"}, 400)
            return
        revision: int | None = None
        if not history and "revision" in query:
            raw_revision = query["revision"][0]
            if len(raw_revision) > 9 or not raw_revision.isdecimal() or int(raw_revision) < 1:
                self._json({"ok": False, "message": "Revision must be a positive integer"}, 400)
                return
            revision = int(raw_revision)
        try:
            result = (
                research_api.record_history(root, kind, record_id)
                if history
                else research_api.get_record(root, kind, record_id, revision=revision,
                    include_character_binding=revision is None and bool(self.source_input),
                    metrics_source=DossierMetricsSource(
                        self.source_input, self.language if self.source_input else None,
                    ) if kind == "dossier" and revision is None else None)
            )
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_record_prepare(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root()
        if root is None:
            return
        kind, record_id = payload.get("kind"), payload.get("id")
        changes, base_revision = payload.get("changes"), payload.get("base_revision")
        resolutions = payload.get("resolutions", {})
        if (not isinstance(kind, str) or kind not in RESEARCH_RECORD_KINDS
                or not isinstance(record_id, str) or not record_id.strip()
                or not isinstance(changes, dict) or not changes
                or type(base_revision) is not int or base_revision < 1
                or not isinstance(resolutions, dict)):
            self._json({"ok": False, "message": "Invalid research revision preview"}, 400)
            return
        try:
            if "section" in payload:
                section = payload["section"]
                if kind != "dossier" or not isinstance(section, str) or set(changes) != {"body"}:
                    raise ResearchError("A section preview requires one dossier body change and a heading")
                result = research_api.prepare_dossier_section(root, record_id,
                    base_revision=base_revision, section=section, content=changes["body"], resolutions=resolutions)
            else:
                result = research_api.prepare_record_revision(root, kind, record_id,
                    base_revision=base_revision, changes=changes, resolutions=resolutions)
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_revision_batch_prepare(self, payload: dict[str, Any]) -> None:
        self._handle_research_revision_batch(payload, apply=False)

    def _handle_research_revision_batch_apply(self, payload: dict[str, Any]) -> None:
        self._handle_research_revision_batch(payload, apply=True)

    def _handle_research_revision_batch(self, payload: dict[str, Any], *, apply: bool) -> None:
        root = self._require_research_root()
        if root is None:
            return
        operations = payload.get("operations")
        actor = payload.get("actor", "local-author")
        digest = payload.get("expected_snapshot")
        if (not isinstance(operations, list) or not 1 <= len(operations) <= 100
                or not all(isinstance(operation, dict) for operation in operations)
                or not isinstance(actor, str) or not actor.strip()):
            self._json({"ok": False, "message": "Invalid research revision batch"}, 400)
            return
        try:
            if apply:
                if not isinstance(digest, str) or not digest.strip():
                    self._json({"ok": False, "message": "An expected snapshot is required to apply a revision batch"}, 400)
                    return
                result = research_api.apply_record_revisions(root, operations, expected_snapshot=digest, actor=actor)
            else:
                result = research_api.prepare_record_revisions(root, operations, actor=actor)
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)

    def _handle_research_record_revise(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root()
        if root is None:
            return
        kind = payload.get("kind")
        record_id = payload.get("id")
        changes = payload.get("changes")
        snapshot = payload.get("expected_snapshot")
        revision = payload.get("expected_revision")
        change_kind = payload.get("change_kind")
        reason = payload.get("reason")
        actor = payload.get("actor", "local-author")
        if (
            not isinstance(kind, str)
            or kind not in RESEARCH_RECORD_KINDS
            or not isinstance(record_id, str)
            or not record_id.strip()
            or not isinstance(changes, dict)
            or not changes
            or not isinstance(snapshot, str)
            or not snapshot.strip()
            or type(revision) is not int
            or revision < 1
            or change_kind not in ("correction", "supersession")
            or not isinstance(reason, str)
            or not reason.strip()
            or not isinstance(actor, str)
            or not actor.strip()
        ):
            self._json({"ok": False, "message": "Invalid research revision request"}, 400)
            return
        try:
            result = research_api.revise_record(
                root,
                kind,
                record_id,
                changes=changes,
                expected_snapshot=snapshot,
                expected_revision=revision,
                change_kind=change_kind,
                reason=reason,
                actor=actor,
            )
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)

    def _handle_research_init(self, payload: dict[str, Any]) -> None:
        target_root = Path(self.research_dir or self.workspace_root or ".").resolve()
        title = str(payload.get("title") or target_root.name or "Research").strip()
        lang = str(payload.get("language") or "en").strip().lower()
        try:
            res = research_api.init(target_root, title=title, language=lang)
            self.__class__.research_dir = str(target_root)
            self._json({"ok": True, "message": f"Research initialized for '{title}'", **res})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)

    @staticmethod
    def _resolve_contained_ingest_file(root: Path, raw_file: Any) -> Path:
        if not isinstance(raw_file, str) or not raw_file.strip() or "\0" in raw_file:
            raise ResearchError("Invalid source file path")
        base_root = root.resolve(strict=True)
        requested = Path(raw_file)
        candidate = requested if requested.is_absolute() else (base_root / requested)
        try:
            resolved = candidate.resolve(strict=True)
        except OSError as exc:
            raise ResearchError("Source file is missing or outside the research project") from exc
        if not resolved.is_relative_to(base_root):
            raise ResearchError("Source file path must stay inside the research project")
        if requested.is_symlink() or candidate.is_symlink():
            raise ResearchError("Source file path must not be a symbolic link")
        current = base_root
        for part in resolved.relative_to(base_root).parts:
            current = current / part
            if current.is_symlink():
                raise ResearchError("Source file path must not traverse symbolic links")
        if not requested.is_absolute():
            current = base_root
            for part in requested.parts:
                current = current / part
                if current.is_symlink():
                    raise ResearchError("Source file path must not traverse symbolic links")
        return resolved

    def _handle_research_ingest(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root(missing_status=400)
        if root is None:
            return
        if payload.get("allow_retention") is not True:
            self._json({"ok": False, "message": "Explicit retention permission is required (allow_retention: true)"}, 400)
            return

        content = payload.get("content") or payload.get("text")
        content_base64 = payload.get("content_base64")
        filename = str(payload.get("filename") or "").strip()
        file_path = payload.get("file")
        file_name_for_title = Path(file_path).name if isinstance(file_path, str) and file_path.strip() else ""
        title = payload.get("title") or (Path(filename).name if filename else (file_name_for_title or "Untitled Source"))
        language = payload.get("language") or None
        raw_tags = payload.get("tags")
        tags: list[str] = []
        if isinstance(raw_tags, str):
            tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
        elif isinstance(raw_tags, list):
            tags = [str(t).strip() for t in raw_tags if str(t).strip()]
        context = {"tags": tags} if tags else None

        def ingest_file(path: str) -> dict[str, Any]:
            return research_api.ingest(
                root, path, allow_retention=True, title=title, language=language,
                context=context, origin_url=payload.get("origin_url"),
            )

        def safe_suffix(name: str, default: str) -> str:
            suffix = Path(name).suffix.lower() if name else ""
            return suffix if re.fullmatch(r"\.[a-z0-9]{1,10}", suffix) else default

        def ingest_bytes(data: bytes, suffix: str) -> dict[str, Any]:
            with tempfile.NamedTemporaryFile("wb", suffix=suffix, delete=False) as upload:
                upload.write(data)
                temp_path = upload.name
            try:
                return ingest_file(temp_path)
            finally:
                with contextlib.suppress(OSError):
                    os.unlink(temp_path)

        try:
            if content_base64 is not None:
                if not isinstance(content_base64, str):
                    self._json({"ok": False, "message": "Invalid base64 payload"}, 400)
                    return
                try:
                    raw_bytes = base64.b64decode(content_base64, validate=True)
                except (ValueError, binascii.Error) as exc:
                    self._json({"ok": False, "message": f"Invalid base64 payload: {exc}"}, 400)
                    return
                if not raw_bytes:
                    self._json({"ok": False, "message": "Source content cannot be empty"}, 400)
                    return
                res = ingest_bytes(raw_bytes, safe_suffix(filename, ".pdf"))
            elif content is not None:
                if not isinstance(content, str) or not content.strip():
                    self._json({"ok": False, "message": "Source content cannot be empty"}, 400)
                    return
                res = ingest_bytes(content.encode("utf-8"), safe_suffix(filename, ".txt"))
            elif file_path is not None:
                resolved = self._resolve_contained_ingest_file(root, file_path)
                suffix = resolved.suffix.lower()
                maximum = (
                    MAX_PDF_BYTES
                    if suffix in {".pdf", ".mp4", ".webm"}
                    else MAX_IMAGE_BYTES
                    if suffix in {".png", ".jpg", ".jpeg"}
                    else MAX_SOURCE_BYTES
                )
                raw_bytes, _ = FileUtils.read_bounded_regular_bytes(
                    resolved, maximum=maximum, nofollow=True, verify_stable=True
                )
                res = ingest_bytes(raw_bytes, safe_suffix(resolved.name, ".txt"))
            else:
                self._json(
                    {
                        "ok": False,
                        "message": "Either 'content', 'content_base64' or 'file' must be provided",
                    },
                    400,
                )
                return

            with contextlib.suppress(ResearchError, OSError, ValueError):
                research_api.reindex(root)

            self._json({"ok": True, "message": f"Source '{title}' ingested successfully", **res})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)

    def _handle_research_zotero(self, payload: dict[str, Any], *, capture: bool) -> None:
        from ..research import zotero
        from ..research.repository import Repository

        root = self.get_research_root()
        try:
            if not root or not (root / "research").is_dir():
                raise ResearchError("Research project not initialized")
            snapshot = Repository(root).snapshot()
            if payload.get("project_id") != snapshot.project.id:
                raise ResearchError("Research project changed; reload the Zotero selection")
            library = payload.get("library", "")
            if capture:
                if payload.get("allow_retention") is not True:
                    raise ResearchError("Explicit local retention permission is required")
                if (
                    not isinstance(payload.get("expected_server_id"), str)
                    or not payload["expected_server_id"]
                ):
                    raise ResearchError("Preview a Zotero instance before capture")
                if payload.get("item_key") and not payload.get("attachment_key"):
                    result = zotero.ingest_item(
                        root,
                        library=library,
                        item_key=payload["item_key"],
                        allow_retention=True,
                        expected_server_id=payload["expected_server_id"],
                    )
                else:
                    result = zotero.ingest(
                        root,
                        library=library,
                        attachment_key=payload.get("attachment_key", ""),
                        source_id=payload.get("source_id"),
                        allow_retention=True,
                        expected_server_id=payload["expected_server_id"],
                    )
            elif payload.get("mode") == "collections":
                result = zotero.collections(root, library=library, start=payload.get("start", 0))
            else:
                result = zotero.browse(
                    root,
                    library=library,
                    query=payload.get("query", ""),
                    item_key=payload.get("item_key"),
                    collection_key=payload.get("collection_key"),
                    limit=payload.get("limit", 20),
                    start=payload.get("start", 0),
                )
                sources = research_api.list_sources(root)["sources"]
                result["captures"] = [
                    {"source_id": source["id"], **source["context"]["external_reference"]}
                    for source in sources
                    if source["context"].get("external_reference")
                ]
            self._json({"ok": True, **result})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)

    def _handle_research_search(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root(missing_status=400)
        if root is None:
            return
        query = str(payload.get("query") or "").strip()
        if not query:
            self._json({"ok": False, "message": "Empty query"}, 400)
            return
        limit = payload.get("limit", 20)
        scope = payload.get("scope", "sources")
        try:
            res = research_api.search(root, query, limit=limit, scope=scope, ensure_fresh=True)
            self._json({"ok": True, **res})
        except (ResearchError, OSError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_dossier(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root(missing_status=400)
        if root is None:
            return
        action = payload.get("action")
        if action == "withdraw":
            try:
                if set(payload) - {"action", "research_token", "dossier_id", "expected_revision",
                                   "expected_snapshot", "dry_run"}:
                    raise ResearchError("Unexpected dossier withdrawal fields")
                dossier_id = payload.get("dossier_id")
                dry_run = payload.get("dry_run")
                if not isinstance(dossier_id, str) or not dossier_id or type(dry_run) is not bool:
                    raise ResearchError("A dossier ID and explicit dry_run flag are required")
                result = research_api.withdraw(
                    root, dossier_id=dossier_id, expected_revision=payload.get("expected_revision"),
                    expected_snapshot=payload.get("expected_snapshot"), dry_run=dry_run,
                )
                self._json({"ok": True, **result})
            except (ResearchError, OSError, ValueError) as exc:
                self._research_error(exc)
            return
        if action in ("save_collection", "delete_collection", "set_collections"):
            try:
                if action == "save_collection":
                    collection_id = str(payload.get("collection_id") or "").strip()
                    name = str(payload.get("name") or "").strip()
                    raw_ids = payload.get("dossier_ids")
                    if isinstance(raw_ids, str):
                        dossier_ids = [d.strip() for d in raw_ids.split(",") if d.strip()]
                    elif isinstance(raw_ids, list):
                        dossier_ids = [str(d).strip() for d in raw_ids if str(d).strip()]
                    else:
                        dossier_ids = []
                    res = research_api.save_dossier_collection(root, collection_id, name=name, dossier_ids=dossier_ids)
                    self._json({"ok": True, "message": f"Collection '{name}' saved", **res})
                elif action == "delete_collection":
                    collection_id = str(payload.get("collection_id") or "").strip()
                    res = research_api.delete_dossier_collection(root, collection_id)
                    self._json({"ok": True, "message": f"Collection '{collection_id}' deleted", **res})
                else:
                    res = research_api.set_dossier_collections(root, payload.get("collections"))
                    self._json({"ok": True, "message": "Dossier collections updated", **res})
            except (ResearchError, OSError, ValueError) as exc:
                self._research_error(exc)
            return
        title = str(payload.get("title") or "").strip()
        body = str(payload.get("body") or "").strip()
        if not title:
            self._json({"ok": False, "message": "Dossier title is required"}, 400)
            return
        lang = payload.get("language")
        raw_tags = payload.get("tags")
        tags: list[str] = []
        if isinstance(raw_tags, str):
            tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
        elif isinstance(raw_tags, list):
            tags = [str(t).strip() for t in raw_tags if str(t).strip()]
        raw_eids = payload.get("evidence_ids")
        evidence_ids: list[str] = []
        if isinstance(raw_eids, list):
            evidence_ids = [str(e).strip() for e in raw_eids if str(e).strip()]

        try:
            res = research_api.create_dossier(
                root, title=title, body=body, language=lang, tags=tags, evidence_ids=evidence_ids,
                geography=payload.get("geography"),
            )
            self._json({"ok": True, "message": f"Dossier '{title}' created", **res})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)

    def _handle_research_compare(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root()
        if root is None:
            return
        source_id = str(payload.get("source_id") or "").strip()
        if not source_id:
            self._json({"ok": False, "message": "source_id is required"}, 400)
            return
        manuscript = payload.get("manuscript") or self.source_input
        if not manuscript:
            self._json(
                {"ok": False, "message": "No manuscript loaded or specified for comparison"}, 400
            )
            return
        try:
            res = research_api.compare_source(root, source_id, manuscript, language=self.language)
            self._json({"ok": True, **res})
        except (ResearchError, OSError, ValueError) as exc:
            self._json({"ok": False, "message": str(exc)}, 400)

    def _handle_research_claim_add(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root(missing_status=400)
        if root is None:
            return
        title = str(payload.get("title") or "").strip()
        statement = str(payload.get("statement") or "").strip()
        if not title or not statement:
            self._json({"ok": False, "message": "Claim title and statement are required"}, 400)
            return
        time_period = str(payload.get("time_period") or "").strip() or None
        place = str(payload.get("place") or "").strip() or None
        raw_actors = payload.get("actors")
        actors: list[str] = []
        if isinstance(raw_actors, str):
            actors = [a.strip() for a in raw_actors.split(",") if a.strip()]
        elif isinstance(raw_actors, list):
            actors = [str(a).strip() for a in raw_actors if str(a).strip()]
        dossier_id = str(payload.get("dossier_id") or "").strip() or None
        raw_tags = payload.get("tags")
        tags: list[str] = []
        if isinstance(raw_tags, str):
            tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
        elif isinstance(raw_tags, list):
            tags = [str(t).strip() for t in raw_tags if str(t).strip()]
        try:
            confidence = research_api.claim_confidence(payload.get("confidence", "hypothetical"))
            res = research_api.create_claim(
                root,
                title=title,
                statement=statement,
                confidence=confidence,
                time_period=time_period,
                place=place,
                actors=actors,
                dossier_id=dossier_id,
                tags=tags,
            )
            self._json({"ok": True, "message": f"Claim '{title}' created", **res})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)

    def _handle_research_evidence_link(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root(missing_status=400)
        if root is None:
            return
        claim_id = str(payload.get("claim_id") or "").strip()
        passage_id = str(payload.get("passage_id") or "").strip()
        if not claim_id or not passage_id:
            self._json({"ok": False, "message": "claim_id and passage_id are required"}, 400)
            return
        rationale = str(payload.get("rationale") or "").strip() or None
        reviewer = str(payload.get("reviewer") or "author").strip()
        try:
            relation = research_api.evidence_relation(payload.get("relation", "supports"))
            res = research_api.link_evidence(
                root,
                claim_id=claim_id,
                passage_id=passage_id,
                relation=relation,
                rationale=rationale,
                reviewer=reviewer,
                expected_snapshot=payload.get("expected_snapshot"),
                expected_claim_revision=payload.get("expected_claim_revision"),
                expected_project_id=payload.get("project_id"),
            )
            self._json({"ok": True, "message": "Evidence linked", **res})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)

    def _handle_research_decision_add(self, payload: dict[str, Any]) -> None:
        root = self._require_research_root(missing_status=400)
        if root is None:
            return
        title = str(payload.get("title") or "").strip()
        rationale = str(payload.get("rationale") or "").strip()
        if not title or not rationale:
            self._json({"ok": False, "message": "Decision title and rationale are required"}, 400)
            return
        claim_id = str(payload.get("claim_id") or "").strip() or None
        deviation_from_fact = bool(payload.get("deviation_from_fact", False))
        impact_on_plot = str(payload.get("impact_on_plot") or "").strip() or None
        dossier_ids = payload.get("dossier_ids")
        if dossier_ids is not None and (not isinstance(dossier_ids, list)
                or any(not isinstance(identifier, str) for identifier in dossier_ids)):
            self._json({"ok": False, "message": "Dossier IDs must be a list of strings"}, 400)
            return
        try:
            res = research_api.record_decision(
                root,
                title=title,
                rationale=rationale,
                claim_id=claim_id,
                deviation_from_fact=deviation_from_fact,
                impact_on_plot=impact_on_plot,
                dossier_ids=dossier_ids,
            )
            self._json({"ok": True, "message": f"Decision '{title}' recorded", **res})
        except (ResearchError, OSError, ValueError) as exc:
            self._research_error(exc)
