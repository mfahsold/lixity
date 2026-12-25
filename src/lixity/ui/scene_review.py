"""Presentation of scene evidence and the author's separate rehearsal workspace."""

from collections.abc import Mapping, Sequence
from typing import Any

from ..analysis_intents import INTENT_KINDS, INTENT_TEXT_LIMIT, INTENT_VOICE_LIMIT
from .components import (
    badge,
    details_start,
    esc,
    form_field,
    kpi_row,
    label,
    panel_formatters,
    panel_guide,
    panel_label,
    select_control,
    status_banner,
)


def scene_claim(labels: Mapping[str, str] | None, level: int) -> str:
    return badge(
        f"L{level} · {label(labels, f'scene_claim_{level}')}",
        extra_attrs=f'data-claim-level="L{level}"',
    )


def scene_track(value: float | None, limit: float, text: str) -> str:
    """The accessible cell contains the actual value, independent of the scale."""
    if value is None:
        return text
    width = min(100.0, max(0.0, value / limit * 100))
    return (
        '<span class="scene-track">'
        f'<span class="scene-track-bar" aria-hidden="true"><i style="width:{width:.1f}%"></i></span>'
        f'<span>{text}</span></span>'
    )


def render_scene_evidence(
    item: Mapping[str, Any],
    report: Mapping[str, Any],
    labels: Mapping[str, str] | None,
    language: str,
) -> str:
    L, N, P = panel_formatters(labels, language)

    def T(key: str, **fields: str) -> str:
        return esc(label(labels, key).format(**fields))

    blocks = item.get("quote_blocks")
    target = f'scene-evidence-{item["chapter"]}-{item["scene"]}'
    cards: list[str] = []
    if isinstance(blocks, Mapping):
        total_words = int(item.get("words") or 0)
        quoted_words = int(blocks["words"])
        quote_pct = (quoted_words / total_words * 100.0) if total_words > 0 else 0.0
        sample = T("scene_quote_sample", quoted=N(quoted_words, 0), words=N(total_words, 0))
        bar_html = f'<i class="kpi-bar" style="--v:{max(0.0, min(100.0, quote_pct)):.1f}%"></i>'
        cards.append(
            f'<div class="kpi scene-evidence-card">'
            f'<div class="scene-evidence-head"><span>{L("scene_quote_share")}</span> {scene_claim(labels, 0)}</div>'
            f'<strong class="kpi-value">{P(quote_pct)}</strong>'
            f'<p class="ctl-note scene-evidence-note">{sample}</p>{bar_html}</div>'
        )
    if isinstance(blocks, Mapping) and (limits := report.get("quote_block_limits")):
        short, long = limits["short_max_words"], limits["long_min_words"]
        medium = (
            f"{N(short + 1, 0)}–{N(long - 1, 0)}" if long - short > 2 else
            N(short + 1, 0) if long - short == 2 else ""
        )
        ranges = (f"≤ {N(short, 0)}", medium, f"≥ {N(long, 0)}")
        count = [
            f'<li><span>{L("scene_block_" + key)} <small>({bound} {L("words")})</small></span>'
            f'<strong>{N(blocks[key], 0)}</strong></li>'
            for key, bound in zip(("short", "medium", "long"), ranges, strict=True) if bound
        ]
        unresolved = (
            f'<p class="ctl-note scene-evidence-note">{L("scene_quote_unresolved")}</p>'
            if blocks["unresolved_ranges"]
            else ""
        )
        cards.append(
            f'<div class="kpi scene-evidence-card scene-evidence-card--blocks">'
            f'<div class="scene-evidence-head"><span>{L("scene_quote_lengths")}</span> {scene_claim(labels, 2)}</div>'
            f'<ul class="scene-block-counts scene-block-counts--compact">{"".join(count)}</ul>'
            f'{unresolved}</div>'
        )

    if (limits := report.get("within_scene_limits")) and "within_scene" in item:
        halves = item["within_scene"]
        half_lines: list[str] = []
        if halves:
            for key in ("asl", "dialogue"):
                delta = item.get(key + "_shift")
                if delta is not None:
                    half_lines.append(
                        f'<p class="ctl-note scene-evidence-note">{T("scene_half_" + key, delta=N(delta, 2, signed=True))}</p>'
                    )
            samples = {
                f"{side}_{unit}": N(halves[side][unit], 0)
                for side in ("first", "second") for unit in ("words", "sentences", "quote_words")
            }
            half_lines.append(f'<p class="ctl-note scene-evidence-samples">{T("scene_half_samples", **samples)}</p>')
        else:
            floor = T("scene_half_rule", words=N(limits["min_words"], 0), sentences=N(limits["min_sentences"], 0))
            half_lines.append(f'<p class="ctl-note scene-evidence-note">{floor}</p>')
        cards.append(
            f'<div class="kpi scene-evidence-card scene-evidence-card--halves">'
            f'<div class="scene-evidence-head"><span>{L("scene_half_comparison")}</span> {scene_claim(labels, 1)}</div>'
            f'<div class="scene-half-lines">{"".join(half_lines)}</div></div>'
        )
    parts = [f'<div class="scene-evidence" id="{esc(target)}" tabindex="-1">']
    if cards:
        parts.append(kpi_row(cards))
    if isinstance(blocks, Mapping):
        prompt = badge(f'L3 · {label(labels, "scene_voice_prompt")}', extra_attrs='data-claim-level="L3"')
        parts.append(f'<div class="ctl-guidance scene-voice-prompt">{prompt} <span>{L("scene_voice_question")}</span></div>')
    parts.append("</div>")
    return "".join(parts)


def render_rehearsal(
    items: Sequence[Mapping[str, Any]], labels: Mapping[str, str] | None,
    *, project_token: str,
) -> str:
    L = panel_label(labels)
    scene_options = "".join(
        f'<option value="{esc(item["id"])}">{esc(item["chapter_title"])} · '
        f'{L("scene_unit")} {item["scene"]}</option>'
        for item in items
    )
    beat_options = "".join(f'<option value="{kind}">{L("scene_intent_" + kind)}</option>' for kind in INTENT_KINDS)

    def field(name: str, input_html: str) -> str:
        return form_field("scene-intent-" + name, L("scene_intent_" + name), input_html)

    fields = [
        field("scene", select_control("scene-intent-scene",
                                      f'<option value="">{L("scene_intent_choose")}</option>' + scene_options,
                                      attributes={"name": "scene_id", "required": ""})
              + f'<button type="button" class="ctl ctl-sm" id="scene-intent-preview" hidden>'
              f'{L("scene_intent_open_scene")}</button>'),
        field("kind", select_control("scene-intent-kind", beat_options, attributes={"name": "kind"})),
        field("text", f'<textarea id="scene-intent-text" name="intent" rows="2" maxlength="{INTENT_TEXT_LIMIT}" required></textarea>'),
        field("voice", f'<input id="scene-intent-voice" name="voice" type="text" maxlength="{INTENT_VOICE_LIMIT}">'),
        field("hypothesis", f'<input id="scene-intent-hypothesis" name="hypothesis" type="text" maxlength="{INTENT_TEXT_LIMIT}">'),
    ]
    edit_card = (
        f'<button type="button" class="ctl ctl-sm" data-intent-action="edit">{L("scene_intent_edit")}</button>'
        if items else ""
    )
    return (
        details_start(f'{L("scene_rehearsal")} {scene_claim(labels, 3)}', element_id="scene-rehearsal")
        + f'<input type="hidden" id="scene-intents-token" value="{esc(project_token)}">'
        + panel_guide(L("scene_rehearsal_help" if items else "scene_intent_no_scene"))
        + status_banner("scene-rehearsal-status")
        + f'<p class="scene-sample" id="scene-intent-return" hidden><button class="ctl ctl-sm" type="button">'
        f'{L("scene_intent_return_to_card")}</button></p>'
        + f'<button class="ctl" type="button" data-intent-action="load" hidden>{L("scene_intent_reload")}</button>'
        + '<div id="scene-rehearsal-summary" class="scene-rehearsal-summary" hidden>'
        + '<p id="scene-rehearsal-summary-text" class="ctl-note"></p>'
        + '<div class="row scene-rehearsal-filters" role="group">'
        + f'<button type="button" class="ctl ctl-sm" data-intent-filter="all" aria-pressed="true">{L("scene_rehearsal_filter_all")}</button>'
        + f'<button type="button" class="ctl ctl-sm" data-intent-filter="open" aria-pressed="false">{L("scene_rehearsal_filter_open")}</button>'
        + f'<button type="button" class="ctl ctl-sm" data-intent-filter="stale" aria-pressed="false">{L("scene_rehearsal_filter_stale")}</button>'
        + '</div></div>'
        + f'<p id="scene-rehearsal-empty" hidden>{L("scene_rehearsal_empty")}</p>'
        '<ol id="scene-intent-order"></ol>'
        '<div class="row" id="scene-rehearsal-order-actions" hidden>'
        f'<button type="button" class="ctl primary" data-intent-action="save_order">{L("scene_intent_save_order")}</button>'
        f'<button type="button" class="ctl" data-intent-action="reset_order">{L("scene_intent_reset_order")}</button></div>'
        + details_start(L("scene_intent_add"), element_id="scene-intent-editor",
                        extra_class="" if items else "scene-intent-editor-unavailable")
        + '<div id="scene-intent-edit-conflict" hidden>'
        + status_banner(text_html=L("scene_intent_edit_conflict"))
        + f'<button type="button" class="ctl ctl-sm" data-intent-action="save_as_new">'
        f'{L("scene_intent_save_as_new")}</button></div>'
        + '<form id="scene-intent-form" autocomplete="off"><fieldset disabled><div class="scene-intent-fields">'
        + "".join(fields) + '</div><div class="row">'
        f'<button type="submit" class="ctl primary">{L("scene_intent_save")}</button>'
        f'<button type="button" class="ctl" data-intent-action="cancel">{L("modal_cancel")}</button>'
        '</div></fieldset></form></details>'
        '<template id="scene-intent-card"><li class="scene-intent-card">'
        '<p class="scene-intent-card-heading"><strong data-intent-field="kind"></strong> '
        '<span class="badge badge-neutral" data-intent-field="status"></span></p>'
        '<p data-intent-field="intent"></p><p data-intent-field="voice"></p>'
        '<p data-intent-field="hypothesis"></p>'
        '<p><span data-intent-field="scene"></span> '
        f'<a class="ctl-link" data-intent-field="scene-link">{L("scene_intent_open_scene")}</a></p>'
        f'<div class="row">{edit_card}'
        f'<button type="button" class="ctl ctl-sm" data-intent-action="up">{L("scene_intent_up")}</button>'
        f'<button type="button" class="ctl ctl-sm" data-intent-action="down">{L("scene_intent_down")}</button>'
        f'<button type="button" class="ctl ctl-sm" data-intent-action="delete">{L("scene_intent_delete")}</button>'
        '</div></li></template></details>'
    )
