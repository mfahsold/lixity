"""Shared display controls for the canonical manuscript paragraph tree."""

from collections.abc import Callable, Mapping, Sequence
from html import escape

from ..style_fingerprint import FEATURE_UNITS, LAYER_FEATURES, ParagraphLayerData
from ..style_profile import ChapterProfile
from .components import (
    close_button,
    compact_control,
    help_term,
    label,
    metric_reference_link,
    panel_label,
    select_control,
    ui_icon,
)
from .manuscript_document import ReaderBlock

# Quoted-word shares use the absolute trend scale, independent of local z-scores.
PARAGRAPH_COMPARISON_LAYERS = tuple(key for key in LAYER_FEATURES if key != "dialogue")

_LAYER_GROUPS = (
    ("layer_group_rhythm", ("asl", "function", "sticky")),
    ("layer_group_voice", ("dialogue", "dialogue_tag", "indirect_speech", "filter", "sensory", "echo")),
    ("layer_group_grammar", ("passive", "modal", "nominal")),
)
_READER_WIDTHS = (("narrow", "54ch"), ("standard", "68ch"), ("wide", "78ch"))
_READER_SPACING = (("compact", "1.5"), ("standard", "1.8"), ("relaxed", "2.1"))
_READER_SIZE_DEFAULT = 18
_READER_SIZE_MIN = 16
_READER_SIZE_MAX = 28
_READER_SIZE_STEP = 2


def _appearance_choices(
    text: Callable[[str], str], key: str, css_property: str, choices: Sequence[tuple[str, str]],
) -> str:
    """Supply one set of choices to the visible controls and their select."""
    buttons = []
    options = []
    for value, css_value in choices:
        title = text(f"reading_{value}")
        selected = value == "standard"
        pressed = "true" if selected else "false"
        selected_attr = " selected" if selected else ""
        buttons.append(
            f'<button type="button" class="ctl ctl-sm" data-reader-choice="{value}" '
            f'aria-pressed="{pressed}">{title}</button>'
        )
        options.append(f'<option value="{value}" data-css-value="{css_value}"{selected_attr}>{title}</option>')
    control_id = f"reader-{key}"
    return (
        '<div class="reader-setting-field">'
        f'<span class="reader-setting-label" id="{control_id}-label">{text(f"reading_{key}")}</span>'
        f'<div class="reader-segmented" role="group" aria-labelledby="{control_id}-label">'
        f'{"".join(buttons)}<select class="ctl reader-segmented-native" id="{control_id}" '
        f'data-reader-setting="{key}" data-css-property="{css_property}" aria-hidden="true" tabindex="-1">'
        f'{"".join(options)}</select></div></div>'
    )


def reader_trend_control(labels: Mapping[str, str] | None, *, tense: bool, starts: bool) -> str:
    """Offer absolute measurements independently from the evidence and outlier switches."""
    text = panel_label(labels)
    choices = {"": text("layer_off"), "words": text("paragraphs_one") + " · " + text("words"), "short": text("reader_trend_short"), "long": text("reader_trend_long")}
    if starts:
        choices["starts"] = text("reader_trend_starts")
    if tense:
        choices.update(present=text("present"), past=text("past"))
    choices.update(adjacent=text("reader_trend_adjacent"), custom=text("reader_trend_custom"))
    options = "".join(f'<option value="{key}">{name}</option>' for key, name in choices.items())
    return (
        '<details class="reader-settings" id="reader-trend" name="reader-settings">'
        f'<summary class="ctl">{text("reader_trend_title")}</summary>'
        '<div class="reader-settings-body">'
        f'<select class="ctl" aria-label="{text("reader_trend_title")}">{options}</select>'
        f'<input type="text" class="ctl" hidden autocomplete="off" aria-label="{text("reader_trend_custom")}" '
        f'placeholder="{text("reader_trend_placeholder")}">'
        f'<label><input type="checkbox" checked> {text("reader_trend_show")}</label>'
        f'<div class="trend-total" data-book="{text("manuscript")}" data-chapter="{text("chapter")}" '
        f'data-paragraph="{text("paragraphs_one")}" data-words="{text("words")}" '
        f'data-sentences="{text("sentences")}" data-missing="{text("metric_context_missing")}"></div>'
        '<div class="trend-list"></div>'
        f'<p class="ctl-note">{text("reader_trend_note")}</p></div></details>'
    )


def reading_metric_control(
    labels: Mapping[str, str] | None, language: str, comparisons: ParagraphLayerData, *,
    available: frozenset[str] | None = None, include_evidence: bool, report: bool,
) -> str:
    """Render the shared metric selector from the prepared analysis."""
    text = panel_label(labels)
    units = FEATURE_UNITS.get(language, FEATURE_UNITS["en"])

    def option(key: str) -> str:
        inline = key not in PARAGRAPH_COMPARISON_LAYERS
        if inline and not include_evidence:
            return ""
        has_metric_labels = key in LAYER_FEATURES
        title = text(("layer_" if has_metric_labels else "evidence_layer_") + key)
        unavailable = available is not None and key not in available
        if unavailable:
            title = f'{text("metric_context_missing")} · {title}'
        hint = text(("layer_hint_" if has_metric_labels else "reading_help_evidence_") + key)
        unit = "" if inline else escape(units[LAYER_FEATURES[key]])
        capability = ' data-available="0"' if unavailable else ""
        inline_attr = ' data-inline-evidence="1"' if inline else ""
        default_evidence = ' data-default-evidence="1"' if key == "sensory" else ""
        comparable = 0 if inline else sum(cell.z is not None for cell in comparisons.get(key, {}).values())
        return (f'<option value="{key}" data-hint="{hint}" data-unit="{unit}" '
                f'data-comparable="{comparable}" data-reference="measure-{key}"'
                f'{capability}{inline_attr}{default_evidence}>{title}</option>')

    # Keep stored layer keys and direct keyboard access when offering related checks together.
    sections: Sequence[tuple[str, tuple[str, ...]]] = _LAYER_GROUPS
    if include_evidence and not report:
        sections = (
            ("layer_group_rhythm", ("asl",)),
            ("layer_function", ("function", "sticky")),
            ("layer_dialogue", ("dialogue", "dialogue_tag", "indirect_speech")),
            ("layer_group_voice", ("filter", "sensory", "echo")),
            _LAYER_GROUPS[-1],
        )
    groups = "".join(f'<optgroup label="{text(group)}">{"".join(map(option, keys))}</optgroup>'
                     for group, keys in sections)
    additional = "".join(option(key) for key in LAYER_FEATURES
                         if not any(key in keys for _, keys in _LAYER_GROUPS))
    title = help_term(labels, "layer", text("style_layer")) if report else text("analysis_measure")
    options = f'<option value="">{text("layer_off")}</option>{groups}{additional}'
    picker = select_control(
        "style-layer", options, accessible_name=label(labels, "analysis_measure"),
        help_text=label(labels, "reading_help_measure"),
    )
    return (
        f'<label class="metric-layer-control"><span class="metric-layer-label">{title}</span> {picker}</label>'
    )


def _reader_chapter_picker(
    chapters: Sequence[ChapterProfile], labels: Mapping[str, str] | None,
    reader_document: Sequence[ReaderBlock] | None = None,
) -> str:
    text = panel_label(labels)

    def chapter_option(target: str, title: str, number: int | None) -> str:
        metadata = f' data-chapter-number="{number}"' if number is not None else ""
        return f'<option value="{escape(target)}"{metadata}>{escape(title)}</option>'

    options = "".join(
        chapter_option(f"ch-{chapter.num}", f"{chapter.num}. {chapter.title}", chapter.num)
        for chapter in chapters
    )
    if reader_document:
        source_chapters = [block for block in reader_document if block.is_chapter]
        if source_chapters:
            profiled = {chapter.start_line: chapter for chapter in chapters}
            choices = []
            for block in source_chapters:
                chapter = profiled.get(block.start_line)
                number = chapter.num if chapter else block.chapter_num
                target = f"ch-{number}" if number is not None else f"source-{block.start_line}"
                title = chapter.title if chapter else block.text
                numbered_title = f"{number}. {title}" if number is not None else title
                choices.append(chapter_option(target, numbered_title, number))
            options = "".join(choices)
        if not reader_document[0].is_chapter and source_chapters:
            number = chapters[0].num if chapters and chapters[0].start_line < source_chapters[0].start_line else None
            target = f"ch-{number}" if number is not None else "reader-preface"
            options = chapter_option(target, label(labels, "reading_view"), number) + options
    return select_control(
        "reader-chapter", f'<option value="">{text("reading_chapter")}…</option>{options}',
        accessible_name=label(labels, "reading_chapter"), css_class="reader-chapter",
    )


def _reader_appearance(labels: Mapping[str, str] | None) -> str:
    text = panel_label(labels)
    width_choices = _appearance_choices(text, "width", "--reader-measure", _READER_WIDTHS)
    spacing_choices = _appearance_choices(text, "spacing", "--reader-leading", _READER_SPACING)
    appearance_summary = compact_control(
        label(labels, "reading_appearance"), "type", tag="summary",
    )
    return (
        '<details class="reader-settings" id="reader-settings" name="reader-settings">'
        f'{appearance_summary}<div class="reader-settings-body">'
        '<div class="reader-size-controls" role="group" aria-labelledby="reader-size-label">'
        f'<span class="reader-setting-label" id="reader-size-label">{text("reading_size")}</span>'
        f'<button class="ctl" type="button" id="reader-text-smaller" aria-label="{text("reading_smaller")}">A−</button>'
        f'<output id="reader-size-value" aria-live="polite" data-min="{_READER_SIZE_MIN}" '
        f'data-max="{_READER_SIZE_MAX}" data-step="{_READER_SIZE_STEP}">{_READER_SIZE_DEFAULT}</output>'
        f'<button class="ctl" type="button" id="reader-text-larger" aria-label="{text("reading_larger")}">A+</button></div>'
        f'{width_choices}{spacing_choices}'
        f'<div class="reader-shortcuts"><strong>{text("reading_shortcuts")}</strong><dl>'
        f'<dt><kbd>F</kbd></dt><dd>{text("reading_focus")}</dd>'
        f'<dt><kbd>P</kbd></dt><dd>{text("reading_teleprompter")}</dd>'
        f'<dt><kbd>D</kbd></dt><dd>{text("reading_direct_speech")}</dd>'
        f'<dt><kbd>Shift+F10</kbd></dt><dd>{text("reading_shortcut_actions")}</dd>'
        f'<dt><kbd>/</kbd></dt><dd>{text("text_search")}</dd>'
        f'<dt><kbd>Enter</kbd></dt><dd>{text("reading_shortcut_search")}</dd>'
        f'<dt><kbd>Esc</kbd></dt><dd>{text("reading_shortcut_close")}</dd>'
        '</dl>'
        f'<button type="button" class="ctl reader-command-palette" data-open-command-palette hidden>{text("cmd_aria_label")}</button>'
        '</div></div></details>'
    )


def _reader_analysis_toggle(labels: Mapping[str, str] | None) -> str:
    text = panel_label(labels)
    help_icon = ui_icon("help-circle")
    return (
        '<div class="reader-analysis-toggle-controls">'
        f'<button class="ctl analysis-toggle" type="button" id="manuscript-analysis-toggle" '
        f'aria-label="{text("reading_analysis")}" title="{text("reading_analysis")}" aria-pressed="false" data-help="{text("reading_help_analysis")}">'
        '<span class="analysis-switch" aria-hidden="true"></span>'
        f'{text("reading_analysis")} <span class="analysis-state" aria-hidden="true">'
        f'<span class="analysis-state-measure">{text("reading_on")}</span>'
        f'<span class="analysis-state-measure">{text("reading_off")}</span>'
        f'<span id="manuscript-analysis-state">{text("reading_off")}</span></span></button>'
        '<details class="reader-settings reader-analysis-guide" id="reader-analysis-guide" name="reader-settings" hidden>'
        f'<summary class="ctl" aria-label="{text("analysis_guide_title")}" title="{text("analysis_guide_title")}" data-help="{text("analysis_guide_intro")}">'
        f'<span class="reader-control-icon" aria-hidden="true">{help_icon}</span>'
        f'<span class="reader-control-label" aria-hidden="true">{text("analysis_guide_title")}</span></summary>'
        '<div class="reader-settings-body">'
        '<p class="ctl-note ctl-guidance" id="reader-analysis-guide-state" role="status"></p>'
        '<p class="ctl-note" id="reader-metric-definition" hidden></p>'
        '<div class="reader-guide-actions">'
        f'<button type="button" class="ctl" data-analysis-guide-action="example" hidden>{text("analysis_guide_count")}</button>'
        f'<button type="button" class="ctl primary" data-analysis-guide-action="choose">{text("analysis_guide_enable")}</button>'
        f'<button type="button" class="ctl" data-analysis-guide-action="explore" hidden>{text("reading_explore_passage")}</button></div>'
        f'<p class="ctl-note" id="reader-guide-counted" hidden><strong class="analysis-evidence-swatch">{text("legend_counted_text")}</strong> '
        f'{text("reading_help_counted")}</p>'
        f'<p class="ctl-note" id="reader-guide-comparison" hidden>{text("analysis_guide_compare")}</p>'
        f'<p class="ctl-note">{metric_reference_link(labels, "measurements", element_id="reader-metric-reference")}</p>'
        '</div></details></div>'
    )


def reading_controls(
    chapters: Sequence[ChapterProfile], labels: Mapping[str, str] | None,
    reader_document: Sequence[ReaderBlock] | None = None,
    *,
    companion_controls: str = "",
    analysis_controls: str = "",
    overview_navigation: str = "",
) -> str:
    """Render progressive-enhancement controls; no second manuscript copy."""
    text = panel_label(labels)
    focus_btn = compact_control(
        label(labels, "reading_focus"), "maximize-2", control_id="reader-focus",
        help_text=label(labels, "reading_help_focus"), pressed=False,
        keyshortcuts="F Control+Shift+F Meta+Shift+F",
    )
    teleprompter_btn = compact_control(
        label(labels, "reading_teleprompter"), "teleprompter", control_id="reader-teleprompter",
        help_text=label(labels, "reading_help_teleprompter"), pressed=False, keyshortcuts="P",
    )
    direct_speech_btn = compact_control(
        label(labels, "reading_direct_speech"), "message-square", control_id="reader-direct-speech",
        help_text=label(labels, "reading_help_direct_speech"), pressed=False, keyshortcuts="D",
    )
    overview_btn = compact_control(
        label(labels, "reading_overview"), "layout-grid", control_id="workbench-overview-open",
        css_class="ctl reader-compact-control reader-overview-control",
        short_label=label(labels, "reading_overview_short"),
        help_text=label(labels, "reading_help_overview"),
    )
    inspector_close_btn = close_button(
        label(labels, "modal_close"), control_id="reader-inspector-close",
    )
    return (
        '<div class="manuscript-reader-controls" id="manuscript-reader-controls" hidden>'
        f'{_reader_chapter_picker(chapters, labels, reader_document)}'
        f'{_reader_appearance(labels)}'
        f'{focus_btn}{teleprompter_btn}{direct_speech_btn}'
        f'{_reader_analysis_toggle(labels)}'
        f'{overview_btn}'
        f'{companion_controls}'
        '<div class="workbench-overview-toolbar" id="workbench-overview-toolbar" hidden>'
        f'<strong class="workbench-surface-label">{text("reading_overview")}</strong>'
        '<div class="workbench-overview-actions">'
        f'<a class="ctl" id="workbench-overview-sections" href="#analysis-workflows" '
        f'aria-controls="analysis-workflows">{text("workflow_choose_section")}</a>'
        f'<button class="ctl" type="button" id="workbench-overview-back" '
        f'data-help="{text("reading_help_return")}">{text("reading_back")}</button></div></div>'
        f'{analysis_controls}'
        f'{overview_navigation}'
        '</div><div class="reader-secondary-controls">'
        f'<button class="ctl" type="button" id="workbench-return" hidden '
        f'data-help="{text("reading_help_return")}">{text("reading_back")}</button>'
        '</div>'
        '<aside class="reader-inspector panel" id="reader-inspector" hidden '
        'aria-labelledby="reader-inspector-title"><div class="workspace-reader-head">'
        f'<h2 id="reader-inspector-title">{text("reading_explore_passage")}</h2>'
        f'{inspector_close_btn}'
        '</div><div id="reader-inspector-body"></div></aside>'
        f'<div class="manuscript-context-menu" id="manuscript-context-menu" role="menu" aria-label="{text("reading_actions")}" hidden></div>'
        f'<div class="manuscript-selection-tools" id="manuscript-selection-tools" role="toolbar" aria-label="{text("reading_actions")}" hidden></div>'
    )
