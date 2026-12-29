"""Explicit-project API for local evidence ingestion, lookup and integrity checks."""

import contextlib
import re
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, overload
from uuid import uuid4

from pydantic import ValidationError

from . import catalogue, editorial
from .acknowledgements import latest_acknowledgements
from .archive import _manifest_history
from .archive import (
    export_archive as export_archive,
)
from .archive import (
    restore_archive as restore_archive,
)
from .attachments import ImageBatchItem, attachment_markup, place_attachment
from .dossier_edit import (
    export_dossier_edit as export_dossier_edit,
)
from .dossier_edit import (
    prepare_dossier_edit as prepare_dossier_edit,
)
from .dossier_edit import (
    prepare_dossier_edits as prepare_dossier_edits,
)
from .dossiers import (
    _get_dossier as _get_dossier,
)
from .dossiers import (
    _list_dossiers as _list_dossiers,
)
from .dossiers import (
    create_dossier as create_dossier,
)
from .dossiers import (
    create_dossier_from_manuscript as create_dossier_from_manuscript,
)
from .dossiers import (
    delete_dossier_collection as delete_dossier_collection,
)
from .dossiers import (
    delete_term_profile as delete_term_profile,
)
from .dossiers import (
    get_dossier as get_dossier,
)
from .dossiers import (
    list_dossiers as list_dossiers,
)
from .dossiers import (
    manuscript_dossier_drafts as manuscript_dossier_drafts,
)
from .dossiers import (
    refresh_character_dossier as refresh_character_dossier,
)
from .dossiers import (
    save_dossier_collection as save_dossier_collection,
)
from .dossiers import (
    save_term_profile as save_term_profile,
)
from .dossiers import (
    set_dossier_collections as set_dossier_collections,
)
from .dossiers import (
    set_term_profiles as set_term_profiles,
)
from .dossiers import (
    supported_language as supported_language,
)
from .images import (
    IMAGE_SUFFIXES,
    IMAGE_TYPES,
    extract_image_references,
    extract_markdown_image_references,
    resolve_dossier_images,
    resolve_dossier_media,
    resolve_image_reference,
    validate_image,
)
from .limits import MAX_IMAGE_ALT_CHARS, MAX_IMAGE_CAPTION_CHARS, MAX_SOURCE_PAGE_SIZE
from .limits import (
    MAX_IMAGE_BYTES as MAX_IMAGE_BYTES,
)
from .limits import (
    MAX_PDF_BYTES as MAX_PDF_BYTES,
)
from .limits import (
    MAX_SOURCE_BYTES as MAX_SOURCE_BYTES,
)
from .manuscript import (
    dossier_manuscript_evidence as dossier_manuscript_evidence,
)
from .manuscript import (
    link_manuscript_claim as link_manuscript_claim,
)
from .manuscript import (
    list_manuscript_links as list_manuscript_links,
)
from .manuscript import (
    manuscript_terms_data as manuscript_terms_data,
)
from .manuscript import read_manuscript_review
from .manuscript import (
    reanchor_manuscript_claim_revision as reanchor_manuscript_claim_revision,
)
from .manuscript import (
    reanchor_manuscript_link as reanchor_manuscript_link,
)
from .manuscript import (
    reconcile_manuscript_links as reconcile_manuscript_links,
)
from .manuscript import (
    resolve_manuscript_anchor as resolve_manuscript_anchor,
)
from .manuscript import (
    retract_manuscript_link as retract_manuscript_link,
)
from .manuscript import (
    review_manuscript_links as review_manuscript_links,
)
from .manuscript import (
    review_manuscript_terms as review_manuscript_terms,
)
from .matrix import (
    MATRIX_FORMATS as MATRIX_FORMATS,
)
from .matrix import (
    MatrixFormat as MatrixFormat,
)
from .matrix import (
    _claim_matrix_data as _claim_matrix_data,
)
from .matrix import (
    claim_matrix as claim_matrix,
)
from .matrix import (
    claim_matrix_data as claim_matrix_data,
)
from .matrix import (
    claim_matrix_format as claim_matrix_format,
)
from .matrix import (
    matrix_format as matrix_format,
)
from .matrix import (
    render_claim_matrix as render_claim_matrix,
)
from .matrix import (
    research_gaps as research_gaps,
)
from .media import MEDIA_TYPES, VIDEO_TYPES, validate_media
from .media_metadata import update_dossier_media_context as update_dossier_media_context
from .models import (
    CLAIM_CONFIDENCES,
    ENTITY,
    EVIDENCE_RELATIONS,
    Activity,
    Blob,
    Claim,
    ClaimConfidence,
    ClaimRelation,
    ClaimScope,
    Decision,
    DecisionAcknowledgement,
    Dossier,
    Entity,
    EvidenceLink,
    EvidenceRelation,
    Extraction,
    Manifest,
    Passage,
    Project,
    Reference,
    Source,
    SourceContext,
    SourceVersion,
    Tombstone,
    normalize_claim_relation,
    reference,
)
from .ocr import (
    extract_pdf_document,
    get_ocr_diagnostics,
)
from .repository import (
    Repository,
    ResearchCleanupError,
    ResearchConflictError,
    ResearchError,
    Snapshot,
    digest,
)
from .revisions import (
    EvidenceCitationReader,
    _acknowledgement_records,
    claim_relation_view,
    dossier_withdrawal,
    require_active_dossier_association,
)
from .revisions import (
    apply_record_revisions as apply_record_revisions,
)
from .revisions import (
    compare_record_revisions as compare_record_revisions,
)
from .revisions import (
    get_record as get_record,
)
from .revisions import (
    prepare_dossier_section as prepare_dossier_section,
)
from .revisions import (
    prepare_record_revision as prepare_record_revision,
)
from .revisions import (
    prepare_record_revisions as prepare_record_revisions,
)
from .revisions import (
    preview_record_changes as preview_record_changes,
)
from .revisions import (
    record_history as record_history,
)
from .revisions import (
    revise_record as revise_record,
)
from .sections import (
    _editable_section_titles as _editable_section_titles,
)
from .sections import (
    _extract_sections as _extract_sections,
)
from .sections import (
    _section_spans as _section_spans,
)
from .sections import (
    _section_subtree_end as _section_subtree_end,
)
from .sections import (
    extract_sections as extract_sections,
)
from .sections import preamble_text as preamble_text
from .sections import (
    update_section as update_section,
)
from .timeline import (
    TIMELINE_MODES,
    TimelineMode,
    period_warnings,
    reading_timeline_data,
    story_timeline_data,
    timeline_data,
)


def envelope(project_id: str, actor: str) -> dict[str, Any]:
    """Build the shared creation envelope: random urn ID, project, actor and UTC time."""
    return {
        "id": uuid4().urn,
        "project_id": project_id,
        "created_by": actor,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    }


def init(
    project: str | Path, *, title: str, language: str = "en", actor: str = "local-author"
) -> dict[str, Any]:
    """Initialize a new local research archive for an explicit project directory.

    Refuses to overwrite an existing ``research/`` directory. Returns the
    ``research-init-local/1`` receipt with the project ID and snapshot digest.
    """
    repository = Repository(project)
    if repository.safe(repository.data).exists():
        raise ResearchError("Research directory already exists; refusing to overwrite it")
    identifier = uuid4().urn
    values = envelope(identifier, actor)
    values.update(id=identifier, title=title, language=language)
    record = Project.model_validate(values)
    snapshot = repository.commit([record], {}, None)
    return {
        "schema_version": "research-init-local/1",
        "project_id": identifier,
        "snapshot": snapshot.digest,
    }


@dataclass
class _PreparedCapture:
    """Validated capture additions before their single repository publication."""

    records: list[Entity]
    blobs: dict[str, bytes]
    result: dict[str, Any]
    source_id: str
    base_version_id: str | None
    title: str


def _read_source_bytes(path: Path) -> bytes:
    is_pdf = path.suffix.lower() == ".pdf"
    is_image = path.suffix.lower() in IMAGE_SUFFIXES
    if not path.is_file():
        raise ResearchError("Source file is missing; supply a local PDF or UTF-8 text file")
    maximum = (
        MAX_PDF_BYTES
        if is_pdf or path.suffix.lower() in {".mp4", ".webm"}
        else MAX_IMAGE_BYTES
        if is_image
        else MAX_SOURCE_BYTES
    )
    with path.open("rb") as stream:
        content = stream.read(maximum + 1)
    if is_image:
        validate_image(content, filename=path.name)
    elif path.suffix.lower() in {".mp4", ".webm"}:
        validate_media(content, filename=path.name)
    elif is_pdf:
        if not content or len(content) > maximum:
            raise ResearchError("PDF source must be nonempty and at most 50 MiB")
    elif not content or len(content) > maximum or b"\x00" in content:
        raise ResearchError("Source must be nonempty text of at most 2 MiB, without NUL bytes")
    return content


def _capture_source(
    snapshot: Snapshot, path: Path, *, source_id: str | None, title: str | None,
    language: str | None, actor: str, generic: bool, planned_source_id: str | None,
    context: Mapping[str, Any] | None, origin_url: str | None,
) -> tuple[Source, SourceVersion | None, SourceContext]:
    if source_id:
        source = snapshot.get(Reference(id=source_id), Source)
        if (title is not None and title != source.title) or (
            language is not None and language != source.language
        ):
            raise ResearchError("Source refresh cannot change its title or language in this pilot")
    else:
        values = envelope(snapshot.project.id, actor)
        values.update(
            title=title or path.name,
            language=language or ("generic" if generic else snapshot.project.language),
        )
        if planned_source_id is not None:
            values["id"] = planned_source_id
        source = Source.model_validate(values)

    versions = [
        record
        for record in snapshot.records.values()
        if isinstance(record, SourceVersion) and record.source_ref.id == source.id
    ]
    latest = max(versions, key=lambda record: record.sequence) if versions else None
    source_context = (
        SourceContext.model_validate(dict(context))
        if context is not None
        else latest.context
        if latest
        else SourceContext()
    )
    if origin_url is not None:
        source_context = SourceContext.model_validate(
            {**source_context.model_dump(), "origin_url": origin_url}
        )
    return source, latest, source_context


@dataclass(frozen=True)
class _ExtractedText:
    text: str
    spans: list[tuple[int, int]]
    warnings: list[str]
    implementation: Literal[
        "utf8-paragraphs/1", "baidu-unlimited-ocr/1", "tesseract-cli/1", "poppler-native/1"
    ]
    newly_extracted_pdf: bool = False


def _pdf_text(
    repository: Repository, snapshot: Snapshot, latest: SourceVersion | None,
    content: bytes, checksum: str, allow_fallback: bool,
    progress_callback: Callable[[str, str], None] | None,
) -> _ExtractedText:
    prior = [
        record
        for record in snapshot.records.values()
        if isinstance(record, Extraction)
        and latest is not None
        and record.source_version_ref.id == latest.id
    ]
    retained_only = (
        latest is not None and latest.schema_version == "research-local/9" and not prior
    )
    if latest is not None and latest.blob.sha256 == checksum and not retained_only:
        if progress_callback:
            progress_callback("read", "Verifying retained PDF extraction...")
        repository.read_blob(latest.blob)
        if len(prior) != 1:
            raise ResearchError("PDF refresh requires one verified retained extraction")
        text = repository.read_blob(prior[0].text_blob).decode("utf-8")
        passages = sorted(
            (
                record
                for record in snapshot.records.values()
                if isinstance(record, Passage) and record.extraction_ref.id == prior[0].id
            ),
            key=lambda record: record.start,
        )
        if any(text[passage.start : passage.end] != passage.verbatim for passage in passages):
            raise ResearchError("Retained PDF extraction does not match its passages")
        spans = [(passage.start, passage.end) for passage in passages]
        implementation = snapshot.get(prior[0].activity_ref, Activity).implementation
        return _ExtractedText(text, spans, [], implementation, False)

    if progress_callback:
        progress_callback(
            "ocr", "Rasterizing PDF pages and extracting text via OCR/poppler..."
        )
    from ..env import ocr_fallback_enabled

    effective_fallback = allow_fallback or ocr_fallback_enabled()
    # Extract the exact bytes retained below, even if the caller replaces its file.
    with tempfile.TemporaryDirectory(prefix="lixity-source-") as directory:
        stable_path = Path(directory) / "source.pdf"
        stable_path.write_bytes(content)
        ocr_res = extract_pdf_document(stable_path, allow_fallback=effective_fallback)
    return _ExtractedText(
        ocr_res.full_text, ocr_res.spans, ocr_res.warnings, ocr_res.implementation_id, True
    )


def _plain_text(content: bytes) -> _ExtractedText:
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        raise ResearchError(
            "Text sources must be UTF-8; use a .pdf file for PDF extraction"
        ) from None
    spans = [
        (match.start(), match.start() + len(match.group().rstrip()))
        for match in re.finditer(r"\S.*?(?=\n\s*\n|\Z)", text, re.DOTALL)
    ]
    return _ExtractedText(text, spans, [], "utf8-paragraphs/1")


def _extraction_records(
    snapshot: Snapshot, source: Source, version: SourceVersion, actor: str,
    extracted: _ExtractedText, text_blob: Blob, is_pdf: bool,
    progress_callback: Callable[[str, str], None] | None,
) -> list[Entity]:
    activity = Activity(
        **envelope(snapshot.project.id, actor),
        source_version_ref=reference(version),
        schema_version=(
            "research-local/4"
            if extracted.implementation in {"tesseract-cli/1", "poppler-native/1"}
            else "research-local/1"
        ),
        operation="extract_ocr" if is_pdf else "extract_utf8",
        implementation=extracted.implementation,
        status="succeeded",
    )
    extraction = Extraction(
        **envelope(snapshot.project.id, actor),
        source_version_ref=reference(version),
        activity_ref=reference(activity),
        text_blob=text_blob,
    )
    records: list[Entity] = [activity, extraction]
    if progress_callback:
        progress_callback("passages", f"Segmenting {len(extracted.spans)} verified passages...")
    for start, end in extracted.spans:
        records.append(
            Passage(
                **envelope(snapshot.project.id, actor),
                extraction_ref=reference(extraction),
                start=start,
                end=end,
                verbatim=extracted.text[start:end],
                language=source.language,
            )
        )
    return records


def _capture_version(
    snapshot: Snapshot, source: Source, latest: SourceVersion | None, source_context: SourceContext,
    actor: str, blob: Blob, *, retained_media: bool,
) -> SourceVersion:
    return SourceVersion(
        **envelope(snapshot.project.id, actor),
        source_ref=reference(source),
        schema_version=(
            "research-local/9" if retained_media
            else "research-local/3" if source_context.external_reference
            else "research-local/2" if source_context.origin_url
            else "research-local/1"
        ),
        sequence=latest.sequence + 1 if latest else 1,
        blob=blob,
        retention_confirmed=True,
        context=source_context,
    )


def _capture_summary(
    source: Source, dry_run: bool, extracted: _ExtractedText | None, media_type: str,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema_version": "research-ingest-local/1",
        "source_id": source.id,
        "dry_run": dry_run,
        "passages": len(extracted.spans) if extracted else 0,
        "warnings": extracted.warnings if extracted else [],
    }
    if not extracted:
        result["media_type"] = media_type
    return result


def _prepare_ingest(
    repository: Repository,
    snapshot: Snapshot,
    file: str | Path,
    *,
    source_id: str | None = None,
    title: str | None = None,
    language: str | None = None,
    actor: str = "local-author",
    dry_run: bool = False,
    context: Mapping[str, Any] | None = None,
    origin_url: str | None = None,
    allow_fallback: bool = False,
    planned_source_id: str | None = None,
    expected_source_digest: str | None = None,
    retain_only: bool = False,
    progress_callback: Callable[[str, str], None] | None = None,
) -> _PreparedCapture:
    path = Path(file).expanduser()
    is_pdf = path.suffix.lower() == ".pdf"
    is_image = path.suffix.lower() in IMAGE_SUFFIXES
    is_video = path.suffix.lower() in {".mp4", ".webm"}
    if not path.is_file():
        raise ResearchError(
            "Source must be a local UTF-8 text file"
            if not is_pdf
            else "Source must be a local PDF file"
        )

    source, latest, source_context = _capture_source(
        snapshot, path, source_id=source_id, title=title, language=language, actor=actor,
        generic=is_image or is_video, planned_source_id=planned_source_id,
        context=context, origin_url=origin_url,
    )
    if progress_callback:
        progress_callback("read", f"Reading source file {path.name}...")

    content = _read_source_bytes(path)
    checksum = digest(content)
    if expected_source_digest is not None and checksum != expected_source_digest:
        raise ResearchError("Source file bytes changed since checkpoint creation")
    extracted = None
    if is_image or is_video or (is_pdf and retain_only):
        validate = validate_image if is_image else validate_media
        media_type = validate(content, filename=path.name)["media_type"]
    elif is_pdf:
        media_type = "application/pdf"
        extracted = _pdf_text(
            repository, snapshot, latest, content, checksum, allow_fallback, progress_callback
        )
    else:
        media_type = "text/plain"
        extracted = _plain_text(content)
    if extracted and not 1 <= len(extracted.spans) <= 5000:
        raise ResearchError("Source must contain between 1 and 5000 nonempty paragraphs")

    result = _capture_summary(source, dry_run, extracted, media_type)
    if (
        latest is not None
        and latest.blob.sha256 == checksum
        and latest.context == source_context
        and not (extracted and extracted.newly_extracted_pdf)
    ):
        repository.read_blob(latest.blob)
        result.update(source_version_id=latest.id, snapshot=snapshot.digest, unchanged=True)
        return _PreparedCapture([], {}, result, source.id, latest.id, source.title)

    version = _capture_version(
        snapshot, source, latest, source_context, actor,
        Blob(sha256=checksum, byte_length=len(content), media_type=media_type),
        retained_media=not extracted and not is_image,
    )
    records: list[Entity] = [] if source_id else [source]
    records.append(version)
    blobs = {checksum: content}
    if extracted:
        text_blob = version.blob
        if is_pdf:
            data = extracted.text.encode("utf-8")
            text_blob = Blob(sha256=digest(data), byte_length=len(data), media_type="text/plain")
            blobs[text_blob.sha256] = data
        records.extend(_extraction_records(
            snapshot, source, version, actor, extracted, text_blob, is_pdf, progress_callback
        ))
    result.update(source_version_id=version.id, unchanged=False)
    return _PreparedCapture(
        records, blobs, result, source.id, latest.id if latest else None, source.title
    )


def _check_dry_run(dry_run: bool) -> None:
    if type(dry_run) is not bool:
        raise ResearchError("dry_run must be a boolean")


def ingest(
    project: str | Path,
    file: str | Path,
    *,
    allow_retention: bool = False,
    source_id: str | None = None,
    title: str | None = None,
    language: str | None = None,
    actor: str = "local-author",
    dry_run: bool = False,
    context: Mapping[str, Any] | None = None,
    origin_url: str | None = None,
    expected_snapshot: str | None = None,
    allow_fallback: bool = False,
    retain_only: bool = False,
    progress_callback: Callable[[str, str], None] | None = None,
) -> dict[str, Any]:
    """Ingest one local file as a retained source and indexed passages.

    Requires ``allow_retention=True``. ``source_id`` explicitly refreshes a
    matching capture, ``dry_run`` previews without writing, and
    ``expected_snapshot`` rejects a changed archive. Returns the
    ``research-ingest-local/1`` receipt; identical captures are no-ops.
    Source bytes and metadata stay untrusted evidence.
    """
    if allow_retention is not True:
        raise ResearchError("Explicit local retention permission is required (--allow-retention)")
    _check_dry_run(dry_run)
    repository = Repository(project)
    snapshot = repository.snapshot()
    if expected_snapshot is not None and snapshot.digest != expected_snapshot:
        raise ResearchConflictError("Research snapshot changed; reload and retry capture")
    prepared = _prepare_ingest(
        repository,
        snapshot,
        file,
        source_id=source_id,
        title=title,
        language=language,
        actor=actor,
        dry_run=dry_run,
        context=context,
        origin_url=origin_url,
        allow_fallback=allow_fallback,
        retain_only=retain_only,
        progress_callback=progress_callback,
    )
    result = prepared.result
    if progress_callback and not result["unchanged"]:
        progress_callback("commit", "Publishing records to research store...")
    if dry_run:
        result["snapshot"] = snapshot.digest
    else:
        while True:
            try:
                # Empty captures still verify HEAD under the writer lock.
                result["snapshot"] = repository.commit(
                    prepared.records, prepared.blobs, snapshot
                ).digest
                break
            except ResearchConflictError as exc:
                if (
                    expected_snapshot is not None
                    or result.get("media_type") in IMAGE_TYPES | MEDIA_TYPES
                ):
                    raise
                fresh = repository.snapshot()
                if source_id:
                    fresh_latest = max(
                        (record for record in fresh.records.values()
                         if isinstance(record, SourceVersion) and record.source_ref.id == source_id),
                        key=lambda record: record.sequence,
                        default=None,
                    )
                    target_ids = {source_id, prepared.base_version_id}
                    new_tombstones = fresh.lifecycle.keys() - snapshot.lifecycle.keys()
                    if (prepared.base_version_id != (fresh_latest.id if fresh_latest else None)
                            or any(target in target_ids for _, _, target in new_tombstones)):
                        raise ResearchConflictError(
                            "Source was modified concurrently; reload and retry capture"
                        ) from exc
                snapshot = fresh
    if progress_callback and not result["unchanged"]:
        progress_callback(
            "complete", f"Source '{prepared.title}' ingested ({result['passages']} passages)."
        )
    return result


def list_dossier_images(
    project: str | Path,
    *,
    dossier_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
    missing_provenance: bool = False,
) -> dict[str, Any]:
    """List active dossier image occurrences without reading files or resolving URLs."""
    if type(limit) is not int or not 1 <= limit <= 200 or type(offset) is not int or offset < 0:
        raise ResearchError("Image overview requires limit 1..200 and a nonnegative offset")
    if type(missing_provenance) is not bool:
        raise ResearchError("missing_provenance must be a boolean")
    repository = Repository(project)
    snapshot = repository.snapshot()
    if dossier_id is not None:
        snapshot.get(Reference(id=dossier_id), Dossier)
    images: list[dict[str, Any]] = []
    total = 0
    for record in snapshot.records.values():
        if (
            not isinstance(record, Dossier)
            or (dossier_id is not None and record.id != dossier_id)
            or dossier_withdrawal(snapshot, record.id)
        ):
            continue
        spans = _section_spans(record.body)
        heading_index = 0
        heading: str | None = None
        for marker in extract_markdown_image_references(record.body):
            refs = extract_image_references(marker.marker)
            if not refs and re.match(r"<?lixity:", marker.destination, re.IGNORECASE):
                continue
            while heading_index < len(spans) and spans[heading_index].start < marker.start:
                heading = spans[heading_index].title
                heading_index += 1
            if refs:
                item = resolve_image_reference(snapshot, refs[0])
                version = snapshot.records.get(refs[0].source_version_id)
                item["sha256"] = (
                    version.blob.sha256
                    if isinstance(version, SourceVersion)
                    and item["availability"] in ("available", "withdrawn")
                    else None
                )
            else:
                item = {"availability": "unretained", "destination": marker.destination}
            context = item.get("context") or {}
            missing = [
                field for field in ("origin_url", "provenance_note") if not context.get(field)
            ]
            if missing_provenance and not missing:
                continue
            total += 1
            if total <= offset or len(images) >= limit:
                continue
            images.append(
                {
                    **item,
                    "provenance_missing": missing,
                    "dossier_id": record.id,
                    "dossier_revision": record.revision,
                    "dossier_title": record.title,
                    "section": heading,
                    "reference": marker.marker,
                    "start": marker.start,
                    "end": marker.end,
                }
            )
    return {
        "schema_version": "research-dossier-images-local/1",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "images": images,
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(images) < total,
    }


def _check_attachment(
    alt: str, caption: str | None, reason: str | None, expected_revision: int, expected_snapshot: str,
) -> None:
    if not isinstance(alt, str) or len(alt) > MAX_IMAGE_ALT_CHARS or "\n" in alt or "\r" in alt:
        raise ResearchError("Image alternative text must be one line of at most 1000 characters")
    if caption is not None and (
        not isinstance(caption, str) or len(caption) > MAX_IMAGE_CAPTION_CHARS
    ):
        raise ResearchError("Image caption must be text of at most 10000 characters")
    if reason is not None and (
        not isinstance(reason, str) or not reason.strip() or len(reason) > 2000
    ):
        raise ResearchError(
            "Image attachment reason must be nonblank text of at most 2000 characters"
        )
    if (
        type(expected_revision) is not int
        or expected_revision < 1
        or not isinstance(expected_snapshot, str)
    ):
        raise ResearchError("Image attachment requires an expected snapshot and dossier revision")


@dataclass(frozen=True)
class _MediaCapture:
    """Bind the allowed formats at the API boundary, never from request options."""

    images_only: bool

    def ingest_media(
        self,
        project: str | Path,
        content: bytes,
        *,
        filename: str,
        allow_retention: bool = False,
        source_id: str | None = None,
        title: str | None = None,
        context: Mapping[str, Any] | None = None,
        origin_url: str | None = None,
        expected_snapshot: str | None = None,
        actor: str = "local-author",
    ) -> dict[str, Any]:
        """Retain selected media without extraction. ingest_image accepts PNG/JPEG only."""
        if allow_retention is not True:
            raise ResearchError(
                "Explicit local retention permission is required (allow_retention: true)"
            )
        if self.images_only or Path(filename).suffix.lower() in IMAGE_SUFFIXES:
            validate_image(content, filename=filename)
        else:
            validate_media(content, filename=filename)
        expected_snapshot = (
            expected_snapshot
            if expected_snapshot is not None
            else Repository(project).snapshot().digest
        )
        with tempfile.TemporaryDirectory(prefix="lixity-image-") as directory:
            path = Path(directory) / ("image" + Path(filename).suffix.lower())
            path.write_bytes(content)
            return ingest(
                project,
                path,
                allow_retention=True,
                source_id=source_id,
                title=title if source_id else title or Path(filename).name,
                context=context,
                origin_url=origin_url,
                expected_snapshot=expected_snapshot,
                retain_only=True,
                actor=actor,
            )

    def attach_dossier_media(
        self,
        project: str | Path,
        dossier_id: str,
        content: bytes,
        *,
        filename: str,
        expected_snapshot: str,
        expected_revision: int,
        allow_retention: bool = False,
        alt: str = "",
        caption: str | None = None,
        section: str | None = None,
        replace_reference: str | None = None,
        title: str | None = None,
        context: Mapping[str, Any] | None = None,
        origin_url: str | None = None,
        reason: str | None = None,
        change_kind: str = "supersession",
        actor: str = "local-author",
    ) -> dict[str, Any]:
        """Commit media and a dossier revision together. attach_dossier_image accepts PNG/JPEG only."""
        from .revisions import _apply_changes, _record, _view

        if self.images_only:
            validate_image(content, filename=filename)
        if allow_retention is not True:
            raise ResearchError(
                "Explicit local retention permission is required (allow_retention: true)"
            )
        _check_attachment(alt, caption, reason, expected_revision, expected_snapshot)
        repository = Repository(project)
        snapshot = repository.snapshot()
        previous = _record(snapshot, "dossier", dossier_id)
        if not isinstance(previous, Dossier):
            raise ResearchError("Image attachment requires a dossier")
        if snapshot.digest != expected_snapshot or previous.revision != expected_revision:
            raise ResearchConflictError(
                "Research snapshot or dossier revision changed; reload and retry attachment"
            )
        is_image = Path(filename).suffix.lower() in IMAGE_SUFFIXES
        if not self.images_only:
            validate = validate_image if is_image else validate_media
            validate(content, filename=filename)
        with tempfile.TemporaryDirectory(prefix="lixity-image-") as directory:
            path = Path(directory) / ("image" + Path(filename).suffix.lower())
            path.write_bytes(content)
            prepared = _prepare_ingest(
                repository,
                snapshot,
                path,
                title=title or Path(filename).name,
                context=context,
                origin_url=origin_url,
                actor=actor,
                retain_only=True,
            )
        namespace = "image" if is_image else "media"
        markup = attachment_markup(
            alt, namespace, prepared.source_id, prepared.result["source_version_id"], caption
        )
        body = place_attachment(
            previous.body, markup, section=section, replace_reference=replace_reference
        )
        if not any(
            ref.source_id == prepared.source_id
            and ref.source_version_id == prepared.result["source_version_id"]
            for ref in extract_image_references(body, media=not is_image)
        ):
            raise ResearchError(
                "Attachment location is inside Markdown code; close it or choose another section"
            )
        revised = _apply_changes(
            snapshot,
            previous,
            {"body": body},
            change_kind=change_kind,
            reason=reason if reason is not None else f"Attached {namespace} {prepared.title}.",
            actor=actor,
        )
        accepted = repository.commit([*prepared.records, revised], prepared.blobs, snapshot)
        return {
            **_view(repository, accepted, revised),
            "capture": {**prepared.result, "snapshot": accepted.digest},
        }


_images = _MediaCapture(images_only=True)
_media = _MediaCapture(images_only=False)
ingest_image = _images.ingest_media
ingest_media = _media.ingest_media
attach_dossier_image = _images.attach_dossier_media
attach_dossier_media = _media.attach_dossier_media


def read_image(
    project: str | Path, *, project_id: str, source_id: str, version_id: str
) -> dict[str, Any]:
    """Return verified exact-version bytes for an explicitly identified project."""
    from .images import read_image as read_retained_image

    repository = Repository(project)
    return read_retained_image(
        repository,
        repository.snapshot(),
        project_id=project_id,
        source_id=source_id,
        version_id=version_id,
    )


def read_media(
    project: str | Path, *, project_id: str, source_id: str, version_id: str
) -> dict[str, Any]:
    """Read a verified exact-version retained PDF/video, never a loose path."""
    from .images import read_image as read_retained_image

    repository = Repository(project)
    return read_retained_image(
        repository,
        repository.snapshot(),
        project_id=project_id,
        source_id=source_id,
        version_id=version_id,
        media=True,
    )


def _batch_items(
    items: Sequence[Mapping[str, Any]], expected_snapshot: str, expected_revision: int,
    allow_retention: bool, dry_run: bool,
) -> list[ImageBatchItem]:
    if allow_retention is not True:
        raise ResearchError(
            "Explicit local retention permission is required (allow_retention: true)"
        )
    if (
        type(dry_run) is not bool
        or type(expected_revision) is not int
        or expected_revision < 1
        or not isinstance(expected_snapshot, str)
        or not re.fullmatch(r"[0-9a-f]{64}", expected_snapshot)
    ):
        raise ResearchError(
            "Batch requires a boolean dry_run and exact snapshot/positive dossier revision"
        )
    if not 1 <= len(items) <= 100:
        raise ResearchError("Image batch must contain between 1 and 100 explicit items")
    return [ImageBatchItem.model_validate(dict(item)) for item in items]


def _prepare_batch_image(
    repository: Repository, snapshot: Snapshot, item: ImageBatchItem, actor: str,
) -> tuple[Path, _PreparedCapture, str]:
    path = Path(item.file).expanduser()
    if path.suffix.lower() not in IMAGE_SUFFIXES:
        raise ResearchError("Image batches accept only explicit local PNG/JPEG files")
    prepared = _prepare_ingest(
        repository,
        snapshot,
        path,
        title=item.title,
        context=item.context.model_dump() if item.context else None,
        origin_url=item.origin_url,
        actor=actor,
    )
    checksum = next(iter(prepared.blobs))
    if item.sha256 is not None and item.sha256 != checksum:
        raise ResearchConflictError("Batch image bytes changed since the reviewed SHA-256")
    return path, prepared, checksum


def attach_dossier_images(
    project: str | Path,
    dossier_id: str,
    items: Sequence[Mapping[str, Any]],
    *,
    expected_snapshot: str,
    expected_revision: int,
    allow_retention: bool = False,
    dry_run: bool = False,
    reason: str = "Attach reviewed image batch.",
    actor: str = "local-author",
) -> dict[str, Any]:
    """Validate a bounded explicit batch; publish every capture and one revision or none."""
    from .images import validate_image_changes
    from .revisions import _apply_changes, _record, _view

    selected = _batch_items(items, expected_snapshot, expected_revision, allow_retention, dry_run)
    repository = Repository(project)
    snapshot = repository.snapshot()
    previous = _record(snapshot, "dossier", dossier_id)
    if not isinstance(previous, Dossier):
        raise ResearchError("Image batch requires an active dossier")
    if snapshot.digest != expected_snapshot or previous.revision != expected_revision:
        raise ResearchConflictError(
            "Research snapshot or dossier revision changed; reload and retry batch"
        )
    body, total = previous.body, 0
    records: list[Entity] = []
    blobs: dict[str, bytes] = {}
    captures: list[dict[str, Any]] = []
    placements: list[dict[str, Any]] = []
    for item in selected:
        path, prepared, checksum = _prepare_batch_image(repository, snapshot, item, actor)
        total += sum(len(content) for content in prepared.blobs.values())
        if total > 128 * 1024 * 1024:
            raise ResearchError("Image batch source bytes exceed the 128 MiB limit")
        markup = attachment_markup(
            item.alt,
            "image",
            prepared.source_id,
            prepared.result["source_version_id"],
            item.caption,
        )
        body = place_attachment(
            body, markup, section=item.section, replace_reference=item.replace_reference
        )
        if not any(ref.source_id == prepared.source_id for ref in extract_image_references(body)):
            raise ResearchError(
                "Attachment location is inside Markdown code; close it or choose another section"
            )
        records.extend(prepared.records)
        blobs.update(prepared.blobs)
        captures.append(prepared.result)
        placements.append(
            {
                "filename": path.name,
                "sha256": checksum,
                "section": item.section,
                "replace_reference": item.replace_reference,
            }
        )
    candidate = Snapshot(
        snapshot.digest,
        snapshot.manifest,
        {**snapshot.records, **{record.id: record for record in records}},
    )
    validate_image_changes(candidate, body, previous.body)
    revised = _apply_changes(
        snapshot, previous, {"body": body}, change_kind="supersession", reason=reason, actor=actor
    )
    if dry_run:
        return {
            "schema_version": "research-dossier-images-preview-local/1",
            "project_id": snapshot.project.id,
            "snapshot": snapshot.digest,
            "dossier_id": dossier_id,
            "base_revision": previous.revision,
            "candidate_revision": revised.revision,
            "attachment_count": len(selected),
            "source_bytes": total,
            "placements": placements,
            "dry_run": True,
            "ready": True,
        }
    accepted = repository.commit([*records, revised], blobs, snapshot)
    return {
        **_view(repository, accepted, revised),
        "captures": [{**capture, "snapshot": accepted.digest} for capture in captures],
    }


def ingest_checkpoint(
    project: str | Path,
    files: Sequence[str | Path] | None = None,
    *,
    checkpoint: str | Path,
    resume: bool = False,
    allow_retention: bool = False,
    source_id: str | None = None,
    title: str | None = None,
    language: str | None = None,
    actor: str | None = None,
    dry_run: bool = False,
    context: Mapping[str, Any] | None = None,
    origin_url: str | None = None,
    expected_snapshot: str | None = None,
    allow_fallback: bool | None = None,
    progress_callback: Callable[[str, str], None] | None = None,
) -> dict[str, Any]:
    """Sequential opt-in capture with retained preparation and explicit resume checks."""
    from . import checkpoints

    return checkpoints.ingest(
        project,
        files,
        checkpoint=checkpoint,
        resume=resume,
        allow_retention=allow_retention,
        source_id=source_id,
        title=title,
        language=language,
        actor=actor,
        dry_run=dry_run,
        context=context,
        origin_url=origin_url,
        expected_snapshot=expected_snapshot,
        allow_fallback=allow_fallback,
        progress_callback=progress_callback,
    )


def discard_ingest_checkpoint(project: str | Path, *, checkpoint: str | Path) -> dict[str, Any]:
    """Discard local checkpoint preparation without changing accepted research records."""
    from . import checkpoints

    return checkpoints.discard(project, checkpoint)


def reindex(project: str | Path) -> dict[str, Any]:
    """Rebuild the catalogue used by search; returns ``research-index-local/1``."""
    return catalogue.reindex(Repository(project))


def search(
    project: str | Path,
    query: str,
    *,
    limit: int = 20,
    scope: str = "sources",
    ensure_fresh: bool = False,
) -> dict[str, Any]:
    """Search retained passages or authored records by words, limited by ``scope``.

    Sources use ``research-search-local/1``; ``dossiers``, ``claims``,
    ``decisions`` and ``all`` use ``research-search-local/2``, where hits
    carry a ``kind``.

    Set ``ensure_fresh=True`` to allow rebuilding a missing, stale or unreadable
    catalogue. The default requires a readable catalogue for the accepted
    archive snapshot.
    """
    return catalogue.search(
        Repository(project), query, limit=limit, scope=scope, ensure_fresh=ensure_fresh
    )


def cite(project: str | Path, passage_id: str) -> dict[str, Any]:
    """Resolve one retained passage ID into its full citation envelope
    (``research-citation-local/1``).
    """
    repository = Repository(project)
    snapshot = repository.snapshot()
    passage = snapshot.get(Reference(id=passage_id), Passage)
    return repository.citation(snapshot, passage)


def _audit_bytes(repository: Repository, snapshot: Snapshot) -> None:
    # Identical bytes can have different declared lengths, types or PDF validation rules.
    checked: set[tuple[str, int, str, bool]] = set()
    for record in snapshot.records.values():
        if isinstance(record, Passage):
            repository.quote(snapshot, record)
            continue
        if not isinstance(record, (SourceVersion, Extraction)):
            continue
        blob = record.blob if isinstance(record, SourceVersion) else record.text_blob
        media_type = blob.media_type
        retained_pdf = media_type == "application/pdf" and record.schema_version == "research-local/9"
        key = (blob.sha256, blob.byte_length, media_type, retained_pdf)
        if key in checked:
            continue
        content = repository.read_blob(blob)
        if media_type in IMAGE_TYPES:
            if validate_image(content)["media_type"] != media_type:
                raise ResearchError("Retained image type does not match its blob descriptor")
        elif (media_type in VIDEO_TYPES or retained_pdf) and validate_media(content)["media_type"] != media_type:
            raise ResearchError("Retained media type does not match its blob descriptor")
        checked.add(key)


def audit(project: str | Path) -> dict[str, Any]:
    """Check accepted manifest ancestry, retained bytes and pinned references.

    Returns ``research-audit-local/1`` with ``ok`` and the collected error
    strings; capacity warnings remain advisory. ``records`` counts accepted
    revision objects, including historical revisions, rather than identities.
    """
    repository = Repository(project)
    errors: list[str] = []
    capacity_warnings: list[str] = []
    maximum = next(
        constraint.max_length
        for constraint in Manifest.model_fields["entries"].metadata
        if getattr(constraint, "max_length", None) is not None
    )
    capacity: dict[str, int | None] = {
        "entries_used": None,
        "entries_max": maximum,
        "entries_remaining": None,
    }
    history_checked: int | None = None
    count = 0
    head: str | None = None
    try:
        snapshot = repository.snapshot()
        count = len(snapshot.revisions)
        head = snapshot.digest
        used = len(snapshot.manifest.entries)
        capacity.update(entries_used=used, entries_remaining=maximum - used)
        if used * 10 >= maximum * 9:
            capacity_warnings.append(
                f"Manifest capacity: {used} of {maximum} revision entries used; {maximum - used} remaining. "
                "Historical authored revisions consume entries as well as current records."
            )
        history_checked = len(_manifest_history(repository, snapshot))
        _audit_bytes(repository, snapshot)
        for record in snapshot.revisions.values():
            if isinstance(record, Dossier):
                if any(
                    image["availability"] == "missing"
                    for image in [
                        *resolve_dossier_images(snapshot, record.body),
                        *resolve_dossier_media(snapshot, record.body),
                    ]
                ):
                    errors.append(
                        f"Dossier {record.id} revision {record.revision} has an unavailable image pin"
                    )
                try:
                    extract_image_references(record.body, strict=True)
                    extract_image_references(record.body, strict=True, media=True)
                except ResearchError:
                    errors.append(
                        f"Dossier {record.id} revision {record.revision} has malformed reserved image data (kept inert)"
                    )
    except (OSError, ResearchError, ValidationError, UnicodeDecodeError) as exc:
        msg = str(exc).strip()
        errors.append(
            f"Research integrity check failed: {msg}"
            if msg
            else "Research integrity check failed: missing, invalid or modified records/bytes"
        )
    return {
        "schema_version": "research-audit-local/1",
        "ok": not errors,
        "snapshot": head,
        "records": count,
        "errors": errors,
        "warnings": capacity_warnings,
        "manifest_capacity": capacity,
        "manifest_history_checked": history_checked,
        "scope": "accepted revision objects, retained blobs, citations, dossier media pins and complete manifest ancestry; not factual accuracy, full media decoding or index freshness",
    }


def schema() -> dict[str, Any]:
    """Return the JSON Schema (draft 2020-12) of the research record entity union."""
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", **ENTITY.json_schema()}


def ocr_status(worker_cmd: str | None = None, *, probe: bool = False) -> dict[str, Any]:
    """Inspect and report the runtime diagnostic status for OCR and PDF extraction."""
    return get_ocr_diagnostics(worker_cmd=worker_cmd, probe=probe)


def analyze_source(
    project: str | Path,
    source_id: str,
    *,
    version_id: str | None = None,
    thresholds: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Analyze verified archived text with explicit settings; never accept a claim."""
    from .analysis import analyze

    return analyze(project, source_id, version_id=version_id, thresholds=thresholds).report()


def source_dashboard(
    project: str | Path,
    source_id: str,
    *,
    version_id: str | None = None,
    thresholds: Mapping[str, Any] | None = None,
) -> str:
    """Render a local read-only source report; the HTML contains private source text."""
    from .analysis import analyze

    return analyze(project, source_id, version_id=version_id, thresholds=thresholds).dashboard()


@overload
def compare_source(
    project: str | Path,
    source_id: str,
    manuscript: str | Path,
    *,
    version_id: str | None = None,
    language: str | None = None,
    top_n: int = 20,
    format: Literal["json"] = "json",
) -> dict[str, Any]: ...


@overload
def compare_source(
    project: str | Path,
    source_id: str,
    manuscript: str | Path,
    *,
    version_id: str | None = None,
    language: str | None = None,
    top_n: int = 20,
    format: Literal["md"],
) -> str: ...


def compare_source(
    project: str | Path,
    source_id: str,
    manuscript: str | Path,
    *,
    version_id: str | None = None,
    language: str | None = None,
    top_n: int = 20,
    format: Literal["json", "md"] = "json",
) -> dict[str, Any] | str:
    """Compare a retained research source with manuscript text or a file.

    Returns ``research-comparison-local/2`` or its Markdown rendering when
    ``format="md"``. Only matching resolved language profiles produce joint
    vocabulary measures.
    """
    from .analysis import compare_source_to_manuscript, format_compare_markdown

    result = compare_source_to_manuscript(
        project,
        source_id,
        manuscript,
        version_id=version_id,
        language=language,
        top_n=top_n,
    )
    return format_compare_markdown(result) if format == "md" else result


def _source_version(snapshot: Snapshot, source: Source, version_id: str) -> SourceVersion:
    version = snapshot.get(Reference(id=version_id), SourceVersion)
    if version.source_ref.id != source.id:
        raise ResearchError("Source version does not belong to the requested source")
    return version


def _check_withdrawal(
    source_id: str | None, version_id: str | None, dossier_id: str | None,
    expected_snapshot: str | None, expected_revision: int | None, dry_run: bool,
) -> None:
    _check_dry_run(dry_run)
    if (source_id is None) == (dossier_id is None):
        raise ResearchError("Select exactly one source or dossier to withdraw")
    if dossier_id is not None:
        if version_id is not None:
            raise ResearchError("A source version cannot select a dossier withdrawal")
        if not isinstance(expected_snapshot, str) or not re.fullmatch(
            r"[0-9a-f]{64}", expected_snapshot
        ):
            raise ResearchError("Dossier withdrawal requires an expected snapshot SHA-256 digest")
        if type(expected_revision) is not int or expected_revision < 1:
            raise ResearchError("Dossier withdrawal requires an exact positive expected revision")
    elif expected_snapshot is not None or expected_revision is not None or dry_run:
        raise ResearchError(
            "Reviewed revision guards and withdrawal dry-run apply only to dossiers"
        )


def _withdrawal_target(
    snapshot: Snapshot, source_id: str | None, version_id: str | None,
    dossier_id: str | None, expected_snapshot: str | None, expected_revision: int | None,
) -> tuple[Reference, Literal["source", "source_version", "dossier"]]:
    from .revisions import _record

    target_kind: Literal["source", "source_version", "dossier"]
    if dossier_id is not None:
        if snapshot.digest != expected_snapshot:
            raise ResearchConflictError(
                "Research snapshot changed; review the dossier before withdrawal"
            )
        dossier = _record(snapshot, "dossier", dossier_id)
        if dossier.revision != expected_revision:
            raise ResearchConflictError("Dossier revision changed; review it before withdrawal")
        target_ref, target_kind = reference(dossier), "dossier"
    else:
        if source_id is None:
            raise ResearchError("A source identifier is required")
        source = snapshot.get(Reference(id=source_id), Source)
        if version_id is not None:
            target_ref = reference(_source_version(snapshot, source, version_id))
            target_kind = "source_version"
        else:
            target_ref, target_kind = reference(source), "source"

    if any(
        isinstance(rec, Tombstone) and rec.target_ref.id in (target_ref.id, source_id)
        for rec in snapshot.records.values()
    ):
        raise ResearchError("Target has already been withdrawn or purged")
    return target_ref, target_kind


def withdraw(
    project: str | Path,
    source_id: str | None = None,
    *,
    version_id: str | None = None,
    dossier_id: str | None = None,
    expected_snapshot: str | None = None,
    expected_revision: int | None = None,
    dry_run: bool = False,
    reason: str = "Withdrawn by user",
    actor: str = "local-author",
) -> dict[str, Any]:
    """Withdraw a source/version or a reviewed dossier without deleting bytes.

    The source response remains ``research-withdraw-local/1``. Dossiers require
    exact snapshot/revision guards and have separate result/preview envelopes.
    """
    _check_withdrawal(source_id, version_id, dossier_id, expected_snapshot, expected_revision, dry_run)
    reason = reason.strip() if reason else "Withdrawn by user"
    if not (1 <= len(reason) <= 500):
        raise ResearchError("Withdrawal reason must be between 1 and 500 characters")
    repository = Repository(project)
    snapshot = repository.snapshot()

    target_ref, target_kind = _withdrawal_target(
        snapshot, source_id, version_id, dossier_id, expected_snapshot, expected_revision
    )
    tombstone = Tombstone(
        **envelope(snapshot.project.id, actor),
        target_ref=target_ref,
        target_kind=target_kind,
        operation="withdraw",
        reason=reason,
    )
    if dossier_id is not None and dry_run:
        repository.prepare_commit([tombstone], snapshot)
        return {
            "schema_version": "research-dossier-withdraw-preview-local/1",
            "operation": "withdraw",
            "project_id": snapshot.project.id,
            "target_id": target_ref.id,
            "target_revision": target_ref.revision,
            "snapshot": snapshot.digest,
            "reason": reason,
            "ready": True,
            "dry_run": True,
        }
    new_snapshot = repository.commit([tombstone], {}, snapshot)
    if dossier_id is not None:
        return {
            "schema_version": "research-dossier-withdraw-local/1",
            "operation": "withdraw",
            "project_id": snapshot.project.id,
            "target_id": target_ref.id,
            "target_revision": target_ref.revision,
            "snapshot": new_snapshot.digest,
            "reason": reason,
        }
    return {
        "schema_version": "research-withdraw-local/1",
        "operation": "withdraw",
        "source_id": source_id,
        "target_id": target_ref.id,
        "target_kind": target_kind,
        "reason": reason,
        "snapshot": new_snapshot.digest,
    }


def _purge_records(
    snapshot: Snapshot, versions: Sequence[SourceVersion], remove_source_id: str | None,
) -> tuple[set[str], list[Passage]]:
    version_ids = {version.id for version in versions}
    removals = version_ids.copy()
    if remove_source_id is not None:
        removals.add(remove_source_id)
    extraction_ids: set[str] = set()
    for record in snapshot.records.values():
        if isinstance(record, (Activity, Extraction)) and record.source_version_ref.id in version_ids:
            removals.add(record.id)
            if isinstance(record, Extraction):
                extraction_ids.add(record.id)
    passages = [
        record for record in snapshot.records.values()
        if isinstance(record, Passage) and record.extraction_ref.id in extraction_ids
    ]
    removals.update(passage.id for passage in passages)
    return removals, passages


def _purge_blobs(snapshot: Snapshot, records_to_remove: set[str]) -> tuple[set[str], set[str]]:
    purged_blob_shas: set[str] = set()
    remaining_blob_shas: set[str] = set()
    for record in snapshot.records.values():
        if isinstance(record, SourceVersion):
            descriptor = record.blob
        elif isinstance(record, Extraction):
            descriptor = record.text_blob
        else:
            continue
        owners = purged_blob_shas if record.id in records_to_remove else remaining_blob_shas
        owners.add(descriptor.sha256)
    retained_shared_blobs = purged_blob_shas & remaining_blob_shas
    deleted_blobs = purged_blob_shas - remaining_blob_shas
    return retained_shared_blobs, deleted_blobs


def _commit_purge(
    repository: Repository, snapshot: Snapshot, source_id: str, tombstones: list[Entity],
    records_to_remove: set[str], deleted_blobs: set[str],
) -> str:
    from .checkpoints import purge_guard

    with purge_guard(repository, source_id) as discard_preparation:
        cleanup_error = None
        try:
            new_snapshot = repository.commit(
                tombstones,
                {},
                snapshot,
                removals=records_to_remove,
                delete_blobs=deleted_blobs,
            )
            new_digest = new_snapshot.digest
        except ResearchCleanupError as error:
            cleanup_error = error
            new_digest = error.accepted_snapshot
        pending_paths = discard_preparation()
        if cleanup_error is not None:
            pending_paths.extend(cleanup_error.pending_paths)
        if pending_paths:
            raise ResearchCleanupError(
                new_digest, pending_paths, project_root=repository.root
            ) from cleanup_error
    return new_digest


def _purge_placeholders(
    snapshot: Snapshot, actor: str, reason: str, passages_to_purge: Sequence[Passage],
    versions_to_purge: Sequence[SourceVersion], purge_source_record: bool,
) -> list[Entity]:
    passage_tombstones = [
        Tombstone(
            **envelope(snapshot.project.id, actor),
            target_ref=reference(passage),
            target_kind="passage",
            operation="purge",
            reason=reason,
        )
        for passage in passages_to_purge
    ]
    # Exact image pins must still resolve to an explicit placeholder after
    # source-level purge has removed the immutable version records.
    version_tombstones = [
        Tombstone(
            **envelope(snapshot.project.id, actor),
            target_ref=reference(version),
            schema_version="research-local/2",
            source_ref=version.source_ref,
            target_kind="source_version",
            operation="purge",
            reason=reason,
        )
        for version in versions_to_purge
        if purge_source_record and version.blob.media_type in IMAGE_TYPES | MEDIA_TYPES
    ]
    return [*passage_tombstones, *version_tombstones]


def purge(
    project: str | Path,
    source_id: str,
    *,
    version_id: str | None = None,
    reason: str = "Purged by user",
    actor: str = "local-author",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Delete retained bytes for a source or version and mark it purged.

    ``dry_run`` reports the planned removal without writing; returns
    ``research-purge-local/1``. Identity metadata remains as a tombstone.
    """
    _check_dry_run(dry_run)
    reason = reason.strip() if reason else "Purged by user"
    if not (1 <= len(reason) <= 500):
        raise ResearchError("Purge reason must be between 1 and 500 characters")
    repository = Repository(project)
    snapshot = repository.snapshot()

    source = snapshot.get(Reference(id=source_id), Source)
    target_kind: Literal["source", "source_version"]

    if version_id is not None:
        target_version = _source_version(snapshot, source, version_id)
        versions_to_purge = [target_version]
        target_ref = reference(target_version)
        target_kind = "source_version"
        purge_source_record = False
    else:
        versions_to_purge = [
            rec
            for rec in snapshot.records.values()
            if isinstance(rec, SourceVersion) and rec.source_ref.id == source.id
        ]
        target_ref = reference(source)
        target_kind = "source"
        purge_source_record = True

    records_to_remove, passages_to_purge = _purge_records(
        snapshot, versions_to_purge, source.id if purge_source_record else None
    )
    retained_shared_blobs, deleted_blobs = _purge_blobs(snapshot, records_to_remove)

    tombstone = Tombstone(
        **envelope(snapshot.project.id, actor),
        schema_version="research-local/2"
        if target_kind == "source_version"
        else "research-local/1",
        target_ref=target_ref,
        source_ref=reference(source) if target_kind == "source_version" else None,
        target_kind=target_kind,
        operation="purge",
        reason=reason,
    )

    if dry_run:
        new_digest = snapshot.digest
    else:
        placeholders = _purge_placeholders(
            snapshot, actor, reason, passages_to_purge, versions_to_purge, purge_source_record
        )
        new_digest = _commit_purge(
            repository, snapshot, source.id, [tombstone, *placeholders],
            records_to_remove, deleted_blobs,
        )

    return {
        "schema_version": "research-purge-local/1",
        "operation": "purge",
        "source_id": source.id,
        "target_id": target_ref.id,
        "target_kind": target_kind,
        "reason": reason,
        "dry_run": dry_run,
        "purged_versions": len(versions_to_purge),
        "purged_passages": len(passages_to_purge),
        "deleted_blobs": sorted(deleted_blobs),
        "retained_shared_blobs": sorted(retained_shared_blobs),
        "snapshot": new_digest,
    }


def list_sources(project: str | Path) -> dict[str, Any]:
    """List all active, non-withdrawn sources in the research project with their versions and metadata."""
    return _list_sources(Repository(project).snapshot())


def list_sources_page(
    project: str | Path, *, limit: int, offset: int, expected_snapshot: str | None = None,
) -> dict[str, Any]:
    """Return one bounded page of active sources from an accepted archive snapshot."""
    if type(limit) is not int or not 1 <= limit <= MAX_SOURCE_PAGE_SIZE:
        raise ResearchError(f"Limit must be an integer from 1 to {MAX_SOURCE_PAGE_SIZE}")
    if type(offset) is not int or offset < 0:
        raise ResearchError("Offset must be a non-negative integer")
    if expected_snapshot is not None and (
        not isinstance(expected_snapshot, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_snapshot)
    ):
        raise ResearchError("Expected snapshot must be a SHA-256 digest")
    snapshot = Repository(project).snapshot()
    if expected_snapshot is not None and snapshot.digest != expected_snapshot:
        raise ResearchConflictError("The archive changed. Restart the source listing from the first page.")
    result = _list_sources(snapshot)
    ordered = result["sources"]
    ordered.sort(key=lambda source: (source["title"].casefold(), source["id"]))
    total = len(ordered)
    end = offset + limit
    return {
        **result,
        "schema_version": "research-sources-page-local/1",
        "sources": ordered[offset:end],
        "snapshot": snapshot.digest,
        "offset": offset,
        "limit": limit,
        "total": total,
        "next_offset": end if end < total else None,
    }


def _withdrawn_or_purged_ids(snapshot: Snapshot) -> set[str]:
    return {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone) and record.operation in ("withdraw", "purge")
    }


def _latest_visible_sources(snapshot: Snapshot, hidden: set[str]) -> list[tuple[Source, SourceVersion]]:
    """Select the same active sources for catalogue rows and workspace counts."""
    latest_by_source: dict[str, SourceVersion] = {}
    for record in snapshot.records.values():
        if isinstance(record, SourceVersion) and record.id not in hidden:
            previous = latest_by_source.get(record.source_ref.id)
            if previous is None or record.sequence > previous.sequence:
                latest_by_source[record.source_ref.id] = record
    return [
        (source, latest_by_source[source.id])
        for source in snapshot.records.values()
        if isinstance(source, Source) and source.id not in hidden and source.id in latest_by_source
    ]


def _list_sources(snapshot: Snapshot) -> dict[str, Any]:
    hidden = _withdrawn_or_purged_ids(snapshot)
    extraction_to_version = {
        record.id: record.source_version_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Extraction)
    }

    passages_per_version: dict[str, int] = {}
    for record in snapshot.records.values():
        if isinstance(record, Passage):
            ver_id = extraction_to_version.get(record.extraction_ref.id)
            if ver_id:
                passages_per_version[ver_id] = passages_per_version.get(ver_id, 0) + 1

    sources_list: list[dict[str, Any]] = []
    for record, latest in _latest_visible_sources(snapshot, hidden):
        sources_list.append(
            {
                "id": record.id,
                "title": record.title,
                "language": record.language,
                "version_id": latest.id,
                "sequence": latest.sequence,
                "byte_length": latest.blob.byte_length,
                "media_type": latest.blob.media_type,
                "sha256": latest.blob.sha256,
                "context": latest.context.model_dump(),
                "tags": latest.context.tags,
                "passages": passages_per_version.get(latest.id, 0),
            }
        )

    sources_list.sort(key=lambda s: str(s["title"]).lower())
    return {
        "schema_version": "research-sources-local/1",
        "project_id": snapshot.project.id,
        "project_title": snapshot.project.title,
        "project_language": snapshot.project.language,
        "sources": sources_list,
    }


def get_source(project: str | Path, source_id: str) -> dict[str, Any]:
    """Retrieve full details of a specific source including its passages."""
    repository = Repository(project)
    snapshot = repository.snapshot()
    return _get_source(repository, snapshot, source_id)


def _get_source(
    repository: Repository,
    snapshot: Snapshot,
    source_id: str,
    *,
    include_text: bool = True,
    passage_ids: set[str] | None = None,
    strict_text: bool = False,
) -> dict[str, Any]:
    """Read source details from one verified view; exports may bound disclosure."""

    source = snapshot.get(Reference(id=source_id), Source)

    withdrawn_or_purged = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone) and record.operation in ("withdraw", "purge")
    }
    if source.id in withdrawn_or_purged:
        raise ResearchError("Source has been withdrawn or purged")

    versions = [
        v
        for v in snapshot.records.values()
        if isinstance(v, SourceVersion)
        and v.source_ref.id == source.id
        and v.id not in withdrawn_or_purged
    ]
    if not versions:
        raise ResearchError("Source has no active versions")
    latest = max(versions, key=lambda v: v.sequence)

    extraction_ids = {
        rec.id
        for rec in snapshot.records.values()
        if isinstance(rec, Extraction) and rec.source_version_ref.id == latest.id
    }
    passages = [
        rec
        for rec in snapshot.records.values()
        if isinstance(rec, Passage)
        and rec.extraction_ref.id in extraction_ids
        and (passage_ids is None or rec.id in passage_ids)
    ]
    passages.sort(key=lambda p: (p.start, p.end))
    # The detail response exposes verbatim text, so verify it against retained
    # bytes just as citations do. Snapshot caches each decoded blob by digest.
    for passage in passages:
        repository.quote(snapshot, passage)

    full_text = ""
    extractions = [
        rec
        for rec in snapshot.records.values()
        if isinstance(rec, Extraction) and rec.id in extraction_ids
    ]
    if extractions and include_text:
        chk = extractions[0].text_blob.sha256
        if chk in snapshot.texts:
            full_text = snapshot.texts[chk]
        elif strict_text:
            try:
                full_text = repository.read_blob(extractions[0].text_blob).decode("utf-8")
            except UnicodeError as exc:
                raise ResearchError(
                    "Retained source text is not valid UTF-8; cannot export full text"
                ) from exc
        else:
            with contextlib.suppress(ResearchError, OSError):
                full_text = repository.read_blob(extractions[0].text_blob).decode(
                    "utf-8", errors="replace"
                )
    if include_text and not full_text and passages:
        full_text = "\n\n".join(p.verbatim for p in passages if p.verbatim)

    return {
        "id": source.id,
        "title": source.title,
        "language": source.language,
        "version_id": latest.id,
        "sequence": latest.sequence,
        "byte_length": latest.blob.byte_length,
        "media_type": latest.blob.media_type,
        "sha256": latest.blob.sha256,
        "text": full_text,
        "context": latest.context.model_dump(),
        "tags": latest.context.tags,
        "passages": [
            {
                "id": p.id,
                "start": p.start,
                "end": p.end,
                "verbatim": p.verbatim,
            }
            for p in passages
        ],
    }


def claim_confidence(value: object) -> ClaimConfidence:
    """Normalise a supplied claim confidence without replacing invalid input."""
    if isinstance(value, str):
        text = value.strip().lower()
        for candidate in CLAIM_CONFIDENCES:
            if text == candidate:
                return candidate
    raise ResearchError("Claim confidence must be hypothetical, evidenced or disputed")


def evidence_relation(value: object) -> EvidenceRelation:
    """Normalise a supplied evidence relation without changing its meaning."""
    if isinstance(value, str):
        text = value.strip().lower()
        for candidate in EVIDENCE_RELATIONS:
            if text == candidate:
                return candidate
    raise ResearchError(
        "Evidence relation must be supports, contradicts, qualifies or contextualizes"
    )


def create_claim(
    project: str | Path,
    *,
    title: str,
    statement: str,
    confidence: ClaimConfidence = "hypothetical",
    time_period: str | None = None,
    place: str | None = None,
    actors: list[str] | None = None,
    dossier_id: str | None = None,
    tags: list[str] | None = None,
    actor: str = "local-author",
) -> dict[str, Any]:
    """Create one authored claim with optional period, place, actors and dossier link.

    Returns ``research-claim-local/1``; the claim is an author assertion, not
    a verified historical fact.
    """
    repository = Repository(project)
    snapshot = repository.snapshot()

    dossier_ref = None
    if dossier_id:
        dossier = snapshot.latest(dossier_id, Dossier)
        dossier_ref = reference(dossier)
        require_active_dossier_association(snapshot, dossier_ref)

    scope = ClaimScope(
        time_period=time_period.strip() if time_period else None,
        place=place.strip() if place else None,
        actors=[a.strip() for a in (actors or []) if a.strip()],
    )

    values = envelope(snapshot.project.id, actor)
    claim = Claim(
        id=values["id"],
        project_id=values["project_id"],
        created_at=values["created_at"],
        created_by=values["created_by"],
        title=title.strip(),
        statement=statement.strip(),
        confidence=confidence,
        scope=scope,
        dossier_ref=dossier_ref,
        tags=[t.strip() for t in (tags or []) if t.strip()],
    )

    new_snapshot = repository.commit([claim], {}, snapshot)
    return {
        "schema_version": "research-claim-local/1",
        "claim_id": claim.id,
        "title": claim.title,
        "confidence": claim.confidence,
        "snapshot": new_snapshot.digest,
        "warnings": period_warnings(claim.scope.time_period),
    }


def list_claims(project: str | Path, *, dossier_id: str | None = None) -> dict[str, Any]:
    """Return claims and their selection context from one accepted snapshot."""
    kinds = {"claim", "evidence_link"} if dossier_id else {"claim"}
    return _list_claims(Repository(project).snapshot(kinds=frozenset(kinds)), dossier_id=dossier_id)


def _list_claims(snapshot: Snapshot, *, dossier_id: str | None = None) -> dict[str, Any]:
    withdrawn_or_purged = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone) and record.operation in ("withdraw", "purge")
    }

    source_support: dict[tuple[str, int], int] = {}
    if dossier_id:
        for record in snapshot.records.values():
            if (isinstance(record, EvidenceLink) and record.relation == "supports"
                    and record.id not in withdrawn_or_purged and record.passage_ref.id not in withdrawn_or_purged):
                key = (record.claim_ref.id, record.claim_ref.revision)
                source_support[key] = source_support.get(key, 0) + 1

    claims_list: list[dict[str, Any]] = []
    for record in snapshot.records.values():
        if not isinstance(record, Claim) or record.id in withdrawn_or_purged:
            continue
        if dossier_id and (record.dossier_ref is None or record.dossier_ref.id != dossier_id):
            continue
        claims_list.append(
            {
                "id": record.id,
                "revision": record.revision,
                "title": record.title,
                "statement": record.statement,
                "confidence": record.confidence,
                "scope": {
                    "time_period": record.scope.time_period,
                    "place": record.scope.place,
                    "actors": record.scope.actors,
                },
                "dossier_id": record.dossier_ref.id if record.dossier_ref else None,
                "dossier_revision": record.dossier_ref.revision if record.dossier_ref else None,
                **({"source_support_links": source_support.get((record.id, record.revision), 0)} if dossier_id else {}),
                "tags": record.tags,
                "created_at": record.created_at,
                "created_by": record.created_by,
            }
        )

    claims_list.sort(key=lambda c: str(c["created_at"]), reverse=True)
    return {
        "schema_version": "research-claims-local/2",
        "claims": claims_list,
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
    }


def _timeline_data(
    repository: Repository, snapshot: Snapshot, *, dossier_id: str | None = None
) -> dict[str, Any]:
    del repository
    return timeline_data(snapshot, dossier_id=dossier_id)


def timeline(
    project: str | Path, dossier_id: str | None = None, *,
    mode: TimelineMode = "calendar", manuscript: str | Path | None = None,
    edition: str | None = None, language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Read authored calendar or story order, or validate reading order for one edition."""
    if mode not in TIMELINE_MODES:
        raise ResearchError("Timeline mode must be calendar, story or reading")
    if mode != "reading" and any(value is not None for value in (manuscript, edition, language, project_config)):
        raise ResearchError("Manuscript selection requires reading mode")
    if edition is not None and manuscript is not None:
        raise ResearchError("Choose either an edition or an explicit manuscript")
    repository = Repository(project)
    if mode == "calendar":
        snapshot = repository.snapshot(kinds=frozenset({"claim"}))
        return _timeline_data(repository, snapshot, dossier_id=dossier_id)
    if mode == "story":
        snapshot = repository.snapshot(kinds=frozenset({"claim", "claim_relation"}))
        return story_timeline_data(snapshot, dossier_id=dossier_id)

    from ..config import read_explicit_project_config
    from ..manuscript_editions import edition_settings, parse_editions
    from ..workspace import configured_manuscript

    settings = read_explicit_project_config(repository.root) if project_config is None else dict(project_config)
    if edition is not None:
        entry = parse_editions(settings.get("manuscript_editions", {})).get(edition)
        if entry is None:
            raise ResearchError("Unknown edition ID in the selected project's manuscript_editions")
        path = repository.root / entry["path"]
        if path.resolve() != path:
            raise ResearchError("Selected edition path is redirected")
        manuscript = path
    elif manuscript is None:
        manuscript = configured_manuscript(repository.root, project_config=settings)
    snapshot = repository.snapshot(kinds=frozenset({"claim", "manuscript_claim_link"}))
    review = None
    if manuscript is not None:
        relative = Path(manuscript)
        path = relative if relative.is_absolute() else repository.root / relative
        settings = edition_settings(path, settings, root=repository.root)
        review = read_manuscript_review(repository, snapshot, manuscript, language=language, project_config=settings)
    return reading_timeline_data(snapshot, review, dossier_id=dossier_id)


def _reviewed_snapshot(
    snapshot: Snapshot, expected_snapshot: str | None, expected_project_id: str | None = None
) -> None:
    if expected_project_id is not None:
        try:
            Reference(id=expected_project_id)
        except ValidationError:
            raise ResearchError("Expected project ID must be a complete UUID URN") from None
        if snapshot.project.id != expected_project_id:
            raise ResearchConflictError(
                "Research project changed; review the selected project before saving"
            )
    if expected_snapshot is not None:
        if not isinstance(expected_snapshot, str) or not re.fullmatch(
            r"[0-9a-f]{64}", expected_snapshot
        ):
            raise ResearchError("Expected snapshot must be a SHA-256 digest")
        if snapshot.digest != expected_snapshot:
            raise ResearchConflictError(
                "Research snapshot changed; review the current context before saving"
            )


def create_claim_relation(
    project: str | Path,
    from_claim_id: str,
    to_claim_id: str,
    *,
    relation: str = "causes",
    rationale: str | None = None,
    from_claim_revision: int | None = None,
    to_claim_revision: int | None = None,
    expected_snapshot: str | None = None,
    expected_project_id: str | None = None,
    actor: str = "local-author",
) -> dict[str, Any]:
    """Explicitly record an author's relationship between pinned claims."""
    if rationale is not None and not isinstance(rationale, str):
        raise ResearchError("Relation rationale must be a string or null")
    repository = Repository(project)
    snapshot = repository.snapshot()
    _reviewed_snapshot(snapshot, expected_snapshot, expected_project_id)
    unavailable = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone)
    }

    def endpoint(identifier: str, revision: int | None) -> Claim:
        if not isinstance(identifier, str):
            raise ResearchError("Claim identifier must be a string")
        if revision is not None and (type(revision) is not int or revision < 1):
            raise ResearchError("Claim revision must be a positive integer")
        if identifier in unavailable:
            raise ResearchError("Claim has been withdrawn or purged")
        try:
            return (
                snapshot.latest(identifier, Claim)
                if revision is None
                else snapshot.get(Reference(id=identifier, revision=revision), Claim)
            )
        except ValidationError:
            raise ResearchError("Invalid claim reference") from None

    first, second = (
        endpoint(from_claim_id, from_claim_revision),
        endpoint(to_claim_id, to_claim_revision),
    )
    try:
        relation_type = normalize_claim_relation(relation)
        recorded = ClaimRelation(
            **envelope(snapshot.project.id, actor),
            schema_version="research-local/10" if relation_type == "precedes" else "research-local/6",
            from_claim_ref=reference(first),
            to_claim_ref=reference(second),
            relation=relation_type,
            rationale=rationale.strip() or None if rationale else None,
        )
    except (ValidationError, ValueError):
        raise ResearchError(
            "Invalid claim relation; choose causes, results_in or precedes, distinct claims and bounded rationale"
        ) from None
    accepted = repository.commit([recorded], {}, snapshot)
    return {
        "schema_version": ("research-claim-relation-local/2" if relation_type == "precedes"
                           else "research-claim-relation-local/1"),
        "relation_id": recorded.id,
        "relation": recorded.relation,
        "from_claim_id": first.id,
        "from_claim_revision": first.revision,
        "to_claim_id": second.id,
        "to_claim_revision": second.revision,
        "snapshot": accepted.digest,
    }


def list_claim_relations(
    project: str | Path,
    claim_id: str | None = None,
    include_retracted: bool = False,
) -> dict[str, Any]:
    """Read recorded pins and flag newer endpoint revisions without retargeting."""
    if type(include_retracted) is not bool:
        raise ResearchError("include_retracted must be a boolean")
    snapshot = Repository(project).snapshot()
    return _list_claim_relations(snapshot, claim_id=claim_id, include_retracted=include_retracted)


def _list_claim_relations(
    snapshot: Snapshot, *, claim_id: str | None = None, include_retracted: bool = False
) -> dict[str, Any]:
    unavailable = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone)
    }
    selected = [
        record
        for record in snapshot.records.values()
        if isinstance(record, ClaimRelation)
        and record.id not in unavailable
        and (include_retracted or record.state == "active")
        and (claim_id is None or claim_id in (record.from_claim_ref.id, record.to_claim_ref.id))
    ]
    selected.sort(key=lambda record: (record.created_at, record.id), reverse=True)
    return {
        "schema_version": ("research-claim-relations-local/2" if any(record.relation == "precedes" for record in selected)
                           else "research-claim-relations-local/1"),
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "archive_schema_version": snapshot.manifest.schema_version,
        "relations": [claim_relation_view(snapshot, record) for record in selected],
    }


def link_evidence(
    project: str | Path,
    *,
    claim_id: str,
    passage_id: str,
    relation: EvidenceRelation = "supports",
    rationale: str | None = None,
    reviewer: str = "author",
    actor: str = "local-author",
    expected_snapshot: str | None = None,
    expected_claim_revision: int | None = None,
    expected_project_id: str | None = None,
) -> dict[str, Any]:
    """Link one retained passage to a claim with an explicit interpretation.

    ``expected_*`` guards reject changed reviewed context; returns
    ``research-evidence-link-local/1``. The link records your reading, not proof.
    """
    repository = Repository(project)
    snapshot = repository.snapshot()

    _reviewed_snapshot(snapshot, expected_snapshot, expected_project_id)
    claim = snapshot.latest(claim_id, Claim)
    if expected_claim_revision is not None:
        if type(expected_claim_revision) is not int or expected_claim_revision < 1:
            raise ResearchError("Expected claim revision must be a positive integer")
        if claim.revision != expected_claim_revision:
            raise ResearchConflictError(
                "Claim revision changed; review the current claim before saving"
            )
    passage = snapshot.get(Reference(id=passage_id), Passage)
    if (
        expected_snapshot is not None
        or expected_claim_revision is not None
        or expected_project_id is not None
    ) and repository.citation(snapshot, passage)["availability"] != "available":
        raise ResearchError("Selected evidence source has been withdrawn or purged")

    values = envelope(snapshot.project.id, actor)
    link = EvidenceLink(
        id=values["id"],
        project_id=values["project_id"],
        created_at=values["created_at"],
        created_by=values["created_by"],
        claim_ref=reference(claim),
        passage_ref=reference(passage),
        relation=relation,
        rationale=rationale.strip() if rationale else None,
        reviewer=reviewer.strip(),
    )

    new_snapshot = repository.commit([link], {}, snapshot)
    return {
        "schema_version": "research-evidence-link-local/1",
        "evidence_link_id": link.id,
        "claim_id": claim.id,
        "passage_id": passage.id,
        "relation": link.relation,
        "snapshot": new_snapshot.digest,
    }


def list_evidence_links(project: str | Path, *, claim_id: str | None = None) -> dict[str, Any]:
    """List current evidence links, optionally filtered to one claim.

    Withdrawn and purged targets are omitted; returns
    ``research-evidence-links-local/1``.
    """
    repository = Repository(project)
    snapshot = repository.snapshot()
    return _list_evidence_links(repository, snapshot, claim_id=claim_id)


def _list_evidence_links(
    repository: Repository, snapshot: Snapshot, *, claim_id: str | None = None
) -> dict[str, Any]:
    withdrawn_or_purged = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone) and record.operation in ("withdraw", "purge")
    }

    links_list: list[dict[str, Any]] = []
    reader = EvidenceCitationReader(repository, snapshot)
    for record in snapshot.records.values():
        if not isinstance(record, EvidenceLink) or record.id in withdrawn_or_purged:
            continue
        if claim_id and record.claim_ref.id != claim_id:
            continue

        claim_latest = snapshot.records.get(record.claim_ref.id)
        claim_latest_revision = (
            claim_latest.revision if isinstance(claim_latest, Claim) else record.claim_ref.revision
        )
        citation = reader.read(record.passage_ref)
        links_list.append(
            {
                "id": record.id,
                "revision": record.revision,
                "claim_id": record.claim_ref.id,
                "claim_revision": record.claim_ref.revision,
                "claim_latest_revision": claim_latest_revision,
                "passage_id": record.passage_ref.id,
                "relation": record.relation,
                "rationale": record.rationale,
                "reviewer": record.reviewer,
                "citation": citation,
                "created_at": record.created_at,
                "created_by": record.created_by,
            }
        )

    links_list.sort(key=lambda item: str(item["created_at"]), reverse=True)
    return {
        "schema_version": "research-evidence-links-local/1",
        "evidence_links": links_list,
    }


def record_decision(
    project: str | Path,
    *,
    title: str,
    rationale: str,
    claim_id: str | None = None,
    deviation_from_fact: bool = False,
    impact_on_plot: str | None = None,
    dossier_ids: list[str] | None = None,
    actor: str = "local-author",
) -> dict[str, Any]:
    """Record one authored decision with rationale and optional claim/dossier links.

    Returns ``research-decision-local/1``; a checked deviation marks an
    explicit departure from the evidence, not its accuracy.
    """
    repository = Repository(project)
    snapshot = repository.snapshot()

    claim_ref = None
    if claim_id:
        claim = snapshot.latest(claim_id, Claim)
        claim_ref = reference(claim)

    dossier_refs = []
    if dossier_ids:
        for did in dict.fromkeys(dossier_ids):
            if did.strip():
                dossier = snapshot.latest(did.strip(), Dossier)
                selected = reference(dossier)
                require_active_dossier_association(snapshot, selected)
                dossier_refs.append(selected)

    values = envelope(snapshot.project.id, actor)
    decision = Decision(
        id=values["id"],
        project_id=values["project_id"],
        created_at=values["created_at"],
        created_by=values["created_by"],
        title=title.strip(),
        rationale=rationale.strip(),
        claim_ref=claim_ref,
        deviation_from_fact=deviation_from_fact,
        impact_on_plot=impact_on_plot.strip() if impact_on_plot else None,
        dossier_refs=dossier_refs,
    )

    new_snapshot = repository.commit([decision], {}, snapshot)
    return {
        "schema_version": "research-decision-local/1",
        "decision_id": decision.id,
        "title": decision.title,
        "deviation_from_fact": decision.deviation_from_fact,
        "dossier_ids": [ref.id for ref in decision.dossier_refs],
        "snapshot": new_snapshot.digest,
    }


def acknowledge_decision(
    project: str | Path,
    decision_id: str,
    dossier_id: str,
    *,
    expected_snapshot: str,
    expected_decision_revision: int,
    expected_dossier_revision: int,
    status: Literal["applied", "review_needed"],
    note: str | None = None,
    actor: str = "local-author",
) -> dict[str, Any]:
    """Append an explicit author's acknowledgement; never edit or verify their prose."""
    repository = Repository(project)
    snapshot = repository.snapshot()
    if snapshot.digest != expected_snapshot:
        raise ResearchConflictError("Research snapshot changed; reload before acknowledging")
    decision, dossier = _acknowledgement_records(
        snapshot, decision_id, dossier_id, expected_decision_revision, expected_dossier_revision,
    )
    impact = editorial.decision_graph(snapshot, decision_id=decision_id).get(decision_id)
    if impact is None or dossier_id not in {entry["id"] for entry in impact["dossiers"]}:
        raise ResearchError("Acknowledge only a dossier explicitly associated with this decision")
    if (
        not isinstance(status, str)
        or status not in {"applied", "review_needed"}
        or not isinstance(actor, str)
        or not actor.strip()
        or (note is not None and not isinstance(note, str))
    ):
        raise ResearchError(
            "Acknowledgement requires an explicit valid status, actor and optional text note"
        )
    previous = latest_acknowledgements(snapshot.records.values()).get((decision_id, dossier_id))
    try:
        acknowledgement = DecisionAcknowledgement(
            **envelope(snapshot.project.id, actor.strip()),
            decision_ref=reference(decision),
            dossier_ref=reference(dossier),
            status=status,
            note=note.strip() or None if note is not None else None,
            supersedes_ref=reference(previous) if previous else None,
        )
    except ValidationError:
        raise ResearchError("Invalid acknowledgement fields; check actor and note size") from None
    committed = repository.commit([acknowledgement], {}, snapshot)
    return {
        "schema_version": "research-decision-acknowledgement-local/1",
        "project_id": snapshot.project.id,
        "acknowledgement_id": acknowledgement.id,
        "snapshot": committed.digest,
        "decision_id": decision.id,
        "decision_revision": decision.revision,
        "dossier_id": dossier.id,
        "dossier_revision": dossier.revision,
        "status": acknowledgement.status,
        "note": acknowledgement.note,
        "actor": acknowledgement.created_by,
        "created_at": acknowledgement.created_at,
        "supersedes_id": previous.id if previous else None,
    }


def decision_impact(project: str | Path, decision_id: str) -> dict[str, Any]:
    """Inspect explicit affected dossiers and revision pins without writing."""
    return editorial.decision_impact(
        project, decision_id, outline=lambda body: list(extract_sections(body))
    )


def _editorial_review_data(repository: Repository, snapshot: Snapshot) -> dict[str, Any]:
    del repository
    return editorial.editorial_review_data(
        snapshot, outline=lambda body: list(extract_sections(body))
    )


def editorial_review(project: str | Path) -> dict[str, Any]:
    """List structural review candidates, never semantic or quality verdicts."""
    repository = Repository(project)
    snapshot = repository.snapshot()
    return _editorial_review_data(repository, snapshot)


def prepare_pin_review_batch(
    project: str | Path,
    actions: Sequence[Mapping[str, Any]],
    *,
    actor: str = "local-author",
) -> dict[str, Any]:
    """Prepare an atomic revision batch packet for explicit pin-review actions."""
    return editorial.prepare_pin_review_batch(project, actions, actor=actor)


def list_decisions(project: str | Path) -> dict[str, Any]:
    """List current author decisions; returns ``research-decisions-local/1``."""
    return _list_decisions(Repository(project).snapshot())


def _list_decisions(snapshot: Snapshot) -> dict[str, Any]:
    withdrawn_or_purged = {
        record.target_ref.id
        for record in snapshot.records.values()
        if isinstance(record, Tombstone) and record.operation in ("withdraw", "purge")
    }

    decisions_list: list[dict[str, Any]] = []
    for record in snapshot.records.values():
        if not isinstance(record, Decision) or record.id in withdrawn_or_purged:
            continue
        decisions_list.append(
            {
                "id": record.id,
                "revision": record.revision,
                "title": record.title,
                "rationale": record.rationale,
                "claim_id": record.claim_ref.id if record.claim_ref else None,
                "claim_revision": record.claim_ref.revision if record.claim_ref else None,
                "dossier_ids": [ref.id for ref in record.dossier_refs],
                "deviation_from_fact": record.deviation_from_fact,
                "impact_on_plot": record.impact_on_plot,
                "created_at": record.created_at,
                "created_by": record.created_by,
            }
        )

    decisions_list.sort(key=lambda d: str(d["created_at"]), reverse=True)
    return {
        "schema_version": "research-decisions-local/1",
        "decisions": decisions_list,
    }


def project_status(project: str | Path) -> dict[str, Any]:
    """Read verified metadata and active counts without preparing catalogue rows."""
    counts = {"dossier": 0, "claim": 0, "decision": 0}
    snapshot = Repository(project).snapshot(kinds=frozenset({"source", "source_version", *counts}))
    hidden = _withdrawn_or_purged_ids(snapshot)
    for record in snapshot.records.values():
        if record.kind in counts and record.id not in hidden:
            counts[record.kind] += 1
    return {
        "project_id": snapshot.project.id,
        "project_title": snapshot.project.title,
        "project_language": snapshot.project.language,
        "sources_count": len(_latest_visible_sources(snapshot, hidden)),
        "dossiers_count": counts["dossier"],
        "claims_count": counts["claim"],
        "decisions_count": counts["decision"],
    }


def project_overview(project: str | Path) -> dict[str, Any]:
    """Collect dashboard lists from one verified archive view, without caching."""
    repository = Repository(project)
    snapshot = repository.snapshot()
    return _project_overview(snapshot, root=repository.root)


def _project_overview(
    snapshot: Snapshot,
    *,
    root: Path | None = None,
    settings: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "project_id": snapshot.project.id,
        "project_title": snapshot.project.title,
        "project_language": snapshot.project.language,
    }
    dossiers_listing = _list_dossiers(snapshot, root=root, settings=settings)
    for key, listing in (
        ("sources", _list_sources(snapshot)),
        ("dossiers", dossiers_listing),
        ("claims", _list_claims(snapshot)),
        ("decisions", _list_decisions(snapshot)),
    ):
        data[key] = listing[key]
        data[key + "_count"] = len(listing[key])
    data["dossier_collections"] = dossiers_listing["collections"]
    data["unassigned_dossier_ids"] = dossiers_listing["unassigned_dossier_ids"]
    return data
