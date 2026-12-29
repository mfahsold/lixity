"""Explicit bilingual chapter review against the last accepted text on each side."""

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .io import FileUtils
from .manuscript_editions import apply_edition_settings, edition_file, parse_editions
from .markdown_parser import chapter_body_line_offsets, split_chapters
from .models import CorpusConfig
from .pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config
from .research.repository import Repository, ResearchConflictError

_LIMIT = 16 * 1024 * 1024
_REVIEW_VERSION = 5
WRITE_ACTIONS = ("confirm", "omit", "restore")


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


def _range(chapter: dict[str, Any], start: int, end: int) -> dict[str, Any]:
    passages = chapter["passages"][start - 1:end]
    first = passages[0]
    if start == end:
        return dict(first)
    body = "\n\n".join(p["body"] for p in passages)
    return {"number": start, "end": end, "body": body, "digest": _digest(body),
            "bounds": [{k: v for k, v in p.items() if k != "body"} for p in (first, passages[-1])]}


def _resolve(chapter: dict[str, Any], anchor: dict[str, Any]) -> dict[str, Any] | None:
    if "bounds" not in anchor:
        return _find_passage(chapter, anchor)
    first, last = (_find_passage(chapter, bound) for bound in anchor["bounds"])
    if first and last and first["number"] < last["number"]:
        return _range(chapter, first["number"], last["number"])
    # When both endpoints were edited, retain only a single equal-length span
    # bracketed by the original outer neighbours and consistent with surviving endpoints.
    width = anchor["end"] - anchor["number"]
    passages = chapter["passages"]
    candidates = [p["number"] for p, q in zip(passages, passages[width:], strict=False)
                  if p["before"] == anchor["bounds"][0]["before"] and q["after"] == anchor["bounds"][1]["after"]
                  and (not first or p["number"] == first["number"]) and (not last or q["number"] == last["number"])]
    if len(candidates) == 1:
        return _range(chapter, candidates[0], candidates[0] + width)
    return None


def _pair_path(root: Path, source: str, target: str) -> Path:
    pair = _digest(json.dumps([source, target]))
    return Repository(root).safe(root / "edition-reviews" / (pair + ".json"))


def _read_edition(root: Path, edition: dict[str, str], settings: dict[str, Any]) -> tuple[str, CorpusConfig]:
    text, _ = FileUtils.read_source_snapshot(str(edition_file(root, edition)), maximum=_LIMIT)
    config, _ = resolve_document_config(text, edition["language"], project_config=apply_edition_settings(settings, edition))
    return text, config


def _chapters(text: str, config: CorpusConfig) -> list[dict[str, Any]]:
    return [{"number": number, "title": title, "body": body, "digest": _digest(body), "passages": _passages(body)}
            for number, title, body in split_chapters(text, config)]


def _reader_position(text: str, config: CorpusConfig, request: dict[str, Any]) -> tuple[int, int] | None:
    """Map a verified Reader paragraph to its containing edition review block."""
    chapter, start, end = (request.get(key) for key in ("chapter", "start_line", "end_line"))
    digest = request.get("paragraph_sha256")
    if (type(chapter) is not int or chapter < 1 or type(start) is not int or start < 1
            or type(end) is not int or end < start or not isinstance(digest, str)
            or not re.fullmatch(r"[a-f0-9]{64}", digest)):
        raise ValueError("Choose a current Reader paragraph")
    if not any(paragraph.chapter_num == chapter and paragraph.start_line == start and paragraph.end_line == end
               and paragraph_identity(paragraph)["paragraph_sha256"] == digest
               for paragraph in document_paragraph_texts(text, config)):
        raise ResearchConflictError("Reader paragraph changed; reopen the manuscript")
    body_offset = chapter_body_line_offsets(text, config).get(chapter)
    body = next((body for number, _, body in split_chapters(text, config) if number == chapter), None)
    if body_offset is None or body is None:
        return None
    # Review blocks retain Markdown while the Reader displays projected prose.
    # Compare source line spans so formatting and repeated text do not misroute a lookup.
    offset, line = 0, body_offset + 1
    for passage in _passages(body):
        prose = passage["body"]
        position = body.index(prose, offset)
        line += body.count("\n", offset, position)
        last_line = line + prose.count("\n")
        if line <= start <= end <= last_line:
            return chapter, passage["number"]
        offset, line = position + len(prose), last_line
    return None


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


def _reader_pairs(root: Path, editions: dict[str, dict[str, str]], current: str) -> Iterator[tuple[str, str, Path]]:
    for other in editions:
        if other != current:
            for source, target in ((current, other), (other, current)):
                path = _pair_path(root, source, target)
                if path.exists():
                    yield source, target, path


def chapter_assignments(
    root: Path, manuscript: Path, settings: dict[str, Any], chapter: int, snapshot: tuple[str, CorpusConfig],
) -> dict[str, Any]:
    """Summarize existing pairs in both directions without exporting counterpart prose."""
    editions = parse_editions(settings.get("manuscript_editions", {}))
    current = next((key for key, entry in editions.items() if root / entry["path"] == manuscript), None)
    pairs: list[dict[str, Any]] = []
    if current is None:
        return {"available": True, "pairs": pairs}
    for source, target, path in _reader_pairs(root, editions, current):
        side = "source" if current == source else "target"
        other = target if current == source else source
        summary: dict[str, Any] = {"source": source, "target": target, "side": side, "edition": editions[other]["title"]}
        try:
            result = _review(root, path, editions[source], editions[target], settings, {"action": "list"},
                             source_snapshot=snapshot if side == "source" else None,
                             target_snapshot=snapshot if side == "target" else None)
        except (OSError, ValueError, KeyError, TypeError):
            summary["available"] = False
        else:
            local = [row for row in result["links"] if row[side] == chapter]
            summary.update(available=True, links=local,
                           unplaced=sum(row[side] is None for row in result["links"]),
                           unassigned=sum(gap["side"] == side and gap["chapter"] == chapter and gap["state"] == "unassigned"
                                          for gap in result["coverage"]))
        pairs.append(summary)
    return {"available": True, "pairs": pairs}


def review(root: Path, manuscript: str, settings: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    editions = parse_editions(settings.get("manuscript_editions", {}))
    action = request.get("action")
    if action in ("reader", "reader_passage"):
        rows: list[dict[str, Any]] = []
        key = "hints" if action == "reader" else "comparisons"
        current = next((key for key, entry in editions.items() if root / entry["path"] == Path(manuscript)), None)
        if current is None:
            return {key: rows}
        snapshot = None
        position = None
        if action == "reader_passage":
            snapshot = _read_edition(root, editions[current], settings)
            position = _reader_position(*snapshot, request)
            if position is None:
                return {key: rows}
        size = 0
        for source_key, target_key, path in _reader_pairs(root, editions, current):
            side = "source" if current == source_key else "target"
            other_key = target_key if side == "source" else source_key
            result = _review(root, path, editions[source_key], editions[target_key], settings,
                             {"action": "reader_passage_links" if position else "reader_links", "side": side, "position": position},
                             source_snapshot=snapshot if side == "source" else None,
                             target_snapshot=snapshot if side == "target" else None)
            for row in result[key]:
                if key == "comparisons":
                    size += sum(len((row[name] or "").encode()) for name in (
                        "previous", "previous_translation", "original", "translation"))
                    if size > _LIMIT:
                        raise ValueError("Linked passages exceed the comparison size limit")
                rows.append({**row, "source": source_key, "target": target_key, "edition": editions[other_key]["title"]})
        return {key: rows}
    source_id, target_id = request.get("source"), request.get("target")
    source = editions.get(source_id) if isinstance(source_id, str) else None
    target = editions.get(target_id) if isinstance(target_id, str) else None
    if not isinstance(source_id, str) or not isinstance(target_id, str) or not source or not target or source_id == target_id or (edition_file(root, target) != Path(manuscript)
            and not (request.get("action") in ("reader_compare", "list", "compare", "sample") and edition_file(root, source) == Path(manuscript))):
        raise ValueError("Choose a source edition and the currently open translation")
    repo = Repository(root)
    path = _pair_path(root, source_id, target_id)
    if action not in ("list", "compare", "reader_compare", "confirm", "omit", "restore", "sample"):
        raise ValueError("Unknown edition review action")
    if action in WRITE_ACTIONS:
        with repo.locked():
            return _review(root, path, source, target, settings, request)
    return _review(root, path, source, target, settings, request)


def _resolve_review_pair(
    row: dict[str, Any], original: dict[str, Any] | None, translation: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[dict[str, Any] | None], list[str], str]:
    """Resolve both saved anchors and compare them with their own baselines."""
    scopes = {}
    resolved = []
    for key, chapter in (("source", original), ("target", translation)):
        anchor = row[key].get("passage")
        passage = _resolve(chapter, anchor) if chapter and anchor else None
        if anchor:
            scopes[key + "_paragraph"] = passage["number"] if passage else None
            if "end" in anchor:
                scopes[key + "_end"] = passage["end"] if passage else None
                scopes[key + "_reviewed_end"] = anchor["end"]
            scopes[key + "_reviewed_paragraph"] = anchor["number"]
        resolved.append(passage if anchor else chapter)
    changed = [
        key for key, item in zip(("source", "target"), resolved, strict=True)
        if item is not None and item["digest"] != row[key].get("passage", row[key])["digest"]
    ]
    if not all(resolved):
        state = "unresolved"
    elif len(changed) == 2:
        state = "both_changed"
    else:
        state = changed[0] + "_changed" if changed else "reviewed"
    return scopes, resolved, changed, state


def _baseline(row: dict[str, Any] | None) -> dict[str, Any]:
    # Versions 1–4 stored the target digest, never the translated words.
    return {"previous": row and row["body"], "previous_translation": row and row.get("target_body"),
            "decision": row and row.get("decision", "reviewed")}


def _review_links(rows: list[dict[str, Any]], originals: list[dict[str, Any]], translations: list[dict[str, Any]],
                  request: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Resolve saved assignments before preparing coverage or accepting a revision."""
    links = []
    hints = []
    comparisons = []
    for index, row in enumerate(rows):
        original = _locate(originals, row["source"])
        translation = _locate(translations, row["target"])
        scopes, resolved, changed, state = _resolve_review_pair(row, original, translation)
        links.append({"id": index, "source": original and original["number"], "target": translation and translation["number"],
                      "decision": row.get("decision", "reviewed"),
                      "source_title": row["source"]["title"], "target_title": row["target"]["title"], "state": state, **scopes})
        if request["action"] == "reader_passage_links" and state != "unresolved":
            side = request["side"]
            chapter, paragraph = request["position"]
            here = original if side == "source" else translation
            first = scopes.get(side + "_paragraph")
            last = scopes.get(side + "_end") or first
            source_passage, target_passage = resolved
            if (here and here["number"] == chapter and first is not None and last is not None
                    and first <= paragraph <= last and source_passage and target_passage):
                comparisons.append({"id": index, "state": state, **_baseline(row),
                                    "original": source_passage["body"], "translation": target_passage["body"], **scopes})
        if request["action"] == "reader_links" and state not in ("reviewed", "unresolved"):
            side = request["side"]
            chapter = original if side == "source" else translation
            if chapter and (number := scopes.get(side + "_paragraph")):
                prior = row["body"] if side == "source" else row.get("target_body")
                if prior is not None and side in changed:
                    limit = scopes.get(side + "_end") or number
                    for old, current_passage in zip(prior.split("\n\n"), chapter["passages"][number - 1:limit], strict=False):
                        if old != current_passage["body"]:
                            number = current_passage["number"]
                            break
                hints.append({"id": index, "chapter": chapter["number"], "state": state,
                              "digest": chapter["passages"][number - 1]["digest"]})
    return links, hints, comparisons


def _review(root: Path, path: Path, source: dict[str, str], target: dict[str, str],
            settings: dict[str, Any], request: dict[str, Any], *,
            source_snapshot: tuple[str, CorpusConfig] | None = None,
            target_snapshot: tuple[str, CorpusConfig] | None = None) -> dict[str, Any]:
    originals = _chapters(*(source_snapshot or _read_edition(root, source, settings)))
    translations = _chapters(*(target_snapshot or _read_edition(root, target, settings)))
    rows, omissions = _load(path)
    links, hints, comparisons = _review_links(rows, originals, translations, request)
    if request["action"] == "reader_passage_links":
        return {"comparisons": comparisons}
    if request["action"] in ("list", "reader_links", "omit", "restore"):
        coverage = []
        for side, chapters in (("source", originals), ("target", translations)):
            covered = {(link[side], n) for link in links if link["state"] != "unresolved" and link.get(side + "_paragraph")
                       for n in range(link[side + "_paragraph"], (link.get(side + "_end") or link[side + "_paragraph"]) + 1)}
            omitted = {}
            for entry in omissions:
                if entry["side"] == side and (ch := _locate(chapters, entry["chapter"])):
                    item = _find_passage(ch, entry["passage"])
                    if item and item["digest"] == entry["passage"]["digest"]:
                        omitted[ch["number"], item["number"]] = entry
            for ch in chapters:
                for item in ch["passages"]:
                    position = ch["number"], item["number"]
                    if position in covered:
                        continue
                    state = "omitted" if position in omitted else "unassigned"
                    row = {"chapter": ch["number"], "paragraph": item["number"], "side": side,
                           "state": state, "digest": item["digest"], "title": ch["title"], "excerpt": item["body"][:80]}
                    if request["action"] in ("omit", "restore") and all(request.get(k) == row[k] for k in ("side", "chapter", "paragraph", "digest")):
                        if request["action"] == "restore" and position in omitted:
                            omissions.remove(omitted[position])
                        elif request["action"] == "omit" and state == "unassigned" and _find_passage(ch, item) == item:
                            omissions.append({"side": side, "chapter": {k: ch[k] for k in ("title", "digest")},
                                              "passage": {k: v for k, v in item.items() if k != "body"}})
                        else:
                            raise ResearchConflictError("Coverage changed or ambiguous; reopen review")
                        _save(path, rows, omissions)
                        return {"confirmed": True}
                    if request["action"] == "list":
                        coverage.append(row)
                    if request.get("side") == side and state == "unassigned" and request["action"] == "reader_links":
                        hints.append(row)
        if request["action"] in ("omit", "restore"):
            raise ResearchConflictError("Coverage changed; reopen review")
    if request["action"] == "sample":
        ids = request.get("ids")
        if not isinstance(ids, list) or not ids or len(ids) > 256 or any(type(i) is not int or not 0 <= i < len(links) for i in ids):
            raise ValueError("Select up to 256 linked passages")
        sample = []
        sample_bytes = 0
        for i in dict.fromkeys(ids):
            row = links[i]
            if row["state"] == "unresolved":
                raise ValueError("Resolve the selected passage before export")
            texts = {}
            for side, chapters in (("source", originals), ("target", translations)):
                ch = next(c for c in chapters if c["number"] == row[side])
                start = row.get(side + "_paragraph")
                texts[side] = _range(ch, start, row.get(side + "_end") or start)["body"] if start else ch["body"]
            sample_bytes += sum(len(text.encode()) for text in texts.values())
            if sample_bytes > _LIMIT:
                raise ValueError("Selected passages exceed the sample size limit")
            sample.append({"link": row, "texts": texts})
        return {"sample": sample}
    if request["action"] == "reader_links":
        return {"hints": hints}
    if request["action"] == "reader_compare":
        link_id = request.get("id")
        if type(link_id) is not int or not 0 <= link_id < len(links) or links[link_id]["state"] == "unresolved":
            raise ValueError("Review assignment unavailable")
        row_link = links[link_id]
        request = {"action": "compare", "source_chapter": row_link["source"], "target_chapter": row_link["target"],
                   **{k: row_link[k] for k in ("source_paragraph", "target_paragraph", "source_end", "target_end") if k in row_link}}

    if request["action"] == "list":
        def choices(chapters: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [{"number": c["number"], "title": c["title"],
                     "paragraphs": [p["body"][:80] for p in c["passages"]]} for c in chapters]
        return {"sources": choices(originals), "targets": choices(translations), "links": links, "coverage": coverage}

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
        end = request.get(key + "_end", number)
        if number is None and end is None:
            continue
        if type(number) is not int or not 1 <= number <= len(chapter["passages"]):
            raise ValueError("Select an available paragraph")
        if type(end) is not int or not number <= end <= len(chapter["passages"]):
            raise ValueError("Select an end paragraph at or after the start")
        selected[key] = _range(chapter, number, end)
    if len(selected) == 1:
        raise ValueError("Select a paragraph in both editions")
    link = next((item for item in links if item["state"] != "unresolved" and item["source"] == original["number"]
                 and item["target"] == translation["number"]
                 and all(item.get(k + "_paragraph") == request.get(k + "_paragraph") for k in ("source", "target"))
                 and all(item.get(k + "_end") == p.get("end") for k, p in selected.items())), None)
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
                                      [(p["number"], p.get("end")) for p in selected.values()]],
                                     ensure_ascii=False).encode()).hexdigest()
    source_body = selected.get("source", original)["body"]
    target_body = selected.get("target", translation)["body"]
    if request["action"] == "compare":
        return {**_baseline(previous), "original": source_body, "translation": target_body, "token": token}
    if token != request.get("token"):
        raise ResearchConflictError("Chapter or review changed; compare again")
    decision = request.get("decision", "reviewed")
    if decision not in ("reviewed", "independent") or (decision == "independent" and link is None):
        raise ValueError("Choose a review decision for this assignment")
    for chapters, chapter in ((originals, original), (translations, translation)):
        if not _locate(chapters, chapter):
            raise ValueError("Identical chapter headings and text cannot be distinguished")
    saved: dict[str, Any] = {"source": {k: original[k] for k in ("title", "digest")},
                             "target": {k: translation[k] for k in ("title", "digest")},
                             "body": source_body, "target_body": target_body, "decision": decision}
    for key, passage in selected.items():
        owner = original if key == "source" else translation
        if _resolve(owner, passage) is None:
            raise ValueError("Identical passages cannot be distinguished; choose another passage")
        saved[key]["passage"] = {k: v for k, v in passage.items() if k != "body"}
    _save_baseline(path, rows, omissions, index, saved)
    return {"confirmed": True}


def _validate_baseline(row: dict[str, Any]) -> None:
    if not isinstance(row, dict) or row.get("decision", "reviewed") not in ("reviewed", "independent"):
        raise ValueError("Invalid edition review decision")
    for side, field in (("source", "body"), ("target", "target_body")):
        anchor = row.get(side)
        if not isinstance(anchor, dict):
            raise ValueError("Invalid edition review anchor")
        if field == "target_body" and field not in row and "decision" not in row:
            continue
        scope = anchor.get("passage", anchor)
        if (not isinstance(scope, dict) or not isinstance(row.get(field), str)
                or _digest(row[field]) != scope.get("digest")):
            raise ValueError("Stored edition review text does not match the reviewed passage")


def _load(path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate current and historical baselines before resolving any assignments."""
    if not path.exists():
        return [], []
    content = FileUtils.read_bounded_regular_bytes(str(path), maximum=_LIMIT, nofollow=True)[0]
    record = json.loads(content)
    if (not isinstance(record, dict) or type(record.get("version")) is not int
            or not 1 <= record["version"] <= _REVIEW_VERSION or not isinstance(record.get("links"), list)):
        raise ValueError("Invalid edition review file")
    rows = record["links"]
    for row in rows:
        _validate_baseline(row)
        history = row.get("history", [])
        if not isinstance(history, list):
            raise ValueError("Invalid edition review history")
        for entry in history:
            _validate_baseline(entry)
    return rows, record.get("omissions", [])


def _save_baseline(path: Path, rows: list[dict[str, Any]], omissions: list[dict[str, Any]],
                   index: int, saved: dict[str, Any]) -> None:
    """Preserve earlier evidence, including incomplete legacy baselines and reassignments."""
    if index < len(rows):
        prior = dict(rows[index])
        history = prior.pop("history", [])
        if saved == prior:
            return
        saved["history"] = [*history, prior]
    rows[index:index + 1] = [saved]
    _save(path, rows, omissions)


def _save(path: Path, rows: list[dict[str, Any]], omissions: list[dict[str, Any]]) -> None:
    data = json.dumps({"version": _REVIEW_VERSION, "links": rows, "omissions": omissions}, ensure_ascii=False).encode()
    if len(data) > _LIMIT:
        raise ValueError("Chapter reviews exceed the project pair size limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    FileUtils.atomic_write_bytes_if_changed(str(path), data)
