"""Locate sentence cues in the existing reader projection, without parsing the book again."""

from __future__ import annotations

import re
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass

from .language import ResolvedLanguage, compile_pattern
from .language_data import GERMAN_ARTICLE_CONTRACTIONS
from .paragraph_evidence import ParagraphEvidence
from .quotation import quotation_pair
from .text_normalization import CountingText, counting_view

# The same forms drive the matcher and the disclosure in the chapter comparison.
_RANGE_FORMS = {
    "de": (("ohne", "neben", "gegenüber", "hinter", "über", "unter", "zwischen"),
           ("besser gesagt", "genauer gesagt", "richtiger gesagt", "oder vielmehr",
            "ich meine", "ich meinte", "stimmt so nicht", "stimmt so auch nicht", "ich korrigiere mich",
            "ich nehme das zurück", "anders gesagt", "nein", "quatsch", "ach was", "verzeihung",
            "will sagen", "korrektur", "wobei", "oder besser"),
           ("weil", "nämlich", "deshalb", "deswegen", "das heißt", "mit anderen Worten",
            "denn", "darum", "aus diesem Grund", "der Grund dafür", "der Grund ist",
            "daher", "folglich", "zumal", "aufgrund", "wegen", "da", "damit", "vor lauter",
            "aus einem Grund", "aus einem einfachen Grund", "aus dem Grund", "aus gutem Grund")),
    "en": (("without", "beside", "beneath", "beyond", "near", "behind", "between"),
           ("or rather", "more precisely", "more accurately", "to be precise", "I mean", "I meant",
            "let me rephrase", "let me correct myself", "I take that back", "I should say",
            "scratch that", "I stand corrected", "no", "sorry", "make that", "strike that", "I beg your pardon",
            "or to put it", "or better", "correction"),
           ("because", "that is why", "that's why", "that’s why", "the reason is", "in other words",
            "therefore", "since", "so", "for", "which is why", "as a result", "for this reason",
            "owing to", "due to", "hence", "consequently", "so that", "for fear of", "for being",
            "the reason", "that is to say")),
    "fr": (("sous", "sans", "avec", "avant", "après", "derrière", "entre"),
           ("ou plutôt", "plus précisément", "je veux dire", "je me corrige"),
           ("parce que", "puisque", "autrement dit", "c’est pourquoi", "c'est pourquoi")),
    "es": (("sobre", "bajo", "sin", "con", "antes", "después", "detrás", "entre"),
           ("o mejor dicho", "mejor dicho", "más precisamente", "quiero decir", "me corrijo"),
           ("porque", "puesto que", "por eso", "es decir", "en otras palabras")),
    "it": (("sotto", "senza", "con", "prima", "dopo", "dietro", "tra", "fra"),
           ("o meglio", "più precisamente", "voglio dire", "mi correggo"),
           ("perché", "poiché", "per questo motivo", "in altre parole", "cioè")),
    "pt": (("sobre", "sob", "sem", "com", "antes", "depois", "atrás", "entre"),
           ("ou melhor", "mais precisamente", "quero dizer", "retifico"),
           ("porque", "por isso", "pois", "ou seja", "em outras palavras")),
    "nl": (("over", "onder", "zonder", "met", "voor", "na", "achter", "tussen"),
           ("of liever", "beter gezegd", "ik bedoel", "ik bedoelde"),
           ("omdat", "daarom", "namelijk", "met andere woorden", "dat wil zeggen")),
}
_RANGE_KEYS = ("fragment", "correction", "explanation")
_SINGLE_WORD = re.compile(r"""^\W*?([^\W\d_]+)\.[”’"'»«“)\]]*\s*$""")


# The highlighted opener follows up to three unmarked discourse particles.
_PARTICLES = {"de": "nur|noch|schon|wieder|bloß|erst|auch|und|aber|nicht|dann|doch|lieber|ausgerechnet|vielleicht|also|ach",
              "en": "just|only|still|again|even|and|but|not|then|perhaps|oh|why"}
_OPENERS = {
    "de": ("hinterm", "unterm", "übers", "überm", "vorm", "vors", "was für", "wie", "so", "solch", "kein",
           "keine", "keinen", "dieser", "diese", "dieses", "mein", "meine", "sein", "seine",
           "ihr", "ihre", "unser", "unsere", "dein", "deine"),
    "en": ("what a", "what an", "how", "so", "such", "too", "all", "me", "no", "another", "some", "any",
           "one", "my", "our", "your", "his", "her", "its", "their", "this", "these", "those", "every"),
}
_CLAUSE_WORD = {
    "de": re.compile(r"\b(?:ich|du|er|sie|es|wir|man|sei|seien|wäre|wären|würde|würden|hätte|hätten)\b", re.I),
    "en": re.compile(r"\b(?:I|you|he|she|it|we|they|who|will|would|must|shall|should|can|could|may|might|ought)\b", re.I),
}
# Restrict consideration of highly polysemous forms to local clause or repair boundaries.
_BREAKS = ",:;–—-"
_MENTION = re.compile(r"\b(?:word|term|phrase|conjunction|expression|Wort|Ausdruck|Konjunktion|Begriff)\s*$", re.I)
_TEMPORAL = re.compile(r"\b(?:ever|(?:has|had|have)(?:n[’']t)?|years?|months?|days?|hours?|minutes?|long|ago|time)\b|[’'](?:ve|s|d)\b", re.I)
_CLAUSE = re.compile(
    r"(?:(?i:I|you|he|she|we|they|it|there|this|that|(?:the|an?|my|his|her|our|their)\s+\w+)"
    r"|[A-Z][a-z]+)\b\s+\w"
)
_GERMAN_SUBJECT = re.compile(r"(?:ich|du|er|sie|es|wir|man|sich|ihr|der|die|das|ein\w*|mein\w*|dein\w*|sein\w*)\s+\w", re.I)
_INTERRUPT = {"no", "nein", "sorry", "verzeihung", "korrektur", "correction", "quatsch", "ach was", "wobei",
              "i beg your pardon"}
_RELATIVE = {
    "de": re.compile(r",\s*(?:(?:an|in|mit|von|auf|für|über|aus)\s+)?(?:de[rnms]|die|das|denen|dessen|deren|wo)\b", re.I),
    "en": re.compile(r"\s+(?:who|whom|whose|which|where|when)\b", re.I),
}
_DENIAL_LEFT = re.compile(r"\b(?:no|nein|oh|ach)\W*$", re.I)
_DENIAL_RIGHT = re.compile(r"\W*(?:no|nein|not|nicht|(?:gewiß|gewiss|sicher|certainly|definitely)\s+(?:nicht|not))\b", re.I)
_CHANGE = re.compile(r"(?:(?:the|an?|die|den|der|das|eine?n?)\s+)?(?:other|another|ander\w*)\b", re.I)


def _correction(form: str, left: str, right: str) -> bool:
    # Repeated denials and emphatic answers need no preceding repair.
    if form in ("no", "nein") and (_DENIAL_LEFT.search(left) or _DENIAL_RIGHT.match(right)):
        return False
    if form in ("verzeihung", "sorry") and re.match(r"\W*(?:dass|daß|that|if|wenn)\b", right, re.I):
        return False
    if form in _INTERRUPT:
        # A detached answer does not itself supply both a reparandum and a replacement.
        return (bool(left) and bool(right) and left[-1] in _BREAKS and right[0] in _BREAKS and
                bool(re.search(r"\w", left)) and bool(re.search(r"\w", right)))
    if form in ("scratch that", "strike that", "make that"):
        return (not left or left[-1] in _BREAKS) and bool(right)
    if form in ("i mean", "i meant", "ich meine", "ich meinte"):
        if re.match(r"\W*(?:nur|bloß|jedes|es|was ich meine|just|only|every|what I mean)\b", right, re.I):
            return False
        return (bool(right) and (right[0] in _BREAKS or
                (bool(left) and left[-1] in _BREAKS) or _CHANGE.match(right) is not None))
    if form in ("more precisely", "more accurately", "genauer gesagt", "besser gesagt", "i should say"):
        return ((bool(right) and right[0] in _BREAKS) or (bool(left) and left[-1] in _BREAKS))
    return True


def _explanation(form: str, left: str, right: str) -> bool:
    if not re.search(r"\w", right):
        return False
    if form in ("da", "damit"):
        return ((not left or left[-1] in _BREAKS) and bool(_GERMAN_SUBJECT.match(right))
                and (bool(left) or "," in right))
    if form == "the reason":
        return bool(re.match(r"[^.!?,;]{1,60}\b(?:is|was|being)\b", right, re.I))
    if form == "denn":
        return not left or left[-1] in _BREAKS
    if form in ("for", "so"):
        return (bool(left) and left[-1] in _BREAKS and _CLAUSE.match(right) is not None
                and not right.lower().startswith("that "))
    if form == "since":
        return not _TEMPORAL.search(left) and _CLAUSE.match(right) is not None
    return True


def _in_context(key: str, match: re.Match[str], language: str) -> bool:
    text = match.string
    # Inspect bounded, local context. An isolated quoted term and quoted dialogue differ.
    left = text[max(0, match.start(1) - 96):match.start(1)].rstrip()
    right = text[match.end(1):match.end(1) + 96].lstrip()
    if left and right and quotation_pair(left[-1], right[0], language):
        return False
    if language == "de" and match[1] == "Wegen" and left and (left[-1].isalnum() or left[-1] in ")]"):
        return False
    if _MENTION.search(left):
        return False
    form = " ".join(match[1].lower().split())
    return _correction(form, left, right) if key == "correction" else _explanation(form, left, right)


def _nominal_tail(form: str, tail: str, language: str) -> bool:
    words = re.findall(r"\w+", tail)
    if not words or _CLAUSE_WORD[language].search(tail) or ";" in tail:
        return False
    if form == "no" and words[0].lower() == "no":
        return False
    if form in ("wie", "how", "so", "too"):
        return len(words) <= 4 and ("," in tail or "!" in tail or "?" in tail)
    if language == "de":
        # Coordinated phrases can have a non-finite tail. Inspect the first group.
        head = re.findall(r"\w+", tail.partition(",")[0])
        if not head:
            return False
        if form == "das" and words[0].endswith("t") and not words[0][0].isupper():
            return False
        return head[-1][0].isupper() or words[-1].lower() in {
            "mir", "dir", "ihm", "ihr", "uns", "euch", "ihnen", "mich", "dich", "sich", "ihn",
        } or (words[-1].endswith(("en", "e", "es")) and (len(words) == 1 or words[-2] in {"die", "den", "das"}))
    if form == "me":
        return tail.lstrip().startswith(",")
    # Reject common finite endings that the lexical tense list misses.
    return len(words) < 2 or not words[-1].lower().endswith(("s", "ed"))


def _phrase(match: re.Match[str], language: str, sentence: CountingText, first_verb: int) -> bool:
    # A trailing relative clause can have its own finite predicate. Never discard
    # a following main clause after another comma.
    limit = len(sentence.text)
    relative = _RELATIVE[language].search(sentence.text, match.end(1))
    if relative and "," not in sentence.text[relative.end():]:
        limit = relative.start()
    span = sentence.source_span(0, limit)
    if span is None or first_verb < span[1]:
        return False
    tail = sentence.text[match.end(1):limit]
    return _nominal_tail(match[1].lower(), tail, language)


def _patterns(forms: dict[str, tuple[str, ...]], language: str) -> dict[str, re.Pattern[str]]:
    patterns = {}
    for key, phrases in forms.items():
        alternatives = "|".join(r"\s+".join(map(re.escape, phrase.split())) for phrase in sorted(phrases, key=len, reverse=True))
        prefix = ""
        if key == "fragment":
            prefix = r"^\W*"
            if language in _PARTICLES:
                prefix += rf"(?:(?:{_PARTICLES[language]})\b,?\s+){{0,3}}"
        patterns[key] = compile_pattern(prefix + rf"\b({alternatives})\b")
    return patterns


@dataclass(frozen=True)
class RangeCues:
    language: str
    forms: dict[str, tuple[str, ...]]
    patterns: dict[str, re.Pattern[str]]

    @classmethod
    def for_language(cls, language: ResolvedLanguage) -> RangeCues:
        code = language.key
        forms = dict(zip(_RANGE_KEYS, _RANGE_FORMS[code], strict=True)) if code in _RANGE_FORMS else {}
        if code in _OPENERS:
            contractions = sorted(GERMAN_ARTICLE_CONTRACTIONS) if code == "de" else []
            forms["fragment"] = tuple(dict.fromkeys((*forms["fragment"], *language.lexicon["prepositions"],
                                                     *contractions, *language.lexicon["articles"], *_OPENERS[code])))
        return cls(code, forms, _patterns(forms, code))

    @property
    def method(self) -> str:
        if not self.forms:
            return "unavailable"
        return "context/1" if self.language in _OPENERS else "literal/1"

    def predicate_positions(self, evidence: ParagraphEvidence) -> list[int]:
        if self.language not in _OPENERS or not (tense := evidence.get("tense")):
            return []
        return sorted([s["start"] for s in tense["present"]["spans"]] +
                      [s["start"] for s in tense["past"]["spans"]])

    def _fragment_pattern(self, words: int) -> re.Pattern[str] | None:
        rule = self.patterns["fragment"]
        if self.language in _OPENERS:
            return rule if 2 <= words <= 16 else None
        if words == 1:
            return _SINGLE_WORD
        return rule if words <= 4 else None

    def find(self, paragraph: str, start: int, end: int, words: int,
             verbs: list[int]) -> Iterator[tuple[str, int, int]]:
        if not self.forms:
            return
        sentence = counting_view(paragraph[start:end])
        contextual = self.language in _OPENERS
        pos = bisect_left(verbs, start)
        first_verb = verbs[pos] - start if pos < len(verbs) else end - start
        for key, rule in self.patterns.items():
            pattern = self._fragment_pattern(words) if key == "fragment" else rule
            if pattern is None:
                continue
            for match in pattern.finditer(sentence.text):
                if contextual:
                    if key == "fragment":
                        if not _phrase(match, self.language, sentence, first_verb):
                            continue
                    elif not _in_context(key, match, self.language):
                        continue
                if (cue := sentence.source_span(*match.span(1))) is not None:
                    yield key, start + cue[0], start + cue[1]
                    break
