"""Conservative English lexical cues over bounded, original-text word ranges.

Only the default English patterns use this module. Helpers can license a
participle through a short sequence of modifiers. A lexical cue still cannot
establish the time of an event, the speaker, or the intended narrative tense.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from itertools import pairwise
from typing import NamedTuple

_WORD = re.compile(r"\w+(?:['’-]\w+)*")
_BLANK_LINE = re.compile(r"\n\s*\n")
_DETERMINERS = frozenset({
    "a", "an", "the", "my", "your", "his", "her", "its", "our", "their", "some", "any", "each",
    "every", "another", "no",
})
_NOUN_COMPOUNDS = {
    "hearing": {"aid", "aids", "loss"},
    "notice": {"board", "boards"},
    "thought": {"process", "processes"},
    "felt": {"hat", "hats"},
}
_MODIFIERS = frozenset({
    "bad", "best", "big", "bright", "brief", "cold", "common", "court", "dark", "deep", "different",
    "distant", "early", "faint", "familiar", "final", "first", "fleeting", "good", "great", "hard",
    "heavy", "kind", "last", "little", "long", "loud", "lovely", "new", "next", "old", "only",
    "other", "own", "quick", "quiet", "real", "red", "same", "second", "short", "silly", "single",
    "slight", "small", "soft", "strange", "strong", "sudden", "sweet", "terrible", "warm", "wooden",
    "wrong",
})
_SUBJECTS = frozenset({"i", "you", "he", "she", "it", "we", "they"})
_BE = frozenset({"am", "is", "are", "was", "were", "be", "been", "being"})
_HAVE = frozenset({"have", "has", "had"})
_DO = frozenset({"do", "does", "did"})
_MODAL = frozenset({
    "can", "could", "will", "would", "may", "might", "must", "shall", "should", "ought",
})
_ADVERBS = frozenset({
    "not", "never", "ever", "just", "already", "always", "often", "sometimes", "almost", "still",
    "also", "even", "once", "again", "really", "quite", "now", "yet", "only", "soon", "rather",
    "hardly", "seldom", "recently", "finally", "perhaps", "indeed", "usually", "probably",
    "certainly", "nearly", "barely", "scarcely", "surely", "too", "well",
})
_PAST_ONLY = frozenset({
    "was", "were", "did", "went", "saw", "drank", "spoke", "wrote", "ate", "ran", "drove", "took",
    "gave", "knew", "fell", "grew", "forgot", "chose", "wore", "rode", "rang", "sang", "swam",
    "threw", "began", "became", "rose", "shook", "broke", "flew",
})
_PARTICIPLES = frozenset({
    "been", "done", "gone", "seen", "written", "spoken", "taken", "given", "known", "eaten",
    "driven", "ridden", "risen", "chosen", "broken", "stolen", "frozen", "woken", "fallen",
    "forgotten", "hidden", "bitten", "beaten", "blown", "drawn", "flown", "grown", "shown",
    "thrown", "worn", "torn", "sworn", "born", "borne", "begun", "drunk", "rung", "sung", "sunk",
    "sprung", "stunk", "swum", "run", "come", "become", "laid", "lain", "shaken", "mistaken",
    "undertaken", "forgiven", "forbidden", "proven", "gotten", "built", "sold", "bought", "told",
    "paid", "held", "won", "lost", "slept", "kept", "left", "sent", "heard", "found", "taught",
    "caught", "thought", "felt", "fought", "led", "met", "got", "hung", "meant", "brought",
    "sought", "stood", "understood",
})
# An isolated string such as "I read" gives no evidence for choosing either bucket.
_UNCHANGED = frozenset({
    "read", "put", "hit", "cut", "set", "split", "shut", "let", "hurt", "spread", "cost", "burst",
    "cast",
})
_NOT_PAST = frozenset({
    "hundred", "indeed", "speed", "seed", "need", "breed", "feed", "wicked", "crooked", "sacred",
    "naked", "rugged", "beloved", "gifted", "talented",
})
_CONTRACTED = {"m": "am", "re": "are", "ve": "have", "ll": "will"}
_NEGATED = {"wo": "will", "ca": "can", "sha": "shall"}
_BE_SUBJECTS = frozenset({
    "he", "she", "it", "that", "there", "here", "who", "what", "where", "when", "how", "why",
})
_CONJUNCTIONS = frozenset({"and", "or", "nor"})
_PREPOSITIONS = frozenset({
    "at", "by", "for", "from", "in", "into", "of", "on", "over", "through", "under", "with",
    "without",
})
_BARE_COMPLEMENTS = frozenset({
    "let", "lets", "made", "make", "makes", "see", "saw", "sees", "hear", "heard", "watch",
    "watched", "help", "helps", "helped",
})
_RESULT_COMPLEMENTS = frozenset({
    "found", "find", "finds", "held", "hold", "holds", "kept", "keep", "keeps", "left", "leave",
    "leaves", "got", "get", "gets", "had", "have", "has",
})
_RESULT_STATES = frozenset({
    "closed", "finished", "damaged", "covered", "locked", "lost", "stuck", "broken",
    "married", "done", "built", "made", "known", "called", "named",
})
_NEED_OBJECTS = frozenset({"care", "help", "love", "rest", "sleep", "support", "work"})


class _Word(NamedTuple):
    start: int
    end: int
    text: str


def _determiner(word: str) -> bool:
    return word in _DETERMINERS or (word.endswith("'s") and word[:-2] not in _BE_SUBJECTS)


def nominal_use(word: str, previous: str, before_previous: str, following: str) -> bool:
    """Recognize local noun phrases from lowercased, punctuation-bounded words."""
    if _determiner(previous):
        return True
    if (_determiner(before_previous) or before_previous in {"this", "that", "these", "those"}) and (
        previous in _MODIFIERS or "-" in previous or previous.endswith(("ful", "less", "ous", "ish"))
    ):
        return True
    if previous == "one" and before_previous in _HAVE:
        return True
    if previous in {"much", "little", "enough"} and word in {"thought", "sense", "notice", "feeling"}:
        return True
    if previous in {"", "and", "or"} and following in _NOUN_COMPOUNDS.get(word, ()):
        return True
    if (before_previous, previous, word) == ("on", "second", "thought"):
        return True
    if word == "turns" and previous in {"take", "takes", "took", "taken", "taking"}:
        return True
    if word == "sense":
        return following == "of" or previous in {
            "make", "makes", "made", "making", "common", "possible", "literal", "figurative",
        }
    if word == "notice":
        return following == "of" or previous in {
            "take", "takes", "took", "taken", "taking", "give", "gives", "gave", "given",
            "giving", "short", "further", "without",
        }
    return word in {"thought", "feeling", "sight"} and (
        following == "of" and previous in {"this", "that"}
    )


def _segments(text: str) -> Iterator[list[_Word]]:
    """Do not link helpers across punctuation, quotation marks or blank lines."""
    segment: list[_Word] = []
    for match in _WORD.finditer(text):
        if segment:
            gap = text[segment[-1].end:match.start()]
            if not gap.isspace() or ("\n" in gap and _BLANK_LINE.search(gap)):
                yield segment
                segment = []
        segment.append(_Word(match.start(), match.end(), match.group().lower().replace("’", "'")))
    if segment:
        yield segment


def _helper(word: str, participle: bool) -> str:
    """Resolve common contractions without changing their evidence offsets."""
    if "'" not in word:
        return "can" if word == "cannot" else word
    stem, _, suffix = word.rpartition("'")
    if suffix == "t" and stem.endswith("n"):
        return _NEGATED.get(stem[:-1], stem[:-1])
    if suffix == "ve" and (stem in _MODAL or "'" in stem):
        return "modal_perfect"
    if suffix == "d":
        return "had" if participle else "would"
    if suffix == "s" and stem in _BE_SUBJECTS:
        return "has" if participle else "is"
    return _CONTRACTED.get(suffix, word)


def _after_modifiers(words: list[str], start: int) -> int:
    """Allow up to three adverbs or negations, never arbitrary intervening nouns."""
    pos = start
    while pos < min(len(words), start + 3):
        word = words[pos]
        if word not in _ADVERBS and not (len(word) > 4 and word.endswith("ly")
                                         and word not in {"family", "supply", "reply", "apply"}):
            break
        pos += 1
    return pos


def _unchanged_tense(words: list[str], index: int, last_past: int) -> str:
    """Require agreement, a time expression or a nearby coordinated past form."""
    previous = words[index - 1] if index else ""
    if previous in {"he", "she", "it"} or (
        index >= 2 and words[index - 2] in {"he", "she", "it"}
        and previous in _ADVERBS
    ):
        return "past"
    if previous in _CONJUNCTIONS and index - last_past <= 6:
        return "past"
    window = words[max(0, index - 5):index + 6]
    if "yesterday" in window or "ago" in window or any(
        first == "last" and second in {"year", "week", "month", "night", "winter", "spring", "summer", "fall"}
        for first, second in pairwise(window)
    ):
        return "past"
    if "now" in window or "usually" in window or "every" in window:
        return "present"
    return ""


def _verb_end(words: list[str], parts: list[bool], helper: str, index: int, head: int) -> int:
    """Return the last component of a local perfect, passive or progressive."""
    if head >= len(words) or not (parts[head] or (helper in _BE and words[head].endswith("ing"))):
        return index
    # In "has been asked" and "is being tested" the final participle does
    # not mark an additional past predicate. Bound even malformed chains.
    for _ in range(2):
        if words[head] not in {"been", "being"}:
            break
        following = _after_modifiers(words, head + 1)
        if following >= len(words) or not (parts[following] or words[following].endswith("ing")):
            break
        head = following
    return head


def _attributive(words: list[str], parts: list[bool], index: int) -> bool:
    """Handle prepositional modifiers such as 'in chipped paint and faded ink'."""
    if index == 0 or index + 1 == len(words) or not words[index].endswith("ed"):
        return False
    following = words[index + 1]
    if (
        following in _PREPOSITIONS or following in _SUBJECTS or _determiner(following)
        or following.endswith("ly") or following in {
            "me", "us", "him", "them", "home", "back", "away", "up", "down", "out", "to",
        }
    ):
        return False
    if words[index - 1] in _PREPOSITIONS:
        return True
    return (
        index >= 4 and words[index - 1] in _CONJUNCTIONS and parts[index - 3]
        and (words[index - 4] in _PREPOSITIONS or _determiner(words[index - 4]))
    )


def _object_complement(words: list[str], index: int, governors: frozenset[str]) -> bool:
    """Recognize local object patterns, e.g. 'saw him go', 'found the door locked'."""
    if index and words[index - 1].endswith("ly"):
        index -= 1
    if index >= 2 and words[index - 2] in governors:
        return words[index - 1] in {"me", "you", "him", "her", "it", "us", "them"}
    return index >= 3 and words[index - 3] in governors and _determiner(words[index - 2])


def english_spans(
    text: str,
    present_words: frozenset[str],
    past_words: frozenset[str],
    productive_past: Callable[[str], bool],
    *,
    constructions: dict[tuple[str, int, int], str] | None = None,
) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Return original Unicode spans, once per recognized finite construction."""
    present: list[tuple[int, int]] = []
    past: list[tuple[int, int]] = []

    def bare(word: str) -> bool:
        return word in _UNCHANGED or word == "be" or (
            word in present_words and (not word.endswith("s") or word in {"pass", "cross"})
        )

    # A comma may continue a list of infinitives. Never extend a compound
    # span over punctuation, even when the next list item is nonfinite.
    list_end = -1
    for segment in _segments(text):
        words = [token.text for token in segment]
        size = len(words)
        question = text.startswith("?", segment[-1].end)
        continued = list_end >= 0 and text[list_end:segment[0].start].strip() == ","
        parts = [
            word in _PARTICIPLES or word in _UNCHANGED or (
                word not in _PAST_ONLY and word not in _NOT_PAST
                and (word in past_words or productive_past(word))
            )
            for word in words
        ]
        last_past = last_passive = last_nonfinite = -10
        i = 0
        while i < size:
            start = end = i
            raw = words[i]
            previous = words[i - 1] if i else ""
            before = words[i - 2] if i > 1 else ""
            following = words[i + 1] if i + 1 < size else ""
            i += 1
            if raw == "am" and previous.isdecimal():
                continue
            if raw != "to" and nominal_use(raw, previous, before, following):
                continue
            if previous in {"need", "needs", "needed", "needing"} and raw in _NEED_OBJECTS:
                continue
            # Degree-modified adjectives and participles can look like past
            # predicates. Keep verbal intensifiers in "I so wanted" and
            # "I really enjoyed". Auxiliary groups were consumed earlier.
            if raw.endswith("ed") and (
                previous in {"very", "extremely"}
                or (previous == "so" and (
                    _helper(before, False) in _BE or before == "quite" or (start == 1 and following == "that")
                ))
            ):
                continue
            if _attributive(words, parts, start):
                continue
            if (parts[start] or raw in {"open", "close", "warm"}) and (
                previous in _BE or _object_complement(words, start, _RESULT_COMPLEMENTS)
            ):
                continue
            coordinated = previous in _CONJUNCTIONS
            if bare(raw) and (
                (coordinated and start - last_nonfinite <= 7)
                or (continued and (start == 0 or (start == 1 and coordinated)))
                or previous in {"let", "lets", "let's"}
                or _object_complement(words, start, _BARE_COMPLEMENTS)
            ):
                last_nonfinite = start
                continue
            if previous in _PREPOSITIONS and bare(raw):
                continue

            # Inverted questions put a subject between the helper and verb.
            after = i + int(question and following in _SUBJECTS)
            if question and start == 0 and following in _DETERMINERS:
                after = i + 2
            head = _after_modifiers(words, after)
            part = head < size and parts[head]
            # 's can mean is or has. Prefer a passive with an explicit agent,
            # and a result state for a few otherwise ambiguous forms.
            is_passive = part and (
                (head + 1 < size and words[head + 1] == "by")
                or (words[head] in _RESULT_STATES and (
                    head + 1 == size or words[head + 1] in _PREPOSITIONS
                ))
            )
            word = _helper(raw, part and not (raw.endswith("'s") and is_passive))
            # A possessive by itself is insufficient ("Mara's book").
            if (raw.endswith("'s") and word == raw and part and words[head] in {
                "been", "seen", "heard", "gone", "begun", "done", "taken", "spoken", "eaten",
            } and (words[head] != "spoken" or head + 1 == size
                   or words[head + 1] == "to" or words[head + 1] in _PREPOSITIONS)):
                word = "is" if is_passive else "has"
            if word == "modal_perfect":
                last_nonfinite = _verb_end(words, parts, "have", start, head)
                i = last_nonfinite + 1
                continue
            if word == "to" or word in _MODAL or word in _DO:
                # A bare verb after a modal, to or do-support has no tense of
                # its own, including under nonfinite perfects and passives.
                if head < size and bare(words[head]):
                    end = head
                    if words[end] in {"be", "have"}:
                        after = _after_modifiers(words, end + 1)
                        end = _verb_end(words, parts, words[end], end, after)
                    i = end + 1
                    last_nonfinite = end
                if word not in _DO:
                    continue

            if word in _BE or word in _HAVE:
                end = _verb_end(words, parts, word, start, head)
                i = end + 1
                if word in _BE and end > start and parts[end]:
                    last_passive = end
            if word in {"be", "been", "being"}:
                continue
            if start == 1 and previous == "please" and (bare(raw) or word == "do"):
                last_nonfinite = max(start, i - 1)
                continue
            if raw in _UNCHANGED:
                tense = _unchanged_tense(words, start, last_past)
            elif word in _HAVE and end > start:
                tense = "past"
            elif word in present_words:
                tense = "present"
            elif word in past_words or (word not in _NOT_PAST and productive_past(word)):
                # Only a preceding participle licenses an immediately shared
                # passive. A progressive can introduce an independent past.
                if coordinated and start - last_passive == 2 and parts[start] and following in {
                    "", "by", "every", "each", "daily", "weekly", "monthly", "annually",
                }:
                    continue
                tense = "past"
            else:
                continue
            span = (segment[start].start, segment[end].end)
            if tense == "past":
                last_past = end
                past.append(span)
            elif tense == "present":
                present.append(span)
            if constructions is not None and end > start:
                # Label the accepted auxiliary group once. A be + participle
                # pattern may also describe a state, as in "is closed".
                key = (tense, span[0], span[1])
                if word in _HAVE:
                    constructions[key] = "past_perfect" if word == "had" else "present_perfect"
                elif word in _BE:
                    constructions[key] = "passive" if last_passive == end else "progressive"
        list_end = segment[-1].end if size - last_nonfinite <= 5 else -1
    return present, past
