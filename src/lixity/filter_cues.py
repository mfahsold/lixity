"""Occurrence-level perception and thought cues for counts, evidence and scene hooks."""

import re
from collections.abc import Iterator

from .english_tense import nominal_use
from .language import ResolvedLanguage, compile_pattern
from .language_data import GERMAN_FILTER_NOUN_MARKERS
from .models import CorpusConfig

# Projected paragraphs are separated by blank lines. Inspect only adjacent
# words in the same phrase, without normalizing or copying the whole text.
_LEFT = re.compile(r"\b(?:(\w+(?:['’]\w+)*)[^\S\n]+)?(\w+(?:['’]\w+)*)[^\S\n]+\Z")
_RIGHT = re.compile(r"[^\S\n]+(\w+)")
_LOOKBACK_CHARS = 72
_BARE_FORMS = frozenset({"think", "see", "hear", "feel", "notice", "sense"})


def _english_filter_use(match: re.Match[str]) -> bool:
    text = match.string
    start, end = match.span()
    if (start and text[start - 1] == "-") or text[end:end + 1] == "-":
        return False
    left = _LEFT.search(text, max(0, start - _LOOKBACK_CHARS), start)
    right = _RIGHT.match(text, end)
    previous = left[2].lower().replace("’", "'") if left else ""
    before_previous = (left[1] or "").lower().replace("’", "'") if left else ""
    following = right[1].lower() if right else ""
    word = match.group().lower()
    # "Her" can be an object before a bare infinitive. Likewise a name's
    # apostrophe-s before a participle can be a contracted auxiliary.
    if previous == "her" and before_previous in {"let", "lets", "made", "make", "makes"} and word in _BARE_FORMS:
        return True
    if previous.endswith("'s") and word in {"seen", "heard", "sensed", "noticed"}:
        return True
    return not nominal_use(word, previous, before_previous, following)


def _german_filter_use(match: re.Match[str]) -> bool:
    """Exclude marked nouns such as sein Glaube and beim Hören."""
    word = match.group()
    if not word.istitle() or not (word == "Glaube" or word.endswith("en")):
        return True
    start = match.start()
    left = _LEFT.search(match.string, max(0, start - _LOOKBACK_CHARS), start)
    return left is None or left[2].lower() not in GERMAN_FILTER_NOUN_MARKERS


_DEFAULT_GUARDS = {"en": _english_filter_use, "de": _german_filter_use}


class FilterMatcher:
    """Keep custom patterns literal and apply local role guards to supported defaults."""

    def __init__(self, config: CorpusConfig, language: ResolvedLanguage) -> None:
        self.language = language.key
        self._pattern = compile_pattern(language.filter_verbs_regex)
        self._guard = _DEFAULT_GUARDS.get(self.language) if config.filter_verbs_regex is None else None

    def finditer(self, text: str) -> Iterator[re.Match[str]]:
        matches = self._pattern.finditer(text)
        return filter(self._guard, matches) if self._guard is not None else matches

    def count(self, text: str) -> int:
        return sum(1 for _ in self.finditer(text))

    def search(self, text: str) -> re.Match[str] | None:
        return next(self.finditer(text), None)
