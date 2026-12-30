"""Validate local blind review sheets and compare independent responses."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
from typing import Any

CUES = ("fragment", "correction", "explanation")
LANGUAGES = ("de", "en")
_MAX_BYTES = 32 * 1024 * 1024


def probe(case: dict[str, Any]) -> dict[str, str]:
    """Bind the unmodified text, language and cue using the original sheet format."""
    fields = {key: case[key] for key in ("language", "cue", "text")}
    identifier = sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
    return {"id": identifier, **fields}


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field in ratings")
    return fields


@dataclass(frozen=True)
class Sheet:
    reviewer: str | None
    ratings: dict[str, bool | str | None]
    groups: dict[str, tuple[str, str]]


def _check_prompt(row: dict[str, Any], n: int) -> None:
    text = row.get("text")
    if (row.get("language") not in LANGUAGES or row.get("cue") not in CUES
            or not isinstance(text, str) or not text.strip() or len(text) > 16384
            or len(text.encode("utf-16-le")) > 2 * 16384 or row != probe(row)):
        raise ValueError(f"Unknown or altered probe in row {n}")


def read_sheet(raw: str) -> Sheet:
    """Check all prompts and discard text, spans and optional private notes."""
    try:
        if len(raw) > _MAX_BYTES or len(raw.encode("utf-8")) > _MAX_BYTES:
            raise ValueError("Rating sheet exceeds the size limit")
        rows = json.loads(raw.removeprefix("\ufeff"), object_pairs_hook=_unique_fields)
        if not isinstance(rows, list) or not 1 <= len(rows) <= 4000:
            raise ValueError("Expected a JSON array with 1 to 4000 rated probes")
        return _validate_rows(rows)
    except (UnicodeError, RecursionError, json.JSONDecodeError):
        raise ValueError("Cannot read the ratings file as JSON") from None


def _validate_rows(rows: list[Any]) -> Sheet:
    ratings = {}
    groups = {}
    reviewers = set()
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or row["id"] in ratings:
            raise ValueError(f"Missing, duplicate or invalid probe ID in row {n}")
        rating = row.pop("rating", "")
        if rating is not None and not isinstance(rating, bool) and rating not in ("ambiguous", "insufficient"):
            raise ValueError(f"Missing or invalid rating in row {n}")
        reviewer = row.get("reviewer")
        if "reviewer" in row and not (
            isinstance(reviewer, str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,48}", reviewer)
        ):
            raise ValueError(f"Invalid reviewer code in row {n}")
        reviewers.add(row.pop("reviewer", None))
        note = row.pop("note", "")
        if not isinstance(note, str) or len(note) > 1000 or re.search(r"[\ud800-\udfff]", note):
            raise ValueError(f"Invalid note in row {n}")
        marked = "start" in row or "end" in row
        start, end = row.pop("start", None), row.pop("end", None)
        _check_prompt(row, n)
        if marked and not (type(start) is int and type(end) is int and 0 <= start < end <= len(row["text"])):
            raise ValueError(f"Invalid marked span in row {n}")
        ratings[row["id"]] = rating
        groups[row["id"]] = row["language"], row["cue"]
    if len(reviewers) != 1:
        raise ValueError("Use one consistent reviewer code per sheet")
    return Sheet(reviewers.pop(), ratings, groups)


def _reference(sheets: list[Sheet]) -> dict[str, bool | str | None]:
    """Score only unanimous binary judgments, keeping unknowns and disputes visible."""
    if any(sheet.groups != sheets[0].groups for sheet in sheets[1:]):
        raise ValueError("Rating sheets must cover exactly the same probes")
    codes = {sheet.reviewer.casefold() for sheet in sheets if sheet.reviewer}
    if len(sheets) > 1 and len(codes) != len(sheets):
        raise ValueError("Use distinct reviewer codes for separate rating sheets")
    result: dict[str, bool | str | None] = {}
    for key in sheets[0].ratings:
        votes = {sheet.ratings[key] for sheet in sheets}
        if not votes <= {True, False}:
            result[key] = None
        else:
            result[key] = votes.pop() if len(votes) == 1 else "disputed"
    return result


def _agreement(a: Sheet, b: Sheet, ids: list[str]) -> dict[str, Any]:
    """Cohen's kappa on jointly binary responses, using integer marginals."""
    pairs = Counter(
        (a.ratings[key], b.ratings[key]) for key in ids
        if isinstance(a.ratings[key], bool) and isinstance(b.ratings[key], bool)
    )
    n = pairs.total()
    yes, no = pairs[True, True], pairs[False, False]
    ab, ba = pairs[True, False], pairs[False, True]
    chance = (yes + ab) * (yes + ba) + (no + ab) * (no + ba)
    denominator = n * n - chance
    return {
        "cases": len(ids), "comparable": n, "both_yes": yes, "both_no": no,
        "disagreed": ab + ba, "excluded": len(ids) - n,
        "observed": (yes + no) / n if n else None,
        "kappa": ((yes + no) * n - chance) / denominator if denominator else None,
    }


def summarize(sheets: list[Sheet]) -> tuple[dict[str, bool | str | None], dict[str, Any]]:
    """Return judgments for scoring plus the aggregate report for display."""
    if not sheets:
        raise ValueError("Expected at least one rating sheet")
    reference = _reference(sheets)
    counts_by_vote = Counter(reference.values())
    groups = sheets[0].groups
    # Report by sheet position. Free-text notes and reviewer codes stay in the local files.
    pairs = []
    for (i, a), (j, b) in combinations(enumerate(sheets, 1), 2):
        pairs.append({
            "sheets": [i, j], "total": _agreement(a, b, list(reference)),
            "languages": {
                language: {
                    cue: _agreement(a, b, [key for key, group in groups.items() if group == (language, cue)])
                    for cue in CUES
                } for language in LANGUAGES
            },
        })
    responses = []
    for sheet in sheets:
        counts = Counter(sheet.ratings.values())
        responses.append({
            "yes": counts[True], "no": counts[False], "ambiguous": counts["ambiguous"],
            "insufficient": counts["insufficient"], "unknown": counts[None],
        })
    return reference, {
        "schema_version": "voice-review/1",
        "consensus": {
            "yes": counts_by_vote[True], "no": counts_by_vote[False],
            "disputed": counts_by_vote["disputed"], "uncertain": counts_by_vote[None],
        },
        "responses": responses, "pairs": pairs,
        "for_review": sorted(key for key, vote in reference.items() if not isinstance(vote, bool)),
    }


def compare_sheets(sheets: object) -> dict[str, Any]:
    """Compare two to six submitted JSON strings without returning private content."""
    if not isinstance(sheets, list) or not 2 <= len(sheets) <= 6 or not all(isinstance(s, str) for s in sheets):
        raise ValueError("Provide two to six completed JSON rating sheets")
    _, report = summarize([read_sheet(raw) for raw in sheets])
    return report
