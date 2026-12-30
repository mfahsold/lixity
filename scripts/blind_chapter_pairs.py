"""Prepare and summarize private, counterbalanced chapter-pair reviews offline."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

_FIELDS = (
    "pair",
    "assignment",
    "difference",
    "familiar",
    "impression",
    "evidence_a",
    "evidence_b",
    "context",
)
_RATINGS = {"1", "2", "3", "4", "5", "?"}


def prepare(source: Path, destination: Path, seed: int) -> None:
    """Assign five readers per pair and six distinct works per reader."""
    rng = random.Random(seed)  # noqa: S311 - reproducible study allocation
    plan = []
    chapters = {}
    seen = set()
    for language in ("de", "en"):
        works = [f"{language}-{i:02}" for i in range(1, 13)]
        pairs = [(work, kind) for work in works for kind in ("random", "contrast")]
        rng.shuffle(pairs)
        codes = {}
        for n, (work, kind) in enumerate(pairs, 1):
            code = f"{language}-P{n:02}"
            codes[work, kind] = code
            texts = tuple(
                (source / f"{work}-{kind}-{side}.txt").read_text(encoding="utf-8").strip()
                for side in "AB"
            )
            if not all(texts) or any(t in seen for t in texts) or texts[0] == texts[1]:
                raise ValueError(f"Missing or repeated chapter for {work}")
            seen.update(texts)
            chapters[code] = texts
        # Half of each stratum starts in either order. Every pair
        # alternates order over the five independent reader blocks.
        rng.shuffle(works)
        reverse = set(works[:6])
        for block in range(5):
            rng.shuffle(works)
            for slot in range(4):
                reader = f"{language}-R{block * 4 + slot + 1:02}"
                assignments = []
                for offset, kind in enumerate(("random", "contrast")):
                    group = (slot + offset * (1 + block % 3)) % 4
                    for work in works[group * 3 : group * 3 + 3]:
                        order = "AB" if (block + offset + int(work in reverse)) % 2 else "BA"
                        assignments.append((codes[work, kind], work, kind, order))
                rng.shuffle(assignments)
                for session, (pair, work, kind, order) in enumerate(assignments, 1):
                    plan.append(
                        {
                            "reader": reader,
                            "session": session,
                            "pair": pair,
                            "work": work,
                            "kind": kind,
                            "order": order,
                        }
                    )
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    digests = {
        key: [hashlib.sha256(t.encode()).hexdigest() for t in texts]
        for key, texts in chapters.items()
    }
    for row in plan:
        payload = json.dumps([row, digests[str(row["pair"])]], sort_keys=True)
        row["assignment"] = hashlib.sha256(payload.encode()).hexdigest()
    (destination / "key.json").write_text(
        json.dumps({"plan": plan, "digests": digests}, indent=2), encoding="utf-8"
    )
    for row in plan:
        folder = destination / str(row["reader"])
        folder.mkdir(exist_ok=True)
        pair = str(row["pair"])
        texts = chapters[pair]
        for side, original in zip("AB", str(row["order"]), strict=True):
            path = folder / f"{row['session']}-{pair}-{side}.txt"
            path.write_text(texts["AB".index(original)], encoding="utf-8")
        with (folder / "responses.csv").open("a", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=_FIELDS)
            if row["session"] == 1:
                writer.writeheader()
            writer.writerow({"pair": pair, "assignment": row["assignment"]})


def summarize(key: Path, responses: list[Path]) -> dict[str, object]:
    """Report ordinal distributions. Never include chapter text or notes."""
    plan = json.loads(key.read_text(encoding="utf-8"))["plan"]
    assigned = {(row["reader"], row["pair"]): row for row in plan}
    ratings: dict[str, Counter[str]] = defaultdict(Counter)
    readers = set()
    for path in responses:
        reader = path.stem
        if not re.fullmatch(r"(?:de|en)-R\d{2}", reader) or reader in readers:
            raise ValueError("Use distinct reader codes as response filenames")
        readers.add(reader)
        with path.open(encoding="utf-8-sig", newline="") as stream:
            table = csv.DictReader(stream, strict=True)
            rows = list(table)
            if tuple(table.fieldnames or ()) != _FIELDS or len(rows) != 6:
                raise ValueError("Expected the original six-row response form")
        for session, row in enumerate(rows, 1):
            entry = assigned.get((reader, row["pair"]))
            if (
                not entry
                or entry["session"] != session
                or entry["assignment"] != row["assignment"]
                or None in row
                or None in row.values()
            ):
                raise ValueError("Missing or unexpected assignment")
            if row["difference"] not in _RATINGS or row["familiar"] not in {"yes", "no", "?"}:
                raise ValueError("Incomplete or invalid response")
            counts = ratings[row["pair"]]
            counts[row["difference"]] += 1
            counts["familiar_" + row["familiar"]] += 1
            counts[entry["order"]] += 1
    results = {}
    for pair in sorted({row["pair"] for row in plan}):
        counts = ratings[pair]
        values = [int(k) for k in "12345" for _ in range(counts[k])]
        results[pair] = {
            "counts": dict(counts),
            "missing": 5 - len(values) - counts["?"],
            "median": median(values) if values else None,
        }
    return {
        "readers": len(readers),
        "assignments": len(plan),
        "received": 6 * len(readers),
        "pairs": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="action", required=True)
    build = modes.add_parser("prepare")
    build.add_argument("source", type=Path)
    build.add_argument("destination", type=Path)
    build.add_argument("--seed", required=True, type=int)
    review = modes.add_parser("summarize")
    review.add_argument("key", type=Path)
    review.add_argument("responses", type=Path, nargs="*")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.source, args.destination, args.seed)
    else:
        print(json.dumps(summarize(args.key, args.responses), indent=2))


if __name__ == "__main__":
    main()
