"""Locate sentence cues in the existing reader projection, without parsing the book again."""

from __future__ import annotations

import re
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property

from .grammatical_tense import nominal_roots
from .language import (
    CUE_WORD_RE,
    ResolvedLanguage,
    compile_pattern,
    get_language_profile,
    starter_presets,
)
from .language_data import GERMAN_ARTICLE_CONTRACTIONS, GERMAN_MODAL_PAST
from .models import CorpusConfig
from .paragraph_evidence import ParagraphEvidence
from .quotation import quotation_pair
from .tense import TenseMatcher
from .text_normalization import CountingText, counting_view
from .unmarked_speech import VERBS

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
            "or to put it", "or better", "correction", "that's not quite right", "that’s not quite right",
            "that is not quite right"),
           ("because", "that is why", "that's why", "that’s why", "the reason is", "in other words",
            "therefore", "since", "so", "for", "which is why", "as a result", "for this reason",
            "owing to", "due to", "hence", "consequently", "so that", "so as", "for fear of", "for being",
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
    "de": re.compile(r"\b(?:ich|du|er|sie|es|wir|man)\b", re.I),
    "en": re.compile(r"\b(?:I|you|he|she|it|we|they|who)\b", re.I),
}
_AUXILIARY = {
    "de": re.compile(r"\b(?:sei|seien|(?:wär|würd|hätt|könnt|dürft|müsst|möcht)e(?:n|st|t)?)\b", re.I),
    "en": re.compile(r"\b(?:will|would|must|shall|should|can|could|may|might|ought)\b", re.I),
}
# Restrict consideration of highly polysemous forms to local clause or repair boundaries.
_BREAKS = ",:;–—-"
_MENTION = re.compile(r"\b(?:word|term|phrase|conjunction|expression|Wort|Ausdruck|Konjunktion|Begriff)\s*$", re.I)
_TEMPORAL = re.compile(r"\b(?:ever|(?:has|had|have)(?:n[’']t)?|years?|months?|days?|hours?|minutes?|long|ago|time)\b|[’'](?:ve|s|d)\b", re.I)
_CLAUSE = re.compile(
    r"(?:(?i:I|you|he|she|we|they|it|there|this|that|(?:the|an?|my|his|her|our|their)\s+\w+)"
    r"|[A-Z][a-z]+)\b\s+\w"
)
# A negative subject can follow causal "for". Require evidence of a
# predicate after a short nominal group, optionally extended with "of".
_NEGATIVE_SUBJECT = re.compile(
    r"not\s+(?:an?|one)\s+(?:[^\W\d_]+\s+){1,2}(?:of\s+(?:[^\W\d_]+\s+){1,2})?"
    r"(?:is|was|has|had|does|did|could|would|can|will)\b", re.I,
)
_GERMAN_SUBJECT = re.compile(r"(?:ich|du|er|sie|es|wir|man|sich|ihr|der|die|das|ein\w*|mein\w*|dein\w*|sein\w*)\s+\w", re.I)
_INTERRUPT = {"no", "nein", "sorry", "verzeihung", "korrektur", "correction", "quatsch", "ach was", "wobei",
              "i beg your pardon"}
_RELATIVE = {
    "de": re.compile(r",\s*(?:(?:an|in|mit|von|auf|für|über|aus)\s+)?(?:de[rnms]|die|das|denen|dessen|deren|wo)\b", re.I),
    "en": re.compile(r"\s+(?:who|whom|whose|which|where|when|that)\b", re.I),
}
_DENIAL_LEFT = re.compile(r"\b(?:no|nein|oh|ach)\W*$", re.I)
_DENIAL_RIGHT = re.compile(r"\W*(?:no|nein|not|nicht|(?:gewiß|gewiss|sicher|certainly|definitely)\s+(?:nicht|not))\b", re.I)
_CHANGE = re.compile(r"(?:(?:the|an?|die|den|der|das|eine?n?)\s+)?(?:other|another|ander\w*)\b", re.I)
_IMPERSONAL_SUBJECT = {"de": {"es", "das"}, "en": {"it", "that"}}
_GERMAN_MODAL = re.compile(GERMAN_MODAL_PAST)
_TO_INFINITIVE = {"want", "wanted", "need", "needed", "have", "had", "ought"}
_NEGATION = re.compile(r"\b([a-z]+)n['’]t\b")


def _expand_negation(match: re.Match[str]) -> str:
    return {"ca": "can", "wo": "will", "sha": "shall"}.get(match[1], match[1]) + " not"


def _parallel_repair(previous: str, replacement: str, language: str) -> bool:
    """Test a marked restart for a single substitution in a short clause frame."""
    if max(len(previous), len(replacement)) > 96 or re.search(r"[,;:!?]", previous + replacement):
        return False
    profile = get_language_profile(language)
    lexicon = profile.lexicon

    def clause(text: str) -> list[str]:
        if language == "en":
            # Keep negation explicit in couldn't, won't and can't.
            text = _NEGATION.sub(_expand_negation, text)
        words = CUE_WORD_RE.findall(text)
        # A modal takes a bare infinitive where a corresponding periphrasis
        # can take a marked one ("I could go" / "I had to go").
        if language == "en" and len(words) >= 4 and words[2] == "to" and words[1] in _TO_INFINITIVE:
            del words[2]
        return words

    before = clause(counting_view(previous).text.casefold())
    after = clause(replacement.casefold())
    if len(before) < 3 or len(before) != len(after) or before[0] != after[0]:
        return False
    if before[0] not in starter_presets(language)[1] and before[0] not in _IMPERSONAL_SUBJECT[language]:
        return False
    # Keep a lexical complement. Matching pronouns and function words alone
    # can also be a denial or a change of topic.
    for words in (before, after):
        head = words[1]
        if not (head in lexicon["modals"] or head in lexicon["auxiliaries"] or _AUXILIARY[language].fullmatch(head)
                or (language == "de" and _GERMAN_MODAL.fullmatch(head))
                or (language == "en" and head in _TO_INFINITIVE)):
            return False
        if all(w in profile.function_words or w in ("not", "nicht") for w in words[2:]):
            return False
    return sum(a != b for a, b in zip(before, after, strict=True)) == 1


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
    if form == "darum" and re.search(r"\b(?:geht|ging|bitte|bat|kümmert|kümmerte|dreht|drehte)\b[^,;:]{0,32}$", left, re.I):
        return False
    if form == "so that" and re.match(r"(?:is|was|would|will|can|could|seems|means)\b", right, re.I):
        return False
    if form == "the reason":
        return bool(re.match(r"[^.!?,;]{1,60}\b(?:is|was|being)\b", right, re.I))
    if form == "denn":
        return not left or left[-1] in _BREAKS
    if form == "so as":
        return bool(re.match(r"(?:not\s+)?to\s+[^\W\d_]", right, re.I))
    if form in ("for", "so"):
        if not left or left[-1] not in _BREAKS or right.lower().startswith("that "):
            return False
        if re.match(r"not\s", right, re.I):
            return form == "for" and _NEGATIVE_SUBJECT.match(right) is not None
        return _CLAUSE.match(right) is not None
    if form == "since":
        # Fronted temporal clauses put the perfect auxiliary on the right.
        main = right.partition(",")[2]
        perfect = re.match(r"(?:I|you|he|she|we|they|it|[A-Z]\w*)"
                           r"(?:[’'](?:ve|s|d)|\s+(?:have|has|had))\s+"
                           r"(?:been|had|seen|known|felt|lived|\w+ed)\b", main.strip(), re.I)
        return not perfect and not _TEMPORAL.search(left) and _CLAUSE.match(right) is not None
    return True


def _in_context(key: str, match: re.Match[str], language: str, *, custom_quotes: bool, previous: str) -> bool:
    text = match.string
    # Inspect bounded, local context. An isolated quoted term and quoted dialogue differ.
    left = text[max(0, match.start(1) - 96):match.start(1)].rstrip()
    right = text[match.end(1):match.end(1) + 96].lstrip()
    # Merged evidence keeps the outer range of nested quotation marks.
    if not custom_quotes and left and right and quotation_pair(left[-1], right[0], language):
        return False
    if language == "de" and match[1] == "Wegen" and left and (left[-1].isalnum() or left[-1] in ")]"):
        return False
    if _MENTION.search(left):
        return False
    form = " ".join(match[1].lower().split())
    if key != "correction":
        return _explanation(form, left, right)
    initial = match.start(1) <= 96 and not re.search(r"\w", left)
    if form.endswith("not quite right"):
        return bool(previous and initial and len(text) - match.end(1) <= 96 and not re.search(r"[\w?]", right))
    if previous and initial and form in _INTERRUPT and right and right[0] in _BREAKS:
        return len(text) - match.end(1) <= 96 and _parallel_repair(previous, right[1:], language)
    return _correction(form, left, right)


def _nominal_tail(form: str, tail: str, language: str) -> bool:
    words = re.findall(r"\w+", tail)
    if not words or _CLAUSE_WORD[language].search(tail) or _AUXILIARY[language].search(tail) or ";" in tail:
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


def _phrase(match: re.Match[str], language: str, sentence: CountingText,
            verbs: list[int], start: int, end: int, *, parsed: bool) -> bool:
    # A trailing relative clause can have its own predicate. Two groups can
    # indicate a resumed main clause even without a comma ("which he saw went past").
    pos = bisect_left(verbs, start)
    # Parsed evidence already excludes predicates inside relative clauses.
    if parsed and pos < len(verbs) and verbs[pos] < end:
        return False
    # A comma pair can close a relative clause before the nominal
    # phrase continues. Check both outer parts for a resumed predicate.
    relative = _RELATIVE[language].search(sentence.text, match.end(1) + 1)
    if relative and sentence.text[:relative.start()].rstrip().endswith(",") == (language == "en"):
        close = sentence.text.find(",", relative.end())
        if close >= 0 and "," not in sentence.text[close + 1:]:
            inside = sentence.source_span(relative.start(), close)
            if inside and (pos == len(verbs) or verbs[pos] >= start + inside[0]):
                resumed = bisect_left(verbs, start + inside[1], lo=pos)
                tail = sentence.text[close + 1:].strip()
                if (resumed == len(verbs) or verbs[resumed] >= end) and (
                    not re.search(r"\w", tail) or re.match(
                        r"(?:with|without|in|on|under|beside|behind)\b" if language == "en"
                        else r"(?:mit|ohne|in|auf|unter|neben|hinter)\b", tail, re.I
                    )
                ):
                    return _nominal_tail(match[1].lower(), sentence.text[match.end(1):relative.start()].rstrip(", "), language)
    if pos + 1 < len(verbs) and verbs[pos + 1] < end:
        return False
    first_verb = verbs[pos] - start if pos < len(verbs) else end - start
    limit = len(sentence.text)
    # Require a nominal head before the relative marker ("all that way").
    if relative and "," not in sentence.text[relative.end():]:
        if first_verb < end - start and _AUXILIARY[language].search(sentence.text, relative.end()):
            return False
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


@dataclass(slots=True)
class _RawPredicates:
    """Project counting coordinates only once, on the first candidate in a paragraph."""

    source: TenseMatcher | list[int] | None
    model: str | None = None
    starts: list[int] | None = None
    nominals: tuple[tuple[int, int, int], ...] = ()

    def positions(self, paragraph: str) -> list[int] | None:
        if self.source is not None:
            view = counting_view(paragraph)
            source, self.source = self.source, None
            if isinstance(source, TenseMatcher):
                present, past = source.spans(view.text)
                source = [a for a, _ in present + past]
            starts = []
            for a in source:
                # Only the predicate start is needed. A word's end can fall
                # inside a reordered Unicode cluster while its start is exact.
                span = view.source_span(a, a)
                if span is None:
                    return None
                starts.append(span[0])
            self.starts = sorted(starts)
            if self.model:
                self.nominals = tuple(
                    (left[0], noun[0], noun[1])
                    for a, b, c in nominal_roots(view.text, self.model)
                    if (left := view.source_span(a, a)) and (noun := view.source_span(b, c))
                )
        return self.starts

    def nominal_head(self, paragraph: str, start: int, end: int) -> tuple[int, int] | None:
        """Only admit a modified noun that accounts for the complete utterance."""
        i = bisect_left(self.nominals, (start, 0, 0))
        if i < len(self.nominals):
            left, head, right = self.nominals[i]
            if right <= end and not re.search(r"\w", paragraph[start:left] + paragraph[right:end]):
                return head, right
        return None


@dataclass(frozen=True)
class RangeCues:
    language: str
    forms: dict[str, tuple[str, ...]]
    patterns: dict[str, re.Pattern[str]]
    model: str | None
    custom_quotes: bool

    @classmethod
    def for_language(cls, language: ResolvedLanguage, *, model: str | None = None,
                     custom_quotes: bool = False) -> RangeCues:
        code = language.key
        forms = dict(zip(_RANGE_KEYS, _RANGE_FORMS[code], strict=True)) if code in _RANGE_FORMS else {}
        if code in _OPENERS:
            contractions = sorted(GERMAN_ARTICLE_CONTRACTIONS) if code == "de" else []
            forms["fragment"] = tuple(dict.fromkeys((*forms["fragment"], *language.lexicon["prepositions"],
                                                     *contractions, *language.lexicon["articles"], *_OPENERS[code])))
        patterns = _patterns(forms, code)
        if code in VERBS and not custom_quotes:
            forms["unmarked"] = VERBS[code]
        return cls(code, forms, patterns, model if code in _OPENERS else None, custom_quotes)

    @cached_property
    def _default_verbs(self) -> TenseMatcher:
        return TenseMatcher(CorpusConfig(language=self.language), get_language_profile(self.language))

    @property
    def contextual(self) -> bool:
        return self.language in _OPENERS

    @property
    def method(self) -> str:
        if not self.forms:
            return "unavailable"
        if self.model:
            return "context/7"
        return "context/6" if self.contextual else "literal/1"

    def predicate_positions(self, evidence: ParagraphEvidence) -> list[int] | _RawPredicates:
        """Use syntactic groups before tense filtering or the language's default verb evidence."""
        if not self.contextual:
            return []
        if not (tense := evidence.get("tense")):
            return _RawPredicates(None)
        if grammar := tense.get("grammar"):
            # Preserve verb groups excluded from tense counts by scope or mood.
            # Keep each chain together, including auxiliaries and modal forms.
            return _RawPredicates([
                group["components"][0][0] for group in grammar["groups"]
                if group.get("reason") != "missing_finite" and not group.get("in_relative_clause")
            ], model=self.model)
        basis = tense.get("context", {}).get("basis")
        if basis == "grammar":
            return _RawPredicates(None)
        if (basis != "lexical" or tense["present"]["status"] != "available"
                or tense["past"]["status"] != "available"):
            return _RawPredicates(self._default_verbs)
        return sorted([s["start"] for s in tense["present"]["spans"]] +
                      [s["start"] for s in tense["past"]["spans"]])

    def quoted_terms(self, paragraph: str, evidence: ParagraphEvidence) -> frozenset[tuple[int, int]]:
        """Find whole quoted expressions in reader coordinates, including uncaptured delimiters."""
        if not self.contextual:
            return frozenset()
        terms = set()
        for span in evidence["layers"]["dialogue"].get("quotation_ranges", ()):
            start, end = span
            while start < end and not paragraph[start].isalnum():
                start += 1
            while start < end and not paragraph[end - 1].isalnum():
                end -= 1
            if start < end:
                terms.add((start, end))
        return frozenset(terms)

    def _fragment_pattern(self, words: int) -> re.Pattern[str] | None:
        rule = self.patterns["fragment"]
        if self.contextual:
            return rule if 2 <= words <= 16 else None
        if words == 1:
            return _SINGLE_WORD
        return rule if words <= 4 else None

    def find(self, paragraph: str, start: int, end: int, words: int,
             verbs: list[int] | _RawPredicates,
             quotations: frozenset[tuple[int, int]], *, previous: str = "") -> Iterator[tuple[str, int, int]]:
        if not self.forms:
            return
        sentence = counting_view(paragraph[start:end])
        contextual = self.contextual
        for key, rule in self.patterns.items():
            pattern = self._fragment_pattern(words) if key == "fragment" else rule
            if pattern is None:
                continue
            if contextual and key == "fragment":
                positions = verbs if isinstance(verbs, list) else verbs.positions(paragraph)
                if positions is None:
                    continue
                match = pattern.search(sentence.text)
                if match and _phrase(match, self.language, sentence, positions, start, end, parsed=bool(self.model)):
                    if (cue := sentence.source_span(*match.span(1))) is not None:
                        yield key, start + cue[0], start + cue[1]
                elif isinstance(verbs, _RawPredicates) and (head := verbs.nominal_head(paragraph, start, end)):
                    yield key, *head
                continue
            for match in pattern.finditer(sentence.text):
                cue = sentence.source_span(*match.span(1))
                if cue is None:
                    continue
                hit = start + cue[0], start + cue[1]
                if contextual and (hit in quotations or not _in_context(
                    key, match, self.language, custom_quotes=self.custom_quotes, previous=previous,
                )):
                    continue
                yield key, *hit
                break
