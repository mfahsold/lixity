"""Stress-test speech tags after removing quote marks in annotated sentences.

The reference is any annotated quotation in a sentence. A hit can land
on a different turn. This diagnostic cannot validate naturally unmarked
speech, intent, or attribution. Only aggregate counts leave the process.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from lixity.sentences import split_sentence_spans
from lixity.unmarked_speech import speech_tag
from scripts.evaluate_german_prose import reference_mask as german_mask
from scripts.evaluate_pdnc import reference_mask as english_mask

_BREAK = re.compile(r"\n[ \t]*\n+")
_MARKS = re.compile(r"""["“”„«»\u201a\u2018]|(?<!\w)['’]|['’](?!\w)""")


def diagnose(text: str, mask: list[bool], language: str) -> dict[str, int]:
    if len(mask) != len(text) or language not in {"de", "en"}:
        raise ValueError("Expected aligned German or English reference")
    counts = Counter(dict.fromkeys(("tp", "fp", "tn", "fn"), 0))
    left = 0
    for right in [m.start() for m in _BREAK.finditer(text)] + [len(text)]:
        # Replace marks with spaces so that the offsets remain aligned.
        paragraph = _MARKS.sub(" ", text[left:right])
        origin, left = left, right
        spans = split_sentence_spans(paragraph, language)
        for i, (start, end) in enumerate(spans):
            unit = paragraph[start:end]
            if not any(c.isalpha() for c in unit):
                continue
            reference = any(mask[origin + start:origin + end])
            if unit.rstrip().endswith(("!", "?")) and i + 1 < len(spans):
                a, b = spans[i + 1]
                if len(re.findall(r"\w+", paragraph[a:b])) == 2:
                    unit = paragraph[start:b]
            found = speech_tag(unit, language) is not None
            counts[("t" if found == reference else "f") + ("p" if found else "n")] += 1
    return dict(counts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("works", type=Path, nargs="+", help="PDNC directories or GermAnProse JSON files")
    parser.add_argument("--check", action="store_true", help="Compare supplied editions with the frozen counts")
    args = parser.parse_args()
    results = []
    for path in args.works:
        if path.is_dir():
            raw = (path / "novel_text.txt").read_bytes()
            table = (path / "quotation_info.csv").read_bytes()
            text, mask, _, _ = english_mask(raw, table)
            language = "en"
        else:
            raw = table = path.read_bytes()
            text, mask, _ = german_mask(json.loads(raw))
            language = "de"
        results.append({"work": path.name, "source": hashlib.sha256(raw).hexdigest(),
                        "annotations": hashlib.sha256(table).hexdigest(), **diagnose(text, mask, language)})
    print(json.dumps(results, indent=2, sort_keys=True))
    if args.check:
        fixture = Path(__file__).resolve().parents[1] / "tests/fixtures/voice_cues/unmarked-baseline.json"
        expected = {row["source"]: row for row in json.loads(fixture.read_text(encoding="utf-8"))}
        for row in results:
            if row != expected.get(row["source"]):
                parser.error(f"Changed edition, annotation or counts for {row['work']}")


if __name__ == "__main__":
    main()
