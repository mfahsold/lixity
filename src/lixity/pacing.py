"""Measure Markdown scene structure, sentence rhythm and chapter-ending cues.

Explicit dividers split scenes. Without dividers, chapters serve as scene
placeholders. Sentence length, staccato share, dialogue share and scene length
are descriptive proxies. Each of three cues adds one point to the chapter hook:
a short closing sentence, terminal question/exclamation/ellipsis punctuation,
and detected closing dialogue.

See docs/USAGE.md and docs/METHODS.md for settings, formulas and limits.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from functools import partial
from hashlib import sha256
from itertools import pairwise
from typing import Any

from .filter_cues import FilterMatcher
from .language import compile_word_pattern, resolve_language
from .markdown_parser import SCENE_BREAK_RE as SCENE_BREAK_RE
from .markdown_parser import split_chapters, split_scenes
from .models import (
    DEFAULT_HOOK_SHORT_SENTENCE,
    DEFAULT_MONOTONY_MIN_RUN,
    CorpusConfig,
)
from .quotation import QuotationAnalysis, scan_quotations
from .quotation_projection import QuotedProse, quoted_prose
from .sentences import SHORT_SENTENCE_MAX, split_prose_sentences
from .sticky import measure_function_words

HOOK_SHORT_SENTENCE = DEFAULT_HOOK_SHORT_SENTENCE

MONOTONY_MIN_RUN = DEFAULT_MONOTONY_MIN_RUN

# Minimum content-token length without a function-word lexicon.
COHESION_FALLBACK_MIN_LEN = 4

SPARKLINE_BARS = (" ", "▂", "▃", "▄", "▅", "▆", "▇", "█")
HOOK_TYPES: tuple[str, ...] = ("dialogue", "action", "reflection", "question", "unknown")
MAX_STICKY_ITEMS = 50
MEDIUM_SENTENCE_MAX = 20


def _percentile(sorted_vals: Sequence[int | float], q: float) -> float:
    """Linear-interpolated percentile on a non-empty sorted sequence."""
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = q * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return float(sorted_vals[lo]) * (1.0 - frac) + float(sorted_vals[hi]) * frac


def burstiness(values: Sequence[int | float]) -> float | None:
    """Finite-sample Goh-Barabási burstiness in ``[-1.0, 1.0]`` (Kim & Jo 2016).

    Uses sample SD ``s`` and ``r = s / mean`` with upper bound ``sqrt(n)``:
    ``B_n = (sqrt(n) * (r - 1)) / ((sqrt(n) - 2) * r + sqrt(n))``.
    Inputs must be finite and nonnegative. Returns ``None`` when fewer than
    two observations exist or all are zero.
    """
    if any(value < 0 or (not isinstance(value, int) and not math.isfinite(value)) for value in values):
        raise ValueError("Burstiness requires finite nonnegative observations")
    n = len(values)
    scale = max(values, default=0)
    if n < 2 or not scale:
        return None
    # The coefficient of variation is scale invariant. Normalization keeps
    # the mean and squared deviations in range at either float extreme.
    try:
        scaled = [value / scale for value in values]
    except OverflowError:
        # A float divided by an arbitrary-size int can overflow on conversion.
        scaled = [float(Fraction(value) / scale) for value in values]
    mean_val = math.fsum(scaled) / n
    sample_var = math.fsum((value - mean_val) ** 2 for value in scaled) / (n - 1)
    r = math.sqrt(sample_var) / mean_val
    root_n = math.sqrt(n)
    denom = (root_n - 2.0) * r + root_n
    b = root_n * (r - 1.0) / denom
    return max(-1.0, min(1.0, b))


def compute_rhythm_profile(
    sentence_lengths: Sequence[int],
    *,
    short_sentence_max: int = SHORT_SENTENCE_MAX,
    medium_sentence_max: int = MEDIUM_SENTENCE_MAX,
) -> dict[str, Any]:
    """Compute sentence-length dispersion (CV, IQR, burstiness) and Shannon bucket entropy.

    Non-prescriptive anti-flattening signal inspired by Li et al. (2026).
    Returns ``available: False`` with ``None`` metrics when fewer than 2 sentences
    are present.
    """
    n = len(sentence_lengths)
    if n < 2:
        return {
            "available": False,
            "sentences": n,
            "asl_cv": None,
            "asl_iqr": None,
            "burstiness": None,
            "length_entropy": None,
            "normalized_entropy": None,
            "bucket_shares": None,
        }
    mean_len = sum(sentence_lengths) / n
    var = sum((sl - mean_len) ** 2 for sl in sentence_lengths) / n
    cv = (math.sqrt(var) / mean_len) if mean_len > 0.0 else 0.0
    b = burstiness(sentence_lengths)

    ordered = sorted(sentence_lengths)
    iqr = _percentile(ordered, 0.75) - _percentile(ordered, 0.25)

    short_n = sum(1 for sl in sentence_lengths if sl <= short_sentence_max)
    med_n = sum(1 for sl in sentence_lengths if short_sentence_max < sl <= medium_sentence_max)
    long_n = n - short_n - med_n
    entropy = 0.0
    for count in (short_n, med_n, long_n):
        if count > 0:
            p = count / n
            entropy -= p * math.log2(p)
    max_entropy = math.log2(3.0)
    return {
        "available": True,
        "sentences": n,
        "asl_cv": round(cv, 4),
        "asl_iqr": round(iqr, 2),
        "burstiness": round(b, 4) if b is not None else None,
        "length_entropy": round(entropy, 4),
        "normalized_entropy": round(entropy / max_entropy, 4),
        "bucket_shares": {
            "short": round(short_n / n, 4),
            "medium": round(med_n / n, 4),
            "long": round(long_n / n, 4),
        },
    }

_REFLECTION_WORDS = (
    r"wonder(?:ed|s|ing)?|realized?|remember(?:ed|s)?|knew|know|believe[ds]?|seemed?|recalled?"
)
# English thought and perception forms belong to FilterMatcher. Searching for
# them again here would turn rejected nouns and disabled filters into hooks.
_EN_REFLECTION_CUE_RE = re.compile(rf"\b(?:{_REFLECTION_WORDS})\b", re.IGNORECASE)
_REFLECTION_CUE_RE = re.compile(
    rf"\b(?:{_REFLECTION_WORDS}|thought|think|felt|feel|dachte|fühlte|wusste|schien|"
    r"erinnerte|ahnte|glaubte|pensait|savait|sentait|pensaba|sabía|sentía|"
    r"pensava|sapeva|sentiva|dacht|voelde|wist)\b",
    re.IGNORECASE | re.UNICODE,
)


def classify_scene_hook(
    sentence: str,
    *,
    filter_verbs_re: re.Pattern[str] | FilterMatcher,
    dialogue_re: re.Pattern[str] | None = None,
    is_dialogue: bool | None = None,
) -> str:
    """Classify a scene entry or exit sentence into a heuristic hook category.

    Categories: ``dialogue``, ``question``, ``reflection``, ``action``, or
    ``unknown`` when empty. Deliberately deterministic and offline.
    """
    stripped = sentence.strip()
    if not stripped:
        return "unknown"
    if is_dialogue is None:
        quotation = scan_quotations(stripped, "generic", pattern=dialogue_re)
        is_dialogue = bool(quotation.spans)
        if not is_dialogue and quotation.unclear:
            return "unknown"
    if is_dialogue:
        return "dialogue"
    if stripped.rstrip("\"'»«“”\u2018\u2019)] \t").endswith("?"):
        return "question"
    english = isinstance(filter_verbs_re, FilterMatcher) and filter_verbs_re.language == "en"
    reflection = _EN_REFLECTION_CUE_RE if english else _REFLECTION_CUE_RE
    if filter_verbs_re.search(stripped) or reflection.search(stripped):
        return "reflection"
    return "action"


def compute_rolling_asl(sentence_lengths: list[int], window: int = 15) -> list[float]:
    """Calculate rolling average sentence length across sliding window of sentences."""
    if not sentence_lengths:
        return []
    n = len(sentence_lengths)
    if n <= window:
        return [round(sum(sentence_lengths) / n, 1)]
    current_sum = sum(sentence_lengths[:window])
    results = [round(current_sum / window, 1)]
    for i in range(window, n):
        current_sum += sentence_lengths[i] - sentence_lengths[i - window]
        results.append(round(current_sum / window, 1))
    return results


def condense_timeline(values: Sequence[float], target_points: int = 12) -> list[float]:
    """Sample or bin timeline to target_points for compact presentation."""
    if not values:
        return []
    if len(values) <= target_points:
        return [round(v, 1) for v in values]
    step = len(values) / target_points
    condensed: list[float] = []
    for i in range(target_points):
        start = int(i * step)
        end = int((i + 1) * step)
        chunk = values[start:max(start + 1, end)]
        condensed.append(round(sum(chunk) / len(chunk), 1))
    return condensed


def compute_sparkline(values: Sequence[float]) -> str:
    """Render a sequence of floats as an 8-level Unicode sparkline."""
    if not values:
        return ""
    v_min = min(values)
    v_max = max(values)
    if v_max == v_min:
        return SPARKLINE_BARS[3] * len(values)
    span = v_max - v_min
    bars: list[str] = []
    for val in values:
        idx = int((val - v_min) / span * 7.0)
        idx = max(0, min(7, idx))
        bars.append(SPARKLINE_BARS[idx])
    return "".join(bars)


@dataclass(frozen=True)
class SceneStats:
    """One scene inside a chapter."""

    index: int
    words: int
    sentences: int
    asl: float
    dialogue_pct: float
    staccato_pct: float
    sticky_sentences: int = 0
    sticky_sentence_pct: float = 0.0
    entry_hook_type: str = "unknown"
    exit_hook_type: str = "unknown"
    exit_hook_score: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "words": self.words,
            "sentences": self.sentences,
            "asl": round(self.asl, 2),
            "dialogue_pct": round(self.dialogue_pct, 2),
            "staccato_pct": round(self.staccato_pct, 2),
            "sticky_sentences": self.sticky_sentences,
            "sticky_sentence_pct": round(self.sticky_sentence_pct, 2),
            "entry_hook_type": self.entry_hook_type,
            "exit_hook_type": self.exit_hook_type,
            "exit_hook_score": self.exit_hook_score,
        }


@dataclass(frozen=True)
class ChapterPacing:
    """Scene structure, pacing signals and the closing hook of one chapter."""

    chapter_num: int
    title: str
    words: int
    scenes: int
    avg_scene_words: float
    asl: float
    dialogue_pct: float
    staccato_pct: float
    closing_sentence_words: int
    closing_terminal: str
    closing_is_dialogue: bool
    hook_score: int
    scene_list: list[SceneStats] = field(default_factory=list)
    repeated_start_runs: int = 0
    adjacent_sentence_pairs: int = 0
    sentence_overlap_pct: float = 0.0
    sentence_cv: float = 0.0
    pacing_sparkline: str = ""
    pacing_curve: list[float] = field(default_factory=list)
    sticky_sentences: int = 0
    sticky_sentence_pct: float = 0.0
    mean_glue_pct: float = 0.0
    rhythm_profile: dict[str, Any] = field(default_factory=lambda: compute_rhythm_profile([]))

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter_num": self.chapter_num,
            "title": self.title,
            "words": self.words,
            "scenes": self.scenes,
            "avg_scene_words": round(self.avg_scene_words, 2),
            "asl": round(self.asl, 2),
            "dialogue_pct": round(self.dialogue_pct, 2),
            "staccato_pct": round(self.staccato_pct, 2),
            "closing_sentence_words": self.closing_sentence_words,
            "closing_terminal": self.closing_terminal,
            "closing_is_dialogue": self.closing_is_dialogue,
            "hook_score": self.hook_score,
            "repeated_start_runs": self.repeated_start_runs,
            "adjacent_sentence_pairs": self.adjacent_sentence_pairs,
            "sentence_overlap_pct": round(self.sentence_overlap_pct, 2),
            "sentence_cv": round(self.sentence_cv, 2),
            "pacing_sparkline": self.pacing_sparkline,
            "pacing_curve": self.pacing_curve,
            "sticky_sentences": self.sticky_sentences,
            "sticky_sentence_pct": round(self.sticky_sentence_pct, 2),
            "mean_glue_pct": round(self.mean_glue_pct, 2),
            "rhythm_profile": self.rhythm_profile,
            "scene_list": [scene.to_dict() for scene in self.scene_list],
        }


@dataclass(frozen=True)
class PacingReport:
    """Corpus-level scene structure and pacing with per-chapter detail."""

    language: str
    chapters: int
    scenes: int
    explicit_scene_breaks: int
    avg_scene_words: float
    avg_chapter_scenes: float
    hook_score_mean: float
    fastest_chapter: int | None
    slowest_chapter: int | None
    chapter_list: list[ChapterPacing] = field(default_factory=list)
    repeated_start_runs: int = 0
    adjacent_sentence_pairs: int = 0
    sentence_overlap_pct: float = 0.0
    sticky_sentences: int = 0
    sticky_sentence_pct: float = 0.0
    mean_glue_pct: float = 0.0
    sticky_available: bool = True
    sticky_items: list[dict[str, Any]] = field(default_factory=list)
    rhythm_profile: dict[str, Any] = field(default_factory=lambda: compute_rhythm_profile([]))
    # Unrounded values over chapter sentences, independent of the project's short limit.
    reference_asl: float | None = None
    reference_short_pct: float | None = None
    _sticky_sentence_keys: tuple[str | None, ...] = field(default=(), repr=False, compare=False)

    @property
    def scenes_are_chapters(self) -> bool:
        """True when no explicit dividers were found (scenes ≡ chapters)."""
        return self.explicit_scene_breaks == 0 and self.chapters > 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "chapters": self.chapters,
            "scenes": self.scenes,
            "explicit_scene_breaks": self.explicit_scene_breaks,
            "scenes_are_chapters": self.scenes_are_chapters,
            "avg_scene_words": round(self.avg_scene_words, 2),
            "avg_chapter_scenes": round(self.avg_chapter_scenes, 2),
            "hook_score_mean": round(self.hook_score_mean, 2),
            "repeated_start_runs": self.repeated_start_runs,
            "adjacent_sentence_pairs": self.adjacent_sentence_pairs,
            "sentence_overlap_pct": round(self.sentence_overlap_pct, 2),
            "sticky_sentences": self.sticky_sentences,
            "sticky_sentence_pct": round(self.sticky_sentence_pct, 2),
            "mean_glue_pct": round(self.mean_glue_pct, 2),
            "sticky_available": self.sticky_available,
            "sticky_items": self.sticky_items,
            "rhythm_profile": self.rhythm_profile,
            "fastest_chapter": self.fastest_chapter,
            "slowest_chapter": self.slowest_chapter,
            "chapter_list": [chapter.to_dict() for chapter in self.chapter_list],
        }


_MeasuredSentence = tuple[tuple[int, int], list[str]]


def _measured_sentences(prose: QuotedProse, word_re: re.Pattern[str]) -> list[_MeasuredSentence]:
    """Use exactly the token-bearing sentences for both rhythm and closing cues."""
    return [
        (span, tokens) for span in prose.sentence_spans
        if (tokens := word_re.findall(prose.text[slice(*span)]))
    ]


def _scene_stats(
    scene: QuotedProse,
    index: int,
    chapter_num: int,
    word_re: re.Pattern[str],
    filter_verbs_re: FilterMatcher,
    function_words: frozenset[str],
    *,
    short_sentence_max: int = SHORT_SENTENCE_MAX,
    hook_short_sentence: int = HOOK_SHORT_SENTENCE,
    sticky_glue_pct: float,
    sticky_min_words: int,
    include_sticky_identity: bool = False,
    premeasured: tuple[int, int, list[_MeasuredSentence]] | None = None,
) -> tuple[SceneStats, list[float], list[dict[str, Any]]] | None:
    scene_text = scene.text
    if premeasured is None:
        words = len(word_re.findall(scene_text))
        if not words:
            return None
        dialogue_words = sum(scene.quoted_counts(word_re))
        measured = _measured_sentences(scene, word_re)
    else:
        words, dialogue_words, measured = premeasured
    sentence_lengths = [len(tokens) for _, tokens in measured]
    short = sum(1 for length in sentence_lengths if length <= short_sentence_max)

    glue_pcts: list[float] = []
    sticky_count = 0
    sticky_items: list[dict[str, Any]] = []
    if function_words:
        for span, words_in_sentence in measured:
            tokens = [word.lower() for word in words_in_sentence]
            measurement = measure_function_words(
                tokens, function_words, min_words=sticky_min_words, min_pct=sticky_glue_pct,
            )
            glue_pcts.append(measurement.pct)
            if measurement.sticky:
                sticky_count += 1
                item = {
                    "chapter_num": chapter_num,
                    "scene_index": index,
                    "words": measurement.words,
                    "glue_words": measurement.function_words,
                    "glue_pct": round(measurement.pct, 2),
                    "preview": scene_text[slice(*span)].strip()[:80],
                }
                if include_sticky_identity:
                    item["_sentence_key"] = sha256(scene_text[slice(*span)].strip().encode("utf-8")).hexdigest()
                sticky_items.append(item)

    entry_hook_type, exit_hook_type, exit_hook_score = scene_hooks(
        scene, [span for span, _ in measured], filter_verbs_re, word_re,
        hook_short_sentence, closing_words=sentence_lengths[-1] if measured else 0,
    )

    stats = SceneStats(
        index=index,
        words=words,
        sentences=len(measured),
        asl=(sum(sentence_lengths) / len(sentence_lengths)) if sentence_lengths else 0.0,
        dialogue_pct=(dialogue_words / words * 100.0) if words else 0.0,
        staccato_pct=(short / len(sentence_lengths) * 100.0) if sentence_lengths else 0.0,
        sticky_sentences=sticky_count,
        sticky_sentence_pct=(sticky_count / len(measured) * 100.0) if (measured and function_words) else 0.0,
        entry_hook_type=entry_hook_type,
        exit_hook_type=exit_hook_type,
        exit_hook_score=exit_hook_score,
    )
    return stats, glue_pcts, sticky_items


def _span_overlaps_quotation(bounds: tuple[int, int], quotation: QuotationAnalysis) -> bool:
    """Test whether the canonical prose range overlaps a recognized quote."""
    start, end = bounds
    return any(start < span.end and span.start < end for span in quotation.spans)


def _classify_span_hook(
    text: str, bounds: tuple[int, int], quotation: QuotationAnalysis,
    filter_verbs_re: FilterMatcher,
) -> str:
    """Classify a passage from the projected quote and uncertainty ranges."""
    start, end = bounds
    if start == end:
        return "unknown"
    in_quote = _span_overlaps_quotation(bounds, quotation)
    if not in_quote and any(start < b and a < end for a, b in quotation.unclear):
        return "unknown"
    return classify_scene_hook(text[start:end], is_dialogue=in_quote, filter_verbs_re=filter_verbs_re)


def scene_hooks(
    scene: QuotedProse, spans: Sequence[tuple[int, int]], filter_verbs_re: FilterMatcher,
    word_re: re.Pattern[str], hook_short_sentence: int, *, closing_words: int | None = None,
) -> tuple[str, str, int]:
    """Use the same token-bearing boundaries for scene reports and pacing."""
    if not spans:
        return "unknown", "unknown", 0
    entry = _classify_span_hook(scene.text, spans[0], scene.analysis, filter_verbs_re)
    exit_type = _classify_span_hook(scene.text, spans[-1], scene.analysis, filter_verbs_re)
    if closing_words is None:
        closing_words = len(word_re.findall(scene.text[slice(*spans[-1])]))
    score, _, _ = _closing_hook(scene, spans[-1], closing_words, hook_short_sentence)
    return entry, exit_type, score


def _closing_hook(
    prose: QuotedProse, span: tuple[int, int], words: int, hook_short_sentence: int,
) -> tuple[int, bool, str]:
    """Score only the closing sentence used by the rhythm measurements."""
    closing = prose.text[slice(*span)]
    is_dialogue = _span_overlaps_quotation(span, prose.analysis)
    terminal = closing.rstrip("\"'»«“”\u2018\u2019)]")[-1:] if closing else ""
    score = 0
    if words and words <= hook_short_sentence:
        score += 1
    if terminal in {"?", "!", "…"}:
        score += 1
    if is_dialogue:
        score += 1
    return score, is_dialogue, terminal


def _chapter_flow_stats(
    paragraphs: Sequence[str],
    word_re: re.Pattern[str],
    language_key: str,
    function_words: frozenset[str],
    *,
    monotony_min_run: int = MONOTONY_MIN_RUN,
) -> tuple[int, int, int]:
    """(repeated sentence-start runs, adjacent sentence pairs, linked sentence pairs)."""
    repeated_runs = 0
    adjacent_pairs = 0
    linked_pairs = 0
    has_function_lexicon = bool(function_words)
    for paragraph in paragraphs:
        sentences = [
            s
            for s in split_prose_sentences(paragraph, language_key)
            if word_re.search(s)
        ]
        if len(sentences) < 2:
            continue
        starts: list[str] = []
        content_sets: list[set[str]] = []
        for sentence in sentences:
            tokens = [w.lower() for w in word_re.findall(sentence)]
            if not tokens:
                continue
            starts.append(tokens[0])
            if has_function_lexicon:
                content = {
                    t for t in tokens if len(t) >= 2 and t not in function_words
                }
            else:
                content = {
                    t for t in tokens if len(t) >= COHESION_FALLBACK_MIN_LEN
                }
            content_sets.append(content)
        run_len = 1
        for prev_start, curr_start in pairwise(starts):
            if curr_start == prev_start:
                run_len += 1
            else:
                if run_len >= monotony_min_run:
                    repeated_runs += 1
                run_len = 1
        if run_len >= monotony_min_run:
            repeated_runs += 1
        for prev_set, curr_set in pairwise(content_sets):
            if prev_set and curr_set:
                adjacent_pairs += 1
                if prev_set & curr_set:
                    linked_pairs += 1
    return repeated_runs, adjacent_pairs, linked_pairs


def pacing_report(
    text: str, config: CorpusConfig | None = None, *, _include_sticky_identity: bool = False,
    _read_prose: Callable[[str], QuotedProse] | None = None,
    _chapters: Sequence[tuple[int, str, str]] | None = None,
) -> PacingReport:
    """Scene structure, pacing signals and chapter hooks (deterministic)."""
    config = config or CorpusConfig()
    resolved = resolve_language(config, sample_text=text)
    word_re = compile_word_pattern(resolved.word_regex)
    read_prose = _read_prose or partial(quoted_prose, config=config, language=resolved, chapter_body=True)
    filter_verbs_re = FilterMatcher(config, resolved)
    sticky_available = bool(resolved.function_words)

    chapter_list: list[ChapterPacing] = []
    total_scenes = 0
    total_scene_words = 0
    explicit_breaks = 0
    hook_scores: list[int] = []
    pace: dict[int, float] = {}
    total_repeated_runs = 0
    total_adjacent_pairs = 0
    total_linked_pairs = 0
    total_sticky_sentences = 0
    total_sentences = 0
    all_glue_pcts: list[float] = []
    all_sticky_items: list[dict[str, Any]] = []
    all_corpus_sentence_lengths: list[int] = []

    for number, title, body in (_chapters if _chapters is not None else split_chapters(text, config)):
        chapter = read_prose(body)
        clean = chapter.text
        words = len(word_re.findall(clean))
        if not words:
            continue
        dialogue_words = sum(chapter.quoted_counts(word_re))
        measured = _measured_sentences(chapter, word_re)
        raw_scenes, scene_breaks = split_scenes(body)
        explicit_breaks += scene_breaks
        scenes: list[SceneStats] = []
        chapter_glue_pcts: list[float] = []
        for index, scene_text in enumerate(raw_scenes, start=1):
            scene = read_prose(scene_text) if scene_breaks else chapter
            scene_result = _scene_stats(
                scene,
                index,
                number,
                word_re,
                filter_verbs_re,
                resolved.function_words,
                short_sentence_max=config.short_sentence_max,
                hook_short_sentence=config.hook_short_sentence,
                sticky_glue_pct=config.sticky_glue_pct,
                sticky_min_words=config.sticky_min_words,
                include_sticky_identity=_include_sticky_identity,
                # A chapter with a divider can have different token boundaries per scene.
                premeasured=(words, dialogue_words, measured) if not scene_breaks else None,
            )
            if scene_result is not None:
                stats, scene_glue_pcts, scene_sticky_items = scene_result
                scenes.append(stats)
                chapter_glue_pcts.extend(scene_glue_pcts)
                all_sticky_items.extend(scene_sticky_items)
        scene_words = sum(scene.words for scene in scenes)
        scene_sentences = sum(scene.sentences for scene in scenes)
        chapter_sticky = sum(scene.sticky_sentences for scene in scenes)
        chapter_sticky_pct = (
            (chapter_sticky / scene_sentences * 100.0)
            if (scene_sentences and sticky_available)
            else 0.0
        )
        chapter_mean_glue = (
            (sum(chapter_glue_pcts) / len(chapter_glue_pcts))
            if chapter_glue_pcts
            else 0.0
        )
        sentence_lengths = [len(tokens) for _, tokens in measured]
        short = sum(length <= config.short_sentence_max for length in sentence_lengths)
        asl = sum(sentence_lengths) / len(measured) if measured else 0.0
        staccato = short / len(measured) * 100.0 if measured else 0.0
        closing_span = measured[-1][0] if measured else (0, 0)
        closing_words = sentence_lengths[-1] if measured else 0
        hook, closing_is_dialogue, terminal = _closing_hook(
            chapter, closing_span, closing_words, config.hook_short_sentence,
        )
        repeated_runs, adjacent_pairs, linked_pairs = _chapter_flow_stats(
            chapter.parts,
            word_re,
            resolved.key,
            resolved.function_words,
            monotony_min_run=config.monotony_min_run,
        )
        overlap_pct = (linked_pairs / adjacent_pairs * 100.0) if adjacent_pairs else 0.0

        all_corpus_sentence_lengths.extend(sentence_lengths)
        chapter_rhythm = compute_rhythm_profile(
            sentence_lengths, short_sentence_max=config.short_sentence_max
        )
        if sentence_lengths:
            m = asl
            var = sum((sl - m) ** 2 for sl in sentence_lengths) / len(sentence_lengths)
            cv = (math.sqrt(var) / m) if m > 0.0 else 0.0
            window = min(15, max(3, len(sentence_lengths) // 3)) if len(sentence_lengths) >= 6 else len(sentence_lengths)
            rolling = compute_rolling_asl(sentence_lengths, window=window)
            pacing_curve = condense_timeline(rolling, target_points=12)
            sparkline = compute_sparkline(pacing_curve)
        else:
            cv = 0.0
            pacing_curve = []
            sparkline = ""

        chapter_list.append(
            ChapterPacing(
                chapter_num=number,
                title=title,
                words=words,
                scenes=len(scenes),
                avg_scene_words=(scene_words / len(scenes)) if scenes else 0.0,
                asl=asl,
                dialogue_pct=(dialogue_words / words * 100.0) if words else 0.0,
                staccato_pct=staccato,
                closing_sentence_words=closing_words,
                closing_terminal=terminal,
                closing_is_dialogue=closing_is_dialogue,
                hook_score=hook,
                scene_list=scenes,
                repeated_start_runs=repeated_runs,
                adjacent_sentence_pairs=adjacent_pairs,
                sentence_overlap_pct=overlap_pct,
                sentence_cv=cv,
                pacing_sparkline=sparkline,
                pacing_curve=pacing_curve,
                sticky_sentences=chapter_sticky,
                sticky_sentence_pct=chapter_sticky_pct,
                mean_glue_pct=chapter_mean_glue,
                rhythm_profile=chapter_rhythm,
            )
        )
        total_scenes += len(scenes)
        total_scene_words += scene_words
        hook_scores.append(hook)
        pace[number] = asl
        total_repeated_runs += repeated_runs
        total_adjacent_pairs += adjacent_pairs
        total_linked_pairs += linked_pairs
        total_sticky_sentences += chapter_sticky
        total_sentences += scene_sentences
        all_glue_pcts.extend(chapter_glue_pcts)

    fastest = min(pace, key=lambda key: pace[key]) if pace else None
    slowest = max(pace, key=lambda key: pace[key]) if pace else None
    all_sticky_items.sort(
        key=lambda item: (-item["glue_pct"], -item["words"], item["chapter_num"], item["scene_index"])
    )
    sticky_items = all_sticky_items[:MAX_STICKY_ITEMS]
    sticky_keys: list[str | None] = []
    if _include_sticky_identity:
        counts = Counter((item["chapter_num"], item["_sentence_key"]) for item in all_sticky_items)
        for item in sticky_items:
            key = item.pop("_sentence_key")
            sticky_keys.append(key if counts[item["chapter_num"], key] == 1 else None)
    n = len(all_corpus_sentence_lengths)
    return PacingReport(
        reference_asl=sum(all_corpus_sentence_lengths) / n if n else None,
        reference_short_pct=(
            sum(length <= SHORT_SENTENCE_MAX for length in all_corpus_sentence_lengths) / n * 100 if n else None
        ),
        language=resolved.key,
        chapters=len(chapter_list),
        scenes=total_scenes,
        explicit_scene_breaks=explicit_breaks,
        avg_scene_words=(total_scene_words / total_scenes) if total_scenes else 0.0,
        avg_chapter_scenes=(total_scenes / len(chapter_list)) if chapter_list else 0.0,
        hook_score_mean=(sum(hook_scores) / len(hook_scores)) if hook_scores else 0.0,
        fastest_chapter=fastest,
        slowest_chapter=slowest,
        chapter_list=chapter_list,
        repeated_start_runs=total_repeated_runs,
        adjacent_sentence_pairs=total_adjacent_pairs,
        sentence_overlap_pct=(
            (total_linked_pairs / total_adjacent_pairs * 100.0)
            if total_adjacent_pairs
            else 0.0
        ),
        sticky_sentences=total_sticky_sentences,
        sticky_sentence_pct=(
            (total_sticky_sentences / total_sentences * 100.0)
            if (total_sentences and sticky_available)
            else 0.0
        ),
        mean_glue_pct=(sum(all_glue_pcts) / len(all_glue_pcts)) if all_glue_pcts else 0.0,
        sticky_available=sticky_available,
        sticky_items=sticky_items,
        rhythm_profile=compute_rhythm_profile(
            all_corpus_sentence_lengths, short_sentence_max=config.short_sentence_max
        ),
        _sticky_sentence_keys=tuple(sticky_keys),
    )


def sentence_group_intervals(bounds: Sequence[int] | None) -> list[tuple[int, int | None] | None]:
    """Convert ascending word-count cutoffs into inclusive (min, max) sentence intervals."""
    if bounds is None:
        return []
    intervals: list[tuple[int, int | None] | None] = [(1, int(bounds[0]))]
    intervals.extend(
        (int(left) + 1, int(right)) if left < right else None
        for left, right in pairwise(bounds)
    )
    intervals.append((int(max(bounds)) + 1, None))
    return intervals
