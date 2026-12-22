"""Edition-local decisions for sampled literary evidence."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Annotated, Any, Literal, TypedDict

from pydantic import Field

from .analysis_review import _hash
from .config import read_explicit_project_config
from .io import FileUtils
from .manuscript_editing import ManuscriptStore
from .pipeline import paragraph_identity
from .research.models import Digest, StrictModel
from .research.repository import Repository, ResearchConflictError
from .style_profile import ParagraphProfile

LIMIT = 8 * 1024 * 1024
Offset = Annotated[int, Field(ge=0)]
QueueState = Literal["current", "moved", "changed", "ambiguous", "missing"]


class QueueEntry(TypedDict):
    item: dict[str, Any]
    state: QueueState
    hit: list[int] | None
    candidate: int | None


class PassageChoice(StrictModel):
    source: Digest
    scope: Annotated[str, Field(min_length=1, max_length=2048)]
    index: Offset
    start: Offset
    end: Offset
    role: Literal["review", "voice", "perception", "distance"]
    status: Literal["open", "reviewed", "keep"]


class Choice(PassageChoice):
    schema_version: Literal["lixity-trace-choice/2"]
    revision: Digest
    analysis: Digest
    paragraph: Digest
    literal: bool = False


class Discard(StrictModel):
    source: Digest
    revision: Digest
    analysis: Digest
    entry: Offset


class Decision(PassageChoice):
    anchor: Digest
    unique: bool
    location: Digest


SavedScopeMatcher = Callable[[Decision, int], bool]


class Reviews(StrictModel):
    schema_version: Literal["lixity-trace-reviews/1"] = "lixity-trace-reviews/1"
    items: list[Decision] = Field(default_factory=list, max_length=10000)


def review_path(relative: str) -> str:
    return f"trace-reviews/{_hash(relative)}.json"


def read_reviews(repo: Repository, relative: str) -> Reviews:
    try:
        path = repo.safe(repo.root / review_path(relative))
        raw, _ = FileUtils.read_bounded_regular_bytes(str(path), maximum=LIMIT, nofollow=True, verify_stable=True)
    except FileNotFoundError:
        return Reviews()
    return Reviews.model_validate_json(raw)


def _anchors(paragraphs: list[ParagraphProfile]) -> list[tuple[str, str]]:
    counts: Counter[int] = Counter()
    anchors = []
    for p in paragraphs:
        counts[p.chapter_num] += 1
        anchors.append((_hash(p.text), _hash([p.chapter_num, counts[p.chapter_num]])))
    return anchors


def _analysis_digest(store: ManuscriptStore, anchors: list[tuple[str, str]]) -> str:
    return _hash(["lixity-trace-projection/1", store.source.relative_to(store.root).as_posix(),
                  store.language, store.project_config, anchors])


def _resolve_saved(item: Decision, source_digest: str, anchors: list[tuple[str, str]],
                   by_anchor: dict[str, list[int]], by_location: dict[str, int],
                   lengths: list[int]) -> tuple[QueueState, list[int] | None, int | None]:
    matches = by_anchor.get(item.anchor)
    if not matches:
        candidate = by_location.get(item.location)
        return ("missing" if candidate is None else "changed"), None, candidate

    unique = len(matches) == 1
    at_saved_position = item.index < len(anchors) and anchors[item.index] == (item.anchor, item.location)
    if item.source == source_digest and at_saved_position and item.unique == unique:
        index = item.index
    elif item.unique and unique:
        index = matches[0]
    else:
        return "ambiguous", None, None
    if not item.start < item.end <= lengths[index]:
        return "missing", None, None
    return ("current" if at_saved_position else "moved"), [index, item.start, item.end], None


def _review_payload(state: Reviews, source_digest: str, anchors: list[tuple[str, str]],
                    paragraphs: list[ParagraphProfile], *,
                    matches_scope: SavedScopeMatcher | None = None) -> dict[str, Any]:
    serialized = state.model_dump()
    items = serialized["items"]
    by_anchor: dict[str, list[int]] = defaultdict(list)
    by_location: dict[str, int] = {}
    for index, (anchor, location) in enumerate(anchors):
        by_anchor[anchor].append(index)
        by_location[location] = index
    lengths = [len(paragraph.text) for paragraph in paragraphs]
    queue: list[QueueEntry] = []
    for item, payload in zip(state.items, items, strict=True):
        status, hit, candidate = _resolve_saved(item, source_digest, anchors, by_anchor, by_location, lengths)
        if hit is not None and matches_scope is not None and not matches_scope(item, hit[0]):
            status, candidate, hit = "changed", hit[0], None
        queue.append({"item": payload, "state": status, "hit": hit, "candidate": candidate})
    return {"available": True, "items": items, "queue": queue, "revision": _hash(serialized)}


def review_data(store: ManuscriptStore, paragraphs: list[ParagraphProfile], source_digest: str, *,
                matches_scope: SavedScopeMatcher | None = None) -> dict[str, Any]:
    anchors = _anchors(paragraphs)
    identities = [paragraph_identity(p) for p in paragraphs]
    try:
        state = read_reviews(Repository(store.root), store.source.relative_to(store.root).as_posix())
    except (OSError, ValueError):
        saved = {"available": False, "items": [], "queue": [], "revision": None}
    else:
        saved = _review_payload(state, source_digest, anchors, paragraphs, matches_scope=matches_scope)
    return {**saved, "anchors": anchors, "analysis": _analysis_digest(store, anchors),
            "evidence": [(item["paragraph_sha256"], item["start_line"]) for item in identities]}


def _update_reviews(store: ManuscriptStore, request: Choice | Discard, update: Callable[[Reviews], Reviews],
                    *, settings: dict[str, Any], verify_context: Callable[[], None] | None) -> Reviews:
    repo = Repository(store.root)
    relative = repo.safe(store.source).relative_to(store.root).as_posix()

    def check(state: Reviews) -> None:
        if (_hash(state.model_dump()) != request.revision
                or FileUtils.read_source_snapshot(str(repo.safe(store.source)))[1] != request.source
                or read_explicit_project_config(repo.root) != settings):
            raise ResearchConflictError("Reload literary decisions")
        if verify_context is not None:
            verify_context()

    def check_latest() -> None:
        check(read_reviews(repo, relative))

    with repo.locked():
        state = read_reviews(repo, relative)
        check(state)
        updated = update(state)
        if updated is not state:
            raw = updated.model_dump_json().encode()
            if len(raw) > LIMIT:
                raise ValueError("Literary review size limit exceeded")
            FileUtils.atomic_write_bytes_if_changed(str(repo.safe(repo.root / review_path(relative))), raw,
                                                    before_replace=check_latest)
    return updated


def save_verified_choice(store: ManuscriptStore, choice: Choice, paragraphs: list[ParagraphProfile],
                         *, settings: dict[str, Any], verify_context: Callable[[], None] | None = None,
                         matches_scope: SavedScopeMatcher | None = None) -> dict[str, Any]:
    """Persist a choice whose catalogue or saved evidence has already been checked."""
    if choice.index >= len(paragraphs) or not choice.start < choice.end <= len(paragraphs[choice.index].text):
        raise ValueError("Invalid literary passage")
    anchors = _anchors(paragraphs)
    anchor, location = anchors[choice.index]
    if (choice.analysis != _analysis_digest(store, anchors)
            or paragraph_identity(paragraphs[choice.index])["paragraph_sha256"] != choice.paragraph):
        raise ResearchConflictError("Refresh the literary evidence")
    unique = sum(a == anchor for a, _ in anchors) == 1

    def replaced(item: Decision) -> bool:
        if (item.scope, item.start, item.end) != (choice.scope, choice.start, choice.end):
            return False
        return item.anchor == anchor and (item.location == location or (unique and item.unique))

    selected = PassageChoice.model_validate(choice.model_dump(include=set(PassageChoice.model_fields)))
    decision = Decision(anchor=anchor, unique=unique, location=location, **selected.model_dump())

    def update(state: Reviews) -> Reviews:
        items = [item for item in state.items if not replaced(item)]
        if len(items) + 1 == len(state.items) and decision in state.items:
            return state
        return Reviews(items=[*items, decision])

    updated = _update_reviews(store, choice, update, settings=settings, verify_context=verify_context)
    return _review_payload(updated, choice.source, anchors, paragraphs, matches_scope=matches_scope)


def discard_outdated_choice(store: ManuscriptStore, discard: Discard, paragraphs: list[ParagraphProfile],
                            *, settings: dict[str, Any], verify_context: Callable[[], None] | None = None,
                            matches_scope: SavedScopeMatcher | None = None) -> dict[str, Any]:
    """Remove only the unverified entry selected in the displayed review state."""
    anchors = _anchors(paragraphs)
    if discard.analysis != _analysis_digest(store, anchors):
        raise ResearchConflictError("Refresh the literary evidence")

    def update(state: Reviews) -> Reviews:
        index = discard.entry
        if index >= len(state.items):
            raise ValueError("Unknown literary decision")
        selected = Reviews(items=[state.items[index]])
        entry = _review_payload(selected, discard.source, anchors, paragraphs, matches_scope=matches_scope)["queue"][0]
        if entry["hit"] is not None:
            raise ValueError("Only outdated literary decisions can be discarded")
        return Reviews(items=state.items[:index] + state.items[index + 1:])

    updated = _update_reviews(store, discard, update, settings=settings, verify_context=verify_context)
    return _review_payload(updated, discard.source, anchors, paragraphs, matches_scope=matches_scope)
