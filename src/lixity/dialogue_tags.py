"""Shared attribution windows and speech verbs for reports, profiles and evidence."""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

# Curated speech-attribution verbs per language for dialogue-tag density heuristics.
_DIALOGUE_TAG_VERBS: dict[str, str] = {
    "en": (
        r"\b(?:said|says|asked|asks|replied|replies|answered|answers|whispered|whispers|"
        r"murmured|murmurs|muttered|mutters|shouted|shouts|yelled|yells|called|calls|"
        r"cried|cries|laughed|laughs|sighed|sighs|snapped|snaps|added|adds|"
        r"continued|continues|explained|explains|insisted|insists|noted|notes|"
        r"told|tells|demanded|demands|declared|declares|groaned|groans|breathed|breathes)\b"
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


def dialogue_tag_pattern(language_key: str) -> re.Pattern[str] | None:
    """Return the compiled speech-attribution verb pattern for a language, if any."""
    return _DIALOGUE_TAG_PATTERNS.get(language_key)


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
    next_turn = starts[following] if following < len(starts) else None
    if next_turn is not None:
        right = min(right, next_turn)
    for sep in (".", "!", "?"):
        pos = clean.find(sep, end, right)
        if pos >= 0:
            right = pos
    # A complete sentence followed by an introduction to another quotation
    # gives that introduction to the next turn. Keep interrupted speech intact.
    if right == next_turn and end and clean[end - 1] in ".!?" and re.search(r"[,:]\W*$", clean[end:right]):
        return end
    return right


@dataclass(frozen=True, slots=True)
class AttributionWindow:
    left: int
    start: int
    end: int
    right: int
    before: re.Match[str] | None
    after: re.Match[str] | None


def attribution_windows(
    clean: str, quoted_spans: Sequence[tuple[int, int]], tag_re: re.Pattern[str] | None,
) -> Iterator[AttributionWindow]:
    """Bound each opening and closing context by other turns, paragraphs and punctuation."""
    # Custom quote patterns can overlap, so ends need their own ordering.
    starts = sorted(start for start, _ in quoted_spans)
    ends = sorted(end for _, end in quoted_spans)
    for start, end in quoted_spans:
        left = _tag_window_start(clean, start, ends)
        right = _tag_window_end(clean, end, starts)
        yield AttributionWindow(
            left, start, end, right,
            tag_re.search(clean, left, start) if tag_re and left < start else None,
            tag_re.search(clean, end, right) if tag_re and end < right else None,
        )


def overlaps_any(start: int, end: int, spans: Sequence[tuple[int, int]]) -> bool:
    return any(start < q_end and end > q_start for q_start, q_end in spans)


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
    seen_spans: set[tuple[int, int]] = set()
    for window in attribution_windows(clean, quoted_spans, tag_re):
        match = window.after or window.before
        if match is not None:
            seen_spans.add(match.span())
    return sorted((start, end) for start, end in seen_spans if not overlaps_any(start, end, unclear_spans))
