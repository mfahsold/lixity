"""Check internal sentence ends on explicitly supplied historical DTA samples.

Use PYTHONPATH=src python -m scripts.evaluate_dta FILE.conll [...] with the
manually corrected CoNLL2000 data from Katrin Ortmann, Chunking Historical
German (2021), https://github.com/rubcompling/nodalida2021/tree/main/data/DTA
(CC BY-SA 4.0). The samples include front matter. Original whitespace is
unavailable, so run both token spacing and attached punctuation. Neither
reconstruction uses the reference breaks. File stems, checksums and aggregate
counts are reported. This script never downloads or emits source material.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from lixity.sentences import split_sentence_spans

_ATTACH = frozenset(".,:;!?")


def parse(raw: bytes) -> list[list[str]]:
    """Keep token order and the manually corrected blank-line divisions."""
    rows: list[list[str]] = []
    current: list[str] = []
    for line in raw.decode("utf-8-sig").splitlines():
        fields = line.split()
        if not fields:
            if current:
                rows.append(current)
                current = []
            continue
        if len(fields) != 3 or not re.fullmatch(r"O|[BI]-[A-Za-z]+", fields[2]) or "\0" in fields[0]:
            raise ValueError("Expected token, POS tag and BIO chunk")
        current.append(fields[0])
    if current:
        rows.append(current)
    if len(rows) < 2:
        raise ValueError("Expected at least one internal reference boundary")
    return rows


def _measure(rows: list[list[str]], *, attached: bool) -> Counter[str]:
    words: list[str] = []
    reference: set[int] = set()
    offset = 0
    for row in rows:
        if words:
            reference.add(offset)
        for token in row:
            if words and not (attached and token in _ATTACH):
                words.append(" ")
                offset += 1
            words.append(token)
            offset += len(token)
    # The final document boundary is forced in both segmentations.
    predicted = {end for _, end in split_sentence_spans("".join(words), "de") if end != offset}
    return Counter(tp=len(predicted & reference), fp=len(predicted - reference), fn=len(reference - predicted))


def _report(counts: Counter[str]) -> dict[str, int | float | None]:
    tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
    return {
        "boundaries": tp + fn, "tp": tp, "fp": fp, "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fp + fn),
    }


def evaluate(works: list[Path]) -> dict[str, Any]:
    if not works or len({path.stem for path in works}) != len(works):
        raise ValueError("Supply distinct DTA samples")
    details: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    totals: dict[str, Counter[str]] = {"attached": Counter(), "spaced": Counter()}
    for path in works:
        raw = path.read_bytes()
        rows = parse(raw)
        token_hash = hashlib.sha256(" ".join(w for row in rows for w in row).encode("utf-8")).hexdigest()
        if token_hash in seen:
            raise ValueError("Repeated DTA text")
        seen.add(token_hash)
        details[path.stem] = {"sha256": hashlib.sha256(raw).hexdigest(), "sentences": len(rows)}
        for mode, pooled in totals.items():
            counts = _measure(rows, attached=mode == "attached")
            pooled.update(counts)
            details[path.stem][mode] = _report(counts)
    return {
        "corpus": "DTA (Ortmann 2021)", "documents": len(works), "works": details,
        "pooled": {mode: _report(counts) for mode, counts in totals.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        report = evaluate(args.work)
    except (OSError, ValueError):
        parser.error("Check the supplied DTA samples, UTF-8 encoding, token rows and sentence breaks")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
