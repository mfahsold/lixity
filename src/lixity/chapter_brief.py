"""Read one chapter's editorial history from the accepted local records."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import _json
from .config import read_explicit_project_config
from .edition_review import chapter_assignments
from .io import FileUtils
from .manuscript_editing import ManuscriptStore
from .manuscript_editions import edition_settings
from .markdown_parser import split_chapters
from .pipeline import document_paragraph_texts, resolve_document_config
from .research.manuscript import manuscript_review_data
from .research.models import Claim, ClaimRelation, Reference
from .research.repository import Repository, ResearchConflictError, Snapshot
from .research.revisions import claim_relation_view
from .style_profile import ParagraphText
from .trace_reviews import author_approvals
from .workspace import resolve_manuscript_target

_ARCHIVE_KINDS = frozenset({"claim", "claim_relation", "dossier", "manuscript_claim_link"})


def _decisions(store: ManuscriptStore, paragraphs: list[ParagraphText], digest: str,
               chapter: int, unique_title: str | None) -> dict[str, Any]:
    approvals = author_approvals(store, paragraphs, digest)
    items = []
    unplaced = 0
    for entry in approvals:
        approval = entry["item"]["approval"]
        hit = entry["hit"]
        if hit is None:
            unplaced += 1
            if approval["chapter"] != unique_title:
                continue
        elif paragraphs[hit[0]].chapter_num != chapter:
            continue
        items.append({**approval, "state": entry["state"], "hit": hit,
                      "line": paragraphs[hit[0]].start_line if hit else None})
    return {"available": True, "items": items, "unplaced": unplaced}


def _research(store: ManuscriptStore, paragraphs: list[ParagraphText], digest: str,
              chapter: int, unique_title: str | None) -> dict[str, Any]:
    repo = Repository(store.root)
    if not repo.safe(repo.data).exists():
        return {"available": True, "snapshot": None, "claims": [], "relations": [], "unplaced": 0}
    snapshot = repo.snapshot(kinds=_ARCHIVE_KINDS)
    report = manuscript_review_data(snapshot, source_path=store.source.relative_to(store.root).as_posix(),
                                    source_sha256=digest, paragraphs=paragraphs)
    # A relationship is an author's explicit assertion. Proximity alone is not a link.
    places: dict[str, set[int]] = defaultdict(set)
    by_line = {p.start_line: i for i, p in enumerate(paragraphs)}
    claims = []
    local_ids = set()
    unplaced = 0
    for row in report["links"]:
        number = row["resolved_chapter_num"]
        anchor = row["anchor"]
        identifier = row["claim_id"]
        if number is not None:
            if not row["claim_withdrawn"]:
                places[identifier].add(number)
            if number != chapter:
                continue
        else:
            unplaced += 1
            if unique_title is None or anchor.get("chapter_title") != unique_title:
                continue
        line = row["resolved_start_line"]
        hit = None if line is None else [by_line[line], row["resolved_start"], row["resolved_end"]]
        current = snapshot.latest(identifier, Claim)
        pinned = snapshot.get(Reference(id=identifier, revision=row["claim_revision"]), Claim)
        if not row["claim_withdrawn"]:
            local_ids.add(identifier)
        claims.append({
            "link_id": row["link_id"], "claim_id": identifier, "title": current.title,
            "statement": None if row["claim_withdrawn"] else current.statement,
            "pinned_statement": pinned.statement if current != pinned and not row["claim_withdrawn"] else None,
            "revision": current.revision, "pinned_revision": row["claim_revision"],
            "pinned_title": row["claim_title"], "quote": anchor["quote"], "line": line, "hit": hit,
            "previous_chapter": anchor.get("chapter_title"), "flags": row["flags"], "review_needed": row["review_needed"],
            "withdrawn": row["claim_withdrawn"], "dossier_id": row["current_dossier_id"],
        })
    for claim in claims:
        claim["other_chapters"] = sorted(places[claim["claim_id"]] - {chapter})
    relations = _relations(snapshot, local_ids, places, chapter)
    return {"available": True, "snapshot": snapshot.digest, "claims": claims, "relations": relations,
            "unplaced": unplaced}


def _relations(snapshot: Snapshot, local_ids: set[str], places: dict[str, set[int]],
               chapter: int) -> list[dict[str, Any]]:
    relations = []
    withdrawn = {identifier for _, kind, identifier in snapshot.lifecycle if kind == "claim"}
    for record in snapshot.records.values():
        if not isinstance(record, ClaimRelation) or record.state != "active":
            continue
        if not local_ids.intersection((record.from_claim_ref.id, record.to_claim_ref.id)):
            continue
        relation = claim_relation_view(snapshot, record)
        for endpoint in (relation["from_claim"], relation["to_claim"]):
            key = endpoint["claim_id"]
            endpoint["chapters"] = sorted(places[key] - {chapter})
            if key in withdrawn:
                relation["review_needed"] = True
        relations.append(relation)
    return relations


def _section(load: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """An unreadable optional store must not turn into zero matches."""
    try:
        return load()
    except (OSError, ValueError):
        return {"available": False, "reason": "records_unavailable"}


def chapter_brief(store: ManuscriptStore, chapter: int, *, expected: str | None = None,
                  include_research: bool = True) -> dict[str, Any]:
    """Collect live anchors for a saved chapter without running the style analysis or writing files."""
    text, digest = FileUtils.read_source_snapshot(str(store.source))
    if expected is not None and digest != expected:
        raise ResearchConflictError("Refresh the manuscript before opening the chapter")
    config, _ = resolve_document_config(text, store.language, project_config=store.project_config)
    chapters = {n: title for n, title, _ in split_chapters(text, config)}
    if type(chapter) is not int or chapter not in chapters:
        raise ValueError("Choose an existing chapter")
    title = chapters[chapter]
    unique_title = title if title and list(chapters.values()).count(title) == 1 else None
    paragraphs = document_paragraph_texts(text, config)
    result: dict[str, Any] = {
        "schema_version": "lixity-chapter-brief/1", "chapter": chapter, "title": title,
        "source_sha256": digest, "source_path": store.source.relative_to(store.root).as_posix(),
        "neighbours": [{"chapter": n, "title": t} for n, t in chapters.items() if abs(chapter - n) == 1],
    }
    result["decisions"] = _section(lambda: _decisions(store, paragraphs, digest, chapter, unique_title))
    result["research"] = (_section(lambda: _research(store, paragraphs, digest, chapter, unique_title))
                          if include_research else {"available": False, "reason": "different_research_project"})
    result["translations"] = _section(lambda: chapter_assignments(
        store.root, store.source, read_explicit_project_config(store.root), chapter, (text, config)))
    if FileUtils.read_source_snapshot(str(store.source))[1] != digest:
        raise ResearchConflictError("The manuscript changed while reading the chapter")
    if len(_json.dumps_bytes(result)) > 8 * 1024**2:
        raise ValueError("Chapter review exceeds the response limit")
    return result


def project_chapter_brief(project: str, manuscript: str | None, chapter: int, language: str | None) -> dict[str, Any]:
    target = resolve_manuscript_target(manuscript, project=project)
    root, source = Path(target.root), Path(target.manuscript)
    settings = edition_settings(source, read_explicit_project_config(root), root=root)
    store = ManuscriptStore(root, source, language=language or settings.get("language", "en"), project_config=settings)
    return chapter_brief(store, chapter)
