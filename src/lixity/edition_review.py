"""Explicit bilingual chapter review against the last accepted source text."""

import hashlib
import json
from pathlib import Path
from typing import Any

from .io import FileUtils
from .manuscript_editions import edition_file, parse_editions
from .markdown_parser import split_chapters
from .pipeline import resolve_document_config
from .research.repository import Repository, ResearchConflictError

_LIMIT = 16 * 1024 * 1024


def _chapters(root: Path, edition: dict[str, str], settings: dict[str, Any]) -> list[dict[str, Any]]:
    text, _ = FileUtils.read_source_snapshot(str(edition_file(root, edition)), maximum=_LIMIT)
    config, _ = resolve_document_config(text, edition["language"], project_config=settings)
    return [{"number": number, "title": title, "body": body, "digest": hashlib.sha256(body.encode()).hexdigest()}
            for number, title, body in split_chapters(text, config)]


def _locate(chapters: list[dict[str, Any]], anchor: dict[str, Any]) -> dict[str, Any] | None:
    same_title = [chapter for chapter in chapters if chapter["title"] == anchor["title"]]
    same_body = [chapter for chapter in chapters if chapter["digest"] == anchor["digest"]]
    exact = [chapter for chapter in same_title if chapter["digest"] == anchor["digest"]]
    if len(exact) == 1:
        return exact[0]
    if len(same_title) == 1 and not same_body:
        return same_title[0]
    if len(same_body) == 1 and not same_title:
        return same_body[0]
    return None


def review(root: Path, manuscript: str, settings: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    editions = parse_editions(settings.get("manuscript_editions", {}))
    source_id, target_id = request.get("source"), request.get("target")
    source = editions.get(source_id) if isinstance(source_id, str) else None
    target = editions.get(target_id) if isinstance(target_id, str) else None
    if not source or not target or source_id == target_id or edition_file(root, target) != Path(manuscript):
        raise ValueError("Choose a source edition and the currently open translation")
    repo = Repository(root)
    pair = hashlib.sha256(json.dumps([source_id, target_id]).encode()).hexdigest()
    path = repo.safe(root / "edition-reviews" / (pair + ".json"))
    action = request.get("action")
    if action not in ("list", "compare", "confirm"):
        raise ValueError("Unknown edition review action")
    if action == "confirm":
        with repo.locked():
            return _review(root, path, source, target, settings, request)
    return _review(root, path, source, target, settings, request)


def _review(root: Path, path: Path, source: dict[str, str], target: dict[str, str],
            settings: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    originals = _chapters(root, source, settings)
    translations = _chapters(root, target, settings)
    rows: list[dict[str, Any]] = []
    if path.exists():
        content = FileUtils.read_bounded_regular_bytes(str(path), maximum=_LIMIT, nofollow=True)[0]
        record = json.loads(content)
        if not isinstance(record, dict) or record.get("version") != 1 or not isinstance(record.get("links"), list):
            raise ValueError("Invalid edition review file")
        rows = record["links"]
    links = []
    for index, row in enumerate(rows):
        original = _locate(originals, row["source"])
        translation = _locate(translations, row["target"])
        state = "unresolved" if not original or not translation else (
            "source_changed" if original["digest"] != row["source"]["digest"] else
            "target_changed" if translation["digest"] != row["target"]["digest"] else "reviewed")
        links.append({"id": index, "source": original and original["number"], "target": translation and translation["number"],
                      "source_title": row["source"]["title"], "target_title": row["target"]["title"], "state": state})
    if request["action"] == "list":
        def choices(chapters: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [{"number": c["number"], "title": c["title"]} for c in chapters]
        return {"sources": choices(originals), "targets": choices(translations), "links": links}

    def choose(chapters: list[dict[str, Any]], key: str) -> dict[str, Any]:
        number = request.get(key)
        for chapter in chapters:
            if type(number) is int and number == chapter["number"]:
                return chapter
        raise ValueError("Select two available chapters")

    original = choose(originals, "source_chapter")
    translation = choose(translations, "target_chapter")
    link = next((item for item in links if item["source"] == original["number"]
                 and item["target"] == translation["number"]), None)
    repair = request.get("reassign")
    if repair is not None:
        if type(repair) is not int or not 0 <= repair < len(links) or links[repair]["state"] != "unresolved":
            raise ValueError("Choose an unresolved chapter assignment")
        if link is not None:
            raise ValueError("These chapters already have a review")
    index = repair if repair is not None else link["id"] if link else len(rows)
    previous = rows[index] if index < len(rows) else None
    token = hashlib.sha256(json.dumps([path.name, index, original["title"], original["number"], original["digest"],
                                      translation["title"], translation["number"], translation["digest"], previous],
                                     ensure_ascii=False).encode()).hexdigest()
    if request["action"] == "compare":
        return {"previous": previous["body"] if previous else None, "original": original["body"],
                "translation": translation["body"], "token": token}
    if token != request.get("token"):
        raise ResearchConflictError("Chapter or review changed; compare again")
    for chapters, selected in ((originals, original), (translations, translation)):
        if not _locate(chapters, selected):
            raise ValueError("Identical chapter headings and text cannot be distinguished")
    saved = {"source": {k: original[k] for k in ("title", "digest")},
             "target": {k: translation[k] for k in ("title", "digest")}, "body": original["body"]}
    rows[index:index + 1] = [saved]
    data = json.dumps({"version": 1, "links": rows}, ensure_ascii=False).encode()
    if len(data) > _LIMIT:
        raise ValueError("Chapter reviews exceed the project pair size limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    FileUtils.atomic_write_bytes_if_changed(str(path), data)
    return {"confirmed": True}
