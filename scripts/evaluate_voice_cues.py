"""Reproduce the chapter cue checks on development, synthetic and literary cases.

Run with PYTHONPATH=src. Only the version on the Python path is imported so
a checked local wheel can also be measured without modifying the checkout.
Fixture readings are AI annotations. Selection was purposive. Separately
submitted ratings are never evidence of reviewer identity or independence.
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
from lixity.voice_review import CUES, LANGUAGES, Sheet, read_sheet, summarize
from lixity.voice_review import probe as _probe

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "voice_cues"
# Keep the original blind sheet reproducible. New batches are explicitly selected.
SETS = ("regression", "challenge", "holdout")


def _probes(names: tuple[str, ...]) -> list[dict[str, str]]:
    probes = [
        _probe(case)
        for name in names
        for case in json.loads((FIXTURES / f"{name}.json").read_bytes())
    ]
    if len({probe["id"] for probe in probes}) != len(probes):
        raise ValueError("Duplicate probe in the fixtures")
    return probes


def _ratings(path: Path, probes: list[dict[str, str]] | None = None) -> Sheet:
    sheet = read_sheet(path.read_text(encoding="utf-8"))
    expected = probes if probes is not None else _probes(SETS)
    if sheet.ratings.keys() != {item["id"] for item in expected}:
        raise ValueError("Rating sheet must cover exactly the selected probes")
    return sheet


def _chapters(cases: list[dict[str, Any]], language: str) -> tuple[str, list[dict[str, Any]]]:
    """Keep the original passage intact, isolating adjacent probes by chapter."""
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "probe.md"
        source.write_text("\n\n".join(f"## Item {n}\n\n{case['text']}" for n, case in enumerate(cases, 1)),
                          encoding="utf-8")
        store = ManuscriptStore(root, source, language=language)
        traces = literary_traces(store, sha256(source.read_bytes()).hexdigest())
        return traces["range_cue_method"], traces["chapters"]


def _outcome(case: dict[str, Any], row: dict[str, Any]) -> str:
    expected = case["expected"]
    second = case.get("review", expected)
    if expected is None or second is None:
        return "uncertain"
    if expected == "disputed" or expected != second:
        return "disputed"
    if row["mapped_sentences"] != row["sentences"] or row["sentences"] != case.get("sentences", 1):
        return "unmapped"
    hit = row["cue_counts"][case["cue"]] > 0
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


def _scope(case: dict[str, Any]) -> str:
    if "\n\n" in case["text"]:
        return "multiple_paragraphs"
    return "one_sentence" if case.get("sentences", 1) == 1 else "multiple_sentences"


def _by_cue(results: list[tuple[dict[str, Any], str]]) -> dict[str, Any]:
    return {
        cue: _metrics([result for case, result in results if case["cue"] == cue])
        for cue in CUES
    }


def evaluate(name: str, *, ratings: dict[str, bool | str | None] | None = None) -> dict[str, Any]:
    data = (FIXTURES / f"{name}.json").read_bytes()
    cases = json.loads(data)
    if ratings is not None:
        for case in cases:
            case["expected"] = case["review"] = ratings[_probe(case)["id"]]
    scores: dict[str, Any] = {}
    for language in LANGUAGES:
        selected = [case for case in cases if case["language"] == language]
        method, chapters = _chapters(selected, language)
        outcomes = []
        for n, (case, row) in enumerate(zip(selected, chapters, strict=True), 1):
            if row["title"] != f"Item {n}":
                raise ValueError(f"Misaligned {language} chapter {n}")
            outcomes.append(_outcome(case, row))
        results = list(zip(selected, outcomes, strict=True))
        scores[language] = {"method": method, "outcomes": outcomes, **_by_cue(results)}
        scopes = sorted({_scope(case) for case in selected})
        if len(scopes) > 1:
            scores[language]["by_passage"] = {
                scope: _by_cue([(case, result) for case, result in results if _scope(case) == scope])
                for scope in scopes
            }
    return {"fixture_sha256": sha256(data).hexdigest(), "languages": scores,
            "reference": "submitted" if ratings is not None else "fixture_ai",
            "total": _metrics([result for group in scores.values() for result in group["outcomes"]])}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", choices=(*SETS, "pilot", "all"),
                        help="Select a batch. Default is the original three sets.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--blind", action="store_true", help="Print a shuffled blank rating sheet")
    mode.add_argument("--ratings", type=Path, action="extend", nargs="+",
                      help="Score against one or more completed sheets")
    args = parser.parse_args(argv)
    names = SETS if not args.set else ((*SETS, "pilot") if args.set == "all" else (args.set,))
    probes = _probes(names)
    if args.blind:
        SystemRandom().shuffle(probes)
        print(json.dumps([{**probe, "rating": ""} for probe in probes], ensure_ascii=False, indent=2))
        return
    try:
        sheets = [_ratings(path, probes) for path in args.ratings or []]
        ratings, agreement = summarize(sheets) if sheets else (None, None)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError):
        parser.error("Cannot read the ratings file as JSON")
    except ValueError as exc:
        parser.error(str(exc))
    report = {name: evaluate(name, ratings=ratings) for name in names}
    if agreement is not None:
        report["agreement"] = agreement
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
