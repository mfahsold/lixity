"""Dashboard rendering and artifact discovery for the native server.

These helpers are pure with respect to HTTP: they take paths and options and
return content, which keeps them independent of the request layer.
"""

from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from threading import BoundedSemaphore
from typing import Any

from .._json import dumps_bytes
from ..analysis_intents import has_retained_scene_intents, scene_intent_context
from ..characters import reader_character_report, resolve_character_settings
from ..config import (
    CUE_PATTERNS_BY_LANGUAGE,
    load_project_config,
    resolve_thresholds,
    validate_author_name,
)
from ..dossier_draft_settings import AUTOMATIC_LOCATION_NAMES, DOSSIER_DRAFT_SETTINGS_KEY
from ..io import FileSizeLimitError, FileUtils
from ..language import get_language_profile
from ..log import get_logger, log_event
from ..manuscript_editions import edition_settings, parse_editions
from ..markdown_parser import reuse_chapter_spans
from ..markers import list_markers
from ..models import CORPUS_DETAIL_KEYS, CorpusConfig
from ..pipeline import (
    DocumentAnalysis,
    analyze_document,
    resolve_document_config,
    supplementary_reports,
)
from ..project_identity import manuscript_identity_check, project_title
from ..publication_metadata import load_publication
from ..sentences import reuse_sentence_spans
from ..style_fingerprint import FingerprintThresholds
from ..tense_context import SCHEMA as TENSE_CONTEXT_SCHEMA
from ..ui import render_analysis
from ..ui.dashboard import render_analysis_utf8
from ..ui.manuscript_document import reader_blocks
from ..ui.render_contracts import DashboardContent, DashboardOptions
from .constants import MAX_DASHBOARD_SOURCE_BYTES, NATIVE_UI_ACTIONS
from .middleware import ANALYSIS_OVERRIDE_KEYS, load_selected_project_config
from .pdf_context import manuscript_pdf_token, project_settings_token, research_context_token
from .reader_evidence import ReaderEvidenceBatches

_logger = get_logger("server")
_BUILD_SLOTS = BoundedSemaphore(2)


@contextmanager
def _dashboard_build() -> Iterator[None]:
    queued = time.monotonic()
    with _BUILD_SLOTS, reuse_sentence_spans(), reuse_chapter_spans():
        log_event(_logger, "dashboard_build_slot", logging.DEBUG,
                  wait_ms=round((time.monotonic() - queued) * 1000))
        yield


def sanitize_filename(raw: str | None) -> str:
    """Sanitizes a manuscript file name to prevent directory traversal."""
    name = os.path.basename(str(raw or "").strip())
    if not re.match(r"^[\w.\- ()äöüÄÖÜß]+\.(md|markdown|txt)$", name, re.IGNORECASE):
        return "manuscript.md"
    return name



def collect_artifacts(exports_dir: str) -> list[dict[str, Any]]:
    """Collects export artifacts from the given directory safely."""
    artifacts: list[dict[str, Any]] = []
    if not os.path.isdir(exports_dir):
        return artifacts
    try:
        entries = sorted(os.listdir(exports_dir))
    except OSError:
        return artifacts

    for name in entries:
        path = os.path.join(exports_dir, name)
        if not os.path.isfile(path):
            continue
        ext = os.path.splitext(name)[1].lower()
        if ext in (".pdf", ".epub", ".html", ".json"):
            try:
                size_kb = os.path.getsize(path) / 1024.0
            except OSError:
                size_kb = 0.0
            artifacts.append({
                "name": name,
                "size_kb": size_kb,
                "href": f"/artifact/{name}",
            })
    return artifacts



def read_workspace_source(path: str) -> tuple[str, str]:
    """Apply the workspace analysis limit before decoding or parsing a source."""
    try:
        return FileUtils.read_source_snapshot(path, maximum=MAX_DASHBOARD_SOURCE_BYTES)
    except FileSizeLimitError as exc:
        raise FileSizeLimitError("Manuscript exceeds the 16 MiB workspace analysis limit") from exc


# Settings saves render the next dashboard before committing the project file.
_DASHBOARD_OVERRIDES = {
    "preserve_line_breaks", "register_profiles", "chapter_registers", "characters", "excerpt", "genre_corridor",
    CUE_PATTERNS_BY_LANGUAGE, "frequent_word_exclusions", "motif_regexes_by_language", *CORPUS_DETAIL_KEYS,
} | ANALYSIS_OVERRIDE_KEYS


def _reader_characters(
    text: str, settings: Mapping[str, Any], config: CorpusConfig, analysis: DocumentAnalysis,
    motifs: Mapping[str, Any] | None,
) -> tuple[dict[str, Any] | None, tuple[str, ...]]:
    try:
        selection = resolve_character_settings(None, settings)
        report = reader_character_report(text, selection, config, analysis.paragraphs)
    except ValueError as exc:
        return {"error": str(exc)}, ()
    return report, selection.frequent_names(motifs)


def _literary_source_identity(
    source_input: str | None,
    token_root: str | Path | None,
    research_root: str | Path | None,
    *,
    readable: bool,
) -> str:
    """Bind dossier references to a project-relative manuscript path."""
    if not readable or not source_input or not token_root:
        return ""
    source = Path(source_input).resolve()
    root = Path(token_root).resolve()
    if not source.is_relative_to(root) or Path(research_root or root).resolve() != root:
        return ""
    relative = source.relative_to(root).as_posix()
    return sha256(f"lixity-literary-source/1\0{relative}".encode()).hexdigest()


@_dashboard_build()
def build_server_dashboard(
    source_input: str | None,
    language: str = "en",
    title: str | None = None,
    thresholds: FingerprintThresholds | None = None,
    controls: bool = True,
    api_base: str = "/api",
    exports_dir: str | None = None,
    debug: bool = False,
    project_root: str | Path | None = None,
    research_root: str | Path | None = None,
    identity_settings_override: Mapping[str, Any] | None = None,
    project_config_bytes: bytes | None = None,
    strict_source: bool = False,
    *,
    project_create_base: str = "",
    encode_html: bool = False,
    source_snapshot: tuple[str, str] | None = None,
    check_current: Callable[[], None] | None = None,
) -> tuple[str | bytes, dict[str, Any]]:
    """Generates the interactive dashboard HTML and returns (html, info_dict)."""
    if check_current is not None:
        check_current()
    text = ""
    is_empty = True
    manuscript_name = ""
    is_missing = False
    manuscript_readable = False
    manuscript_source_sha256 = ""

    if source_input:
        if source_snapshot is not None:
            text, manuscript_source_sha256 = source_snapshot
            manuscript_readable = True
            is_empty = not text.strip()
            manuscript_name = os.path.basename(source_input)
        elif os.path.isfile(source_input):
            try:
                text, manuscript_source_sha256 = read_workspace_source(source_input)
                manuscript_readable = True
                is_empty = not text.strip()
                manuscript_name = os.path.basename(source_input)
            except FileSizeLimitError:
                raise
            except OSError:
                if strict_source:
                    raise
                text = ""
        else:
            if strict_source:
                raise OSError("The selected manuscript is missing")
            is_missing = True
            manuscript_name = os.path.basename(source_input)

    token_root = project_root or (Path(source_input).parent if source_input else None)
    settings_token = project_settings_token(token_root, source_input, config_bytes=project_config_bytes)
    source_is_file = bool(source_input and os.path.isfile(source_input))
    settings = load_selected_project_config(
        source_input,
        project_root=project_root,
        include_edition=False,
    )
    identity_settings = settings
    if project_root is None and source_input and not source_is_file:
        identity_settings = load_project_config(Path(source_input).parent)
    if project_root is None and not source_is_file:
        # Legacy missing-source views retain project-local identity without
        # interpreting unrelated ambient analysis settings as measured prose.
        settings = {**settings, **{key: identity_settings.get(key, {})
                                  for key in ("register_profiles", "chapter_registers")}}
        settings.pop("characters", None)
        if "characters" in identity_settings:
            settings["characters"] = identity_settings["characters"]
    if identity_settings_override is not None:
        identity_settings = {**identity_settings, **identity_settings_override}
        settings = {**settings, **{key: value for key, value in identity_settings_override.items()
                                  if key in _DASHBOARD_OVERRIDES}}
    editions = identity_settings.get("manuscript_editions", {})
    interface_language = settings.get("language", "en") if controls and editions else None
    if interface_language in ("auto", "generic"):
        interface_language = None
    if source_is_file and source_input and (project_root is None or editions):
        settings = edition_settings(source_input, {**settings, "manuscript_editions": editions}, root=project_root)
    config, resolved = resolve_document_config(text, language, project_config=settings)
    edition_position_key = ""
    if controls and project_root and source_input:
        for edition_id, entry in parse_editions(editions).items():
            if Path(project_root) / entry["path"] == Path(source_input):
                edition_position_key = sha256(f"{project_root}\0{edition_id}".encode()).hexdigest()
                break
    status_labels = get_language_profile(interface_language).labels if interface_language else resolved.labels

    def _status_text(key: str, **values: Any) -> str:
        """Localized status text; a count of one picks the ``_one`` row."""
        chosen = key
        if values.get("count") == 1 and f"{key}_one" in status_labels:
            chosen = f"{key}_one"
        template = status_labels.get(chosen) or status_labels.get(key) or ""
        return template.format(**values) if template else key

    try:
        doc_title = project_title(source_input, text, identity_settings, title) if source_input else (
            title or identity_settings.get("title") or _status_text("status_no_project")
        )
    except ValueError:
        doc_title = Path(source_input).stem if source_input else _status_text("status_no_project")
    publication_error = ""
    try:
        publication_values: Mapping[str, Any] = load_publication(identity_settings).model_dump()
    except ValueError as exc:
        raw_publication = identity_settings.get("publication", {})
        publication_values = raw_publication if isinstance(raw_publication, Mapping) else {}
        publication_error = str(exc)
    raw_author = identity_settings.get("author_name", "")
    try:
        project_author = validate_author_name(raw_author)
    except ValueError:
        project_author = ""
    identity_check = manuscript_identity_check(
        text if manuscript_readable else None, doc_title, raw_author,
    )
    resolved_thresholds = thresholds or resolve_thresholds(project_config=settings)

    analysis_started = time.monotonic()
    analysis = analyze_document(
        text, config, resolved_thresholds, include_evidence=not controls, _defer_reader_evidence=controls,
    )
    if check_current is not None:
        check_current()
    evidence_batches = (ReaderEvidenceBatches(analysis.paragraphs, analysis.reader_sources, config, resolved)
                        if analysis.reader_sources else None)
    analysis_finished = time.monotonic()
    paragraphs, chapters = analysis.paragraphs, analysis.chapters
    markers = list_markers(text) if text else []
    open_markers = [marker for marker in markers if marker.state == "open"]

    artifacts = collect_artifacts(exports_dir) if exports_dir else []
    for artifact in artifacts:
        artifact["href"] = api_base.removesuffix("/api") + artifact["href"]
    # The header already carries the project's identity and scale (chapters,
    # words, file). The strip is reserved for real problems and operations, so
    # normal metadata is not reported twice.
    status_items = []
    if is_missing:
        status_items.append({"key": "manuscript", "state": "error",
                             "detail": f"{manuscript_name} ({_status_text('status_missing')})"})
    elif is_empty and manuscript_name:
        status_items.append({"key": "manuscript", "state": "warn",
                             "detail": f"{manuscript_name} ({_status_text('status_empty')})"})
    status_items += [
        {
            "key": "exports",
            "state": "ok",
            "detail": _status_text("status_exports_counts", count=len(artifacts)),
        },
        {
            "key": "markers",
            "state": "warn" if open_markers else "ok",
            "detail": _status_text("status_markers_open", count=len(open_markers)),
        },
    ]

    reports = supplementary_reports(text, config, analysis, scene_settings=settings.get("scene_analysis"))
    if check_current is not None:
        check_current()
    character_report, frequent_names = _reader_characters(text, settings, config, analysis, reports.get("motifs"))
    scenes = reports.get("scenes") or {}
    intent_context = scene_intent_context(manuscript_source_sha256, scenes, config) if manuscript_readable else None
    enabled_actions: tuple[str, ...] = NATIVE_UI_ACTIONS
    rehearsal = (
        intent_context is not None and source_input is not None and token_root is not None
        and (bool(intent_context.scenes) or has_retained_scene_intents(token_root, Path(source_input).resolve()))
    )
    if rehearsal:
        enabled_actions = (*enabled_actions, "analysis-intents")
    selected_token = manuscript_pdf_token(
        source_input,
        project_root=project_root,
        language=language,
        title=title,
        thresholds=resolved_thresholds,
        config_bytes=project_config_bytes,
    ) if manuscript_readable else ""
    evidence_view = ""
    if evidence_batches:
        identity = sha256(f"reader/1\0{api_base}\0{selected_token}\0{manuscript_source_sha256}".encode())
        identity.update(config.model_dump_json().encode())
        identity.update(TENSE_CONTEXT_SCHEMA.encode())
        grammar = paragraphs[0].tense_analysis
        if grammar is not None:
            # Use the model already measured, without invoking the parser again.
            identity.update(dumps_bytes({k: grammar.get(k) for k in (
                "schema_version", "policy", "model", "version", "runtime", "runtime_version", "language",
            )}))
        evidence_view = identity.hexdigest()
    render_started = time.monotonic()
    renderer = render_analysis_utf8 if encode_html else render_analysis
    html_doc = renderer(
        analysis,
        resolved,
        title=doc_title,
        flag_min_severity=resolved_thresholds.flag_min_severity,
        content=DashboardContent(
            reader_document=reader_blocks(text, config, analysis.paragraphs),
            status=status_items,
            characters=character_report,
            dialogue=reports.get("dialogue"),
            pacing=reports.get("pacing"),
            genre_corridor=reports.get("genre_corridor"),
            motifs=reports.get("motifs"),
            showing=reports.get("showing"),
            scenes=reports.get("scenes"),
            markers=markers,
            artifacts=artifacts,
        ),
        options=DashboardOptions(
            tense_available=resolved.has_tense_rules(config),
            controls=controls,
            api_base=api_base,
            manuscript_name=manuscript_name,
            current_language=language,
            interface_language=interface_language,
            edition_position_key=edition_position_key,
            enabled_actions=enabled_actions,
            nda_project_name=doc_title
            if source_input
            else title
            or (os.path.splitext(manuscript_name)[0] if manuscript_name and not is_missing else ""),
            debug=debug,
            project_author=project_author,
            identity_check=identity_check,
            author_setting_enabled=bool(source_input or project_root is not None),
            project_overview_enabled=bool(source_input or project_root is not None),
            project_create_base=project_create_base,
            publication=publication_values,
            publication_error=publication_error,
            site_publications=identity_settings.get("site_publications", {}),
            collaboration=identity_settings.get("collaboration"),
            location_names=identity_settings.get("locations", AUTOMATIC_LOCATION_NAMES),
            dossier_drafts=identity_settings.get(DOSSIER_DRAFT_SETTINGS_KEY),
            excerpt=settings.get("excerpt"),
            corpus_config=config,
            frequent_names=frequent_names,
            site_publication_context_token=research_context_token(
                project_root or (Path(source_input).parent if source_input else None)
            ),
            register_settings=settings,
            word_bank=identity_settings.get("word_bank", {}),
            project_token=settings_token,
            manuscript_source_sha256=manuscript_source_sha256,
            literary_source=_literary_source_identity(source_input, token_root, research_root, readable=manuscript_readable),
            manuscript_pdf_token=selected_token if not is_empty else "",
            scene_intents_token=selected_token if rehearsal else "",
            research_context_token=research_context_token(research_root or project_root),
            paragraph_evidence_view=evidence_view,
            paragraph_evidence_batches=evidence_batches.assignments if evidence_batches else {},
            paragraph_evidence_metadata=analysis.reader_metadata or {},
            external_diagram_library=True,
            live_workspace=controls,
        ),
    )

    if project_settings_token(token_root, source_input, config_bytes=project_config_bytes) != settings_token:
        raise ValueError("Project settings changed while rendering; retry")

    info = {
        "identity_check": identity_check,
        "chapters": len(chapters),
        "paragraphs": len(paragraphs),
        "flagged": sum(1 for p in paragraphs if p.severity >= resolved_thresholds.flag_min_severity),
        "artifacts": len(artifacts),
        "markers": len(open_markers),
        "language": resolved.name,
        "language_key": resolved.key,
        "is_empty": is_empty,
        "is_missing": is_missing,
        "manuscript_source_sha256": manuscript_source_sha256,
        "project_settings_token": settings_token,
        "corpus_config": config,
        "style_min_chapters": resolved_thresholds.min_chapters,
        "scene_intent_context": intent_context,
        "paragraph_evidence_view": evidence_view,
        "paragraph_evidence_batches": evidence_batches,
    }
    log_event(_logger, "dashboard_build", logging.DEBUG,
              analysis_ms=round((analysis_finished - analysis_started) * 1000),
              supplementary_ms=round((render_started - analysis_finished) * 1000),
              render_ms=round((time.monotonic() - render_started) * 1000),
              html_size=len(html_doc), html_unit="bytes" if encode_html else "codepoints",
              evidence_bytes=0)
    return html_doc, info
