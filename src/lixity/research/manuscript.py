"""Manual manuscript associations and read-only review of exact displayed anchors."""

import unicodedata
import warnings
from bisect import bisect_right
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import TypeAdapter, ValidationError

from ..config import PROJECT_CONFIG_FILENAMES, _load_toml
from ..io import FileUtils
from ..markdown_parser import strip_inline_markup
from ..pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config
from ..sentences import split_prose_sentence_spans
from ..status import ManuscriptFlag, ManuscriptState
from ..style_profile import ParagraphProfile, ParagraphText
from .models import (
    Claim,
    Decision,
    Dossier,
    Identifier,
    ManuscriptAnchor,
    ManuscriptClaimLink,
    Reference,
    RevisionChange,
    Tombstone,
)
from .repository import (
    Repository,
    ResearchConflictError,
    ResearchError,
    ResearchStorageError,
    Snapshot,
)


class ManuscriptLinkExistsError(ResearchConflictError):
    """An active association already owns this exact claim selection."""

    def __init__(self, link_id: str) -> None:
        self.link_id = link_id
        super().__init__(
            f"This claim selection already has an active association: {link_id}; "
            "review or revise that association instead of creating a duplicate"
        )


def resolve_project_manuscript_path(repository: Repository, manuscript: str | Path) -> tuple[Path, str]:
    """Resolve inside the explicit project; traversal and escaping symlinks fail.

    Contained internal aliases keep their relative path inside the project, while
    OS parent symlinks above the project root (e.g. macOS ``/var -> /private/var``)
    normalize to ``repository.root``.
    """
    supplied = Path(manuscript).expanduser()
    if ".." in supplied.parts:
        raise ResearchError("Manuscript path must remain inside the explicit project")
    path = supplied if supplied.is_absolute() else repository.root / supplied
    try:
        path.resolve().relative_to(repository.root)
    except (ValueError, OSError, RuntimeError):
        raise ResearchError("Manuscript path escapes the explicit project") from None
    try:
        relative = path.relative_to(repository.root).as_posix()
    except ValueError:
        relative = ""
        for ancestor in (path, *path.parents):
            try:
                if ancestor.resolve() == repository.root:
                    relative = path.relative_to(ancestor).as_posix()
                    break
            except (OSError, RuntimeError):
                break
        if not relative:
            raise ResearchError("Manuscript path escapes the explicit project") from None
    if relative == ".":
        raise ResearchError("Supply a manuscript file inside the explicit project")
    return repository.root / relative, relative


_source_path = resolve_project_manuscript_path


def _paragraphs(
    text: str,
    repository: Repository,
    language: str | None,
    project_config: Mapping[str, Any] | None,
) -> list[ParagraphText]:
    # Only this project's files participate. No user or ancestor config discovery.
    settings: dict[str, Any] = {}
    try:
        if project_config is None:
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                for name in PROJECT_CONFIG_FILENAMES:
                    path = repository.root / name
                    if path.exists():
                        repository.safe(path)
                        settings.update(_load_toml(path))
        else:
            settings.update(project_config)
        config, _ = resolve_document_config(
            text, language or settings.get("language", "en"), project_config=settings
        )
        return document_paragraph_texts(text, config)
    except (ValueError, Warning) as exc:
        raise ResearchError("Could not resolve explicit manuscript analysis settings") from exc


def manuscript_link_view(snapshot: Snapshot, record: ManuscriptClaimLink) -> dict[str, Any]:
    """Resolve the pinned claim, preserving the earlier dossier association."""
    claim = snapshot.get(record.claim_ref, Claim)
    current = snapshot.latest(claim.id, Claim)
    changed = current.revision != claim.revision
    withdrawn = any(
        kind == "claim" and identifier == claim.id
        for _operation, kind, identifier in snapshot.lifecycle
    )
    return {
        "link_id": record.id,
        "revision": record.revision,
        "state": record.state,
        "claim_id": claim.id,
        "claim_revision": claim.revision,
        "claim_current_revision": current.revision,
        "claim_title": claim.title,
        "claim_changed": changed,
        "claim_withdrawn": withdrawn,
        "dossier_id": claim.dossier_ref.id if claim.dossier_ref else None,
        "dossier_revision": claim.dossier_ref.revision if claim.dossier_ref else None,
        "current_dossier_id": current.dossier_ref.id if current.dossier_ref else None,
        "current_dossier_revision": current.dossier_ref.revision if current.dossier_ref else None,
        "anchor": record.anchor.model_dump(mode="json"),
        "review_needed": changed or withdrawn,
        "note": record.note,
    }


def list_manuscript_links(
    project: str | Path, *, claim_id: str | None = None, include_retracted: bool = False
) -> dict[str, Any]:
    snapshot = Repository(project).snapshot()
    return manuscript_links_data(snapshot, claim_id=claim_id, include_retracted=include_retracted)


def manuscript_links_data(
    snapshot: Snapshot, *, claim_id: str | None = None, include_retracted: bool = False
) -> dict[str, Any]:
    """Build the native association list from one verified archive view."""
    if claim_id is not None:
        try:
            snapshot.latest(Reference(id=claim_id).id, Claim)
        except ValidationError:
            raise ResearchError("Invalid claim identifier") from None
    links = [
        manuscript_link_view(snapshot, record)
        for record in snapshot.records.values()
        if isinstance(record, ManuscriptClaimLink)
        and (include_retracted or record.state == "active")
        and (claim_id is None or record.claim_ref.id == claim_id)
    ]
    return {
        "schema_version": "research-manuscript-links-local/1",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "archive_schema_version": snapshot.manifest.schema_version,
        "links": links,
    }


def _exact_anchor_candidates(
    paragraphs_with_same_hash: Sequence[ParagraphProfile | ParagraphText],
    anchor: ManuscriptAnchor,
    source_sha256: str | None,
) -> list[ParagraphProfile | ParagraphText]:
    candidates = [p for p in paragraphs_with_same_hash if p.text[anchor.start:anchor.end] == anchor.quote]
    if len(candidates) > 1 and source_sha256 == anchor.source_sha256:
        # Only the original bytes can disambiguate identical copies by the
        # old line span. A different draft could put another copy there.
        return [p for p in candidates if (p.start_line, p.end_line) == (anchor.start_line, anchor.end_line)]
    return candidates


def _chapter_changed(previous: str | None, current: str | None) -> bool:
    # Chapter numbers and line positions shift when unrelated material is inserted.
    # Compare only the recorded heading. Matching titles cannot disambiguate namesakes.
    if previous is None or current is None:
        return False
    return unicodedata.normalize("NFC", previous) != unicodedata.normalize("NFC", current)


def _review_context(
    anchor: ManuscriptAnchor, resolved: ParagraphProfile | ParagraphText | None, flags: list[str],
) -> dict[str, Any]:
    """Keep the live context and review decision separate from exact quote resolution."""
    if resolved and _chapter_changed(anchor.chapter_title, resolved.chapter_title):
        flags = [*flags, ManuscriptFlag.CHAPTER_CHANGED]
    return {
        "flags": flags,
        # A file edit elsewhere does not invalidate a unique, unchanged association.
        "review_needed": any(flag != ManuscriptFlag.SOURCE_CHANGED for flag in flags),
        "resolved_start_line": resolved.start_line if resolved else None,
        "resolved_end_line": resolved.end_line if resolved else None,
        "resolved_chapter_num": resolved.chapter_num if resolved else None,
        "resolved_chapter_title": resolved.chapter_title if resolved else None,
    }


def manuscript_review_data(
    snapshot: Snapshot,
    *,
    source_path: str,
    source_sha256: str | None,
    paragraphs: Sequence[ParagraphProfile | ParagraphText],
    source_state: str = "available",
    include_context: bool = False,
) -> dict[str, Any]:
    """Resolve live evidence and derive review flags without changing the saved pin."""
    by_hash: dict[str, list[ParagraphProfile | ParagraphText]] = {}
    for paragraph in paragraphs:
        by_hash.setdefault(paragraph_identity(paragraph)["paragraph_sha256"], []).append(paragraph)
    quote_index: _ParagraphQuoteIndex | None = None
    rows = []
    for record in snapshot.records.values():
        if (
            not isinstance(record, ManuscriptClaimLink)
            or record.state != "active"
            or record.anchor.source_path != source_path
        ):
            continue
        row = manuscript_link_view(snapshot, record)
        displayed_flags = (ManuscriptFlag.CLAIM_CHANGED, ManuscriptFlag.CLAIM_WITHDRAWN)
        flags: list[str] = [flag for flag in displayed_flags if row[flag]]
        anchor = record.anchor
        resolved: ParagraphProfile | ParagraphText | None = None
        resolved_start: int | None = None
        resolved_end: int | None = None
        candidate_lines: list[int] = []
        if source_state != "available":
            flags.append("source_" + source_state)  # missing/unreadable keep their own code
            state = ManuscriptState.UNAVAILABLE
        else:
            if source_sha256 != anchor.source_sha256:
                flags.append(ManuscriptFlag.SOURCE_CHANGED)
            candidates = _exact_anchor_candidates(by_hash.get(anchor.paragraph_sha256, ()), anchor, source_sha256)
            if len(candidates) == 1:
                resolved, state = candidates[0], ManuscriptState.RESOLVED
                resolved_start, resolved_end = anchor.start, anchor.end
                candidate_lines = [resolved.start_line]
            elif len(candidates) > 1:
                state = ManuscriptState.AMBIGUOUS
                flags.append(ManuscriptFlag.ANCHOR_AMBIGUOUS)
                candidate_lines = [p.start_line for p in candidates]
            else:
                # The pinned paragraph was edited. The recorded quote is the
                # contract: exactly one remaining occurrence keeps the anchor
                # resolvable (`adjusted`); missing or duplicated quotes need
                # review before any re-pin.
                if quote_index is None:
                    quote_index = _ParagraphQuoteIndex(paragraphs)
                occurrences = _quote_occurrences(paragraphs, anchor.quote, index=quote_index)
                if len(occurrences) == 1:
                    resolved, resolved_start = occurrences[0]
                    resolved_end = resolved_start + len(anchor.quote)
                    state = ManuscriptState.ADJUSTED
                    flags.append(ManuscriptFlag.ANCHOR_ADJUSTED)
                    candidate_lines = [resolved.start_line]
                elif len(occurrences) > 1:
                    state = ManuscriptState.AMBIGUOUS
                    flags.append(ManuscriptFlag.ANCHOR_AMBIGUOUS)
                    candidate_lines = sorted({p.start_line for p, _ in occurrences})
                else:
                    state = ManuscriptState.CHANGED
                    flags.append(ManuscriptFlag.ANCHOR_CHANGED)
        row.update(
            source_path=source_path,
            current_source_sha256=source_sha256,
            anchor_state=state,
            resolved_start=resolved_start,
            resolved_end=resolved_end,
            candidate_lines=candidate_lines,
            **_review_context(anchor, resolved, flags),
        )
        rows.append(row)
    result = {
        "schema_version": "research-manuscript-review-local/1",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "archive_schema_version": snapshot.manifest.schema_version,
        "source_path": source_path,
        "source_state": source_state,
        "current_source_sha256": source_sha256,
        "links": rows,
        "review_needed_count": sum(row["review_needed"] for row in rows),
    }
    if include_context:
        result["passage_context"] = _passage_context_data(snapshot, rows)
    return result


def _passage_context_data(snapshot: Snapshot, rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Project bounded exact-passage summaries from the review's single snapshot.

    The sparse paragraph list contains only exact resolved associations. An
    unavailable record invalidates that paragraph's summary, never its review
    rows. Full record bodies remain behind the existing explicit viewer reads.
    """
    from .editorial import dossier_reviews

    def summary(record: Claim | Dossier) -> dict[str, Any]:
        return {"id": record.id, "title": record.title, "revision": record.revision}

    by_paragraph: dict[tuple[int, int, str], list[dict[str, Any]]] = {}
    for row in rows:
        if row["anchor_state"] == ManuscriptState.RESOLVED:
            key = (row["resolved_start_line"], row["resolved_end_line"], row["anchor"]["paragraph_sha256"])
            by_paragraph.setdefault(key, []).append(row)
    unavailable = {(kind, identifier) for _operation, kind, identifier in snapshot.lifecycle}
    decisions: dict[str, list[dict[str, Any]]] | None = None
    decisions_by_claim: dict[Reference, Decision] = {}
    for record in snapshot.records.values():
        if isinstance(record, Decision) and record.claim_ref and ("decision", record.id) not in unavailable:
            previous = decisions_by_claim.get(record.claim_ref)
            if previous is None or (record.created_at, record.id) > (
                previous.created_at, previous.id
            ):
                decisions_by_claim[record.claim_ref] = record
    paragraphs = []
    for (start, end, paragraph_hash), associations in by_paragraph.items():
        groups: dict[str, dict[str, Any]] = {}
        claims: dict[tuple[str, str], dict[str, Any]] = {}
        versions: dict[tuple[str, int], dict[str, Any]] = {}
        state = "ready"
        selected = associations[:5]
        for row in selected:
            if ("claim", row["claim_id"]) in unavailable or (
                row["dossier_id"] and ("dossier", row["dossier_id"]) in unavailable
            ):
                state = "unavailable"
                break
            claim = snapshot.get(Reference(id=row["claim_id"], revision=row["claim_revision"]), Claim)
            current_claim = snapshot.latest(claim.id, Claim)
            dossier = snapshot.get(claim.dossier_ref, Dossier) if claim.dossier_ref else None
            group_key = "dossier:" + dossier.id if dossier else "claim:" + claim.id
            if group_key not in groups:
                current_dossier = snapshot.latest(dossier.id, Dossier) if dossier else None
                if dossier and decisions is None:
                    decisions = dossier_reviews(snapshot)
                groups[group_key] = {
                    "dossier": {"current": summary(current_dossier), "pins": []} if current_dossier else None,
                    "claims": [],
                    "decisions": [{"id": item["decision_id"], "title": item["title"], "revision": item["revision"]}
                                  for item in (decisions or {}).get(dossier.id, [])] if dossier else [],
                }
            group = groups[group_key]
            if dossier:
                pins = group["dossier"]["pins"]
                if dossier.revision != group["dossier"]["current"]["revision"] and not any(
                    pin["revision"] == dossier.revision for pin in pins
                ):
                    pins.append(summary(dossier))
            claim_key = (group_key, claim.id)
            if claim_key not in claims:
                item: dict[str, Any] = {"current": summary(current_claim), "versions": []}
                claims[claim_key] = item
                group["claims"].append(item)
            version_key = (claim.id, claim.revision)
            if version_key not in versions:
                version: dict[str, Any] = {"pinned": summary(claim), "confidence": claim.confidence,
                                          "dossier_revision": dossier.revision if dossier else None,
                                          "associations": []}
                decision = decisions_by_claim.get(Reference(id=claim.id, revision=claim.revision))
                if decision is not None:
                    version["linked_decision"] = {
                        "id": decision.id, "revision": decision.revision, "title": decision.title,
                        "rationale": decision.rationale, "deviation_from_fact": decision.deviation_from_fact,
                    }
                versions[version_key] = version
                claims[claim_key]["versions"].append(version)
            versions[version_key]["associations"].append({
                "link_id": row["link_id"], "anchor": row["anchor"],
                "flags": [flag for flag in row["flags"] if flag in {
                    ManuscriptFlag.SOURCE_CHANGED, ManuscriptFlag.CLAIM_WITHDRAWN, ManuscriptFlag.CHAPTER_CHANGED,
                }],
            })
        paragraphs.append({"start_line": start, "end_line": end, "paragraph_sha256": paragraph_hash,
                           "state": state, "total": len(associations),
                           "shown": len(selected) if state == "ready" else 0,
                           "groups": list(groups.values()) if state == "ready" else []})
    return {"schema_version": "research-passage-context-local/1", "paragraphs": paragraphs}


def review_manuscript_links(
    project: str | Path,
    manuscript: str | Path,
    *,
    expected_project_id: str | None = None,
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
    include_context: bool = False,
    verify_entire_archive: bool = True,
) -> dict[str, Any]:
    """Review exact anchors. Interactive reads can validate only the relevant kinds."""
    repository = Repository(project)
    kinds = {"claim", "dossier", "manuscript_claim_link"}
    if include_context:
        kinds.update(("decision", "decision_acknowledgement"))
    snapshot = repository.snapshot() if verify_entire_archive else repository.snapshot(kinds=frozenset(kinds))
    if expected_project_id is not None and snapshot.project.id != expected_project_id:
        raise ResearchConflictError("Research project changed; reopen the intended project")
    return read_manuscript_review(repository, snapshot, manuscript, language=language,
                                  project_config=project_config, include_context=include_context)


def read_manuscript_review(
    repository: Repository,
    snapshot: Snapshot,
    manuscript: str | Path,
    *,
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
    include_context: bool = False,
) -> dict[str, Any]:
    """Validate anchors against one source and the caller's archive snapshot."""
    path, relative = _source_path(repository, manuscript)
    state, source_sha256, paragraphs = "available", None, []
    try:
        text, source_sha256 = FileUtils.read_source_snapshot(str(path))
        paragraphs = _paragraphs(text, repository, language, project_config)
    except FileNotFoundError:
        state = "missing"
    except (OSError, UnicodeError):
        state, source_sha256 = "unreadable", None
    return manuscript_review_data(
        snapshot,
        source_path=relative,
        source_sha256=source_sha256,
        paragraphs=paragraphs,
        source_state=state,
        include_context=include_context,
    )


def manuscript_terms_data(
    snapshot: Snapshot,
    *,
    source_path: str,
    source_sha256: str | None,
    paragraphs: Sequence[ParagraphProfile | ParagraphText],
    terms: object = None,
    source_state: str = "available",
    selected_term: str | None = None,
    selected_dossier: str | None = None,
    include_exclusions: bool = False,
) -> dict[str, Any]:
    """Derive source-bound term and prop occurrences from displayed paragraphs (read-only)."""
    from ..terms import derive_manuscript_term_occurrences, parse_terms

    try:
        parsed_terms = parse_terms(terms)
        if selected_dossier is not None:
            TypeAdapter(Identifier).validate_python(selected_dossier)
        derived = derive_manuscript_term_occurrences(
            paragraphs,
            parsed_terms,
            source_path=source_path,
            source_sha256=source_sha256,
            source_state=source_state,
            selected_term=selected_term,
            selected_dossier=selected_dossier,
            include_exclusions=include_exclusions,
        )
    except (ValidationError, ValueError) as exc:
        raise ResearchError(f"Invalid term configuration: {exc}") from exc
    if include_exclusions and derived["occurrences"]:
        copies = Counter(paragraph.text for paragraph in paragraphs)
        for row in derived["occurrences"]:
            row["exclusion"] = _term_exclusion(row, copies[paragraphs[row["paragraph_index"]].text] > 1)
    return {
        "schema_version": "research-manuscript-terms-local/1",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "archive_schema_version": snapshot.manifest.schema_version,
        **({"dossier_id": selected_dossier} if selected_dossier is not None else {}),
        **derived,
    }


def review_manuscript_terms(
    project: str | Path,
    manuscript: str | Path,
    *,
    term: str | None = None,
    dossier_id: str | None = None,
    expected_project_id: str | None = None,
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
    draft_profile: dict[str, Any] | None = None,
    include_exclusions: bool = False,
    verify_entire_archive: bool = True,
) -> dict[str, Any]:
    """Derive candidates without writing. Interactive reads can validate only archive identity."""
    from ..config import read_explicit_project_config

    repository = Repository(project)
    snapshot = repository.snapshot() if verify_entire_archive else repository.snapshot(kinds=frozenset())
    if expected_project_id is not None and snapshot.project.id != expected_project_id:
        raise ResearchConflictError("Research project changed; reopen the intended project")
    try:
        effective_config = (
            dict(project_config)
            if project_config is not None
            else read_explicit_project_config(repository.root, maximum_bytes=65536)
        )
    except ValueError as exc:
        raise ResearchError(f"Invalid project configuration: {exc}") from exc
    path, relative = _source_path(repository, manuscript)
    state, source_sha256, paragraphs = "available", None, []
    try:
        text, source_sha256 = FileUtils.read_source_snapshot(str(path))
        paragraphs = _paragraphs(text, repository, language, effective_config)
    except FileNotFoundError:
        state = "missing"
    except (OSError, UnicodeError):
        state, source_sha256 = "unreadable", None
    if draft_profile is not None:
        if state != "available" or term is None or dossier_id is not None:
            raise ResearchError("Choose a term and an available manuscript")
        language_key = language or effective_config.get("language", "en")
        if language_key == "auto":
            language_key = resolve_document_config(text, language_key, project_config=effective_config)[1].key
        return _preview_term_profile(snapshot, paragraphs, relative, source_sha256, effective_config.get("terms"),
                                     term, draft_profile, language_key)
    return manuscript_terms_data(
        snapshot,
        source_path=relative,
        source_sha256=source_sha256,
        paragraphs=paragraphs,
        terms=effective_config.get("terms"),
        source_state=state,
        selected_term=term,
        selected_dossier=dossier_id,
        include_exclusions=include_exclusions,
    )


def _term_exclusion(row: dict[str, Any], repeated: bool) -> dict[str, Any]:
    anchor = {key: row[key] for key in ("source_path", "paragraph_sha256", "start_line", "start", "end")}
    if repeated:
        # Even if one copy is later removed, the surviving copy might be the
        # wrong one. Only the exact source establishes which copy was chosen.
        anchor["source_sha256"] = row["source_sha256"]
    return anchor


def _term_hit_context(row: dict[str, Any], text: str, spans: list[tuple[int, int]]) -> dict[str, Any]:
    """Show the matching sentence without retaining its prose in project settings."""
    start, end = row["start"], row["end"]
    left = spans[max(0, bisect_right(spans, (start, len(text))) - 1)][0] if spans else 0
    right = spans[max(0, bisect_right(spans, (end - 1, len(text))) - 1)][1] if spans else len(text)
    return {
        **{key: row[key] for key in ("chapter", "chapter_title", "start_line", "quote", "ambiguous")},
        "context_before": ("…" if start - left > 160 else "") + text[max(start - 160, left):start],
        "context_after": text[end:min(end + 160, right)] + ("…" if right - end > 160 else ""),
        "exclusion": row["exclusion"],
    }


def _preview_term_profile(snapshot: Snapshot, paragraphs: Sequence[ParagraphProfile | ParagraphText],
                          source_path: str, source_sha256: str | None, raw: Any,
                          term: str, draft: dict[str, Any], language_key: str) -> dict[str, Any]:
    """Compare the saved and proposed profiles against one manuscript snapshot."""
    from ..terms import parse_terms

    saved = parse_terms(raw)
    candidate = {name: profile.model_dump(mode="json") for name, profile in saved.items()}
    candidate[term] = draft
    options: dict[str, Any] = {
        "source_path": source_path, "source_sha256": source_sha256, "paragraphs": paragraphs, "selected_term": term,
    }
    previous = manuscript_terms_data(snapshot, terms=raw, include_exclusions=True, **options)["occurrences"] if term in saved else []
    proposed = manuscript_terms_data(snapshot, terms=candidate, include_exclusions=True, **options)
    sentences: dict[int, list[tuple[int, int]]] = {}

    def index(rows: list[dict[str, Any]]) -> dict[tuple[int, int, int], dict[str, Any]]:
        return {(row["paragraph_index"], row["start"], row["end"]): row for row in rows}

    def preview_hit(row: dict[str, Any]) -> dict[str, Any]:
        number = row["paragraph_index"]
        text = paragraphs[number].text
        if number not in sentences:
            sentences[number] = split_prose_sentence_spans(text, language_key)
        return _term_hit_context(row, text, sentences[number])

    before, after = index(previous), index(proposed["occurrences"])
    groups = {
        "added": [after[key] for key in after if key not in before],
        "removed": [before[key] for key in before if key not in after],
        "retained": [after[key] for key in after if key in before],
    }
    return {
        "schema_version": "research-term-profile-preview/1",
        "source_sha256": source_sha256,
        "exclusion_review": proposed["terms"][0].get("exclusion_review", []),
        "exclusion_lines": proposed["terms"][0].get("exclusion_lines", []),
        "groups": {
            name: {"count": len(rows), "hits": [preview_hit(row) for row in rows[:100]]}
            for name, rows in groups.items()
        },
        "ambiguous_before": sum(row["ambiguous"] for row in before.values()),
        "ambiguous_after": sum(row["ambiguous"] for row in after.values()),
    }


def dossier_manuscript_evidence(
    project: str | Path,
    dossier_id: str,
    *,
    manuscript: str | Path | None = None,
    expected_project_id: str | None = None,
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Derive read-only manuscript quotations and configured term occurrences for a dossier.

    Collects:
      - Active manuscript quote links for claims associated with this dossier.
      - Configured terms linked to this dossier (via term.dossier_id == dossier_id).
      - If a manuscript file is provided or configured, resolves current occurrences and chapter anchors.

    Never creates archive revisions, mutates authored body, or replaces accepted pins.
    """
    repository = Repository(project)
    snapshot = repository.snapshot()
    if expected_project_id is not None and snapshot.project.id != expected_project_id:
        raise ResearchConflictError("Research project changed; reopen the intended project")
    return read_dossier_manuscript_evidence(
        repository, snapshot, dossier_id, manuscript=manuscript, language=language, project_config=project_config,
    )


def read_dossier_manuscript_evidence(
    repository: Repository,
    snapshot: Snapshot,
    dossier_id: str,
    *,
    manuscript: str | Path | None = None,
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Derive dossier evidence against the caller's verified archive snapshot."""
    from ..terms import derive_manuscript_term_occurrences, parse_terms

    try:
        dossier = snapshot.latest(dossier_id, Dossier)
    except (ValidationError, KeyError):
        raise ResearchError(f"Dossier not found: {dossier_id}") from None

    if manuscript is None:
        try:
            from ..workspace import configured_manuscript

            manuscript = configured_manuscript(repository.root)
        except (ResearchError, OSError, ValueError):
            manuscript = None

    relative_path: str | None = None
    manuscript_available = False
    source_sha256: str | None = None
    paragraphs: Sequence[ParagraphProfile | ParagraphText] = []

    if manuscript is not None:
        try:
            path, relative_path = _source_path(repository, manuscript)
            text, source_sha256 = FileUtils.read_source_snapshot(str(path))
            paragraphs = _paragraphs(text, repository, language, project_config)
            manuscript_available = True
        except (ResearchError, FileNotFoundError, OSError, UnicodeError):
            manuscript_available = False

    # 1. Resolve quote links for claims pointing to this dossier
    if manuscript_available and relative_path is not None:
        reviewed = manuscript_review_data(
            snapshot,
            source_path=relative_path,
            source_sha256=source_sha256,
            paragraphs=paragraphs,
            source_state="available",
        )
        quote_links = [
            link
            for link in reviewed["links"]
            if link.get("dossier_id") == dossier.id or link.get("current_dossier_id") == dossier.id
        ]
    else:
        all_links = manuscript_links_data(snapshot, include_retracted=False)["links"]
        quote_links = [
            link
            for link in all_links
            if link.get("dossier_id") == dossier.id or link.get("current_dossier_id") == dossier.id
        ]

    # 2. Configured terms linked to this dossier
    from ..config import read_explicit_project_config

    try:
        effective_config = (
            dict(project_config)
            if project_config is not None
            else read_explicit_project_config(repository.root, maximum_bytes=65536)
        )
    except (ResearchError, OSError, ValueError):
        effective_config = {}
    terms_raw = effective_config.get("terms")
    try:
        parsed_terms = parse_terms(terms_raw)
    except (ValidationError, ValueError):
        parsed_terms = {}

    has_manuscript = manuscript_available and relative_path is not None
    terms_result = derive_manuscript_term_occurrences(
        paragraphs if has_manuscript else (),
        parsed_terms,
        source_path=relative_path or "",
        source_sha256=source_sha256 if has_manuscript else None,
        source_state="available" if has_manuscript else "missing",
        selected_dossier=dossier.id,
    )
    term_occurrences = terms_result["occurrences"]
    term_summaries = terms_result["terms"]

    return {
        "schema_version": "research-dossier-manuscript-evidence-local/1",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "dossier_id": dossier.id,
        "dossier_title": dossier.title,
        "dossier_revision": dossier.revision,
        "manuscript_path": relative_path if manuscript_available else None,
        "manuscript_available": manuscript_available,
        "quote_links": quote_links,
        "terms": term_summaries,
        "term_occurrences": term_occurrences,
        "summary": {
            "quote_link_count": len(quote_links),
            "term_count": len(term_summaries),
            "term_occurrence_count": len(term_occurrences),
        },
    }


class _ParagraphQuoteIndex:
    """Character 3-gram inverted index for fast exact quote lookup across paragraphs."""

    def __init__(self, paragraphs: Sequence[ParagraphProfile | ParagraphText]) -> None:
        self.paragraphs = paragraphs
        self._trigrams: dict[str, set[int]] = {}
        for idx, paragraph in enumerate(paragraphs):
            text = paragraph.text
            for pos in range(len(text) - 2):
                gram = text[pos : pos + 3]
                bucket = self._trigrams.get(gram)
                if bucket is None:
                    self._trigrams[gram] = {idx}
                else:
                    bucket.add(idx)

    def candidate_indices(self, quote: str) -> list[int] | None:
        """Return sorted paragraph indices containing all 3-grams of `quote`, or None if len < 3."""
        if len(quote) < 3:
            return None
        postings: list[set[int]] = []
        seen: set[str] = set()
        for pos in range(len(quote) - 2):
            gram = quote[pos : pos + 3]
            if gram in seen:
                continue
            seen.add(gram)
            bucket = self._trigrams.get(gram)
            if not bucket:
                return []
            postings.append(bucket)
        postings.sort(key=len)
        matched = set(postings[0])
        for bucket in postings[1:]:
            matched.intersection_update(bucket)
            if not matched:
                return []
        return sorted(matched)


def _quote_occurrences(
    paragraphs: Sequence[ParagraphProfile | ParagraphText],
    quote: str,
    *,
    limit: int | None = None,
    index: _ParagraphQuoteIndex | None = None,
) -> list[tuple[ParagraphProfile | ParagraphText, int]]:
    """Exact quote occurrences in displayed text, stopping at an optional limit.

    The recorded quote is the link's contract: whole-paragraph hashes guard the
    pinned identity, but a still-unique quote keeps the anchor resolvable when
    the surrounding paragraph text changes.
    """
    occurrences: list[tuple[ParagraphProfile | ParagraphText, int]] = []
    candidate_idxs = index.candidate_indices(quote) if index is not None else None
    iterable = (
        (paragraphs[idx] for idx in candidate_idxs)
        if candidate_idxs is not None
        else paragraphs
    )
    for paragraph in iterable:
        start = paragraph.text.find(quote)
        while start != -1:
            occurrences.append((paragraph, start))
            if limit is not None and len(occurrences) >= limit:
                return occurrences
            start = paragraph.text.find(quote, start + 1)
    return occurrences


def resolve_manuscript_anchor(
    project: str | Path,
    manuscript: str | Path,
    *,
    query: str,
    query_format: Literal["display", "markdown"] = "display",
    line: int | None = None,
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve one displayed-text quote to exact selection fields (read-only).

    Offsets and quotes refer to ``ParagraphProfile.text``. The default query is
    literal displayed text; explicit Markdown queries use that same projection
    before exact matching. Neither mode includes headings or folds Unicode/case.
    """
    if query_format not in ("display", "markdown"):
        raise ResearchError("Unsupported query format; choose display or markdown")
    if not isinstance(query, str) or not query.strip():
        raise ResearchError("Provide a nonempty quote to resolve")
    if query_format == "markdown":
        query = strip_inline_markup(query)
        if not query.strip():
            raise ResearchError("Provide a nonempty displayed quote after Markdown cleanup")
    if line is not None and (type(line) is not int or line < 1):
        raise ResearchError("Line must be a positive integer")
    repository = Repository(project)
    snapshot = repository.snapshot()
    path, relative = _source_path(repository, manuscript)
    try:
        text, _source_sha256 = FileUtils.read_source_snapshot(str(path))
    except (OSError, UnicodeError) as exc:
        raise ResearchError("Manuscript source is missing or unreadable") from exc
    paragraphs = _paragraphs(text, repository, language, project_config)
    scope = "in the displayed paragraphs"
    if line is not None:
        paragraphs = [
            paragraph
            for paragraph in paragraphs
            if paragraph.start_line <= line <= paragraph.end_line
        ]
        scope = "in the paragraph at the given line"
    occurrences = _quote_occurrences(paragraphs, query, limit=2)
    if not occurrences:
        message = f"Quote was not found {scope}"
        if query_format == "display":
            message += (
                "; inline Markdown markers are removed from the displayed text. "
                "For a copied Markdown quote, use find-anchor --query-format markdown"
            )
        else:
            message += " after supported inline Markdown cleanup"
        raise ResearchError(message + "; headings are outside paragraph anchors")
    if len(occurrences) > 1:
        lines = ", ".join(
            str(paragraph.start_line) for paragraph in paragraphs if query in paragraph.text
        )
        raise ResearchError(
            f"Quote is ambiguous {scope} (lines: {lines}); add --line to choose one"
        )
    paragraph, start = occurrences[0]
    identity = paragraph_identity(paragraph)
    return {
        "schema_version": "research-anchor-local/1",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "source_path": relative,
        "start_line": paragraph.start_line,
        "end_line": paragraph.end_line,
        "paragraph_sha256": identity["paragraph_sha256"],
        "start": start,
        "end": start + len(query),
        "quote": query,
    }


def _advance_link_claim(
    record: ManuscriptClaimLink, claim: Claim, actor: str, reason: str | None,
) -> ManuscriptClaimLink:
    revision_reason = (
        reason.strip()
        if isinstance(reason, str) and reason.strip()
        else "Accept current claim revision"
    )
    return record.model_copy(
        update={
            "revision": record.revision + 1,
            "created_by": actor,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            "claim_ref": Reference(id=claim.id, revision=claim.revision),
            "change": RevisionChange(
                change_kind="correction",
                reason=revision_reason,
                previous_revision=record.revision,
            ),
        }
    )


def _resolve_anchor_quote(
    paragraphs: Sequence[ParagraphText], anchor: ManuscriptAnchor, new_quote: str | None,
    line: int | None, *, source_sha256: str, line_option: str,
) -> tuple[ParagraphProfile | ParagraphText, int, str]:
    if new_quote is not None:
        if not isinstance(new_quote, str) or not new_quote.strip():
            raise ResearchError("Provide a nonempty replacement quote to re-pin")
        if line is not None and (type(line) is not int or line < 1):
            raise ResearchError("Line must be a positive integer")
        scoped = (
            [p for p in paragraphs if p.start_line <= line <= p.end_line]
            if line is not None
            else paragraphs
        )
        occurrences = _quote_occurrences(scoped, new_quote)
        if len(occurrences) == 0:
            raise ResearchError("Replacement quote was not found in the displayed paragraphs")
        if len(occurrences) > 1:
            raise ResearchError(f"Replacement quote is ambiguous; add {line_option} to choose one")
        quote_to_pin = new_quote
    else:
        occurrences = _quote_occurrences(paragraphs, anchor.quote)
        exact = _exact_anchor_candidates(
            [p for p, start in occurrences if start == anchor.start
             and paragraph_identity(p)["paragraph_sha256"] == anchor.paragraph_sha256],
            anchor,
            source_sha256,
        )
        if len(exact) == 1:
            return exact[0], anchor.start, anchor.quote
        if len(occurrences) != 1:
            raise ResearchError(
                "Only a uniquely resolvable anchor can be re-pinned; review the manuscript first"
            )
        quote_to_pin = anchor.quote
    target, start = occurrences[0]
    return target, start, quote_to_pin


def _validated_anchor(
    anchor: ManuscriptAnchor, relative: str, source_sha256: str,
    target: ParagraphProfile | ParagraphText, start: int, quote_to_pin: str,
) -> ManuscriptAnchor:
    end = start + len(quote_to_pin)
    identity = paragraph_identity(target)
    try:
        return ManuscriptAnchor.model_validate(
            {
                **anchor.model_dump(),
                "source_path": relative,
                "source_sha256": source_sha256,
                "chapter_title": target.chapter_title,
                "start_line": target.start_line,
                "end_line": target.end_line,
                "paragraph_sha256": identity["paragraph_sha256"],
                "start": start,
                "end": end,
                "quote": quote_to_pin,
            }
        )
    except ValidationError:
        raise ResearchError("Invalid replacement quote or anchor bounds") from None


def _anchor_matches_without_repin(
    previous: ManuscriptAnchor, current: ManuscriptAnchor, *,
    explicit_selection: Sequence[ParagraphText] | None = None,
) -> bool:
    """Keep the original pin when the current passage still identifies it."""
    if previous.chapter_title is None or _chapter_changed(previous.chapter_title, current.chapter_title):
        return False
    same_quote = (
        previous.paragraph_sha256 == current.paragraph_sha256
        and (previous.start, previous.end, previous.quote) == (current.start, current.end, current.quote)
    )
    if not same_quote or explicit_selection is None:
        return same_quote
    if previous == current:
        return True
    copies = (
        p for p in explicit_selection
        if p.text[previous.start:previous.end] == previous.quote
        and paragraph_identity(p)["paragraph_sha256"] == previous.paragraph_sha256
    )
    return sum(1 for _ in copies) == 1


def _anchor_change_reason(quote_changed: bool, unchanged_identity: bool) -> str:
    if quote_changed:
        return "Update quote to the revised manuscript text"
    if unchanged_identity:
        return "Re-anchor the quote to the selected occurrence"
    return "Re-anchor to the adjusted paragraph (quote unchanged)"


def _prepare_reanchored_link(
    snapshot: Snapshot,
    link_id: str,
    *,
    relative: str,
    source_sha256: str,
    expected_revision: int,
    paragraphs: Sequence[ParagraphText] | None,
    actor: str,
    reason: str | None = None,
    new_quote: str | None = None,
    line: int | None = None,
    new_claim_revision: int | None = None,
    accept_moved: bool = True,
) -> tuple[ManuscriptClaimLink, Claim | None]:
    """Build one validated re-anchored or claim-advanced ManuscriptClaimLink revision."""
    try:
        record = snapshot.latest(Reference(id=link_id).id, ManuscriptClaimLink)
    except ValidationError:
        raise ResearchError("Invalid manuscript link identifier") from None
    if record.state != "active":
        raise ResearchError("Retracted associations cannot be re-pinned")
    if type(expected_revision) is not int or record.revision != expected_revision:
        raise ResearchConflictError("Manuscript link revision changed; review it before re-pinning")
    if record.anchor.source_path != relative:
        raise ResearchError("The association belongs to a different manuscript path")
    claim = (
        _reviewed_claim_revision(snapshot, record, new_claim_revision)
        if new_claim_revision is not None
        else None
    )
    if not accept_moved and new_quote is None:
        if claim is None:
            raise ResearchError("No accepted changes for this association")
        return _advance_link_claim(record, claim, actor, reason), claim

    if paragraphs is None:
        raise ResearchError("Manuscript paragraphs are required to re-pin an anchor")
    target, start, quote_to_pin = _resolve_anchor_quote(
        paragraphs, record.anchor, new_quote, line, source_sha256=source_sha256, line_option="--line",
    )
    updated_anchor = _validated_anchor(record.anchor, relative, source_sha256, target, start, quote_to_pin)
    if _anchor_matches_without_repin(
        record.anchor, updated_anchor, explicit_selection=paragraphs if new_quote is not None else None,
    ):
        if claim is not None:
            return _advance_link_claim(record, claim, actor, reason), claim
        raise ResearchError("The anchor still resolves at its current lines; nothing to re-pin")
    unchanged_identity = updated_anchor.paragraph_sha256 == record.anchor.paragraph_sha256
    quote_changed = quote_to_pin != record.anchor.quote
    change_kind: Literal["correction", "supersession"] = (
        "supersession" if quote_changed else "correction"
    )
    if unchanged_identity and not quote_changed and record.anchor.chapter_title != updated_anchor.chapter_title:
        default_reason = "Confirm the current chapter for the linked quotation"
    else:
        default_reason = _anchor_change_reason(quote_changed, unchanged_identity)
    revision_reason = (
        reason.strip() if isinstance(reason, str) and reason.strip() else default_reason
    )
    revised = record.model_copy(
        update={
            "revision": record.revision + 1,
            "created_by": actor,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            "change": RevisionChange(
                change_kind=change_kind,
                reason=revision_reason,
                previous_revision=record.revision,
            ),
            "anchor": updated_anchor,
            "claim_ref": Reference(id=claim.id, revision=claim.revision)
            if claim
            else record.claim_ref,
        }
    )
    return revised, claim


def reanchor_manuscript_link(
    project: str | Path,
    manuscript: str | Path,
    link_id: str,
    *,
    expected_project_id: str,
    expected_snapshot: str,
    expected_revision: int,
    expected_source_sha256: str,
    actor: str = "local-author",
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
    new_quote: str | None = None,
    line: int | None = None,
    reason: str | None = None,
    new_claim_revision: int | None = None,
) -> dict[str, Any]:
    """Re-pin one uniquely resolvable anchor; the earlier position stays in history.

    An adjusted paragraph was edited outside the quote, so the re-pin refreshes
    its hash and offsets. An unchanged paragraph is located dynamically. An
    explicit ``new_quote`` pins the selected wording and preserves earlier quotes.
    ``new_claim_revision`` explicitly accepts the current claim revision in the
    same association revision as the anchor update.
    """
    repository = Repository(project)
    snapshot = repository.snapshot()
    if expected_project_id != snapshot.project.id:
        raise ResearchConflictError("Research project changed; reopen the intended project")
    if expected_snapshot != snapshot.digest:
        raise ResearchConflictError("Research snapshot changed; reload before saving")
    path, relative = _source_path(repository, manuscript)
    try:
        text, source_sha256 = FileUtils.read_source_snapshot(str(path))
    except (OSError, UnicodeError) as exc:
        raise ResearchError("Manuscript source is missing or unreadable") from exc
    if source_sha256 != expected_source_sha256:
        raise ResearchConflictError(
            "Manuscript source bytes changed; review the current text before saving"
        )
    paragraphs = _paragraphs(text, repository, language, project_config)
    revised, _claim = _prepare_reanchored_link(
        snapshot,
        link_id,
        relative=relative,
        source_sha256=source_sha256,
        expected_revision=expected_revision,
        paragraphs=paragraphs,
        actor=actor,
        reason=reason,
        new_quote=new_quote,
        line=line,
        new_claim_revision=new_claim_revision,
        accept_moved=True,
    )
    # Recheck bytes immediately before publication; this never writes the manuscript.
    if FileUtils.read_source_snapshot(str(path))[1] != source_sha256:
        raise ResearchConflictError("Manuscript source bytes changed before saving")
    accepted = repository.commit([revised], {}, snapshot)
    return {
        "schema_version": "research-manuscript-link-local/1",
        "project_id": snapshot.project.id,
        "snapshot": accepted.digest,
        "archive_schema_version": accepted.manifest.schema_version,
        "link_id": revised.id,
        "claim_id": revised.claim_ref.id,
        "claim_revision": revised.claim_ref.revision,
        "record": revised.model_dump(mode="json"),
    }


def reconcile_manuscript_links(
    project: str | Path,
    manuscript: str | Path,
    candidates: Sequence[Mapping[str, Any]],
    *,
    expected_source_sha256: str,
    actor: str = "local-author",
    language: str | None = None,
    accept_moved: bool = False,
    accept_claim_updates: bool = False,
    accept_all_moved: bool = False,
    reason: str | None = None,
    expected_project_id: str | None = None,
    expected_snapshot: str | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Reconcile multiple manuscript associations in one parsed pass and one commit."""
    repository = Repository(project)
    try:
        snapshot = repository.snapshot()
    except ResearchStorageError as error:
        if isinstance(error.__cause__, OSError):
            raise error.__cause__ from None
        raise
    if expected_project_id is not None and expected_project_id != snapshot.project.id:
        raise ResearchConflictError("Research project changed; reopen the intended project")
    if expected_snapshot is not None and expected_snapshot != snapshot.digest:
        raise ResearchConflictError("Research snapshot changed; reload before saving")
    path, relative = _source_path(repository, manuscript)
    if not candidates:
        return {
            "schema_version": "research-manuscript-reconcile-local/1",
            "project_id": snapshot.project.id,
            "snapshot": snapshot.digest,
            "source_path": relative,
            "dry_run": False,
            "accepted": [],
            "skipped": [],
        }
    try:
        text, source_sha256 = FileUtils.read_source_snapshot(str(path))
    except UnicodeError as exc:
        raise ResearchError("Manuscript source is missing or unreadable") from exc
    paragraphs: Sequence[ParagraphText] | None = None
    revised_records: list[ManuscriptClaimLink] = []
    accepted: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for row in candidates:
        link_id = str(row["link_id"])
        try:
            if source_sha256 != expected_source_sha256:
                raise ResearchConflictError(
                    "Manuscript source bytes changed; review the current text before saving"
                )
            move_this = (
                (accept_moved or accept_all_moved) and row.get("anchor_state") in ("moved", "adjusted")
            )
            claim_revision = (
                row["claim_current_revision"]
                if accept_claim_updates and row.get("claim_changed")
                else None
            )
            new_quote = row.get("new_quote")
            line = row.get("line")
            need_paragraphs = move_this or new_quote is not None
            if need_paragraphs and paragraphs is None:
                paragraphs = _paragraphs(text, repository, language, project_config)
            revised, _claim = _prepare_reanchored_link(
                snapshot,
                link_id,
                relative=relative,
                source_sha256=source_sha256,
                expected_revision=row["revision"],
                paragraphs=paragraphs if need_paragraphs else None,
                actor=actor,
                reason=row.get("reason") if row.get("reason") is not None else reason,
                new_quote=new_quote,
                line=line,
                new_claim_revision=claim_revision,
                accept_moved=move_this,
            )
            revised_records.append(revised)
            accepted.append({"link_id": revised.id, "revision": revised.revision})
        except (ResearchError, ResearchConflictError, ValueError) as error:
            if expected_snapshot is not None and isinstance(error, ResearchConflictError):
                raise
            skipped.append({"link_id": link_id, "reason": str(error)})
    if revised_records:
        if FileUtils.read_source_snapshot(str(path))[1] != source_sha256:
            raise ResearchConflictError("Manuscript source bytes changed before saving")
        try:
            snapshot = repository.commit(list(revised_records), {}, snapshot)
        except ResearchStorageError as error:
            if isinstance(error.__cause__, OSError):
                raise error.__cause__ from None
            raise
    return {
        "schema_version": "research-manuscript-reconcile-local/1",
        "project_id": snapshot.project.id,
        "snapshot": snapshot.digest,
        "source_path": relative,
        "dry_run": False,
        "accepted": accepted,
        "skipped": skipped,
    }


def retract_manuscript_link(
    project: str | Path,
    manuscript: str | Path,
    link_id: str,
    *,
    expected_project_id: str,
    expected_snapshot: str,
    expected_revision: int,
    reason: str = "Withdrawn by user",
    actor: str = "local-author",
) -> dict[str, Any]:
    """Retract one manuscript association; the earlier revision stays in history."""
    reason = reason.strip() if isinstance(reason, str) else "Withdrawn by user"
    if not (1 <= len(reason) <= 500):
        raise ResearchError("Withdrawal reason must be between 1 and 500 characters")
    repository = Repository(project)
    snapshot = repository.snapshot()
    if expected_project_id != snapshot.project.id:
        raise ResearchConflictError("Research project changed; reopen the intended project")
    if expected_snapshot != snapshot.digest:
        raise ResearchConflictError("Research snapshot changed; reload before saving")
    try:
        record = snapshot.latest(Reference(id=link_id).id, ManuscriptClaimLink)
    except ValidationError:
        raise ResearchError("Invalid manuscript link identifier") from None
    if record.state != "active":
        raise ResearchError("Association has already been retracted")
    if type(expected_revision) is not int or record.revision != expected_revision:
        raise ResearchConflictError("Manuscript link revision changed; review it before retracting")
    _path, relative = _source_path(repository, manuscript)
    if record.anchor.source_path != relative:
        raise ResearchError("The association belongs to a different manuscript path")
    revised = record.model_copy(
        update={
            "revision": record.revision + 1,
            "created_by": actor,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            "state": "retracted",
            "change": RevisionChange(
                change_kind="supersession",
                reason=reason,
                previous_revision=record.revision,
            ),
        }
    )
    accepted = repository.commit([revised], {}, snapshot)
    return {
        "schema_version": "research-manuscript-link-local/1",
        "project_id": snapshot.project.id,
        "snapshot": accepted.digest,
        "archive_schema_version": accepted.manifest.schema_version,
        "link_id": record.id,
        "claim_id": record.claim_ref.id,
        "revision": revised.revision,
        "record": revised.model_dump(mode="json"),
    }


def _reviewed_claim_revision(
    snapshot: Snapshot, record: ManuscriptClaimLink, revision: int
) -> Claim:
    """Require the reviewed, current claim revision to advance the saved pin."""
    try:
        Reference(id=record.claim_ref.id, revision=revision)
    except ValidationError:
        raise ResearchError("Invalid claim identifier or revision") from None
    claim = snapshot.latest(record.claim_ref.id, Claim)
    if claim.revision != revision:
        raise ResearchConflictError(
            "Claim revision changed; review its current version before saving"
        )
    if revision <= record.claim_ref.revision:
        raise ResearchError("The association already pins this claim revision")
    if any(
        isinstance(r, Tombstone) and r.target_kind == "claim" and r.target_ref.id == claim.id
        for r in snapshot.records.values()
    ):
        raise ResearchError("Claim has been withdrawn")
    return claim


def reanchor_manuscript_claim_revision(
    project: str | Path,
    manuscript: str | Path,
    link_id: str,
    *,
    expected_project_id: str,
    expected_snapshot: str,
    expected_revision: int,
    expected_source_sha256: str,
    new_claim_revision: int,
    actor: str = "local-author",
    reason: str | None = None,
) -> dict[str, Any]:
    """Re-pin one association to a newer claim revision (anchor unchanged).

    Used when a claim advanced and the manuscript link still points at the
    earlier revision. The quote, paragraph identity and offsets are preserved;
    only the pinned claim revision changes. Returns a new link revision.
    """
    repository = Repository(project)
    snapshot = repository.snapshot()
    if expected_project_id != snapshot.project.id:
        raise ResearchConflictError("Research project changed; reopen the intended project")
    if expected_snapshot != snapshot.digest:
        raise ResearchConflictError("Research snapshot changed; reload before saving")
    try:
        record = snapshot.latest(Reference(id=link_id).id, ManuscriptClaimLink)
    except ValidationError:
        raise ResearchError("Invalid manuscript link identifier") from None
    if record.state != "active":
        raise ResearchError("Retracted associations cannot be re-pinned")
    if type(expected_revision) is not int or record.revision != expected_revision:
        raise ResearchConflictError("Manuscript link revision changed; review it before re-pinning")
    path, relative = _source_path(repository, manuscript)
    if record.anchor.source_path != relative:
        raise ResearchError("The association belongs to a different manuscript path")
    try:
        _text, source_sha256 = FileUtils.read_source_snapshot(str(path))
    except (OSError, UnicodeError) as exc:
        raise ResearchError("Manuscript source is missing or unreadable") from exc
    if source_sha256 != expected_source_sha256:
        raise ResearchConflictError(
            "Manuscript source bytes changed; review the current text before saving"
        )
    claim = _reviewed_claim_revision(snapshot, record, new_claim_revision)
    revised = _advance_link_claim(record, claim, actor, reason)
    if FileUtils.read_source_snapshot(str(path))[1] != source_sha256:
        raise ResearchConflictError("Manuscript source bytes changed before saving")
    accepted = repository.commit([revised], {}, snapshot)
    return {
        "schema_version": "research-manuscript-link-local/1",
        "project_id": snapshot.project.id,
        "snapshot": accepted.digest,
        "archive_schema_version": accepted.manifest.schema_version,
        "link_id": record.id,
        "claim_id": claim.id,
        "claim_revision": claim.revision,
        "revision": revised.revision,
        "record": revised.model_dump(mode="json"),
    }


def link_manuscript_claim(
    project: str | Path,
    manuscript: str | Path,
    claim_id: str,
    *,
    claim_revision: int,
    selection: Mapping[str, Any],
    expected_project_id: str,
    expected_snapshot: str,
    expected_source_sha256: str,
    allow_retention: bool = False,
    note: str | None = None,
    actor: str = "local-author",
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Retain one explicitly reviewed quote, guarded by exact source and archive identity."""
    if allow_retention is not True:
        raise ResearchError(
            "Explicit allow_retention=True is required to retain the selected quote"
        )
    repository = Repository(project)
    snapshot = repository.snapshot()
    if expected_project_id != snapshot.project.id:
        raise ResearchConflictError("Research project changed; reopen the intended project")
    if expected_snapshot != snapshot.digest:
        raise ResearchConflictError("Research snapshot changed; reload before saving")
    try:
        claim = snapshot.latest(Reference(id=claim_id, revision=claim_revision).id, Claim)
    except ValidationError:
        raise ResearchError("Invalid claim identifier or revision") from None
    if claim.revision != claim_revision:
        raise ResearchConflictError(
            "Claim revision changed; review its current version before saving"
        )
    if any(
        isinstance(r, Tombstone) and r.target_kind == "claim" and r.target_ref.id == claim.id
        for r in snapshot.records.values()
    ):
        raise ResearchError("Claim has been withdrawn")
    path, relative = _source_path(repository, manuscript)
    try:
        text, source_sha256 = FileUtils.read_source_snapshot(str(path))
    except (OSError, UnicodeError) as exc:
        raise ResearchError("Manuscript source is missing or unreadable") from exc
    if source_sha256 != expected_source_sha256:
        raise ResearchConflictError(
            "Manuscript source bytes changed; review the current text before saving"
        )
    required = {"start_line", "end_line", "paragraph_sha256", "start", "end", "quote"}
    if not isinstance(selection, Mapping) or set(selection) != required:
        raise ResearchError(
            "Selection requires exact paragraph identity and Unicode codepoint offsets"
        )
    try:
        anchor = ManuscriptAnchor.model_validate(
            {
                **selection,
                "source_path": relative,
                "source_sha256": source_sha256,
                "retention_confirmed": True,
            }
        )
    except ValidationError:
        raise ResearchError("Invalid manuscript selection fields or quote bounds") from None
    matching_paragraphs = [
        p
        for p in _paragraphs(text, repository, language, project_config)
        if paragraph_identity(p)["paragraph_sha256"] == anchor.paragraph_sha256
    ]
    matches = [p for p in matching_paragraphs if (p.start_line, p.end_line) == (anchor.start_line, anchor.end_line)]
    if len(matches) != 1 or matches[0].text[anchor.start : anchor.end] != anchor.quote:
        raise ResearchError(
            "Selection does not match one current displayed manuscript paragraph; "
            "offsets and quotes refer to the displayed text with inline Markdown markers removed"
        )
    # Repeated wording in other files or paragraphs is a distinct occurrence.
    # A changed file digest alone does not make the same selection a new link.
    for existing in snapshot.records.values():
        if (
            isinstance(existing, ManuscriptClaimLink)
            and existing.state == "active"
            and existing.claim_ref.id == claim.id
            and existing.anchor.source_path == relative
            and existing.anchor.paragraph_sha256 == anchor.paragraph_sha256
            and existing.anchor.start == anchor.start
            and existing.anchor.end == anchor.end
            and existing.anchor.quote == anchor.quote
            and (
                (existing.anchor.start_line, existing.anchor.end_line) == (anchor.start_line, anchor.end_line)
                or _exact_anchor_candidates(matching_paragraphs, existing.anchor, source_sha256) == matches
            )
        ):
            raise ManuscriptLinkExistsError(existing.id)
    from .api import envelope

    try:
        record = ManuscriptClaimLink.model_validate(
            {
                **envelope(snapshot.project.id, actor),
                "claim_ref": {"id": claim.id, "revision": claim.revision},
                "anchor": {**anchor.model_dump(), "chapter_title": matches[0].chapter_title},
                "note": note,
            }
        )
    except ValidationError:
        raise ResearchError("Invalid manuscript link note or actor") from None
    # Recheck bytes immediately before publication; this operation never writes the manuscript.
    try:
        _source_path(repository, manuscript)
        if FileUtils.read_source_snapshot(str(path))[1] != source_sha256:
            raise ResearchConflictError("Manuscript source bytes changed before saving")
    except (OSError, UnicodeError) as exc:
        raise ResearchError("Manuscript source became unavailable before saving") from exc
    accepted = repository.commit([record], {}, snapshot)
    return {
        "schema_version": "research-manuscript-link-local/1",
        "project_id": snapshot.project.id,
        "snapshot": accepted.digest,
        "archive_schema_version": accepted.manifest.schema_version,
        "link_id": record.id,
        "claim_id": claim.id,
        "claim_revision": claim.revision,
        "record": record.model_dump(mode="json"),
    }
