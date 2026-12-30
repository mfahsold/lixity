"""Project-local author review decisions over exact analysis observations."""

from __future__ import annotations

import hashlib
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field

from .config import read_explicit_project_config, resolve_thresholds
from .io import FileUtils
from .manuscript_editing import ManuscriptStore
from .manuscript_editions import edition_settings
from .models import CorpusConfig
from .pipeline import (
    document_paragraph_texts,
    document_passage_evidence,
    paragraph_identity,
    profile_document,
    resolve_document_config,
)
from .research.models import Digest, StrictModel
from .research.repository import Repository, ResearchConflictError
from .review_identity import review_digest as _hash
from .style_fingerprint import FingerprintThresholds
from .style_profile import ParagraphText, flagged_paragraphs
from .trace_reviews import author_approvals, review_path
from .workspace import resolve_manuscript_target

ReviewStatus = Literal["kept", "changed", "later"]
_MAX_STATE_BYTES = 4 * 1024 * 1024
# Marker semantics are part of the review context, even with unchanged settings.
_LEXICAL_ANCHOR_POLICY = "finite-anchors/1"
_ANALYSIS_POLICY = "tense-review/6"
_DIRECTION_POLICY = "symmetric-dominance-and-priority/1"
_ENGLISH_REVIEW_POLICY = "en-tense-review/clause-lead-2"
_ENGLISH_GRAMMAR_REVIEW_POLICY = "en-tense-review/component-scope-and-clause-lead-3"
_GERMAN_ANCHOR_POLICY = "finite-anchors/paragraph-edges-2"
_GERMAN_LEXICAL_POLICY = "de-tense-cues/conservative-1"
_SPANISH_LEXICAL_POLICY = "es-tense-cues/haber-perfect-1"


class PassageReviewScope(StrictModel):
    layer: Literal["echo", "passive"]
    start_line: Annotated[int, Field(gt=0)]
    paragraph_sha256: Digest


class PassageReviewAnchor(PassageReviewScope):
    end_line: Annotated[int, Field(gt=0)]
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(gt=0)]


class ReviewDecision(StrictModel):
    source_path: Annotated[str, Field(min_length=1, max_length=4096)]
    observation_id: Digest
    source_sha256: Digest
    analysis_sha256: Digest
    status: ReviewStatus
    updated_at: str
    anchor: PassageReviewAnchor | None = None


    def context(self, source_sha256: str, analysis_sha256: str) -> dict[str, str | bool]:
        """Describe the stored decision relative to the requested analysis."""
        return {
            "source_sha256": self.source_sha256,
            "analysis_sha256": self.analysis_sha256,
            "updated_at": self.updated_at,
            "source_changed": self.source_sha256 != source_sha256,
            "analysis_changed": self.analysis_sha256 != analysis_sha256,
        }


class ReviewState(StrictModel):
    schema_version: Literal["lixity-analysis-review-state/1"] = "lixity-analysis-review-state/1"
    decisions: Annotated[list[ReviewDecision], Field(max_length=10000)] = Field(default_factory=list)


def _read(repository: Repository) -> tuple[ReviewState, str]:
    path = repository.safe(repository.root / ".lixity" / "analysis-review.json")
    try:
        raw = repository.read(path, maximum=_MAX_STATE_BYTES)
    except FileNotFoundError:
        return ReviewState(), hashlib.sha256(b"").hexdigest()
    state = ReviewState.model_validate_json(raw)
    keys = [(item.source_path, item.observation_id) for item in state.decisions]
    if len(keys) != len(set(keys)):
        raise ValueError("Analysis review state repeats an observation identity")
    return state, hashlib.sha256(raw).hexdigest()


def _echo_approvals(repository: Repository, relative: str, text: str, config: CorpusConfig,
                    source_hash: str, passage: ParagraphText, observations: list[dict[str, Any]]) -> None:
    """Annotate mapped occurrences without transferring retained prose or changing review status."""
    try:
        if not repository.safe(repository.root / review_path(relative)).exists():
            return
        paragraphs = document_paragraph_texts(text, config)
        index = paragraphs.index(passage)
        store = ManuscriptStore(repository.root, repository.root / relative, language=config.language)
        decisions = author_approvals(store, paragraphs, source_hash)
    except (OSError, ValueError):
        for observation in observations:
            observation["author_decisions"] = None
        return
    kept, dismissed = [], set()
    for row in decisions:
        hit = row["hit"]
        if not hit or hit[0] != index or row["state"] not in ("current", "moved"):
            continue
        kind = row["item"]["approval"]["kind"]
        if kind == "repetition":
            kept.append((hit[1], hit[2]))
        elif kind == "dismissed":
            dismissed.add((hit[1], hit[2]))
    # Echo spans are ordered by start. A containing selection can cover several words.
    kept.sort(reverse=True)
    end = 0
    for observation in observations:
        while kept and kept[-1][0] <= observation["start"]:
            end = max(end, kept.pop()[1])
        kinds = ["repetition"] if end >= observation["end"] else []
        if (observation["start"], observation["end"]) in dismissed:
            kinds.append("dismissed")
        if kinds:
            observation["author_decisions"] = kinds


def _passage_observations(repository: Repository, relative: str, text: str, config: CorpusConfig,
                          source_hash: str, scope: PassageReviewScope) -> list[dict[str, Any]]:
    observations: list[dict[str, Any]] = []
    matches = [(paragraph, envelope) for paragraph, envelope in document_passage_evidence(text, config, scope.start_line)
               if envelope["paragraph_sha256"] == scope.paragraph_sha256]
    if len(matches) != 1:
        raise ResearchConflictError("Passage differs from the displayed analysis")
    passage, envelope = matches[0]
    identity = paragraph_identity(passage)
    for span in envelope["layers"][scope.layer]["spans"]:
        anchor = {"layer": scope.layer, **identity, "start": span["start"], "end": span["end"]}
        observations.append({"id": _hash({"source_path": relative, **anchor}), **anchor,
                             "chapter": passage.chapter_num, "chapter_title": passage.chapter_title})
    if scope.layer == "echo" and observations:
        _echo_approvals(repository, relative, text, config, source_hash, passage, observations)
    return observations


def _review_fingerprints(config: CorpusConfig, thresholds: FingerprintThresholds) -> tuple[str, str]:
    """Keep passage review stable when only tense direction or priority changes."""
    linguistic_identity = None
    if config.tense_model is not None:
        from .grammatical_tense import model_identity

        linguistic_identity = model_identity(config.tense_model)
    analysis_context = {"policy": _ANALYSIS_POLICY, "config": config.measurement_settings(),
                        "thresholds": asdict(thresholds), "linguistics": linguistic_identity}
    if (config.language == "de" and config.tense_model is None and _GERMAN_LEXICAL_POLICY is not None
            and (config.praesens_regex is None or config.praeteritum_regex is None)):
        analysis_context["lexical_policy"] = _GERMAN_LEXICAL_POLICY
    if (config.language == "es" and config.tense_model is None and _SPANISH_LEXICAL_POLICY is not None
            and config.praesens_regex is None and config.praeteritum_regex is None):
        analysis_context["lexical_policy"] = _SPANISH_LEXICAL_POLICY
    passage_hash = _hash({**analysis_context, "passage_policy": "paragraph-evidence/1"})
    # Direction and priority apply only to tense reviews. Keep deferred
    # echo and passive observations on their existing fingerprint.
    if _DIRECTION_POLICY is not None:
        analysis_context["direction_policy"] = _DIRECTION_POLICY
    if config.language == "en" and _ENGLISH_REVIEW_POLICY is not None and (
        config.praesens_regex is None or config.praeteritum_regex is None
    ):
        analysis_context["english_review_policy"] = (
            _ENGLISH_GRAMMAR_REVIEW_POLICY if config.tense_model else _ENGLISH_REVIEW_POLICY
        )
    if (config.language in {"de", "en", "es", "fr", "it", "nl", "pt"} and _LEXICAL_ANCHOR_POLICY is not None
            and config.tense_model is None and config.praesens_regex is None and config.praeteritum_regex is None):
        analysis_context["anchor_policy"] = _GERMAN_ANCHOR_POLICY if config.language == "de" else _LEXICAL_ANCHOR_POLICY
    return passage_hash, _hash(analysis_context)


def review_analysis(project: str | Path, *, manuscript: str | Path | None = None,
                    language: str | None = None, thresholds: FingerprintThresholds | None = None,
                    tense_model: str | None = None, tense_scope: str | None = None,
                    scope: PassageReviewScope | None = None) -> dict[str, Any]:
    """Read current observations and classify prior decisions without writing."""
    workspace = resolve_manuscript_target(str(manuscript) if manuscript is not None else None, project=project)
    root = Path(workspace.root).resolve()
    source = Path(workspace.manuscript).resolve()
    relative = source.relative_to(root).as_posix()
    repository = Repository(root)
    project_settings = read_explicit_project_config(root)
    settings = edition_settings(source, project_settings, root=root)
    text, source_hash = FileUtils.read_source_snapshot(str(source))
    overrides = {key: value for key, value in (("tense_model", tense_model), ("tense_scope", tense_scope))
                 if value is not None}
    config, resolved = resolve_document_config(text, language or settings.get("language", "en"),
                                              project_config=settings, **overrides)
    effective = thresholds or resolve_thresholds(project_config=settings)
    passage_hash, tense_hash = _review_fingerprints(config, effective)
    analysis_hash = passage_hash if scope else tense_hash
    state, state_hash = _read(repository)
    saved = {
        item.observation_id: item for item in state.decisions
        if item.source_path == relative and (
            item.anchor is None if scope is None else item.anchor is not None and
            item.anchor.layer == scope.layer and item.anchor.start_line == scope.start_line
        )
    }
    observations: list[dict[str, Any]] = []
    if scope is None:
        paragraphs, _chapters = profile_document(text, config, effective)
        for paragraph in flagged_paragraphs(paragraphs, min_severity=effective.flag_min_severity):
            identity = paragraph_identity(paragraph)
            observations.append({"id": _hash({"source_path": relative, **identity}), **identity,
                "chapter": paragraph.chapter_num, "chapter_title": paragraph.chapter_title,
                "severity": paragraph.severity, "present_hits": paragraph.present_hits,
                "past_hits": paragraph.past_hits, "switch": paragraph.switch, "mixed": paragraph.mixed})
    else:
        observations = _passage_observations(repository, relative, text, config, source_hash, scope)
    for observation in observations:
        previous = saved.get(observation["id"])
        context = previous.context(source_hash, analysis_hash) if previous else None
        stale = context is not None and (context["source_changed"] or context["analysis_changed"])
        observation.update(status="stale" if stale else previous.status if previous else "unreviewed",
                           previous_status=previous.status if previous else None, previous_decision=context)
    current_ids = {row["id"] for row in observations}
    unmatched = [{"id": key, "status": decision.status, **decision.context(source_hash, analysis_hash)}
                 for key, decision in reversed(saved.items()) if key not in current_ids]
    deferred = {
        "deferred_passages": [
            {"id": item.observation_id, **item.anchor.model_dump(), **item.context(source_hash, passage_hash)}
            for item in reversed(state.decisions)
            if item.source_path == relative and item.anchor is not None and item.status == "later"
        ],
    } if scope is None else {}
    return {"schema_version": "lixity-passage-review/1" if scope else "lixity-analysis-review/1", **deferred,
            "source_path": relative,
            "source_sha256": source_hash, "analysis_sha256": analysis_hash, "review_sha256": state_hash,
            "project_settings_sha256": _hash(project_settings),
            "language": resolved.key, "observations": observations,
            "unmatched_decisions": len(unmatched), "unmatched": unmatched,
            "completed": sum(row["status"] in ("kept", "changed") for row in observations),
            "total": len(observations)}


def _chapter_slot(old: list[ParagraphText], new: list[ParagraphText], current: ParagraphText) -> str | None:
    """Return one old slot bounded by the same neighbours or chapter edges."""
    index = new.index(current)
    start, end = 0, len(old)
    for offset in (-1, 1):
        if not 0 <= index + offset < len(new):
            continue
        neighbour = new[index + offset].text
        matches = [i for i, p in enumerate(old) if p.text == neighbour]
        if len(matches) != 1 or sum(p.text == neighbour for p in new) != 1:
            return None
        if offset == -1:
            start = matches[0] + 1
        else:
            end = matches[0]
    return old[start].text if end == start + 1 else None


def _earlier_paragraph(
    before: list[ParagraphText], after: list[ParagraphText], current: ParagraphText,
) -> tuple[str, str] | None:
    """Prefer unique unchanged text. Otherwise show only a single slot between stable neighbours."""
    earlier = [p for p in before if p.text == current.text]
    if sum(p.text == current.text for p in after) != 1:
        return None
    if earlier:
        return ("exact", earlier[0].text) if len(earlier) == 1 else None
    old, new = ([p for p in paragraphs if p.chapter_title == current.chapter_title]
                for paragraphs in (before, after))
    if any(len({p.chapter_num for p in group}) != 1 for group in (old, new)):
        return None
    candidate = _chapter_slot(old, new, current)
    if candidate is None or any(p.text == candidate for p in after) or sum(p.text == candidate for p in before) != 1:
        return None
    return "position", candidate


def passage_history(store: ManuscriptStore, *, source_sha256: str, start_line: int,
                    paragraph_sha256: str, base: str | None = None) -> dict[str, Any]:
    """Compare one displayed paragraph with a retained version using today's reading rules."""
    positions = [row for row in reversed(store.review_positions()) if row["revision"] != source_sha256]
    if base and not any(row["revision"] == base for row in positions):
        raise ResearchConflictError("Refresh the selected revision")
    selected = base or (positions[0]["revision"] if positions else None)
    revision, text, prior = store.read_review_texts(selected or source_sha256)
    if revision != source_sha256:
        raise ResearchConflictError("Manuscript changed")
    config, _ = resolve_document_config(text, store.language, project_config=store.project_config)
    paragraphs = document_paragraph_texts(text, config)
    current = next((p for p in paragraphs if p.start_line == start_line
                    and paragraph_identity(p)["paragraph_sha256"] == paragraph_sha256), None)
    if current is None:
        raise ResearchConflictError("Selected paragraph changed")
    result = {"schema_version": "lixity-passage-history/1", "current_revision": revision,
              "reviewed_revision": selected, "revisions": positions, "current_text": current.text}
    if not selected or prior is None:
        return {**result, "state": "revision-unavailable"}
    match = _earlier_paragraph(document_paragraph_texts(prior, config), paragraphs, current)
    if match is None:
        return {**result, "state": "anchor-unavailable"}
    return {**result, "state": "ready", "match": match[0], "reviewed_text": match[1]}


def historical_review(store: ManuscriptStore, observation_id: str, *,
                      expected_source_sha256: str, expected_review_sha256: str) -> dict[str, Any]:
    """Read an exact retained review source and verify its original observation identity."""
    state, digest = _read(Repository(store.root))
    if digest != expected_review_sha256:
        raise ResearchConflictError("Review decisions changed")
    relative = store.source.relative_to(store.root).as_posix()
    decision = next((item for item in state.decisions
                     if item.source_path == relative and item.observation_id == observation_id), None)
    if decision is None:
        raise ValueError("No saved decision for the selected manuscript observation")
    revision, current_text, text = store.read_review_texts(decision.source_sha256)
    if revision != expected_source_sha256:
        raise ResearchConflictError("Manuscript changed")
    if text is None:
        return {"state": "revision-unavailable"}
    config, _language = resolve_document_config(text, store.language, project_config=store.project_config)
    for paragraph in document_paragraph_texts(text, config):
        identity = paragraph_identity(paragraph)
        if decision.anchor:
            anchor = decision.anchor
            if (anchor.start >= anchor.end or anchor.end > len(paragraph.text)):
                continue
            identity = {**identity, "layer": anchor.layer, "start": anchor.start, "end": anchor.end}
        if _hash({"source_path": relative, **identity}) != observation_id:
            continue
        return {"state": "ready", "reviewed_revision": decision.source_sha256,
                "current_revision": revision, "reviewed_text": text,
                "current_text": current_text, "anchor": identity}
    return {"state": "anchor-unavailable"}


def record_analysis_review(project: str | Path, observation_id: str, status: ReviewStatus, *,
                           expected_source_sha256: str, expected_analysis_sha256: str,
                           expected_review_sha256: str, manuscript: str | Path | None = None,
                           language: str | None = None,
                           thresholds: FingerprintThresholds | None = None,
                           tense_model: str | None = None, tense_scope: str | None = None,
                           scope: PassageReviewScope | None = None) -> dict[str, Any]:
    """Save an author assertion, not a verified manuscript edit, under explicit guards."""
    repository = Repository(project)
    with repository.locked():
        current = review_analysis(project, manuscript=manuscript, language=language, thresholds=thresholds,
                                  tense_model=tense_model, tense_scope=tense_scope, scope=scope)
        for name, expected in (("source_sha256", expected_source_sha256), ("analysis_sha256", expected_analysis_sha256),
                               ("review_sha256", expected_review_sha256)):
            if current[name] != expected:
                raise ResearchConflictError("Manuscript, analysis settings or review decisions changed; reload before saving")
        item = next((row for row in current["observations"] if row["id"] == observation_id), None)
        if item is None:
            raise ValueError("Review requires an observation from the current analysis")
        anchor = PassageReviewAnchor.model_validate({
            key: item[key] for key in PassageReviewAnchor.model_fields
        }) if scope is not None else None
        previous, _digest = _read(repository)
        decision = ReviewDecision(source_path=current["source_path"], observation_id=observation_id,
            source_sha256=current["source_sha256"], analysis_sha256=current["analysis_sha256"],
            status=status, updated_at=datetime.now(timezone.utc).isoformat(), anchor=anchor)
        state = ReviewState(decisions=[item for item in previous.decisions
            if (item.source_path, item.observation_id) != (decision.source_path, observation_id)] + [decision])
        raw = state.model_dump_json(exclude_none=True).encode("utf-8")
        if len(raw) > _MAX_STATE_BYTES:
            raise ValueError("Analysis review state exceeds the 4 MiB limit")
        target = repository.safe(repository.root / ".lixity" / "analysis-review.json")
        source = repository.safe(repository.root / current["source_path"])
        def check() -> None:
            if (FileUtils.read_source_snapshot(str(source))[1] != expected_source_sha256
                    or _hash(read_explicit_project_config(repository.root)) != current["project_settings_sha256"]
                    or _read(repository)[1] != expected_review_sha256):
                raise ResearchConflictError("Manuscript, analysis or review decisions changed before publication")

        FileUtils.atomic_write_bytes_if_changed(str(target), raw, before_replace=check)
    observations = [{
        **item, "status": status, "previous_status": status,
        "previous_decision": decision.context(current["source_sha256"], current["analysis_sha256"]),
    } if item["id"] == observation_id else item for item in current["observations"]]
    return {**current, "review_sha256": hashlib.sha256(raw).hexdigest(), "observations": observations,
            "completed": sum(item["status"] in ("kept", "changed") for item in observations)}
