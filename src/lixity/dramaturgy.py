"""Deterministic dramaturgical opening-connector and narrative-arc helpers.

All signals are descriptive lexical or positional indicators designed for human
editorial review. They never score literary quality or establish plot causation.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

_CAUSAL_ADVERSATIVE_PATTERNS: dict[str, str] = {
    "en": (
        r"(?:and\s+(?:yet|still)|but|yet|however|nevertheless|nonetheless|instead|"
        r"because|since|therefore|thus|hence|consequently|despite|although|though|"
        r"even\s+though|unless|until|otherwise|rather\s+than)\b|^so\s*,"
    ),
    "de": (
        r"(?:aber|doch|jedoch|allerdings|dennoch|trotzdem|deshalb|deswegen|darum|"
        r"daher|folglich|weil|denn|obwohl|obgleich|stattdessen|wohingegen|hingegen|"
        r"dagegen|sonst)\b"
    ),
    "fr": (
        r"(?:mais|cependant|pourtant|toutefois|néanmoins|parce\s+que|puisque|"
        r"donc|ainsi|par\s+conséquent|malgré|bien\s+que|quoique|au\s+lieu\s+de|sinon)\b"
    ),
    "es": (
        r"(?:pero|sin\s+embargo|no\s+obstante|aunque|porque|puesto\s+que|ya\s+que|"
        r"por\s+(?:lo\s+tanto|eso)|en\s+cambio|a\s+pesar\s+de|sino)\b"
    ),
    "it": (
        r"(?:ma|però|tuttavia|eppure|nonostante|perché|poiché|quindi|dunque|"
        r"pertanto|invece|sebbene|benché|altrimenti)\b"
    ),
    "pt": (
        r"(?:mas|porém|contudo|todavia|entretanto|porque|pois|portanto|logo|"
        r"apesar\s+de|embora|em\s+vez\s+de|senão)\b"
    ),
    "nl": (
        r"(?:maar|echter|toch|desondanks|desalniettemin|hoewel|omdat|want|daarom|"
        r"daardoor|integendeel|in\s+plaats\s+van|anders|dus)\b"
    ),
}

_ADDITIVE_TEMPORAL_PATTERNS: dict[str, str] = {
    "en": (
        r"(?:and\s+then|then|next|later|afterwards?|meanwhile|eventually|finally|"
        r"shortly\s+after|soon\s+(?:after|afterwards)|in\s+the\s+meantime|"
        r"earlier\s+that\s+(?:morning|afternoon|evening|day)|"
        r"later\s+that\s+(?:morning|afternoon|evening|night|day)|"
        r"(?:\d+|two|three|four|five|six|seven|eight|ten|several|a\s+few)\s+"
        r"(?:minutes?|hours?|days?|weeks?|months?|years?)\s+(?:later|earlier)|"
        r"(?:hours|days|weeks|months|years)\s+later|"
        r"(?:the\s+)?(?:next|following)\s+(?:morning|afternoon|evening|night|day|week|month|year)|"
        r"that\s+(?:evening|night|morning)|"
        r"(?:at|by)\s+(?:dawn|morning|noon|dusk|nightfall|midnight))\b"
    ),
    "de": (
        r"(?:und\s+dann|dann|danach|anschließend|daraufhin|später|bald\s+darauf|"
        r"schließlich|unterdessen|währenddessen|inzwischen|zugleich|außerdem|als\s+nächstes|"
        r"am\s+(?:nächsten|folgenden|selben|selbigen)\s+(?:morgen|tag|abend|nachmittag)|"
        r"in\s+der\s+(?:nächsten|folgenden)\s+nacht|"
        r"(?:tags|abends|morgens|wenig|etwas|jahre|monate|wochen|tage|stunden)\s+(?:darauf|später)|"
        r"(?:\d+|zwei|drei|vier|fünf|sechs|sieben|acht|zehn|einige|mehrere)\s+"
        r"(?:minuten|stunden|tage|wochen|monate|jahre)\s+(?:später|zuvor|vorher)|"
        r"später\s+am\s+(?:abend|tag|morgen|nachmittag)|"
        r"bei\s+(?:tagesanbruch|einbruch\s+der\s+dunkelheit|sonnenaufgang|sonnenuntergang))\b"
    ),
    "fr": (
        r"(?:et\s+puis|puis|ensuite|plus\s+tard|après|peu\s+après|"
        r"pendant\s+ce\s+temps|entre-temps|le\s+lendemain|quelques\s+(?:heures|jours)\s+plus\s+tard|"
        r"finalement|de\s+plus)\b"
    ),
    "es": (
        r"(?:y\s+(?:luego|después|entonces)|luego|después|más\s+tarde|a\s+continuación|"
        r"mientras\s+tanto|al\s+día\s+siguiente|finalmente|además)\b"
    ),
    "it": (
        r"(?:e\s+poi|poi|dopo|in\s+seguito|più\s+tardi|nel\s+frattempo|frattanto|"
        r"il\s+giorno\s+dopo|infine|inoltre)\b"
    ),
    "pt": (
        r"(?:e\s+(?:depois|então)|depois|em\s+seguida|mais\s+tarde|logo\s+depois|"
        r"enquanto\s+isso|no\s+dia\s+seguinte|finalmente|além\s+disso)\b"
    ),
    "nl": (
        r"(?:en\s+toen|toen|daarna|vervolgens|later|kort\s+daarna|ondertussen|"
        r"intussen|uiteindelijk|bovendien|de\s+volgende\s+dag|(?:uren|dagen)\s+later)\b"
    ),
}

_CAUSAL_RES: dict[str, re.Pattern[str]] = {
    lang: re.compile(rf"^\s*(?:{pattern})", re.IGNORECASE | re.UNICODE)
    for lang, pattern in _CAUSAL_ADVERSATIVE_PATTERNS.items()
}
_ADDITIVE_RES: dict[str, re.Pattern[str]] = {
    lang: re.compile(rf"^\s*(?:{pattern})", re.IGNORECASE | re.UNICODE)
    for lang, pattern in _ADDITIVE_TEMPORAL_PATTERNS.items()
}

_LEADING_PUNCT_RE = re.compile(r'^[\s*_~`>\-\[\]()]+')


def classify_opening_connector(
    text: str,
    sentence_spans: Sequence[tuple[int, int]],
    quote_spans: Sequence[Any],
    language_key: str,
) -> str:
    """Classify the opening discourse connective of a scene's leading sentence.

    Returns ``causal_adversative``, ``additive_temporal``, ``direct``, or
    ``unavailable`` (for ``generic`` profiles or empty scenes). Quoted scene
    openings count as ``direct`` entry rather than scanning dialogue tags.
    """
    if language_key not in _CAUSAL_RES or not text or not sentence_spans:
        return "unavailable"
    first_bounds = sentence_spans[0]
    start, end = first_bounds
    if start >= end:
        return "unavailable"
    if any(start < span.end and span.start < end for span in quote_spans):
        return "direct"
    lead = _LEADING_PUNCT_RE.sub("", text[start:end].strip())
    if not lead:
        return "unavailable"
    if _CAUSAL_RES[language_key].match(lead):
        return "causal_adversative"
    if _ADDITIVE_RES[language_key].match(lead):
        return "additive_temporal"
    return "direct"


def summarize_transitions(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize scene opening connectors and locate runs of >=3 additive openings."""
    counts = {
        "causal_adversative": 0,
        "additive_temporal": 0,
        "direct": 0,
        "unavailable": 0,
    }
    for item in items:
        cue = str(item.get("transition_cue") or "unavailable")
        if cue in counts:
            counts[cue] += 1
        else:
            counts["unavailable"] += 1

    runs: list[dict[str, Any]] = []
    idx = 0
    n = len(items)
    while idx < n:
        if items[idx].get("transition_cue") == "additive_temporal":
            end = idx + 1
            while end < n and items[end].get("transition_cue") == "additive_temporal":
                end += 1
            if end - idx >= 3:
                runs.append({
                    "start_id": items[idx]["id"],
                    "end_id": items[end - 1]["id"],
                    "scene_count": end - idx,
                })
            idx = end
        else:
            idx += 1

    available = any(counts[key] > 0 for key in ("causal_adversative", "additive_temporal", "direct"))
    return {
        "available": available,
        "total": n,
        **counts,
        "additive_runs": runs,
    }


def _partition_quarters(items: Sequence[Mapping[str, Any]]) -> list[Sequence[Mapping[str, Any]]]:
    """Split >=4 items into 4 contiguous word-balanced quarters with >=1 scene each."""
    n = len(items)
    if n < 4:
        return []
    cumulative: list[int] = []
    running = 0
    for item in items:
        running += max(1, int(item.get("words") or 0))
        cumulative.append(running)
    total = cumulative[-1]
    splits: list[int] = []
    prev = 0
    for q in range(1, 4):
        target = total * (q / 4.0)
        low = prev + 1
        high = n - (4 - q)
        best_idx = min(range(low, high + 1), key=lambda idx: (abs(cumulative[idx - 1] - target), idx))
        splits.append(best_idx)
        prev = best_idx
    b1, b2, b3 = splits
    return [items[:b1], items[b1:b2], items[b2:b3], items[b3:]]


def _weighted_mean(chunk: Sequence[Mapping[str, Any]], extractor: Any) -> float | None:
    num = 0.0
    den = 0
    for item in chunk:
        val = extractor(item)
        words = int(item.get("words") or 0)
        if val is not None and words > 0:
            num += float(val) * words
            den += words
    return round(num / den, 2) if den else None


def scene_cue_value(item: Mapping[str, Any], key: str) -> float | None:
    """Respect the capability marker for numeric scene cue summaries."""
    if key in item.get("data_support", {}).get("unavailable_cues", ()):
        return None
    value = item.get(key)
    return float(value) if value is not None else None


def compute_story_arc(
    items: Sequence[Mapping[str, Any]],
    *,
    plateaus: Sequence[Mapping[str, Any]] = (),
    additive_runs: Sequence[Mapping[str, Any]] = (),
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Compute descriptive 4-quarter structural summaries and non-prescriptive prompts."""
    flagged_ids: set[str] = set()
    id_order = [str(item["id"]) for item in items]
    pos_by_id = {scene_id: idx for idx, scene_id in enumerate(id_order)}
    for run in (*plateaus, *additive_runs):
        s_idx = pos_by_id.get(str(run.get("start_id", "")))
        e_idx = pos_by_id.get(str(run.get("end_id", "")))
        if s_idx is not None and e_idx is not None and s_idx <= e_idx:
            flagged_ids.update(id_order[s_idx : e_idx + 1])

    quarters_out: list[dict[str, Any]] = []
    buckets = _partition_quarters(items)
    for idx, bucket in enumerate(buckets, 1):
        words = sum(int(item.get("words") or 0) for item in bucket)
        hook_scores = [int(item["exit_hook_score"]) for item in bucket if item.get("exit_hook_score") is not None]
        mean_hook = round(sum(hook_scores) / len(hook_scores), 2) if hook_scores else None
        plateau_count = sum(1 for item in bucket if item["id"] in flagged_ids)
        focus = next((item["id"] for item in bucket if item["id"] in flagged_ids), bucket[0]["id"])
        quarters_out.append({
            "quarter": f"q{idx}",
            "start_id": bucket[0]["id"],
            "end_id": bucket[-1]["id"],
            "start_chapter": int(bucket[0]["chapter"]),
            "end_chapter": int(bucket[-1]["chapter"]),
            "scene_count": len(bucket),
            "words": words,
            "mean_asl": _weighted_mean(bucket, lambda it: it.get("features", {}).get("asl")),
            "dialogue_pct": _weighted_mean(bucket, lambda it: it.get("features", {}).get("dialog_pct")),
            "mean_exit_hook_score": mean_hook,
            "causal_adversative": sum(1 for it in bucket if it.get("transition_cue") == "causal_adversative"),
            "additive_temporal": sum(1 for it in bucket if it.get("transition_cue") == "additive_temporal"),
            "direct": sum(1 for it in bucket if it.get("transition_cue") == "direct"),
            "accelerating_scenes": sum(1 for it in bucket if it.get("scene_dynamic") == "accelerating"),
            "decelerating_scenes": sum(1 for it in bucket if it.get("scene_dynamic") == "decelerating"),
            "dialogue_surge_scenes": sum(1 for it in bucket if it.get("scene_dynamic") == "dialogue_surge"),
            "steady_scenes": sum(1 for it in bucket if it.get("scene_dynamic") == "steady"),
            "plateau_scenes": plateau_count,
            "mean_filter_per_1000": _weighted_mean(bucket, lambda it: scene_cue_value(it, "filter_per_1000")),
            "mean_sensory_per_1000": _weighted_mean(bucket, lambda it: scene_cue_value(it, "sensory_per_1000")),
            "focus_scene_id": focus,
        })

    questions: list[dict[str, Any]] = []
    by_id = {str(item["id"]): item for item in items}

    for plateau in plateaus[:2]:
        anchor = str(plateau.get("start_id", ""))
        item = by_id.get(anchor)
        if item is not None:
            questions.append({
                "kind": "plateau_run",
                "anchor_id": anchor,
                "start_id": anchor,
                "end_id": str(plateau.get("end_id", anchor)),
                "chapter": int(item["chapter"]),
                "values": {
                    "count": int(plateau.get("scene_count", 0)),
                    "mean_asl": plateau.get("mean_asl"),
                    "reason": str(plateau.get("reason", "flat_pacing")),
                },
            })

    for run in additive_runs[:2]:
        anchor = str(run.get("start_id", ""))
        item = by_id.get(anchor)
        if item is not None:
            questions.append({
                "kind": "additive_chain",
                "anchor_id": anchor,
                "start_id": anchor,
                "end_id": str(run.get("end_id", anchor)),
                "chapter": int(item["chapter"]),
                "values": {"count": int(run.get("scene_count", 0))},
            })

    if len(quarters_out) == 4:
        edge_hooks = [
            float(q["mean_exit_hook_score"])
            for q in (quarters_out[0], quarters_out[3])
            if q["mean_exit_hook_score"] is not None
        ]
        if edge_hooks:
            edge_mean = sum(edge_hooks) / len(edge_hooks)
            for mid in (quarters_out[1], quarters_out[2]):
                hook = mid["mean_exit_hook_score"]
                if (
                    mid["scene_count"] >= 2
                    and hook is not None
                    and (edge_mean - hook) >= 0.5
                    and (mid["steady_scenes"] >= max(1, mid["scene_count"] // 2) or mid["plateau_scenes"] > 0)
                ):
                    questions.append({
                        "kind": "mid_momentum_dip",
                        "anchor_id": str(mid["focus_scene_id"]),
                        "start_id": str(mid["start_id"]),
                        "end_id": str(mid["end_id"]),
                        "chapter": int(mid["start_chapter"]),
                        "values": {
                            "quarter": mid["quarter"],
                            "hook": hook,
                            "edge_hook": round(edge_mean, 2),
                            "steady": int(mid["steady_scenes"]),
                            "count": int(mid["scene_count"]),
                        },
                    })
                    break

    filter_candidates = [
        item for item in items
        if int(item.get("words") or 0) >= 120
        and (filters := scene_cue_value(item, "filter_per_1000")) is not None
        and (sensory := scene_cue_value(item, "sensory_per_1000")) is not None
        and filters >= 15.0 and filters > sensory * 1.5
    ]
    if filter_candidates:
        top = max(
            filter_candidates,
            key=lambda it: (float(it["filter_per_1000"]) - float(it["sensory_per_1000"]), -pos_by_id[str(it["id"])]),
        )
        questions.append({
            "kind": "filter_heavy_scene",
            "anchor_id": str(top["id"]),
            "start_id": str(top["id"]),
            "end_id": str(top["id"]),
            "chapter": int(top["chapter"]),
            "values": {
                "filter": round(float(top["filter_per_1000"]), 2),
                "sensory": round(float(top["sensory_per_1000"]), 2),
            },
        })

    return quarters_out, questions[:5]
