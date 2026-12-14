"""Audit default tense cues against UD finiteness on explicitly supplied CoNLL-U.

Use python -m scripts.evaluate_lexical_anchors. No models, network or retained
corpus text. A cue can span several words, even a whole inverted question.
Its support is the unique finite carrier, not the tense of an event. Report
duplicates, uncertain alignments and other unsupported cues in the denominator.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from lixity.language import resolve_language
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conllu", type=Path, required=True)
    parser.add_argument("--language", choices=("de", "en", "es", "fr", "it", "nl", "pt"), required=True)
    labels = ("corpus", "release", "source", "license")
    for key in labels:
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    try:
        result = evaluate(args.conllu, args.language, {key: getattr(args, key) for key in labels})
    except (OSError, ValueError) as exc:
        parser.error(corpus_cli_error(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
