"""Cross-chapter candidates and real recovery revisions stay source-bound."""

from hashlib import sha256

import pytest

from lixity.literary_traces import literary_traces
from lixity.manuscript_editing import ManuscriptStore
from lixity.research.repository import ResearchConflictError
from lixity.server.pdf_context import manuscript_pdf_token
from tests.support import LoopbackServer, make_handler

TEXT = """## Ankunft

Der Hafen riecht nach Salz. Ich sehe das Boot.

---

„Ich sehe das Licht.“

## Abschied

Der Hafen riecht nach Schnee. Ich sehe das Boot.
"""


@pytest.fixture
def store(tmp_path):
    source = tmp_path / "book.md"
    source.write_text(TEXT)
    return ManuscriptStore(tmp_path, source, language="de", project_config={
        "terms": {"Boot": {"aliases": ["Licht"], "dossier_id": "urn:uuid:11111111-1111-4111-8111-111111111111"}}, "motif_regexes": {"Wetter": "Salz|Schnee"}})


def test_trace_groups_and_offsets(store):
    report = literary_traces(store, sha256(TEXT.encode()).hexdigest())
    assert len(report["chapters"]) == 2 and len(report["scenes"]) == 3
    assert [s["anchors"][0][0] for s in report["scenes"]] == [0, 1, 2]
    assert report["scenes"][0]["anchors"][1][1] == len("Der Hafen riecht nach Salz. ")
    assert report["revisions"] == [] and not store.directory.exists()
    assert any(g["name"] == "riecht nach" for g in report["patterns"])
    assert {g["context"] for g in report["markers"] if g["name"] == "sehe"} == {"inside", "outside"}
    assert report["chapters"][0]["short"] == 100
    groups = {g["name"]: g for g in report["ending"]}
    assert groups["Boot"]["count"] == 3 and groups["Wetter"]["count"] == 2
    assert groups["Boot"]["dossier"] == store.project_config["terms"]["Boot"]["dossier_id"]
    assert groups["hafen"]["chapters"] == {1: 1, 2: 1}
    assert groups["hafen"]["hits"][0] == (0, 4, 9)


def test_revision_uses_real_retained_bytes(store):
    snapshot = store.open()
    saved = store.save(store.document, snapshot["revision"], "a" * 32, TEXT + "\nNoch ein Satz.\n")
    now = saved["revision"]
    report = literary_traces(store, now)
    assert snapshot["revision"] in [r["revision"] for r in report["revisions"]]
    result = literary_traces(store, now, snapshot["revision"])
    assert report["metrics"]["tokens"] - result["previous"]["tokens"] == 3
    assert "Hafen" not in str(result)
    with pytest.raises(ResearchConflictError):
        literary_traces(store, now, "0" * 64)
    with pytest.raises(ResearchConflictError):
        literary_traces(store, snapshot["revision"])


def test_guarded_traces_route(store):
    handler = make_handler(store.root, source_input=store.source, language="de")
    handler.refresh()
    token = manuscript_pdf_token(str(store.source), project_root=store.root, language=handler.language,
                                 title=handler.title, thresholds=handler.thresholds)
    with LoopbackServer(handler) as server:
        payload = {"project_token": token, "literary_traces": "read"}
        route = "/api/analysis-review"
        response = server.request(route, payload=payload)
        assert response.status == 200, response.body
        assert response.json["schema_version"] == "lixity-literary-traces/1"
        assert server.request(route, payload=dict(payload, arbitrary="bad")).status >= 400
        assert server.request(route, payload=dict(payload, project_token="0"*64)).status >= 400
        store.source.write_text(TEXT + "Changed.")
        assert server.request(route, payload=payload).status == 409


def test_revision_scene_and_paragraph_evidence(store):
    base = store.open()["revision"]
    edited = TEXT.replace("das Licht", "ein fernes Signal")
    edited = edited.removesuffix("Ich sehe das Boot.\n") + "Stille.\n"
    current = store.save(store.document, base, "c" * 32, edited)["revision"]
    first, last = literary_traces(store, current, base)["passages"]
    assert first["scenes"][0][0] == 2
    assert first["edits"] == [[1, 2, 1, 2, 4, 5]]
    assert last["metrics"][0][0] - last["metrics"][1][0] == 3
    assert "Signal" not in str(first)


def test_revision_keeps_deleted_paragraph_unlinked(store):
    base = store.open()["revision"]
    edited = TEXT.replace("---\n\n„Ich sehe das Licht.“\n\n", "")
    current = store.save(store.document, base, "d" * 32, edited)["revision"]
    first, last = literary_traces(store, current, base)["passages"]
    assert first["slots"] == [2, 1] and first["scenes"] == []
    assert first["edits"] == [[1, 2, 1, 1, 4, 0]]
    assert not last["edits"]


def test_trace_choice_survives_restart_and_rejects_stale_writes(store):
    from lixity.trace_reviews import Choice, review_path, save_choice

    digest = sha256(TEXT.encode()).hexdigest()
    first = literary_traces(store, digest)["reviews"]
    choice = Choice(source=digest, revision=first["revision"], scope="marker", index=0, start=4, end=9,
                    status="keep", role="voice")
    updated = save_choice(store, digest, choice)
    path = store.root / review_path("book.md")
    saved = path.read_bytes()
    assert b"Hafen" not in saved and updated["revision"] != first["revision"]
    reopened = ManuscriptStore(store.root, store.source, language="de")
    assert literary_traces(reopened, digest)["reviews"]["items"] == updated["items"]
    with pytest.raises(ResearchConflictError):
        save_choice(store, digest, choice)
    with pytest.raises(ValueError):
        save_choice(store, digest, choice.model_copy(update={"end": 1000}))
    edited = TEXT.replace("Der Hafen", "Wolken.\n\nDer Hafen", 1)
    store.source.write_text(edited)
    with pytest.raises(ResearchConflictError):
        save_choice(store, digest, choice.model_copy(update={"revision": updated["revision"]}))
    later = literary_traces(store, sha256(edited.encode()).hexdigest())["reviews"]
    assert later["anchors"][1][0] == updated["items"][0]["anchor"]
    assert path.read_bytes() == saved and store.source.read_text() == edited


def test_variable_windows_and_motif_context(store):
    text = "## A\n\nHafen voller blauer Schiffe.\n\n## B\n\nHafen ohne rote große Schiffe."
    store.source.write_text(text)
    result = literary_traces(store, sha256(text.encode()).hexdigest())
    assert any(g["name"] == "hafen … schiffe" for g in result["patterns"])
    nearby = next(g for g in result["ending"] if g["name"] == "hafen")["nearby"]
    assert ("blauer", 1) in nearby[1] and ("rote", 1) in nearby[2]


@pytest.mark.parametrize(("left", "right", "expected"), [
    (["Regen.", "Sonne."], ["Sonne.", "Regen."], [([1], [2]), ([2], [1])]),
    (["Regen.\n\nSonne."], ["Regen.", "Sonne."], [([1], [1, 2])]),
    (["Regen.", "Sonne."], ["Regen.\n\nSonne."], [([1, 2], [1])]),
    (["Regen.", "Regen."], ["Regen."], []),
])
def test_structural_scene_links(left, right, expected):
    from lixity.pipeline import resolve_document_config
    from lixity.revision_passages import _align_scenes
    config, language = resolve_document_config(TEXT, "de", project_config={})
    assert _align_scenes(left, right, config, language) == expected


def test_trace_backup_and_isolation(tmp_path):
    from lixity import project_backup
    from lixity.research import api
    from lixity.trace_reviews import Choice, review_path, save_choice

    root = tmp_path / "source"
    api.init(root, title="Two editions")
    for edition in ("first.md", "other.md"):
        (root / edition).write_text(TEXT)
    store = ManuscriptStore(root, root / "first.md", language="de")
    digest = sha256(TEXT.encode()).hexdigest()
    before = literary_traces(store, digest)["reviews"]
    save_choice(store, digest, Choice(source=digest, revision=before["revision"], scope="pattern",
                                      index=0, start=4, end=9, status="reviewed", role="review"))
    other = ManuscriptStore(root, root / "other.md", language="de")
    assert not literary_traces(other, digest)["reviews"]["items"]
    project_backup.backup(root, tmp_path / "bundle", manuscript="first.md")
    restored = tmp_path / "restored"
    project_backup.restore(tmp_path / "bundle", restored)
    path = review_path("first.md")
    assert (restored / path).read_bytes() == (root / path).read_bytes()
