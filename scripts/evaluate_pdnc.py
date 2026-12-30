"""Evaluate quotations in explicitly supplied Project Dialogism Novel Corpus folders.

Use PYTHONPATH=src python -m scripts.evaluate_pdnc PATH_TO_WORK [...]. Only
work folder names, aggregate measures and checksums are reported. Nothing is downloaded.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
from bisect import bisect_left
from itertools import accumulate
from pathlib import Path
from typing import TYPE_CHECKING, Any

from lixity.markdown_parser import chapter_heading_spans
from lixity.models import CorpusConfig

if TYPE_CHECKING or __package__:
    from .quotation_evaluation import score, summarize
else:
    from quotation_evaluation import score, summarize


def reference_mask(raw: bytes, table: bytes) -> tuple[str, list[bool], int, int]:
    """Require each byte span to agree with its subquotation apart from whitespace."""
    text = raw.decode("utf-8")
    boundaries = list(accumulate((len(c.encode("utf-8")) for c in text), initial=0)) if not raw.isascii() else None
    mask = [False] * len(text)
    seen: set[str] = set()
    parts = 0
    data = csv.DictReader(io.StringIO(table.decode("utf-8-sig"), newline=""), strict=True)
    if (not data.fieldnames or len(set(data.fieldnames)) != len(data.fieldnames)
            or not {"quoteID", "quoteByteSpans", "subQuotationList"}.issubset(data.fieldnames)):
        raise ValueError("Missing or repeated column header")
    for row in data:
        key = (row["quoteID"] or "").strip()
        if not key or key in seen or None in row:
            raise ValueError("Missing or repeated quotation ID or unexpected fields")
        seen.add(key)
        spans = json.loads(row["quoteByteSpans"])
        # This column uses a Python list of quoted strings in PDNC.
        strings = ast.literal_eval(row["subQuotationList"])
        if not isinstance(spans, list) or not spans or not isinstance(strings, list):
            raise ValueError("Expected paired subquotation and span lists")
        for span, part in zip(spans, strings, strict=True):
            if (not isinstance(span, list) or len(span) != 2 or not all(type(v) is int for v in span)
                    or not 0 <= span[0] < span[1] <= len(raw) or not isinstance(part, str) or not part.strip()):
                raise ValueError("Invalid subquotation span or text")
            left, right = span
            if boundaries is not None:
                left, right = bisect_left(boundaries, left), bisect_left(boundaries, right)
                if [boundaries[left], boundaries[right]] != span:
                    raise ValueError("Byte offset splits a Unicode character")
            if text[left:right].split() != part.split():
                raise ValueError("Subquotation does not match the edition")
            mask[left:right] = [True] * (right - left)
            parts += 1
    if not parts:
        raise ValueError("No annotated quotations")
    return text, mask, len(seen), parts


# Edition-specific experiment. Keep these headings out of ordinary Markdown
# projects, where a line containing only "I" could belong to the narration.
_NUMBERED = r"^(?:(?i:chapter|part)[ \t]+(?:[IVXL]+|\d+)(?:\.|[ \t]|$)|[IVXL]+\.?[ \t]*$)"


def evaluate(works: list[Path], *, numbered_chapters: bool = False) -> dict[str, Any]:
    if not works or len({folder.name for folder in works}) != len(works):
        raise ValueError("Supply distinct PDNC work folders")
    details = {}
    scores = []
    hashes: set[str] = set()
    config = CorpusConfig(chapter_regex=_NUMBERED) if numbered_chapters else None
    for folder in works:
        raw = (folder / "novel_text.txt").read_bytes()
        table = (folder / "quotation_info.csv").read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest in hashes:
            raise ValueError("Repeated novel text")
        hashes.add(digest)
        text, mask, quotations, segments = reference_mask(raw, table)
        headings = chapter_heading_spans(text, config) if config else []
        if config and len(headings) < 2:
            raise ValueError("Expected multiple numbered headings")
        # Only reset the quote stack. Retain the same words, incl. front
        # matter and headings, in the unmodified source coordinate system.
        outcome = score(text, "en", mask, breaks=tuple(a for a, *_ in headings if a))
        scores.append(outcome)
        details[folder.name] = {
            "text_sha256": digest, "annotations_sha256": hashlib.sha256(table).hexdigest(),
            "quotations": quotations, "subquotations": segments, "tokens": outcome,
            "numbered_headings": len(headings) if config else None,
        }
    return {"corpus": "PDNC", "chapter_regex": _NUMBERED if config else None, "works": details, **summarize(scores)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--numbered-chapters", action="store_true",
                        help="Reset at numbered Chapter/Part or Roman numeral lines. Check the heading counts.")
    parser.add_argument("work", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        report = evaluate(args.work, numbered_chapters=args.numbered_chapters)
    except (OSError, ValueError, KeyError, TypeError, csv.Error, SyntaxError, RecursionError):
        parser.error("Check the PDNC folders, encoding, headings, unique IDs and quotation offsets against the matching edition")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
