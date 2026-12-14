"""Reusable editorial work-markers panel."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from ..markers import Marker
from ..style_profile import ChapterProfile
from .components import badge, empty_state, esc, label, panel_label, panel_start, table_wrap_start


def render_markers_panel(
    markers: Sequence[Marker] | None,
    chapters: Sequence[ChapterProfile],
    labels: Mapping[str, str] | None = None,
    controls: bool = False,
) -> str:
    """Renders the editor-visible work markers table panel.

    Markers keep their line while completed, so the table shows both states and
    the client-side filter starts on open work. Without JavaScript every row is
    visible; the explicit cleanup actions remain server-backed.
    """
    if markers is None:
        return ""

    L = panel_label(labels)
    open_count = sum(1 for marker in markers if marker.state == "open")
    done_count = len(markers) - open_count

    parts: list[str] = [panel_start("markers", labels, "markers", help_key="markers")]
    if markers:
        parts.append('<div class="marker-filters row" role="group" aria-label="' + esc(L("markers")) + '">')
        for state, count, pressed in (
            ("open", open_count, True), ("done", done_count, False), ("all", len(markers), False),
        ):
            parts.append(
                f'<button type="button" class="ctl ctl-sm" data-marker-filter="{state}" '
                f'aria-pressed="{str(pressed).lower()}">{esc(L("marker_filter_" + state))} ({count})</button>'
            )
        if controls and done_count:
            parts.append(
                f'<button type="button" class="ctl ctl-sm" data-marker-remove-done>'
                f'{esc(L("marker_remove_done"))}</button>'
            )
        parts.append("</div>")
        parts.append(table_wrap_start(label(labels, "markers")))
        parts.append("<thead><tr>")
        parts.append(
            f"<th scope=\"col\">{L('status')}</th><th scope=\"col\">{L('chapter')}</th>"
            f'<th scope="col" class="num">{L("line")}</th><th scope="col">{L("notes")}</th>'
        )
        if controls:
            parts.append(f'<th scope="col"><span class="sr-only">{L("actions")}</span></th>')
        parts.append("</tr></thead><tbody>")
        for m in markers:
            kind_label = label(labels, "marker_" + m.kind)
            state_label = label(labels, "marker_state_" + m.state)
            note = esc(str(m.note or "")) or "–"
            marker_chapter = next(
                (c for c in chapters if c.start_line <= m.line <= c.end_line), None
            )
            chapter_cell = (
                f"{L('chapter')} {marker_chapter.num} · {esc(marker_chapter.title)}"
                if marker_chapter is not None
                else "–"
            )
            state_cls = "marker-state-done" if m.state == "done" else "marker-state-open"
            parts.append(
                f'<tr class="row-link" data-line="{m.line}" data-marker-state="{m.state}">'
                f'<td><span class="marker-status">{badge(kind_label, variant="", css_class=f"marker-{m.kind}")}'
                f'<span class="marker-state {state_cls}">{esc(state_label)}</span></span></td>'
                f"<td>{chapter_cell}</td>"
                f'<td class="num"><button type="button" class="ctl ctl-sm" data-line="{m.line}">'
                f'{L("line")} {m.line}</button></td><td>{note}</td>'
            )
            if controls:
                if m.state == "open":
                    action = (
                        f'<button type="button" class="ctl" data-marker-resolve="{esc(m.id, quote=True)}">'
                        f"{L('marker_resolve')}</button>"
                    )
                else:
                    action = (
                        f'<button type="button" class="ctl" data-marker-reopen="{esc(m.id, quote=True)}">'
                        f"{L('marker_reopen')}</button>"
                    )
                action += (
                    f'<button type="button" class="ctl" data-marker-remove="{esc(m.id, quote=True)}">'
                    f"{L('marker_remove')}</button>"
                )
                parts.append(f'<td class="marker-actions">{action}</td>')
            parts.append("</tr>")
        parts.append("</tbody></table></div>")
    else:
        parts.append(empty_state(L("markers_empty")))
    parts.append("</section>")
    return "".join(parts)
