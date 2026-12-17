"""lixity.dialogue – dialogue and interaction structure of a manuscript.

Beyond the plain dialogue share (see ``CorpusMetrics.dialog_ratio``) this
module describes the *turn structure*: how often speech starts, how long the
turns are, how dialogue is distributed across chapters and paragraphs.

The report measures passages recognized by the shared quotation projection.
Each measured turn is one continuous quoted span. Character attribution is
calculated separately when the project supplies character names.
"""

from __future__ import annotations

import itertools
import math
import re
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
from statistics import median
from typing import Any

from .language import (
    ResolvedLanguage,
    compile_word_pattern,
    resolve_language,
)
from .markdown_parser import prose_paragraphs as prose_paragraphs
from .markdown_parser import split_chapters
from .models import (
    DEFAULT_DIALOGUE_PARAGRAPH_SHARE,
    DEFAULT_LONG_TURN_MIN_WORDS,
    DEFAULT_SHORT_TURN_MAX_WORDS,
    CorpusConfig,
)
from .quotation import (
    QuotationAnalysis,
    count_quoted_words,
    merge_quotation_spans,
    partition_quoted_words,
)
from .quotation_projection import QuotedProse, quoted_prose
from .sentences import split_prose_sentences

# A paragraph counts as dialogue paragraph when at least this share of its
# words sits inside quotation marks.
DIALOGUE_PARAGRAPH_SHARE = DEFAULT_DIALOGUE_PARAGRAPH_SHARE

# Shared length thresholds in counted words per recognized quoted span.
SHORT_TURN_MAX_WORDS = DEFAULT_SHORT_TURN_MAX_WORDS
LONG_TURN_MIN_WORDS = DEFAULT_LONG_TURN_MIN_WORDS

# Curated speech-attribution verbs per language for dialogue-tag density heuristics.
_DIALOGUE_TAG_VERBS: dict[str, str] = {
    "en": (
        r"\b(?:said|says|asked|asks|replied|replies|answered|answers|whispered|whispers|"
        r"murmured|murmurs|muttered|mutters|shouted|shouts|yelled|yells|called|calls|"
        r"cried|cries|laughed|laughs|sighed|sighs|snapped|snaps|added|adds|"
        r"continued|continues|explained|explains|insisted|insists|noted|notes|"
        r"told|tells|demanded|demands|groaned|groans|breathed|breathes)\b"
    ),
    "de": (
        r"\b(?:sagte|sagten|sagt|fragte|fragten|fragt|antwortete|antworteten|antwortet|"
        r"flüsterte|flüsterten|flüstert|murmelte|murmelten|murmelt|rief|riefen|ruft|"
        r"schrie|schrien|schreit|entgegnete|entgegneten|erwiderte|erwiderten|"
        r"meinte|meinten|lachte|lachten|seufzte|seufzten|brummte|brummten|"
        r"zischte|zischten|fügte|fuhr|knurrte|hauchte|stöhnte)\b"
    ),
    "fr": (
        r"\b(?:dit|dirent|demanda|demandèrent|répondit|répondirent|murmura|murmurèrent|"
        r"chuchota|chuchotèrent|cria|crièrent|lança|lancèrent|ajouta|ajoutèrent|"
        r"reprit|souffla|soupira|grommela)\b"
    ),
    "es": (
        r"\b(?:dijo|dijeron|preguntó|preguntaron|respondió|respondieron|contestó|contestaron|"
        r"susurró|susurraron|murmuró|murmuraron|gritó|gritaron|añadió|añadieron|"
        r"exclamó|exclamaron|replicó|replicaron|musitó|suspiró)\b"
    ),
    "it": (
        r"\b(?:disse|dissero|chiese|chiesero|rispose|risposero|sussurrò|sussurrarono|"
        r"mormorò|mormorarono|gridò|gridarono|aggiunse|aggiunsero|replicò|esclamò|sospirò)\b"
    ),
    "pt": (
        r"\b(?:disse|disseram|perguntou|perguntaram|respondeu|responderam|sussurrou|"
        r"murmurou|gritou|gritaram|acrescentou|acrescentaram|exclamou|replicou|suspirou)\b"
    ),
    "nl": (
        r"\b(?:zei|zeiden|zegt|vroeg|vroegen|vraagt|antwoordde|antwoordden|fluisterde|"
        r"fluisterden|mompelde|mompelden|riep|riepen|schreeuwde|voegde|zuchtte)\b"
    ),
}

_DIALOGUE_TAG_PATTERNS: dict[str, re.Pattern[str]] = {
    lang: re.compile(pattern, re.IGNORECASE | re.UNICODE)
    for lang, pattern in _DIALOGUE_TAG_VERBS.items()
}

_MANNER_ADVERB_REGEXES: dict[str, str] = {
    "en": r"\b[a-z]{3,}ly\b",
    "de": (
        r"\b(?:leise|laut|schnell|langsam|ruhig|nervös|wütend|zornig|sanft|hart|kalt|warm|"
        r"bitter|scharf|heftig|zaghaft|zögernd|flüsternd|lachend|seufzend|müde|traurig|"
        r"fröhlich|ernst|streng|freundlich|ungeduldig|geduldig|vorsichtig|hastig|barsch|"
        r"schroff|spöttisch|trocken|kühl|heiter|ängstlich|erleichtert|verzweifelt|"
        r"beiläufig|nachdenklich|entschlossen|energisch)\b"
    ),
    "fr": r"\b[a-zàâäéèêëîïôöùûüç]{3,}ment\b",
    "es": r"\b[a-záéíóúüñ]{3,}mente\b",
    "it": r"\b[a-zàèéìíîòóùú]{3,}mente\b",
    "pt": r"\b[a-záàâãéêíóôõúç]{3,}mente\b",
    "nl": (
        r"\b(?:zacht|zachtjes|luid|snel|langzaam|rustig|kalm|boos|kwaad|teder|hard|"
        r"koud|bitter|scherp|aarzelend|moe|verdrietig|vrolijk|ernstig|streng|vriendelijk|"
        r"ongeduldig|voorzichtig|haastig|kortaf|droog|koel|angstig|opgelucht|wanhopig|"
        r"peinzend|beslist)\b"
    ),
}

_MANNER_ADVERB_PATTERNS: dict[str, re.Pattern[str]] = {
    lang: re.compile(pattern, re.IGNORECASE | re.UNICODE)
    for lang, pattern in _MANNER_ADVERB_REGEXES.items()
}

_NON_MANNER_ADVERBS: dict[str, frozenset[str]] = {
    "en": frozenset({
        "only", "really", "early", "daily", "family", "reply", "rely", "apply",
        "supply", "ally", "belly", "jelly", "holy", "ugly", "likely", "lovely",
        "friendly", "lonely", "silly",
    }),
    "fr": frozenset({
        "moment", "comment", "seulement", "vraiment", "élément", "bâtiment",
        "vêtement", "sentiment", "document", "gouvernement", "mouvement",
        "appartement", "changement", "événement", "argument", "instrument",
        "monument", "serment", "jugement",
    }),
    "es": frozenset({"solamente", "realmente", "finalmente", "exactamente", "mente"}),
    "it": frozenset({"solamente", "veramente", "finalmente", "mente"}),
    "pt": frozenset({"somente", "realmente", "finalmente", "mente"}),
}


def dialogue_tag_pattern(language_key: str) -> re.Pattern[str] | None:
    """Return the compiled speech-attribution verb pattern for a language, if any."""
    return _DIALOGUE_TAG_PATTERNS.get(language_key)


MIN_CHARACTER_VOICE_TURNS = 3

_INDIRECT_SPEECH_REGEXES: dict[str, tuple[str, ...]] = {
    "en": (
        r"\b(?:said|told\s+\w+|asked|replied|answered|explained|claimed|insisted|"
        r"admitted|whispered|murmured|noted|added|thought|felt|knew|believed|"
        r"realized|wondered|remembered|suspected|hoped|feared|imagined|assumed|"
        r"supposed)\s+(?:that|whether|if)\b",
        r"\b(?:asked|wondered)\s+(?:why|how|when|where|who|what)\b",
    ),
    "de": (
        r"\b(?:sagte|sagten|erklärte|erklärten|behauptete|behaupteten|meinte|meinten|"
        r"betonte|betonten|erwiderte|erwiderten|antwortete|antworteten|fragte|fragten|"
        r"dachte|dachten|glaubte|glaubten|vermutete|vermuteten|hoffte|hofften|"
        r"fürchtete|fürchteten|ahnte|ahnten|wusste|wussten|überlegte|überlegten|"
        r"gestand|gestanden|versicherte|versicherten|berichtete|berichteten|"
        r"erzählte|erzählten)\s*,\s*(?:dass|daß|ob)\b",
        r"\b(?:er|sie|es|man)\s+(?:sei|habe|werde|könne|müsse|dürfe|wolle|solle)\b",
        r"\b(?:sagte|sagten|erklärte|erklärten|behauptete|behaupteten|meinte|meinten|"
        r"betonte|betonten|erwiderte|erwiderten|antwortete|antworteten|fragte|fragten|"
        r"dachte|dachten|glaubte|glaubten|vermutete|vermuteten|hoffte|hofften|"
        r"fürchtete|fürchteten|ahnte|ahnten|wusste|wussten|überlegte|überlegten|"
        r"gestand|gestanden|versicherte|versicherten|berichtete|berichteten|"
        r"erzählte|erzählten)\s*,\s*(?:er|sie|es|man)\s+"
        r"(?:wäre|hätte|würde|könnte|müsste|dürfte|wollte|sollte)\b",
    ),
    "fr": (
        r"\b(?:dit|déclara|affirma|répondit|expliqua|ajouta|demanda|pensa|crut|"
        r"sentit|sut|comprit|espéra|craignit)\s+(?:qu['’](?=\w)|(?:que|si)\b)",
    ),
    "es": (
        r"\b(?:dijo|declaró|afirmó|respondió|explicó|añadió|preguntó|pensó|creyó|"
        r"sintió|supo|comprendió|esperó|temió)\s+(?:que|si)\b",
    ),
    "it": (
        r"\b(?:disse|dichiarò|affermò|rispose|spiegò|aggiunse|chiese|pensò|credeva|"
        r"sentì|seppe|capì|sperò|temette)\s+(?:che|se)\b",
    ),
    "pt": (
        r"\b(?:disse|declarou|afirmou|respondeu|explicou|acrescentou|perguntou|"
        r"pensou|acreditou|sentiu|soube|compreendeu|esperou|temeu)\s+(?:que|se)\b",
    ),
    "nl": (
        r"\b(?:zei|verklaarde|beweerde|antwoordde|legde\s+uit|voegde\s+toe|vroeg|"
        r"dacht|geloofde|voelde|wist|begreep|hoopte|vreesde)\s+(?:dat|of)\b",
    ),
}

_INDIRECT_SPEECH_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    lang: tuple(re.compile(pat, re.IGNORECASE | re.UNICODE) for pat in pats)
    for lang, pats in _INDIRECT_SPEECH_REGEXES.items()
}


def indirect_speech_available(language_key: str) -> bool:
    """Return True when indirect speech / thought heuristics exist for the language."""
    return language_key in _INDIRECT_SPEECH_PATTERNS


def find_indirect_speech_spans(
    clean: str,
    quoted_spans: Sequence[tuple[int, int]],
    language_key: str,
) -> list[tuple[int, int]]:
    """Return sorted non-overlapping spans of indirect speech or thought outside quotes."""
    patterns = _INDIRECT_SPEECH_PATTERNS.get(language_key)
    if not patterns or not clean:
        return []
    candidates: list[tuple[int, int]] = []
    for pattern in patterns:
        for match in pattern.finditer(clean):
            start, end = match.span()
            if end > start and clean.find("\n\n", start, end) < 0 and not _overlaps_any(start, end, quoted_spans):
                candidates.append((start, end))
    candidates.sort()
    deduped: list[tuple[int, int]] = []
    for start, end in candidates:
        if deduped and start < deduped[-1][1]:
            continue
        deduped.append((start, end))
    return deduped


@dataclass(frozen=True)
class VoiceSeparation:
    """Comparison of spoken dialogue vs. narrative prose."""

    available: bool
    dialogue_words: int
    narrative_words: int
    dialogue_asl: float
    narrative_asl: float
    asl_delta: float | None
    dialogue_question_excl_pct: float
    narrative_question_excl_pct: float
    cosine_similarity: float | None
    separation_label: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "available": self.available,
            "dialogue_words": self.dialogue_words,
            "narrative_words": self.narrative_words,
            "dialogue_asl": round(self.dialogue_asl, 2),
            "narrative_asl": round(self.narrative_asl, 2),
            "asl_delta": round(self.asl_delta, 2) if self.asl_delta is not None else None,
            "dialogue_question_excl_pct": round(self.dialogue_question_excl_pct, 2),
            "narrative_question_excl_pct": round(self.narrative_question_excl_pct, 2),
            "cosine_similarity": (
                round(self.cosine_similarity, 4) if self.cosine_similarity is not None else None
            ),
            "separation_label": self.separation_label,
        }


def _empty_voice_separation() -> VoiceSeparation:
    return VoiceSeparation(
        available=False,
        dialogue_words=0,
        narrative_words=0,
        dialogue_asl=0.0,
        narrative_asl=0.0,
        asl_delta=None,
        dialogue_question_excl_pct=0.0,
        narrative_question_excl_pct=0.0,
        cosine_similarity=None,
        separation_label="unavailable",
    )


def _dialogue_details(report: DialogueChapter | DialogueReport) -> dict[str, Any]:
    """Keep turn, attribution and indirect speech rounding consistent at both scopes."""
    return {
        "short_turns": report.short_turns,
        "short_turn_pct": round(report.short_turn_pct, 2),
        "long_turns": report.long_turns,
        "dialogue_asl": round(report.dialogue_asl, 2),
        "narration_asl": round(report.narration_asl, 2),
        "asl_contrast": (
            round(report.asl_contrast, 2) if report.asl_contrast is not None else None
        ),
        "dialogue_tags": report.dialogue_tags,
        "dialogue_tag_pct": round(report.dialogue_tag_pct, 2),
        "dialogue_tags_per_1000": round(report.dialogue_tags_per_1000, 2),
        "dialogue_tag_available": report.dialogue_tag_available,
        "adverbial_tags": report.adverbial_tags,
        "adverbial_tag_pct": round(report.adverbial_tag_pct, 2),
        "adverbial_tag_available": report.adverbial_tag_available,
        "indirect_speech": report.indirect_speech,
        "indirect_speech_per_1000": round(report.indirect_speech_per_1000, 2),
        "indirect_speech_available": report.indirect_speech_available,
    }


@dataclass(frozen=True)
class _DialogueDetails:
    short_turns: int = 0
    short_turn_pct: float = 0.0
    long_turns: int = 0
    dialogue_asl: float = 0.0
    narration_asl: float = 0.0
    asl_contrast: float | None = None
    dialogue_tags: int = 0
    dialogue_tag_pct: float = 0.0
    dialogue_tags_per_1000: float = 0.0
    dialogue_tag_available: bool = True
    adverbial_tags: int = 0
    adverbial_tag_pct: float = 0.0
    adverbial_tag_available: bool = True
    indirect_speech: int = 0
    indirect_speech_per_1000: float = 0.0
    indirect_speech_available: bool = True


# Dataclasses collect base fields in reverse MRO. Keep the existing positional
# constructors by putting each scope's required fields before the shared defaults.
@dataclass(frozen=True)
class _ChapterCounts:
    chapter_num: int
    title: str
    turns: int
    turn_words: int
    dialogue_words: int
    words: int
    dialogue_pct: float
    avg_turn_words: float
    longest_turn_words: int
    dialogue_paragraphs: int
    paragraphs: int


@dataclass(frozen=True)
class DialogueChapter(_DialogueDetails, _ChapterCounts):
    """Turn structure of one chapter."""

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter_num": self.chapter_num,
            "title": self.title,
            "turns": self.turns,
            "turn_words": self.turn_words,
            "dialogue_words": self.dialogue_words,
            "words": self.words,
            "dialogue_pct": round(self.dialogue_pct, 2),
            "avg_turn_words": round(self.avg_turn_words, 2),
            "longest_turn_words": self.longest_turn_words,
            "dialogue_paragraphs": self.dialogue_paragraphs,
            "paragraphs": self.paragraphs,
            **_dialogue_details(self),
        }


@dataclass(frozen=True)
class _CorpusCounts:
    language: str
    turns: int
    turn_words: int
    dialogue_words: int
    words: int
    dialogue_pct: float
    avg_turn_words: float
    median_turn_words: float
    longest_turn_words: int
    turns_per_1000: float
    dialogue_paragraph_pct: float
    chapters: list[DialogueChapter] = field(default_factory=list)


@dataclass(frozen=True)
class DialogueReport(_DialogueDetails, _CorpusCounts):
    """Corpus-level dialogue structure with per-chapter detail."""

    voice_separation: VoiceSeparation = field(default_factory=_empty_voice_separation)

    def to_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "turns": self.turns,
            "turn_words": self.turn_words,
            "dialogue_words": self.dialogue_words,
            "words": self.words,
            "dialogue_pct": round(self.dialogue_pct, 2),
            "avg_turn_words": round(self.avg_turn_words, 2),
            "median_turn_words": round(self.median_turn_words, 2),
            "longest_turn_words": self.longest_turn_words,
            "turns_per_1000": round(self.turns_per_1000, 2),
            "dialogue_paragraph_pct": round(self.dialogue_paragraph_pct, 2),
            **_dialogue_details(self),
            "voice_separation": self.voice_separation.to_dict(),
            "chapters": [chapter.to_dict() for chapter in self.chapters],
        }

    def to_display_dict(self, config: CorpusConfig) -> dict[str, Any]:
        """Include the effective quotation lengths used by this report."""
        return {
            **self.to_dict(),
            "short_turn_max_words": config.short_turn_max_words,
            "long_turn_min_words": config.long_turn_min_words,
        }


def _tag_window_start(clean: str, start: int, ends: Sequence[int]) -> int:
    left = max(0, start - 50)
    boundary = clean.rfind("\n\n", max(0, left - 1), start)
    if boundary >= 0:
        left = boundary + 2
    previous = bisect_right(ends, start) - 1
    if previous >= 0:
        left = max(left, ends[previous])
    for sep in (".", "!", "?"):
        left = max(left, clean.rfind(sep, left, start) + 1)
    return left


def _tag_window_end(clean: str, end: int, starts: Sequence[int]) -> int:
    right = min(len(clean), end + 60)
    boundary = clean.find("\n\n", end, right + 1)
    if boundary >= 0:
        right = boundary
    following = bisect_left(starts, end)
    if following < len(starts):
        right = min(right, starts[following])
    for sep in (".", "!", "?"):
        pos = clean.find(sep, end, right)
        if pos >= 0:
            right = pos
    return right


def find_dialogue_tag_spans(
    clean: str,
    quoted_spans: Sequence[tuple[int, int]],
    tag_re: re.Pattern[str] | None,
    *,
    unclear_spans: Sequence[tuple[int, int]] = (),
) -> list[tuple[int, int]]:
    """Find unique speech tags near resolved quotes and outside uncertain ranges."""
    if tag_re is None or not quoted_spans:
        return []
    # Custom quote patterns can overlap, so ends need their own ordering.
    starts = sorted(start for start, _ in quoted_spans)
    ends = sorted(end for _, end in quoted_spans)
    seen_spans: set[tuple[int, int]] = set()
    for start, end in quoted_spans:
        after_end = _tag_window_end(clean, end, starts)
        match = tag_re.search(clean, end, after_end) if end < after_end else None
        if match is None:
            before_start = _tag_window_start(clean, start, ends)
            if before_start < start:
                match = tag_re.search(clean, before_start, start)
        if match is not None:
            seen_spans.add(match.span())
    return sorted((start, end) for start, end in seen_spans if not _overlaps_any(start, end, unclear_spans))


def _overlaps_any(start: int, end: int, spans: Sequence[tuple[int, int]]) -> bool:
    return any(start < q_end and end > q_start for q_start, q_end in spans)


def _count_adverbial_tags(
    clean: str,
    tag_spans: Sequence[tuple[int, int]],
    quoted_spans: Sequence[tuple[int, int]],
    language_key: str,
) -> int:
    """Count speech-attribution tags accompanied by a manner adverb outside quotes."""
    adverb_re = _MANNER_ADVERB_PATTERNS.get(language_key)
    if adverb_re is None or not tag_spans:
        return 0
    exclusions = _NON_MANNER_ADVERBS.get(language_key, frozenset())
    count = 0
    for tag_start, tag_end in tag_spans:
        para_start = clean.rfind("\n\n", 0, tag_start)
        para_start = 0 if para_start < 0 else para_start + 2
        para_end = clean.find("\n\n", tag_end)
        if para_end < 0:
            para_end = len(clean)
        win_start = max(para_start, tag_start - 35)
        win_end = min(para_end, tag_end + 35)
        # Clamp window so it does not cross quoted spans or sentence terminators.
        for q_start, q_end in quoted_spans:
            if q_end <= tag_start and q_end > win_start:
                win_start = q_end
            if q_start >= tag_end and q_start < win_end:
                win_end = q_start
        for sep in (".", "!", "?"):
            pos = clean.rfind(sep, win_start, tag_start)
            if pos >= 0 and pos + 1 > win_start:
                win_start = pos + 1
            pos = clean.find(sep, tag_end, win_end)
            if pos >= 0 and pos < win_end:
                win_end = pos
        for match in adverb_re.finditer(clean, win_start, win_end):
            if match.group(0).lower() in exclusions:
                continue
            if _overlaps_any(match.start(), match.end(), quoted_spans):
                continue
            count += 1
            break
    return count


def _is_question_or_excl(sentence: str) -> bool:
    stripped = sentence.strip().rstrip("\"'»«„“”\u201a\u2018\u2019)]")
    return stripped.endswith(("?", "!"))


def _cosine_similarity(left: Counter[str], right: Counter[str]) -> float | None:
    if not left or not right:
        return None
    norm_left = math.sqrt(sum(v * v for v in left.values()))
    norm_right = math.sqrt(sum(v * v for v in right.values()))
    if norm_left == 0.0 or norm_right == 0.0:
        return None
    dot = sum(v * right[k] for k, v in left.items() if k in right)
    return dot / (norm_left * norm_right)


@dataclass
class _TurnStats:
    turn_word_counts: list[int] = field(default_factory=list)
    dialogue_words: int = 0
    words: int = 0
    dialogue_paragraphs: int = 0
    paragraphs: int = 0
    dialogue_sentences: int = 0
    narration_words: int = 0
    narration_sentences: int = 0
    dialogue_tags: int = 0
    adverbial_tags: int = 0
    indirect_speech: int = 0
    dialogue_q_excl: int = 0
    narration_q_excl: int = 0
    dialogue_tokens: Counter[str] = field(default_factory=Counter)
    narration_tokens: Counter[str] = field(default_factory=Counter)

    def add(self, chapter: _TurnStats) -> None:
        self.turn_word_counts.extend(chapter.turn_word_counts)
        self.dialogue_words += chapter.dialogue_words
        self.words += chapter.words
        self.dialogue_paragraphs += chapter.dialogue_paragraphs
        self.paragraphs += chapter.paragraphs
        self.dialogue_sentences += chapter.dialogue_sentences
        self.narration_words += chapter.narration_words
        self.narration_sentences += chapter.narration_sentences
        self.dialogue_tags += chapter.dialogue_tags
        self.adverbial_tags += chapter.adverbial_tags
        self.indirect_speech += chapter.indirect_speech
        self.dialogue_q_excl += chapter.dialogue_q_excl
        self.narration_q_excl += chapter.narration_q_excl
        self.dialogue_tokens.update(chapter.dialogue_tokens)
        self.narration_tokens.update(chapter.narration_tokens)


def _outside_quotation_text(text: str, spans: Sequence[tuple[int, int]]) -> str:
    """Preserve the separation between distinct unquoted source fragments."""
    parts: list[str] = []
    cursor = 0
    for start, end in spans:
        parts.append(text[cursor:start])
        cursor = end
    parts.append(text[cursor:])
    return " ".join(parts)


def _narration_context(
    text: str, word_re: re.Pattern[str], quotation: QuotationAnalysis, outside: list[str],
) -> tuple[str, list[str]]:
    """Use only reliably unquoted ranges for the narration comparison."""
    excluded = quotation.quote_ranges
    if quotation.unclear:
        excluded = merge_quotation_spans((*excluded, *quotation.unclear))
        _, outside = partition_quoted_words(text, word_re, excluded)
    return _outside_quotation_text(text, excluded), [token.lower() for token in outside]


def _overlapping_turn_lengths(
    text: str, word_re: re.Pattern[str], quotation: QuotationAnalysis,
) -> list[int]:
    """Retain separate turn lengths for explicitly overlapping project matches."""
    group = 1 if word_re.groups else 0
    tokens = sorted(match.span(group) for match in word_re.finditer(text)
                    if match.end(group) > match.start(group))
    lengths = []
    for span in quotation.spans:
        first = bisect_left(tokens, (span.start, 0))
        after = bisect_left(tokens, (span.end, 0))
        lengths.append(sum(end <= span.end for _, end in tokens[first:after]))
    return lengths


def _count_dialogue_paragraphs(
    paragraphs: Sequence[str], quoted_spans: Sequence[tuple[int, int]],
    word_re: re.Pattern[str], dialogue_paragraph_share: float,
) -> int:
    dialogue_paragraphs = 0
    paragraph_start = 0
    first_span = 0
    for paragraph in paragraphs:
        paragraph_end = paragraph_start + len(paragraph)
        while first_span < len(quoted_spans) and quoted_spans[first_span][1] <= paragraph_start:
            first_span += 1
        paragraph_words = len(word_re.findall(paragraph))
        if paragraph_words:
            local_spans: list[tuple[int, int]] = []
            index = first_span
            while index < len(quoted_spans) and quoted_spans[index][0] < paragraph_end:
                start, end = quoted_spans[index]
                local_spans.append((max(0, start - paragraph_start), min(len(paragraph), end - paragraph_start)))
                index += 1
            quoted = count_quoted_words(paragraph, word_re, local_spans)
            if quoted / paragraph_words >= dialogue_paragraph_share:
                dialogue_paragraphs += 1
        paragraph_start = paragraph_end + 2  # separator inserted in clean
    return dialogue_paragraphs


def _turn_stats(
    projection: QuotedProse,
    config: CorpusConfig,
    word_re: re.Pattern[str],
    language: ResolvedLanguage,
    *,
    dialogue_paragraph_share: float = DIALOGUE_PARAGRAPH_SHARE,
) -> _TurnStats:
    paragraphs = projection.parts
    clean = projection.text
    quoted_spans = projection.analysis.quote_ranges
    turn_tokens, narration_token_list = partition_quoted_words(clean, word_re, quoted_spans)
    turn_word_counts = [len(tokens) for tokens in turn_tokens]
    dialogue_words = sum(turn_word_counts)
    if config.dialogue_regex is not None and len(projection.analysis.spans) > len(quoted_spans):
        turn_word_counts = _overlapping_turn_lengths(clean, word_re, projection.analysis)
    turn_word_counts.extend([0] * len(projection.analysis.empty_matches))
    dialogue_tokens: Counter[str] = Counter()
    dialogue_sentences = 0
    dialogue_q_excl = 0
    for (start, end), tokens in zip(quoted_spans, turn_tokens, strict=True):
        if tokens:
            match_text = clean[start:end]
            dialogue_tokens.update(token.lower() for token in tokens)
            sents = [
                s
                for s in split_prose_sentences(match_text, language.key)
                if word_re.search(s)
            ]
            if sents:
                dialogue_sentences += len(sents)
                dialogue_q_excl += sum(1 for s in sents if _is_question_or_excl(s))
            else:
                dialogue_sentences += 1
                if _is_question_or_excl(match_text):
                    dialogue_q_excl += 1
    words = dialogue_words + len(narration_token_list)
    narration_text, narration_token_list = _narration_context(
        clean, word_re, projection.analysis, narration_token_list,
    )
    narration_words = len(narration_token_list)
    narration_tokens: Counter[str] = Counter(narration_token_list)
    nar_sents = [
        s
        for s in split_prose_sentences(narration_text, language.key)
        if word_re.search(s)
    ]
    narration_sentences = max(1, len(nar_sents)) if narration_words > 0 else 0
    narration_q_excl = sum(1 for s in nar_sents if _is_question_or_excl(s)) if nar_sents else 0

    dialogue_tags = adverbial_tags = indirect_speech = 0
    for start, end in projection.regions:
        region = clean[start:end]
        quotation = projection.slice_analysis(start, end)
        region_spans = quotation.quote_ranges
        tag_spans = find_dialogue_tag_spans(
            region, region_spans, _DIALOGUE_TAG_PATTERNS.get(language.key),
            unclear_spans=quotation.unclear,
        )
        dialogue_tags += len(tag_spans)
        adverbial_tags += _count_adverbial_tags(region, tag_spans, region_spans, language.key)
        excluded = merge_quotation_spans((*region_spans, *quotation.unclear))
        indirect_speech += len(find_indirect_speech_spans(region, excluded, language.key))

    return _TurnStats(
        turn_word_counts=turn_word_counts,
        dialogue_words=dialogue_words,
        words=words,
        dialogue_paragraphs=_count_dialogue_paragraphs(paragraphs, quoted_spans, word_re, dialogue_paragraph_share),
        paragraphs=len(paragraphs),
        dialogue_sentences=dialogue_sentences,
        narration_words=narration_words,
        narration_sentences=narration_sentences,
        dialogue_tags=dialogue_tags,
        adverbial_tags=adverbial_tags,
        indirect_speech=indirect_speech,
        dialogue_q_excl=dialogue_q_excl,
        narration_q_excl=narration_q_excl,
        dialogue_tokens=dialogue_tokens,
        narration_tokens=narration_tokens,
    )


def _turn_details(stats: _TurnStats, config: CorpusConfig, language: str) -> _DialogueDetails:
    turns = len(stats.turn_word_counts)
    short = sum(1 for w in stats.turn_word_counts if 1 <= w <= config.short_turn_max_words)
    dialogue_asl = stats.dialogue_words / stats.dialogue_sentences if stats.dialogue_sentences else 0.0
    narration_asl = stats.narration_words / stats.narration_sentences if stats.narration_sentences else 0.0
    tags = language in _DIALOGUE_TAG_PATTERNS
    adverbial = tags and language in _MANNER_ADVERB_PATTERNS
    indirect = indirect_speech_available(language)
    return _DialogueDetails(
        short_turns=short,
        short_turn_pct=short / turns * 100.0 if turns else 0.0,
        long_turns=sum(1 for w in stats.turn_word_counts if w >= config.long_turn_min_words),
        dialogue_asl=dialogue_asl,
        narration_asl=narration_asl,
        asl_contrast=dialogue_asl - narration_asl if stats.dialogue_sentences and stats.narration_sentences else None,
        dialogue_tags=stats.dialogue_tags,
        dialogue_tag_pct=min(100.0, stats.dialogue_tags / turns * 100.0) if turns and tags else 0.0,
        dialogue_tags_per_1000=stats.dialogue_tags / stats.words * 1000.0 if stats.words and tags else 0.0,
        dialogue_tag_available=tags,
        adverbial_tags=stats.adverbial_tags,
        adverbial_tag_pct=(
            min(100.0, stats.adverbial_tags / stats.dialogue_tags * 100.0)
            if stats.dialogue_tags and adverbial else 0.0
        ),
        adverbial_tag_available=adverbial,
        indirect_speech=stats.indirect_speech,
        indirect_speech_per_1000=stats.indirect_speech / stats.words * 1000.0 if stats.words and indirect else 0.0,
        indirect_speech_available=indirect,
    )


def _voice_separation(stats: _TurnStats, details: _DialogueDetails) -> VoiceSeparation:
    vs_available = stats.dialogue_words > 0 and stats.narration_words > 0
    cosine_sim = _cosine_similarity(stats.dialogue_tokens, stats.narration_tokens) if vs_available else None
    if not vs_available or cosine_sim is None:
        sep_label = "unavailable"
    elif cosine_sim < 0.45 or (details.asl_contrast is not None and abs(details.asl_contrast) >= 6.0 and cosine_sim < 0.65):
        sep_label = "distinct"
    elif cosine_sim < 0.72:
        sep_label = "moderate"
    else:
        sep_label = "blended"

    return VoiceSeparation(
        available=vs_available,
        dialogue_words=stats.dialogue_words,
        narrative_words=stats.narration_words,
        dialogue_asl=details.dialogue_asl,
        narrative_asl=details.narration_asl,
        asl_delta=details.asl_contrast if vs_available else None,
        dialogue_question_excl_pct=(
            (stats.dialogue_q_excl / stats.dialogue_sentences * 100.0)
            if stats.dialogue_sentences
            else 0.0
        ),
        narrative_question_excl_pct=(
            (stats.narration_q_excl / stats.narration_sentences * 100.0)
            if stats.narration_sentences
            else 0.0
        ),
        cosine_similarity=cosine_sim,
        separation_label=sep_label,
    )

def dialogue_report(
    text: str, config: CorpusConfig | None = None, *,
    _read_prose: Callable[[str], QuotedProse] | None = None,
    _chapters: Sequence[tuple[int, str, str]] | None = None,
) -> DialogueReport:
    """Dialogue turn structure of a manuscript (deterministic, heuristic)."""
    config = config or CorpusConfig()
    resolved = resolve_language(config, sample_text=text)
    word_re = compile_word_pattern(resolved.word_regex)
    read_prose = _read_prose or partial(quoted_prose, config=config, language=resolved, chapter_body=True)

    chapters: list[DialogueChapter] = []
    total = _TurnStats()
    for number, title, body in (_chapters if _chapters is not None else split_chapters(text, config)):
        stats = _turn_stats(
            read_prose(body),
            config,
            word_re,
            resolved,
            dialogue_paragraph_share=config.dialogue_paragraph_share,
        )
        if not stats.words:
            continue
        turns = len(stats.turn_word_counts)
        turn_words = sum(stats.turn_word_counts)
        chapters.append(DialogueChapter(
            chapter_num=number,
            title=title,
            turns=turns,
            turn_words=turn_words,
            dialogue_words=stats.dialogue_words,
            words=stats.words,
            dialogue_pct=stats.dialogue_words / stats.words * 100.0,
            avg_turn_words=turn_words / turns if turns else 0.0,
            longest_turn_words=max(stats.turn_word_counts, default=0),
            dialogue_paragraphs=stats.dialogue_paragraphs,
            paragraphs=stats.paragraphs,
            **vars(_turn_details(stats, config, resolved.key)),
        ))
        total.add(stats)

    turns = len(total.turn_word_counts)
    turn_words = sum(total.turn_word_counts)
    details = _turn_details(total, config, resolved.key)
    return DialogueReport(
        language=resolved.key,
        turns=turns,
        turn_words=turn_words,
        dialogue_words=total.dialogue_words,
        words=total.words,
        dialogue_pct=total.dialogue_words / total.words * 100.0 if total.words else 0.0,
        avg_turn_words=turn_words / turns if turns else 0.0,
        median_turn_words=median(total.turn_word_counts) if turns else 0.0,
        longest_turn_words=max(total.turn_word_counts, default=0),
        turns_per_1000=turns / total.words * 1000.0 if total.words else 0.0,
        dialogue_paragraph_pct=total.dialogue_paragraphs / total.paragraphs * 100.0 if total.paragraphs else 0.0,
        chapters=chapters,
        voice_separation=_voice_separation(total, details),
        **vars(details),
    )


def _compile_character_patterns(
    names: Mapping[str, str] | Sequence[str],
    *,
    case_sensitive: bool = False,
) -> dict[str, list[re.Pattern[str]]]:
    patterns: dict[str, list[re.Pattern[str]]] = {}
    flags = re.UNICODE if case_sensitive else re.IGNORECASE | re.UNICODE
    entries = names.items() if isinstance(names, Mapping) else ((name, name) for name in names)
    for pattern, label in entries:
        compiled = re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", flags)
        patterns.setdefault(label, []).append(compiled)
    return patterns


def _attribute_turn_speaker(
    clean: str,
    span: tuple[int, int],
    prev_end: int,
    next_start: int,
    patterns: Mapping[str, Sequence[re.Pattern[str]]],
) -> str | None:
    """Return the unique configured character in the adjacent attribution window, if any."""
    start, end = span
    para_start = clean.rfind("\n\n", 0, start)
    para_start = 0 if para_start < 0 else para_start + 2
    para_end = clean.find("\n\n", end)
    if para_end < 0:
        para_end = len(clean)

    post_lo = end
    post_hi = min(para_end, next_start, end + 60)
    if post_lo < post_hi:
        post_win = clean[post_lo:post_hi]
        post_hits = [
            label
            for label, pats in patterns.items()
            if any(pat.search(post_win) for pat in pats)
        ]
        if len(post_hits) == 1:
            return post_hits[0]
        if len(post_hits) > 1:
            return None

    pre_lo = max(para_start, prev_end, start - 60)
    pre_hi = start
    if pre_lo < pre_hi:
        pre_win = clean[pre_lo:pre_hi]
        pre_hits = [
            label
            for label, pats in patterns.items()
            if any(pat.search(pre_win) for pat in pats)
        ]
        if len(pre_hits) == 1:
            return pre_hits[0]
    return None


@dataclass
class _VoiceCounts:
    turns: int = 0
    words: int = 0
    sentences: int = 0
    q_excl: int = 0
    func_words: int = 0

    def add(
        self, text: str, tokens: Sequence[str], language: str, word_re: re.Pattern[str],
        func_words: frozenset[str], *, spoken: bool,
    ) -> None:
        if not tokens:
            return
        sentences = [s for s in split_prose_sentences(text, language) if word_re.search(s)]
        if spoken:
            self.turns += 1
            # A turn can end in expressive punctuation even without a sentence split.
            if not sentences:
                sentences = [text]
        self.words += len(tokens)
        self.sentences += max(1, len(sentences))
        self.q_excl += sum(1 for s in sentences if _is_question_or_excl(s))
        if func_words:
            self.func_words += sum(1 for token in tokens if token in func_words)

    def rates(self, func_words: frozenset[str]) -> tuple[float | None, float | None, float | None]:
        if not self.sentences or not self.words:
            return None, None, None
        return (
            self.words / self.sentences,
            self.q_excl / self.sentences * 100.0,
            self.func_words / self.words * 100.0 if func_words else None,
        )


def _record_speakers(
    projection: QuotedProse,
    turn_tokens: Sequence[Sequence[str]],
    patterns: Mapping[str, Sequence[re.Pattern[str]]],
    word_re: re.Pattern[str],
    language: str,
    func_words: frozenset[str],
    accum: dict[str, _VoiceCounts],
    exchanges: Counter[tuple[str, str]] | None,
) -> set[str]:
    """An ambiguous or empty turn breaks the sequence of attributed exchanges."""
    clean = projection.text
    quoted_spans = projection.analysis.quote_ranges
    speakers_in_chapter: set[str] = set()
    prev_speaker: str | None = None
    for idx, (span, raw_tokens) in enumerate(zip(quoted_spans, turn_tokens, strict=True)):
        prev_end = quoted_spans[idx - 1][1] if idx > 0 else 0
        next_start = quoted_spans[idx + 1][0] if idx + 1 < len(quoted_spans) else len(clean)
        speaker = _attribute_turn_speaker(clean, span, prev_end, next_start, patterns)
        if speaker is None:
            prev_speaker = None
            continue
        turn_text = clean[span[0]:span[1]]
        tokens = [token.lower() for token in raw_tokens]
        if not tokens:
            prev_speaker = None
            continue
        if exchanges is not None:
            speakers_in_chapter.add(speaker)
            if prev_speaker is not None and prev_speaker != speaker:
                pair = (prev_speaker, speaker) if prev_speaker < speaker else (speaker, prev_speaker)
                exchanges[pair] += 1
            prev_speaker = speaker
        accum[speaker].add(turn_text, tokens, language, word_re, func_words, spoken=True)
    return speakers_in_chapter


def _character_profile(
    label: str, stats: _VoiceCounts, min_turns: int, func_words: frozenset[str],
    nar_asl: float | None, nar_q_rate: float | None, nar_func_share: float | None,
) -> dict[str, Any]:
    turns = stats.turns
    words = stats.words
    char_asl, char_q_rate, char_func_share = stats.rates(func_words)
    if turns < min_turns or char_asl is None or char_q_rate is None:
        return {
            "name": label,
            "status": "insufficient_turns",
            "turns": turns,
            "min_turns": min_turns,
            "words": words,
            "dialogue_asl": None,
            "question_excl_rate": None,
            "function_word_share": None,
            "narrator_asl_delta": None,
            "narrator_question_excl_delta": None,
            "narrator_function_word_delta": None,
        }
    return {
        "name": label,
        "status": "available",
        "turns": turns,
        "min_turns": min_turns,
        "words": words,
        "dialogue_asl": round(char_asl, 2),
        "question_excl_rate": round(char_q_rate, 2),
        "function_word_share": (
            round(char_func_share, 2) if char_func_share is not None else None
        ),
        "narrator_asl_delta": (
            round(char_asl - nar_asl, 2) if nar_asl is not None else None
        ),
        "narrator_question_excl_delta": (
            round(char_q_rate - nar_q_rate, 2) if nar_q_rate is not None else None
        ),
        "narrator_function_word_delta": (
            round(char_func_share - nar_func_share, 2)
            if (char_func_share is not None and nar_func_share is not None)
            else None
        ),
    }


def _character_interactions(
    accum: Mapping[str, _VoiceCounts],
    pair_exchanges: Counter[tuple[str, str]],
    pair_co_chapters: Counter[tuple[str, str]],
) -> dict[str, Any]:
    interaction_pairs: list[dict[str, Any]] = [
        {
            "a": a,
            "b": b,
            "turn_exchanges": pair_exchanges.get((a, b), 0),
            "co_chapters": pair_co_chapters.get((a, b), 0),
        }
        for a, b in sorted(set(pair_exchanges) | set(pair_co_chapters))
        if pair_exchanges.get((a, b), 0) > 0 or pair_co_chapters.get((a, b), 0) > 0
    ]
    interaction_pairs.sort(
        key=lambda item: (-int(item["turn_exchanges"]), -int(item["co_chapters"]), str(item["a"]), str(item["b"]))
    )
    total_char_turns = sum(stats.turns for stats in accum.values())
    total_char_words = sum(stats.words for stats in accum.values())
    turn_dominance: list[dict[str, Any]] = [
        {
            "name": label,
            "turns": stats.turns,
            "words": stats.words,
            "word_share": round(stats.words / total_char_words * 100.0, 2) if total_char_words else 0.0,
            "turn_share": round(stats.turns / total_char_turns * 100.0, 2) if total_char_turns else 0.0,
        }
        for label, stats in accum.items()
    ]
    turn_dominance.sort(key=lambda item: (-int(item["turns"]), -int(item["words"]), str(item["name"])))
    return {"pairs": interaction_pairs, "turn_dominance": turn_dominance}


def character_voice_profiles(
    text: str,
    names: Mapping[str, str] | Sequence[str],
    config: CorpusConfig | None = None,
    *,
    min_turns: int = MIN_CHARACTER_VOICE_TURNS,
    case_sensitive: bool = False,
    _include_narrator_and_interactions: bool = True,
) -> dict[str, Any]:
    """Per-character dialogue voice profiles compared against the narrator baseline.

    Inspired by Michel et al. (EMNLP 2024) and Chiron: deterministic adjacent-window
    speaker attribution with an explicit ambiguity guard and honest ``insufficient_turns``
    reporting below ``min_turns``.

    The internal dossier projection keeps attribution against the complete cast
    and skips narrator statistics and interaction pairs.
    """
    config = config or CorpusConfig()
    resolved = resolve_language(config, sample_text=text)
    word_re = compile_word_pattern(resolved.word_regex)
    patterns = _compile_character_patterns(names, case_sensitive=case_sensitive)
    func_words = resolved.function_words if _include_narrator_and_interactions else frozenset()

    accum = {label: _VoiceCounts() for label in patterns}
    narrator = _VoiceCounts()
    pair_exchanges: Counter[tuple[str, str]] = Counter()
    pair_co_chapters: Counter[tuple[str, str]] = Counter()

    for _number, _title, body in split_chapters(text, config):
        projection = quoted_prose(body, config, language=resolved, chapter_body=True)
        clean = projection.text
        if not clean:
            continue
        quoted_spans = projection.analysis.quote_ranges
        turn_tokens, narration_token_list = partition_quoted_words(clean, word_re, quoted_spans)
        if _include_narrator_and_interactions:
            nar_text, nar_tokens = _narration_context(clean, word_re, projection.analysis, narration_token_list)
            narrator.add(nar_text, nar_tokens, resolved.key, word_re, func_words, spoken=False)

        speakers_in_chapter = _record_speakers(
            projection, turn_tokens, patterns, word_re, resolved.key, func_words, accum,
            pair_exchanges if _include_narrator_and_interactions else None,
        )
        if _include_narrator_and_interactions:
            present_in_chapter = {
                label for label, pats in patterns.items() if any(pat.search(clean) for pat in pats)
            }
            for a, b in itertools.combinations(sorted(present_in_chapter | speakers_in_chapter), 2):
                pair_co_chapters[(a, b)] += 1

    nar_asl, nar_q_rate, nar_func_share = narrator.rates(func_words)
    characters = [
        _character_profile(label, stats, min_turns, func_words, nar_asl, nar_q_rate, nar_func_share)
        for label, stats in accum.items()
    ]
    characters.sort(key=lambda item: (-item["turns"], item["name"]))
    if not _include_narrator_and_interactions:
        return {"characters": characters}
    return {
        "min_turns": min_turns,
        "narrator": {
            "words": narrator.words,
            "asl": round(nar_asl, 2) if nar_asl is not None else None,
            "question_excl_rate": round(nar_q_rate, 2) if nar_q_rate is not None else None,
            "function_word_share": (
                round(nar_func_share, 2) if nar_func_share is not None else None
            ),
        },
        "characters": characters,
        "character_interactions": _character_interactions(accum, pair_exchanges, pair_co_chapters),
    }
