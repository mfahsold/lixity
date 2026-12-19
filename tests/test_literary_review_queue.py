"""Saved literary evidence resolves against the current edition without sampling."""

import os
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from lixity.io import FileUtils
from lixity.literary_traces import literary_traces
from lixity.manuscript_editing import ManuscriptStore
from lixity.pipeline import profile_document, resolve_document_config
from lixity.style_fingerprint import FingerprintThresholds
from lixity.style_profile import ParagraphProfile
from lixity.trace_reviews import Choice, review_data, review_path, save_verified_choice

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
