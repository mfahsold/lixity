"""Common word membership measures for externally annotated literary passages."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from itertools import pairwise
from statistics import mean
from typing import Any

from lixity.language import compile_word_pattern, get_language_profile
from lixity.quotation import Range, scan_quotations

Score = dict[str, int | float | None]
_COUNTS = ("tp", "fp", "fn", "tn", "excluded_ambiguous", "excluded_boundary", "unresolved_tokens")
_RATES = ("precision", "recall", "f1")


def _mask(size: int, spans: Iterable[Range]) -> bytearray:
    marks = bytearray(size)
    for start, end in spans:
        if not 0 <= start <= end <= size:
            raise ValueError("Span outside its source")
        marks[start:end] = b"\1" * (end - start)
    return marks


def _metrics(counts: Counter[str]) -> Score:
    tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
    return {
        **{k: counts[k] for k in _COUNTS},
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
    }


def score(
    text: str, language: str, reference: list[bool], ambiguous: list[bool] | None = None,
    *, pattern_spans: Iterable[Range] | None = None, breaks: tuple[int, ...] = (),
) -> Score:
    """Compare reference membership to the scanner, or an explicitly supplied regex baseline."""
    if len(reference) != len(text) or (ambiguous is not None and len(ambiguous) != len(text)):
        raise ValueError("Expected one annotation per Unicode code point")
    if pattern_spans is None:
        predicted, unclear = bytearray(len(text)), bytearray(len(text))
        for start, end in pairwise((0, *breaks, len(text))):
            if not 0 <= start < end <= len(text) and (text or breaks):
                raise ValueError("Expected strictly increasing internal breaks")
            analysis = scan_quotations(text[start:end], language)
            predicted[start:end] = _mask(end - start, analysis.quote_ranges)
            unclear[start:end] = _mask(end - start, analysis.unclear)
    else:
        if breaks:
            raise ValueError("Region breaks only apply to the scanner")
        predicted = _mask(len(text), pattern_spans)
        unclear = bytearray(len(text))
    counts: Counter[str] = Counter()
    words = compile_word_pattern(get_language_profile(language).word_regex)
    for match in words.finditer(text):
        start, end = match.span(1 if words.groups else 0)
        if ambiguous and any(ambiguous[start:end]):
            counts["excluded_ambiguous"] += 1
            continue
        gold, detected = set(reference[start:end]), set(predicted[start:end])
        if len(gold) != 1 or len(detected) != 1:
            counts["excluded_boundary"] += 1
            continue
        if any(unclear[start:end]):
            counts["unresolved_tokens"] += 1
        ref, pred = gold.pop(), detected.pop()
        counts["tp" if ref and pred else "fp" if pred else "fn" if ref else "tn"] += 1
    return _metrics(counts)


def summarize(rows: list[Score]) -> dict[str, Any]:
    """Pool counts and give each document equal weight for defined rates only."""
    totals: Counter[str] = Counter()
    for row in rows:
        for key in _COUNTS:
            count = row[key]
            if type(count) is not int or count < 0:
                raise ValueError("Invalid token count")
            totals[key] += count
    values = {k: [rate for row in rows if (rate := row[k]) is not None] for k in _RATES}
    return {
        "documents": len(rows), "pooled": _metrics(totals),
        "macro": {k: mean(v) if v else None for k, v in values.items()},
        "macro_documents": {k: len(v) for k, v in values.items()},
    }
