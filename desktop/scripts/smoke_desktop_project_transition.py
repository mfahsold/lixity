#!/usr/bin/env python3
"""Seed and verify retained project data with an installed desktop runtime."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

import lixity
from lixity.config import read_explicit_project_config
from lixity.io import FileUtils
from lixity.manuscript_editing import ManuscriptStore
from lixity.pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config
from lixity.research import api
from lixity.research.repository import Repository

TITLE = "Lixity Synthetic Harbour"
SOURCE = "harbour-manuscript.md"
LANGUAGE = "en"
RECEIPT = "desktop-transition-receipt.json"
SCHEMA = "lixity-desktop-transition/1"
SHARED_SCHEMA = "lixity-desktop-transition-shared-project/1"
CHAPTER = "Arrival"
DOSSIER = "Harbour notes"
TERM = "lantern"
EDIT = "The door clicked."
OPENING = "Mara left the lantern on the sill."
BASE = f"# {TITLE}\n\n## {CHAPTER}\n\n{OPENING}\n\n## Departure\n\nThe lantern went dark at dawn.\n"
REVISED = BASE.replace(OPENING, f"{OPENING} {EDIT}")


def _require(condition: object, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _digest(content: bytes) -> str:
    return sha256(content).hexdigest()


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")


def _runtime(allow_source: bool) -> dict[str, Any]:
    _require(sys.flags.isolated and sys.flags.dont_write_bytecode, "Run this check with Python -I -B")
    executable = Path(sys.executable).absolute()
    module = Path(lixity.__file__).resolve()
    bundle = next((path for path in executable.parents if (path / "runtime-bundle-manifest.json").is_file()), None)
    target, layout = None, "source"
    if bundle is not None:
        manifest = json.loads((bundle / "runtime-bundle-manifest.json").read_bytes())
        expected = bundle / manifest["python_relpath"]
        _require(expected.samefile(executable), "Interpreter differs from the runtime manifest")
        _require(module.is_relative_to(bundle.resolve()), "The imported package is outside the runtime bundle")
        target, layout = manifest["target"], "runtime-manifest"
    elif sys.platform == "linux" and executable == Path("/usr/lib/Lixity/runtime/python/bin/python3.12"):
        # The DEB packages the Python directory under a fixed installed path.
        python_root = executable.parent.parent.resolve()
        _require(executable.resolve().is_relative_to(python_root) and module.is_relative_to(python_root),
                 "The imported package or interpreter is outside the installed DEB runtime")
        layout = "installed-deb"
    else:
        _require(allow_source, "Run with an installed desktop bundle's Python")
    return {
        "bundle_target": target,
        "layout": layout,
        "lixity_version": lixity.__version__,
        "machine": platform.machine(),
        "package": str(module),
        "python": str(executable),
        "python_version": platform.python_version(),
    }


def _store(root: Path) -> ManuscriptStore:
    return ManuscriptStore(root, root / SOURCE, language=LANGUAGE, project_config=read_explicit_project_config(root))


def _edit_selection(store: ManuscriptStore) -> dict[str, Any]:
    config, _ = resolve_document_config(REVISED, LANGUAGE, project_config=store.project_config)
    paragraph, = (item for item in document_paragraph_texts(REVISED, config) if item.text == f"{OPENING} {EDIT}")
    start = len(OPENING) + 1
    return {**paragraph_identity(paragraph), "start": start, "end": start + len(EDIT), "quote": EDIT}


def _seed_reading(store: ManuscriptStore, current: str, dossier_id: str) -> None:
    from lixity.literary_traces import literary_traces, record_trace_choice
    from lixity.trace_reviews import Choice

    report = literary_traces(store, current)
    group = next(group for group in report["motifs"] if group.get("dossier") == dossier_id)
    index, start, end = group["hits"][0]
    reviews = report["reviews"]
    paragraph, _ = reviews["evidence"][index]
    saved = record_trace_choice(store, current, Choice(
        schema_version="lixity-trace-choice/2",
        source=current, revision=reviews["revision"], analysis=reviews["analysis"], paragraph=paragraph,
        scope=json.dumps(["motifs", None, None, group["name"], True], separators=(",", ":")),
        index=index, start=start, end=end, role="review", status="keep",
    ))
    _require(saved["queue"][0]["state"] == "current", "The synthetic reading could not be saved")


def _seed(root: Path, *, shared_project: bool) -> str:
    root.mkdir(parents=True, exist_ok=True)
    _require(not any(root.iterdir()), "Use an empty directory for the synthetic project")
    project = api.init(root, title=TITLE, language=LANGUAGE)
    dossier_id = str(api.create_dossier(root, DOSSIER, "The lantern is a recurring prop.", language=LANGUAGE)["dossier_id"])
    (root / "lixity.toml").write_bytes(
        f'title="{TITLE}"\nlanguage="{LANGUAGE}"\nmanuscript="{SOURCE}"\n'
        f'[terms.{TERM}]\ndossier_id="{dossier_id}"\n'.encode(),
    )
    (root / SOURCE).write_bytes(BASE.encode("utf-8"))
    store = _store(root)
    base = store.open()["revision"]
    current = store.save(store.document, base, "a" * 32, REVISED)["revision"]
    if not shared_project:
        _seed_reading(store, current, dossier_id)
    claim = api.create_claim(root, title="Arrival edit", statement=EDIT, dossier_id=dossier_id)
    # Retain exactly the new sentence through the same verified evidence API as the reader.
    api.link_manuscript_claim(
        root, store.source, claim["claim_id"], claim_revision=1, allow_retention=True,
        expected_project_id=project["project_id"], expected_snapshot=claim["snapshot"], expected_source_sha256=current,
        selection=_edit_selection(store),
    )
    return dossier_id


def _reading_state(
    store: ManuscriptStore, current: str, prior: str, selection: dict[str, Any],
) -> dict[str, Any]:
    from lixity.literary_traces import literary_traces
    from lixity.trace_reviews import review_path

    _require(any(row["revision"] == prior for row in store.review_positions()),
             "The prior manuscript revision is missing from the comparison timeline")
    reviews = literary_traces(store, current)["reviews"]
    entry, = reviews["queue"]
    _require(entry["hit"] is not None, "The saved reading has no verified passage")
    index, start, end = entry["hit"]
    paragraph, line = reviews["evidence"][index]
    _require(entry["state"] == "current" and entry["item"]["status"] == "keep" and entry["item"]["role"] == "review"
             and index == 0 and line == selection["start_line"] and paragraph == selection["paragraph_sha256"]
             and REVISED.splitlines()[line - 1][start:end] == TERM,
             "The saved reading could not be resolved to the expected passage")
    return {
        "review_file_sha256": _digest((store.root / review_path(SOURCE)).read_bytes()),
        "review_revision_sha256": reviews["revision"],
        "reading": {"status": "keep", "role": "review", "term": TERM,
                    "paragraph_sha256": paragraph, "line": line, "start": start, "end": end},
    }


def _readback(root: Path, dossier_id: str, *, shared_project: bool) -> dict[str, Any]:
    store = _store(root)
    prior = _digest(BASE.encode("utf-8"))
    expected_current = _digest(REVISED.encode("utf-8"))
    source = store.source.read_bytes()
    current, text, recovered = store.read_review_texts(prior)
    _require(current == expected_current and source == REVISED.encode("utf-8") and text == REVISED,
             "The latest manuscript edit was not preserved")
    _require(recovered == BASE and store.recover(prior)["text"] == BASE,
             "The exact prior manuscript revision could not be read")
    settings = store.project_config
    _require((settings.get("title"), settings.get("language"), settings.get("manuscript"))
             == (TITLE, LANGUAGE, SOURCE), "The configured manuscript identity changed")
    _require(settings.get("terms", {}).get(TERM, {}).get("dossier_id") == dossier_id,
             "The setting that connects the motif to its dossier changed")

    snapshot = Repository(root).snapshot()
    _require(snapshot.project.title == TITLE and snapshot.project.language == LANGUAGE,
             "The research project identity changed")
    dossier = api.get_dossier(root, dossier_id)
    evidence = api.dossier_manuscript_evidence(root, dossier_id, manuscript=store.source)
    link, = evidence["quote_links"]
    anchor = link["anchor"]
    _require(dossier["title"] == DOSSIER and evidence["manuscript_path"] == SOURCE,
             "The linked dossier or its source could not be reopened")
    selection = _edit_selection(store)
    _require(link["anchor_state"] == "resolved" and anchor["source_sha256"] == current
             and all(anchor[key] == expected for key, expected in selection.items()),
             "The dossier evidence no longer resolves to the edit")
    _require(api.audit(root)["ok"], "The synthetic research archive did not pass its audit")
    archive = {path.relative_to(root).as_posix(): _digest(path.read_bytes())
               for path in (root / "research").rglob("*") if path.is_file()}
    result = {
        "title": TITLE,
        "language": LANGUAGE,
        "source": SOURCE,
        "chapter": CHAPTER,
        "manuscript_sha256": current,
        "prior_revision_sha256": prior,
        "settings_sha256": _digest((root / "lixity.toml").read_bytes()),
        "research_archive_sha256": _digest(_json_bytes(archive)),
        "research_snapshot": snapshot.digest,
        "dossier_id": dossier_id,
        "dossier_revision": evidence["dossier_revision"],
        "evidence_link_id": link["link_id"],
        "evidence_quote": EDIT,
    }
    if not shared_project:
        result.update(_reading_state(store, current, prior, selection))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-source", action="store_true", help="For local harness tests only")
    parser.add_argument("--shared-project", action="store_true",
                        help="Check project data supported on both sides of a version change")
    parser.add_argument("phase", choices=("seed", "verify"))
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    runtime = _runtime(args.allow_source)
    root = args.fixture.resolve()
    receipt = root / RECEIPT
    schema = SHARED_SCHEMA if args.shared_project else SCHEMA
    if args.phase == "seed" and not receipt.exists():
        dossier_id = _seed(root, shared_project=args.shared_project)
        state = _readback(root, dossier_id, shared_project=args.shared_project)
        FileUtils.atomic_write_bytes_if_changed(str(receipt), _json_bytes({"schema_version": schema, "state": state}))
        changed = True
    else:
        baseline = json.loads(receipt.read_bytes())
        _require(baseline["schema_version"] == schema, "Unexpected transition receipt schema")
        expected = baseline["state"]
        state = _readback(root, expected["dossier_id"], shared_project=args.shared_project)
        if state != expected:
            differences = [key for key in sorted(state) if state[key] != expected.get(key)]
            raise RuntimeError("Retained project differs from the seed: " + (", ".join(differences) or "receipt fields"))
        changed = False
    print(json.dumps({"ok": True, "phase": args.phase, "changed": changed, "runtime": runtime, "state": state},
                     sort_keys=True))


if __name__ == "__main__":
    main()
