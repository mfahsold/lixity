"""Shared, accessible settings form with locale-independent HTML values."""

import json
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from ..config import MAX_AUTHOR_NAME_CHARS, MAX_PROJECT_TITLE_CHARS
from ..dossier_draft_settings import (
    AUTOMATIC_LOCATION_NAMES,
    DOSSIER_DRAFT_SETTINGS_KEY,
    MAX_LOCATION_NAME_CHARS,
    DossierDraftSettings,
    parse_location_names,
)
from ..format import precise_num
from ..language import starter_preset_index, starter_presets
from ..models import CORPUS_DETAIL_GROUPS, CORPUS_LIMIT_ORDERS, CorpusConfig, CorpusMetrics
from ..publication_metadata import PUBLICATION_FIELDS
from ..registers import REGISTER_PROFILE_TEMPLATES
from ..site import docs_url
from ..site_publications import site_publication_control_limits
from ..style_fingerprint import FEATURE_UNITS, FEATURES, THRESHOLD_PRESETS, FingerprintThresholds
from ..word_bank import LANGUAGES, parse_word_bank
from .components import (
    attr_json,
    checkbox_field,
    esc,
    form_field,
    help_badge,
    help_term,
    label,
    panel_guide,
    panel_label,
    select_control,
    status_banner,
    ui_icon,
)


def _threshold_select(
    *,
    select_id: str,
    label_text: str,
    help_text: str,
    default_value: str,
    described_by: str,
    options: Sequence[tuple[str, str]],
    selected: str,
    select_attrs: Mapping[str, str] | None = None,
    note_html: str = "",
) -> str:
    option_html = "".join(
        f'<option value="{esc(value)}"{" selected" if value == selected else ""}>{esc(name)}</option>'
        for value, name in options
    )
    return form_field(
        select_id,
        f"{esc(label_text)} {help_badge(help_text, label_text)}",
        select_control(
            select_id, option_html,
            attributes={"data-default": default_value, "aria-describedby": described_by, **(select_attrs or {})},
        ),
        label_class="",
        note_html=note_html,
    )


def _location_names_settings(labels: Mapping[str, str] | None, value: object) -> str:
    translated = panel_label(labels)
    invalid = ""
    try:
        names = parse_location_names(value)
    except ValueError:
        names = None
        mode = ""
        invalid = f'<option value="" selected disabled>{translated("settings_location_names_invalid")}</option>'
    else:
        mode = AUTOMATIC_LOCATION_NAMES if names is None else "names" if names else "off"
    options = invalid + "".join(
        f'<option value="{key}"{" selected" if key == mode else ""}>{translated("settings_location_mode_" + key)}</option>'
        for key in (AUTOMATIC_LOCATION_NAMES, "names", "off")
    )
    initial = AUTOMATIC_LOCATION_NAMES if mode == AUTOMATIC_LOCATION_NAMES else names
    hidden = '' if mode == "names" else ' hidden'
    disabled = '' if mode == "names" else ' disabled'
    values = esc("\n".join(names or ()))
    return "".join((
        '<details class="settings-advanced" id="settings-location-names">',
        f'<summary>{translated("settings_location_names_heading")}</summary>',
        '<div class="settings-grid">',
        form_field(
            "set-location-mode",
            translated("settings_location_mode"),
            select_control("set-location-mode", options, attributes={"data-initial": json.dumps(initial, ensure_ascii=False, separators=(",", ":"))}),
            label_class="",
        ),
        f'<div id="location-names-field"{hidden}>',
        form_field(
            "set-location-names",
            translated("settings_location_names"),
            f'<textarea class="ctl" id="set-location-names" rows="4" data-name-limit="{MAX_LOCATION_NAME_CHARS}" '
            f'aria-describedby="location-names-help"{disabled}>{values}</textarea>',
            label_class="",
            note_html=f'<p id="location-names-help">{translated("settings_location_names_hint")}</p>',
        ),
        '</div></div></details>',
    ))


def _dossier_draft_settings(labels: Mapping[str, str] | None, value: object) -> str:
    translated = panel_label(labels)
    parts = [
        '<details class="settings-advanced" id="settings-dossier-drafts">',
        f'<summary>{translated("settings_dossier_drafts")}</summary>',
    ]
    try:
        settings = DossierDraftSettings.model_validate({} if value is None else value)
    except ValueError:
        parts.append(f'<p class="ctl-note err">{translated("settings_dossier_drafts_invalid")}</p>')
    else:
        fields = DossierDraftSettings.model_json_schema()["properties"]
        initial = settings.model_dump()
        parts.append(
            f'<div class="settings-grid" data-dossier-drafts-key="{DOSSIER_DRAFT_SETTINGS_KEY}" '
            f'data-initial="{attr_json(initial)}">'
        )
        for key, field in fields.items():
            control_id = "set-dossier-" + key.replace("_", "-")
            control_label = translated("settings_dossier_" + key)
            attrs = f'id="{control_id}" data-dossier-drafts-field="{key}" aria-describedby="{control_id}-help"'
            note = f'<p class="ctl-note" id="{control_id}-help">{translated("settings_dossier_" + key + "_hint")}</p>'
            if field["type"] == "boolean":
                control = f'<input type="checkbox" {attrs}{" checked" if initial[key] else ""}/>'
                parts.append(f'<div>{checkbox_field(control, control_label)}{note}</div>')
            else:
                control = (f'<input class="ctl" type="number" {attrs} value="{initial[key]}" '
                           f'min="{field["minimum"]}" max="{field["maximum"]}" step="1" required/>')
                parts.append(form_field(control_id, control_label, control, label_class="", note_html=note))
        parts.append("</div>")
    parts.append("</details>")
    return "".join(parts)


def _excerpt_settings(labels: Mapping[str, str] | None, value: object) -> str:
    """Defaults for every excerpt surface, persisted as [tool.lixity.excerpt]."""
    from ..excerpt import EXCERPT_FORMATS, MARK_SOURCES, resolve_excerpt_options

    translated = panel_label(labels)
    invalid = ""
    try:
        settings = resolve_excerpt_options(value if isinstance(value, Mapping) else {})
    except ValueError:
        settings = resolve_excerpt_options({})
        invalid = f'<p class="ctl-note err">{translated("settings_excerpt_invalid")}</p>'
    initial = settings.model_dump(mode="json")
    format_options = "".join(
        f'<option value="{name}"{" selected" if name == initial["format"] else ""}>{name}</option>'
        for name in EXCERPT_FORMATS
    )
    mark_boxes = "".join(
        checkbox_field(
            f'<input type="checkbox" data-excerpt-mark="{name}"'
            f'{" checked" if name in initial["marks"] else ""}/>',
            translated("settings_excerpt_mark_" + name),
        )
        for name in MARK_SOURCES
    )
    return "".join((
        '<details class="settings-advanced" id="settings-excerpt">',
        f'<summary>{translated("settings_excerpt")}</summary>',
        f'<p class="ctl-note">{translated("settings_excerpt_hint")}</p>',
        invalid,
        f'<div class="settings-grid" data-excerpt-key="excerpt" data-initial="{attr_json(initial)}">',
        form_field(
            "set-excerpt-context", translated("settings_excerpt_context"),
            f'<input class="ctl" type="number" id="set-excerpt-context" data-excerpt-field="context" '
            f'min="0" max="20" step="1" value="{initial["context"]}"/>',
            label_class="",
            note_html=f'<p class="ctl-note">{translated("settings_excerpt_context_hint")}</p>',
        ),
        form_field(
            "set-excerpt-format", translated("settings_excerpt_format"),
            select_control(
                "set-excerpt-format", format_options,
                attributes={"data-excerpt-field": "format"},
            ),
            label_class="",
        ),
        f'<fieldset class="settings-marks"><legend>{translated("settings_excerpt_marks")}</legend>{mark_boxes}</fieldset>',
        checkbox_field(
            '<input type="checkbox" data-excerpt-state="done"'
            f'{" checked" if "done" in initial["marker_states"] else ""}/>',
            translated("settings_excerpt_marker_done"),
        ),
        checkbox_field(
            '<input type="checkbox" data-excerpt-field="evidence"'
            f'{" checked" if initial["evidence"] else ""}/>',
            translated("settings_excerpt_evidence"),
        ),
        "</div></details>",
    ))


def _genre_corridor_settings(labels: Mapping[str, str] | None, config: CorpusConfig) -> str:
    """Author-facing genre profile; descriptive orientation, never a target."""
    from ..corridors import GENRE_CORRIDOR_KEYS

    translated = panel_label(labels)
    current = config.genre_corridor or ""
    options = [("", translated("settings_genre_none"))]
    options += [(key, translated("genre_corridor_" + key)) for key in GENRE_CORRIDOR_KEYS]
    return "".join((
        '<details class="settings-advanced" id="settings-genre">',
        f'<summary>{translated("settings_genre")}</summary>',
        f'<p class="ctl-note">{translated("settings_genre_hint")}</p>',
        '<div class="settings-grid">',
        form_field(
            "set-genre-corridor", translated("settings_genre"),
            select_control(
                "set-genre-corridor",
                "".join(
                    f'<option value="{esc(key)}"{" selected" if key == current else ""}>{esc(name)}</option>'
                    for key, name in options
                ),
                attributes={"data-initial": current},
            ),
            label_class="",
        ),
        "</div></details>",
    ))


def _corpus_input_number(value: int | float, decimal_shift: int) -> str:
    """Convert a ratio to percent without first rounding through a binary product."""
    return (format(Decimal(str(value)).scaleb(decimal_shift).normalize(), "f")
            if decimal_shift else str(value))


def _word_list_field(control_id: str, title: str, hint: str, words: Sequence[str]) -> str:
    value = esc("\n".join(words))
    return form_field(
        control_id, title,
        f'<textarea class="ctl" id="{control_id}" rows="3" aria-describedby="{control_id}-help">{value}</textarea>',
        note_html=f'<p class="ctl-note" id="{control_id}-help">{hint}</p>',
    )


def _word_bank_settings(labels: Mapping[str, str] | None, raw: object, language: str) -> str:
    if language not in LANGUAGES:
        return ""
    translated = panel_label(labels)
    words = parse_word_bank({} if raw is None else raw).get(language, [])
    return (
        '<details class="settings-advanced" id="settings-word-bank">'
        f'<summary>{translated("word_bank_title")} · {esc(language.upper())}</summary>'
        + _word_list_field("set-word-bank", translated("word_bank_forms"), translated("word_bank_hint"), words)
        + '<div class="row">'
        f'<button type="button" class="ctl" id="word-bank-download">{translated("word_bank_download")}</button>'
        f'<button type="button" class="ctl" id="word-bank-open">{translated("word_bank_open")}</button>'
        '<input type="file" id="word-bank-report" accept=".json,application/json" hidden/>'
        '</div>'
        f'<p class="ctl-note">{translated("word_bank_report_hint")}</p>'
        '<p class="ctl-note" id="word-bank-status" role="status"></p>'
        '<div id="word-bank-results"></div></details>'
    )


def _starter_settings(labels: Mapping[str, str] | None, config: CorpusConfig, metrics: CorpusMetrics | None) -> str:
    if metrics is None or metrics._starter_hits is None or not metrics.total_sentences:
        return ""
    presets = starter_presets(config.language)
    words = config.first_person_starters
    inclusive = starter_preset_index(presets, words)
    hits, plural = metrics._starter_hits
    translated = panel_label(labels)
    if not presets[0]:
        return ""
    initial = "custom" if inclusive is None else str(inclusive)
    singular = hits - plural if inclusive else hits
    options = []
    for index, preset_words in enumerate(presets):
        selected = " selected" if index == inclusive else ""
        names = ", ".join(word.capitalize() for word in preset_words)
        count = f" · {singular + index * plural} / {metrics.total_sentences}" if inclusive is not None else ""
        options.append(f'<option value="{index}"{selected}>{esc(names)}{count}</option>')
    chosen = " selected" if inclusive is None else ""
    options.append(f'<option value="custom"{chosen}>{translated("settings_starters_custom")}</option>')
    control = select_control("set-starters", "".join(options), attributes={
        "data-language": config.language, "data-initial": initial, "aria-describedby": "starter-help",
        "data-presets": json.dumps(presets, ensure_ascii=False),
    })
    hidden = "" if inclusive is None else " hidden"
    editor = _word_list_field(
        "set-starter-words", translated("settings_starters_words") + " · " + esc(config.language.upper()), translated("settings_starters_off"),
        presets[0] if words is None else words,
    )
    return form_field(
        "set-starters", translated("settings_starters"), control,
        note_html=f'<p class="ctl-note" id="starter-help">{translated("settings_starters_hint")} '
                  f'{hits} / {metrics.total_sentences}</p>',
    ) + f'<div id="starter-editor"{hidden}>{editor}</div>'


def _corpus_detail_settings(
    labels: Mapping[str, str] | None, config: CorpusConfig | None, language: str, metrics: CorpusMetrics | None,
    frequent_names: Sequence[str],
) -> str:
    translated = panel_label(labels)
    defaults = config or CorpusConfig()
    fields = CorpusConfig.model_json_schema()["properties"]
    parts = [
        '<details class="settings-advanced" id="settings-corpus-details">',
        f'<summary>{translated("settings_corpus_details")}</summary>',
        f'<p class="ctl-note">{translated("settings_corpus_details_hint")}</p>',
        _starter_settings(labels, defaults, metrics),
    ]
    for group, keys in CORPUS_DETAIL_GROUPS.items():
        ordered = CORPUS_LIMIT_ORDERS.get(group, ())
        order_hint = f' data-order-error="{translated("settings_corpus_details_hint")}"' if ordered else ""
        parts.extend((
            f'<fieldset class="settings-section"{order_hint}>',
            f'<legend>{translated("settings_corpus_group_" + group)}</legend>',
            '<div class="settings-grid">',
        ))
        for key in keys:
            field = fields[key]
            control_id = "set-corpus-" + key.replace("_", "-")
            decimal_shift = 2 if key == "dialogue_paragraph_share" else 0
            value = _corpus_input_number(getattr(defaults, key), decimal_shift)
            step = "1" if field["type"] == "integer" else "any"
            bounds = [f'{attribute}="{_corpus_input_number(field[bound], decimal_shift)}"' for bound, attribute in (
                ("minimum", "min"), ("maximum", "max"), ("exclusiveMinimum", "min"),
            ) if bound in field]
            exclusive = ' data-min-exclusive="true"' if "exclusiveMinimum" in field else ""
            order = ' data-ascending="true"' if key in ordered else ""
            title = translated("settings_corpus_" + key)
            hint = translated("settings_corpus_" + key + "_hint")
            default_number = (float(_corpus_input_number(field["default"], decimal_shift))
                              if decimal_shift else field["default"])
            default = precise_num(default_number, language, minimum_decimals=0)
            default_note = translated("settings_default").replace("{value}", default)
            parts.append(form_field(
                control_id,
                title,
                f'<input class="ctl" type="number" id="{control_id}" value="{value}" step="{step}" '
                f'{" ".join(bounds)}{exclusive}{order} required data-corpus-field="{key}" '
                f'data-decimal-shift="{decimal_shift}" data-initial="{value}" aria-describedby="{control_id}-help"/>',
                label_class="",
                note_html=f'<p class="ctl-note" id="{control_id}-help">{hint} {default_note}</p>',
            ))
        parts.append("</div></fieldset>")
    if config is not None and config.language != "auto":
        parts.append(_word_list_field(
            "set-hidden-words", translated("settings_hidden_words") + " · " + esc(config.language.upper()), translated("settings_hidden_words_hint"),
            config.frequent_word_exclusions.get(config.language, []),
        ))
        if frequent_names:
            parts.append(
                f'<p class="ctl-note" id="word-name-hint">{translated("settings_name_matches")} '
                f'{esc(", ".join(frequent_names))}</p>'
                f'<button type="button" class="ctl ctl-sm" data-word-names="{attr_json(frequent_names)}" '
                f'aria-describedby="word-name-hint">{translated("settings_add_names")}</button>'
            )
    parts.append("</details>")
    return "".join(parts)


def _word_attributes(enabled: bool, token: str, config: CorpusConfig | None) -> str:
    if not enabled or not token or config is None:
        return ""
    return (f'data-word-exclusions="{attr_json(config.frequent_word_exclusions)}" '
            f'data-word-language="{esc(config.language)}" ')


def _publication_values(publication: Mapping[str, Any] | None) -> dict[str, str | bool]:
    source = publication or {}
    values: dict[str, str | bool] = {"enabled": source.get("enabled") is True}
    for field in PUBLICATION_FIELDS:
        value = source.get(field.key)
        values[field.key] = value if isinstance(value, str) else ""
    return values


def _identity_fields(
    labels: Mapping[str, str] | None, title: str, project_author: str, author_setting_enabled: bool,
) -> tuple[str, str]:
    translated = panel_label(labels)
    return (
        form_field(
            "set-title",
            translated("title"),
            f'<input class="ctl" id="set-title" maxlength="{MAX_PROJECT_TITLE_CHARS}" value="{esc(title)}" '
            f'data-help="{translated("settings_title_hint")}" aria-describedby="set-title-help"/>',
            label_class="",
            note_html=f'<p id="set-title-help">{translated("settings_title_hint")}</p>',
        ),
        form_field(
            "set-author-name",
            translated("project_author_name"),
            f'<input class="ctl" id="set-author-name" value="{esc(project_author)}" '
            f'maxlength="{MAX_AUTHOR_NAME_CHARS}" aria-describedby="set-author-name-help" '
            f'data-help="{translated("project_author_hint" if author_setting_enabled else "project_author_unavailable")}" '
            f'data-author-setting-enabled="{str(author_setting_enabled).lower()}"'
            f'{" disabled" if not author_setting_enabled else ""}/>',
            label_class="",
            note_html=f'<p id="set-author-name-help">{translated("project_author_hint" if author_setting_enabled else "project_author_unavailable")}</p>',
        ),
    )


def _collaboration_settings(labels: Mapping[str, str] | None, raw: Mapping[str, Any] | None) -> str:
    from ..collaboration import CollaborationSettings

    L = panel_label(labels)
    invalid = ""
    try:
        settings = CollaborationSettings.model_validate(raw if raw is not None else {})
    except ValueError:
        settings = CollaborationSettings()
        invalid = f'<p class="ctl-note">{L("collaboration_invalid_settings")}</p>'
    checked = " checked" if settings.enabled else ""
    return (
        '<details class="settings-advanced" id="settings-collaboration">'
        f'<summary>{L("collaboration_settings")}</summary>{invalid}'
        + checkbox_field(f'<input type="checkbox" id="set-collaboration-enabled"{checked}/>',
                         L("collaboration_enable"))
        + f'<label class="form-label" for="set-collaboration-url">{L("collaboration_url")}</label>'
        f'<input class="ctl" id="set-collaboration-url" type="url" maxlength="512" value="{esc(settings.review_url)}"/>'
        f'<p class="ctl-note">{L("collaboration_settings_hint")}</p></details>'
    )


def settings_form(
    labels: Mapping[str, str] | None,
    title: str,
    current_language: str,
    language_options: Sequence[Any],
    thresholds: FingerprintThresholds,
    *,
    project_author: str = "",
    identity_check: Mapping[str, Any] | None = None,
    author_setting_enabled: bool = False,
    publication: Mapping[str, Any] | None = None,
    publication_error: str = "",
    project_token: str = "",
    register_settings: Mapping[str, Any] | None = None,
    word_bank: object = None,
    site_publications: Mapping[str, Any] | None = None,
    collaboration: Mapping[str, Any] | None = None,
    site_publication_context_token: str = "",
    location_names: object = AUTOMATIC_LOCATION_NAMES,
    dossier_drafts: object = None,
    excerpt_settings: object = None,
    corpus_config: CorpusConfig | None = None,
    frequent_names: Sequence[str] = (),
    metrics: CorpusMetrics | None = None,
    language_key: str | None = None,
) -> str:
    translated = panel_label(labels)
    number_language = language_key or current_language
    editable = author_setting_enabled and bool(project_token)
    defaults = FingerprintThresholds()
    publication_values = _publication_values(publication)
    project_controls: list[str] = []
    if editable:
        project_controls = [
            _word_bank_settings(labels, word_bank, corpus_config.language) if corpus_config else "",
            _location_names_settings(labels, location_names),
            _dossier_draft_settings(labels, dossier_drafts),
            _genre_corridor_settings(labels, corpus_config or CorpusConfig()),
            _excerpt_settings(labels, excerpt_settings),
            _corpus_detail_settings(labels, corpus_config, number_language, metrics, frequent_names),
        ]
    save_hint = translated("settings_save_analysis_hint" if editable else "settings_save_analysis_unavailable")
    project_save_hint = (f'<p class="ctl-note" id="settings-project-save-help">{translated("settings_project_save_hint")}</p>'
                         if author_setting_enabled else "")
    parts = [
        f'<form id="settings-form" class="settings-form ctl-group" aria-labelledby="settings-heading" novalidate '
        f'{_word_attributes(author_setting_enabled, project_token, corpus_config)}'
        f'data-project-token="{esc(project_token)}" data-publication-initial="{attr_json(publication_values, sort_keys=True)}" '
        f'data-publication-editable="{str(author_setting_enabled).lower()}" '
        f'data-title-initial="{esc(title)}" data-author-initial="{esc(project_author)}" '
        f'data-speech-qwen-guide="{esc(docs_url("USAGE.md#lixity-read-aloud"))}" '
        f'data-speech-coqui-guide="{esc(docs_url("USAGE.md#experimental-coqui-and-openvoice-audio-unreleased"))}">',
        f'<h3 class="settings-heading" id="settings-heading">{translated("settings")}</h3>',
        panel_guide(translated("settings_intro"), element_id="settings-scope-help"),
        '<fieldset class="settings-section" id="settings-project-details">',
        f'<legend>{translated("settings_project_details")}</legend>',
        project_save_hint,
        '<div class="settings-grid">',
        *_identity_fields(labels, title, project_author, author_setting_enabled),
        '</div>',
    ]
    if author_setting_enabled:
        checked = " checked" if corpus_config and corpus_config.preserve_line_breaks else ""
        parts.append(f'<label class="row"><input type="checkbox" id="set-preserve-breaks"{checked}>'
                     f'{translated("settings_preserve_breaks")}</label>')
    if identity_check is not None:
        parts.extend([
            '<details class="settings-advanced" id="settings-identity">',
            f'<summary id="project-identity-title" data-help="{translated("project_identity_hint")}">{translated("project_identity_title")}</summary>',
            '<section id="project-identity-check" aria-labelledby="project-identity-title">',
            f'<p class="ctl-note">{translated("project_identity_hint")}</p>',
            '<dl class="research-revision-readonly">',
        ])
        statuses = {"matched", "mismatch", "missing", "unsupported", "unavailable"}
        for key, title_key, project_value in (("title", "title", title),
                                              ("author_name", "project_author_name", project_author)):
            check = identity_check.get(key, {})
            if not isinstance(check, Mapping):
                check = {}
            raw_status = check.get("status")
            status = raw_status
            if not isinstance(status, str) or status not in statuses:
                status = "unavailable"
            manuscript_value = check.get("value")
            status_html = (f'<strong data-identity-status="{status}">'
                           f'{translated("project_identity_" + str(status))}</strong>')
            if manuscript_value is not None:
                manuscript_html = esc(str(manuscript_value))
            elif status == "missing":
                manuscript_html = status_html
            elif raw_status == "unavailable" and project_value:
                manuscript_html = translated("project_identity_text_unavailable")
            else:
                manuscript_html = translated("project_identity_value_unavailable")
            parts.extend([
                f'<dt class="setting-term">{translated(title_key)}</dt><dd>',
                f'<div>{translated("project_identity_saved")}: {esc(project_value) if project_value else translated("project_identity_not_set" if raw_status == "unavailable" else "project_identity_value_unavailable")}</div>',
                f'<div>{translated("project_identity_manuscript")}: {manuscript_html}</div>',
            ])
            if status != "missing" or manuscript_value is not None:
                parts.append(status_html)
            if raw_status == "unavailable" and not project_value:
                parts.append(f'<p class="ctl-note">{translated("project_identity_enter_" + key)}</p>')
            source_key = {"front_matter": "project_identity_source_metadata",
                          "title_page": "project_identity_source_title_page"}.get(str(check.get("source")))
            if source_key:
                parts.append(f'<div class="ctl-note">{translated("project_identity_source")}: {translated(source_key)}</div>')
            parts.append('</dd>')
        parts.append('</dl></section></details>')
    parts.extend([
        '</fieldset>',
        '<fieldset class="settings-section" id="settings-analysis">',
        f'<legend>{translated("settings_analysis")}</legend>',
        '<div class="settings-grid">',
        form_field(
            "set-language",
            help_term(labels, "language", translated("settings_language")),
            select_control(
                "set-language",
                "".join(
                    f'<option value="{esc(code)}"{" selected" if code == current_language else ""}>{esc(name)}</option>'
                    for code, name in language_options
                ),
                help_text=label(labels, "settings_language_hint"),
                attributes={"aria-describedby": "set-language-help settings-scope-help"},
            ),
            label_class="",
            note_html=f'<p id="set-language-help">{translated("settings_language_hint")}</p>',
        ),
        '</div>',
    ])
    disabled = "" if author_setting_enabled else " disabled"
    checked = " checked" if publication_values["enabled"] else ""
    pub_help = translated("publication_hint" if author_setting_enabled else "publication_unavailable")
    publication_parts = [
        '<details class="settings-advanced publication-settings" id="settings-publication">',
        f'<summary data-help="{pub_help}">{translated("publication_title")}</summary>',
        panel_guide(pub_help),
        '<p class="ctl-note"><a href="' + docs_url("guides/research-pdf.html#publication") + '" '
        f'target="_blank" rel="noopener noreferrer">{translated("publication_guide")}</a></p>',
        checkbox_field(
            f'<input type="checkbox" id="set-publication-enabled" data-help="{pub_help}" '
            f'data-publication-key="enabled"{checked}{disabled}/>',
            translated("publication_enabled"),
        ),
    ]
    if publication_error:
        publication_parts.append(
            status_banner(
                "publication-settings-error",
                f'{translated("publication_invalid")}: {esc(publication_error)}',
                css_class="ctl-status err",
                role="alert",
                aria_live="",
            )
        )
    publication_parts.append('<div class="settings-grid">')
    for field in PUBLICATION_FIELDS:
        identifier = "set-publication-" + field.key
        value = esc(publication_values[field.key])
        attrs = (f'class="ctl" id="{identifier}" data-publication-key="{field.key}" '
                 f'maxlength="{field.max_chars}"{disabled}')
        control_html = (
            f'<textarea {attrs} rows="3">{value}</textarea>'
            if field.kind == "multiline"
            else f'<input type="text" {attrs} value="{value}"/>'
        )
        publication_parts.append(
            form_field(
                identifier,
                translated("publication_" + field.key),
                control_html,
                extra_class=f"publication-field-{field.kind} publication-field-{field.key}",
                label_class="",
            )
        )
    publication_parts.append('</div></details>')
    preset_choices = tuple(
        (preset, f"settings_preset_{preset}")
        for preset in (*FingerprintThresholds.presets, "custom")
    )
    active_preset = thresholds.preset_name()
    presets_json = json.dumps(
        {name: dict(values) for name, values in THRESHOLD_PRESETS.items()},
        separators=(",", ":"), sort_keys=True,
    )
    parts.extend([
        '<details class="settings-advanced settings-thresholds" id="settings-thresholds">',
        f'<summary data-help="{translated("settings_thresholds_hint")}">{translated("settings_thresholds_optional")}</summary>',
        panel_guide(translated("settings_thresholds_hint")),
        '<div class="settings-grid">',
        _threshold_select(
            select_id="set-threshold-preset",
            label_text=label(labels, "settings_preset_label"),
            help_text=label(labels, "settings_preset_hint"),
            default_value=defaults.preset_name(),
            described_by="set-threshold-preset-help settings-scope-help",
            select_attrs={"data-presets": presets_json},
            selected=active_preset,
            options=[
                (key, label(labels, label_key))
                for key, label_key in preset_choices
            ],
            note_html=f'<p class="ctl-note" id="set-threshold-preset-help">{translated("settings_preset_hint")}</p>',
        ),
    ])
    fields = (
        ("z_mild", "set-z-mild"),
        ("z_strong", "set-z-strong"),
        ("fdr_q", "set-fdr-q"),
        ("dim_score_threshold", "set-dim-threshold"),
    )
    for key, control_id in fields:
        value = getattr(thresholds, key)
        default = getattr(defaults, key)
        policy = FingerprintThresholds.numeric_inputs[key]
        constraints = [f'min="{policy.minimum}"', 'step="any"']
        if policy.maximum is not None:
            constraints.append(f'max="{policy.maximum}"')
        if policy.minimum_exclusive:
            constraints.append('data-min-exclusive="true"')
        if policy.maximum_exclusive:
            constraints.append('data-max-exclusive="true"')
        help_text = label(labels, "help_" + key)
        default_note = esc(label(labels, "settings_default")).replace(
            "{value}", precise_num(default, number_language, minimum_decimals=0))
        parts.append(
            form_field(
                control_id,
                f'{translated(key)} {help_badge(help_text, label(labels, key))}',
                f'<input class="ctl" type="number" id="{control_id}" value="{value!r}" '
                f'{" ".join(constraints)} required '
                f'data-default="{default!r}" data-threshold-key="{key}" data-help="{esc(help_text, quote=True)}" '
                f'aria-describedby="{control_id}-help settings-scope-help"/>',
                label_class="",
                note_html=f'<p class="ctl-note" id="{control_id}-help">{default_note}</p>',
            )
        )
        if key == "fdr_q":
            method = thresholds.fdr_method.lower()
            default_method = defaults.fdr_method.lower()
            methods = {"bh": "Benjamini–Hochberg", "by": "Benjamini–Yekutieli"}
            method_default = esc(label(labels, "settings_default")).replace(
                "{value}", methods[default_method])
            parts.append(
                _threshold_select(
                    select_id="set-fdr-method",
                    label_text=label(labels, "settings_fdr_method"),
                    help_text=label(labels, "help_fdr"),
                    default_value=default_method,
                    described_by="set-fdr-method-help settings-scope-help",
                    select_attrs={"data-threshold-key": "fdr_method"},
                    options=[(code, methods[code]) for code in FingerprintThresholds.fdr_methods],
                    selected=method,
                    note_html=f'<p class="ctl-note" id="set-fdr-method-help">{method_default}</p>',
                )
            )
    parts.append(
        _threshold_select(
            select_id="set-flag-min-sev",
            label_text=label(labels, "flag_min_severity"),
            help_text=label(labels, "help_flag_min_severity"),
            default_value=str(defaults.flag_min_severity),
            described_by="flag-severity-help settings-scope-help",
            select_attrs={"data-threshold-key": "flag_min_severity"},
            selected=str(thresholds.flag_min_severity),
            options=[
                (
                    str(severity),
                    f'{severity} · {label(labels, f"severity_{severity}")}'
                    + (f' · {label(labels, "settings_default_short")}' if severity == defaults.flag_min_severity else ""),
                )
                for severity in FingerprintThresholds.flag_severities
            ],
            note_html=f'<p class="ctl-note" id="flag-severity-help" hidden>{translated("help_flag_min_severity")}</p>',
        )
    )
    parts.extend([
        '</div>',
        '<div class="settings-actions">',
        f'<button type="button" class="ctl" id="settings-reset" title="{translated("reset_thresholds")}" '
        f'data-help="{translated("settings_reset_thresholds_help")}">'
        f'{ui_icon("rotate-ccw", size=15)}<span>{translated("reset_thresholds")}</span></button>',
        '</div></details>',
        checkbox_field(
            '<input type="checkbox" id="set-save-analysis-defaults" '
            f'data-help="{save_hint}" '
            'aria-describedby="save-analysis-defaults-help"'
            f'{"" if editable else " disabled"}/>',
            translated("settings_save_analysis_defaults"),
        ),
        '<p class="ctl-note" id="save-analysis-defaults-help">'
        f'{save_hint}</p>',
        *project_controls,
        '</fieldset>',
        register_editor(labels, register_settings or {}, editable=editable,
                        language_key=language_key or current_language),
        *publication_parts,
        site_publication_editor(labels, site_publications if site_publications is not None else {},
                                editable=editable,
                                context_token=site_publication_context_token),
        _collaboration_settings(labels, collaboration) if editable else "",
        '<div class="settings-actions">',
        f'<button type="submit" class="ctl primary" data-action="settings" data-payload="settings" '
        f'title="{translated("apply")}" data-help="{translated("settings_apply_hint")}">'
        f'{ui_icon("check", size=15)}<span>{translated("apply")}</span></button>',
        f'<span hidden id="settings-order-error">{translated("threshold_order")}</span>',
        '</div>',
        status_banner("settings-save-status"),
        '</form>',
    ])
    return "".join(parts)


def site_publication_editor(
    labels: Mapping[str, str] | None, profiles: Mapping[str, Any], *, editable: bool,
    context_token: str = "",
) -> str:
    """Keep curated publication drafts in the existing project settings save."""
    keys = ("title", "hint", "unavailable", "id", "id_hint", "name", "introduction", "add_profile", "profile",
            "entries", "entry", "add_entry", "dossier", "choose_dossier", "revision", "current",
            "version", "section", "whole_body", "choose_scope", "after", "after_hint", "override", "citations", "geography",
            "scope", "missing", "loading", "load_error", "invalid", "length_limit", "raw_error", "raw", "recover",
            "move_up", "move_down", "retry", "no_dossiers")
    terms = {"publication_editor_" + key: label(labels, "publication_editor_" + key) for key in keys}
    terms["remove_recent_project"] = label(labels, "remove_recent_project")
    return (
        '<details class="settings-advanced" id="settings-site-publications">'
        f'<summary id="settings-site-publications-summary" data-help="{esc(terms["publication_editor_hint"])}">{esc(terms["publication_editor_title"])}</summary>'
        + panel_guide(esc(terms["publication_editor_hint"]))
        + ("" if editable else f'<p class="ctl-note">{esc(terms["publication_editor_unavailable"])}</p>')
        + '<fieldset class="site-publication-editor" id="site-publication-editor" '
        f'data-initial="{attr_json(profiles)}" '
        f'data-labels="{attr_json(terms)}" data-limits="{attr_json(site_publication_control_limits())}" '
        f'data-context-token="{esc(context_token)}"'
        f'{"" if editable else " disabled"}>'
        f'<legend>{esc(terms["publication_editor_title"])}</legend>'
        + status_banner(extra_attrs="data-site-publication-status")
        + f'<button type="button" class="ctl" data-site-publication-retry hidden>{esc(terms["publication_editor_retry"])}</button>'
        '<div data-site-publication-profiles></div>'
        f'<button type="button" class="ctl" data-site-publication-add-profile data-help="{esc(terms["publication_editor_hint"])}">{esc(terms["publication_editor_add_profile"])}</button>'
        '</fieldset></details>'
    )


def register_editor(
    labels: Mapping[str, str] | None, settings: Mapping[str, Any], *, editable: bool,
    language_key: str = "en",
) -> str:
    """Use the shared settings save for explicit chapter registers and ranges."""
    initial = {key: settings.get(key, {}) for key in ("register_profiles", "chapter_registers")}
    terms = {key: label(labels, key) for key in (
        "register_name", "register_target", "register_lower", "register_upper", "register_add_target",
        "register_selector", "register_invalid", "remove_recent_project")}
    units = FEATURE_UNITS.get(language_key, {})
    features = [(name, f"{label(labels, key)} · {units.get(name, unit)}") for name, key, unit in FEATURES]
    template_options = "".join(
        f'<option value="{esc(name)}">{esc(label(labels, "register_template_" + name))}</option>'
        for name in REGISTER_PROFILE_TEMPLATES
    )
    register_help = esc(label(labels, "register_hint"))
    return (
        '<details class="settings-advanced" id="settings-registers">'
        f'<summary id="settings-registers-summary" data-help="{register_help}">{esc(label(labels, "register_title"))}</summary>'
        + panel_guide(register_help)
        + f'<p class="ctl-note">{esc(label(labels, "register_scope_hint"))}</p>'
        + ("" if editable else f'<p class="ctl-note">{esc(label(labels, "register_unavailable"))}</p>')
        + f'<fieldset class="register-editor" id="register-editor" data-initial="{attr_json(initial)}" '
        f'data-labels="{attr_json(terms)}" data-features="{attr_json(features)}" '
        f'data-templates="{attr_json(REGISTER_PROFILE_TEMPLATES)}"'
        f'{"" if editable else " disabled"}>'
        f'<legend>{esc(label(labels, "register_title"))}</legend>'
        '<div data-register-profiles></div>'
        '<div class="settings-grid register-template-controls">'
        + form_field(
            "register-template-select",
            esc(label(labels, "register_template_label")),
            select_control(
                "register-template-select", template_options, help_text=label(labels, "register_scope_hint"),
                attributes={"data-register-template-select": ""},
            ),
            label_class="",
        )
        + '</div>'
        '<div class="settings-actions">'
        f'<button type="button" class="ctl" data-register-add-profile data-help="{register_help}">{esc(label(labels, "register_add_profile"))}</button>'
        f'<button type="button" class="ctl" data-register-add-template data-help="{register_help}">{esc(label(labels, "register_template_apply"))}</button>'
        '</div>'
        f'<h4>{esc(label(labels, "register_assignments"))}</h4>'
        f'<p class="ctl-note">{esc(label(labels, "register_selector_hint"))}</p>'
        '<div data-register-assignments></div>'
        f'<button type="button" class="ctl" data-register-add-assignment data-help="{esc(label(labels, "register_selector_hint"))}">{esc(label(labels, "register_add_assignment"))}</button>'
        '</fieldset></details>'
    )
