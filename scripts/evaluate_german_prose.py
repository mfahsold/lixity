"""Compare Lixity quotation cues with the GermAnProse direct speech gold layer.

Run PYTHONPATH=src python -m scripts.evaluate_german_prose WORK.json [...] on
selected local files from https://github.com/forTEXT/GermAnProse. The input
is the original text plus direct_speech.gold. Nested and discontinuous
annotations are unioned for word membership. This measures correspondence
with speech, which may lack quotation marks or include quoted thought.
The automatic spaCy sentence and token layers are deliberately unused.
No text, character names, or individual annotator decisions are emitted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from lixity.quotation import quotation_pair

if TYPE_CHECKING or __package__:
    from .quotation_evaluation import score, summarize
else:
    from quotation_evaluation import score, summarize


def reference_mask(data: Any) -> tuple[str, list[bool], list[list[tuple[int, int]]]]:
    """Validate half-open Unicode character spans on the exact supplied edition."""
    if not isinstance(data, dict):
        raise ValueError("Expected a GermAnProse document")
    text = data.get("text")
    speech = data.get("direct_speech")
    gold = speech.get("gold") if isinstance(speech, dict) else None
    if not isinstance(text, str) or not text.strip() or not isinstance(gold, list) or not gold:
        raise ValueError("Expected nonempty text and direct_speech.gold")
    turns: list[list[tuple[int, int]]] = []
    mask = [False] * len(text)
    for item in gold:
        spans = item.get("spans") if isinstance(item, dict) else None
        if not isinstance(spans, list) or not spans:
            raise ValueError("Missing annotated speech spans")
        turn: list[tuple[int, int]] = []
        for span in spans:
            if not isinstance(span, list) or len(span) != 2 or not all(type(v) is int for v in span):
                raise ValueError("Expected integer character offsets")
            start, end = span
            if (not 0 <= start < end <= len(text) or not text[start:end].strip()
                    or (turn and start < turn[-1][1])):
                raise ValueError("Invalid or overlapping segments within a speech annotation")
            mask[start:end] = [True] * (end - start)
            turn.append((start, end))
        turns.append(turn)
    return text, mask, turns


def evaluate(works: list[Path]) -> dict[str, Any]:
    if not works or len({path.stem for path in works}) != len(works):
        raise ValueError("Supply distinct GermAnProse works")
    details = {}
    scores = []
    hashes: set[str] = set()
    for path in works:
        text, mask, turns = reference_mask(json.loads(path.read_text(encoding="utf-8-sig")))
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if digest in hashes:
            raise ValueError("Repeated prose text")
        hashes.add(digest)
        annotations = json.dumps(turns, separators=(",", ":")).encode("ascii")
        outcome = score(text, "de", mask)
        scores.append(outcome)
        details[path.stem] = {
            "text_sha256": digest, "spans_sha256": hashlib.sha256(annotations).hexdigest(),
            "utterances": len(turns), "segments": sum(map(len, turns)),
            "segments_with_recognized_pair_at_edges": sum(
                quotation_pair(text[a], text[b - 1], "de") for turn in turns for a, b in turn
            ),
            "tokens": outcome,
        }
    return {"corpus": "GermAnProse", "reference": "direct_speech.gold", "works": details, **summarize(scores)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        report = evaluate(args.work)
    except (OSError, ValueError, RecursionError):
        parser.error("Check the supplied GermAnProse works, UTF-8 encoding, text and gold speech offsets")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
