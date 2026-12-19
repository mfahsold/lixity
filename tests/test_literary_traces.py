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
