#!/usr/bin/env python3
"""Seed and verify the installed desktop literary review journey offline."""

from __future__ import annotations

import argparse
import json
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from typing import Any

from lixity.analysis_review import _hash as _review_anchor
from lixity.io import FileUtils
from lixity.literary_traces import literary_traces
from lixity.manuscript_editing import ManuscriptStore
from lixity.research import api
from lixity.research.repository import Repository
from lixity.server.middleware import build_manuscript_store
from lixity.server.views import _literary_source_identity
from lixity.trace_reviews import review_path

TITLE = "The Harbour Light"
SOURCE = "harbour-manuscript.md"
DOSSIER = "Harbour notes"
DOSSIER_BODY = "Mara kept the original watches in this ledger."
TERM = "beacon"
CHAPTER_COUNT = 26
EARLY = "The beacon threw a white circle across the wet stone."
CLOSING = "The beacon burned low while Mara counted the boats home."
CHANGED = "The beacon threw a thin line through the fog and across the wet stone."
WITNESS = "The tally board rattled against the blue door."
RECEIPT = "desktop-literary-review-receipt.json"
SCHEMA = "lixity-desktop-literary-review/1"


def _middle_chapters() -> str:
    """Use the reader benchmark's setting and vary its prose at chapter scale."""
    places = (
        "orchard", "canal", "quarry", "bridge", "station", "mill", "meadow", "market",
        "lock", "inn", "workshop", "archive", "courtyard", "garden", "landing stage",
        "granary", "chapel", "shelter", "alley", "breakwater", "causeway", "watchtower",
    )
    names = ("Mara", "Iven", "Tilda", "Leif")
    objects = ("letter", "tin", "parcel", "map", "receipt", "notebook", "key", "photograph")
    chapters = []
    for chapter, place in enumerate(places):
        paragraphs = [f"## The {place.title()}"]
        for position in range(43):
            if position in (13, 27):
                paragraphs.append("---")
            observer = names[(chapter + position) % len(names)]
            companion = names[(chapter + position + 1 + position // 8 % 3) % len(names)]
            item = objects[(chapter + position // 4) % len(objects)]
            sentences: tuple[str, ...] = (
                f"{observer} saw a lantern across the quiet {place}.",
                f"{companion} carried the {item} and waited beside the open doorway.",
                "A window stood ajar, although the morning rain had already begun to reach the wall.",
                f"{observer} listened for footsteps and wondered who would come first when the passage opened again.",
                "The water kept rising until every sound from the lane carried into the room.",
            )
            if position % 5 == 4:
                sentences += (f'“Wait here,” said {companion}.',)
            start = (chapter + position) % 3
            paragraphs.append(" ".join(sentences[start:] + sentences[:start]))
        chapters.append("\n\n".join(paragraphs))
    return "\n\n".join(chapters)


BASE = f"""# {TITLE}

## First Watch

{EARLY}

Salt dried on the landing. The harbour kept ropes beside the ladder.

## The Pump House

Mara laid the brass key beside the pump.

{WITNESS}

## The Tide Book

Three entries were missing from the following page.

---

She put the ledger back where Iven could find it.

{_middle_chapters()}

## Homeward

Salt dried on her sleeves. The harbour kept three spare ropes in the shed.

{CLOSING}
"""
CURRENT = BASE.replace(WITNESS, f"---\n\n{WITNESS}", 1)
REVISED = CURRENT.replace(EARLY, CHANGED, 1)


def _require(condition: object, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def _json(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True)


def _store(root: Path) -> ManuscriptStore:
    return build_manuscript_store(root, str(root / SOURCE), project_root=root, language="en")


def _save(store: ManuscriptStore, old: str, new: str, operation: str) -> None:
    result = store.save(store.document, _digest(old), operation * 32, new)
    _require(result["revision"] == _digest(new), "ManuscriptStore returned an unexpected revision")


def _prior_comparison(store: ManuscriptStore, current: str) -> dict[str, Any]:
    comparison = literary_traces(store, _digest(current), _digest(BASE))
    scene, = (row for row in comparison["passages"] if row["n"] == 2)
    _require(scene["slots"] == [1, 2] and len(scene["alignments"]) == 1
             and scene["alignments"][0][:2] == [[1], [1, 2]], "The chapter-two split could not be verified")
    witnesses, = scene["alignment_witnesses"]
    _require(len(witnesses) == 2 and witnesses[1][1] == _digest(WITNESS),
             "The second scene no longer opens on the expected paragraph")
    return {"chapter": 2, "alignment": [[1], [1, 2]], "witness": WITNESS,
            "witness_sha256": witnesses[1][1]}


def _motif_evidence(report: dict[str, Any], document: str, dossier: str) -> list[dict[str, Any]]:
    def group(catalogue: str) -> dict[str, Any]:
        groups: list[dict[str, Any]] = report[catalogue]
        match, = (item for item in groups if item["name"] == TERM and item.get("configured"))
        return match

    motif, ending = group("motifs"), group("ending")
    bookends = (1, CHAPTER_COUNT)
    bookend_counts = dict.fromkeys(bookends, 1)
    _require(motif["dossier"] == dossier and motif["chapters"] == bookend_counts
             and motif["count"] == 2 and ending["hits"] == motif["hits"],
             "The configured opening and ending motif could not be matched")
    early = CHANGED if document == REVISED else EARLY
    nearby = [{word for word, _ in motif["nearby"][chapter]} for chapter in bookends]
    _require(("thin" if early == CHANGED else "white") in nearby[0] and "counted" in nearby[1],
             "The early and late motif contexts did not contain the expected words")
    entries = []
    lines = document.splitlines()
    for expected, hit, chapter in zip((early, CLOSING), motif["hits"], bookends, strict=True):
        index, start, end = hit
        paragraph, line = report["reviews"]["evidence"][index]
        _require(report["positions"][index] == chapter and paragraph == _digest(expected)
                 and lines[line - 1] == expected and expected[start:end] == TERM,
                 "A motif example did not point to the exact manuscript range")
        entries.append({"chapter": chapter, "paragraph": expected, "paragraph_sha256": paragraph,
                        "line": line, "hit": list(hit)})
    patterns = {row["name"]: row for row in report["patterns"]}
    patterns_at_bookends = {"salt dried": ("Salt dried", "Salt dried"),
                            "harbour … ropes": ("harbour kept ropes", "harbour kept three spare ropes")}
    expected_indices = (1, motif["hits"][-1][0] - 1)
    for name, examples in patterns_at_bookends.items():
        _require(patterns.get(name, {}).get("chapters") == bookend_counts,
                 f"The expected two-chapter phrase pattern is absent: {name}")
        for (index, start, end), paragraph, example in zip(patterns[name]["hits"], expected_indices,
                                                         examples, strict=True):
            _, line = report["reviews"]["evidence"][index]
            _require(index == paragraph and lines[line - 1][start:end] == example,
                     f"The phrase pattern did not return the exact distance and text: {name}")
    return entries


def _reading_state(report: dict[str, Any], evidence: list[dict[str, Any]], *, revised: bool) -> dict[str, Any]:
    reviews = report["reviews"]
    by_status = {row["item"]["status"]: row for row in reviews["queue"]}
    _require(len(reviews["queue"]) == 2 and set(by_status) == {"keep", "reviewed"},
             "Expected one kept and one reviewed motif decision")
    states = {}
    for status, paragraph, hit in zip(("keep", "reviewed"), (EARLY, CLOSING), evidence, strict=True):
        row = by_status[status]
        item = row["item"]
        original_hit = [item["index"], item["start"], item["end"]]
        _require(json.loads(item["scope"]) == ["motifs", None, None, TERM, True]
                 and item["role"] == "review" and item["source"] == _digest(CURRENT)
                 and item["anchor"] == _review_anchor(paragraph) and original_hit == hit["hit"],
                 "A saved decision does not belong to the exact seeded motif passage")
        if revised and status == "keep":
            _require(row["state"] == "changed" and row["hit"] is None and row["candidate"] == original_hit[0],
                     "The edited early passage must require review without a verified hit")
        else:
            _require(row["state"] == "current" and row["hit"] == original_hit,
                     "An untouched motif decision lost its current exact hit")
        states[status] = {"state": row["state"], "hit": row["hit"], "candidate": row["candidate"],
                          "source_sha256": item["source"], "paragraph_sha256": _digest(paragraph)}
    return {"decisions": states, "review_revision_sha256": reviews["revision"]}


def _archive(root: Path, seed: dict[str, Any], *, reviewed: bool) -> dict[str, Any]:
    snapshot = Repository(root).snapshot()
    _require(snapshot.project.id == seed["project_id"]
             and set(snapshot.records) == {seed["project_id"], seed["dossier_id"]},
             "Unexpected research archive identity or records")
    dossier = api.get_record(root, "dossier", seed["dossier_id"])["record"]
    previous = api.get_record(root, "dossier", seed["dossier_id"], revision=1)["record"]
    expected_body = DOSSIER_BODY
    if reviewed:
        early = seed["motif"][0]
        index, start, end = early["hit"]
        identity = _literary_source_identity(str(root / SOURCE), root, root, readable=True)
        reference = (f'Lixity/2 · {seed["project_id"]} · {identity} · {_digest(CURRENT)} · '
                     f'{early["paragraph_sha256"]} · L{early["line"]} · ¶ {index + 1} · {start}–{end}')
        expected_body += f"\n\nChapters 1 · Keep intentionally · {TERM}\n\n{reference}"
    _require(previous["title"] == DOSSIER and previous["body"] == DOSSIER_BODY
             and dossier["title"] == DOSSIER and dossier["body"] == expected_body
             and dossier["revision"] == (2 if reviewed else 1),
             "The dossier must contain the initial body and exactly the expected observation and range")
    _require(api.audit(root)["ok"], "The synthetic research archive did not pass its audit")
    files = {path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
             for path in (root / "research").rglob("*") if path.is_file()}
    return {"research_snapshot": snapshot.digest, "research_archive_sha256": _digest(_json(files)),
            "dossier_revision": dossier["revision"], "dossier_body_sha256": _digest(dossier["body"])}


def _inspect(store: ManuscriptStore, seed: dict[str, Any], *, reviewed: bool, revised: bool = False) -> dict[str, Any]:
    document = REVISED if revised else CURRENT
    _require(store.source.read_bytes() == document.encode("utf-8"), "Unexpected manuscript bytes")
    root = store.root
    settings = sha256((root / "lixity.toml").read_bytes()).hexdigest()
    _require(settings == seed["settings_sha256"], "Unexpected settings bytes")
    _require(store.recover(_digest(BASE))["text"] == BASE, "The original manuscript revision was not retained")
    if revised:
        _require(store.recover(_digest(CURRENT))["text"] == CURRENT, "The reviewed manuscript revision was not retained")
    report = literary_traces(store, _digest(document))
    chapter_count, prose_words = len(report["chapters"]), report["metrics"]["tokens"]
    _require(chapter_count == CHAPTER_COUNT and 55_000 <= prose_words <= 65_000,
             "The synthetic novel must have 26 chapters and 55,000 to 65,000 analyzed words")
    motif = _motif_evidence(report, document, seed["dossier_id"])
    state = {"source": SOURCE, "manuscript_sha256": _digest(document), "settings_sha256": settings,
             "chapter_count": chapter_count, "prose_words": prose_words,
             "motif": motif, "comparison": _prior_comparison(store, document),
             **_archive(root, seed, reviewed=reviewed)}
    if reviewed:
        state.update(_reading_state(report, motif, revised=revised))
        state["review_file_sha256"] = sha256((root / review_path(SOURCE)).read_bytes()).hexdigest()
    else:
        _require(report["reviews"]["available"] and not report["reviews"]["queue"]
                 and not (root / review_path(SOURCE)).exists(), "Seed unexpectedly contains saved readings")
    return state


def _seed(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    root.mkdir(parents=True, exist_ok=True)
    _require(not any(root.iterdir()), "Use an empty directory for the synthetic project")
    project_id = api.init(root, title=TITLE, language="en")["project_id"]
    dossier_id = api.create_dossier(root, DOSSIER, DOSSIER_BODY, language="en")["dossier_id"]
    settings = (f'title="{TITLE}"\nlanguage="en"\nmanuscript="{SOURCE}"\n'
                f'[terms.{TERM}]\ndossier_id="{dossier_id}"\n')
    (root / "lixity.toml").write_bytes(settings.encode("utf-8"))
    (root / SOURCE).write_bytes(BASE.encode("utf-8"))
    store = _store(root)
    _save(store, BASE, CURRENT, "a")
    seed = {"project_id": project_id, "dossier_id": dossier_id, "settings_sha256": _digest(settings)}
    state = _inspect(store, seed, reviewed=False)
    return {**seed, "motif": state["motif"]}, state


def _same_retained_state(state: dict[str, Any], previous: dict[str, Any]) -> None:
    for key in ("settings_sha256", "research_snapshot", "research_archive_sha256", "dossier_revision",
                "dossier_body_sha256", "review_file_sha256", "review_revision_sha256"):
        _require(state[key] == previous[key], f"{key} changed during the manuscript-only revision")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-source", action="store_true", help="For local harness tests only")
    parser.add_argument("phase", choices=("seed", "after-review", "revise", "final"))
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    helper = run_path(str(Path(__file__).with_name("smoke_desktop_project_transition.py")))
    runtime = helper["_runtime"](args.allow_source)
    root = args.project.resolve()
    receipt = root / RECEIPT
    if args.phase == "seed":
        seed, state = _seed(root)
        checkpoint = {"schema_version": SCHEMA, "seed": seed}
    else:
        checkpoint = json.loads(receipt.read_bytes())
        _require(checkpoint.get("schema_version") == SCHEMA, "Unexpected literary review checkpoint")
        seed = checkpoint["seed"]
        store = _store(root)
        if args.phase == "after-review":
            state = _inspect(store, seed, reviewed=True)
            checkpoint["after_review"] = state
        else:
            previous = checkpoint["after_review"]
            if args.phase == "revise":
                _require(_inspect(store, seed, reviewed=True) == previous,
                         "Current project differs from the verified review checkpoint")
                _save(store, CURRENT, REVISED, "b")
            state = _inspect(store, seed, reviewed=True, revised=True)
            _same_retained_state(state, previous)
    if args.phase in ("seed", "after-review"):
        FileUtils.atomic_write_bytes_if_changed(str(receipt), (_json(checkpoint) + "\n").encode("utf-8"))
    print(_json({"ok": True, "phase": args.phase, "runtime": runtime, "project_id": seed["project_id"],
                 "dossier_id": seed["dossier_id"], "base_revision_sha256": _digest(BASE), "state": state}))


if __name__ == "__main__":
    main()
