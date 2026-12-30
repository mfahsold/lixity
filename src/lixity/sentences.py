"""lixity.sentences – sentence segmentation with abbreviation and number guards.

A single splitter for the whole engine (corpus metrics and paragraph
profiling): splits on terminal punctuation (``.`` ``!`` ``?``) followed by
whitespace, but protects

- common abbreviations (titles, ``z.B.``, ``e.g.``, ``usw.`` …) per language,
- periods between digits (``1.000,50``, ``3.14``, ``8.30``),
- German ordinal ranges with a lowercase connector (``2. bis 4. Mai``),
- single-letter initials (``J. R. R. Tolkien``),

and keeps closing quotation/bracket marks with the sentence they close
(``»Komm!« Er ging.`` → ``»Komm!«`` + ``Er ging.``).

The abbreviation list is deliberately curated and documented: it is a
heuristic, not a parser – unknown abbreviations still split.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from unicodedata import category

from .quotation import closes_after_elision, is_apostrophe

# Universal abbreviations (titles, Latin loans, common English forms).
_ABBREVIATIONS_UNIVERSAL = frozenset(
    {
        "mr",
        "mrs",
        "ms",
        "dr",
        "prof",
        "st",
        "vs",
        "etc",
        "e.g",
        "i.e",
        "fig",
        "cf",
        "vol",
        "pp",
        "jr",
        "sr",
        "inc",
        "ltd",
    }
)

_ABBREVIATIONS_DE = frozenset(
    {
        "z.b",
        "d.h",
        "u.a",
        "u.ä",
        "u.s.w",
        "u.v.m",
        "bzw",
        "ca",
        "evtl",
        "ggf",
        "inkl",
        "sog",
        "usw",
        "vgl",
        "nr",
        "abs",
        "art",
        "bd",
        "kap",
        "std",
        "mio",
        "mrd",
        "z.t",
        "o.ä",
    }
)

_ABBREVIATIONS_FR = frozenset({"m", "mme", "mlle", "p.ex", "c.-à-d", "réf", "éd"})
_ABBREVIATIONS_ES = frozenset({"sr", "sra", "srta", "d", "p.ej", "etc", "núm"})
_ABBREVIATIONS_IT = frozenset({"sig", "sigg", "dott", "d.ssa", "es", "ecc", "n"})
_ABBREVIATIONS_PT = frozenset({"sr", "sra", "srta", "exmo", "p.ex", "etc", "núm"})
_ABBREVIATIONS_NL = frozenset({"dhr", "mevr", "bijv", "bv", "d.w.z", "enz", "nr"})

_ABBREVIATIONS: dict[str, frozenset[str]] = {
    "de": _ABBREVIATIONS_UNIVERSAL | _ABBREVIATIONS_DE,
    "en": _ABBREVIATIONS_UNIVERSAL,
    "fr": _ABBREVIATIONS_UNIVERSAL | _ABBREVIATIONS_FR,
    "es": _ABBREVIATIONS_UNIVERSAL | _ABBREVIATIONS_ES,
    "it": _ABBREVIATIONS_UNIVERSAL | _ABBREVIATIONS_IT,
    "pt": _ABBREVIATIONS_UNIVERSAL | _ABBREVIATIONS_PT,
    "nl": _ABBREVIATIONS_UNIVERSAL | _ABBREVIATIONS_NL,
}

#: Sentence-length bins shared by the analyzer and pacing heuristics.
SHORT_SENTENCE_MAX = 6
MEDIUM_SENTENCE_MAX = 15
LONG_SENTENCE_MAX = 25

_MASK = "\x00"  # replaces protected periods

_ALPHA_SEG = r"[A-Za-zÄÖÜäöüßÀ-ÖØ-Þà-öø-ÿ]"
_DOT_SPACE_RE = re.compile(r"\.\s+")
# Spaced multi-part abbreviations, e.g. "z. B.", "d. h.", "p. ex.", "d. w. z."
_SPACED_ABBR_RE = re.compile(
    rf"(?<!{_ALPHA_SEG})({_ALPHA_SEG}{{1,4}}(?:\.\s+{_ALPHA_SEG}{{1,4}})+)\.(?=\s|$)",
    re.UNICODE,
)
# Abbreviation at the end of a token, e.g. "z.B." / "Mr." / "éd."
_ABBR_RE = re.compile(
    rf"(?<!{_ALPHA_SEG})({_ALPHA_SEG}[\wÄÖÜäöüßÀ-ÖØ-Þà-öø-ÿ.&-]*?)\.(?=\s|$)", re.UNICODE
)
# Period between digits: 1.000 / 3.14 / 8.30
_DIGIT_PERIOD_RE = re.compile(r"(?<=\d)\.(?=\d)")
# In "vom 2. bis 4." the first stop is internal. Keep the second as a
# possible sentence end unless a listed calendar unit or chapter follows.
_HSPACE = r"[ \t\u00a0\u202f]"
_DE_ORDINAL_RANGE = re.compile(
    rf"(?<![\w.,])[0-9]{{1,3}}\.{_HSPACE}+bis{_HSPACE}+[0-9]{{1,3}}(?=\.(?![\w.]))"
    rf"(?:\.(?={_HSPACE}+(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember|"
    r"Tag(?:e|en)?|Wochen?|Monat(?:e|en)?|Jahr(?:hundert)?(?:e|en)?|Kapiteln?)\b))?"
)
# Single-letter initial followed by space and another capital: "J. R. R. Tolkien", "É. Zola"
_UPPER_ALPHA = r"A-ZÀ-ÖØ-Þ"
_INITIAL_RE = re.compile(rf"(?<!\w)([{_UPPER_ALPHA}])\.(?=\s+[{_UPPER_ALPHA}])")
# Closing marks that belong to the preceding sentence
_CLOSERS = "»«\"“”'’\u2018)]"
_SPLIT_RE = re.compile(r"(?<=[.!?])([" + re.escape(_CLOSERS) + r"]*)\s+")
# Blank line between semantic blocks: a sentence boundary never crosses it.
_BLOCK_BOUNDARY_RE = re.compile(r"\n[ \t]*\n+")
# Pair direction comes from the unmatched opener, including reversed guillemets
# and low opening quotes. This is bounded punctuation matching, not a parser.
_QUOTE_PAIRS = {"«": "»", "»": "«", "“": "”", "„": "“”", "\u2018": "’",
                "\u201a": "\u2018’", '"': '"', "'": "'", "(": ")", "[": "]"}
_PAIR_MARK_RE = re.compile("[" + re.escape("".join(_QUOTE_PAIRS) + "”’)]") + "]")


def _protect(text: str, language_key: str) -> str:
    if "." not in text:
        return text
    abbreviations = _ABBREVIATIONS.get(language_key, _ABBREVIATIONS_UNIVERSAL)
    if language_key == "de" and "bis" in text:
        text = _DE_ORDINAL_RANGE.sub(lambda m: m.group().replace(".", _MASK), text)
    text = _DIGIT_PERIOD_RE.sub(_MASK, text)

    def _spaced_abbr(match: re.Match[str]) -> str:
        candidate = _DOT_SPACE_RE.sub(".", match.group(1)).lower()
        if candidate in abbreviations:
            return match.group(1).replace(".", _MASK) + _MASK
        return match.group(0)

    text = _SPACED_ABBR_RE.sub(_spaced_abbr, text)
    text = _INITIAL_RE.sub(lambda m: m.group(1) + _MASK, text)

    def _abbr(match: re.Match[str]) -> str:
        candidate = match.group(1).lower().rstrip(".")
        if candidate in abbreviations:
            return match.group(1) + _MASK
        return match.group(0)

    return _ABBR_RE.sub(_abbr, text)


def _matched_closer_positions(text: str, language_key: str) -> set[int]:
    """Find paired closers without treating a new quotation as a closing mark."""
    stack: list[int] = []
    closers: set[int] = set()
    previous = 0
    has_newline = "\n" in text
    for match in _PAIR_MARK_RE.finditer(text):
        index, mark = match.start(), match.group()
        if has_newline and _BLOCK_BOUNDARY_RE.search(text, previous, index):
            stack.clear()
        previous = index + 1
        if is_apostrophe(text, index, language_key):
            continue
        if language_key == "en" and len(stack) >= 2 and closes_after_elision(text, stack[-2], stack[-1], index):
            stack.pop()
        if stack and mark in _QUOTE_PAIRS[text[stack[-1]]]:
            stack.pop()
            closers.add(index)
        elif mark in _QUOTE_PAIRS:
            # A word-final possessive apostrophe may close an active quotation,
            # but must not open one and capture a later sentence's opening quote.
            if mark == "'" and index > 0 and (
                text[index - 1].isalnum() or category(text[index - 1]).startswith("M")
            ):
                continue
            stack.append(index)
    return closers


def _sentence_spans(protected: str, language_key: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    matched_closers = _matched_closer_positions(protected, language_key)
    start = 0
    for boundary in _SPLIT_RE.finditer(protected):
        end = boundary.start() + len(boundary.group(1))
        following = boundary.end()
        had_closer = bool(boundary.group(1))
        while following in matched_closers:
            had_closer = True
            end = following + 1
            following = end
            while following < len(protected) and protected[following].isspace():
                following += 1
        is_ellipsis = (
            boundary.start() >= 3
            and protected[boundary.start() - 3 : boundary.start()] == "..."
        )
        if (is_ellipsis or had_closer) and following < len(protected) and protected[following].islower():
            continue
        while start < end and protected[start].isspace():
            start += 1
        if start < end:
            spans.append((start, end))
        start = following
    end = len(protected)
    while start < end and protected[start].isspace():
        start += 1
    while end > start and protected[end - 1].isspace():
        end -= 1
    if start < end:
        spans.append((start, end))
    return spans


_SpanCache = dict[tuple[str, str], tuple[tuple[int, int], ...]]
_sentence_cache: ContextVar[_SpanCache | None] = ContextVar("sentence_span_cache", default=None)


@contextmanager
def reuse_sentence_spans() -> Iterator[None]:
    """Reuse exact immutable spans within one analysis build."""
    token = _sentence_cache.set({})
    try:
        yield
    finally:
        _sentence_cache.reset(token)


def split_sentence_spans(text: str, language_key: str = "generic") -> list[tuple[int, int]]:
    """Exact codepoint ranges from the shared abbreviation-aware splitter."""
    memo = _sentence_cache.get()
    if memo is None or len(text) > 4096:
        return _sentence_spans(_protect(text, language_key), language_key)
    key = (language_key, text)
    cached = memo.get(key)
    if cached is not None:
        return list(cached)
    spans = _sentence_spans(_protect(text, language_key), language_key)
    if len(memo) < 8192:
        memo[key] = tuple(spans)
    return spans


def split_sentences(text: str, language_key: str = "generic") -> list[str]:
    """Splits prose into sentences (deterministic, abbreviation-aware)."""
    return [text[start:end] for start, end in split_sentence_spans(text, language_key)]


def split_prose_sentence_spans(text: str, language_key: str = "generic") -> list[tuple[int, int]]:
    """Return sentence ranges in prose, with each blank line sealing a block.

    A block without terminal punctuation stays one fragment unit, matching
    paragraph profiles and scene measurements.
    """
    spans: list[tuple[int, int]] = []
    start = 0
    for boundary in _BLOCK_BOUNDARY_RE.finditer(text):
        spans.extend((start + a, start + b)
                     for a, b in split_sentence_spans(text[start:boundary.start()], language_key))
        start = boundary.end()
    spans.extend((start + a, start + b) for a, b in split_sentence_spans(text[start:], language_key))
    return spans


def split_prose_sentences(text: str, language_key: str = "generic") -> list[str]:
    """Split multi-paragraph prose without crossing blank lines."""
    return [text[start:end] for start, end in split_prose_sentence_spans(text, language_key)]
