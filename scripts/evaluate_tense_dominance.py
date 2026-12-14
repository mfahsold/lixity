"""Measure changes in the dominance rule on one local UD CoNLL-U file.

Run python -m scripts.evaluate_tense_dominance. Score sentences and separately
the paragraphs explicitly marked in the file. The two references are derived
from lexical verb morphology. Neither is a human annotation of narrative time.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from lixity.language import resolve_language
from lixity.models import CorpusConfig
from lixity.status import TENSE_MIXED, TENSE_NEUTRAL, TENSE_PAST, TENSE_PRESENT
from lixity.style_profile import (
    ProfileThresholds,
    default_mix_sensitive,
    dominance_from_hits,
    mixed_tense,
)
from lixity.tense import TenseMatcher

from .check_linguistic_corpus import CorpusInputError, GoldSentence, corpus_cli_error, read_conllu
from .evaluate_lexical_anchors import _indicator

_REVERSE = {TENSE_PRESENT: TENSE_PAST, TENSE_PAST: TENSE_PRESENT,
            TENSE_MIXED: TENSE_MIXED, TENSE_NEUTRAL: TENSE_NEUTRAL}
_BOUNDARY = re.compile(r"^# (newpar|newdoc)(?:[ _]id)?(?: = .*)?$", re.MULTILINE)
_DEFAULTS = ProfileThresholds()


def _previous(present: int, past: int) -> str:
    """Frozen count rule from e779da15, using the same lexical matcher in both arms."""
    if present + past <= 1:
        return TENSE_NEUTRAL
    ratio = present / (past + 0.001)
    if ratio > 1.5:
        return TENSE_PRESENT
    return TENSE_PAST if ratio < 0.67 else TENSE_MIXED


def _units(text: str) -> Iterator[tuple[str, list[GoldSentence]]]:
    """Never infer paragraphs across document boundaries or from sentence IDs."""
    paragraph: list[GoldSentence] | None = None
    for block in re.split(r"\n(?:[ \t]*\n)+", text.replace("\r\n", "\n")):
        boundaries = _BOUNDARY.findall(block)
        if boundaries:
            if paragraph:
                yield "paragraphs", paragraph
            paragraph = [] if "newpar" in boundaries else None
        for sentence in read_conllu(block):
            yield "sentences", [sentence]
            if paragraph is not None:
                paragraph.append(sentence)
    if paragraph:
        yield "paragraphs", paragraph


def _counts() -> Counter[str]:
    return Counter(dict.fromkeys((
        "units", "unaligned", "raw_eligible", "raw_changed", "raw_mixed", "raw_sensitive",
        "mirror_failures_before", "mirror_failures_after", "gold_eligible", "missing",
        "strict_before", "strict_after",
        "strict_gains", "strict_losses", "plurality_before", "plurality_after",
        "plurality_gains", "plurality_losses",
    ), 0))


def _score(unit: list[GoldSentence], matcher: TenseMatcher, counts: Counter[str]) -> None:
    counts["units"] += 1
    aligned = not any(sentence.source_error for sentence in unit)
    counts["unaligned"] += int(not aligned)
    # Re-run the matcher across the entire paragraph, with one space between sentences.
    spans = matcher.spans(" ".join(sentence.text for sentence in unit)) if aligned else ([], [])
    p, a = map(len, spans)
    if p + a >= 2:
        counts["raw_eligible"] += 1
        counts["raw_changed"] += int(_previous(p, a) != dominance_from_hits(p, a))
        counts["raw_mixed"] += int(mixed_tense(p, a, _DEFAULTS)[0])
        counts["raw_sensitive"] += int(default_mix_sensitive(p, a))
        for version, rule in (("before", _previous), ("after", dominance_from_hits)):
            counts[f"mirror_failures_{version}"] += int(rule(p, a) != _REVERSE[rule(a, p)])

    # Restrict predictions to one-to-one exact lexical verb spans. An auxiliary
    # can be present in a past construction. Keep missed gold verbs in the totals.
    gold = [0, 0]
    predicted = [0, 0]
    offset = 0
    for sentence in unit:
        surfaces = Counter((w.start, w.end) for w in sentence.words)
        for word in sentence.words:
            if word.pos != "VERB" or not _indicator(word):
                continue
            gold[int(word.features["Tense"] != "Pres")] += 1
            if not aligned or surfaces[word.start, word.end] != 1:
                continue
            left, right = offset + word.start, offset + word.end
            matches = [(bucket, x, y) for bucket, group in enumerate(spans)
                       for x, y in group if x < right and left < y]
            if len(matches) == 1 and matches[0][1:] == (left, right):
                predicted[matches[0][0]] += 1
        offset += len(sentence.text) + 1
    total = sum(gold)
    if total < 2:
        return
    counts["gold_eligible"] += 1
    if sum(predicted) < 2:
        counts["missing"] += 1
        return
    majority = TENSE_PRESENT if gold[0] > gold[1] else TENSE_PAST
    for key, threshold in (("strict", 5 * max(gold) > 3 * total),
                           ("plurality", gold[0] != gold[1])):
        reference = majority if threshold else TENSE_MIXED
        before = _previous(*predicted) == reference
        after = dominance_from_hits(*predicted) == reference
        counts[key + "_before"] += int(before)
        counts[key + "_after"] += int(after)
        counts[key + "_gains"] += int(after and not before)
        counts[key + "_losses"] += int(before and not after)


def evaluate(path: Path, language: str, provenance: dict[str, str]) -> dict[str, Any]:
    config = CorpusConfig(language=language)
    matcher = TenseMatcher(config, resolve_language(config))
    data = path.read_bytes()
    scores = {"sentences": _counts(), "paragraphs": _counts()}
    for key, unit in _units(data.decode("utf-8-sig")):
        _score(unit, matcher, scores[key])
    if not scores["sentences"]["units"]:
        raise CorpusInputError("No CoNLL-U sentences")
    return {
        "schema_version": "tense-dominance-audit/1", "language": language,
        "corpus_sha256": hashlib.sha256(data).hexdigest(),
        "caller_supplied_provenance": provenance,
        "scope": "Raw counts test symmetry and default mixture sensitivity to one fewer minority cue. "
                 "Agreement counts use at least two indicative "
                 "finite lexical verbs, with missing predictions kept in gold_eligible. "
                 "References use strict >60% and simple plurality. Neither measures editorial value.",
        **{key: dict(counts) if counts["units"] else None for key, counts in scores.items()},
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
