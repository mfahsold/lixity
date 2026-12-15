"""lixity.ui.dashboard – Self-contained HTML reader and analysis renderer.

Renders an interactive stylometric report combining KPI cards, sentence rhythm bars,
diverging z-score heatmap, style reference, exploratory rank projections, chapter map,
and editor-visible work markers with floating tooltips.
"""

import html
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from ..diversity import MIN_TOKENS_LD
from ..language import ResolvedLanguage
from ..markers import Marker
from ..models import CorpusMetrics
from ..pipeline import DocumentAnalysis, paragraph_identity
from ..site import docs_url
from ..status import FEATURE_LAYERS, FLAG_MIN_SEVERITY
from ..style_fingerprint import (
    FEATURES,
    MIN_COMPARABLE_WORDS,
    PARAGRAPH_LAYER_Z_CUTOFF,
    Z_COLOR_LIMIT,
    FingerprintThresholds,
    StyleFingerprint,
    prepare_paragraph_layers,
    z_color,
)
from ..style_profile import (
    ChapterProfile,
    ParagraphProfile,
    default_mix_sensitive,
    flagged_paragraphs,
)
from ..workspace_labels import workspace_labels_for
from .analysis_identity import render_analysis_identity
from .analysis_navigation import analysis_workflow_sections, render_analysis_workflows
from .asset_bundle import (
    ASSET_DIR,
    DIAGRAM_LIBRARY_FILE,
    DIAGRAM_LIBRARY_ROUTE,
    MAP_LIBRARY_FILE,
    MAP_LIBRARY_ROUTE,
    NATIVE_AUDIO_SCRIPTS,
    PASSAGE_NAVIGATION_SCRIPT,
    PUBLICATION_SCRIPTS,
    PUBLICATION_STYLES,
    REPORT_SCRIPTS,
    REPORT_STYLES,
    SPEECH_BUNDLE_ROUTE,
    TELEPROMPTER_BUNDLE_ROUTE,
    TELEPROMPTER_SCRIPTS,
    WORKSPACE_SCRIPTS,
    WORKSPACE_STYLES,
    bundle_assets,
)
from .components import (
    ANALYSIS_SECTIONS,
    FAVICON_DATA_URI,
    analysis_language_options,
    analysis_outline_nav,
    artifacts_panel,
    attr_json,
    badge,
    chapter_link,
    checkbox_field,
    close_button,
    compact_control,
    comparison_legend,
    details_start,
    empty_state,
    form_field,
    help_term,
    kpi,
    kpi_group,
    kpi_row,
    label,
    license_terms,
    line_label,
    manuscript_pdf_controls,
    metric_reference_base,
    metric_reference_link,
    pane_ribbon,
    panel_formatters,
    panel_guide,
    panel_start,
    product_details,
    project_header,
    script_json,
    section_nav,
    select_control,
    status_banner,
    status_strip,
    support_lixity_link,
    table_wrap_start,
    tense_class,
    tense_label,
    ui_icon,
)
from .dimensions import style_dimensions
from .dossier_images import image_limits_attribute
from .heatmap import (
    render_heatmap_panel,
    render_metric_context,
    render_register_targets,
    render_style_passport_panel,
)
from .manuscript_document import ReaderBlock, reader_block_html, reader_blocks_with_coverage
from .manuscript_reader import (
    PARAGRAPH_COMPARISON_LAYERS,
    reading_controls,
    reading_metric_control,
)
from .markers_panel import render_markers_panel
from .modals import render_project_modals
from .narration import (
    render_characters_panel,
    render_dialogue_panel,
    render_motifs_panel,
    render_pacing_panel,
    render_scenes_panel,
    render_sentence_dist_panel,
    render_showing_panel,
)
from .nda_draft import render_nda_draft
from .project_overview import project_overview
from .render_contracts import DashboardContent, DashboardOptions, DashboardRenderInput
from .research_panel import render_research_panel
from .scene_review import render_rehearsal
from .settings import settings_form
from .structural import style_structural

# Keep the dashboard's existing asset inspection and patch points.
_ASSET_DIR = ASSET_DIR
_CSS_FILES = WORKSPACE_STYLES
_JS_FILES = WORKSPACE_SCRIPTS
_PASSAGE_NAVIGATION_SCRIPT = PASSAGE_NAVIGATION_SCRIPT
_PUBLICATION_CSS_FILES = PUBLICATION_STYLES
_PUBLICATION_JS_FILES = PUBLICATION_SCRIPTS
_REPORT_CSS_FILES = REPORT_STYLES
_REPORT_JS_FILES = REPORT_SCRIPTS
_bundle = bundle_assets


_PROJECT_RIBBON_SPEC: tuple[tuple[str, str, str, str | None], ...] = (
    ("settings-project-details", "project_nav_details", "pen-line", None),
    ("settings-analysis", "project_nav_analysis", "sliders", None),
    ("settings-registers", "project_nav_registers", "list-ordered", None),
    ("settings-site-publications", "project_nav_site", "share-2", None),
    ("project-audio-settings", "project_nav_audio", "mic", "writable"),
    ("project-results", "project_nav_results", "download", "results"),
)


_script_json = script_json


def _readability_formulas(
    metrics: CorpusMetrics, labels: Mapping[str, str] | None, language_key: str, *, collapsible: bool = False,
) -> str:
    L, N, P = panel_formatters(labels, language_key)
    available = metrics.tokens > 0 and metrics.total_sentences > 0
    flesch_available = available and metrics.asw > 0
    asl = N(metrics.asl, 2) if available else "–"
    asw = N(metrics.asw, 2) if flesch_available else "–"
    syllables = L("readability_syllables")
    if metrics._readability_syllables is not None:
        syllables += f" {N(metrics._readability_syllables, 0) if flesch_available else '–'}"
    long_count = metrics._readability_long_words
    long_words = "–" if long_count is None else N(long_count, 0)
    if long_count is not None and metrics.tokens:
        long_words += f" ({P(long_count / metrics.tokens * 100.0)})"
    variant = html.escape(metrics.flesch_variant or "Flesch")
    title = L("readability_formulas")
    opening = (
        details_start(title, element_id="readability-measurements", extra_class="readability kpi-drawer")
        if collapsible else f'<div class="readability" id="readability-measurements"><h3>{title}</h3>'
    )
    closing = "</details>" if collapsible else "</div>"
    return (
        opening +
        f'<p class="hint">{L("readability_tokens")} {N(metrics.tokens, 0)} · '
        f'{L("readability_sentences")} {N(metrics.total_sentences, 0)} · {asl} {L("readability_asl")}</p>'
        '<dl>'
        f'<div><dt>{help_term(labels, "flesch", variant)}</dt>'
        f'<dd><b>{N(metrics.flesch_de, 1) if flesch_available else "–"}</b>'
        f'<span>{syllables} · {asw} {L("readability_per_word")}</span></dd></div>'
        f'<div><dt>{help_term(labels, "lix", "LIX")}</dt>'
        f'<dd><b>{N(metrics.lix, 1) if available else "–"}</b>'
        f'<span>{L("readability_long_words")} {long_words}</span></dd></div>'
        '</dl>' + closing
    )


def render_analysis(
    analysis: DocumentAnalysis,
    resolved: ResolvedLanguage,
    *,
    title: str,
    flag_min_severity: int,
    content: DashboardContent | None = None,
    options: DashboardOptions | None = None,
) -> str:
    """Render one prepared analysis as a standalone HTML string."""
    return "\n".join(_analysis_dashboard_parts(
        analysis, resolved, title=title, flag_min_severity=flag_min_severity, content=content, options=options,
    )) + "\n"


def render_analysis_utf8(
    analysis: DocumentAnalysis,
    resolved: ResolvedLanguage,
    *,
    title: str,
    flag_min_severity: int,
    content: DashboardContent | None = None,
    options: DashboardOptions | None = None,
) -> bytes:
    """Encode the prepared markup in pieces without joining a large Unicode string."""
    parts = _analysis_dashboard_parts(
        analysis, resolved, title=title, flag_min_severity=flag_min_severity, content=content, options=options,
    )
    parts.append("")
    return b"\n".join(part.encode("utf-8") for part in parts)


def _analysis_dashboard_parts(
    analysis: DocumentAnalysis,
    resolved: ResolvedLanguage,
    *,
    title: str,
    flag_min_severity: int,
    content: DashboardContent | None = None,
    options: DashboardOptions | None = None,
) -> list[str]:
    """Render one prepared analysis with typed content and host capabilities."""
    from ..language import get_language_profile

    interface = get_language_profile(options.interface_language) if options and options.interface_language else resolved
    presentation = replace(
        options or DashboardOptions(), title=title, labels=interface.labels,
        language_name=resolved.name, language_key=interface.key,
        flag_min_severity=flag_min_severity,
    )
    return _dashboard_parts(
        DashboardRenderInput(
            analysis.chapters, analysis.paragraphs, analysis.paragraph_layers,
            metrics=analysis.metrics, fingerprint=analysis.fingerprint,
            paragraph_evidence=analysis.evidence,
            content=content or DashboardContent(),
            paragraph_available_layers=analysis.paragraph_available_layers,
        ),
        presentation,
    )


def render_dashboard(
    chapters: Sequence[ChapterProfile],
    paragraphs: Sequence[ParagraphProfile],
    metrics: CorpusMetrics | None = None,
    fingerprint: StyleFingerprint | None = None,
    markers: Sequence[Marker] | None = None,
    artifacts: Sequence[Mapping[str, Any]] | None = None,
    status: Sequence[Mapping[str, Any]] | None = None,
    dialogue: Mapping[str, Any] | None = None,
    characters: Mapping[str, Any] | None = None,
    pacing: Mapping[str, Any] | None = None,
    motifs: Mapping[str, Any] | None = None,
    showing: Mapping[str, Any] | None = None,
    title: str = "Manuscript",
    labels: Mapping[str, str] | None = None,
    language_name: str = "",
    language_key: str = "en",
    tense_available: bool = True,
    engine_name: str = "Lixity",
    controls: bool = False,
    read_only: bool = False,
    api_base: str = "/api",
    manuscript_name: str = "",
    current_language: str | None = None,
    language_options: Sequence[Any] | None = None,
    flag_min_severity: int | None = None,
    document_context: Mapping[str, Any] | None = None,
    enabled_actions: Sequence[str] | None = None,
    debug: bool = False,
    scenes: Mapping[str, Any] | None = None,
    nda_project_name: str = "",
    project_author: str = "",
    identity_check: Mapping[str, Any] | None = None,
    author_setting_enabled: bool = False,
    manuscript_pdf_token: str = "",
    research_context_token: str = "",
    publication: Mapping[str, Any] | None = None,
    publication_error: str = "",
    project_token: str = "",
    manuscript_source_sha256: str = "",
    register_settings: Mapping[str, Any] | None = None,
    site_publications: Mapping[str, Any] | None = None,
    site_publication_context_token: str = "",
    reader_document: Sequence[ReaderBlock] | None = None,
    paragraph_evidence: Mapping[int, Mapping[str, Any]] | None = None,
    project_overview_enabled: bool = False,
) -> str:
    """Renders the complete, deterministic single-file dashboard.

    ``controls=True`` adds the native workspace. ``read_only=True`` preserves
    its reading surfaces while removing local administration and writes.
    ``enabled_actions`` limits
    optional actions to those implemented by the embedding server; ``None``
    preserves the other existing controls. NDA generation requires explicit
    ``nda-draft`` capability; ``nda_project_name`` supplies a real project name
    separately from a placeholder dashboard title.
    ``research-manuscript-review`` enables saved-anchor inspection without
    editing; ``research-manuscript-link`` also enables association writes.
    Manuscript PDF generation requires explicit ``manuscript-pdf`` capability
    and an opaque ``manuscript_pdf_token`` for the selected server context.
    ``research_context_token`` binds native research controls to their selected
    research root; standalone renderers supply no guessed context.
    ``project_overview_enabled`` enables explicit local project inspection;
    embedding and read-only exports omit that surface by default.
    ``motif-search`` enables native custom expression search. A static report
    can present the motif occurrences already included in its data.
    ``project_author`` and ``identity_check`` describe saved project identity and
    a read-only manuscript comparison. Author editing requires the explicit
    ``author_setting_enabled`` capability; its default supplies no personal name.
    ``dialogue``/``characters``/``pacing``/``motifs``/
    ``showing`` add the optional dialogue-structure, character-presence,
    pacing, motif/repetition and showing/telling panels (see the
    corresponding modules).

    ``flag_min_severity`` floors the paragraph flag cut; ``None`` takes the
    resolved value from ``fingerprint.thresholds`` (CLI/API/config aware).
    """
    return render_prepared_dashboard(
        DashboardRenderInput(
            chapters=chapters,
            paragraphs=paragraphs,
            metrics=metrics,
            fingerprint=fingerprint,
            paragraph_evidence=paragraph_evidence,
            paragraph_layers=prepare_paragraph_layers(paragraphs),
            content=DashboardContent(
                markers=markers,
                artifacts=artifacts,
                status=status,
                dialogue=dialogue,
                characters=characters,
                pacing=pacing,
                motifs=motifs,
                showing=showing,
                document_context=document_context,
                scenes=scenes,
                reader_document=reader_document,
            ),
        ),
        DashboardOptions(
            title=title,
            labels=labels,
            language_name=language_name,
            language_key=language_key,
            tense_available=tense_available,
            engine_name=engine_name,
            controls=controls,
            read_only=read_only,
            api_base=api_base,
            manuscript_name=manuscript_name,
            current_language=current_language,
            language_options=language_options,
            flag_min_severity=flag_min_severity,
            enabled_actions=enabled_actions,
            debug=debug,
            nda_project_name=nda_project_name,
            project_author=project_author,
            identity_check=identity_check,
            author_setting_enabled=author_setting_enabled,
            manuscript_pdf_token=manuscript_pdf_token,
            research_context_token=research_context_token,
            publication=publication,
            publication_error=publication_error,
            project_token=project_token,
            manuscript_source_sha256=manuscript_source_sha256,
            register_settings=register_settings,
            site_publications=site_publications,
            site_publication_context_token=site_publication_context_token,
            project_overview_enabled=project_overview_enabled,
        ),
    )


def render_prepared_dashboard(data: DashboardRenderInput, options: DashboardOptions) -> str:
    """Render prepared data without deriving statistical measurements."""
    return "\n".join(_dashboard_parts(data, options)) + "\n"


def _dashboard_parts(data: DashboardRenderInput, options: DashboardOptions) -> list[str]:
    chapters = data.chapters
    paragraphs = data.paragraphs
    metrics = data.metrics
    fingerprint = data.fingerprint
    markers = data.content.markers
    artifacts = data.content.artifacts
    status = data.content.status
    dialogue = data.content.dialogue
    characters = data.content.characters
    pacing = data.content.pacing
    genre_corridor = data.content.genre_corridor
    motifs = data.content.motifs
    showing = data.content.showing
    title = options.title
    language_name = options.language_name
    language_key = options.language_key
    tense_available = options.tense_available
    engine_name = options.engine_name
    controls = options.controls
    read_only = options.read_only
    api_base = options.api_base
    local_reference = controls and not read_only
    guide_base = metric_reference_base(language_key, local=local_reference)
    if local_reference:
        guide_base = api_base.removesuffix("/api") + guide_base
    labels = {**(options.labels or {}), "_metric_reference_base": guide_base}
    manuscript_name = options.manuscript_name
    current_language = options.current_language
    language_options = options.language_options
    flag_min_severity = options.flag_min_severity
    document_context = data.content.document_context
    enabled_actions = options.enabled_actions
    debug = options.debug
    scenes = data.content.scenes
    nda_project_name = options.nda_project_name
    project_author = options.project_author
    identity_check = options.identity_check
    author_setting_enabled = options.author_setting_enabled
    manuscript_pdf_token = options.manuscript_pdf_token
    research_context_token = options.research_context_token
    publication = options.publication
    publication_error = options.publication_error
    project_token = options.project_token
    manuscript_source_sha256 = options.manuscript_source_sha256
    register_settings = options.register_settings
    site_publications = options.site_publications
    site_publication_context_token = options.site_publication_context_token
    reader_document = data.content.reader_document
    paragraph_evidence = data.paragraph_evidence
    has_paragraph_evidence = bool(paragraph_evidence or options.paragraph_evidence_batches)
    project_overview_enabled = options.project_overview_enabled
    esc = html.escape
    edition_position = f'data-edition-position="{esc(options.edition_position_key)}" ' if options.edition_position_key else ""
    evidence_view = f'data-paragraph-evidence-view="{esc(options.paragraph_evidence_view)}" ' if options.paragraph_evidence_view else ""
    from ..excerpt import (
        EXCERPT_FORMATS,
        MARK_SOURCES,
        MAX_CONTEXT_PARAGRAPHS,
        resolve_excerpt_options,
    )
    from ..markers import MARKER_STATES

    excerpt_defaults = attr_json(resolve_excerpt_options(options.excerpt or {}).model_dump(mode="json"))
    excerpt_contract = attr_json({
        "marks": list(MARK_SOURCES),
        "formats": list(EXCERPT_FORMATS),
        "marker_states": list(MARKER_STATES),
        "max_context": MAX_CONTEXT_PARAGRAPHS,
    })
    allowed_actions = set(enabled_actions) if enabled_actions is not None else None
    can_edit = controls and not read_only
    show_project_overview = can_edit and project_overview_enabled

    def action_enabled(action: str) -> bool:
        return not read_only and (allowed_actions is None or action in allowed_actions)

    adapter_export = allowed_actions is not None and action_enabled("export")
    adapter_actions = ("sync", "audit", "prune", "gdrive") if allowed_actions is not None else ()
    result_actions = [action for action in ("analyze", *adapter_actions, "rebuild") if action_enabled(action)]

    rehearsal_token = (options.scene_intents_token or manuscript_pdf_token) if (
        can_edit and allowed_actions is not None and action_enabled("analysis-intents")
    ) else ""

    speech_enabled = controls and allowed_actions is not None and (
        action_enabled("speech-plan") or action_enabled("speech-render"))

    reader_enabled = (
        controls and allowed_actions is not None and "research-reader" in allowed_actions
    )
    manuscript_links_mode = (
        "1" if not read_only and allowed_actions is not None and "research-manuscript-link" in allowed_actions
        else "read" if allowed_actions is not None and
        {"research-manuscript-review", "research-manuscript-link"}.intersection(allowed_actions)
        else "0"
    )

    L, N, P = panel_formatters(labels, language_key)

    html_lang = language_key if language_key not in ("auto", "generic") else "en"
    workspace_labels_json = esc(
        json.dumps(
            {
                key: label(labels, key)
                for key in (
                    *workspace_labels_for("en"),
                    "severity_0",
                    "severity_1",
                    "severity_2",
                    "severity_3",
                    "triage_author_guidance",
                    "present",
                    "past",
                    "help_mixed",
                    "marker_pruefen",
                    "marker_sachcheck",
                    "marker_todo",
                    "marker_achtung",
                    "marker_note",
                    "words",
                    "words_one",
                    "reading_direct_speech",
                    "reading_help_direct_speech",
                    "layer_below",
                    "layer_above",
                    "ctx_genre",
                    "ctx_created_period",
                    "ctx_depicted_period",
                    "ctx_place",
                    "ctx_perspective",
                    "ctx_original_language",
                    "ctx_is_translation",
                    "ctx_provenance_note",
                    "open",
                    "ctx_yes",
                    "ctx_no",
                    "chapter",
                    "line",
                    "sentence_dist",
                    "pac_sticky_items",
                )
                if speech_enabled or not key.startswith("speech_")
            },
            ensure_ascii=False,
        ),
        quote=True,
    )
    if current_language is None:
        current_language = language_key
    if not language_options:
        language_options = analysis_language_options(labels)

    total_words = metrics.tokens if metrics is not None else sum(c.words for c in chapters)
    if flag_min_severity is None:
        flag_min_severity = (
            fingerprint.thresholds.flag_min_severity
            if fingerprint is not None
            else int(FLAG_MIN_SEVERITY)
        )
    if flag_min_severity not in (1, 2, 3):
        flag_min_severity = int(FLAG_MIN_SEVERITY)
    # The analysis language and method belong to the measured edition, even
    # when the author uses a different language for the workspace controls.
    analysis_language = options.corpus_config.language if options.corpus_config else language_key
    grammar = paragraphs[0].tense_analysis if paragraphs else None
    tense_method = "reading_tense_lexical"
    if grammar is not None:
        tense_method = ("reading_tense_grammar_narration" if grammar.get("scope") == "narration"
                        else "reading_tense_grammar_all")
    elif options.corpus_config and options.corpus_config.tense_model:
        tense_method = "reading_tense_grammar_" + options.corpus_config.tense_scope
    elif options.corpus_config and (options.corpus_config.praesens_regex is not None
                                    or options.corpus_config.praeteritum_regex is not None):
        tense_method = "reading_tense_custom"
    total_flagged = sum(1 for p in paragraphs if p.severity >= flag_min_severity)
    scale = max(1, max((p.words for p in paragraphs), default=1))

    function_pct = metrics.function_word_pct if metrics is not None and metrics.tokens else None
    has_house_style = bool(
        fingerprint is not None
        and any(float(base.get("sigma") or 0.0) > 0.0 for base in fingerprint.baseline.values())
    )

    layer_data = data.paragraph_layers
    available_layers = data.paragraph_available_layers

    def measured(key: str) -> bool:
        return available_layers is None or key in available_layers

    meta_bits: list[str] = []
    if chapters and total_words > 0:
        chapter_key = "chapter" if len(chapters) == 1 else "chapters"
        meta_bits.append(f"{len(chapters)} {label(labels, chapter_key)}")
        count_label = label(labels, 'readability_tokens' if metrics is not None else 'words')
        meta_bits.append(f"{N(total_words, 0)} {count_label}")
    if manuscript_name:
        meta_bits.append(manuscript_name)
    project_meta = " · ".join(meta_bits)
    count_hint = (label(labels, "word_count_units").format(tokens=N(metrics.tokens, 0), clean=N(metrics.clean_words, 0))
                  if metrics is not None else "")

    has_chapters = bool(chapters) and total_words > 0
    has_reading = has_chapters or bool(reader_document)
    first_workspace = can_edit and not has_reading and not show_project_overview and not research_context_token
    default_view = "analysis" if has_reading or first_workspace or (read_only and not research_context_token) else "research"
    read_only_note = f'<span class="site-read-only-notice" role="note">{L("site_read_only")}</span>' if read_only else ""
    body_class = "lixity-workspace" if controls else "lixity-report"
    if controls and has_reading:
        body_class += " has-reading"
    if options.live_workspace:
        body_class += " live-workspace"
    parts = [
        "<!DOCTYPE html>",
        f'<html lang="{html_lang}">',
        "<head>",
        '<meta charset="utf-8"/>',
        f'<link rel="icon" type="image/svg+xml" href="{FAVICON_DATA_URI}"/>',
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>',
        *(('<meta name="lixity-debug" content="true"/>',) if debug else ()),
        f"<title>{esc(title)} – {esc(engine_name)}</title>",
        f"<style>{_bundle((_CSS_FILES if controls else _REPORT_CSS_FILES) + (('speech-player.css',) if speech_enabled else ()))}</style>",
        "</head>",
        f'<body id="top" class="{body_class}" data-api="{esc(api_base)}" data-ui-labels="{workspace_labels_json}" '
        f'data-excerpt-defaults="{excerpt_defaults}" '
        f'data-excerpt-contract="{excerpt_contract}" '
        f'data-metric-guide="{esc(guide_base)}" '
        f'data-read-only="{str(read_only).lower()}" '
        f'data-speech-capable="{str(speech_enabled).lower()}" '
        f'data-speech-render-capable="{str(speech_enabled and action_enabled("speech-render")).lower()}" '
        f'data-manuscript-name="{esc(manuscript_name or title)}" '
        f'data-has-manuscript="{str(has_reading).lower()}" '
        f'data-research-compare-capable="{str(controls and not read_only and action_enabled("research-compare")).lower()}" '
        f'data-manuscript-source-sha256="{esc(manuscript_source_sha256)}" '
        f'data-manuscript-project-token="{esc(manuscript_pdf_token)}" '
        f'{edition_position}{evidence_view}data-manuscript-links="{manuscript_links_mode}" '
        f'data-image-limits="{image_limits_attribute()}" '
        f'data-dossier-pdf-capable="{str(can_edit and allowed_actions is not None and action_enabled("research-dossier-pdf")).lower()}" '
        f'data-dossier-media-capable="{str(controls and allowed_actions is not None and action_enabled("research-dossier-media")).lower()}" '
        f'data-dossier-image-capable="{str(controls and allowed_actions is not None and action_enabled("research-dossier-image")).lower()}">',
        f'<a class="skip-link" href="#{"welcome-hero" if first_workspace else "chapters"}">{L("skip_main")}</a>',
        *((read_only_note,) if read_only and not controls else ()),
        '<div class="page">',
        *(('<div class="workspace-shell"><div class="workspace-shell-header">',
           f'<button type="button" class="ctl ctl-icon workspace-navigation-toggle" id="workspace-navigation-toggle" '
           f'aria-label="{L("navigation_collapse")}" aria-controls="workspace-navigation-content" aria-expanded="true" '
           f'title="{L("navigation_collapse")}">'
           f'{ui_icon("panel-left", size=20)}</button>',
           f'<span class="product-name" role="img" aria-label="{esc(engine_name)}">'
           f'<img src="{FAVICON_DATA_URI}" width="20" height="20" alt=""/>'
           f'<span aria-hidden="true">{esc(engine_name)}</span></span></div>') if controls else ()),
    ]

    if not controls:
        parts.append(project_header(title, labels, language_name, engine_name, meta=project_meta, meta_hint=count_hint))

    if controls:
        parts.append(
            '<nav class="view-navigation" role="tablist" aria-label="' + L("workspace") + '">'
            f'<button type="button" class="view-nav-tab{" active" if default_view == "analysis" else ""}" data-view="analysis" role="tab" id="tab-view-analysis" '
            f'data-help="{L("workspace_analysis_help")}" title="{L("workspace_analysis")}" aria-controls="view-pane-analysis" aria-selected="{"true" if default_view == "analysis" else "false"}">'
            f"{ui_icon('book-open', size=18)}<span>{L('workspace_analysis')}</span>"
            "</button>"
            f'<button type="button" class="view-nav-tab{" active" if default_view == "research" else ""}" data-view="research" role="tab" id="tab-view-research" {"data-requires-live " if read_only and not research_context_token else ""}'
            f'data-help="{L("workspace_research_help")}" title="{L("workspace_research")}" aria-controls="view-pane-research" aria-selected="{"true" if default_view == "research" else "false"}">'
            f"{ui_icon('search', size=18)}<span>{L('workspace_research')}</span>"
            "</button>"
            f'<button type="button" class="view-nav-tab" data-view="project" role="tab" id="tab-view-project" data-requires-write '
            f'data-help="{L("workspace_project_help")}" title="{L("workspace_project")}" aria-controls="view-pane-project" aria-selected="false">'
            f"{ui_icon('folder-open', size=18)}<span>{L('workspace_project')}</span>"
            "</button>"
            "</nav>"
        )
        parts.append('<div id="workspace-navigation-content">')
        parts.append(project_header(title, labels, language_name, engine_name, compact=True, meta=project_meta, meta_hint=count_hint))
        parts.append(
            '<details class="workspace-actions" id="project-actions" data-requires-write'
            + ("" if has_reading or first_workspace else " open") + ">"
        )
        parts.append(f'<summary title="{L("project_actions")}" data-help="{L("project_actions_help")}">{L("project_actions")}</summary>')
        parts.append(
            f'<nav class="workspace-bar" id="project-controls" aria-label="{L("controls")}">'
        )
        parts.append('<div class="row">')
        parts.append(
            f'<button type="button" class="ctl{"" if has_chapters else " primary"}" id="btn-modal-new-project" '
            f'data-help="{L("new_project_help")}" title="{L("new_project")}">{L("new_project")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl" id="btn-modal-open-project" '
            f'data-help="{L("open_project_help")}" title="{L("open_project")}">{L("open_project")}</button>'
        )
        if allowed_actions is not None and action_enabled("site-export"):
            parts.append(
                '<button type="button" class="ctl" id="btn-site-export"'
                + ("" if manuscript_pdf_token else " disabled")
                + f' data-help="{L("site_export_help")}" title="{L("site_export")}">{L("site_export")}</button>'
            )
        show_guidance_hidden = "" if chapters else " hidden"
        parts.append(
            f'<button type="button" class="ctl" id="welcome-show" aria-controls="welcome-hero" aria-expanded="false"{show_guidance_hidden} '
            f'data-help="{L("welcome_show_help")}" title="{L("welcome_show")}">{L("welcome_show")}</button>'
        )
        parts.append("</div>")
        if allowed_actions is not None and "manuscript-pdf" in allowed_actions:
            parts.append(
                manuscript_pdf_controls(
                    labels,
                    api_base=api_base,
                    project_token=manuscript_pdf_token,
                    available=has_chapters and bool(paragraphs) and bool(manuscript_pdf_token),
                )
            )
        parts.append("</nav></details>")
        support_inline = support_lixity_link(labels, compact_mobile=True) if can_edit and not first_workspace else ""
        parts.append(
            '<p class="workspace-product-details">'
            + read_only_note
            + product_details(labels)
            + support_inline
            + '</p>'
        )
        parts.append("</div></div>")

    if status:
        parts.append(status_strip(labels, status))
    parts.append("<!--dashboard-freshness-->")
    if options.live_workspace and paragraphs:
        parts.append(
            f'<noscript><p>{L("workspace_javascript")} '
            '<a href="https://github.com/mfahsold/lixity/blob/main/docs/USAGE.md#lixity-dashboard">'
            f'{L("workspace_offline_report")}</a></p></noscript>'
        )
    parts.append(render_analysis_identity(data.content.identity, labels))

    if document_context:
        parts.append(panel_start("document-context", labels, "source_context"))
        parts.append(table_wrap_start() + "<tbody>")
        ctx_fields = (
            ("genre", "ctx_genre"),
            ("created_period", "ctx_created_period"),
            ("depicted_period", "ctx_depicted_period"),
            ("place", "ctx_place"),
            ("perspective", "ctx_perspective"),
            ("original_language", "ctx_original_language"),
            ("is_translation", "ctx_is_translation"),
            ("provenance_note", "ctx_provenance_note"),
        )
        for field_name, label_key in ctx_fields:
            val = document_context.get(field_name)
            if val is not None:
                if isinstance(val, bool):
                    val_str = L("ctx_yes") if val else L("ctx_no")
                else:
                    val_str = str(val)
                parts.append(f'<tr><th scope="row">{L(label_key)}</th><td>{esc(val_str)}</td></tr>')
        parts.append("</tbody></table></div></section>")

    if controls or not chapters:
        parts.append(
            '<section class="welcome-hero" id="welcome-hero"'
            + (" hidden" if has_reading else "")
            + ' data-requires-write tabindex="-1" aria-labelledby="welcome-title">'
        )
        if controls and has_reading:
            parts.append(
                f'  <button type="button" class="ctl welcome-dismiss" id="welcome-dismiss" aria-controls="welcome-hero">{L("welcome_dismiss")}</button>'
            )
        parts.append('  <div class="welcome-inner">')
        parts.append(
            f'    <div class="welcome-heading"><img src="{FAVICON_DATA_URI}" width="48" height="48" alt=""/>'
            f'<h2 class="welcome-title" id="welcome-title">{L("welcome_title")}</h2></div>'
        )
        parts.append(f'    <p class="welcome-desc">{L("welcome_desc")}</p>')
        if controls:
            parts.append(
                '    <ol class="welcome-steps">'
                f'<li>{L("welcome_step_start")}</li>'
                f'<li>{L("welcome_step_confirm")}</li>'
                f'<li>{L("welcome_step_review")}</li>'
                '</ol>'
            )
            if first_workspace:
                parts.append(
                    f'<h3>{L("welcome_task_heading")}</h3>'
                    '<div class="row" data-welcome-tasks>'
                    f'<button type="button" class="ctl" data-example-task="compare">{L("welcome_task_compare")}</button>'
                    f'<button type="button" class="ctl" data-example-task="source">{L("welcome_task_source")}</button>'
                    '<p class="ctl-status project-form-status" role="status" hidden></p></div>'
                )
            parts.append('    <ul class="welcome-actions">')
            parts.append(
                '    <li class="welcome-option" id="welcome-sample">'
                '<button type="button" class="ctl primary" id="hero-btn-example" data-open-example '
                f'aria-describedby="welcome-sample-help">{L("welcome_sample_action")}</button>'
                f'<p class="ctl-note" id="welcome-sample-help">{L("welcome_sample_help")}</p>'
                '<p class="ctl-status project-form-status" role="status" hidden></p></li>'
            )
            for button_id, caption, description in (
                ("hero-btn-new-project", "welcome_import_action", "welcome_import_help"),
                ("hero-btn-open-project", "welcome_open_action", "welcome_open_help"),
                ("hero-btn-write", "welcome_write_action", "welcome_write_help"),
            ):
                guide_id = f"{button_id}-help"
                parts.append(
                    '<li class="welcome-option">'
                    f'<button type="button" class="ctl" id="{button_id}" '
                    f'aria-describedby="{guide_id}">{L(caption)}</button>'
                    f'<p class="ctl-note" id="{guide_id}">{L(description)}</p></li>'
                )
            parts.append('    </ul>')
            parts.append(
                '    <section id="welcome-project-recent" class="recent-projects-panel" data-recent-projects hidden aria-labelledby="welcome-project-recent-heading">'
            )
            parts.append(
                '      <div class="recent-projects-header">'
            )
            parts.append(
                f'        <h3 id="welcome-project-recent-heading" class="recent-projects-heading">{L("recent_projects_heading")}</h3>'
            )
            parts.append(
                f'        <button type="button" class="ctl ctl-sm" data-clear-recent-projects>{L("clear_recent_projects")}</button>'
            )
            parts.append(
                '      </div>'
            )
            parts.append(f'      <p class="ctl-note">{L("recent_projects_help")}</p>')
            parts.append(
                '      <ul id="welcome-project-recent-list" class="recent-projects-list" data-recent-project-list></ul>'
            )
            parts.append(
                '      <p class="ctl-status" data-recent-project-status role="status" hidden></p>'
            )
            parts.append("    </section>")
            parts.append(
                '    <p class="welcome-example"><a href='
                f'"{docs_url("demo/report.html")}" target="_blank" rel="noopener noreferrer">'
                f"{L('welcome_example')}</a>"
                + (support_lixity_link(labels) if first_workspace else "")
                + "</p>"
            )
        parts.append(
            f'    <details class="welcome-more"><summary>{L("welcome_quickstart")}</summary>'
            f'<p class="ctl-note">{L("welcome_research_desc")}</p></details>'
        )
        parts.append("  </div>")
        parts.append("</section>")

    if controls:
        # Project actions and optional guidance stay available in every view.
        parts.append(
            f'<div class="view-pane{" active" if default_view == "research" else ""}" id="view-pane-research" data-view-pane="research" role="tabpanel" aria-labelledby="tab-view-research">'
        )
        parts.append(render_research_panel(labels, research_context_token=research_context_token, read_only=read_only))
        parts.append("</div>")
        parts.append(
            '<div class="view-pane" id="view-pane-project" data-view-pane="project" data-requires-write role="tabpanel" aria-labelledby="tab-view-project">'
        )
        parts.append(panel_start("controls", labels, "workspace_project", extra_class="controls"))
        results_available = adapter_export or bool(result_actions)
        ribbon_gates = {
            None: True,
            "writable": not read_only,
            "results": results_available,
        }
        parts.append(pane_ribbon(labels, "project_panel_navigation", [
            (target, key, icon)
            for target, key, icon, gate in _PROJECT_RIBBON_SPEC
            if ribbon_gates[gate]
        ], priority_targets=("settings-project-details", "project-audio-settings")))
        if show_project_overview:
            parts.append(project_overview(labels, research_navigation=bool(
                research_context_token and research_context_token == site_publication_context_token)))

        # Hosts that advertise `load` get their upload control here. The native
        # app imports through the single project dialog instead, so this view
        # does not duplicate that flow.
        if action_enabled("load"):
            parts.append('<div class="ctl-group">')
            parts.append(f'<span class="ctl-label">{L("manuscript")}</span>')
            parts.append('<input type="file" id="ms-file" accept=".md,.markdown,.txt" hidden/>')
            parts.append(
                f'<button type="button" class="file-dropzone dropzone-compact" id="manuscript-dropzone" aria-label="{L("wizard_drop_aria")}" aria-describedby="manuscript-drop-hint manuscript-file-name">'
            )
            parts.append(
                f'<strong>{L("dropzone_drop_here")} {L("dropzone_browse")}</strong>'
            )
            parts.append(
                f'<span class="ctl-note" id="manuscript-drop-hint">{L("dropzone_hint")}</span>'
            )
            parts.append("</button>")
            parts.append(
                '<p class="ctl-note manuscript-file-name" id="manuscript-file-name" role="status" aria-live="polite"></p>'
            )
            parts.append('<div class="row">')
            parts.append(
                f'<button type="button" class="ctl primary" data-action="load" data-payload="load" disabled>{L("dropzone_action")}</button>'
            )
            parts.append("</div>")
            parts.append(f'<p class="ctl-note">{L("manuscript_load_hint")}</p>')
            parts.append("</div>")

        parts.append('<section class="project-settings ctl-group" id="project-settings" aria-labelledby="settings-heading">')
        parts.append(
            settings_form(
                labels,
                title,
                current_language,
                language_options,
                replace(
                    fingerprint.thresholds if fingerprint is not None else FingerprintThresholds(),
                    flag_min_severity=flag_min_severity,
                ),
                project_author=project_author,
                identity_check=identity_check,
                author_setting_enabled=author_setting_enabled,
                publication=publication,
                publication_error=publication_error,
                project_token=project_token,
                register_settings=register_settings,
                site_publications=site_publications,
                site_publication_context_token=site_publication_context_token,
                location_names=options.location_names,
                dossier_drafts=options.dossier_drafts,
                excerpt_settings=options.excerpt,
                corpus_config=options.corpus_config,
                language_key=language_key,
            )
        )
        if not read_only:
            parts.append(
                '<section class="settings-section" id="project-audio-settings" aria-labelledby="project-audio-settings-heading">'
                f'<h3 class="section-heading" id="project-audio-settings-heading">{L("settings_audio_services")}</h3>'
                f'<p class="ctl-note">{L("settings_audio_services_hint")}</p>'
                '<div class="row" id="project-audio-settings-actions">'
                f'<button type="button" class="ctl" id="runtime-open" data-help="{L("runtime_open_help")}">{L("runtime_title")}</button>'
                '</div></section>'
            )
        parts.append('</section>')

        # Standalone workspaces do not advertise the adapter actions.
        if adapter_export or result_actions:
            # The heading belongs to the results group. Keeping both in one
            # element preserves the separator rule between adjacent groups.
            parts.append('<div class="ctl-group" id="project-results">')
            parts.append(f'<h3 class="section-heading">{L("settings_results")}</h3>')
            if adapter_export or len(result_actions) > 1:
                action_heading = L("export") if adapter_export else L("run_analysis")
                if adapter_export and result_actions:
                    action_heading += f" · {L('run_analysis')}"
                parts.append(f'<span class="ctl-label">{action_heading}</span>')
            parts.append('<div class="row">')
            if adapter_export:
                parts.append(
                    f'<select class="ctl" id="fmt" aria-label="{esc(L("export"))}" '
                    f'title="{esc(label(labels, "help_format"))}" '
                    f'data-help="{esc(label(labels, "help_format"))}">'
                    f'<option value="all">{L("format_all")}</option>'
                    f'<option value="a4">A4</option>'
                    f'<option value="taschenbuch">{L("format_paperback")}</option>'
                    f'<option value="mobile">Mobile</option>'
                    f'<option value="epub">EPUB</option>'
                    f'</select>'
                )
                parts.append(
                    f'<button class="ctl primary" data-action="export" data-payload="format">'
                    f"{help_term(labels, 'export', L('export'))}</button>"
                )
            if "analyze" in result_actions:
                parts.append(
                    f'<button class="ctl" data-action="analyze">{help_term(labels, "rebuild", L("run_analysis"))}</button>'
                )
            parts.extend(
                f'<button class="ctl" data-action="{action}">{help_term(labels, action, L(action))}</button>'
                for action in result_actions
                if action != "analyze"
            )
            parts.append("</div></div>")

        parts.append(status_banner("ctl-status", L("server_hint"), tag="div"))
        # Generated files belong to the Results step, directly under the actions.
        if artifacts and not show_project_overview:
            parts.append(artifacts_panel(artifacts, labels, language_key, title_key="generated_files"))
        parts.append("</section>")

        if allowed_actions is not None and "nda-draft" in allowed_actions:
            parts.append(render_nda_draft(labels, api_base.rstrip("/") + "/nda-draft", nda_project_name))

        parts.append("</div>")
        parts.append(render_project_modals(
            labels, language_key, language_options, current_language=current_language,
            project_create_base=options.project_create_base,
        ))

        # --- PANE 3: MANUSCRIPT & ANALYSIS ---
        parts.append(
            f'<div class="view-pane{" active" if default_view == "analysis" else ""}" id="view-pane-analysis" data-view-pane="analysis" role="tabpanel" aria-labelledby="tab-view-analysis">'
        )

    reader_controls = ""
    if controls and has_reading:
        reader_controls = (
            '<div class="reader-controls">'
            + compact_control(
                label(labels, "reader_toggle"),
                "panel-right",
                icon_size=15,
                control_id="workspace-reader-toggle",
                help_text=label(labels, "reader_hint"),
                expanded=False,
                controls_id="workspace-reader-panel",
                disabled=True,
            )
            + '<p class="ctl-note">'
            f"{L('reader_hint') if manuscript_pdf_token else L('reader_unavailable')}</p></div>"
        ) if reader_enabled else ""
        parts.append(
            '<section id="workspace-reader" '
            f'data-project-token="{esc(manuscript_pdf_token)}">'
            '<div class="workspace-reader-layout" id="workspace-reader-layout">'
            '<div id="workspace-context-panel" class="workspace-context-panel" hidden>'
            '<div class="context-tool-tabs" role="group">'
            f'<button type="button" class="ctl" data-context-tool="analysis" aria-pressed="false" data-help="{L("reading_help_evidence_style")}">{L("reading_passage_context")}</button>'
            f'<button type="button" class="ctl" data-context-tool="dossier" aria-pressed="false" data-help="{L("reader_hint")}" {"" if reader_enabled else "hidden"}>{L("reader_title")}</button></div>'
            '<aside class="panel workspace-reader-panel" id="workspace-reader-panel" '
            'aria-labelledby="workspace-reader-title" hidden>'
            '<div class="workspace-reader-head">'
            f'<h2 id="workspace-reader-title">{L("reader_title")}</h2>'
            + close_button(
                label(labels, "modal_close"),
                control_id="workspace-reader-close",
                help_text=label(labels, "modal_close"),
            )
            + "</div>"
            '<details id="workspace-reader-picker" open>'
            f'<summary>{L("reader_choose")}</summary>'
            '<div class="row workspace-reader-controls" id="workspace-reader-collection-field" hidden>'
            + form_field(
                "workspace-reader-collection",
                L("research_dossier_collection"),
                select_control(
                    "workspace-reader-collection",
                    f'<option value="all">{L("research_dossier_collection_all")}</option>',
                    help_text=label(labels, "research_filter_collection_help"),
                ),
                extra_class="grow",
                label_class="",
            )
            + '</div>'
            '<div class="row workspace-reader-controls">'
            + form_field(
                "workspace-reader-dossier",
                L("reader_choose"),
                select_control(
                    "workspace-reader-dossier",
                    f'<option value="">{L("reader_choose")}</option>',
                    help_text=label(labels, "reader_hint"),
                ),
                extra_class="grow",
                label_class="",
            )
            + f'<button type="button" class="ctl" id="workspace-reader-refresh" title="{L("reader_refresh")}" data-help="{L("reader_hint")}">{L("reader_refresh")}</button></div></details>'
            + '<div id="workspace-reader-associations-field" hidden>'
            + checkbox_field(
                '<input type="checkbox" id="workspace-reader-associations" aria-controls="workspace-reader-body" checked/>',
                f'<span>{L("research_review_links_section")}</span>',
            )
            + '</div>'
            + status_banner("workspace-reader-status")
            + '<div id="workspace-reader-body"></div></aside></div>'
            '<div id="workspace-reader-divider" class="workspace-reader-divider" role="separator" '
            'tabindex="0" aria-orientation="vertical" aria-valuemin="35" aria-valuemax="75" '
            f'aria-valuenow="62" aria-label="{L("reading_split")}" aria-keyshortcuts="ArrowLeft ArrowRight Home End" '
            'aria-controls="workspace-analysis-body workspace-context-panel" hidden></div>'
            '<div id="workspace-analysis-body">'
        )

    if not has_reading and not first_workspace:
        parts.append(
            '<div class="panel empty-analysis-state">'
            '<div class="empty-state-icon" aria-hidden="true">📖</div>'
            f"<h2>{L('analysis_empty_title')}</h2>"
            f'<p class="ctl-note empty-state-note">{L("analysis_empty_desc")}</p>'
            '<div class="row empty-actions">'
            f'<button type="button" class="ctl primary" id="analysis-empty-import">{L("welcome_import_action")}</button>'
            f'<button type="button" class="ctl" data-open-example>{L("welcome_sample_action")}</button>'
            f'<button type="button" class="ctl" data-switch-view="project">{L("analysis_empty_to_project")}</button>'
            f'<button type="button" class="ctl" data-switch-view="research">{L("analysis_empty_to_research")}</button>'
            "</div>"
            '<p class="ctl-status project-form-status" role="status" hidden></p>'
            "</div>"
        )
    if rehearsal_token and not has_chapters:
        parts.append(render_rehearsal((), labels, project_token=rehearsal_token))
    if not has_reading:
        parts.append("<div hidden>")

    metric_control = ""
    layer_navigation = (
        f'<div class="reader-outlier-navigation" role="group" aria-label="{L("legend_paragraph_comparison")}">'
        f'<button class="ctl" type="button" id="layer-prev" disabled '
        f'aria-label="{L("layer_previous")}" title="{L("layer_previous")}">↑</button>'
        '<output id="layer-position" aria-live="polite" aria-atomic="true"></output>'
        f'<button class="ctl" type="button" id="layer-next" disabled '
        f'aria-label="{L("layer_next")}" title="{L("layer_next")}">↓</button></div>'
    )
    scenes_panel = render_scenes_panel(scenes, labels, language_key,
                                      rehearsal_token=rehearsal_token if has_chapters else "")
    motifs_panel = render_motifs_panel(
        motifs, labels, custom_search=controls and allowed_actions is not None and action_enabled("motif-search"),
    )
    # Use one navigation in the measured reader header when available, with
    # the same registry-backed anchors in static reports without reader controls.
    available = {"flags"} if has_chapters else set()
    has_pacing = bool(pacing and pacing.get("chapter_list"))
    if has_pacing:
        available.add("pacing")
    elif metrics is not None:
        available.add("dist")
    if dialogue:
        available.add("dialogue")
    if characters and (characters.get("figures") or characters.get("error")):
        available.add("characters")
    if scenes_panel:
        available.add("scenes")
    if motifs_panel:
        available.add("motifs")
    if showing and showing.get("chapter_list"):
        available.add("showing")
    if has_house_style or (fingerprint is not None and metrics is not None and metrics.chapters):
        available.add("style")
    if chapters:
        available.add("matrix")
    active_sections = [entry for entry in ANALYSIS_SECTIONS if entry[0] in available]
    workflow_sections = analysis_workflow_sections(
        active_sections,
        has_markers=markers is not None,
        has_register_targets=fingerprint is not None and bool(fingerprint.register_targets) and metrics is not None,
    ) if has_chapters and controls else ()
    if paragraphs:
        metric_control = reading_metric_control(
            labels, language_key, layer_data, available=available_layers,
            include_evidence=has_paragraph_evidence, report=not controls,
        )
    overview_navigation = section_nav(active_sections, labels)
    outline_sections = ([("analysis-review", "review_title")] if has_chapters else []) + active_sections
    analysis_outline = analysis_outline_nav(outline_sections, labels)

    reader_analysis_controls = has_reading and controls and bool(paragraphs)
    layer_language_note = (
        f'<p class="ctl-note" id="layer-language-unavailable" role="status" hidden>{L("layer_language_unavailable")}</p>'
    )
    layer_evidence_status = '<p class="ctl-note" id="analysis-evidence-status" role="status" aria-live="polite"></p>'
    legend_parts: list[str] = []
    legend_parts.append(
        f'<div class="layer-legend" id="layer-legend" hidden="hidden" '
        f'data-cutoff="{PARAGRAPH_LAYER_Z_CUTOFF}" '
        f'data-profiled="{len(paragraphs)}" '
        f'data-outliers="{esc(label(labels, "layer_outliers"), quote=True)}" '
        f'data-outliers-one="{esc(label(labels, "layer_outliers_one"), quote=True)}">'
    )
    if not reader_analysis_controls:
        legend_parts.append(layer_language_note)
    legend_parts.append(f'<p class="ctl-note" id="layer-comparison-unavailable" hidden>{L("layer_comparison_inline_only")}</p>')
    legend_parts.append('<div class="layer-legend-group" id="layer-evidence-legend">'
                 f'<strong class="analysis-evidence-swatch">{L("legend_counted_text")}</strong>'
                 '<p class="ctl-note" id="analysis-evidence-instruction"></p>'
                 + ("" if reader_analysis_controls else layer_evidence_status) + '</div>')
    legend_parts.append('<div class="layer-legend-group" id="layer-comparison-legend">'
                 f'<strong>{L("legend_paragraph_comparison")}</strong>')
    legend_parts.append('<span class="layer-title" id="layer-legend-title" tabindex="0"></span>')
    legend_parts.append(comparison_legend(labels, chapter=True))
    legend_parts.append(f'<p class="ctl-note">{L("comparison_missing_mark")}</p>')
    legend_parts.append('<span class="layer-count" id="layer-legend-count" role="status" aria-live="polite"></span>')
    legend_parts.append(
        f'<label class="layer-only"><input type="checkbox" id="layer-only"/> '
        f"{esc(label(labels, 'layer_only'))}</label>"
    )
    if not (has_reading and controls and paragraphs):
        legend_parts.append(layer_navigation)
    legend_parts.append('</div>')
    layer_reference = (
        metric_reference_link(labels, "measurements", element_id="layer-metric-reference") if not controls else ""
    )
    legend_parts.append(
        f'<details class="layer-comparison-note"><summary>{L("analysis_marks_help")}</summary>'
        '<p id="layer-comparison-hint"></p><p id="layer-evidence-hint"></p>'
        f'<p class="ctl-note">{L("layer_comparison_help")}</p>'
        + (f'<p class="ctl-note">{layer_reference}</p>' if layer_reference else '')
        + f'<button class="ctl" id="layer-clear" type="button">{L("layer_clear")}</button></details>'
    )
    legend_parts.append("</div>")

    layer_legend = "".join(legend_parts)

    if has_reading and controls:
        analysis_switches = (
            '<div class="reader-analysis-switches">'
            '<div class="reader-analysis-option">'
            f'<label class="reader-evidence-toggle"><input type="checkbox" id="analysis-evidence-enabled" '
            'aria-describedby="reader-counted-help"/> '
            f'<span class="analysis-evidence-key">{L("reader_counted_action")}</span></label>'
            f'<p class="ctl-note" id="reader-counted-help">{L("reading_help_counted")}</p></div>'
            '<div class="reader-analysis-option reader-comparison-controls">'
            f'<label class="reader-comparison-toggle"><input type="checkbox" id="analysis-comparison-enabled" checked '
            'aria-describedby="reader-comparison-help"/> '
            f'<span class="analysis-comparison-key">{L("reader_comparison_action")}</span></label>'
            f'<p class="ctl-note" id="reader-comparison-help">{L("reading_help_comparison")}</p></div>'
            '<div class="reader-analysis-option">'
            + checkbox_field('<input type="checkbox" id="filter-flags" aria-controls="chapters" '
                             'aria-describedby="reader-tense-filter-help"/>', L("filter_flags"),
                             extra_class="js-analysis-control")
            + f'<p class="ctl-note" id="reader-tense-filter-help">{L("reading_help_tense_filter")}</p></div></div>'
            '<p class="ctl-note reader-analysis-question" id="reader-analysis-question" hidden></p>'
        ) if paragraphs else ""
        analysis_controls = (
            '<div class="reader-analysis-controls" id="reader-analysis-settings" role="group" '
            f'aria-label="{L("reading_analysis")}">'
            f'{metric_control}'
            f'<button type="button" class="ctl" id="reader-counted-results" hidden '
            f'data-help="{L("reader_evidence_results_help")}" aria-controls="craft-jump-bar"></button>'
            '<p class="ctl-note" id="reader-counted-empty" role="status" hidden></p>'
            f'<button type="button" class="ctl" id="reader-inspect-current">{L("reading_explore_passage")}</button>'
            f'{layer_navigation}'
            '<details class="reader-settings reader-analysis-options" id="reader-analysis-options" name="reader-settings">'
            f'<summary class="ctl">{L("reading_analysis_options")}</summary>'
            f'<div class="reader-settings-body">{analysis_switches}{layer_legend}</div></details></div>'
        ) if reader_analysis_controls else ""
        parts.append(reading_controls(chapters, labels, reader_document, companion_controls=reader_controls,
                                      analysis_controls=analysis_controls, overview_navigation=overview_navigation))
    else:
        parts.append(overview_navigation)

    parts.append('<div class="analysis-outline-folder">')
    parts.append('<div class="analysis-outline-layout">')
    parts.append('<div class="analysis-outline-document" id="analysis-outline-document"'
                 + (' data-guided-analysis="1"' if controls else '') + '>')

    flagged = (
        flagged_paragraphs(list(paragraphs), min_severity=flag_min_severity)
        if paragraphs
        else []
    )
    if has_chapters:
        if controls:
            parts.append(
                f'<section class="panel analysis-review-chooser" id="analysis-review" aria-label="{L("workflow_sections")}">'
                '<div id="analysis-review-body">'
                + render_analysis_workflows(workflow_sections, labels)
                + '<div class="review-routes" id="analysis-next-passage">'
            )
        else:
            manuscript_intro = esc(
                label(labels, "review_manuscript_intro").format(
                    chapters=len(chapters), words=N(total_words, 0), flagged=len(flagged),
                )
            )
            parts.append(
                '<section class="panel" id="analysis-review">'
                f'<div class="analysis-review-head"><h2>{L("review_title")}</h2>'
                '<button type="button" class="ctl ctl-sm" id="analysis-review-toggle" '
                'aria-expanded="true" aria-controls="analysis-review-body" '
                f'data-hide-label="{L("review_toggle_hide")}" data-show-label="{L("review_toggle_show")}">'
                f'{L("review_toggle_hide")}</button></div><div id="analysis-review-body">'
                + panel_guide(manuscript_intro) + '<div class="review-routes">'
            )
        if paragraphs:
            candidates = flagged
            first = (
                min(candidates, key=lambda paragraph: paragraph.start_line)
                if candidates
                else paragraphs[0]
            )
            first_index = next(i for i, paragraph in enumerate(paragraphs) if paragraph is first)
            if candidates:
                reason_key = (
                    "reading_tense_" + first.tense_trigger
                    if first.tense_trigger != "none" else "reading_tense_flag"
                )
                reason_text = esc(
                    label(labels, "review_passage_candidate").format(
                        chapter=first.chapter_num,
                        line=first.start_line,
                        severity=first.severity,
                        words=first.words,
                        reason=label(labels, reason_key),
                    )
                )
            else:
                reason_text = L("review_passage_unflagged" if tense_available else "no_tense")
            passage_action = L("review_flagged_passage_action" if candidates else "review_open_start_action")
            review_tense = ' data-review-tense="1"' if candidates else ""
            parts.append(
                '<article class="review-route ctl-guidance">'
                f'<p class="ctl-note" id="review-passage-reason">{reason_text}</p>'
                f'<a class="ctl primary" href="#p-{first_index}" '
                'aria-describedby="review-passage-reason" '
                f'data-review-passage="1"{review_tense} data-line="{first.start_line}" data-target="p-{first_index}">'
                f'{passage_action}</a></article>'
            )
        compare_target = (
            "heatmap"
            if has_house_style and metrics is not None and metrics.chapters
            else "chapters"
        )
        compare_hint = (
            "review_compare_hint" if compare_target == "heatmap" else "review_compare_limited"
        )
        review_routes: list[tuple[str, str, str, str]] = [
            ("review_compare", compare_hint, "review_compare_action", compare_target),
        ]
        if metrics is not None or has_pacing:
            review_routes.append(
                ("review_rhythm", "review_rhythm_hint", "review_rhythm_action",
                 "pacing" if has_pacing else "dist")
            )
        if (
            fingerprint is not None and metrics is not None and metrics.chapters
            and fingerprint.dimensions
            and any(all(ch.num in dimension["scores"] for dimension in fingerprint.dimensions)
                    for ch in chapters)
        ):
            review_routes.append(
                ("review_style_space", "review_style_space_hint", "review_style_space_action", "dim-canvas")
            )
        active_ids = {sec_id for sec_id, _ in active_sections}
        for _title_key, hint_key, action_key, target in ([] if controls else review_routes):
            parts.append(
                f'<article class="review-route"><a class="ctl" href="#{target}" '
                f'data-help="{L(hint_key)}" data-jump="#{target}">{L(action_key)}</a></article>'
            )
        if not controls and "scenes" in active_ids:
            parts.append(
                f'<article class="review-route"><a class="ctl" href="#scenes" '
                f'data-help="{L("analysis_nav_help_scenes")}" data-jump="#scenes">{L("panel_scenes")}</a></article>'
            )
        if not controls and "characters" in active_ids:
            parts.append(
                f'<article class="review-route"><a class="ctl" href="#characters" '
                f'data-help="{L("analysis_nav_help_characters")}" data-jump="#characters">{L("panel_characters")}</a></article>'
            )
        parts.append("</div>")
        if not controls:
            parts.append(f'<p class="ctl-note">{metric_reference_link(labels, "analysis-review")}</p>')
        parts.append("</div></section>")

    # --- Toolbar ----------------------------------------------------------
    search_icon = ui_icon("search", size=14, css_class="search-icon")
    prev_icon = ui_icon("chevron-up", size=12)
    next_icon = ui_icon("chevron-down", size=12)
    clear_icon = ui_icon("x", size=12)
    parts.append('<div class="toolbar">')
    parts.append('<span class="text-search-group">')
    parts.append(
        '<span class="search-input-wrap">'
        f'<span class="search-icon-wrap" aria-hidden="true">{search_icon}</span>'
        f'<input class="ctl" type="search" id="text-search" autocomplete="off" '
        f'placeholder="{L("text_search")}" aria-label="{L("text_search")}" '
        f'aria-controls="chapters" data-help="{L("reading_help_search")}" '
        'aria-keyshortcuts="/ Control+F Meta+F Enter Shift+Enter Escape"/>'
        f'<kbd class="search-kbd-badge" title="{L("kbd_shortcut")}">{L("search_shortcut")}</kbd>'
        '</span>'
    )
    parts.append(
        f'<button type="button" class="ctl" id="text-search-prev" hidden '
        f'aria-label="{L("text_search_prev")}" title="{L("text_search_prev")}" aria-keyshortcuts="Shift+Enter">{prev_icon}</button>'
    )
    parts.append(
        f'<button type="button" class="ctl" id="text-search-next" hidden '
        f'aria-label="{L("text_search_next")}" title="{L("text_search_next")}" aria-keyshortcuts="Enter">{next_icon}</button>'
    )
    parts.append(
        f'<button type="button" class="ctl" id="text-search-clear" hidden '
        f'aria-label="{L("text_search_clear")}" title="{L("text_search_clear")}" aria-keyshortcuts="Escape">'
        f'{clear_icon}</button>'
    )
    parts.append(
        '<span class="ctl-note" id="text-search-status" role="status" aria-live="polite"></span>'
    )
    parts.append("</span>")
    if controls and research_context_token:
        parts.append(
            compact_control(
                label(labels, "manuscript_terms_heading"),
                "tag",
                control_id="research-reader-terms",
                css_class="ctl reader-compact-control reader-terms-btn",
                help_text=label(labels, "manuscript_terms_help"),
                label_sr_only=True,
            )
        )
    if not (has_reading and controls):
        parts.append(checkbox_field('<input type="checkbox" id="filter-flags"/>', L("filter_flags"),
                                    extra_class="js-analysis-control"))
        if paragraphs:
            parts.append(metric_control)
    parts.append('<span class="legend">')
    parts.append(f'<strong>{L("cmd_layer_tense_hint")}</strong>')
    for key, color in (
        ("present", "var(--present)"),
        ("past", "var(--past)"),
        ("mixed", "var(--mixed)"),
        ("neutral", "var(--neutral)"),
    ):
        parts.append(
            f'<span><span class="swatch" style="background:{color}"></span>{L(key)}</span>'
        )
    parts.append(
        f'<span><span class="swatch" style="background:var(--flag)"></span>'
        f"{L('flag_min_severity')} {flag_min_severity}</span>"
    )
    parts.append("</span>")
    parts.append(f'<a class="totop" href="#top">↑ {L("top")}</a>')
    parts.append(
        f'<p class="ctl-note toolbar-note" id="paragraph-metrics-note">{L("paragraph_metrics_note")}</p>'
    )
    parts.append("</div>")
    if paragraphs:
        parts.append(
            '<div class="row paragraph-filter-state">'
            + status_banner("paragraph-filter-empty", L("paragraph_filter_empty"), hidden=True)
            + status_banner("paragraph-filter-suspended", L("paragraph_filter_suspended"), hidden=True)
            + f'<button type="button" class="ctl ctl-sm js-analysis-control" id="paragraph-filter-reset" hidden>'
            f'{L("paragraph_filter_reset")}</button></div>'
        )

    if reader_analysis_controls:
        parts.append(layer_language_note + layer_evidence_status)
    else:
        parts.append(layer_legend)

    if not tense_available:
        parts.append(f'<p class="hint">{L("no_tense")}</p>')

    # --- Chapter map ------------------------------------------------------
    by_chapter: dict[int, list[tuple[int, Any]]] = {}
    paragraph_content: dict[str, list[Any]] = {}
    for idx, p in enumerate(paragraphs):
        by_chapter.setdefault(p.chapter_num, []).append((idx, p))

    main_start = len(parts)
    profile_markup: dict[int, str] = {}
    chapter_markup: dict[int, str] = {}
    display_text = {block.profile_index: block.text for block in reader_document or () if block.profile_index is not None}
    first_heading = next((block.start_line for block in reader_document or () if block.is_chapter), None)
    implicit = (chapters[0] if reader_document is not None and chapters
                and (first_heading is None or chapters[0].start_line < first_heading) else None)
    implicit_strip = ""
    parts.append('<main id="chapters" role="main" tabindex="-1">')
    for chapter in chapters:
        chapter_start = len(parts)
        chapter_paras = by_chapter.get(chapter.num, [])
        chapter_flagged = sum(p.severity >= flag_min_severity for _, p in chapter_paras)
        has_flags = chapter_flagged > 0
        classes = "chapter has-flags" if has_flags else "chapter"
        parts.append(
            f'<section class="{classes}" id="ch-{chapter.num}" '
            f'data-start="{chapter.start_line}" data-end="{chapter.end_line}">'
        )
        parts.append('<div class="chapter-head">')
        parts.append(
            f'<h2><button class="chapter-toggle" type="button" data-chapter-toggle '
            f'aria-expanded="true" title="{esc(L("chapter_fold"), quote=True)}" '
            f'aria-label="{esc(L("chapter_fold"), quote=True)}"></button>'
            f"{chapter.num}. {esc(chapter.title)}</h2>"
        )
        words_unit = L("words_one") if chapter.words == 1 else L("words")
        paragraphs_unit = L("paragraphs_one") if chapter.paragraphs == 1 else L("paragraphs")
        flags_unit = L("flags_one") if chapter_flagged == 1 else L("flags")
        parts.append(
            f'<span class="meta">{N(chapter.words, 0)} {words_unit} · '
            f"{chapter.paragraphs} {paragraphs_unit} · {esc(tense_label(labels, chapter.dominant))} · "
            f"{chapter_flagged} {flags_unit} · {L('line')} {chapter.start_line}–{chapter.end_line}</span>"
        )
        parts.append("</div>")

        if chapter_paras:
            strip_start = len(parts)
            parts.extend((
                '<div class="chapter-comparison-status" hidden><p class="ctl-note"></p>'
                '<button type="button" class="ctl ctl-sm" data-chapter-counted-results '
                'aria-controls="craft-jump-bar" hidden></button></div>',
                "",
            ))
            chapter_gaps: dict[str, str | None] = {}
            near_zero_majority = ""
            for idx, p in chapter_paras:
                sev = f" sev-{p.severity}" if p.severity >= flag_min_severity else ""
                width = max(1.0, p.words / scale * 100.0)
                dom_label = tense_label(labels, p.dominant)
                sev_label = label(labels, f"severity_{p.severity}")
                tooltip = (
                    f"{line_label(labels, p)} · {label(labels, 'cmd_layer_tense_hint')} · {dom_label} · "
                    f"{label(labels, 'present')} {p.present_hits} / "
                    f"{label(labels, 'past')} {p.past_hits} · {sev_label}"
                    if tense_available else f"{line_label(labels, p)} · {label(labels, 'no_tense')}"
                )
                layer_payload: dict[str, list[Any]] = {}
                for key in PARAGRAPH_COMPARISON_LAYERS:
                    info = layer_data.get(key, {}).get(idx)
                    if info is None:
                        continue
                    value, z = info.value, info.z
                    reference = N(info.chapter_median, 1) if info.chapter_median is not None else None
                    if z is None:
                        if key not in chapter_gaps or chapter_gaps[key] == "short_paragraph":
                            chapter_gaps[key] = info.reason
                        # The selector already carries the label and unit for measured-only rows.
                        layer_payload[key] = [N(value, 1), info.reason, reference]
                        continue
                    chapter_gaps[key] = None
                    if info.zero_majority_near:
                        near_zero_majority = key
                    # Use the same scale and reference as the evidence card.
                    colour = z_color(info.raw_z if info.raw_z is not None else z)
                    position = max(0.0, min(100.0, 50.0 + z / Z_COLOR_LIMIT * 50.0))
                    layer_payload[key] = [colour, None, z, N(value, 1), info.notable, round(position, 1), reference]
                layer_attr = (
                    f" data-layers='{attr_json(layer_payload, single_quoted=True)}'"
                    if layer_payload
                    else ""
                )
                parts.append(
                    f'<button class="chip {tense_class(p.dominant)}{sev}" '
                    f'style="flex:{width:.2f} 0 auto" data-target="p-{idx}"{layer_attr} '
                    f'title="{esc(tooltip)}" aria-label="{esc(tooltip)}" aria-expanded="false"></button>'
                )
            gaps = {key: "too_few_paragraphs" if reason == "short_paragraph" else reason
                    for key, reason in chapter_gaps.items() if reason is not None}
            caution = f' data-near-zero-majority="{near_zero_majority}"' if near_zero_majority else ""
            parts[strip_start + 1] = (
                f"<div class=\"strip\" data-comparison-gaps='{attr_json(gaps, single_quoted=True)}'{caution}>"
            )
            parts.append("</div>")
            if chapter is implicit:
                implicit_strip = "".join(parts[strip_start:])

            chapter_markup[chapter.start_line] = "".join(parts[chapter_start:])
            for idx, p in chapter_paras:
                paragraph_start = len(parts)
                dom_label = tense_label(labels, p.dominant)
                sev_label = label(labels, f"severity_{p.severity}")
                flag_attrs = ""
                flag_cls = ""
                if p.severity >= flag_min_severity:
                    flag_attrs = (
                        f' data-severity="{p.severity}"'
                        f' data-pre="{p.present_hits}"'
                        f' data-pas="{p.past_hits}"'
                        f' data-tense-trigger="{p.tense_trigger}"'
                    )
                    flag_cls = f" flagged sev-{p.severity}"
                elif p.tense_analysis is not None or (
                    tense_available and has_paragraph_evidence and (p.present_hits or p.past_hits)
                ):
                    flag_attrs = f' data-pre="{p.present_hits}" data-pas="{p.past_hits}"'
                parts.append(
                    f'<div class="ptext{flag_cls}" id="p-{idx}" data-start="{p.start_line}" '
                    f'data-end="{p.end_line}" data-paragraph-sha256="{paragraph_identity(p)["paragraph_sha256"]}" '
                    f'data-markers="{int(can_edit)}"{flag_attrs}>'
                )
                anchor = (f"{line_label(labels, p)} · {label(labels, tense_method)} · {dom_label} · {sev_label}"
                          if tense_available else f"{line_label(labels, p)} · {label(labels, 'no_tense')}")
                if p.severity < flag_min_severity and p.tense_priority != "counts":
                    anchor += " · " + label(labels, "reading_tense_priority_" + p.tense_priority)
                stats = " · ".join((
                    f"{label(labels, 'present')} {p.present_hits if tense_available else '–'}",
                    f"{label(labels, 'past')} {p.past_hits if tense_available else '–'}",
                    *(
                        f"{label(labels, title)} {value if measured(key) else '–'}"
                        for key, title, value in (
                            ("asl", "ASL", N(p.asl, 1)),
                            ("dialogue", "dialogue", P(p.dialogue_pct)),
                            ("function", "function_words", P(p.function_word_pct)),
                            ("filter", "feat_filter", N(p.filter_density, 1)),
                            ("sensory", "layer_sensory", N(p.sensory_density, 1)),
                            ("modal", "feat_modal", N(p.modal_density, 1)),
                            ("nominal", "feat_nominal", N(p.nominal_density, 1)),
                            ("passive", "feat_passive", N(p.passive_density, 1)),
                        )
                    ),
                    f"{p.words} {label(labels, 'words')}",
                ))
                paragraph_content[f"p-{idx}"] = [display_text.get(idx, p.text), anchor, stats]
                batch = options.paragraph_evidence_batches.get(idx)
                if batch is not None:
                    metadata = options.paragraph_evidence_metadata[idx]
                    paragraph_content[f"p-{idx}"].extend((None, {"batch": batch, **metadata}))
                elif paragraph_evidence is not None and idx in paragraph_evidence:
                    paragraph_content[f"p-{idx}"].append(paragraph_evidence[idx])
                if not options.live_workspace:
                    # The fallback preserves the full offline report without JavaScript.
                    # JavaScript removes the inert fallback before lazy rendering.
                    parts.append(
                        f'<noscript><div class="ptext-inner"><p>{esc(display_text.get(idx, p.text))}</p><details class="paragraph-values">'
                        f"<summary>{L('paragraph_values')}</summary>"
                        f'<div class="anchor">{esc(anchor)}</div><div class="stats">{esc(stats)}</div></details>'
                    )
                    if can_edit:
                        buttons = " ".join(
                            f'<button class="ctl" data-marker-kind="{esc(kind, quote=True)}" '
                            f'data-line="{p.start_line}">{esc(label(labels, "marker_action_" + kind))}</button>'
                            for kind in ("pruefen", "sachcheck", "todo", "achtung")
                        )
                        parts.append(
                            f'<div class="row marker-row">{buttons}'
                            f'<span class="marker-note-slot" '
                            f'data-placeholder="{esc(label(labels, "marker_note"), quote=True)}"></span>'
                            f"</div>"
                        )
                    parts.append("</div></noscript>")
                parts.append("</div>")
                profile_markup[idx] = "".join(parts[paragraph_start:])
        parts.append("</section>")
    if reader_document is not None:
        parts[main_start:] = ['<main id="chapters" role="main" tabindex="-1">']
        section_open = False
        for block, notice in reader_blocks_with_coverage(reader_document, preface_end=None if implicit else first_heading):
            if block.is_chapter:
                if section_open:
                    parts.append("</section>")
                header = chapter_markup.get(block.start_line)
                if header:
                    parts.append(header)
                else:
                    target = f"ch-{block.chapter_num}" if block.chapter_num is not None else f"source-{block.start_line}"
                    parts.append(f'<section class="chapter" id="{target}" data-start="{block.start_line}" data-end="{block.end_line}">'
                                 f'<div class="chapter-head"><h2>{esc(block.text)}</h2></div>')
                section_open = True
                continue
            if not section_open:
                if implicit:
                    parts.append(f'<section class="chapter reader-preface" id="ch-{implicit.num}" data-start="{implicit.start_line}" data-end="{implicit.end_line}">'
                                 '<span id="reader-preface"></span>' + implicit_strip)
                else:
                    parts.append('<section class="chapter reader-preface" id="reader-preface">')
                section_open = True
            if block.profile_index is not None:
                parts.append(profile_markup[block.profile_index])
            else:
                if notice:
                    coverage = L(notice)
                    if notice != "reading_coverage":
                        coverage = L("reading_coverage_area").format(area=f"<span>{coverage}</span>")
                    parts.append(f'<p class="reader-coverage" role="note">{coverage}</p>')
                parts.append(reader_block_html(block))
        if section_open:
            parts.append("</section>")
    parts.append("</main>")
    content_json = _script_json(paragraph_content)
    parts.append(f'<script type="application/json" id="paragraph-content">{content_json}</script>')
    parts.append('<div id="manuscript-analysis-panels">')

    # --- Key metrics (grouped for scanability) ----------------------------
    matrix_jump = "#matrix" if chapters else None
    has_style_panel = fingerprint is not None and metrics is not None and bool(metrics.chapters)
    style_jump = "#style" if has_style_panel else None
    heatmap_jump = "#heatmap" if has_style_panel and has_house_style else style_jump
    bands_jump = "#bands" if has_style_panel and has_house_style else style_jump
    scope_tiles = [
        kpi(N(total_words, 0), help_term(labels, "corpus_words" if metrics is not None else "words", L("words_prose")), jump=matrix_jump),
        kpi(N(len(chapters), 0), L("chapter"), jump=matrix_jump),
        kpi(N(len(paragraphs), 0), L("paragraphs"), jump=matrix_jump),
    ]
    rhythm_tiles: list[str] = []
    language_tiles: list[str] = []
    lexis_tiles: list[str] = []
    style_details: list[str] = []
    if metrics is not None:
        has_tokens = bool(metrics.tokens)
        scope_tiles.append(kpi(N(metrics.total_sentences, 0), L("sentences"), jump=matrix_jump))
        rhythm_jump = ("#pacing" if has_pacing else "#dist") if has_tokens else None
        rhythm_tiles.append(
            kpi(
                N(metrics.asl, 2) if has_tokens else "–",
                help_term(labels, "asl", L("measurement_words_per_sentence")),
                jump=rhythm_jump,
            )
        )
        rhythm_tiles.append(
            kpi(
                P(metrics.staccato_pct) if has_tokens else "–",
                L("measurement_short_sentences"),
                bar=metrics.staccato_pct if has_tokens else None,
                jump=rhythm_jump,
            )
        )
        has_dialogue_share = has_tokens and bool(metrics.clean_words)
        dialogue_layer = "dialogue" if has_dialogue_share and has_paragraph_evidence and measured("dialogue") else None
        language_tiles.append(
            kpi(
                P(metrics.dialog_ratio) if has_dialogue_share else "–",
                help_term(labels, "dialogue", L("analysis_dialogue_share")),
                bar=metrics.dialog_ratio if has_dialogue_share else None,
                layer=dialogue_layer,
            )
        )
        language_tiles.append(
            kpi(
                P(metrics.first_person_start_rate) if has_tokens else "–",
                help_term(labels, "first_start", L("feat_ich_start")),
                bar=metrics.first_person_start_rate if has_tokens else None,
                jump=heatmap_jump,
            )
        )
    scope_tiles.append(
        kpi(
            N(total_flagged, 0),
            help_term(labels, "flagged", L("panel_flags")),
            jump="#flags" if has_chapters else None,
            flags=True,
        )
    )
    function_layer = "function" if function_pct is not None and paragraphs and measured("function") else None
    language_tiles.append(
        kpi(
            P(function_pct) if function_pct is not None else "–",
            help_term(labels, "function_words", L("function_words")),
            bar=function_pct,
            layer=function_layer,
        )
    )
    if metrics is not None:
        for key, name, lexical_value, precision in (
            ("mtld", "MTLD", getattr(metrics, "mtld", None), 1),
            ("guiraud", "Guiraud R", metrics.guiraud_r, 2),
            ("ttr", "TTR", metrics.ttr, 4),
            ("yules", "Yule&#8217;s K", metrics.yules_k, 1),
            ("hd_d", "HD-D", getattr(metrics, "hd_d", None), 3),
            ("mattr", "MATTR", getattr(metrics, "mattr", None), 3),
            ("maas", "Maas a²", getattr(metrics, "maas_a2", None), 3),
        ):
            if lexical_value is None or not has_tokens:
                display_value, lexical_jump = "–", None
            else:
                display_value, lexical_jump = N(lexical_value, precision), bands_jump
            lexis_tiles.append(kpi(
                display_value, help_term(labels, key, name), jump=lexical_jump,
            ))
    if fingerprint is not None:
        drifters = fingerprint.top_deviants(1)
        if drifters:
            num, mean_abs = drifters[0]
            devs = fingerprint.deviations.get(num, {})
            top_field = max(devs, key=lambda k: abs(devs[k])) if devs else None
            top_layer = FEATURE_LAYERS.get(top_field) if top_field else None
            top_chapter = next((c for c in chapters if c.num == num), None)
            top_title = top_chapter.title if top_chapter is not None else ""
            style_details.append(
                kpi(
                    f"Ø {N(mean_abs, 1)}",
                    help_term(
                        labels,
                        "fingerprint",
                        f"{L('deviation')} · {L('chapter')} {num}"
                        + (f" · {esc(top_title)}" if top_title else ""),
                    ),
                    jump=f"#ch-{num}" if top_chapter is not None else None,
                    layer=top_layer if top_chapter is not None else None,
                    only=bool(devs),
                )
            )
        style_details.append(
            kpi(
                P(fingerprint.consistency * 100, 0) if fingerprint.consistency is not None else "–",
                help_term(labels, "consistency", L("consistency")),
                bar=fingerprint.consistency * 100 if fingerprint.consistency is not None else None,
                jump=heatmap_jump,
            )
        )

    if controls:
        parts.append(
            '<section class="panel" id="analysis-measurements" aria-labelledby="analysis-measurements-heading">'
            '<div class="analysis-measurement-head">'
            f'<h2 id="analysis-measurements-heading">{L("analysis_measurements")}</h2>'
            '<details id="analysis-measurement-method">'
            + compact_control(label(labels, "metric_reference_link"), "help-circle", tag="summary", css_class="ctl")
            + '<div class="analysis-measurement-method-body">'
            + panel_guide(L("measurement_rhythm_guide"))
            + panel_guide(L("measurement_comparison_guide"))
            + panel_guide(L("measurement_language_guide"))
            + metric_reference_link(labels, "measurements", label_key="measurement_reference")
            + '</div></details></div>'
        )
    else:
        parts.append(details_start(L("analysis_measurements"), element_id="analysis-measurements", opened=True))
    parts.append('<section class="kpis">')
    if not controls:
        parts.append(f'<p class="ctl-note">{metric_reference_link(labels, "measurements")}</p>')
    parts.append(kpi_group(scope_tiles, label(labels, "group_scope")))
    parts.append(kpi_group(rhythm_tiles, label(labels, "group_rhythm"),
                           hint=label(labels, "measurement_rhythm_guide") if not controls else "",
                           fold=controls, element_id="kpi-rhythm"))
    parts.append(kpi_group(
        language_tiles, label(labels, "group_language"),
        hint=label(labels, "measurement_language_guide") if metrics is not None and not controls else "",
        footer=_readability_formulas(metrics, labels, language_key) if metrics is not None and not controls else "",
        fold=controls, element_id="kpi-language",
    ))
    if controls and metrics is not None:
        parts.append(_readability_formulas(metrics, labels, language_key, collapsible=True))
    if lexis_tiles and metrics is not None:
        parts.append(details_start(L("group_lexis"), element_id="kpi-lexis-drawer",
                                   extra_class="kpi-drawer"))
        parts.append(panel_guide(L("measurement_vocabulary_guide")))
        if has_chapters and metrics.tokens < MIN_TOKENS_LD:
            support = esc(label(labels, "measurement_vocabulary_sample").format(min_tokens=MIN_TOKENS_LD))
            parts.append(f'<p class="ctl-note">{support}</p>')
        parts.append(kpi_row(lexis_tiles, row_id="kpi-lexis-secondary"))
        parts.append("</details>")
    if style_details:
        parts.append(details_start(L("measurement_style_details"), extra_class="kpi-drawer"))
        parts.append(kpi_row(style_details))
        parts.append("</details>")
    parts.append("</section></section>" if controls else "</section></details>")

    # --- Flagged passages (list → paragraph → marker) ----------------------
    review_capable = bool(controls and not read_only and allowed_actions is not None and action_enabled("analysis-review"))
    parts.append(
        panel_start(
            "flags",
            labels,
            "panel_flags",
            help_key="flagged",
            badge_html=badge(N(len(flagged), 0), variant=""),
            extra_attrs=f'data-review-capable="{str(review_capable).lower()}"',
        )
    )
    if tense_available:
        parts.append(panel_guide(
            f'<strong id="triage-method">{L(tense_method)}</strong> · {L("flag_min_severity")} {flag_min_severity}. '
            + L("triage_intro")
        ))
    if flagged:
        parts.append('<div class="row triage-controls">')
        parts.append(f'<label>{L("chapter")} <select class="ctl" id="triage-chapter">'
                     f'<option value="">{L("triage_all")}</option>')
        flagged_chapters = {p.chapter_num for p in flagged}
        parts.extend(f'<option value="{chapter.num}">{chapter.num}. {esc(chapter.title)}</option>'
                     for chapter in chapters if chapter.num in flagged_chapters)
        parts.append('</select></label>')
        parts.append(f'<label>{L("flags_stage")} <select class="ctl" id="triage-severity">'
                     f'<option value="">{L("triage_all")}</option>')
        parts.extend(f'<option value="{severity}">{L(f"severity_{severity}")}</option>'
                     for severity in sorted({p.severity for p in flagged}))
        parts.append('</select></label>')
        if review_capable:
            parts.append(f'<label>{L("triage_status")} <select class="ctl" id="triage-status-filter">'
                         f'<option value="">{L("triage_all")}</option>')
            parts.extend(f'<option value="{status}">{L("triage_" + status)}</option>'
                         for status in ("unreviewed", "stale", "later", "kept", "changed"))
            parts.append('</select></label>')
        parts.append(f'<button type="button" class="ctl" id="triage-next">{L("triage_next")}</button></div>')
    if flagged or review_capable:
        parts.append(status_banner("triage-progress", css_class="ctl-note"))
        if review_capable:
            parts.append(f'<p class="ctl-note">{L("triage_storage")}</p>')
            parts.append(status_banner("triage-save-status"))
            parts.append(f'<button type="button" class="ctl" id="triage-reload" hidden>{L("triage_reload")}</button>')
    if flagged:
        para_index = {id(p): i for i, p in enumerate(paragraphs)}
        parts.append(table_wrap_start(label(labels, "panel_flags"), extra_class="flags-wrap"))
        parts.append("<thead><tr>")
        parts.append(
            f'<th scope="col">{label(labels, "flags_stage")}</th>'
            f'<th scope="col">{L("chapter")}</th>'
            f'<th scope="col" class="num">{L("line")}</th>'
            f'<th scope="col">{label(labels, "flags_excerpt")}</th>'
        )
        parts.append(f'<th scope="col">{L("triage_read")}</th>')
        if review_capable:
            parts.append(f'<th scope="col">{L("triage_status")}</th>')
        parts.append("</tr></thead><tbody>")
        for p in flagged:
            idx = para_index[id(p)]
            excerpt = " ".join(p.text.split())
            if len(excerpt) > 140:
                excerpt = excerpt[:137].rstrip() + "…"
            chapter_cell = (
                f"{L('chapter')} {p.chapter_num} · {esc(p.chapter_title)}"
                if p.chapter_title
                else f"{L('chapter')} {p.chapter_num}"
            )
            ambiguous_werden = (analysis_language == "de" and p.tense_analysis is None and p.present_hits
                                and re.search(r"\bwerden\b", p.text, re.IGNORECASE))
            cue_note = f'<p class="ctl-note">{L("reading_tense_ambiguous_werden")}</p>' if ambiguous_werden else ""
            severity_class = ("badge-neutral" if ambiguous_werden and p.present_hits == 1 else f"sev-{p.severity}")
            total = p.present_hits + p.past_hits
            present, past = str(p.present_hits), str(p.past_hits)
            if p.mixed and total:
                present += f" ({P(100 * p.present_hits / total)})"
                past += f" ({P(100 * p.past_hits / total)})"
            reason = label(labels, "triage_reason").format(
                present=present, past=past, severity=p.severity, threshold=flag_min_severity,
                mixed=label(labels, "research_value_yes" if p.mixed else "research_value_no"),
                switch=label(labels, "research_value_yes" if p.switch else "research_value_no"),
            )
            if p.mixed and p.default_mix_criterion:
                reason += " " + label(labels, "help_mixed")
                if default_mix_sensitive(p.present_hits, p.past_hits):
                    if p.present_hits == p.past_hits:
                        reason += " " + label(labels, "triage_mix_tie")
                    else:
                        smaller = "present" if p.present_hits < p.past_hits else "past"
                        reason += " " + label(labels, "triage_mix_sensitive").format(tense=label(labels, smaller))
            priority = (f'<p class="ctl-note" id="tense-priority-p-{idx}">'
                        f'{L("reading_tense_priority_" + p.tense_priority)}</p>'
                        if p.tense_priority != "counts" else "")
            parts.append(
                f'<tr class="flag-row" data-review-line="{p.start_line}" '
                f'data-target="p-{idx}" data-flags="1" '
                f'data-triage-chapter="{p.chapter_num}" data-triage-severity="{p.severity}" '
                f'data-review-sha="{paragraph_identity(p)["paragraph_sha256"]}">'
                f'<td>{badge(label(labels, f"severity_{p.severity}"), variant="", css_class=severity_class)}</td>'
                f"<td>{chapter_cell}</td>"
                f'<td class="num">{esc(line_label(labels, p))}</td>'
                f'<td class="flag-excerpt">{esc(excerpt)}{cue_note}{priority}'
                f'<details class="triage-reason"><summary>{L("reading_tense_" + p.tense_trigger if p.tense_trigger != "none" else "reading_tense_flag")}</summary>'
                f'<p id="tense-reason-p-{idx}">{esc(reason)}</p>'
                '</details></td>'
            )
            parts.append(f'<td class="triage-read-cell"><button type="button" class="ctl" data-line="{p.start_line}" '
                         f'data-target="p-{idx}" data-flags="1">{L("triage_read")}</button></td>')
            if review_capable:
                parts.append(
                    f'<td class="triage-decision-cell"><span class="ctl-note triage-saved-state">{L("triage_loading")}</span>'
                    '<div class="ctl-note triage-previous" hidden></div>'
                    f'<select class="ctl triage-choice" disabled aria-label="{L("triage_status")}">'
                    f'<option value="">{L("triage_choose")}</option>'
                    + "".join(f'<option value="{status}">{L("triage_" + status)}</option>'
                              for status in ("kept", "changed", "later"))
                    + f'</select><button type="button" class="ctl" data-triage-save disabled>{L("triage_save")}</button></td>'
                )
            parts.append("</tr>")
        parts.append("</tbody></table></div>")
    else:
        parts.append(empty_state(label(labels, "flags_empty" if tense_available else "no_tense")))
        if has_pacing:
            parts.append(f'<a class="ctl ctl-sm" href="#pacing" data-jump="#pacing">{L("review_rhythm_action")}</a>')
    parts.append("</section>")

    # --- Work markers (editor-visible, right after flagged passages) -------
    parts.append(render_markers_panel(markers, chapters, labels, can_edit))

    # --- Narrative panels (ordered by editorial workflow relevance:
    #     pacing & scenes -> dialogue, sentence craft & signal groups ->
    #     character presence & local echoes) -------------------------------
    parts.append(render_pacing_panel(pacing, labels, language_key, metrics=metrics, genre_corridor=genre_corridor))
    parts.append(scenes_panel)
    parts.append(render_dialogue_panel(dialogue, labels, language_key,
                                       counted_text_available=bool(controls and has_reading and has_paragraph_evidence)))
    if not has_pacing:
        parts.append(render_sentence_dist_panel(metrics, labels, language_key))
    sentence_bounds = metrics.sentence_dist._word_bounds if metrics is not None else None
    parts.append(render_showing_panel(
        showing, labels, language_key, short_sentence_max=sentence_bounds[0] if sentence_bounds else None,
        available_layers=available_layers,
    ))
    parts.append(render_characters_panel(characters, chapters, labels, language_key))
    parts.append(motifs_panel)

    # --- Style heatmap & passport (self-calibrated house style) -----------
    if has_house_style and fingerprint is not None and metrics is not None and metrics.chapters:
        style_views = [
            (
                "heatmap",
                "style_fingerprint",
                render_heatmap_panel(fingerprint, metrics, labels, language_key, characters=characters),
            ),
            (
                "bands",
                "style_passport",
                render_style_passport_panel(fingerprint, labels, language_key),
            ),
            (
                "dimensions",
                "style_tab_dimensions",
                style_dimensions(chapters, fingerprint, labels, language_key),
            ),
            (
                "structural",
                "style_tab_structural",
                style_structural(chapters, fingerprint, labels, language_key, chapter_metrics=metrics.chapters),
            ),
        ]
        parts.append(panel_start("style", labels, "group_style", extra_class="style-panel"))
        parts.append(
            f'<div class="style-tabs" id="style-tabs" role="tablist" aria-label="{L("group_style")}" hidden>'
        )
        style_tab_helps = {
            "heatmap": "analysis_nav_help_style",
            "bands": "style_tab_passport_help",
            "dimensions": "style_tab_dimensions_help",
            "structural": "style_tab_structural_help",
        }
        for view_id, label_key, content in style_views:
            if content:
                help_key = style_tab_helps.get(view_id, label_key)
                parts.append(
                    f'<button type="button" class="ctl" id="style-tab-{view_id}" role="tab" '
                    f'aria-controls="{view_id}" data-style-view="{view_id}" '
                    f'data-help="{L(help_key)}" title="{L(label_key)}">{L(label_key)}</button>'
                )
        parts.append('</div><div id="style-panels">')
        parts.extend(content for _, _, content in style_views if content)
        parts.append("</div></section>")
        parts.append(render_metric_context(fingerprint, metrics.chapters, labels, language_key))
    elif fingerprint is not None and metrics is not None and metrics.chapters:
        # Chapters exist, but none reaches the comparability floor: explain the
        # minimum instead of presenting an empty or misleading style reference.
        min_chapters = fingerprint.thresholds.min_chapters
        parts.append(panel_start("style", labels, "group_style"))
        parts.append(
            '<p class="ctl-note">'
            + L("style_unavailable_note")
            .replace("{min_chapters}", str(min_chapters))
            .replace("{min_words}", str(MIN_COMPARABLE_WORDS))
            + "</p>"
            + style_dimensions(chapters, fingerprint, labels, language_key)
            + "</section>"
        )

    parts.append(render_register_targets(fingerprint, metrics, labels, language_key, settings_available=can_edit))

    # --- Chapter matrix ---------------------------------------------------
    if chapters:
        parts.append(panel_start("matrix", labels, "chapter_table"))
        parts.append(panel_guide(L("chapter_table_reading")))
        if can_edit and manuscript_pdf_token:
            parts.append(
                '<p id="matrix-revision-baseline" class="ctl-note" hidden>'
                f'{metric_reference_link(labels, "revisions", label_key="editor_compare_chapters_heading")} · <span></span></p>'
            )
        if has_house_style and fingerprint is not None and metrics is not None and metrics.chapters:
            parts.append(
                f'<div class="cockpit-toolbar">'
                f'<a href="#heatmap" class="ctl cockpit-switch" data-jump="#heatmap" '
                f'title="{L("cockpit_switch_heatmap")}">{L("cockpit_switch_heatmap")} →</a>'
                '</div>'
            )
        parts.append(details_start(L("analysis_coverage"), extra_class="analysis-coverage")
                     + panel_guide(L("analysis_chapter_coverage")) + '</details>')
        parts.append(table_wrap_start(label(labels, "chapter_table")))
        parts.append("<thead><tr>")
        parts.append(
            f'<th scope="col">{help_term(labels, "chapter_row", "#")}</th>'
            f'<th scope="col">{help_term(labels, "chapter_row", L("chapter"))}</th>'
            f'<th scope="col" class="num">{help_term(labels, "words", L("words"))}</th>'
            f'<th scope="col" class="num">{help_term(labels, "asl", L("readability_asl"))}</th>'
            f'<th scope="col" class="num">{help_term(labels, "dialogue", L("dialogue"))}</th>'
            f'<th scope="col" class="num">{help_term(labels, "function_words", L("function_words"))}</th>'
            f'<th scope="col">{help_term(labels, "chapter_tense", L("past") + "/" + L("present"))}</th>'
            f'<th scope="col" class="num">{help_term(labels, "chapter_flags", L("flagged"))}</th>'
        )
        if fingerprint is not None:
            parts.append(
                f'<th scope="col" class="num">{help_term(labels, "chapter_deviation", L("deviation"))}</th>'
            )
        parts.append("</tr></thead><tbody>")
        measured_chapters = {chapter.num: chapter for chapter in metrics.chapters} if metrics is not None else {}
        measurements = [measured_chapters.get(chapter.num) or chapter for chapter in chapters]
        max_asl = max((chapter.asl for chapter in measurements), default=1.0) or 1.0
        max_dialog = max((chapter.dialog_pct for chapter in measurements), default=1.0) or 1.0
        for c, chapter_values in zip(chapters, measurements, strict=True):
            chapter_flagged = sum(p.severity >= flag_min_severity for _, p in by_chapter.get(c.num, []))
            row_hint = ' data-flags="1"' if chapter_flagged else ""
            chapter_title = c.title if c.title.strip() else f'{label(labels, "chapter")} {c.num}'
            flag_markup = (
                f'<span class="badge badge-flag">{chapter_flagged}</span>'
                if chapter_flagged
                else '<span class="text-muted">0</span>'
            )
            parts.append(
                f'<tr class="row-link" data-jump="#ch-{c.num}" data-chapter-num="{c.num}"{row_hint}>'
                f'<td>{c.num}</td><td>{chapter_link(c.num, chapter_title, flags=bool(chapter_flagged))}</td>'
                f'<td class="num" data-revision-metric="words_delta">{N(chapter_values.words, 0)}</td>'
                f'<td class="num bar-cell" data-revision-metric="asl_delta">'
                f'<i style="--v:{chapter_values.asl / max_asl * 100:.0f}%"></i>'
                f"{N(chapter_values.asl, 1)}</td>"
                f'<td class="num bar-cell" data-revision-metric="dialog_pct_delta">'
                f'<i style="--v:{chapter_values.dialog_pct / max_dialog * 100:.0f}%"></i>'
                f"{P(chapter_values.dialog_pct)}</td>"
                f'<td class="num">{P(chapter_values.function_word_pct)}</td>'
                f'<td><span class="badge {tense_class(c.dominant)}">{esc(tense_label(labels, c.dominant))}</span></td>'
                f'<td class="num">{flag_markup}</td>'
            )
            if fingerprint is not None:
                dev = fingerprint.deviations.get(c.num, {})
                if dev:
                    named = ", ".join(
                        f"{label(labels, label_key)}: z* = {N(deviation_value, 1, signed=True)}"
                        for field_name, label_key, _unit in FEATURES
                        if (deviation_value := dev.get(field_name)) is not None
                    )
                    parts.append(
                        f'<td class="num" title="{esc(named, quote=True)}"><span class="badge badge-deviation">{len(dev)}</span></td>'
                    )
                elif any(z is not None for z in fingerprint.z_scores.get(c.num, {}).values()):
                    parts.append('<td class="num">0</td>')
                else:
                    parts.append('<td class="num">–</td>')
            parts.append("</tr>")
        parts.append("</tbody></table></div></section>")

    parts.append("</div>")  # closes manuscript-analysis-panels
    parts.append("</div>")  # closes analysis-outline-document
    parts.append(analysis_outline)
    parts.append("</div></div>")  # closes analysis-outline-layout and analysis-outline-folder
    if not has_reading:
        parts.append("</div>")

    if controls:
        if controls and has_reading:
            parts.append("</div></div></section>")
        parts.append("</div>")

    # --- Publications (for standalone non-interactive reports) ------------
    if not controls and artifacts:
        parts.append(artifacts_panel(artifacts, labels, language_key, title_key="artifacts"))

    if controls:
        parts.append(license_terms(labels))
    scripts = _JS_FILES if controls else _REPORT_JS_FILES
    if controls and not read_only:
        scripts += ("research-passage-suggestions.js",)
    if can_edit:
        scripts += ("revision-measurements.js",)
    if rehearsal_token:
        scripts += ("scene-rehearsal.js",)
    if not controls and (motifs_panel or (paragraph_evidence and (has_pacing or showing))):
        scripts += (_PASSAGE_NAVIGATION_SCRIPT,)
    diagram_library = ""
    map_library = ""
    teleprompter_library = ""
    speech_library = ""
    if controls:
        if options.external_diagram_library:
            diagram_library = ('<script type="application/json" id="research-diagram-library" '
                               f'data-src="{DIAGRAM_LIBRARY_ROUTE}"></script>')
            map_library = ('<script type="application/json" id="dossier-map-library" '
                           f'data-src="{MAP_LIBRARY_ROUTE}"></script>')
            teleprompter_library = ('<script type="application/json" id="lixity-teleprompter-library" '
                                    f'data-src="{TELEPROMPTER_BUNDLE_ROUTE}"></script>')
        else:
            diagram_library = ('<script type="application/json" id="research-diagram-library">'
                               + _script_json(_bundle((DIAGRAM_LIBRARY_FILE,))) + "</script>")
            map_library = ('<script type="application/json" id="dossier-map-library">'
                           + _script_json(_bundle((MAP_LIBRARY_FILE,))) + "</script>")
            teleprompter_library = ('<script type="application/json" id="lixity-teleprompter-library">'
                                    + _script_json(_bundle(TELEPROMPTER_SCRIPTS)) + "</script>")
    if speech_enabled:
        if options.external_diagram_library:
            speech_library = ('<script type="application/json" id="lixity-speech-library" '
                              f'data-src="{SPEECH_BUNDLE_ROUTE}"></script>')
        else:
            speech_library = ('<script type="application/json" id="lixity-speech-library">'
                              + _script_json(_bundle(NATIVE_AUDIO_SCRIPTS)) + "</script>")
    parts.extend(
        [
            "</div>",
            ("<footer></footer>" if controls else
             f"<footer><span>{esc(engine_name)}</span> · <span>{esc(title)}</span></footer>"),
            diagram_library,
            map_library,
            teleprompter_library,
            speech_library,
            f"<script>{_bundle(scripts + (('desktop-bridge.js',) if can_edit else ()))}</script>",
            "</body>",
            "</html>",
        ]
    )
    return parts
