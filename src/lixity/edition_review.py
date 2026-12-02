"""Explicit bilingual chapter review against the last accepted source text."""

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .io import FileUtils
from .manuscript_editions import edition_file, parse_editions
from .markdown_parser import split_chapters
from .pipeline import resolve_document_config
from .research.repository import Repository, ResearchConflictError

_LIMIT = 16 * 1024 * 1024


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _passages(body: str) -> list[dict[str, Any]]:
    parts = [part.strip() for part in re.split(r"\n[ \t]*\n+", body) if part.strip()]
    hashes = [_digest(part) for part in parts]
    counts = Counter(hashes)
    return [{"unique": counts[hashes[i]] == 1, "body": part, "number": i + 1, "digest": hashes[i],
             "before": hashes[i - 1] if i else None,
             "after": hashes[i + 1] if i + 1 < len(parts) else None}
            for i, part in enumerate(parts)]


def _find_passage(chapter: dict[str, Any], anchor: dict[str, Any]) -> dict[str, Any] | None:
    passages: list[dict[str, Any]] = chapter["passages"]
    exact = [p for p in passages if p["digest"] == anchor["digest"]]
    if anchor["unique"] and len(exact) == 1:
        return exact[0]
    contextual = [p for p in passages
                  if p["before"] == anchor["before"] and p["after"] == anchor["after"]]
    return contextual[0] if len(contextual) == 1 else None


def _chapters(root: Path, edition: dict[str, str], settings: dict[str, Any]) -> list[dict[str, Any]]:
    text, _ = FileUtils.read_source_snapshot(str(edition_file(root, edition)), maximum=_LIMIT)
    config, _ = resolve_document_config(text, edition["language"], project_config=settings)
    return [{"number": number, "title": title, "body": body, "digest": _digest(body), "passages": _passages(body)}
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
        if not isinstance(record, dict) or record.get("version") not in (1, 2) or not isinstance(record.get("links"), list):
            raise ValueError("Invalid edition review file")
        rows = record["links"]
    links = []
    for index, row in enumerate(rows):
        original = _locate(originals, row["source"])
        translation = _locate(translations, row["target"])
        scopes = {}
        resolved = []
        for key, chapter in (("source", original), ("target", translation)):
            anchor = row[key].get("passage")
            passage = _find_passage(chapter, anchor) if chapter and anchor else None
            if anchor:
                scopes[key + "_paragraph"] = passage["number"] if passage else None
                scopes[key + "_reviewed_paragraph"] = anchor["number"]
            resolved.append(passage if anchor else chapter)
        state = "unresolved"
        if all(resolved):
            state = "reviewed"
            for key, item in zip(("source", "target"), resolved, strict=True):
                if item and item["digest"] != row[key].get("passage", row[key])["digest"]:
                    state = key + "_changed"
                    break
        links.append({"id": index, "source": original and original["number"], "target": translation and translation["number"],
                      "source_title": row["source"]["title"], "target_title": row["target"]["title"], "state": state, **scopes})
    if request["action"] == "list":
        def choices(chapters: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [{"number": c["number"], "title": c["title"],
                     "paragraphs": [p["body"][:80] for p in c["passages"]]} for c in chapters]
        return {"sources": choices(originals), "targets": choices(translations), "links": links}

    def choose(chapters: list[dict[str, Any]], key: str) -> dict[str, Any]:
        number = request.get(key)
        for chapter in chapters:
            if type(number) is int and number == chapter["number"]:
                return chapter
        raise ValueError("Select two available chapters")

    original = choose(originals, "source_chapter")
    translation = choose(translations, "target_chapter")
    selected = {}
    for key, chapter in (("source", original), ("target", translation)):
        number = request.get(key + "_paragraph")
        if number is not None:
            if type(number) is not int or not 1 <= number <= len(chapter["passages"]):
                raise ValueError("Select an available paragraph")
            selected[key] = chapter["passages"][number - 1]
    if len(selected) == 1:
        raise ValueError("Select a paragraph in both editions")
    link = next((item for item in links if item["state"] != "unresolved" and item["source"] == original["number"]
                 and item["target"] == translation["number"]
                 and all(item.get(k + "_paragraph") == request.get(k + "_paragraph") for k in ("source", "target"))), None)
    repair = request.get("reassign")
    if repair is not None:
        if type(repair) is not int or not 0 <= repair < len(links) or links[repair]["state"] != "unresolved":
            raise ValueError("Choose an unresolved chapter assignment")
        if bool(selected) != ("passage" in rows[repair]["source"]):
            raise ValueError("Choose the same review scope when reassigning")
        if link is not None:
            raise ValueError("These chapters already have a review")
    index = repair if repair is not None else link["id"] if link else len(rows)
    previous = rows[index] if index < len(rows) else None
    token = hashlib.sha256(json.dumps([path.name, index, original["title"], original["number"], original["digest"],
                                      translation["title"], translation["number"], translation["digest"], previous,
                                      [p["number"] for p in selected.values()]],
                                     ensure_ascii=False).encode()).hexdigest()
    source_body = selected.get("source", original)["body"]
    target_body = selected.get("target", translation)["body"]
    if request["action"] == "compare":
        return {"previous": previous["body"] if previous else None, "original": source_body,
                "translation": target_body, "token": token}
    if token != request.get("token"):
        raise ResearchConflictError("Chapter or review changed; compare again")
    for chapters, chapter in ((originals, original), (translations, translation)):
        if not _locate(chapters, chapter):
            raise ValueError("Identical chapter headings and text cannot be distinguished")
    saved = {"source": {k: original[k] for k in ("title", "digest")},
             "target": {k: translation[k] for k in ("title", "digest")}, "body": source_body}
    for key, passage in selected.items():
        owner = original if key == "source" else translation
        if _find_passage(owner, passage) is None:
            raise ValueError("Identical passages cannot be distinguished; choose another passage")
        saved[key]["passage"] = {k: v for k, v in passage.items() if k != "body"}
    rows[index:index + 1] = [saved]
    data = json.dumps({"version": 2 if any("passage" in r["source"] for r in rows) else 1, "links": rows}, ensure_ascii=False).encode()
    if len(data) > _LIMIT:
        raise ValueError("Chapter reviews exceed the project pair size limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    FileUtils.atomic_write_bytes_if_changed(str(path), data)
    return {"confirmed": True}
