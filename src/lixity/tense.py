"""Shared lexical tense counting with curated finite-form precedence.

Productive endings may collide with explicitly listed present forms. This
matcher rejects those contradictory past candidates. German perfect constructions
own their auxiliary and participle instead of double counting: listed pairs or
productive candidates in a bounded head context. Unlicensed combinations
retain the finite auxiliary where available.
"""

import re
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from typing import Any

from .english_tense import combined_english_hits, english_spans
from .language import ResolvedLanguage, compile_pattern
from .language_data import (
    DUTCH_SUBJECT_PAST,
    GERMAN_ARTICLE_CONTRACTIONS,
    GERMAN_PERFECT_FORMS,
    GERMAN_PERFECT_PARTICIPLES,
    GERMAN_PRODUCTIVE_PARTICIPLE,
    LANGUAGE_PATTERNS,
    PROFILE_DATA,
)
from .lexical_context import (
    GERMAN_EXTRA_PARTICIPLES,
    passive_part,
    perfect_pair,
    portuguese_preterite,
    skip_surface,
)
from .models import CorpusConfig
from .quotation import QuotationAnalysis

_WORD = re.compile(r"\w+")
_BLANK_LINE = re.compile(r"\n\s*\n")
_PERFECT_MAX_CLAUSE_WORDS = 12
_CLAUSE_END = re.compile(r"[.!?,;:…]|\n\s*\n")
_EXISTENTIAL = {"es": {"hay"}, "pt": {"há"}}
_GERMAN_GE_ADJECTIVES = frozenset({
    "gelben", "genauen", "gemeinen", "geringen", "gesamten", "gesunden",
    "gewissen", "geraden", "geheimen", "getreuen", "gewohnten",
})
_ITALIAN_NOUN_HOMOGRAPHS = frozenset({"porta", "porto", "lavoro", "aspetto"})
_ITALIAN_DETERMINERS = frozenset({
    "il", "lo", "la", "i", "gli", "le", "un", "uno", "una",
    "del", "dello", "della", "dei", "degli", "delle",
    "al", "allo", "alla", "ai", "agli", "alle",
    "dal", "dallo", "dalla", "dai", "dagli", "dalle",
    "nel", "nello", "nella", "nei", "negli", "nelle",
    "sul", "sullo", "sulla", "sui", "sugli", "sulle",
    "col", "coi",
    "questo", "questa", "quel", "quello", "quella",
    "mio", "mia", "tuo", "tua", "suo", "sua", "nostro", "nostra", "vostro", "vostra",
})
_ITALIAN_ELIDED_DETERMINERS = frozenset({"l", "un", "dell", "all", "dall", "nell", "sull"})


def _curated_word_set(pattern: str) -> frozenset[str]:
    if not pattern:
        return frozenset()
    return frozenset(w.lower() for w in pattern[3:-3].split("|"))


def _after_german_article_contraction(
    text: str, tokens: Sequence[tuple[int, int, str, str]], index: int,
) -> bool:
    if index == 0 or tokens[index - 1][3] not in GERMAN_ARTICLE_CONTRACTIONS:
        return False
    gap = text[tokens[index - 1][1]:tokens[index][0]]
    return gap.isspace() and _BLANK_LINE.search(gap) is None


def _after_italian_determiner(
    text: str, tokens: Sequence[tuple[int, int, str, str]], index: int,
) -> bool:
    if index == 0:
        return False
    prev_low = tokens[index - 1][3]
    gap = text[tokens[index - 1][1]:tokens[index][0]]
    if prev_low in _ITALIAN_DETERMINERS:
        return gap.isspace() and _BLANK_LINE.search(gap) is None
    if prev_low in _ITALIAN_ELIDED_DETERMINERS:
        return gap in {"'", "’"}
    return False


def tense_method(config: CorpusConfig) -> str:
    """An explicit override of either pattern switches both buckets to independent matches."""
    if config.tense_model:
        return "grammar"
    if config.praesens_regex is not None or config.praeteritum_regex is not None:
        return "custom"
    return "lexical"


class TenseMatcher:
    """Count effective cues; explicit overrides retain independent matching."""

    def __init__(self, config: CorpusConfig, language: ResolvedLanguage) -> None:
        self._has_lexical_cues = bool(language.praesens_regex or language.praeteritum_regex)
        self._present = compile_pattern(language.praesens_regex)
        self._past = compile_pattern(language.praeteritum_regex)
        self._protect_finite_forms = tense_method(config) != "custom"
        curated = PROFILE_DATA[language.key]
        self._curated_present_words = _curated_word_set(curated["praesens_regex"])
        self._curated_past_words = _curated_word_set(curated["praeteritum_regex"])
        self._pronouns = frozenset(word.lower() for word in language.lexicon.get("pronouns", ()))
        self._german = language.key == "de"
        self._english = language.key == "en"
        self._language = language.key
        self._curated_present_words = self._curated_present_words.union(_EXISTENTIAL.get(language.key, ()))
        self._ambiguous = self._curated_present_words & self._curated_past_words
        self._italian = language.key == "it"
        self._model = config.tense_model
        self._scope = config.tense_scope
        self._quotation = compile_pattern(config.dialogue_regex) if config.dialogue_regex is not None else None
        model_language = self._model.removeprefix("stanza:").split("_", 1)[0] if self._model else language.key
        if self._model and model_language != language.key:
            raise ValueError("The selected grammatical tense model does not match the explicit analysis language")
        self._perfect_auxiliaries = {
            form: GERMAN_PERFECT_PARTICIPLES[family] | GERMAN_EXTRA_PARTICIPLES[family]
            for family, forms in GERMAN_PERFECT_FORMS.items() for form in forms
        }
        self._sein_forms = frozenset(GERMAN_PERFECT_FORMS["sein"])
        self._haben_forms = frozenset(GERMAN_PERFECT_FORMS["haben"])
        self._known_participles = frozenset().union(*self._perfect_auxiliaries.values())
        self._productive_participle = compile_pattern(GERMAN_PRODUCTIVE_PARTICIPLE)
        self._function_words = language.function_words
        self._conjunctions = frozenset(word.lower() for word in language.lexicon.get("conjunctions", ()))
        self._productive_cache: dict[str, bool] = {}
        extras = LANGUAGE_PATTERNS.get(language.key, {}).get("praeteritum", [])
        single_pats = [f"(?:{e})" for e in extras if r"\s" not in e]
        self._single_past_re = compile_pattern("|".join(single_pats)) if single_pats else None
        # The Dutch weak past has a separate subject-led pattern. Auxiliary
        # patterns are handled by group licensing, never by a second scan.
        self._dutch_past = compile_pattern(DUTCH_SUBJECT_PAST) if language.key == "nl" else None
        self._single_past_cache: dict[str, bool] = {}

    def is_verb_token(self, word: str) -> bool:
        """Single-token lexical proxy for style analysis, independent of verb groups."""
        if not self._has_lexical_cues:
            return False
        if not self._protect_finite_forms:
            return bool(self._present.fullmatch(word) or self._past.fullmatch(word))
        return (word in self._curated_present_words or word in self._curated_past_words
                or self._is_single_productive_past(word))

    def _is_productive_participle(self, word: str) -> bool:
        hit = self._productive_cache.get(word)
        if hit is None:
            hit = (
                word not in self._function_words
                and word not in self._curated_present_words
                and word not in self._curated_past_words
                and not (self._german and word in _GERMAN_GE_ADJECTIVES)
                and self._productive_participle.fullmatch(word) is not None
            )
            self._productive_cache[word] = hit
        return hit

    def _is_single_productive_past(self, word: str) -> bool:
        if self._single_past_re is None:
            return False
        hit = self._single_past_cache.get(word)
        if hit is None:
            hit = self._single_past_re.fullmatch(word) is not None or (
                self._language == "pt" and portuguese_preterite(word)
            )
            self._single_past_cache[word] = hit
        return hit

    def _german_perfect_spans(
        self,
        text: str,
        word_tokens: Sequence[tuple[int, int, str, str]] | None = None,
    ) -> list[tuple[int, int, bool]]:
        """Bounded candidate spans, with positive licensing distinct from ambiguity."""
        tokens = (
            word_tokens
            if word_tokens is not None
            else [(m.start(), m.end(), m.group(), m.group().lower()) for m in _WORD.finditer(text)]
        )
        n_words = len(tokens)
        constructions: list[tuple[int, int, bool]] = []
        for index, (aux_start, aux_end, _aux_raw, aux_low) in enumerate(tokens):
            participles = self._perfect_auxiliaries.get(aux_low)
            if participles is None or (constructions and aux_start < constructions[-1][1]):
                continue
            if index and aux_low.endswith("en") and tokens[index - 1][3] == "zu":
                gap = text[tokens[index - 1][1]:aux_start]
                if gap.isspace() and not _BLANK_LINE.search(gap):
                    continue
            previous_end = aux_end
            best: tuple[int, int, bool] | None = None
            stop = min(n_words, index + _PERFECT_MAX_CLAUSE_WORDS + 1)
            for position in range(index + 1, stop):
                c_start, c_end, c_raw, word = tokens[position]
                separator = text[previous_end:c_start]
                if not separator.isspace() or ("\n\n" in separator or ("\n" in separator and _BLANK_LINE.search(separator))):
                    break
                is_known = word in self._known_participles
                productive = c_raw.islower() and self._is_productive_participle(word)
                if (
                    aux_low in self._sein_forms
                    and (is_known or productive)
                    and position + 1 < n_words
                ):
                    f_start, f_end, _f_raw, f_low = tokens[position + 1]
                    gap = text[c_end:f_start]
                    # Passive perfect has a second, distinct participial marker.
                    # https://grammis.ids-mannheim.de/progr@mm/1695
                    if f_low == "worden" and gap.isspace() and not ("\n\n" in gap or ("\n" in gap and _BLANK_LINE.search(gap))):
                        best = (aux_start, f_end, True)
                        break
                # Unknown ge-/-iert words can also be attributive adjectives.
                # Resolve the have-perfect only at a bounded clause/head edge,
                # never merely because an ending occurs before another word.
                head_edge = position + 1 == n_words or bool(
                    _CLAUSE_END.search(text[c_end:tokens[position + 1][0]])
                )
                if productive and head_edge and aux_low in self._haben_forms:
                    best = (aux_start, c_end, True)
                    previous_end = c_end
                    continue
                if is_known:
                    best = (aux_start, c_end, word in participles)
                    previous_end = c_end
                    continue
                if (
                    word in self._perfect_auxiliaries
                    or word in self._conjunctions
                    or word in self._curated_present_words
                    or word in self._curated_past_words
                ):
                    break
                previous_end = c_end
            if best is None and index > 0:
                clause_final = (
                    index + 1 == n_words
                    or not text[aux_end:tokens[index + 1][0]].isspace()
                    or _BLANK_LINE.search(text[aux_end:tokens[index + 1][0]]) is not None
                    or tokens[index + 1][3] in self._conjunctions
                )
                if clause_final:
                    next_start = aux_start
                    stop_back = max(-1, index - _PERFECT_MAX_CLAUSE_WORDS - 1)
                    for position in range(index - 1, stop_back, -1):
                        c_start, c_end, c_raw, word = tokens[position]
                        if constructions and c_start < constructions[-1][1]:
                            break
                        separator = text[c_end:next_start]
                        if not separator.isspace() or ("\n\n" in separator or ("\n" in separator and _BLANK_LINE.search(separator))):
                            break
                        is_known = word in self._known_participles
                        productive = c_raw.islower() and self._is_productive_participle(word)
                        if (
                            position == index - 1
                            and aux_low in self._sein_forms
                            and word == "worden"
                            and position > 0
                        ):
                            p_start, p_end, p_raw, p_word = tokens[position - 1]
                            p_sep = text[p_end:c_start]
                            if (
                                (not constructions or p_start >= constructions[-1][1])
                                and p_sep.isspace()
                                and not ("\n\n" in p_sep or ("\n" in p_sep and _BLANK_LINE.search(p_sep)))
                                and (p_word in self._known_participles or (p_raw.islower() and self._is_productive_participle(p_word)))
                            ):
                                best = (p_start, aux_end, True)
                                break
                        if is_known:
                            best = (c_start, aux_end, word in participles)
                            break
                        if position == index - 1 and productive:
                            best = (c_start, aux_end, aux_low in self._haben_forms)
                            break
                        if (
                            word in self._perfect_auxiliaries
                            or word in self._conjunctions
                            or word in self._curated_present_words
                            or word in self._curated_past_words
                        ):
                            break
                        next_start = c_start
            if best is not None:
                constructions.append(best)
        return constructions

    @property
    def english_defaults(self) -> bool:
        """Whether the English profile uses its unmodified lexical patterns."""
        return self._english and self._protect_finite_forms

    @property
    def reusable_paragraph_counts(self) -> bool:
        return self.english_defaults and self._model is None

    def count(
        self, text: str, *, quotation: QuotationAnalysis | None = None,
        _paragraph_hits: Mapping[str, tuple[int, int]] | None = None,
    ) -> tuple[int, int]:
        """Return present/past counts, preserving custom capture/zero-width cues."""
        if _paragraph_hits and self.reusable_paragraph_counts:
            hits = combined_english_hits(text, _paragraph_hits)
            if hits is not None:
                return hits
        present, past = self.spans(text, quotation=quotation)
        return len(present), len(past)

    def parts(self, parts: Sequence[str], *, quotation: QuotationAnalysis | None = None) -> list[dict[str, Any] | None]:
        """Resolve shared quotation context before counting individual paragraphs."""
        if self._model is None:
            return [None] * len(parts)
        from .grammatical_tense import grammatical_parts

        return list(grammatical_parts(parts, self._model, self._scope, self._quotation, quotation=quotation))

    def observation(self, text: str, quotation: QuotationAnalysis) -> dict[str, Any] | None:
        """Attach one paragraph's grammatical result to shared quotation context."""
        if self._model is None:
            return None
        from .grammatical_tense import grammatical_observation

        return grammatical_observation(text, self._model, self._scope, self._quotation,
                                       quotation_spans=quotation.quote_ranges, unclear_spans=quotation.unclear)

    def spans(
        self, text: str, *, observation: dict[str, Any] | None = None,
        quotation: QuotationAnalysis | None = None,
        constructions: dict[tuple[str, int, int], str] | None = None,
    ) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
        """Return effective cue ranges, including undrawable zero-width cues.

        Ranges address the supplied counting text. A perfect construction owns
        one past cue; lexical ambiguities retain the existing counting policy.
        The optional output map records only recognized lexical groups in this
        text, keyed by their counted bucket and the same half-open range.
        """
        if constructions is not None:
            constructions.clear()
        if self._model is not None:
            spans: dict[str, list[tuple[int, int]]] = {"present": [], "past": []}
            parts = text.split("\n\n")
            observations = [observation] if observation is not None else self.parts(parts, quotation=quotation)
            offset = 0
            for part, result in zip(parts, observations, strict=True):
                if result is None:
                    raise ValueError("Missing grammatical tense observation; no pattern fallback was used")
                for group in result["groups"]:
                    if group["selected"] and group["bucket"] in spans:
                        components = group["components"]
                        spans[group["bucket"]].append((offset + components[0][0], offset + components[-1][1]))
                offset += len(part) + 2
            return spans["present"], spans["past"]
        if not self._protect_finite_forms:
            return ([match.span() for match in self._present.finditer(text)],
                    [match.span() for match in self._past.finditer(text)])
        if self._english:
            return english_spans(text, self._curated_present_words, self._curated_past_words,
                                 self._is_single_productive_past, constructions=constructions)
        word_tokens = [(m.start(), m.end(), raw, raw.lower())
                       for m in _WORD.finditer(text) for raw in (m.group(),)]
        german_groups = self._german_perfect_spans(text, word_tokens) if self._german else []
        starts = [start for start, _, _ in german_groups]

        def consumed(start: int, end: int) -> bool:
            if not starts:
                return False
            index = bisect_right(starts, start) - 1
            return (index >= 0 and end <= german_groups[index][1]
                    and german_groups[index][2])

        past = []
        for start, end, licensed in german_groups:
            if licensed:
                past.append((start, end))
                if constructions is not None:
                    constructions["past", start, end] = "perfect"
        suppressed: set[int] = set()
        for i, (start, end, raw, word) in enumerate(word_tokens):
            if i in suppressed or consumed(start, end):
                continue
            previous = ""
            if i:
                gap = text[word_tokens[i - 1][1]:start]
                if gap.isspace() and not _BLANK_LINE.search(gap):
                    previous = word_tokens[i - 1][3]
            # A listed homograph is not evidence for both tenses. An
            # auxiliary may still license it inside a group ("a dit").
            if word in self._ambiguous or skip_surface(
                self._language, raw, word, previous, productive=word not in self._curated_past_words,
            ):
                suppressed.add(i)
                continue
            if i + 1 < len(word_tokens):
                next_start, next_end, _, following = word_tokens[i + 1]
                gap = text[end:next_start]
                if gap.isspace() and not _BLANK_LINE.search(gap):
                    if perfect_pair(self._language, word, following, previous):
                        suppressed.update((i, i + 1))
                        if i + 2 < len(word_tokens):
                            third_start, third_end, _, third = word_tokens[i + 2]
                            sep = text[next_end:third_start]
                            if (sep.isspace() and not _BLANK_LINE.search(sep)
                                    and passive_part(self._language, following, third)):
                                next_end = third_end
                                suppressed.add(i + 2)
                        past.append((start, next_end))
                        if constructions is not None:
                            constructions["past", start, next_end] = "perfect"
                        continue
                    if passive_part(self._language, word, following):
                        suppressed.add(i + 1)
                    if (self._dutch_past is not None and word in self._pronouns
                            and following not in self._curated_present_words
                            and self._dutch_past.fullmatch(text, start, next_end)):
                        past.append((start, next_end))
                        suppressed.update((i, i + 1))
                        continue
            if word in self._curated_past_words or (
                word not in self._curated_present_words and self._is_single_productive_past(word)
            ):
                past.append((start, end))
        present = [
            (w_start, w_end)
            for index, (w_start, w_end, w_raw, w_low) in enumerate(word_tokens)
            if w_low in self._curated_present_words
            and index not in suppressed
            and not consumed(w_start, w_end)
            # A title-case form immediately after a fused preposition and
            # article ("beim Lesen") is a nominal use, not a finite cue.
            and not (self._german and w_raw.istitle() and _after_german_article_contraction(text, word_tokens, index))
            # Common Italian noun/verb homographs immediately after a
            # determiner ("la porta", "alla porta", "il lavoro", "l’aspetto")
            # are nominal uses, not present-tense finite cues.
            and not (self._italian and w_low in _ITALIAN_NOUN_HOMOGRAPHS and _after_italian_determiner(text, word_tokens, index))
        ]
        return present, sorted(past)
