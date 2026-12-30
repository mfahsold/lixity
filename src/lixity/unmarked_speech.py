"""Conservative speech cues outside resolved quotation marks."""

from __future__ import annotations

import re

from .text_normalization import counting_view

# Restrict attribution to verbs that typically introduce utterances. For
# example, movement verbs in the wider dialogue tag list require a quote.
VERBS = {
    "de": (
        "sagt",
        "sagte",
        "sagten",
        "fragt",
        "fragte",
        "fragten",
        "antwortet",
        "antwortete",
        "antworteten",
        "ruft",
        "rief",
        "riefen",
        "flüstert",
        "flüsterte",
        "flüsterten",
        "schreit",
        "schrie",
        "schrien",
        "erwiderte",
        "erwiderten",
        "entgegnete",
        "entgegneten",
        "murmelt",
        "murmelte",
        "murmelten",
    ),
    "en": (
        "says",
        "said",
        "asks",
        "asked",
        "replies",
        "replied",
        "answers",
        "answered",
        "whispers",
        "whispered",
        "shouts",
        "shouted",
        "yells",
        "yelled",
        "mutters",
        "muttered",
        "murmurs",
        "murmured",
    ),
}
_SUBJECT = {"de": "ich|du|er|sie|es|wir|ihr|man", "en": "I|you|he|she|it|we|they"}
_COMPLEMENT = re.compile(r"(?:dass|daß|ob|whether|that|if)\b", re.I)


def _tag(language: str) -> re.Pattern[str]:
    subject = rf"(?:(?i:{_SUBJECT[language]})|[A-ZÄÖÜ][^\W\d_]{{1,32}})"
    verb = "(?i:" + "|".join(VERBS[language]) + ")"
    return re.compile(rf"\b(?:{subject}\s+{verb}|{verb}\s+{subject})\b")


_TAGS = {code: _tag(code) for code in VERBS}


def speech_tag(text: str, language: str) -> tuple[int, int] | None:
    """Return original offsets for a tag in a single unquoted reading unit."""
    view = counting_view(text)
    for tag in _TAGS[language].finditer(view.text):
        before = view.text[max(0, tag.start() - 128) : tag.start()].strip()
        after = view.text[tag.end() : tag.end() + 128].strip()
        if after.startswith(":"):
            speech = after[1:].lstrip()
            if speech and speech[0].isupper() and not _COMPLEMENT.match(speech):
                return view.source_span(*tag.span())
        if (
            before.endswith((",", "!", "?", "–", "—"))
            and any(c.isalpha() for c in before)
            and (after in ("", ".", "!", "?") or (after.startswith(",") and after[1:].strip()))
        ):
            return view.source_span(*tag.span())
    return None
