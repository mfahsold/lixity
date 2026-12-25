"""Story and scene storyboard export to JSON Canvas 1.0 format."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from .research.canvas import CanvasEdge, CanvasNode, JSONCanvas


def _plateau_scene_ids(scenes_report: dict[str, Any], items: list[dict[str, Any]]) -> set[str]:
    id_order = [str(item.get("id") or f"{item.get('chapter', 1)}:{item.get('scene', idx + 1)}") for idx, item in enumerate(items)]
    pos_by_id = {scene_id: idx for idx, scene_id in enumerate(id_order)}
    flagged: set[str] = set()
    runs = list(scenes_report.get("pacing_plateaus") or ())
    tsum = scenes_report.get("transition_summary")
    if isinstance(tsum, dict):
        runs.extend(tsum.get("additive_runs") or ())
    for run in runs:
        s_idx = pos_by_id.get(str(run.get("start_id", "")))
        e_idx = pos_by_id.get(str(run.get("end_id", "")))
        if s_idx is not None and e_idx is not None and s_idx <= e_idx:
            flagged.update(id_order[s_idx : e_idx + 1])
    return flagged


def export_scenes_canvas(scenes_report: dict[str, Any]) -> JSONCanvas:
    """Generate a narrative storyboard canvas from a scenes report."""
    canvas = JSONCanvas()
    items = scenes_report.get("items", [])
    if not items:
        return canvas

    x_gap = 40
    y_gap = 60
    node_width = 280
    node_height = 200
    plateau_ids = _plateau_scene_ids(scenes_report, items)

    prev_node_id: str | None = None

    chapters: dict[int, list[dict[str, Any]]] = {}
    for item in items:
        chap_num = item.get("chapter", 1)
        chapters.setdefault(chap_num, []).append(item)

    for chap_num, chap_items in sorted(chapters.items()):
        row = chap_num - 1
        chap_title = chap_items[0].get("chapter_title") or f"Chapter {chap_num}"
        group_width = len(chap_items) * (node_width + x_gap) + 40
        group_node = CanvasNode(
            id=f"group-chapter-{chap_num}",
            type="group",
            x=20,
            y=row * (node_height + y_gap) + 20,
            width=group_width,
            height=node_height + 40,
            label=f"{chap_num}. {chap_title}" if chap_title != f"Chapter {chap_num}" else chap_title,
            color="6",  # Purple
        )
        canvas.nodes.append(group_node)

        for col, sc in enumerate(chap_items):
            scene_num = sc.get("scene", col + 1)
            scene_ref = str(sc.get("id") or f"{chap_num}:{scene_num}")
            sc_id = f"scene-{chap_num}-{scene_num}"
            x = 40 + col * (node_width + x_gap)
            y = row * (node_height + y_gap) + 40

            words = sc.get("words", 0)
            raw_features = sc.get("features")
            features: dict[str, Any] = raw_features if isinstance(raw_features, dict) else {}
            dialog_pct = sc.get("dialog_pct", features.get("dialog_pct", 0.0)) or 0.0
            asl = features.get("asl")
            status = sc.get("status", sc.get("group", ""))
            title = sc.get("scene_title") or sc.get("title") or f"Scene {scene_ref}"

            metrics_line = f"**Words:** {words} | **Dialog:** {dialog_pct:.0f}%"
            if asl is not None:
                metrics_line += f" | **ASL:** {float(asl):.1f}"

            text_lines = [f"### {title}", metrics_line]
            craft_bits: list[str] = []
            transition = sc.get("transition_cue")
            if transition and transition != "unavailable":
                craft_bits.append(f"Open: {transition}")
            dynamic = sc.get("scene_dynamic")
            if dynamic and dynamic != "insufficient_length":
                craft_bits.append(f"Turn: {dynamic}")
            exit_score = sc.get("exit_hook_score")
            exit_hook = sc.get("exit_hook_type")
            if exit_score is not None:
                hook_str = f"Hook: {exit_score}/3" + (f" ({exit_hook})" if exit_hook else "")
                craft_bits.append(hook_str)
            if craft_bits:
                text_lines.append(" · ".join(craft_bits))
            if sc.get("pov_characters"):
                text_lines.append(f"**POV:** {', '.join(sc['pov_characters'])}")
            if status:
                text_lines.append(f"**Register/Status:** {status}")
            if sc.get("summary"):
                text_lines.append(f"\n{sc['summary']}")

            if scene_ref in plateau_ids:
                color = "1"  # Red — inside pacing plateau or additive streak
            elif dynamic in {"accelerating", "dialogue_surge"}:
                color = "4"  # Green — active dynamic shift
            else:
                color = "2"  # Orange — steady / standard

            node = CanvasNode(
                id=sc_id,
                type="text",
                x=x,
                y=y,
                width=node_width,
                height=node_height - 20,
                text="\n".join(text_lines),
                color=color,
            )
            canvas.nodes.append(node)

            if prev_node_id:
                edge_label = "" if not transition or transition in {"direct", "unavailable"} else transition
                edge = CanvasEdge(
                    id=f"flow-{prev_node_id}-{sc_id}-{uuid4().hex[:6]}",
                    fromNode=prev_node_id,
                    toNode=sc_id,
                    fromSide="right" if col > 0 else "bottom",
                    toSide="left" if col > 0 else "top",
                    label=edge_label,
                )
                canvas.edges.append(edge)

            prev_node_id = sc_id

    return canvas
