"""Reproduce the chapter cue checks on development, synthetic and literary cases.

Run with PYTHONPATH=src. Only the version on the Python path is imported so
a checked local wheel can also be measured without modifying the checkout.
The second reading was made from shuffled sentences without initial labels.
Both readings are AI annotations. Selection was purposive, not a population sample.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from secrets import SystemRandom
from tempfile import TemporaryDirectory
from typing import Any

from lixity.literary_traces import literary_traces
from lixity.manuscript_editing import ManuscriptStore

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "voice_cues"
SETS = ("regression", "challenge", "holdout")
CUES = ("fragment", "correction", "explanation")


def _probe(case: dict[str, Any]) -> dict[str, str]:
    fields = {key: case[key] for key in ("language", "cue", "text")}
    identifier = sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
    return {"id": identifier, **fields}


def _probes() -> list[dict[str, str]]:
    probes = [
        _probe(case)
        for name in SETS
        for case in json.loads((FIXTURES / f"{name}.json").read_bytes())
    ]
    if len({probe["id"] for probe in probes}) != len(probes):
        raise ValueError("Duplicate probe in the fixtures")
    return probes


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field in ratings")
    return fields


def _ratings(path: Path) -> dict[str, bool | None]:
    rows = json.loads(path.read_bytes(), object_pairs_hook=_unique_fields)
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON array of rated probes")
    remaining = {probe["id"]: probe for probe in _probes()}
    ratings = {}
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise ValueError(f"Missing or invalid probe ID in row {n}")
        rating = row.pop("rating", "")
        if rating is not None and not isinstance(rating, bool):
            raise ValueError(f"Row {n} needs a rating of true, false or null")
        if remaining.pop(row["id"], None) != row:
            raise ValueError(f"Unknown, duplicate or altered probe in row {n}")
        ratings[row["id"]] = rating
    if remaining:
        raise ValueError(f"Missing {len(remaining)} rated probes")
    return ratings


def _chapters(cases: list[dict[str, Any]], language: str) -> list[dict[str, Any]]:
    """One chapter per utterance exercises the actual reader boundaries and word rules."""
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "probe.md"
        source.write_text("\n\n".join(f"## Item {n}\n\n{case['text']}" for n, case in enumerate(cases, 1)),
                          encoding="utf-8")
        store = ManuscriptStore(root, source, language=language)
        traces = literary_traces(store, sha256(source.read_bytes()).hexdigest())
        chapters: list[dict[str, Any]] = traces["chapters"]
        return chapters


def _outcome(case: dict[str, Any], row: dict[str, Any]) -> str:
    expected = case["expected"]
    second = case.get("review", expected)
    if expected is None or second is None:
        return "uncertain"
    if expected != second:
        return "disputed"
    if row["mapped_sentences"] != 1 or row["sentences"] != 1:
        return "unmapped"
    hit = row["cue_counts"][case["cue"]] == 1
    return ("tp" if hit else "fn") if expected else ("fp" if hit else "tn")


def _metrics(results: list[str]) -> dict[str, Any]:
    counts = Counter(results)
    tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
    return {
        "cases": len(results),
        **{key: counts[key] for key in ("tp", "fn", "fp", "tn", "disputed", "uncertain", "unmapped")},
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None,
    }


def evaluate(name: str, *, ratings: dict[str, bool | None] | None = None) -> dict[str, Any]:
    data = (FIXTURES / f"{name}.json").read_bytes()
    cases = json.loads(data)
    if ratings is not None:
        for case in cases:
            case["expected"] = case["review"] = ratings[_probe(case)["id"]]
    scores: dict[str, Any] = {}
    for language in ("de", "en"):
        selected = [case for case in cases if case["language"] == language]
        chapters = _chapters(selected, language)
        outcomes = []
        for n, (case, row) in enumerate(zip(selected, chapters, strict=True), 1):
            if row["title"] != f"Item {n}":
                raise ValueError(f"Misaligned {language} chapter {n}")
            outcomes.append(_outcome(case, row))
        scores[language] = {
            "outcomes": outcomes,
            **{cue: _metrics([result for result, case in zip(outcomes, selected, strict=True) if case["cue"] == cue])
               for cue in CUES},
        }
    return {"fixture_sha256": sha256(data).hexdigest(), "languages": scores,
            "total": _metrics([result for group in scores.values() for result in group["outcomes"]])}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--blind", action="store_true", help="Print a shuffled blank rating sheet")
    mode.add_argument("--ratings", type=Path, help="Score against a sheet rated true, false or null")
    args = parser.parse_args(argv)
    if args.blind:
        probes = _probes()
        SystemRandom().shuffle(probes)
        print(json.dumps([{**probe, "rating": ""} for probe in probes], ensure_ascii=False, indent=2))
        return
    try:
        ratings = _ratings(args.ratings) if args.ratings else None
    except (OSError, UnicodeError, json.JSONDecodeError):
        parser.error("Cannot read the ratings file as JSON")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps({name: evaluate(name, ratings=ratings) for name in SETS}, indent=2))


if __name__ == "__main__":
    main()
