"""lixity.ui.dashboard – Self-contained HTML reader and analysis renderer.

Renders an interactive stylometric report combining KPI cards, sentence rhythm bars,
diverging z-score heatmap, style reference, exploratory rank projections, chapter map,
and editor-visible work markers with floating tooltips.
"""

import html
import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from ..dialogue import DIALOGUE_PARAGRAPH_SHARE
from ..diversity import MIN_TOKENS_LD
from ..language import ResolvedLanguage
from ..markers import Marker
from ..models import CorpusMetrics
from ..pipeline import DocumentAnalysis, paragraph_identity
from ..site import docs_url
from ..status import FLAG_MIN_SEVERITY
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
    chapter_link,
    checkbox_field,
    close_button,
    compact_control,
    comparison_legend,
    details_start,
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
    modal_shell,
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
    submission_controls,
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
    reader_trend_control,
    reading_controls,
    reading_metric_control,
)
from .markers_panel import render_markers_panel
from .metric_reference import rule_labels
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
from .tense_review import render_tense_review, tense_summary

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
        f'<span>{syllables} · {asw} {L("readability_per_word")}</span>'
        f'{metric_reference_link(labels, "measure-flesch") if flesch_available else ""}</dd></div>'
        f'<div><dt>{help_term(labels, "lix", "LIX")}</dt>'
        f'<dd><b>{N(metrics.lix, 1) if available else "–"}</b>'
        f'<span>{L("readability_long_words")} {long_words}</span>'
        f'{metric_reference_link(labels, "measure-lix") if available else ""}</dd></div>'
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
        options or DashboardOptions(), title=title, labels=rule_labels(interface.labels, resolved),
        language_name=resolved.name, language_key=interface.key,
        flag_min_severity=flag_min_severity,
    )
    return _dashboard_parts(
        DashboardRenderInput(
            analysis.chapters, analysis.paragraphs, analysis.paragraph_layers,
            metrics=analysis.metrics, fingerprint=analysis.fingerprint,
            paragraph_evidence=analysis.evidence,
            content=content or DashboardContent(),
            paragraph_available_layers=analysis.paragraph_available_layers, reader_trends=analysis.reader_trends,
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
    return _DashboardRenderer(data, options).render()


class _DashboardRenderer:
    """Build one response in document order. Never share state between requests."""

    def __init__(self, data: DashboardRenderInput, options: DashboardOptions) -> None:
        self.data = data
        self.options = options
        self.parts: list[str] = []
        severity = options.flag_min_severity
        controls = self.options.controls
        chapters = self.data.chapters
        paragraphs = self.data.paragraphs
        metrics = self.data.metrics
        fingerprint = self.data.fingerprint
        read_only = self.options.read_only
        language_key = self.options.language_key
        reader_document = self.data.content.reader_document
        local_reference = controls and not read_only
        self.guide_base = metric_reference_base(language_key, local=local_reference)
        if local_reference:
            self.guide_base = self.options.api_base.removesuffix("/api") + self.guide_base
        self.has_paragraph_evidence = bool(self.data.paragraph_evidence or self.options.paragraph_evidence_batches)
        self.allowed_actions = set(self.options.enabled_actions) if self.options.enabled_actions is not None else None
        self.can_edit = controls and not read_only
        self.show_project_overview = self.can_edit and self.options.project_overview_enabled
        self.adapter_export = self.allowed_actions is not None and self.action_enabled("export")
        adapter_actions = ("sync", "audit", "prune", "gdrive") if self.allowed_actions is not None else ()
        self.result_actions = [action for action in ("analyze", *adapter_actions, "rebuild") if self.action_enabled(action)]

        self.rehearsal_token = (self.options.scene_intents_token or self.options.manuscript_pdf_token) if (
            self.can_edit and self.allowed_actions is not None and self.action_enabled("analysis-intents")
        ) else ""

        self.speech_enabled = controls and self.allowed_actions is not None and (
            self.action_enabled("speech-plan") or self.action_enabled("speech-render"))

        self.reader_enabled = (
            controls and self.allowed_actions is not None and "research-reader" in self.allowed_actions
        )
        self.manuscript_links_mode = (
            "1" if not read_only and self.allowed_actions is not None and "research-manuscript-link" in self.allowed_actions
            else "read" if self.allowed_actions is not None and
            {"research-manuscript-review", "research-manuscript-link"}.intersection(self.allowed_actions)
            else "0"
        )
        self.html_lang = language_key if language_key not in ("auto", "generic") else "en"
        self.labels = {**(options.labels or {}), "_metric_reference_base": self.guide_base}
        self.L, self.N, self.P = panel_formatters(self.labels, options.language_key)
        self.current_language = language_key if options.current_language is None else options.current_language
        self.language_options = options.language_options or analysis_language_options(self.labels)

        self.total_words = metrics.tokens if metrics is not None else sum(c.words for c in chapters)
        if severity is None:
            severity = (
                fingerprint.thresholds.flag_min_severity
                if fingerprint is not None
                else int(FLAG_MIN_SEVERITY)
            )
        if severity not in (1, 2, 3):
            severity = int(FLAG_MIN_SEVERITY)
        self.flag_min_severity = severity
        # The analysis language and method belong to the measured edition, even
        # when the author uses a different language for the workspace controls.
        self.analysis_language = self.options.corpus_config.language if self.options.corpus_config else language_key
        grammar = paragraphs[0].tense_analysis if paragraphs else None
        self.tense_method = "reading_tense_lexical"
        if grammar is not None:
            self.tense_method = ("reading_tense_grammar_narration" if grammar.get("scope") == "narration"
                            else "reading_tense_grammar_all")
        elif self.options.corpus_config and self.options.corpus_config.tense_model:
            self.tense_method = "reading_tense_grammar_" + self.options.corpus_config.tense_scope
        elif self.options.corpus_config and (self.options.corpus_config.praesens_regex is not None
                                        or self.options.corpus_config.praeteritum_regex is not None):
            self.tense_method = "reading_tense_custom"
        self.total_flagged = sum(1 for p in paragraphs if p.severity >= self.flag_min_severity)
        self.scale = max(1, max((p.words for p in paragraphs), default=1))

        self.function_pct = metrics.function_word_pct if metrics is not None and metrics.tokens else None
        self.has_house_style = bool(
            fingerprint is not None
            and any(float(base.get("sigma") or 0.0) > 0.0 for base in fingerprint.baseline.values())
        )
        self.has_chapters = bool(chapters) and self.total_words > 0
        self.has_reading = self.has_chapters or bool(reader_document)
        self.first_workspace = self.can_edit and not self.has_reading and not self.show_project_overview and not self.options.research_context_token
        self.default_view = "analysis" if self.has_reading or self.first_workspace or (read_only and not self.options.research_context_token) else "research"

    def action_enabled(self, action: str) -> bool:
        return not self.options.read_only and (self.allowed_actions is None or action in self.allowed_actions)

    def measured(self, key: str) -> bool:
        layers = self.data.paragraph_available_layers
        return layers is None or key in layers

    def render(self) -> list[str]:
        self._document_head()
        self._navigation()
        self._context()
        self._welcome()
        if self.options.controls:
            self._project_panes()
        self._reader_controls()
        self._empty_analysis()
        self._analysis_sections()
        self._legend()
        self._reader_navigation()
        self._outline()
        self._toolbar()
        self._chapters()
        self._measurements()
        self._analysis_panels()
        self._house_style()
        self._chapter_comparison()
        self._footer()
        self._scripts()
        return self.parts

    def _workspace_labels(self) -> str:
        esc = html.escape
        labels = self.labels
        return esc(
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
                        "marker_remove",
                        "marker_remove_confirm",
                        "marker_remove_done",
                        "marker_remove_done_confirm",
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
                        "scene_rehearsal_summary",
                        "scene_rehearsal_stale_count",
                    )
                    if (self.speech_enabled or not key.startswith("speech_"))
                    and (self.can_edit or not key.startswith(("live_", "collaboration_")))
                },
                ensure_ascii=False,
            ),
            quote=True,
        )

    def _project_metadata(self) -> None:
        chapters, metrics = self.data.chapters, self.data.metrics
        labels, N = self.labels, self.N
        meta_bits: list[str] = []
        if chapters and self.total_words > 0:
            chapter_key = "chapter" if len(chapters) == 1 else "chapters"
            meta_bits.append(f"{len(chapters)} {label(labels, chapter_key)}")
            count_label = label(labels, 'readability_tokens' if metrics is not None else 'words')
            meta_bits.append(f"{N(self.total_words, 0)} {count_label}")
        if self.options.manuscript_name:
            meta_bits.append(self.options.manuscript_name)
        self.project_meta = " · ".join(meta_bits)
        self.count_hint = (label(labels, "word_count_units").format(tokens=N(metrics.tokens, 0), clean=N(metrics.clean_words, 0))
                      if metrics is not None else "")

    def _document_head(self) -> None:
        workspace_labels_json = self._workspace_labels()
        controls = self.options.controls
        read_only = self.options.read_only
        parts = self.parts
        esc = html.escape
        L = self.L
        edition_position = f'data-edition-position="{esc(self.options.edition_position_key)}" ' if self.options.edition_position_key else ""
        evidence_view = f'data-paragraph-evidence-view="{esc(self.options.paragraph_evidence_view)}" ' if self.options.paragraph_evidence_view else ""
        literary_source = (
            f'data-literary-source="{esc(self.options.literary_source)}" '
            if controls and self.options.live_workspace and not read_only and self.options.literary_source else ""
        )
        from ..excerpt import (
            EXCERPT_FORMATS,
            MARK_SOURCES,
            MAX_CONTEXT_PARAGRAPHS,
            resolve_excerpt_options,
        )
        from ..markers import MARKER_STATES

        excerpt_defaults = attr_json(resolve_excerpt_options(self.options.excerpt or {}).model_dump(mode="json"))
        excerpt_contract = attr_json({
            "marks": list(MARK_SOURCES),
            "formats": list(EXCERPT_FORMATS),
            "marker_states": list(MARKER_STATES),
            "max_context": MAX_CONTEXT_PARAGRAPHS,
        })
        self._project_metadata()
        self.read_only_note = f'<span class="site-read-only-notice" role="note">{L("site_read_only")}</span>' if read_only else ""
        body_class = "lixity-workspace" if controls else "lixity-report"
        if controls and self.has_reading:
            body_class += " has-reading"
        if self.first_workspace:
            body_class += " first-workspace"
        if self.options.live_workspace:
            body_class += " live-workspace"
        parts.extend([
            "<!DOCTYPE html>",
            f'<html lang="{self.html_lang}">',
            "<head>",
            '<meta charset="utf-8"/>',
            f'<link rel="icon" type="image/svg+xml" href="{FAVICON_DATA_URI}"/>',
            '<meta name="viewport" content="width=device-width, initial-scale=1"/>',
            *(('<meta name="lixity-debug" content="true"/>',) if self.options.debug else ()),
            f"<title>{esc(self.options.title)} – {esc(self.options.engine_name)}</title>",
            f"<style>{_bundle((_CSS_FILES if controls else _REPORT_CSS_FILES) + (('speech-player.css',) if self.speech_enabled else ()))}</style>",
            "</head>",
            f'<body id="top" class="{body_class}" data-api="{esc(self.options.api_base)}" data-ui-labels="{workspace_labels_json}" '
            f'data-excerpt-defaults="{excerpt_defaults}" '
            f'data-excerpt-contract="{excerpt_contract}" '
            f'data-metric-guide="{esc(self.guide_base)}" '
            f'data-read-only="{str(read_only).lower()}" '
            f'data-speech-capable="{str(self.speech_enabled).lower()}" '
            f'data-speech-render-capable="{str(self.speech_enabled and self.action_enabled("speech-render")).lower()}" '
            f'data-manuscript-name="{esc(self.options.manuscript_name or self.options.title)}" '
            f'data-has-manuscript="{str(self.has_reading).lower()}" '
            f'data-research-compare-capable="{str(controls and not read_only and self.action_enabled("research-compare")).lower()}" '
            f'data-manuscript-source-sha256="{esc(self.options.manuscript_source_sha256)}" '
            f'data-manuscript-project-token="{esc(self.options.manuscript_pdf_token)}" '
            f'{edition_position}{evidence_view}{literary_source}data-manuscript-links="{self.manuscript_links_mode}" '
            f'data-image-limits="{image_limits_attribute()}" '
            f'data-dossier-pdf-capable="{str(self.can_edit and self.allowed_actions is not None and self.action_enabled("research-dossier-pdf")).lower()}" '
            f'data-dossier-media-capable="{str(controls and self.allowed_actions is not None and self.action_enabled("research-dossier-media")).lower()}" '
            f'data-dossier-image-capable="{str(controls and self.allowed_actions is not None and self.action_enabled("research-dossier-image")).lower()}">',
            f'<a class="skip-link" href="#{"welcome-hero" if self.first_workspace else "chapters"}">{L("skip_main")}</a>',
            *((self.read_only_note,) if read_only and not controls else ()),
            '<div class="page">',
            *(('<div class="workspace-shell"><div class="workspace-shell-header">',
               f'<button type="button" class="ctl ctl-icon workspace-navigation-toggle" id="workspace-navigation-toggle" '
               f'aria-label="{L("navigation_collapse")}" aria-controls="workspace-navigation-content" aria-expanded="true" '
               f'title="{L("navigation_collapse")}">'
               f'{ui_icon("panel-left", size=20)}</button>',
               f'<span class="product-name" role="img" aria-label="{esc(self.options.engine_name)}">'
               f'<img src="{FAVICON_DATA_URI}" width="20" height="20" alt=""/>'
               f'<span aria-hidden="true">{esc(self.options.engine_name)}</span></span></div>') if controls else ()),
        ])

    def _prepare_examples(self) -> None:
        L = self.L
        catalog = json.loads(_bundle(("workshop.json",)))
        locale = self.html_lang if self.html_lang in catalog else "en"
        self.example_url = docs_url("demo/report.html" if locale == "en" else f"demo/{locale}/report.html")
        workshop = catalog[locale]
        workshop_title = html.escape(workshop["echo_link"])
        self.workshop_button = (
            '<button type="button" class="ctl" data-open-workshop aria-haspopup="dialog" '
            f'aria-controls="writing-workshop">{workshop_title}</button>'
        )
        self.workshop_dialog = modal_shell(
            "writing-workshop", "workshop-title", workshop_title,
            '<div class="modal-body" id="workshop-content"></div>',
            close_label=L("modal_close"),
            extra_attrs=f'data-workshop="{attr_json(workshop)}" data-copy="{L("excerpt_copy")}" '
                        f'data-words="{L("research_ground_words")}" data-sentences="{L("evidence_sentence_unit")}" '
                        f'data-copied="{L("excerpt_copied")}" data-failed="{L("excerpt_copy_failed")}"',
        )

    def _navigation(self) -> None:
        controls = self.options.controls
        chapters = self.data.chapters
        paragraphs = self.data.paragraphs
        read_only = self.options.read_only
        parts = self.parts
        labels = self.labels
        L = self.L
        if not controls:
            parts.append(project_header(self.options.title, labels, self.options.language_name, self.options.engine_name, meta=self.project_meta, meta_hint=self.count_hint))

        self.workshop_dialog = ""
        if controls:
            self._prepare_examples()
            parts.append(
                '<nav class="view-navigation" role="tablist" aria-label="' + L("workspace") + '">'
                f'<button type="button" class="view-nav-tab{" active" if self.default_view == "analysis" else ""}" data-view="analysis" role="tab" id="tab-view-analysis" '
                f'data-help="{L("workspace_analysis_help")}" title="{L("workspace_analysis")}" aria-controls="view-pane-analysis" aria-selected="{"true" if self.default_view == "analysis" else "false"}">'
                f"{ui_icon('book-open', size=18)}<span>{L('workspace_analysis')}</span>"
                "</button>"
                f'<button type="button" class="view-nav-tab{" active" if self.default_view == "research" else ""}" data-view="research" role="tab" id="tab-view-research" {"data-requires-live " if read_only and not self.options.research_context_token else ""}'
                f'data-help="{L("workspace_research_help")}" title="{L("workspace_research")}" aria-controls="view-pane-research" aria-selected="{"true" if self.default_view == "research" else "false"}">'
                f"{ui_icon('search', size=18)}<span>{L('workspace_research')}</span>"
                "</button>"
                f'<button type="button" class="view-nav-tab" data-view="project" role="tab" id="tab-view-project" data-requires-write '
                f'data-help="{L("workspace_project_help")}" title="{L("workspace_project")}" aria-controls="view-pane-project" aria-selected="false">'
                f"{ui_icon('folder-open', size=18)}<span>{L('workspace_project')}</span>"
                "</button>"
                "</nav>"
            )
            parts.append('<div id="workspace-navigation-content">')
            parts.append(project_header(self.options.title, labels, self.options.language_name, self.options.engine_name, compact=True, meta=self.project_meta, meta_hint=self.count_hint))
            parts.append(
                '<details class="workspace-actions" id="project-actions" data-requires-write'
                + ("" if self.has_reading or self.first_workspace else " open") + ">"
            )
            parts.append(f'<summary title="{L("project_actions")}" data-help="{L("project_actions_help")}">{L("project_actions")}</summary>')
            parts.append(
                f'<nav class="workspace-bar" id="project-controls" aria-label="{L("controls")}">'
            )
            parts.append('<div class="row">')
            parts.append(
                f'<button type="button" class="ctl{"" if self.has_chapters else " primary"}" id="btn-modal-new-project" '
                f'data-help="{L("new_project_help")}" title="{L("new_project")}">{L("new_project")}</button>'
            )
            parts.append(
                f'<button type="button" class="ctl" id="btn-modal-open-project" '
                f'data-help="{L("open_project_help")}" title="{L("open_project")}">{L("open_project")}</button>'
            )
            if self.allowed_actions is not None and self.action_enabled("site-export"):
                parts.append(
                    '<button type="button" class="ctl" id="btn-site-export"'
                    + ("" if self.options.manuscript_pdf_token else " disabled")
                    + f' data-help="{L("site_export_help")}" title="{L("site_export")}">{L("site_export")}</button>'
                )
            parts.append(self.workshop_button)
            show_guidance_hidden = "" if chapters else " hidden"
            parts.append(
                f'<button type="button" class="ctl" id="welcome-show" aria-controls="welcome-hero" aria-expanded="false"{show_guidance_hidden} '
                f'data-help="{L("welcome_show_help")}" title="{L("welcome_show")}">{L("welcome_show")}</button>'
            )
            parts.append("</div>")
            if self.allowed_actions is not None and "manuscript-pdf" in self.allowed_actions:
                pdf_available = self.has_chapters and bool(paragraphs) and bool(self.options.manuscript_pdf_token)
                parts.append(
                    manuscript_pdf_controls(
                        labels,
                        api_base=self.options.api_base,
                        project_token=self.options.manuscript_pdf_token,
                        available=pdf_available,
                    )
                )
                if ("submission" in self.allowed_actions and self.options.manuscript_source_sha256
                        and pdf_available and not read_only):
                    parts.append(submission_controls(labels, api_base=self.options.api_base))
            parts.append("</nav></details>")
            support_inline = support_lixity_link(labels, compact_mobile=True) if self.can_edit and not self.first_workspace else ""
            parts.append(
                '<p class="workspace-product-details">'
                + self.read_only_note
                + product_details(labels)
                + support_inline
                + '</p>'
            )
            parts.append("</div></div>")

    def _context(self) -> None:
        paragraphs = self.data.paragraphs
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
        if self.data.content.status:
            parts.append(status_strip(labels, self.data.content.status))
        parts.append("<!--dashboard-freshness-->")
        if self.options.live_workspace and paragraphs:
            parts.append(
                f'<noscript><p>{L("workspace_javascript")} '
                '<a href="https://github.com/mfahsold/lixity/blob/main/docs/USAGE.md#lixity-dashboard">'
                f'{L("workspace_offline_report")}</a></p></noscript>'
            )
        parts.append(render_analysis_identity(self.data.content.identity, labels))

        if self.data.content.document_context:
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
                val = self.data.content.document_context.get(field_name)
                if val is not None:
                    if isinstance(val, bool):
                        val_str = L("ctx_yes") if val else L("ctx_no")
                    else:
                        val_str = str(val)
                    parts.append(f'<tr><th scope="row">{L(label_key)}</th><td>{esc(val_str)}</td></tr>')
            parts.append("</tbody></table></div></section>")

    def _welcome_recent(self) -> None:
        L = self.L
        self.parts.append(
            '<section id="welcome-project-recent" class="recent-projects-panel" data-recent-projects hidden '
            'aria-labelledby="welcome-project-recent-heading">'
            '<div class="recent-projects-header">'
            f'<h3 id="welcome-project-recent-heading" class="recent-projects-heading">{L("recent_projects_heading")}</h3>'
            f'<button type="button" class="ctl ctl-sm" data-clear-recent-projects>{L("clear_recent_projects")}</button>'
            '</div>'
            f'<p class="ctl-note">{L("recent_projects_help")}</p>'
            '<ul id="welcome-project-recent-list" class="recent-projects-list" data-recent-project-list></ul>'
            '<p class="ctl-status" data-recent-project-status role="status" hidden></p>'
            '</section>'
        )

    def _welcome_actions(self) -> None:
        parts, L = self.parts, self.L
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
        if self.first_workspace:
            parts.append(
                '<li class="welcome-option">'
                f'{self.workshop_button}'
                f'<p class="ctl-note">{L("welcome_practice_help")}</p></li>'
            )
        parts.append('    </ul>')

    def _welcome(self) -> None:
        controls = self.options.controls
        chapters = self.data.chapters
        parts = self.parts
        labels = self.labels
        L = self.L
        if controls or not chapters:
            parts.append(
                '<section class="welcome-hero" id="welcome-hero"'
                + (" hidden" if self.has_reading else "")
                + ' data-requires-write tabindex="-1" aria-labelledby="welcome-title">'
            )
            if controls and self.has_reading:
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
                self._welcome_recent()
                self._welcome_actions()
                if self.first_workspace:
                    parts.append(
                        f'<h3>{L("welcome_task_heading")}</h3>'
                        '<div class="row" data-welcome-tasks>'
                        f'<button type="button" class="ctl" data-example-task="compare">{L("welcome_task_compare")}</button>'
                        f'<button type="button" class="ctl" data-example-task="source">{L("welcome_task_source")}</button>'
                        '<p class="ctl-status project-form-status" role="status" hidden></p></div>'
                    )
                parts.append(
                    '    <p class="welcome-example"><a href='
                    f'"{self.example_url}" target="_blank" rel="noopener noreferrer">'
                    f"{L('welcome_example')}</a>"
                    + (support_lixity_link(labels) if self.first_workspace else "")
                    + "</p>"
                )
            parts.append(
                f'    <details class="welcome-more"><summary>{L("welcome_quickstart")}</summary>'
            )
            if controls:
                parts.append(
                    '    <ol class="welcome-steps">'
                    f'<li>{L("welcome_step_start")}</li>'
                    f'<li>{L("welcome_step_confirm")}</li>'
                    f'<li>{L("welcome_step_review")}</li>'
                    '</ol>'
                )
            parts.append(
                f'<p class="ctl-note">{L("welcome_research_desc")}</p></details>'
            )
            parts.append("  </div>")
            parts.append("</section>")

    def _project_panes(self) -> None:
        read_only = self.options.read_only
        parts = self.parts
        labels = self.labels
        # Project actions and optional guidance stay available in every view.
        parts.append(
            f'<div class="view-pane{" active" if self.default_view == "research" else ""}" id="view-pane-research" data-view-pane="research" role="tabpanel" aria-labelledby="tab-view-research">'
        )
        parts.append(render_research_panel(labels, research_context_token=self.options.research_context_token, read_only=read_only))
        parts.append("</div>")
        parts.append(
            '<div class="view-pane" id="view-pane-project" data-view-pane="project" data-requires-write role="tabpanel" aria-labelledby="tab-view-project">'
        )
        parts.append(panel_start("controls", labels, "workspace_project", extra_class="controls"))
        results_available = self.adapter_export or bool(self.result_actions)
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
        if self.show_project_overview:
            parts.append(project_overview(labels, research_navigation=bool(
                self.options.research_context_token and self.options.research_context_token == self.options.site_publication_context_token)))
        self._project_settings()
        self._project_actions()

    def _project_settings(self) -> None:
        fingerprint = self.data.fingerprint
        read_only = self.options.read_only
        language_key = self.options.language_key
        parts = self.parts
        labels = self.labels
        L = self.L
        # Hosts that advertise `load` get their upload control here. The native
        # app imports through the single project dialog instead, so this view
        # does not duplicate that flow.
        if self.action_enabled("load"):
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
                self.options.title,
                self.current_language,
                self.language_options,
                replace(
                    fingerprint.thresholds if fingerprint is not None else FingerprintThresholds(),
                    flag_min_severity=self.flag_min_severity,
                ),
                project_author=self.options.project_author,
                identity_check=self.options.identity_check,
                author_setting_enabled=self.can_edit and self.options.author_setting_enabled,
                publication=self.options.publication,
                publication_error=self.options.publication_error,
                project_token=self.options.project_token,
                register_settings=self.options.register_settings,
                site_publications=self.options.site_publications,
                collaboration=self.options.collaboration,
                site_publication_context_token=self.options.site_publication_context_token,
                location_names=self.options.location_names,
                dossier_drafts=self.options.dossier_drafts,
                excerpt_settings=self.options.excerpt,
                corpus_config=self.options.corpus_config,
                frequent_names=self.options.frequent_names,
                metrics=self.data.metrics,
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

    def _project_actions(self) -> None:
        language_key = self.options.language_key
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
        # Standalone workspaces do not advertise the adapter actions.
        if self.adapter_export or self.result_actions:
            # The heading belongs to the results group. Keeping both in one
            # element preserves the separator rule between adjacent groups.
            parts.append('<div class="ctl-group" id="project-results">')
            parts.append(f'<h3 class="section-heading">{L("settings_results")}</h3>')
            if self.adapter_export or len(self.result_actions) > 1:
                action_heading = L("export") if self.adapter_export else L("run_analysis")
                if self.adapter_export and self.result_actions:
                    action_heading += f" · {L('run_analysis')}"
                parts.append(f'<span class="ctl-label">{action_heading}</span>')
            parts.append('<div class="row">')
            if self.adapter_export:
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
            if "analyze" in self.result_actions:
                parts.append(
                    f'<button class="ctl" data-action="analyze">{help_term(labels, "rebuild", L("run_analysis"))}</button>'
                )
            parts.extend(
                f'<button class="ctl" data-action="{action}">{help_term(labels, action, L(action))}</button>'
                for action in self.result_actions
                if action != "analyze"
            )
            parts.append("</div></div>")

        parts.append(status_banner("ctl-status", L("server_hint"), tag="div"))
        # Generated files belong to the Results step, directly under the actions.
        if self.data.content.artifacts and not self.show_project_overview:
            parts.append(artifacts_panel(self.data.content.artifacts, labels, language_key, title_key="generated_files"))
        parts.append("</section>")

        if self.allowed_actions is not None and "nda-draft" in self.allowed_actions:
            parts.append(render_nda_draft(labels, self.options.api_base.rstrip("/") + "/nda-draft", self.options.nda_project_name))

        parts.append("</div>")
        parts.append(render_project_modals(
            labels, language_key, self.language_options, current_language=self.current_language,
            project_create_base=self.options.project_create_base,
        ))

        # --- PANE 3: MANUSCRIPT & ANALYSIS ---
        parts.append(
            f'<div class="view-pane{" active" if self.default_view == "analysis" else ""}" id="view-pane-analysis" data-view-pane="analysis" role="tabpanel" aria-labelledby="tab-view-analysis">'
        )

    def _reader_controls(self) -> None:
        controls = self.options.controls
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
        self.reader_controls = ""
        if controls and self.has_reading:
            self.reader_controls = (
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
                f"{L('reader_hint') if self.options.manuscript_pdf_token else L('reader_unavailable')}</p></div>"
            ) if self.reader_enabled else ""
            parts.append(
                '<section id="workspace-reader" '
                f'data-project-token="{esc(self.options.manuscript_pdf_token)}">'
                '<div class="workspace-reader-layout" id="workspace-reader-layout">'
                '<div id="workspace-context-panel" class="workspace-context-panel" hidden>'
                '<div class="context-tool-tabs" role="group">'
                f'<button type="button" class="ctl" data-context-tool="analysis" aria-pressed="false" data-help="{L("reading_help_evidence_style")}">{L("reading_passage_context")}</button>'
                f'<button type="button" class="ctl" data-context-tool="dossier" aria-pressed="false" data-help="{L("reader_hint")}" {"" if self.reader_enabled else "hidden"}>{L("reader_title")}</button></div>'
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

    def _empty_analysis(self) -> None:
        parts = self.parts
        labels = self.labels
        L = self.L
        if not self.has_reading and not self.first_workspace:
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
        if self.rehearsal_token and not self.has_chapters:
            parts.append(render_rehearsal((), labels, project_token=self.rehearsal_token))
        if not self.has_reading:
            parts.append("<div hidden>")

    def _motifs_panel(self) -> str:
        config = self.options.corpus_config
        editable = self.can_edit and self.options.author_setting_enabled and self.options.project_token
        return render_motifs_panel(
            self.data.content.motifs, self.labels,
            has_hidden_words=bool(editable and config and config.frequent_word_exclusions.get(config.language)),
            custom_search=self.options.controls and self.allowed_actions is not None and self.action_enabled("motif-search"),
        )

    def _analysis_sections(self) -> None:
        controls = self.options.controls
        chapters = self.data.chapters
        paragraphs = self.data.paragraphs
        metrics = self.data.metrics
        fingerprint = self.data.fingerprint
        language_key = self.options.language_key
        labels = self.labels
        L = self.L
        self.metric_control = ""
        self.layer_navigation = (
            f'<div class="reader-outlier-navigation" role="group" aria-label="{L("legend_paragraph_comparison")}">'
            f'<button class="ctl" type="button" id="layer-prev" disabled '
            f'aria-label="{L("layer_previous")}" title="{L("layer_previous")}">↑</button>'
            '<output id="layer-position" aria-live="polite" aria-atomic="true"></output>'
            f'<button class="ctl" type="button" id="layer-next" disabled '
            f'aria-label="{L("layer_next")}" title="{L("layer_next")}">↓</button></div>'
        )
        self.scenes_panel = render_scenes_panel(self.data.content.scenes, labels, language_key,
                                          rehearsal_token=self.rehearsal_token if self.has_chapters else "")
        self.motifs_panel = self._motifs_panel()
        # Use one navigation in the measured reader header when available, with
        # the same registry-backed anchors in static reports without reader controls.
        available = {"flags"} if self.has_chapters else set()
        self.has_pacing = bool(self.data.content.pacing and self.data.content.pacing.get("chapter_list"))
        if self.has_pacing:
            available.add("pacing")
        elif metrics is not None:
            available.add("dist")
        if self.data.content.dialogue:
            available.add("dialogue")
        if self.data.content.characters and (self.data.content.characters.get("figures") or self.data.content.characters.get("error")):
            available.add("characters")
        if self.scenes_panel:
            available.add("scenes")
        if self.motifs_panel:
            available.add("motifs")
        if self.data.content.showing and self.data.content.showing.get("chapter_list"):
            available.add("showing")
        if self.has_house_style or (fingerprint is not None and metrics is not None and metrics.chapters):
            available.add("style")
        if chapters:
            available.add("matrix")
        self.active_sections = [entry for entry in ANALYSIS_SECTIONS if entry[0] in available]
        self.workflow_sections = analysis_workflow_sections(
            self.active_sections,
            has_markers=self.data.content.markers is not None,
            has_register_targets=fingerprint is not None and bool(fingerprint.register_targets) and metrics is not None,
        ) if self.has_chapters and controls else ()
        if paragraphs:
            self.metric_control = reading_metric_control(
                labels, language_key, self.data.paragraph_layers, available=self.data.paragraph_available_layers,
                include_evidence=self.has_paragraph_evidence, report=not controls,
            )
        self.overview_navigation = section_nav(self.active_sections, labels)
        outline_sections = ([("analysis-review", "review_title")] if self.has_chapters else []) + self.active_sections
        self.analysis_outline = analysis_outline_nav(outline_sections, labels)

    def _legend(self) -> None:
        controls = self.options.controls
        paragraphs = self.data.paragraphs
        esc = html.escape
        labels = self.labels
        L = self.L
        self.reader_analysis_controls = self.has_reading and controls and bool(paragraphs)
        self.layer_language_note = (
            f'<p class="ctl-note" id="layer-language-unavailable" role="status" hidden>{L("layer_language_unavailable")}</p>'
        )
        self.layer_evidence_status = '<p class="ctl-note" id="analysis-evidence-status" role="status" aria-live="polite"></p>'
        legend_parts: list[str] = []
        legend_parts.append(
            f'<div class="layer-legend" id="layer-legend" hidden="hidden" '
            f'data-cutoff="{PARAGRAPH_LAYER_Z_CUTOFF}" '
            f'data-profiled="{len(paragraphs)}" '
            f'data-outliers="{esc(label(labels, "layer_outliers"), quote=True)}" '
            f'data-outliers-one="{esc(label(labels, "layer_outliers_one"), quote=True)}">'
        )
        if not self.reader_analysis_controls:
            legend_parts.append(self.layer_language_note)
        legend_parts.append(f'<p class="ctl-note" id="layer-comparison-unavailable" hidden>{L("layer_comparison_inline_only")}</p>')
        legend_parts.append('<div class="layer-legend-group" id="layer-evidence-legend">'
                     f'<strong class="analysis-evidence-swatch">{L("legend_counted_text")}</strong>'
                     '<p class="ctl-note" id="analysis-evidence-instruction"></p>'
                     + ("" if self.reader_analysis_controls else self.layer_evidence_status) + '</div>')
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
        if not (self.has_reading and controls and paragraphs):
            legend_parts.append(self.layer_navigation)
        legend_parts.append('</div>')
        layer_reference = (
            metric_reference_link(labels, "measurements", element_id="layer-metric-reference") if not controls else ""
        )
        legend_parts.append(
            f'<details class="layer-comparison-note"><summary>{L("analysis_marks_help")}</summary>'
            '<p id="layer-comparison-hint"></p><p id="layer-evidence-hint"></p>'
            f'<p class="ctl-note">{L("layer_comparison_help")}</p>'
            + (f'<p class="ctl-note">{layer_reference}</p>' if layer_reference else '')
            + '</details>'
        )
        legend_parts.append("</div>")

        self.layer_legend = "".join(legend_parts)

    def _reader_navigation(self) -> None:
        controls = self.options.controls
        chapters = self.data.chapters
        paragraphs = self.data.paragraphs
        reader_document = self.data.content.reader_document
        parts = self.parts
        labels = self.labels
        L = self.L
        if self.has_reading and controls:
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
            trend = reader_trend_control(
                labels, tense=self.options.tense_available,
                starts=labels.get("help_first_start") != labels.get("evidence_reason_disabled"),
            ) if self.data.reader_trends else ""
            analysis_controls = (
                '<div class="reader-analysis-controls" id="reader-analysis-settings" role="group" '
                f'aria-label="{L("reading_analysis")}">'
                f'{self.metric_control}{trend}'
                f'<button type="button" class="ctl" id="reader-counted-results" hidden '
                f'data-help="{L("reader_evidence_results_help")}" aria-controls="craft-jump-bar"></button>'
                '<p class="ctl-note" id="reader-counted-empty" role="status" hidden></p>'
                f'<button type="button" class="ctl" id="reader-inspect-current">{L("reading_explore_passage")}</button>'
                f'{self.layer_navigation}'
                '<details class="reader-settings reader-analysis-options" id="reader-analysis-options" name="reader-settings">'
                f'<summary class="ctl">{L("reading_analysis_options")}</summary>'
                f'<div class="reader-settings-body">{analysis_switches}{self.layer_legend}</div></details></div>'
            ) if self.reader_analysis_controls else ""
            parts.append(reading_controls(chapters, labels, reader_document, companion_controls=self.reader_controls,
                                          analysis_controls=analysis_controls, overview_navigation=self.overview_navigation))
        else:
            parts.append(self.overview_navigation)

    def _outline(self) -> None:
        controls = self.options.controls
        chapters = self.data.chapters
        paragraphs = self.data.paragraphs
        metrics = self.data.metrics
        fingerprint = self.data.fingerprint
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
        N = self.N
        parts.append('<div class="analysis-outline-folder">')
        parts.append('<div class="analysis-outline-layout">')
        parts.append('<div class="analysis-outline-document" id="analysis-outline-document"'
                     + (' data-guided-analysis="1"' if controls else '') + '>')

        self.flagged = (
            flagged_paragraphs(list(paragraphs), min_severity=self.flag_min_severity)
            if paragraphs
            else []
        )
        if self.has_chapters:
            if controls:
                parts.append(
                    f'<section class="panel analysis-review-chooser" id="analysis-review" aria-label="{L("workflow_sections")}">'
                    '<div id="analysis-review-body">'
                    + render_analysis_workflows(self.workflow_sections, labels)
                    + '<div class="review-routes" id="analysis-next-passage">'
                )
            else:
                manuscript_intro = esc(
                    label(labels, "review_manuscript_intro").format(
                        chapters=len(chapters), words=N(self.total_words, 0), flagged=len(self.flagged),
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
            self._review_flags()
            compare_target = (
                "heatmap"
                if self.has_house_style and metrics is not None and metrics.chapters
                else "chapters"
            )
            compare_hint = (
                "review_compare_hint" if compare_target == "heatmap" else "review_compare_limited"
            )
            review_routes: list[tuple[str, str, str, str]] = [
                ("review_compare", compare_hint, "review_compare_action", compare_target),
            ]
            if metrics is not None or self.has_pacing:
                review_routes.append(
                    ("review_rhythm", "review_rhythm_hint", "review_rhythm_action",
                     "pacing" if self.has_pacing else "dist")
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
            active_ids = {sec_id for sec_id, _ in self.active_sections}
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

    def _review_flags(self) -> None:
        paragraphs = self.data.paragraphs
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
        if paragraphs:
            candidates = self.flagged
            first = (
                min(candidates, key=lambda paragraph: paragraph.start_line)
                if candidates
                else paragraphs[0]
            )
            first_index = next(i for i, paragraph in enumerate(paragraphs) if paragraph is first)
            if candidates:
                reason_text = esc(
                    label(labels, "review_passage_candidate").format(
                        chapter=first.chapter_num,
                        line=first.start_line,
                        severity=first.severity,
                        words=first.words,
                        reason=tense_summary(first, labels),
                    )
                )
            else:
                reason_text = L("review_passage_unflagged" if self.options.tense_available else "no_tense")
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

    def _toolbar(self) -> None:
        controls = self.options.controls
        paragraphs = self.data.paragraphs
        parts = self.parts
        labels = self.labels
        L = self.L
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
        if controls and self.options.research_context_token:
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
        if not (self.has_reading and controls):
            parts.append(checkbox_field('<input type="checkbox" id="filter-flags"/>', L("filter_flags"),
                                        extra_class="js-analysis-control"))
            if paragraphs:
                parts.append(self.metric_control)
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
            f"{L('flag_min_severity')} {self.flag_min_severity}</span>"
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

        if self.reader_analysis_controls:
            parts.append(self.layer_language_note + self.layer_evidence_status)
        else:
            parts.append(self.layer_legend)

        if not self.options.tense_available:
            parts.append(f'<p class="hint">{L("no_tense")}</p>')

    def _chapters(self) -> None:
        chapters = self.data.chapters
        paragraphs = self.data.paragraphs
        reader_document = self.data.content.reader_document
        parts = self.parts
        # --- Chapter map ------------------------------------------------------
        self.by_chapter: dict[int, list[tuple[int, ParagraphProfile]]] = {}
        paragraph_content: dict[str, list[Any]] = {}
        for idx, p in enumerate(paragraphs):
            self.by_chapter.setdefault(p.chapter_num, []).append((idx, p))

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
            chapter_paras = self.by_chapter.get(chapter.num, [])
            chapter_flagged = sum(p.severity >= self.flag_min_severity for _, p in chapter_paras)
            self._chapter_header(chapter, chapter_flagged)

            if chapter_paras:
                strip_start = len(parts)
                self._chapter_strip(chapter_paras)
                if chapter is implicit:
                    implicit_strip = "".join(parts[strip_start:])

                chapter_markup[chapter.start_line] = "".join(parts[chapter_start:])
                self._paragraphs(chapter_paras, display_text, paragraph_content, profile_markup)
            parts.append("</section>")
        if reader_document is not None:
            parts[main_start:] = ['<main id="chapters" role="main" tabindex="-1">']
            self._reader_sections(
                reader_document, chapter_markup, profile_markup, implicit, implicit_strip, first_heading,
            )
        parts.append("</main>")
        content_json = _script_json(paragraph_content)
        parts.append(f'<script type="application/json" id="paragraph-content">{content_json}</script>')
        if self.reader_analysis_controls and self.data.reader_trends:
            rows = self.data.reader_trends
            keys = list(rows[0])
            payload = {"keys": keys, "rows": [[row[key] for key in keys] for row in rows]}
            parts.append(f'<script type="application/json" id="reader-trend-data">{_script_json(payload)}</script>')
        parts.append('<div id="manuscript-analysis-panels">')

    def _chapter_brief_button(self, number: int) -> str:
        if not (self.can_edit and self.options.manuscript_pdf_token and self.options.manuscript_source_sha256):
            return ""
        return (f'<button type="button" class="ctl ctl-sm" data-chapter-brief="{number}" aria-haspopup="dialog">'
                f'{html.escape(self.L("brief_title"))}</button>')

    def _chapter_header(self, chapter: ChapterProfile, chapter_flagged: int) -> None:
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
        N = self.N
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
        parts.append(self._chapter_brief_button(chapter.num))
        parts.append("</div>")

    def _reader_sections(
        self, reader_document: Sequence[ReaderBlock], chapter_markup: dict[int, str],
        profile_markup: dict[int, str], implicit: ChapterProfile | None,
        implicit_strip: str, first_heading: int | None,
    ) -> None:
        parts = self.parts
        esc = html.escape
        L = self.L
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
                                 '<span id="reader-preface"></span>' + self._chapter_brief_button(implicit.num) + implicit_strip)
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

    def _chapter_strip(self, chapter_paras: list[tuple[int, ParagraphProfile]]) -> None:
        parts = self.parts
        esc = html.escape
        labels = self.labels
        N = self.N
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
            sev = f" sev-{p.severity}" if p.severity >= self.flag_min_severity else ""
            width = max(1.0, p.words / self.scale * 100.0)
            dom_label = tense_label(labels, p.dominant)
            sev_label = label(labels, f"severity_{p.severity}")
            tooltip = (
                f"{line_label(labels, p)} · {label(labels, 'cmd_layer_tense_hint')} · {dom_label} · "
                f"{label(labels, 'present')} {p.present_hits} / "
                f"{label(labels, 'past')} {p.past_hits} · {sev_label}"
                if self.options.tense_available else f"{line_label(labels, p)} · {label(labels, 'no_tense')}"
            )
            layer_payload: dict[str, list[Any]] = {}
            for key in PARAGRAPH_COMPARISON_LAYERS:
                info = self.data.paragraph_layers.get(key, {}).get(idx)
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

    def _paragraphs(self, chapter_paras: list[tuple[int, ParagraphProfile]], display_text: dict[int, str], paragraph_content: dict[str, list[Any]], profile_markup: dict[int, str]) -> None:
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
        N = self.N
        P = self.P
        for idx, p in chapter_paras:
            paragraph_start = len(parts)
            dom_label = tense_label(labels, p.dominant)
            sev_label = label(labels, f"severity_{p.severity}")
            flag_attrs = ""
            flag_cls = ""
            if p.severity >= self.flag_min_severity:
                flag_attrs = (
                    f' data-severity="{p.severity}"'
                    f' data-pre="{p.present_hits}"'
                    f' data-pas="{p.past_hits}"'
                    f' data-tense-trigger="{p.tense_trigger}"'
                    f' data-tense-summary="{esc(tense_summary(p, labels))}"'
                )
                flag_cls = f" flagged sev-{p.severity}"
            elif p.tense_analysis is not None or (
                self.options.tense_available and self.has_paragraph_evidence and (p.present_hits or p.past_hits)
            ):
                flag_attrs = f' data-pre="{p.present_hits}" data-pas="{p.past_hits}"'
            parts.append(
                f'<div class="ptext{flag_cls}" id="p-{idx}" data-start="{p.start_line}" '
                f'data-end="{p.end_line}" data-paragraph-sha256="{paragraph_identity(p)["paragraph_sha256"]}" '
                f'data-markers="{int(self.can_edit)}"{flag_attrs}>'
            )
            anchor = (f"{line_label(labels, p)} · {label(labels, self.tense_method)} · {dom_label} · {sev_label}"
                      if self.options.tense_available else f"{line_label(labels, p)} · {label(labels, 'no_tense')}")
            if p.severity < self.flag_min_severity and p.tense_priority != "counts":
                anchor += " · " + label(labels, "reading_tense_priority_" + p.tense_priority)
            stats = " · ".join((
                f"{label(labels, 'present')} {p.present_hits if self.options.tense_available else '–'}",
                f"{label(labels, 'past')} {p.past_hits if self.options.tense_available else '–'}",
                *(
                    f"{label(labels, title)} {value if self.measured(key) else '–'}"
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
            batch = self.options.paragraph_evidence_batches.get(idx)
            if batch is not None:
                metadata = dict(self.options.paragraph_evidence_metadata[idx])
                metadata.pop("review_context", None)
                paragraph_content[f"p-{idx}"].extend((None, {"batch": batch, **metadata}))
            elif self.data.paragraph_evidence is not None and idx in self.data.paragraph_evidence:
                paragraph_content[f"p-{idx}"].append(self.data.paragraph_evidence[idx])
            if not self.options.live_workspace:
                # The fallback preserves the full offline report without JavaScript.
                # JavaScript removes the inert fallback before lazy rendering.
                parts.append(
                    f'<noscript><div class="ptext-inner"><p>{esc(display_text.get(idx, p.text))}</p><details class="paragraph-values">'
                    f"<summary>{L('paragraph_values')}</summary>"
                    f'<div class="anchor">{esc(anchor)}</div><div class="stats">{esc(stats)}</div></details>'
                )
                if self.can_edit:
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

    def _measurements(self) -> None:
        chapters = self.data.chapters
        paragraphs = self.data.paragraphs
        metrics = self.data.metrics
        fingerprint = self.data.fingerprint
        labels = self.labels
        L = self.L
        N = self.N
        # --- Key metrics (grouped for scanability) ----------------------------
        matrix_jump = "#matrix" if chapters else None
        has_style_panel = fingerprint is not None and metrics is not None and bool(metrics.chapters)
        style_jump = "#style" if has_style_panel else None
        heatmap_jump = "#heatmap" if has_style_panel and self.has_house_style else style_jump
        matrix_label = L("chapter_table")
        scope_tiles = [
            kpi(N(self.total_words, 0), help_term(labels, "corpus_words" if metrics is not None else "words", L("words_prose")), jump=matrix_jump, destination=matrix_label),
            kpi(N(len(chapters), 0), L("chapter"), jump=matrix_jump, destination=matrix_label),
            kpi(N(len(paragraphs), 0), L("paragraphs"), jump=matrix_jump, destination=matrix_label),
        ]
        style_details: list[str] = []
        if metrics is not None:
            scope_tiles.append(kpi(N(metrics.total_sentences, 0), L("sentences"), jump=matrix_jump, destination=matrix_label))
        scope_tiles.append(
            kpi(
                N(self.total_flagged, 0),
                help_term(labels, "flagged", L("panel_flags")),
                jump="#flags" if self.has_chapters else None,
                flags=True, destination=L("workflow_review"),
            )
        )
        rhythm_tiles = self._rhythm_tiles()
        language_tiles = self._language_tiles(heatmap_jump == "#heatmap")
        lexis_tiles = self._lexis_tiles(heatmap_jump == "#heatmap")
        self._style_tiles(style_details, heatmap_jump)
        self._render_tiles(scope_tiles, rhythm_tiles, language_tiles, lexis_tiles, style_details)

    def _sentence_help(self, key: str, title: str) -> str:
        """Use measured counts only on manuscript tiles, never on chapter labels."""
        metrics = self.data.metrics
        labels = self.labels
        parts: list[str] = []
        if metrics and metrics.total_sentences:
            count = None
            if key == "staccato":
                bounds = metrics.sentence_dist._word_bounds
                if bounds:
                    parts.append(label(labels, "short_limit_help").format(limit=bounds[0]))
                count = metrics.sentence_dist.short_count
            elif metrics._starter_hits is not None and labels.get("help_first_start") != labels.get("evidence_reason_disabled"):
                count = metrics._starter_hits[0]
            if count is not None:
                parts.append(label(labels, "sentence_count_help").format(
                    count=self.N(count, 0), total=self.N(metrics.total_sentences, 0),
                ))
        help_key = "help_" + key
        parts.append(label(labels, help_key))
        return help_term({help_key: " ".join(parts)}, key, title)

    def _rhythm_tiles(self) -> list[str]:
        metrics = self.data.metrics
        if metrics is None:
            return []
        L, N, P = self.L, self.N, self.P
        labels = self.labels
        rhythm_tiles: list[str] = []
        has_tokens = bool(metrics.tokens)
        rhythm_tiles.append(
            kpi(
                N(metrics.asl, 2) if has_tokens else "–",
                help_term(labels, "asl", L("measurement_words_per_sentence")),
                jump=("#pacing" if self.has_pacing else "#dist") if has_tokens else None,
                destination=L("analysis_nav_pacing" if self.has_pacing else "sentence_dist"),
            )
        )
        rhythm_tiles.append(
            kpi(
                P(metrics.staccato_pct) if has_tokens else "–",
                self._sentence_help("staccato", L("measurement_short_sentences")),
                bar=metrics.staccato_pct if has_tokens else None,
                jump="#dist" if has_tokens else None, destination=L("sentence_dist"),
            )
        )
        scenes_data = self.data.content.scenes
        if isinstance(scenes_data, Mapping) and scenes_data.get("items") and self.scenes_panel:
            questions = scenes_data.get("arc_questions") or ()
            plateaus = scenes_data.get("pacing_plateaus") or ()
            tsum = scenes_data.get("transition_summary")
            add_runs = tsum.get("additive_runs", ()) if isinstance(tsum, Mapping) else ()
            cue_total = len(questions) or (len(plateaus) + len(add_runs))
            tile_val = N(cue_total, 0) if cue_total else N(len(scenes_data["items"]), 0)
            rhythm_tiles.append(
                kpi(
                    tile_val,
                    help_term(labels, "scene_arc", L("overview_craft_impulse")),
                    jump="#scenes",
                    destination=L("panel_scenes"),
                )
            )
        return rhythm_tiles

    def _quotation_scope(self, metrics: CorpusMetrics) -> str:
        L, P = self.L, self.P
        scope = f' · {L("quote_full")} {self.N(metrics.dialog_words, 0)} / {self.N(metrics.tokens, 0)}'
        rows = self.data.reader_trends or []
        words = sum(row["words"] for row in rows)
        marked = sum(row["dialogue"] for row in rows)
        if words and (words, marked) != (metrics.tokens, metrics.dialog_words):
            scope += (f' · {L("quote_chapters")} {P(100 * marked / words)}'
                      f' · {self.N(marked, 0)} / {self.N(words, 0)}')
        return scope

    def _language_tiles(self, has_comparison: bool) -> list[str]:
        metrics = self.data.metrics
        paragraphs = self.data.paragraphs
        labels = self.labels
        L, P = self.L, self.P
        language_tiles: list[str] = []
        if metrics is not None:
            has_tokens = bool(metrics.tokens)
            has_dialogue_share = has_tokens and bool(metrics.clean_words)
            dialogue = has_dialogue_share and bool(self.data.content.dialogue)
            scope = self._quotation_scope(metrics) if has_dialogue_share else ""
            language_tiles.append(
                kpi(
                    P(metrics.dialog_ratio) if has_dialogue_share else "–",
                    help_term(labels, "dialogue", L("analysis_dialogue_share")) + scope,
                    bar=metrics.dialog_ratio if has_dialogue_share else None,
                    jump="#dialogue" if dialogue else None, destination=L("panel_dialogue"),
                    reference=metric_reference_link(labels, "measure-dialogue") if has_dialogue_share and not dialogue else "",
                )
            )
            language_tiles.append(
                kpi(
                    P(metrics.first_person_start_rate) if has_tokens else "–",
                    self._sentence_help("first_start", L("feat_ich_start")),
                    bar=metrics.first_person_start_rate if has_tokens else None,
                    jump="#feat-first_person_start_rate" if has_tokens and has_comparison else None,
                    destination=L("style_fingerprint"),
                    reference=metric_reference_link(labels, "measure-first_start")
                    if has_tokens and not has_comparison else "",
                )
            )
        function_jump = "#matrix" if paragraphs and self.data.chapters else None
        if has_comparison:
            function_jump = "#feat-function_word_pct"
        language_tiles.append(
            kpi(
                P(self.function_pct) if self.function_pct is not None else "–",
                help_term(labels, "function_words", L("function_words")),
                bar=self.function_pct,
                jump=function_jump if self.function_pct is not None else None,
                destination=L("style_fingerprint" if has_comparison else "chapter_table"),
            )
        )
        return language_tiles

    def _lexis_tiles(self, has_comparison: bool) -> list[str]:
        metrics = self.data.metrics
        if metrics is None:
            return []
        labels = self.labels
        N = self.N
        lexis_tiles: list[str] = []
        has_tokens = bool(metrics.tokens)
        for key, name, lexical_value, precision in (
            ("mtld", "MTLD", getattr(metrics, "mtld", None), 1),
            ("guiraud", "Guiraud R", metrics.guiraud_r, 2),
            ("ttr", "TTR", metrics.ttr, 4),
            ("yules", "Yule&#8217;s K", metrics.yules_k, 1),
            ("hd_d", "HD-D", getattr(metrics, "hd_d", None), 3),
            ("mattr", "MATTR", getattr(metrics, "mattr", None), 3),
            ("maas", "Maas a²", getattr(metrics, "maas_a2", None), 3),
        ):
            available = lexical_value is not None and has_tokens
            field = {"guiraud": "guiraud_r", "hd_d": "hd_d"}.get(key)
            fingerprint = self.data.fingerprint
            comparable = bool(available and has_comparison and field and fingerprint and
                              int(fingerprint.baseline.get(field, {}).get("n", 0)) >= fingerprint.thresholds.min_chapters)
            lexis_tiles.append(kpi(
                N(lexical_value, precision) if lexical_value is not None and available else "–",
                help_term(labels, key, name),
                jump="#bands" if comparable else None, destination=self.L("style_passport"),
                extra_attrs=f'data-band="{field}"' if comparable else "",
                reference=metric_reference_link(labels, "measure-" + key) if available and not comparable else "",
            ))
        return lexis_tiles

    def _render_tiles(
        self, scope_tiles: list[str], rhythm_tiles: list[str], language_tiles: list[str],
        lexis_tiles: list[str], style_details: list[str],
    ) -> None:
        controls = self.options.controls
        metrics = self.data.metrics
        language_key = self.options.language_key
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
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
            if self.has_chapters and metrics.tokens < MIN_TOKENS_LD:
                support = esc(label(labels, "measurement_vocabulary_sample").format(min_tokens=MIN_TOKENS_LD))
                parts.append(f'<p class="ctl-note">{support}</p>')
            parts.append(kpi_row(lexis_tiles, row_id="kpi-lexis-secondary"))
            parts.append("</details>")
        if style_details:
            parts.append(details_start(L("measurement_style_details"), extra_class="kpi-drawer"))
            parts.append(kpi_row(style_details))
            parts.append("</details>")
        parts.append("</section></section>" if controls else "</section></details>")

    def _style_tiles(self, style_details: list[str], heatmap_jump: str | None) -> None:
        chapters = self.data.chapters
        fingerprint = self.data.fingerprint
        esc = html.escape
        labels = self.labels
        L = self.L
        N = self.N
        P = self.P
        if fingerprint is not None:
            drifters = fingerprint.top_deviants(1)
            if drifters:
                num, mean_abs = drifters[0]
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
                        jump=f"#heatmap-ch-{num}" if heatmap_jump == "#heatmap" and num in fingerprint.z_scores else None,
                        destination=L("style_fingerprint"),
                    )
                )
            style_details.append(
                kpi(
                    P(fingerprint.consistency * 100, 0) if fingerprint.consistency is not None else "–",
                    help_term(labels, "consistency", L("consistency")),
                    bar=fingerprint.consistency * 100 if fingerprint.consistency is not None else None,
                    jump=heatmap_jump if fingerprint.consistency is not None else None,
                    destination=L("style_fingerprint" if heatmap_jump == "#heatmap" else "group_style"),
                )
            )

    def _analysis_panels(self) -> None:
        controls = self.options.controls
        chapters = self.data.chapters
        paragraphs = self.data.paragraphs
        metrics = self.data.metrics
        read_only = self.options.read_only
        language_key = self.options.language_key
        parts = self.parts
        labels = self.labels
        # --- Flagged passages (list → paragraph → marker) ----------------------
        review_capable = bool(controls and not read_only and self.allowed_actions is not None and self.action_enabled("analysis-review"))
        parts.append(render_tense_review(
            paragraphs, chapters, self.flagged, labels=labels, language_key=language_key,
            analysis_language=self.analysis_language, tense_method=self.tense_method, tense_available=self.options.tense_available,
            flag_min_severity=self.flag_min_severity, review_capable=review_capable, has_pacing=self.has_pacing,
            evidence=self.data.paragraph_evidence or {}, metadata=self.options.paragraph_evidence_metadata,
        ))

        # --- Work markers (editor-visible, right after flagged passages) -------
        parts.append(render_markers_panel(self.data.content.markers, chapters, labels, self.can_edit))

        # --- Narrative panels (ordered by editorial workflow relevance:
        #     pacing & scenes -> dialogue, sentence craft & signal groups ->
        #     character presence & local echoes) -------------------------------
        parts.append(render_pacing_panel(self.data.content.pacing, labels, language_key, metrics=metrics, genre_corridor=self.data.content.genre_corridor))
        parts.append(self.scenes_panel)
        parts.append(render_dialogue_panel(
            self.data.content.dialogue, labels, language_key,
            counted_text_available=bool(controls and self.has_reading and self.has_paragraph_evidence),
            paragraphs=paragraphs if self.has_reading else (),
            paragraph_share=self.options.corpus_config.dialogue_paragraph_share if self.options.corpus_config else DIALOGUE_PARAGRAPH_SHARE,
        ))
        if not self.has_pacing:
            parts.append(render_sentence_dist_panel(metrics, labels, language_key))
        sentence_bounds = metrics.sentence_dist._word_bounds if metrics is not None else None
        parts.append(render_showing_panel(
            self.data.content.showing, labels, language_key, short_sentence_max=sentence_bounds[0] if sentence_bounds else None,
            available_layers=self.data.paragraph_available_layers, paragraphs=paragraphs if self.has_reading else (),
        ))
        parts.append(render_characters_panel(self.data.content.characters, chapters, labels, language_key))
        parts.append(self.motifs_panel)

    def _house_style(self) -> None:
        chapters = self.data.chapters
        metrics = self.data.metrics
        fingerprint = self.data.fingerprint
        language_key = self.options.language_key
        parts = self.parts
        labels = self.labels
        L = self.L
        # --- Style heatmap & passport (self-calibrated house style) -----------
        if self.has_house_style and fingerprint is not None and metrics is not None and metrics.chapters:
            style_views = [
                (
                    "heatmap",
                    "style_fingerprint",
                    render_heatmap_panel(fingerprint, metrics, labels, language_key, characters=self.data.content.characters),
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

        parts.append(render_register_targets(fingerprint, metrics, labels, language_key, settings_available=self.can_edit))

    def _chapter_comparison(self) -> None:
        chapters = self.data.chapters
        metrics = self.data.metrics
        fingerprint = self.data.fingerprint
        parts = self.parts
        esc = html.escape
        labels = self.labels
        L = self.L
        N = self.N
        P = self.P
        # --- Chapter matrix ---------------------------------------------------
        if chapters:
            parts.append(panel_start("matrix", labels, "chapter_table"))
            parts.append(panel_guide(L("chapter_table_reading")))
            if self.can_edit and self.options.manuscript_pdf_token:
                parts.append(
                    '<p id="matrix-revision-baseline" class="ctl-note" hidden>'
                    f'{metric_reference_link(labels, "revisions", label_key="editor_compare_chapters_heading")} · <span></span></p>'
                )
            if self.has_house_style and fingerprint is not None and metrics is not None and metrics.chapters:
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
                chapter_flagged = sum(p.severity >= self.flag_min_severity for _, p in self.by_chapter.get(c.num, []))
                row_hint = ' data-flags="1"' if chapter_flagged else ""
                chapter_title = c.title if c.title.strip() else f'{label(labels, "chapter")} {c.num}'
                flag_markup = (
                    f'<span class="badge badge-flag">{chapter_flagged}</span>'
                    if chapter_flagged
                    else '<span class="text-muted">0</span>'
                )
                counts = f'{N(c.paragraphs, 0)} {L("paragraphs_one" if c.paragraphs == 1 else "paragraphs")}'
                if measured_chapter := measured_chapters.get(c.num):
                    unit = L("evidence_sentence_unit_one" if measured_chapter.sentences == 1 else "sentences")
                    counts += f' · {N(measured_chapter.sentences, 0)} {unit}'
                parts.append(
                    f'<tr class="row-link" data-jump="#ch-{c.num}" data-chapter-num="{c.num}"{row_hint}>'
                    f'<td>{c.num}</td><td>{chapter_link(c.num, chapter_title, flags=bool(chapter_flagged))}'
                    f'<small class="matrix-counts">{counts}</small></td>'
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

    def _footer(self) -> None:
        controls = self.options.controls
        language_key = self.options.language_key
        parts = self.parts
        labels = self.labels
        parts.append("</div>")  # closes manuscript-analysis-panels
        parts.append("</div>")  # closes analysis-outline-document
        parts.append(self.analysis_outline)
        parts.append("</div></div>")  # closes analysis-outline-layout and analysis-outline-folder
        if not self.has_reading:
            parts.append("</div>")

        if controls:
            if controls and self.has_reading:
                parts.append("</div></div></section>")
            parts.append("</div>")

        # --- Publications (for standalone non-interactive reports) ------------
        if not controls and self.data.content.artifacts:
            parts.append(artifacts_panel(self.data.content.artifacts, labels, language_key, title_key="artifacts"))

        if controls:
            parts.append(license_terms(labels))

    def _scripts(self) -> None:
        controls = self.options.controls
        read_only = self.options.read_only
        parts = self.parts
        esc = html.escape
        scripts = _JS_FILES if controls else _REPORT_JS_FILES
        if controls and not read_only:
            scripts += ("research-passage-suggestions.js", "project-backup.js")
            if self.show_project_overview:
                scripts += ("edition-check.js",)
            if self.allowed_actions and "submission" in self.allowed_actions:
                scripts += ("submission.js",)
        if self.can_edit:
            scripts += ("revision-measurements.js", "chapter-brief.js")
        if self.rehearsal_token:
            scripts += ("scene-rehearsal.js",)
        if not controls and (self.motifs_panel or (self.data.paragraph_evidence and (self.has_pacing or self.data.content.showing))):
            scripts += (_PASSAGE_NAVIGATION_SCRIPT,)
        diagram_library = ""
        map_library = ""
        teleprompter_library = ""
        speech_library = ""
        if controls:
            if self.options.external_diagram_library:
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
        if self.speech_enabled:
            if self.options.external_diagram_library:
                speech_library = ('<script type="application/json" id="lixity-speech-library" '
                                  f'data-src="{SPEECH_BUNDLE_ROUTE}"></script>')
            else:
                speech_library = ('<script type="application/json" id="lixity-speech-library">'
                                  + _script_json(_bundle(NATIVE_AUDIO_SCRIPTS)) + "</script>")
        parts.extend(
            [
                "</div>",
                ("<footer></footer>" if controls else
                 f"<footer><span>{esc(self.options.engine_name)}</span> · <span>{esc(self.options.title)}</span></footer>"),
                self.workshop_dialog,
                diagram_library,
                map_library,
                teleprompter_library,
                speech_library,
                f"<script>{_bundle(scripts + (('desktop-bridge.js',) if self.can_edit else ()))}</script>",
                "</body>",
                "</html>",
            ]
        )
