"""Audit default tense, passive or filter cues against UD annotations on explicitly supplied CoNLL-U.

Use python -m scripts.evaluate_lexical_anchors. No models, network or retained
corpus text. A tense cue can span several words, even a whole inverted question.
Its support is the unique finite carrier, not the tense of an event. Report
duplicates, uncertain alignments and other unsupported cues in the denominator.
Filter mode checks word classes before and after the default context rules.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from lixity.filter_cues import FilterMatcher
from lixity.language import compile_pattern, resolve_language
from lixity.models import CorpusConfig
from lixity.tense import TenseMatcher

from .check_linguistic_corpus import (
    CorpusInputError,
    GoldSentence,
    GoldWord,
    corpus_cli_error,
    read_conllu,
)

_VERBS = {"VERB", "AUX"}


def _finite(word: GoldWord) -> bool:
    return word.pos in _VERBS and word.features.get("VerbForm") == "Fin"


def _indicator(word: GoldWord) -> bool:
    return (_finite(word) and word.features.get("Mood") == "Ind"
            and word.features.get("Tense") in {"Pres", "Past", "Imp", "Pqp"})


def _anchor(words: list[GoldWord], start: int, end: int) -> tuple[str, GoldWord | None]:
    """Accept only whole surfaces, with one identified finite word per span."""
    if not words or words[0].start != start or words[-1].end != end:
        return "partial_surface", None
    if any(w.pos == "_" or (w.pos in _VERBS and
           (not w.features.get("VerbForm") or "," in w.features["VerbForm"])) for w in words):
        return "unknown_morphology", None
    finite = [w for w in words if _finite(w)]
    if len(finite) > 1:
        return "multiple_finite", None
    if not finite:
        if any(w.pos in _VERBS for w in words):
            return "nonfinite_only", None
        return "no_verb", None
    return "anchored", finite[0]


def score_sentence(sentence: GoldSentence, matcher: TenseMatcher) -> Counter[str]:
    """Score each finite carrier at most once, even with conflicting buckets."""
    counts: Counter[str] = Counter(sentences=1)
    finite = [w for w in sentence.words if _finite(w)]
    counts["finite"] = len(finite)
    counts["indicative"] = sum(_indicator(w) for w in finite)
    if sentence.source_error:
        counts["unaligned_sentences"] = 1
        counts["unaligned_finite"] = len(finite)
        return counts
    cues = sorted((a, b, k) for k, spans in enumerate(matcher.spans(sentence.text)) for a, b in spans)
    counts["cues"] = len(cues)
    supported: dict[int, list[tuple[GoldWord, int, int]]] = {}
    for start, end, bucket in cues:
        words = [w for w in sentence.words if w.start < end and start < w.end]
        reason, word = _anchor(words, start, end)
        if word is None:
            counts[reason] += 1
        else:
            supported.setdefault(word.identifier, []).append((word, bucket, len(words)))
    for matches in supported.values():
        word, bucket, width = matches[0]
        counts["duplicate"] += len(matches) - 1
        counts["anchored"] += 1
        if _indicator(word):
            counts["indicative_anchored"] += 1
        elif word.features.get("Mood") == "Imp":
            counts["imperative_anchored"] += 1
        if any(n > 1 for _, _, n in matches):
            counts["multiword_anchored"] += 1
        # A conflicting duplicate must never win on sort order. Never score
        # a compound against the morphological tense of its auxiliary.
        if len(matches) == 1 and width == 1 and word.pos == "VERB" and _indicator(word):
            counts["simple_compared"] += 1
            counts["simple_agree"] += int(bucket == int(word.features["Tense"] != "Pres"))
    return counts


def evaluate(path: Path, language: str, provenance: dict[str, str]) -> dict[str, Any]:
    config = CorpusConfig(language=language)
    matcher = TenseMatcher(config, resolve_language(config))
    data = path.read_bytes()
    counts = Counter(dict.fromkeys((
        "sentences", "unaligned_sentences", "unaligned_finite", "finite", "indicative", "cues",
        "partial_surface", "unknown_morphology", "multiple_finite", "nonfinite_only", "no_verb",
        "duplicate", "anchored", "indicative_anchored", "imperative_anchored", "multiword_anchored",
        "simple_compared", "simple_agree",
    ), 0))
    for sentence in read_conllu(data.decode("utf-8-sig")):
        counts.update(score_sentence(sentence, matcher))
    if not counts["sentences"]:
        raise CorpusInputError("No CoNLL-U sentences")

    def ratio(a: str, b: str) -> float | None:
        return counts[a] / counts[b] if counts[b] else None

    return {
        "schema_version": "lexical-anchor-audit/1", "language": language,
        "corpus_sha256": hashlib.sha256(data).hexdigest(),
        "caller_supplied_provenance": provenance, "counts": dict(counts),
        "cue_support": ratio("anchored", "cues"),
        "finite_coverage": ratio("anchored", "finite"),
        "indicative_coverage": ratio("indicative_anchored", "indicative"),
        "single_verb_agreement": ratio("simple_agree", "simple_compared"),
        "scope": "Full file, one sentence at a time. Unaligned sentences retain gold denominators. "
                 "Finiteness alone does not establish group tense, narrative time or editorial value.",
    }


def _filter_role(sentence: GoldSentence, start: int, end: int) -> str:
    """Only one exactly aligned word can supply a part of speech."""
    if sentence.source_error:
        return "unaligned"
    words = [w for w in sentence.words if w.start < end and start < w.end]
    if len(words) != 1 or (words[0].start, words[0].end) != (start, end):
        return "ambiguous_span"
    pos = words[0].pos
    if pos in {"_", "X"}:
        return "unknown_pos"
    return "verb" if pos in _VERBS else "nonverb"


def evaluate_filters(path: Path, language: str, provenance: dict[str, str]) -> dict[str, Any]:
    """Partition the default word list by the production matcher's decision."""
    config = CorpusConfig(language=language)
    profile = resolve_language(config)
    candidates = compile_pattern(profile.filter_verbs_regex)
    matcher = FilterMatcher(config, profile)
    data = path.read_bytes()
    roles = ("verb", "nonverb", "unknown_pos", "ambiguous_span", "unaligned")
    decisions = {key: Counter(dict.fromkeys(roles, 0)) for key in ("kept", "removed")}
    sentences = unaligned = 0
    for sentence in read_conllu(data.decode("utf-8-sig")):
        sentences += 1
        unaligned += bool(sentence.source_error)
        kept = {match.span() for match in matcher.finditer(sentence.text)}
        for match in candidates.finditer(sentence.text):
            decision = "kept" if match.span() in kept else "removed"
            decisions[decision][_filter_role(sentence, *match.span())] += 1
    if not sentences:
        raise CorpusInputError("No CoNLL-U sentences")
    return {
        "schema_version": "filter-cue-audit/1", "language": language,
        "corpus_sha256": hashlib.sha256(data).hexdigest(),
        "caller_supplied_provenance": provenance,
        "sentences": sentences, "unaligned_sentences": unaligned,
        "candidates": sum(sum(bucket.values()) for bucket in decisions.values()),
        "decisions": decisions,
        "scope": "Default filter candidates only. VERB and AUX include nonfinite forms. "
                 "Part of speech cannot establish narrative function or detect missing vocabulary.",
    }


def evaluate_passives(path: Path, language: str, provenance: dict[str, str]) -> dict[str, Any]:
    """Check whether one match contains both endpoints of an aux:pass link."""
    profile = resolve_language(CorpusConfig(language=language))
    pattern = compile_pattern(profile.passive_regex)
    data = path.read_bytes()
    counts = Counter(dict.fromkeys((
        "sentences", "unaligned_sentences", "links", "unresolved_links", "covered_links",
        "cues", "paired", "auxiliary_only", "no_link", "unaligned_cues",
    ), 0))
    for sentence in read_conllu(data.decode("utf-8-sig")):
        counts["sentences"] += 1
        matches = list(pattern.finditer(sentence.text))
        counts["cues"] += len(matches)
        auxiliaries = [w for w in sentence.words if w.relation == "aux:pass"]
        counts["links"] += len(auxiliaries)
        if sentence.source_error:
            counts["unaligned_sentences"] += 1
            counts["unaligned_cues"] += len(matches)
            counts["unresolved_links"] += len(auxiliaries)
            continue
        words = {str(w.identifier): w for w in sentence.words}
        links = {}
        for auxiliary in auxiliaries:
            head = words.get(auxiliary.head)
            if head is None or head.start == auxiliary.start:
                counts["unresolved_links"] += 1
            else:
                links[auxiliary.identifier] = head.identifier
        covered: set[int] = set()
        for match in matches:
            inside = {w.identifier for w in sentence.words if match.start() <= w.start and w.end <= match.end()}
            pairs = {aux for aux, head in links.items() if aux in inside and head in inside}
            covered.update(pairs)
            if pairs:
                counts["paired"] += 1
            elif any(w.identifier in inside for w in auxiliaries):
                counts["auxiliary_only"] += 1
            else:
                counts["no_link"] += 1
        counts["covered_links"] += len(covered)
    if not counts["sentences"]:
        raise CorpusInputError("No CoNLL-U sentences")
    return {
        "schema_version": "passive-cue-audit/1", "language": language,
        "corpus_sha256": hashlib.sha256(data).hexdigest(),
        "caller_supplied_provenance": provenance, "counts": dict(counts),
        "scope": "One sentence at a time. Missing aux:pass links do not establish active voice.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conllu", type=Path, required=True)
    parser.add_argument("--language", choices=("de", "en", "es", "fr", "it", "nl", "pt"), required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--passive", action="store_const", dest="evaluator", const=evaluate_passives,
                      help="Check passive cue spans against annotated auxiliary and head pairs.")
    mode.add_argument("--filter-verbs", action="store_const", dest="evaluator", const=evaluate_filters,
                      help="Compare default filter candidates with retained matches by word class.")
    labels = ("corpus", "release", "source", "license")
    for key in labels:
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    try:
        evaluator = args.evaluator or evaluate
        result = evaluator(args.conllu, args.language, {key: getattr(args, key) for key in labels})
    except (OSError, ValueError) as exc:
        parser.error(corpus_cli_error(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
