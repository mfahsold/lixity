"""Saved literary evidence resolves against the current edition without sampling."""

import os
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from lixity import _json
from lixity.analysis_review import PassageReviewScope, review_analysis
from lixity.io import FileUtils
from lixity.literary_traces import discard_trace_choice, literary_traces, record_trace_choice
from lixity.manuscript_editing import ManuscriptStore
from lixity.pipeline import profile_document, resolve_document_config
from lixity.research.repository import ResearchConflictError
from lixity.review_identity import review_digest as _hash
from lixity.style_fingerprint import FingerprintThresholds
from lixity.style_profile import ParagraphProfile
from lixity.trace_reviews import (
    ApprovalChoice,
    Choice,
    Discard,
    review_data,
    review_path,
    save_verified_choice,
)

_PASSAGE = "🌊 Signal am Hafen."
_SCOPE = '["motifs",null,null,"Signal",false]'


def _projection(store: ManuscriptStore, text: str) -> tuple[str, list[ParagraphProfile]]:
    data = text.encode("utf-8")
    store.source.write_bytes(data)
    config, _ = resolve_document_config(text, store.language, project_config=store.project_config)
    paragraphs, _ = profile_document(text, config, FingerprintThresholds())
    return sha256(data).hexdigest(), paragraphs


def _store(tmp_path: Path, text: str) -> ManuscriptStore:
    source = tmp_path / "book.md"
    source.write_text(text, encoding="utf-8")
    return ManuscriptStore(tmp_path, source, language="de")


def _choice(data: dict[str, Any], digest: str, index: int = 0) -> Choice:
    return Choice(schema_version="lixity-trace-choice/2", source=digest,
                  analysis=data["analysis"], paragraph=data["evidence"][index][0],
                  revision=data["revision"], scope=_SCOPE, index=index,
                  start=2, end=8, role="review", status="keep", literal=True)


def test_saved_passage_remains_findable_after_moving(tmp_path: Path) -> None:
    text = f"## Hafen\n\n{_PASSAGE}\n"
    store = _store(tmp_path, text)
    digest, paragraphs = _projection(store, text)
    choice = _choice(review_data(store, paragraphs, digest), digest)
    result = save_verified_choice(store, choice, paragraphs, settings={})
    assert result["queue"] == [{"item": result["items"][0], "state": "current",
                                 "hit": [0, 2, 8], "candidate": None}]
    assert paragraphs[0].text[2:8] == "Signal"

    changed = f"## Hafen\n\nNeue Zeile mit anderen Wörtern.\n\n## Ausfahrt\n\n{_PASSAGE}\n"
    digest, paragraphs = _projection(store, changed)
    report = review_data(store, paragraphs, digest)
    assert report["queue"] == [{"item": result["items"][0], "state": "moved",
                                 "hit": [1, 2, 8], "candidate": None}]
    assert report["revision"] == result["revision"]
    discard = Discard(source=digest, analysis=report["analysis"], revision=report["revision"], entry=0)
    with pytest.raises(ValueError, match="Only outdated literary decisions"):
        discard_trace_choice(store, digest, discard)


def test_echo_review_shows_verified_author_choices_without_changing_counts(tmp_path: Path) -> None:
    prose = "🌊 Signal am Hafen. Signal am Kai. Signal im Nebel."
    text = f"## Hafen\n\n{prose}\n"
    store = _store(tmp_path, text)
    digest, paragraphs = _projection(store, text)
    positions = [prose.index("Signal"), prose.index("Signal am Kai"), prose.rindex("Signal")]

    def echoes(current: str, index: int = 0) -> list[dict[str, Any]]:
        _, projection = _projection(store, current)
        paragraph = projection[index]
        scope = PassageReviewScope(layer="echo", start_line=paragraph.start_line,
                                   paragraph_sha256=sha256(paragraph.text.encode()).hexdigest())
        report = review_analysis(tmp_path, manuscript="book.md", language="de", scope=scope)
        assert report["completed"] == 0 and "Private reason" not in str(report)
        return [item for item in report["observations"] if item["start"] in positions]

    before = echoes(text)
    assert len(before) == 3
    for kind, a, b in (("repetition", 0, positions[2]), ("dismissed", positions[1], positions[1] + 6)):
        reviews = review_data(store, paragraphs, digest)
        choice = ApprovalChoice(schema_version="lixity-author-approval/1", source=digest,
                                analysis=reviews["analysis"], paragraph=reviews["evidence"][0][0],
                                revision=reviews["revision"], index=0, start=a, end=b, kind=kind,
                                reason="Private reason", retain=True)
        record_trace_choice(store, digest, choice)
    for current, index in ((text, 0), (text.replace(prose, "Neue Zeile.\n\n" + prose), 1)):
        after = echoes(current, index)
        assert [item.get("author_decisions", []) for item in after] == [
            ["repetition"], ["repetition", "dismissed"], [],
        ]
        assert all(item["status"] == "unreviewed" for item in after)
    for changed in (text.replace("Nebel", "Sturm"), text + f"\n{prose}\n"):
        assert all("author_decisions" not in row for row in echoes(changed))
    (store.root / review_path("book.md")).write_text("broken")
    assert all(item["author_decisions"] is None for item in echoes(text))


def test_author_approvals_share_the_existing_queue_and_guard_wording_and_context(tmp_path: Path) -> None:
    text = f"## Dienstag\n\n{_PASSAGE}\n"
    store = _store(tmp_path, text)
    digest, paragraphs = _projection(store, text)
    original = review_data(store, paragraphs, digest)
    earlier = record_trace_choice(store, digest, _choice(original, digest))
    path = store.root / review_path("book.md")
    saved = path.read_bytes()
    assert b"lixity-trace-reviews/1" in saved
    choice = ApprovalChoice(schema_version="lixity-author-approval/1", source=digest,
                            analysis=original["analysis"], paragraph=original["evidence"][0][0],
                            revision=earlier["revision"], index=0, start=2, end=8,
                            kind="wording", reason="The sound comes first.", retain=True)
    with pytest.raises(ValueError, match="consent"):
        record_trace_choice(store, digest, choice.model_copy(update={"retain": False}))
    with pytest.raises(ResearchConflictError):
        record_trace_choice(store, digest, choice.model_copy(update={"paragraph": "0"*64}))
    assert path.read_bytes() == saved
    result = record_trace_choice(store, digest, choice)
    assert b"lixity-trace-reviews/2" in path.read_bytes()
    assert result["items"][0] == earlier["items"][0]
    assert result["items"][1]["approval"] == {
        "kind": "wording", "quote": "Signal", "chapter": "Dienstag", "reason": "The sound comes first.",
    }
    with pytest.raises(ResearchConflictError):
        record_trace_choice(store, digest, choice)
    chronological = choice.model_copy(update={"kind": "chronology", "revision": result["revision"]})
    record_trace_choice(store, digest, chronological)
    before = path.read_bytes()
    daily = text.replace("Dienstag", "Mittwoch")
    fresh, paragraphs = _projection(store, daily)
    items = review_data(store, paragraphs, fresh)["queue"]
    assert items[1]["state"] == "current"
    assert items[2]["state"] == "context" and items[2]["hit"] == [0, 2, 8]
    fresh, paragraphs = _projection(store, daily.replace("Signal", "Ruf"))
    changed = review_data(store, paragraphs, fresh)
    assert changed["queue"][1]["state"] == "changed"
    assert changed["queue"][1]["item"]["approval"]["quote"] == "Signal"
    assert path.read_bytes() == before
    fresh, paragraphs = _projection(store, text)
    current = review_data(store, paragraphs, fresh)
    discard = Discard(source=fresh, revision=current["revision"], analysis=current["analysis"], entry=1)
    with pytest.raises(ValueError):
        discard_trace_choice(store, fresh, discard)
    removed = discard_trace_choice(store, fresh, discard.model_copy(update={"withdraw_approval": True}))
    assert len(removed["queue"]) == 2 and removed["items"][1]["approval"]["kind"] == "chronology"
    assert store.source.read_text(encoding="utf-8") == text


def test_inconsistent_retained_quote_cannot_trigger_a_partial_update(tmp_path: Path) -> None:
    store = _store(tmp_path, _PASSAGE)
    digest, paragraphs = _projection(store, _PASSAGE)
    current = review_data(store, paragraphs, digest)
    approval = ApprovalChoice(schema_version="lixity-author-approval/1", source=digest,
                              analysis=current["analysis"], paragraph=current["evidence"][0][0],
                              revision=current["revision"], index=0, start=2, end=8,
                              kind="wording", reason="", retain=True)
    record_trace_choice(store, digest, approval)
    path = store.root / review_path("book.md")
    damaged = path.read_bytes().replace(b'"Signal"', b'"Beacon"')
    path.write_bytes(damaged)
    assert not literary_traces(store, digest)["reviews"]["available"]
    competing = approval.model_copy(update={"kind": "meaning", "revision": _hash(_json.loads(damaged))})
    with pytest.raises(ValueError, match="Saved wording"):
        record_trace_choice(store, digest, competing)
    assert path.read_bytes() == damaged


def _sampled_choice(report: dict[str, Any], hit: list[int] | tuple[int, int, int]) -> Choice:
    reviews = report["reviews"]
    index, start, end = hit
    return Choice(schema_version="lixity-trace-choice/2", source=report["source_sha256"],
                  analysis=reviews["analysis"], paragraph=reviews["evidence"][index][0],
                  revision=reviews["revision"], scope='["motifs",null,null,"signal",false]',
                  index=index, start=start, end=end, role="review", status="keep")


def _motif_hits(report: dict[str, Any]) -> list[tuple[int, int, int]]:
    return next(group["hits"] for group in report["motifs"] if group["name"] == "signal")


def test_review_queue_changes_verified_passage_outside_sample_after_reopen(tmp_path: Path) -> None:
    text = f"## Hafen\n\n{_PASSAGE}\n\n## Rückkehr\n\nEin Signal am Deich.\n"
    store = _store(tmp_path, text)
    digest = sha256(text.encode()).hexdigest()
    initial = literary_traces(store, digest)
    first, last = _motif_hits(initial)
    choice = _sampled_choice(initial, first)
    saved = record_trace_choice(store, digest, choice)
    second = _sampled_choice(initial, last).model_copy(update={"revision": saved["revision"]})
    both = record_trace_choice(store, digest, second)
    target = tmp_path / review_path("book.md")
    before = target.read_bytes()

    # Keep the existing order and storage revision on an exact repeat.
    retry = choice.model_copy(update={"revision": both["revision"]})
    assert record_trace_choice(store, digest, retry) == both
    assert target.read_bytes() == before

    filler = "Ein Signal bleibt.\n\n"
    edited = text.replace(_PASSAGE, filler * 24 + _PASSAGE)
    reopened = _store(tmp_path, edited)
    current_digest = sha256(edited.encode()).hexdigest()
    current = literary_traces(reopened, current_digest)
    entry = current["reviews"]["queue"][0]
    assert entry["state"] == "moved"
    assert tuple(entry["hit"]) not in _motif_hits(current)
    changed = _sampled_choice(current, entry["hit"]).model_copy(update={"status": "reviewed"})
    updated = record_trace_choice(reopened, current_digest, changed)
    assert len(updated["queue"]) == 2
    assert updated["queue"][-1]["state"] == "current"
    assert updated["queue"][-1]["item"]["status"] == "reviewed"
    restarted = _store(tmp_path, edited)
    assert literary_traces(restarted, current_digest)["reviews"]["queue"] == updated["queue"]
    with pytest.raises(ResearchConflictError, match="Reload literary decisions"):
        record_trace_choice(restarted, current_digest, changed)

    # Other unsampled occurrences and a different slice have no saved evidence.
    with pytest.raises(ValueError, match="Unlisted literary passage"):
        unsaved = _sampled_choice(current, (1, 4, 10)).model_copy(update={"revision": updated["revision"]})
        record_trace_choice(restarted, current_digest, unsaved)
    with pytest.raises(ValueError, match="Unlisted literary passage"):
        wrong_range = changed.model_copy(update={"end": changed.end + 1, "revision": updated["revision"]})
        record_trace_choice(restarted, current_digest, wrong_range)

    for modified, expected_state in (
        (edited.replace(_PASSAGE, "🌊 Signal hinter dem Hafen."), "changed"),
        (edited.replace(filler, _PASSAGE + "\n\n", 1), "ambiguous"),
    ):
        modified_store = _store(tmp_path, modified)
        modified_digest = sha256(modified.encode()).hexdigest()
        report = literary_traces(modified_store, modified_digest)
        assert report["reviews"]["queue"][-1]["state"] == expected_state
        assert report["reviews"]["queue"][-1]["hit"] is None
        with pytest.raises(ValueError, match="Unlisted literary passage"):
            record_trace_choice(modified_store, modified_digest, _sampled_choice(report, entry["hit"]))


@pytest.mark.parametrize(("updated", "state", "candidate"), [
    ("## Hafen\n\n🌊 Sturm am Hafen.\n", "changed", 0),
    ("## Hafen\n", "missing", None),
    (f"## Hafen\n\n{_PASSAGE}\n\n{_PASSAGE}\n", "ambiguous", None),
])
def test_unverified_passages_have_no_jump(tmp_path: Path, updated: str, state: str,
                                          candidate: int | None) -> None:
    text = f"## Hafen\n\n{_PASSAGE}\n"
    store = _store(tmp_path, text)
    digest, paragraphs = _projection(store, text)
    choice = _choice(review_data(store, paragraphs, digest), digest)
    result = save_verified_choice(store, choice, paragraphs, settings={})
    digest, paragraphs = _projection(store, updated)
    report = review_data(store, paragraphs, digest)
    assert report["queue"] == [{"item": result["items"][0], "state": state,
                                 "hit": None, "candidate": candidate}]
    discard = Discard(source=digest, analysis=report["analysis"], revision=report["revision"], entry=0)
    removed = discard_trace_choice(store, digest, discard)
    assert removed["queue"] == []
    assert review_data(store, paragraphs, digest)["queue"] == []


@pytest.mark.parametrize("index", [0, 1])
def test_duplicate_requires_verified_position_or_bidirectional_uniqueness(tmp_path: Path, index: int) -> None:
    text = f"## Hafen\n\n{_PASSAGE}\n\n## Rückkehr\n\n{_PASSAGE}\n"
    store = _store(tmp_path, text)
    digest, paragraphs = _projection(store, text)
    choice = _choice(review_data(store, paragraphs, digest), digest, index=index)
    result = save_verified_choice(store, choice, paragraphs, settings={})
    assert result["queue"][0]["state"] == "current"
    assert result["queue"][0]["hit"] == [index, 2, 8]

    # The digest stays the same while the projection hides one copy.
    narrower = ManuscriptStore(store.root, store.source, language="de",
                               project_config={"appendix_marker": "## Rückkehr"})
    same_digest, paragraphs = _projection(narrower, text)
    assert same_digest == digest and len(paragraphs) == 1
    result = review_data(narrower, paragraphs, digest)
    assert result["queue"][0]["state"] == "ambiguous"
    assert result["queue"][0]["hit"] is None


@pytest.mark.parametrize("unreadable", [False, True])
def test_bad_review_file_keeps_analysis_and_refuses_writes(
    tmp_path: Path, unreadable: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = f"## Hafen\n\n{_PASSAGE}\n"
    store = _store(tmp_path, text)
    digest, paragraphs = _projection(store, text)
    original = review_data(store, paragraphs, digest)
    assert original["available"] and original["queue"] == []
    choice = _choice(original, digest)

    target = tmp_path / review_path("book.md")
    if unreadable:
        save_verified_choice(store, choice, paragraphs, settings={})
        original_read = FileUtils.read_bounded_regular_bytes

        def guarded_read(path: str | os.PathLike[str], **kwargs: Any) -> tuple[bytes, os.stat_result]:
            if Path(path) == target:
                raise PermissionError("Synthetic read failure")
            return original_read(path, **kwargs)

        monkeypatch.setattr(FileUtils, "read_bounded_regular_bytes", staticmethod(guarded_read))
    else:
        target.parent.mkdir()
        target.write_bytes(b'{"items":')
    saved = target.read_bytes()
    visible = review_data(store, paragraphs, digest)
    assert visible["available"] is False
    assert visible["items"] == visible["queue"] == []
    assert visible["revision"] is None
    assert visible["anchors"] == original["anchors"]
    assert visible["evidence"] == original["evidence"]
    assert visible["analysis"] == original["analysis"]
    report = literary_traces(store, digest)
    assert report["reviews"] == visible
    assert report["chapters"][0]["words"] > 0
    assert report["positions"] == [1]
    with pytest.raises(PermissionError if unreadable else ValueError):
        save_verified_choice(store, choice, paragraphs, settings={})
    assert target.read_bytes() == saved
    assert store.source.read_bytes() == text.encode()


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="POSIX named pipes")
def test_nonregular_review_path_is_rejected_before_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = f"## Hafen\n\n{_PASSAGE}\n"
    store = _store(tmp_path, text)
    digest, paragraphs = _projection(store, text)
    choice = _choice(review_data(store, paragraphs, digest), digest)
    target = tmp_path / review_path("book.md")
    target.parent.mkdir()
    os.mkfifo(target)

    original_path_open, original_open = Path.open, os.open

    def path_open(path: Path, *args: Any, **kwargs: Any) -> Any:
        assert path != target, "A review pipe must never be opened"
        return original_path_open(path, *args, **kwargs)

    def descriptor_open(path: str | os.PathLike[str], *args: Any, **kwargs: Any) -> int:
        assert Path(path) != target, "A review pipe must never be opened"
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", path_open)
    monkeypatch.setattr(os, "open", descriptor_open)
    assert review_data(store, paragraphs, digest)["available"] is False
    with pytest.raises(OSError):
        save_verified_choice(store, choice, paragraphs, settings={})
    assert target.is_fifo()
