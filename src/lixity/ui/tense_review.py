"""Render the existing tense observations and their local review filters."""
import re
from collections.abc import Mapping, Sequence
from html import escape as esc
from typing import Any

from ..pipeline import paragraph_identity
from ..style_profile import ChapterProfile, ParagraphProfile, default_mix_sensitive
from .components import (
    badge,
    empty_state,
    label,
    line_label,
    panel_formatters,
    panel_guide,
    panel_start,
    status_banner,
    table_wrap_start,
)


def _signals(p: ParagraphProfile, context: Mapping[str, Any]) -> list[str]:
    """Project overlapping display filters without changing the observation or its priority."""
    signals: list[str] = []
    if p.mixed:
        signals.append("mixed")
        if p.default_mix_criterion and default_mix_sensitive(p.present_hits, p.past_hits):
            signals.append("sensitive")
        value = context.get("outside_mix")
        signals.append("outside_" + (value if value in ("all", "none", "undetermined") else "unavailable"))
    if p.switch:
        signals.append("switch")
        if p.mixed:
            signals.append("mixed_switch")
        if context.get("adjacency") in ("scene", "quote_block", "other"):
            signals.append("boundary")
    return signals


def render_tense_review(
    paragraphs: Sequence[ParagraphProfile], chapters: Sequence[ChapterProfile], flagged: Sequence[ParagraphProfile], *,
    labels: Mapping[str, str] | None, language_key: str, analysis_language: str, tense_method: str,
    tense_available: bool, flag_min_severity: int, review_capable: bool, has_pacing: bool,
    evidence: Mapping[int, Mapping[str, Any]], metadata: Mapping[int, Mapping[str, Any]],
) -> str:
    """Render a read-only list unless the project offers confirmed review decisions."""
    parts: list[str] = []
    L, N, P = panel_formatters(labels, language_key)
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
        parts.append(f'<p class="ctl-note triage-method"><strong id="triage-method">{L(tense_method)}</strong>'
                     f' · {L("flag_min_severity")} {flag_min_severity}</p>')
        parts.append(f'<details class="panel-disclosure triage-guide"><summary>{L("triage_guide")}</summary>'
                     + panel_guide(L("triage_intro")) + panel_guide(L("reading_tense_flag_help"))
                     + (panel_guide(L("triage_filter_help")) + panel_guide(L("triage_storage")) if review_capable else "")
                     + '</details>')
    if flagged:
        para_index = {id(p): i for i, p in enumerate(paragraphs)}
        contexts = {}
        signals = {}
        for p in flagged:
            idx = para_index[id(p)]
            context = (metadata.get(idx, {}).get("review_context")
                       or evidence.get(idx, {}).get("tense", {}).get("context") or {})
            contexts[idx] = context
            signals[idx] = _signals(p, context)
        options = {signal for items in signals.values() for signal in items}
        parts.append(f'<button type="button" class="ctl" id="triage-refine" aria-expanded="false" '
                     f'aria-controls="triage-controls" hidden>{L("triage_filters")}</button>'
                     '<div class="triage-controls" id="triage-controls" hidden>')
        flagged_chapters = {p.chapter_num for p in flagged}
        if len(flagged_chapters) > 1:
            parts.append(f'<label>{L("chapter")} <select class="ctl" id="triage-chapter">'
                         f'<option value="">{L("triage_all")}</option>')
            parts.extend(f'<option value="{chapter.num}">{chapter.num}. {esc(chapter.title)}</option>'
                         for chapter in chapters if chapter.num in flagged_chapters)
            parts.append('</select></label>')
        if options:
            parts.append(f'<label>{L("triage_signal")} <select class="ctl" id="triage-signal">'
                         f'<option value="">{L("triage_all")}</option>')
            for group, values in (
                ("trigger", ("mixed", "switch", "mixed_switch", "sensitive", "boundary")),
                ("outside", ("outside_all", "outside_none", "outside_undetermined", "outside_unavailable")),
            ):
                if options.intersection(values):
                    parts.append(f'<optgroup label="{L("triage_" + group)}">')
                    parts.extend(f'<option value="{key}">{L("triage_" + key)}</option>' for key in values if key in options)
                    parts.append('</optgroup>')
            parts.append('</select></label>')
        levels = sorted({p.severity for p in flagged})
        if len(levels) > 1:
            parts.append(f'<label>{L("flags_stage")} <select class="ctl" id="triage-severity">'
                         f'<option value="">{L("triage_all")}</option>')
            parts.extend(f'<option value="{level}">{level} · {L(f"severity_{level}")}</option>' for level in levels)
            parts.append('</select></label>')
        if review_capable:
            parts.append(f'<label>{L("triage_status")} <select class="ctl" id="triage-status-filter" disabled>'
                         f'<option value="">{L("triage_all")}</option>')
            parts.extend(f'<option value="{status}">{L("triage_" + status)}</option>'
                         for status in ("pending", "unreviewed", "stale", "later", "kept", "changed"))
            parts.append('</select></label>')
        parts.append('</div><p class="triage-selection" id="triage-selection" hidden></p>'
                     '<div class="row triage-actions" hidden>'
                     f'<button type="button" class="ctl primary" id="triage-next">{L("triage_next")}</button>'
                     f'<button type="button" class="ctl" id="triage-reset" hidden>{L("triage_reset")}</button>'
                     + status_banner("triage-progress", css_class="ctl-note") + '</div>')
        parts.append(status_banner("triage-empty", L("triage_empty"), hidden=True))
    if review_capable:
        if not flagged:
            parts.append(status_banner("triage-progress", css_class="ctl-note"))
        parts.append(status_banner("triage-save-status"))
        parts.append(f'<button type="button" class="ctl" id="triage-reload" hidden>{L("triage_reload")}</button>')
    if flagged:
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
            context_note = ""
            if p.mixed:
                outside = next(key for key in signals[idx] if key.startswith("outside_"))
                context_note = f'<p>{L("reading_tense_" + outside)}</p>'
            if "boundary" in signals[idx]:
                context_note += f'<p>{L("reading_tense_boundary_" + contexts[idx]["adjacency"])}</p>'
            priority = (f'<p class="ctl-note" id="tense-priority-p-{idx}">'
                        f'{L("reading_tense_priority_" + p.tense_priority)}</p>'
                        if p.tense_priority != "counts" else "")
            parts.append(
                f'<tr class="flag-row" data-review-line="{p.start_line}" '
                f'data-target="p-{idx}" data-flags="1" '
                f'data-triage-chapter="{p.chapter_num}" data-triage-severity="{p.severity}" '
                f'data-triage-signals="{" ".join(signals[idx])}" '
                f'data-review-sha="{paragraph_identity(p)["paragraph_sha256"]}">'
                f'<td>{badge(str(p.severity) + " · " + label(labels, f"severity_{p.severity}"), variant="", css_class=severity_class)}</td>'
                f"<td>{chapter_cell}</td>"
                f'<td class="num" id="triage-line-{idx}">{esc(line_label(labels, p))}</td>'
                f'<td class="flag-excerpt">{esc(excerpt)}{cue_note}{priority}'
                f'<details class="triage-reason"><summary>{L("reading_tense_" + p.tense_trigger if p.tense_trigger != "none" else "reading_tense_flag")}</summary>'
                f'<p id="tense-reason-p-{idx}">{esc(reason)}</p>{context_note}'
                '</details></td>'
            )
            parts.append(f'<td class="triage-read-cell"><button type="button" class="ctl" data-line="{p.start_line}" '
                         f'data-target="p-{idx}" data-flags="1" aria-describedby="triage-line-{idx}">{L("triage_read")}</button></td>')
            if review_capable:
                parts.append(
                    f'<td class="triage-decision-cell"><span class="ctl-note triage-saved-state">{L("triage_loading")}</span>'
                    '<div class="ctl-note triage-previous" hidden></div>'
                    f'<select class="ctl triage-choice" disabled aria-label="{L("triage_choose")} · {esc(line_label(labels, p))}">'
                    f'<option value="">{L("triage_choose")}</option>'
                    + "".join(f'<option value="{status}">{L("triage_" + status)}</option>'
                              for status in ("kept", "changed", "later"))
                    + f'</select><button type="button" class="ctl" data-triage-save aria-describedby="triage-line-{idx}" disabled>{L("triage_save")}</button></td>'
                )
            parts.append("</tr>")
        parts.append("</tbody></table></div>")
    else:
        parts.append(empty_state(label(labels, "flags_empty" if tense_available else "no_tense")))
        if has_pacing:
            parts.append(f'<a class="ctl ctl-sm" href="#pacing" data-jump="#pacing">{L("review_rhythm_action")}</a>')
    parts.append("</section>")
    return "".join(parts)
