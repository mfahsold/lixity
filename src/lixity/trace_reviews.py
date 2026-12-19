"""Edition-local decisions for sampled literary evidence."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import Annotated, Any, Literal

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


class Decision(PassageChoice):
    anchor: Digest
    unique: bool
    location: Digest


class Reviews(StrictModel):
    schema_version: Literal["lixity-trace-reviews/1"] = "lixity-trace-reviews/1"
    items: list[Decision] = Field(default_factory=list, max_length=10000)


def review_path(relative: str) -> str:
    return f"trace-reviews/{_hash(relative)}.json"


def read_reviews(repo: Repository, relative: str) -> Reviews:
    try:
        raw = repo.read(repo.safe(repo.root / review_path(relative)), maximum=LIMIT)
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


def review_data(store: ManuscriptStore, paragraphs: list[ParagraphProfile]) -> dict[str, Any]:
    state = read_reviews(Repository(store.root), store.source.relative_to(store.root).as_posix())
    anchors = _anchors(paragraphs)
    identities = [paragraph_identity(p) for p in paragraphs]
    return {"anchors": anchors, "analysis": _analysis_digest(store, anchors),
            "evidence": [(item["paragraph_sha256"], item["start_line"]) for item in identities],
            "items": state.model_dump()["items"], "revision": _hash(state.model_dump())}


def save_verified_choice(store: ManuscriptStore, choice: Choice, paragraphs: list[ParagraphProfile],
                         *, settings: dict[str, Any], verify_context: Callable[[], None] | None = None) -> dict[str, Any]:
    """Persist a choice whose catalogue membership has already been checked."""
    repo = Repository(store.root)
    relative = repo.safe(store.source).relative_to(store.root).as_posix()
    if choice.index >= len(paragraphs) or not choice.start < choice.end <= len(paragraphs[choice.index].text):
        raise ValueError("Invalid literary passage")
    anchors = _anchors(paragraphs)
    anchor, location = anchors[choice.index]
    if (choice.analysis != _analysis_digest(store, anchors)
            or paragraph_identity(paragraphs[choice.index])["paragraph_sha256"] != choice.paragraph):
        raise ResearchConflictError("Refresh the literary evidence")
    unique = sum(a == anchor for a, _ in anchors) == 1
    state = read_reviews(repo, relative)

    def check() -> None:
        if (_hash(read_reviews(repo, relative).model_dump()) != choice.revision
                or FileUtils.read_source_snapshot(str(repo.safe(store.source)))[1] != choice.source
                or read_explicit_project_config(repo.root) != settings):
            raise ResearchConflictError("Reload literary decisions")
        if verify_context is not None:
            verify_context()

    def replaced(item: Decision) -> bool:
        if (item.scope, item.start, item.end) != (choice.scope, choice.start, choice.end):
            return False
        return item.anchor == anchor and (item.location == location or (unique and item.unique))

    items = [item for item in state.items if not replaced(item)]
    decision = PassageChoice.model_validate(choice.model_dump(include=set(PassageChoice.model_fields)))
    items.append(Decision(anchor=anchor, unique=unique, location=location, **decision.model_dump()))
    updated = Reviews(items=items)
    raw = updated.model_dump_json().encode()
    if len(raw) > LIMIT:
        raise ValueError("Literary review size limit exceeded")
    with repo.locked():
        check()
        FileUtils.atomic_write_bytes_if_changed(str(repo.safe(repo.root / review_path(relative))), raw, before_replace=check)
    return {"items": updated.model_dump()["items"], "revision": _hash(updated.model_dump())}
