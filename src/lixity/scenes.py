"""Descriptive scene measurements and explicit manuscript register references."""

import re
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from hashlib import sha256
from typing import Any, TypedDict

from .analyzer import CorpusAnalyzer
from .diversity import MIN_TOKENS_LD
from .dramaturgy import classify_opening_connector, compute_story_arc, summarize_transitions
from .filter_cues import FilterMatcher
from .language import compile_word_pattern, unavailable_style_features
from .markdown_parser import split_chapters, split_scenes
from .math_core import mad, median
from .models import ChapterMetrics, CorpusConfig
from .pacing import HOOK_TYPES, scene_hooks
from .quotation import count_words_and_quoted_words
from .quotation_projection import QuotedProse, quoted_prose
from .registers import MAX_REGISTER_NAME_CHARS, target_position, validate_target_ranges
from .style_fingerprint import FEATURES, SENTENCE_DISTRIBUTION_FEATURES

_INTRA_SCENE_MIN_WORDS = 120
_INTRA_SCENE_MIN_SENTENCES = 2
_INTRA_SCENE_ASL_DELTA_WORDS = 2.5
_INTRA_SCENE_QUOTE_DELTA_PP = 15.0
_COHESION_MIN_WINDOW_WORDS = 10
_COHESION_DROP_THRESHOLD = 0.05


class SceneSettingsError(ValueError):
    """Scene settings are invalid or assignments no longer match the manuscript."""


_IMPLICIT_TIME_RE = re.compile(
    r"^\s*(?:"
    r"(?:the\s+(?:next|following)\s+(?:morning|afternoon|evening|night|day|week|month|year)|"
    r"next\s+(?:morning|afternoon|evening|night|day|week|month|year)|"
    r"(?:later|earlier)\s+that\s+(?:morning|afternoon|evening|night|day)|"
    r"(?:\d+|two|three|four|five|six|seven|eight|ten|several|a\s+few)\s+"
    r"(?:minutes?|hours?|days?|weeks?|months?|years?)\s+(?:later|earlier)|"
    r"(?:hours|days|weeks|months|years)\s+later|"
    r"by\s+(?:dawn|morning|noon|nightfall|midnight)|"
    r"at\s+(?:dawn|dusk|noon|midnight)|that\s+(?:evening|night|morning)|meanwhile)\b"
    r"|"
    r"(?:am\s+(?:nächsten|folgenden|selben|selbigen)\s+(?:morgen|tag|abend|nachmittag)|"
    r"in\s+der\s+(?:nächsten|folgenden)\s+nacht|"
    r"(?:tags|abends|morgens|wenig|etwas|jahre|monate|wochen|tage|stunden)\s+(?:darauf|später)|"
    r"(?:\d+|zwei|drei|vier|fünf|sechs|sieben|acht|zehn|einige|mehrere)\s+"
    r"(?:minuten|stunden|tage|wochen|monate|jahre)\s+(?:später|zuvor|vorher)|"
    r"später\s+am\s+(?:abend|tag|morgen|nachmittag)|"
    r"bei\s+(?:tagesanbruch|einbruch\s+der\s+dunkelheit|sonnenaufgang|sonnenuntergang)|"
    r"unterdessen|währenddessen)\b"
    r"|"
    r"(?:le\s+lendemain|plus\s+tard|quelques\s+(?:heures|jours)\s+plus\s+tard|pendant\s+ce\s+temps|"
    r"al\s+día\s+siguiente|más\s+tarde|mientras\s+tanto|"
    r"il\s+giorno\s+dopo|più\s+tardi|nel\s+frattempo|"
    r"no\s+dia\s+seguinte|mais\s+tarde|enquanto\s+isso|"
    r"de\s+volgende\s+dag|uren\s+later|dagen\s+later|ondertussen)\b"
    r")",
    re.IGNORECASE | re.UNICODE,
)

_IMPLICIT_PLACE_RE = re.compile(
    r"^\s*(?:"
    r"(?:back\s+(?:in|at|on|inside|outside)\s+|across\s+(?:town|the\s+(?:street|city|room|hall|valley|river))\b|"
    r"miles\s+away\b|far\s+away\b|meanwhile,\s+(?:in|at)\s+)"
    r"|"
    r"(?:zurück\s+(?:in|im|am|auf|bei)\s+|draußen\s+(?:vor|auf|im)\s+|"
    r"auf\s+der\s+anderen\s+seite\s+(?:der|des)\s+|"
    r"unterdessen\s+(?:in|im|am|auf)\s+|meilenweit\s+entfernt\b)"
    r"|"
    r"(?:de\s+retour\s+(?:à|au|dans)\s+|de\s+vuelta\s+(?:en|a)\s+|"
    r"di\s+ritorno\s+(?:a|in)\s+|de\s+volta\s+(?:a|ao|em)\s+|terug\s+(?:in|op|bij)\s+)"
    r")",
    re.IGNORECASE | re.UNICODE,
)

_NON_NAME_CAPS = frozenset({
    "The", "A", "An", "He", "She", "It", "They", "We", "You", "I", "His", "Her", "Their",
    "This", "That", "These", "Those", "There", "Here", "When", "While", "After", "Before",
    "Then", "Later", "Meanwhile", "Suddenly", "Finally", "However", "Although", "Because",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
    "Der", "Die", "Das", "Ein", "Eine", "Er", "Sie", "Es", "Wir", "Ihr", "Sein", "Seine",
    "Dies", "Diese", "Dieser", "Dort", "Hier", "Als", "Während", "Nachdem", "Bevor",
    "Dann", "Später", "Unterdessen", "Plötzlich", "Schließlich", "Jedoch", "Obwohl", "Weil",
    "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag",
    "Januar", "Februar", "März", "Juni", "Juli", "Oktober", "Dezember",
    "Le", "La", "Les", "Un", "Une", "Il", "Elle", "Ils", "Elles", "Nous", "Vous",
    "El", "Los", "Las", "Ella", "Lo", "Noi", "Voi", "De", "Het", "Een", "Hij", "Zij",
})

_CAP_TOKEN_RE = re.compile(r"\b([A-ZÄÖÜ][a-zäöüßéèêàáíóúñç]{2,})\b")
_DE_ARTICLE_BEFORE_RE = re.compile(
    r"\b(?:der|die|das|den|dem|des|ein|eine|einen|einem|einer|eines|im|am|zum|zur|vom|beim)\s+$",
    re.IGNORECASE,
)


def _chapter_recurring_names(
    paragraphs: Sequence[str],
    *,
    language_key: str = "en",
    configured_names: Sequence[str] | None = None,
) -> set[str]:
    """Identify recurring capitalized proper-name candidates within a chapter."""
    if configured_names:
        return {name for name in configured_names if name}
    if language_key == "de":
        return set()
    counts: dict[str, int] = {}
    for para in paragraphs:
        seen_in_para: set[str] = set()
        for match in _CAP_TOKEN_RE.finditer(para):
            tok = match.group(1)
            if tok in _NON_NAME_CAPS:
                continue
            prefix = para[max(0, match.start() - 12):match.start()]
            if _DE_ARTICLE_BEFORE_RE.search(prefix):
                continue
            seen_in_para.add(tok)
        for tok in seen_in_para:
            counts[tok] = counts.get(tok, 0) + 1
    return {tok for tok, cnt in counts.items() if cnt >= 2}


def _para_names(para: str, recurring: set[str]) -> set[str]:
    if not recurring:
        return set()
    return {m.group(1) for m in _CAP_TOKEN_RE.finditer(para) if m.group(1) in recurring}


def _paragraph_content_words(
    paragraph: str,
    word_re: re.Pattern[str],
    blacklist: frozenset[str],
) -> set[str]:
    """Collect lowercase non-function content tokens in one paragraph."""
    words: set[str] = set()
    for tok in word_re.findall(paragraph):
        low = str(tok).lower()
        if len(low) >= 3 and low not in blacklist:
            words.add(low)
    return words


def _detect_implicit_breaks(
    chapter_num: int,
    scene_index: int,
    paragraphs: Sequence[str],
    para_offset: int,
    recurring_names: set[str],
    word_re: re.Pattern[str],
    content_blacklist: frozenset[str],
) -> tuple[list[dict[str, Any]], int]:
    """Detect time, place, character, and lexical-cohesion discontinuities inside a scene."""
    if len(paragraphs) < 2:
        return [], para_offset + len(paragraphs)

    # Each boundary compares up to two paragraphs on either side. Reuse
    # the token sets as the window advances and leave the scene edges empty.
    paragraph_words = (_paragraph_content_words(para, word_re, content_blacklist) for para in paragraphs)
    edge: set[str] = set()
    older, previous, current = edge, next(paragraph_words), next(paragraph_words)
    prev_names = _para_names(paragraphs[0], recurring_names)
    breaks: list[dict[str, Any]] = []
    for idx in range(1, len(paragraphs)):
        curr_para = paragraphs[idx]
        cues: list[str] = []
        if _IMPLICIT_TIME_RE.search(curr_para):
            cues.append("time")
        if _IMPLICIT_PLACE_RE.search(curr_para):
            cues.append("place")
        curr_names = _para_names(curr_para, recurring_names)
        if prev_names and curr_names and prev_names.isdisjoint(curr_names):
            head_names = _para_names(curr_para[:60], recurring_names)
            if head_names:
                cues.append("character")
        prev_names = curr_names

        following = next(paragraph_words, edge)
        prev_words = older | previous
        curr_words = current | following
        older, previous, current = previous, current, following
        common = len(prev_words & curr_words)
        union_size = len(prev_words) + len(curr_words) - common
        cohesion_sim = round(common / union_size, 4) if union_size else 0.0
        if (
            len(prev_words) >= _COHESION_MIN_WINDOW_WORDS
            and len(curr_words) >= _COHESION_MIN_WINDOW_WORDS
            and cohesion_sim <= _COHESION_DROP_THRESHOLD
        ):
            cues.append("cohesion_drop")

        if cues:
            breaks.append({
                "chapter": chapter_num,
                "scene": scene_index,
                "paragraph_index": para_offset + idx + 1,
                "cue_type": "+".join(cues),
                "cohesion_similarity": cohesion_sim,
                "snippet": curr_para.strip()[:100],
            })
    return breaks, para_offset + len(paragraphs)


class _SceneHalf(TypedDict):
    words: int
    sentences: int
    quote_words: int


class _WithinScene(TypedDict):
    first: _SceneHalf
    second: _SceneHalf


def _intra_scene_dynamics(
    projection: QuotedProse,
    scene_sentences: Sequence[tuple[int, int]],
    words: int,
    word_re: re.Pattern[str],
) -> tuple[float | None, float | None, str, _WithinScene | None]:
    """Subtract first-half ASL and quoted-word share from second-half values."""
    if words < _INTRA_SCENE_MIN_WORDS or len(scene_sentences) < _INTRA_SCENE_MIN_SENTENCES:
        return None, None, "insufficient_length", None
    mid = len(scene_sentences) // 2
    first_half = scene_sentences[:mid]
    second_half = scene_sentences[mid:]

    def _half_stats(sents: Sequence[tuple[int, int]]) -> _SceneHalf:
        total_w = dialogue_words = 0
        for start, end in sents:
            sentence = projection.text[start:end]
            counted, quoted = count_words_and_quoted_words(
                sentence, word_re, projection.slice_analysis(start, end).spans,
            )
            total_w += counted
            dialogue_words += quoted
        return {"words": total_w, "sentences": len(sents), "quote_words": dialogue_words}

    first = _half_stats(first_half)
    second = _half_stats(second_half)
    asl_shift = round(second["words"] / second["sentences"] - first["words"] / first["sentences"], 2)
    first_quote_pct = first["quote_words"] / first["words"] * 100.0
    second_quote_pct = second["quote_words"] / second["words"] * 100.0
    dialogue_shift = round(second_quote_pct - first_quote_pct, 2)

    if dialogue_shift >= _INTRA_SCENE_QUOTE_DELTA_PP:
        dynamic = "dialogue_surge"
    elif asl_shift <= -_INTRA_SCENE_ASL_DELTA_WORDS:
        dynamic = "accelerating"
    elif asl_shift >= _INTRA_SCENE_ASL_DELTA_WORDS:
        dynamic = "decelerating"
    else:
        dynamic = "steady"
    return asl_shift, dialogue_shift, dynamic, {"first": first, "second": second}


def _quote_blocks(scene: QuotedProse, word_re: re.Pattern[str], config: CorpusConfig) -> dict[str, int]:
    """Describe nonempty contiguous quote ranges using the scene's word membership."""
    lengths = scene.quoted_counts(word_re)
    short = sum(0 < length <= config.short_turn_max_words for length in lengths)
    medium = sum(config.short_turn_max_words < length < config.long_turn_min_words for length in lengths)
    long = sum(length >= config.long_turn_min_words for length in lengths)
    return {"short": short, "medium": medium, "long": long, "words": sum(lengths),
            "unresolved_ranges": len(scene.analysis.unclear)}


def _detect_pacing_plateaus(items: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Find runs of at least three scenes with low exit cues or similar ASL."""
    plateaus: list[dict[str, Any]] = []
    covered: set[int] = set()

    def _emit(run: Sequence[Mapping[str, Any]], reason: str) -> None:
        asls = [float(item["features"]["asl"]) for item in run if item["features"].get("asl") is not None]
        mean_asl = round(sum(asls) / len(asls), 2) if asls else None
        plateaus.append({
            "start_id": run[0]["id"],
            "end_id": run[-1]["id"],
            "scene_count": len(run),
            "mean_asl": mean_asl,
            "reason": reason,
        })

    idx = 0
    n = len(items)
    while idx < n:
        if items[idx]["exit_hook_score"] <= 1:
            end = idx + 1
            while end < n and items[end]["exit_hook_score"] <= 1:
                end += 1
            if end - idx >= 3:
                _emit(items[idx:end], "low_exit_hooks")
                covered.update(range(idx, end))
            idx = end
        else:
            idx += 1

    idx = 0
    while idx < n:
        if idx not in covered and items[idx]["scene_dynamic"] == "steady" and items[idx]["words"] >= _INTRA_SCENE_MIN_WORDS:
            end = idx + 1
            while (
                end < n
                and end not in covered
                and items[end]["scene_dynamic"] == "steady"
                and items[end]["words"] >= _INTRA_SCENE_MIN_WORDS
            ):
                end += 1
            if end - idx >= 3:
                asls = [float(item["features"]["asl"]) for item in items[idx:end] if item["features"].get("asl") is not None]
                if asls and (max(asls) - min(asls)) <= 1.5:
                    _emit(items[idx:end], "flat_pacing")
            idx = end
        else:
            idx += 1

    return plateaus


def scene_report_for_display(
    text: str, config: CorpusConfig, settings: Any = None, *,
    premeasured_chapters: Sequence[ChapterMetrics] | None = None,
    pov_by_chapter: Mapping[int, Sequence[str]] | None = None,
    _read_prose: Callable[[str], QuotedProse] | None = None,
    _chapters: Sequence[tuple[int, str, str]] | None = None,
) -> dict[str, Any]:
    """Return scene measurements or a displayable settings error.

    Reuse chapter measurements only for the same text and configuration.
    Explicit scenes are measured separately, without a cross-request cache.
    """
    try:
        return scene_report(
            text, config, settings,
            _premeasured_chapters=premeasured_chapters,
            pov_by_chapter=pov_by_chapter,
            _read_prose=_read_prose,
            _chapters=_chapters,
        )
    except ValueError as exc:
        return {"error": str(exc)}


def _settings(
    settings: Any,
) -> tuple[dict[str, str], dict[str, dict[str, list[float | None]]], set[str], dict[str, str]]:
    """Validate author-supplied targets; no genre prescriptions are built in."""
    if not isinstance(settings, Mapping) or set(settings) - {"assignments", "groups", "planned", "titles"}:
        raise ValueError("scene_analysis accepts only assignments, groups, planned and titles")
    assignments = settings.get("assignments", {})
    groups = settings.get("groups", {})
    raw_titles = settings.get("titles", {})
    if (
        not isinstance(assignments, Mapping)
        or not isinstance(groups, Mapping)
        or not isinstance(raw_titles, Mapping)
    ):
        raise ValueError("Scene assignments, groups and titles must be tables")
    targets: dict[str, dict[str, list[float | None]]] = {}
    fields = {f[0] for f in FEATURES}
    for name, group in groups.items():
        if not isinstance(name, str) or not name.strip() or len(name) > MAX_REGISTER_NAME_CHARS:
            raise ValueError(f"Register names must contain 1–{MAX_REGISTER_NAME_CHARS} characters")
        if not isinstance(group, Mapping) or set(group) - {"targets"}:
            raise ValueError("Each scene group accepts only a targets table")
        targets[name] = validate_target_ranges(group.get("targets", {}), fields)
    for identifier, group_name in assignments.items():
        if not isinstance(identifier, str) or not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", identifier):
            raise ValueError("Scene assignment keys must be chapter:scene numbers, for example 1:2")
        if not isinstance(group_name, str) or group_name not in targets:
            raise ValueError(f"Unknown register for scene {identifier}")
    titles: dict[str, str] = {}
    for identifier, title_text in raw_titles.items():
        if not isinstance(identifier, str) or not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", identifier):
            raise ValueError("Scene title keys must be chapter:scene numbers, for example 1:2")
        if not isinstance(title_text, str) or not title_text.strip():
            raise ValueError(f"Scene title for {identifier} must be a nonempty string")
        titles[identifier] = title_text.strip()
    planned = settings.get("planned", [])
    if (not isinstance(planned, list)
            or any(not isinstance(identifier, str) or identifier not in assignments for identifier in planned)
            or len(set(planned)) != len(planned)):
        raise ValueError("Planned scenes must be a unique list of scene assignment IDs")
    return dict(assignments), targets, set(planned), titles


def _record_edges(
    target: dict[str, list[tuple[int, int, int, str]]] | None, identifier: str,
    scene: QuotedProse, para_offset: int, first: tuple[int, int], last: tuple[int, int],
) -> None:
    """Map sentence spans across the double newlines in QuotedProse.text."""
    if target is None:
        return
    edges = []
    for start, end in (first, last):
        left = 0
        for local, prose in enumerate(scene.parts):
            right = left + len(prose)
            if left <= start < end <= right:
                ordinal = para_offset - len(scene.parts) + local
                edges.append((ordinal, start - left, end - left, scene.parts[local]))
                break
            left = right + 2
    if len(edges) == 2:
        target[identifier] = edges


def scene_report(
    text: str, config: CorpusConfig, settings: Any = None, *,
    _premeasured_chapters: Sequence[ChapterMetrics] | None = None,
    pov_by_chapter: Mapping[int, Sequence[str]] | None = None,
    _include_draft_evidence: bool = False,
    _passage_edges: dict[str, list[tuple[int, int, int, str]]] | None = None,
    _read_prose: Callable[[str], QuotedProse] | None = None,
    _chapters: Sequence[tuple[int, str, str]] | None = None,
) -> dict[str, Any]:
    """Use existing analysis features per pacing unit; never analyze sources.

    Standard errors reuse the core's approximate plug-ins. Zero plug-in errors
    are withheld: absent events or constant samples do not establish certainty.
    HD-D remains an exact 42-draw value on [0, 1], guarded below 100 tokens;
    no population uncertainty is estimated for it. Group medians and MAD are
    descriptive and include the measured scene, not external quality baselines.
    """
    try:
        assignments, targets, planned, titles = _settings({} if settings is None else settings)
    except ValueError as exc:
        raise SceneSettingsError(str(exc)) from exc
    analyzer = CorpusAnalyzer(config, sample_text=text)
    resolved = analyzer.lang
    unavailable = unavailable_style_features(resolved, config)
    missing_cues = [name + "_per_1000" for name in ("filter", "sensory")
                    if name + "_density" in unavailable]
    word_re = compile_word_pattern(resolved.word_regex)
    read_prose = _read_prose or partial(quoted_prose, config=config, language=resolved, chapter_body=True)
    content_blacklist = resolved.function_words | resolved.stopwords
    filter_verbs_re = FilterMatcher(config, resolved)
    measured_chapters = {chapter.num: chapter for chapter in (_premeasured_chapters or ())}
    items: list[dict[str, Any]] = []
    entry_counts = dict.fromkeys(HOOK_TYPES, 0)
    exit_counts = dict.fromkeys(HOOK_TYPES, 0)
    chapter_dividers: dict[int, int] = {}
    breaks = 0
    implicit_breaks: list[dict[str, Any]] = []
    for chapter_num, title, body in (_chapters if _chapters is not None else split_chapters(text, config)):
        chapter_prose = read_prose(body)
        recurring_names = _chapter_recurring_names(
            chapter_prose.parts,
            language_key=resolved.key,
        )
        parts, scene_breaks = split_scenes(body)
        chapter_dividers[chapter_num] = scene_breaks
        breaks += scene_breaks
        para_offset = 0
        for index, part in enumerate(parts, 1):
            scene = read_prose(part) if scene_breaks else chapter_prose
            part_breaks, para_offset = _detect_implicit_breaks(
                chapter_num, index, scene.parts, para_offset, recurring_names, word_re, content_blacklist
            )
            implicit_breaks.extend(part_breaks)
            measured = measured_chapters.get(chapter_num) if not scene_breaks else None
            if measured is None or measured.title != title:
                measured = analyzer.measure_unit(part, projection=scene)
            if measured is None or measured.words == 0:
                continue
            identifier = f"{chapter_num}:{index}"
            group = assignments.get(identifier)
            scene_heading = titles.get(identifier)
            if not scene_heading:
                for line in part.splitlines():
                    stripped = line.strip()
                    if not stripped:
                        continue
                    m = re.match(r"^#{1,6}\s+(.+?)(?:\s+#+)?$", stripped)
                    if m:
                        scene_heading = m.group(1).strip()
                    break
            if not scene_heading:
                scene_heading = title if not scene_breaks else f"{title} · {index}"
            features = {field: None if field in unavailable else getattr(measured, field)
                        for field, _, _ in FEATURES}
            if measured.sentences == 0:
                features["asl"] = None
                for field in SENTENCE_DISTRIBUTION_FEATURES:
                    features[field] = None
            if measured.sentences < 2:
                features["sentence_cv"] = None
            errors = {field: se for field, se in measured.style_se.items()
                      if se > 0 and features.get(field) is not None and measured.sentences > 1}
            comparisons = {}
            for field, bounds in targets.get(group or "", {}).items():
                value = features[field]
                position = target_position(value, bounds[0], bounds[1])
                comparisons[field] = {"lower": bounds[0], "upper": bounds[1], "position": position}
            scene_sentences = [
                (start, end) for start, end in scene.sentence_spans
                if word_re.search(scene.text[start:end])
            ]
            entry_hook_type, exit_hook_type, exit_hook_score = scene_hooks(
                scene, scene_sentences, filter_verbs_re, word_re, config.hook_short_sentence,
            )
            asl_shift, dialogue_shift, scene_dynamic, within_scene = _intra_scene_dynamics(
                scene, scene_sentences, measured.words, word_re,
            )
            transition_cue = classify_opening_connector(
                scene.text, scene_sentences, scene.analysis.spans, resolved.key,
            )
            entry_counts[entry_hook_type] = entry_counts.get(entry_hook_type, 0) + 1
            exit_counts[exit_hook_type] = exit_counts.get(exit_hook_type, 0) + 1
            item_dict: dict[str, Any] = {
                "id": identifier, "chapter": chapter_num, "chapter_title": title,
                "scene": index, "scene_title": scene_heading, "group": group, "words": measured.words,
                "sentences": measured.sentences, "features": features,
                "standard_errors": errors, "targets": comparisons,
                "entry_hook_type": entry_hook_type,
                "exit_hook_type": exit_hook_type,
                "exit_hook_score": exit_hook_score,
                "transition_cue": transition_cue,
                "asl_shift": asl_shift,
                "dialogue_shift": dialogue_shift,
                "scene_dynamic": scene_dynamic,
                "within_scene": within_scene,
                "quote_blocks": _quote_blocks(scene, word_re, config),
                "filter_per_1000": round(float(measured.filter_density), 2),
                "sensory_per_1000": round(float(measured.sensory_density), 2),
                "data_support": {"diversity_min_tokens": MIN_TOKENS_LD,
                                 "diversity_available": measured.words >= MIN_TOKENS_LD},
            }
            if missing_cues:
                # The two original summary fields remain numeric on the wire.
                item_dict["data_support"]["unavailable_cues"] = missing_cues.copy()
            if pov_by_chapter is not None:
                item_dict["pov_characters"] = list(pov_by_chapter.get(chapter_num, ()))
            if _include_draft_evidence:
                first = scene_sentences[0] if scene_sentences else (0, 0)
                last = scene_sentences[-1] if scene_sentences else (0, 0)
                _record_edges(_passage_edges, identifier, scene, para_offset, first, last)
                item_dict.update(
                    chapter_as_unit=not scene_breaks,
                    source_sha256=sha256(scene.text.encode("utf-8")).hexdigest(),
                    opening=scene.text[first[0]:first[1]],
                    closing=scene.text[slice(*last)],
                )
            items.append(item_dict)
    missing = assignments.keys() - {item["id"] for item in items}
    unplanned = missing - planned
    if unplanned:
        details = []
        for chapter in sorted({int(identifier.split(":")[0]) for identifier in unplanned}):
            if chapter not in chapter_dividers:
                details.append(f"Chapter {chapter} is not present in this manuscript.")
                continue
            identifiers = [item["id"] for item in items if item["chapter"] == chapter]
            count = len(identifiers)
            dividers = chapter_dividers[chapter]
            details.append(
                f"Chapter {chapter}: {count} measured scene{'s' if count != 1 else ''} "
                f"({', '.join(identifiers) or 'none'}); "
                f"{dividers} recognized scene divider{'s' if dividers != 1 else ''}."
            )
        raise SceneSettingsError(
            "Scene assignments no longer match this manuscript: " + ", ".join(sorted(unplanned))
            + "\n" + "\n".join(details)
            + "\nReview scene_analysis.assignments after merging or removing scenes. "
            "For unwritten scenes, explicitly list their assigned IDs in scene_analysis.planned. "
            "Review intended scene breaks: use a standalone --- or * * *. Blank lines do not split scenes."
        )
    baselines: dict[str, dict[str, Any]] = {}
    for group in targets:
        members = [item for item in items if item["group"] == group]
        baselines[group] = {}
        for field, _, _ in FEATURES:
            values = [item["features"][field] for item in members if item["features"][field] is not None]
            centre = median(values) if len(values) >= 2 else None
            baselines[group][field] = {
                "n": len(values), "median": centre,
                "mad": mad(values, centre) if centre is not None else None,
            }
    plateaus = _detect_pacing_plateaus(items)
    transition_summary = summarize_transitions(items)
    arc_quarters, arc_questions = compute_story_arc(
        items,
        plateaus=plateaus,
        additive_runs=transition_summary["additive_runs"],
    )
    report: dict[str, Any] = {"items": items, "baselines": baselines, "explicit_scene_breaks": breaks,
              "scenes_are_chapters": breaks == 0,
              "quote_block_limits": {"short_max_words": config.short_turn_max_words,
                                     "long_min_words": config.long_turn_min_words},
              "within_scene_limits": {"min_words": _INTRA_SCENE_MIN_WORDS, "min_sentences": _INTRA_SCENE_MIN_SENTENCES,
                                      "asl_delta_words": _INTRA_SCENE_ASL_DELTA_WORDS,
                                      "quote_delta_pp": _INTRA_SCENE_QUOTE_DELTA_PP},
              "hook_distribution": {"entry": entry_counts, "exit": exit_counts},
              "pacing_plateaus": plateaus,
              "transition_summary": transition_summary,
              "arc_quarters": arc_quarters,
              "arc_questions": arc_questions,
              "implicit_breaks": implicit_breaks,
              "baseline_scope": "explicit register assignments within this manuscript only",
              "uncertainty_scope": "approximate core standard errors; no validated reliability or quality score"}
    if planned:
        report["planned_items"] = [
            {"id": identifier, "chapter": int(identifier.split(":")[0]),
             "scene": int(identifier.split(":")[1]), "group": assignments[identifier], "state": "planned"}
            for identifier in sorted(missing & planned, key=lambda value: tuple(map(int, value.split(":"))))
        ]
    return report
