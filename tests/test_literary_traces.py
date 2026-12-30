"""Cross-chapter candidates and real recovery revisions stay source-bound."""

from hashlib import sha256

import pytest

from lixity._json import dumps_bytes
from lixity.analyzer import CorpusAnalyzer
from lixity.literary_traces import discard_trace_choice, literary_traces, record_trace_choice
from lixity.manuscript_editing import ManuscriptStore
from lixity.research.repository import ResearchConflictError
from lixity.server.pdf_context import manuscript_pdf_token
from lixity.trace_reviews import Choice, Discard, review_path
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


def test_range_report_measures_only_explicit_scene_parts_again(store, monkeypatch):
    measured = []
    measure = CorpusAnalyzer.measure_unit

    def observe(self, text, **kwargs):
        measured.append(text.strip())
        return measure(self, text, **kwargs)

    monkeypatch.setattr(CorpusAnalyzer, "measure_unit", observe)
    report = literary_traces(store, sha256(TEXT.encode()).hexdigest())
    assert measured == ["Der Hafen riecht nach Salz. Ich sehe das Boot.", "„Ich sehe das Licht.“"]
    first, second, whole = report["scenes"]
    assert [first["words"], second["words"]] == [9, 4]
    assert whole["asl"] == report["chapters"][1]["asl"]
    assert whole["anchors"][0][0] == 2


def test_rhythm_ranges_keep_counts_and_mapped_examples(tmp_path):
    source = tmp_path / "book.md"
    opening = "A red fox. Go. And so it stops. Be still."
    source.write_text(f"## One\n\n{opening}\n\n## Two\n\nNow we can rest.")
    store = ManuscriptStore(tmp_path, source, language="en", project_config={"short_sentence_max": 2})
    report = literary_traces(store, sha256(source.read_bytes()).hexdigest())
    first, second = report["chapters"]
    assert report["short_sentence_max"] == 2
    assert (first["sentences"], first["sentence_words"], first["short_sentences"]) == (4, 10, 2)
    assert (second["sentences"], second["sentence_words"], second["short_sentences"]) == (1, 4, 0)
    assert len(first["examples"]["asl"]) == 3
    assert [(p, opening[a:b], words) for p, a, b, words in first["examples"]["short"]] == [
        (0, "Go.", 1), (0, "Be still.", 2)
    ]
    assert not second["examples"]["short"]
    assert opening not in str(report["chapters"])


def test_range_contexts_group_mapped_sentences_before_sampling(tmp_path):
    source = tmp_path / "book.md"
    opening = 'I ran. “Under the pier.” “Go.” He rested. “Outside the house,” he said. “You go.” “No.”'
    source.write_text(f"## One\n\n{opening}\n\nA `code` because she left.\n\n"
                      "## Two\n\n“Under a tree. Now we wait.\n\n## Three\n\nWe rest.")
    settings = {
        "short_sentence_max": 2,
        "characters": {"Sam": {"pov_in_chapters": [1, 2]}, "Alex": {"pov_in_chapters": [2]}},
        "register_profiles": {"letter": {}}, "chapter_registers": {"One": "letter"},
    }
    store = ManuscriptStore(tmp_path, source, language="en", project_config=settings)
    report = literary_traces(store, sha256(source.read_bytes()).hexdigest())
    first, second, third = report["chapters"]
    assert report["range_cue_language"] == "en" and report["range_cue_model"] is None
    assert [row["pov_characters"] for row in report["chapters"]] == [["Sam"], ["Alex", "Sam"], []]
    assert [row["register"] for row in report["chapters"]] == ["letter", None, None]
    assert (first["sentences"], first["mapped_sentences"]) == (8, 7)
    inside = first["contexts"]["in_quotation"]
    outside = first["contexts"]["outside_quotation"]
    crossing = first["contexts"]["overlaps_quotation"]
    assert (inside["sentences"], inside["sentence_words"], inside["short_sentences"]) == (4, 7, 3)
    assert (outside["sentences"], outside["sentence_words"], outside["short_sentences"]) == (2, 4, 2)
    assert (crossing["sentences"], crossing["sentence_words"], crossing["short_sentences"]) == (1, 5, 0)
    assert first["contexts"]["unresolved"] is None
    assert second["contexts"]["unresolved"]["sentences"] == 2
    assert third["contexts"]["in_quotation"] is None
    assert len(inside["examples"]["asl"]) == 3
    assert [opening[a:b] for _, a, b, _ in outside["examples"]["asl"]] == ["I ran.", "He rested."]
    assert [opening[a:b] for _, a, b, *_ in inside["examples"]["fragment"]] == ["“Under the pier.”"]
    for row in report["chapters"]:
        groups = [part for part in row["contexts"].values() if part]
        assert sum(part["sentences"] for part in groups) == row["mapped_sentences"]
        for cue, count in row["cue_counts"].items():
            assert sum(part["cue_counts"][cue] for part in groups) == count
    assert opening not in str(report["chapters"])


@pytest.mark.parametrize("stale", ["pov", "register"])
def test_stale_chapter_declaration_disables_only_its_filter(tmp_path, stale):
    source = tmp_path / "book.md"
    source.write_text("## First\n\nWe arrived.\n\n## Last\n\nWe left.")
    settings = {
        "characters": {"Alex": {"pov_in_chapters": [1, 3] if stale == "pov" else [1]}},
        "register_profiles": {"letter": {}},
        "chapter_registers": {"3" if stale == "register" else "1": "letter"},
    }
    store = ManuscriptStore(tmp_path, source, language="en", project_config=settings)
    report = literary_traces(store, sha256(source.read_bytes()).hexdigest())
    assert report["unavailable_range_filters"] == [stale]
    first = report["chapters"][0]
    assert first["pov_characters"] == ([] if stale == "pov" else ["Alex"])
    assert first["register"] == (None if stale == "register" else "letter")
    assert first["contexts"]["outside_quotation"]["sentences"] == 1
    assert not store.directory.exists()


def test_range_declarations_use_structural_chapters_even_when_rhythm_omits_blockquotes(tmp_path):
    source = tmp_path / "book.md"
    source.write_text("## Letter\n\n> Come back.\n\n## Home\n\nMara waited.\n\n## Away\n\nShe left.")
    settings = {
        "characters": {"Alex": {"pov_in_chapters": [1, 3]}},
        "register_profiles": {"letter": {}, "scene": {}},
        "chapter_registers": {"Letter": "letter", "2": "scene"},
    }
    store = ManuscriptStore(tmp_path, source, language="en", project_config=settings)
    report = literary_traces(store, sha256(source.read_bytes()).hexdigest())
    assert [(row["n"], row["pov_characters"], row["register"]) for row in report["chapters"]] == [
        (2, [], "scene"), (3, ["Alex"], None),
    ]


@pytest.mark.parametrize(("language", "opening", "correction", "reason"), [
    ("de", "Über dem Kai", "Besser gesagt", "weil"),
    ("en", "Under the pier", "Or rather", "because"),
    ("fr", "Sous le pont", "Ou plutôt", "parce que"),
    ("es", "Bajo el puente", "Mejor dicho", "porque"),
    ("it", "Sotto il ponte", "O meglio", "poiché"),
    ("pt", "Sob a ponte", "Ou melhor", "porque"),
    ("nl", "Onder de brug", "Beter gezegd", "omdat"),
])
def test_range_cues_count_sentences_and_map_first_form(tmp_path, language, opening, correction, reason):
    source = tmp_path / "book.md"
    sentence = f"{correction}, Mara, {reason} Mira, {reason} Mara."
    prose = f"🌊 {opening}. {sentence} {sentence} {sentence} {sentence} Mara {reason}x."
    source.write_text(f"## A\n\n{prose}\n\n## B\n\nMara!", encoding="utf-8")
    report = literary_traces(ManuscriptStore(tmp_path, source, language=language), sha256(source.read_bytes()).hexdigest())
    first, second = report["chapters"]
    assert first["sentences"] == first["mapped_sentences"] == 6
    extra = {"unmarked": 0} if language in ("de", "en") else {}
    assert first["cue_counts"] == {**extra, "fragment": 1, "correction": 4, "explanation": 4}
    assert second["cue_counts"] == {**extra, "fragment": 0, "correction": 0, "explanation": 0}
    for key, form in (("correction", correction), ("explanation", reason)):
        examples = first["examples"][key]
        assert len(examples) == 3 and examples[0][1] == prose.index(sentence)
        assert examples[-1][1] == prose.rindex(sentence)
        for index, start, end, _words, a, b in examples:
            assert index == 0 and prose[start:end] == sentence
            assert prose[a:b] == form and a == prose.index(form, start)
    assert prose not in str(report)


def test_range_cues_expose_unmapped_sentences_and_unavailable_profiles(tmp_path):
    source = tmp_path / "book.md"
    source.write_text("## A\n\nA `code` because she left.\n\n"
                      "Without a sound.\n\n## B\n\nI meant the other door.")
    digest = sha256(source.read_bytes()).hexdigest()
    report = literary_traces(ManuscriptStore(tmp_path, source, language="en"), digest)
    first, second = report["chapters"]
    assert (first["sentences"], first["mapped_sentences"]) == (2, 1)
    assert first["cue_counts"] == {"unmarked": 0, "fragment": 1, "correction": 0, "explanation": 0}
    assert second["cue_counts"]["correction"] == 1
    neutral = literary_traces(ManuscriptStore(tmp_path, source, language="generic"), digest)
    assert neutral["range_cues"] == {} and neutral["chapters"][0]["cue_counts"] == {}
    assert set(neutral["chapters"][0]["examples"]) == {"asl", "short"}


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
        choice = _marker_choice(response.json)
        save = dict(payload, literary_traces="save", choice=choice.model_dump())
        assert server.request(route, payload=dict(save, choice={**save["choice"], "paragraph": "0"*64})).status == 409
        assert not (store.root / review_path("book.md")).exists()
        assert server.request(route, payload=save).status == 200
        assert server.request(route, payload=save).status == 409
        store.source.write_text(TEXT + "Changed.")
        assert server.request(route, payload=payload).status == 409


def test_discard_outdated_reading_through_guarded_route(store):
    handler = make_handler(store.root, source_input=store.source, language="de")
    route = "/api/analysis-review"

    def project_token():
        return manuscript_pdf_token(str(store.source), project_root=store.root, language=handler.language,
                                    title=handler.title, thresholds=handler.thresholds)

    handler.refresh()
    with LoopbackServer(handler) as server:
        payload = {"project_token": project_token(), "literary_traces": "read"}
        first = server.request(route, payload=payload).json
        choice = _marker_choice(first)
        assert server.request(route, payload=dict(payload, literary_traces="save", choice=choice.model_dump())).status == 200

        edited = TEXT.replace("nach Salz", "nach Holz")
        store.source.write_text(edited)
        handler.refresh()
        payload["project_token"] = project_token()
        current = server.request(route, payload=payload).json
        reviews = current["reviews"]
        revised = _marker_choice(current).model_copy(update={"paragraph": reviews["evidence"][0][0], "status": "reviewed"})
        reply = server.request(route, payload=dict(payload, literary_traces="save", choice=revised.model_dump()))
        assert reply.status == 200, reply.body
        assert [row["state"] for row in reply.json["queue"]] == ["changed", "current"]
        discard = {"source": current["source_sha256"], "analysis": reviews["analysis"],
                   "revision": reply.json["revision"], "entry": 0}
        request = dict(payload, literary_traces="discard", discard=discard)
        path = store.root / review_path("book.md")
        before = path.read_bytes()
        for field in ("source", "analysis", "revision"):
            assert server.request(route, payload=dict(request, discard={**discard, field: "0" * 64})).status == 409
        for entry in (1, 2, -1):
            assert server.request(route, payload=dict(request, discard={**discard, "entry": entry})).status == 400
        assert server.request(route, payload=dict(request, project_token="0" * 64)).status >= 400
        assert server.request(route, payload=dict(request, base=first["source_sha256"])).status == 400
        assert path.read_bytes() == before
        removed = server.request(route, payload=request)
        assert removed.status == 200, removed.body
        assert removed.json["queue"] == reply.json["queue"][1:]
        assert removed.json["revision"] != discard["revision"]
        after = path.read_bytes()
        assert server.request(route, payload=request).status == 409
        assert path.read_bytes() == after and store.source.read_text() == edited
        reopened = ManuscriptStore(store.root, store.source, language="de")
        assert literary_traces(reopened, discard["source"])["reviews"]["queue"] == removed.json["queue"]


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


def _marker_choice(report, name="sehe", context="outside"):
    group = next(group for group in report["markers"] if group["name"] == name and group["context"] == context)
    index, start, end = group["hits"][0]
    return Choice(schema_version="lixity-trace-choice/2", source=report["source_sha256"],
                  revision=report["reviews"]["revision"], analysis=report["reviews"]["analysis"],
                  paragraph=report["reviews"]["evidence"][index][0],
                  scope=dumps_bytes(["markers", group["kind"], group["context"], group["name"], False]).decode(),
                  index=index, start=start, end=end, role="voice", status="keep")


def test_trace_choice_survives_restart_and_rejects_stale_writes(store):
    digest = sha256(TEXT.encode()).hexdigest()
    first = literary_traces(store, digest)
    choice = _marker_choice(first)
    updated = record_trace_choice(store, digest, choice)
    path = store.root / review_path("book.md")
    saved = path.read_bytes()
    assert b"Hafen" not in saved and updated["revision"] != first["reviews"]["revision"]
    reopened = ManuscriptStore(store.root, store.source, language="de")
    assert literary_traces(reopened, digest)["reviews"]["items"] == updated["items"]
    with pytest.raises(ResearchConflictError):
        record_trace_choice(store, digest, choice)
    with pytest.raises(ValueError):
        record_trace_choice(store, digest, choice.model_copy(update={"end": 1000}))
    edited = TEXT.replace("Der Hafen", "Wolken.\n\nDer Hafen", 1)
    store.source.write_text(edited)
    with pytest.raises(ResearchConflictError):
        record_trace_choice(store, digest, choice.model_copy(update={"revision": updated["revision"]}))
    later = literary_traces(store, sha256(edited.encode()).hexdigest())["reviews"]
    assert later["anchors"][1][0] == updated["items"][0]["anchor"]
    assert path.read_bytes() == saved and store.source.read_text() == edited


def test_saved_marker_rechecks_an_unchanged_paragraph_when_quotation_context_changes(store):
    base = "## Hafen\n\nMara dachte nach.\n\nDer Hafen riecht nach Salz.\n\nDann ging sie.\n"
    store.source.write_text(base)
    old_digest = store.open()["revision"]
    initial = literary_traces(store, old_digest)
    old = _marker_choice(initial, "riecht")
    # Older saved scopes may contain equivalent whitespace in their JSON.
    old = old.model_copy(update={"scope": old.scope.replace(",", ", ")})
    saved = record_trace_choice(store, old_digest, old)
    assert saved["queue"][0]["state"] == "current"

    updated = base.replace("Mara dachte", "„Mara dachte").replace("Dann ging sie.", "Dann ging sie.“")
    digest = store.save(store.document, old_digest, "c" * 32, updated)["revision"]
    current = literary_traces(store, digest)
    fresh = current["reviews"]
    choice = _marker_choice(current, "riecht", "inside")
    assert initial["reviews"]["anchors"][old.index] == fresh["anchors"][choice.index]
    assert (choice.index, choice.start, choice.end) == (old.index, old.start, old.end)
    assert fresh["queue"] == [{"item": saved["items"][0], "state": "changed", "hit": None, "candidate": old.index}]
    assert fresh["revision"] == saved["revision"]
    with pytest.raises(ValueError, match="Unlisted literary passage"):
        record_trace_choice(store, digest, choice.model_copy(update={"scope": old.scope}))

    both = record_trace_choice(store, digest, choice.model_copy(update={"status": "reviewed"}))
    assert [entry["state"] for entry in both["queue"]] == ["changed", "current"]
    discard = Discard(source=digest, analysis=fresh["analysis"], revision=both["revision"], entry=0)
    removed = discard_trace_choice(store, digest, discard)
    assert removed["queue"] == both["queue"][1:]
    reopened = ManuscriptStore(store.root, store.source, language="de", project_config=store.project_config)
    assert literary_traces(reopened, digest)["reviews"]["queue"] == removed["queue"]


def test_saved_marker_with_current_context_can_leave_the_sample(store):
    base = "## Hafen\n\nDer Hafen riecht nach Salz.\n\nAlles riecht nach Fisch.\n"
    store.source.write_text(base)
    old_digest = store.open()["revision"]
    old = _marker_choice(literary_traces(store, old_digest), "riecht")
    record_trace_choice(store, old_digest, old)

    shifted = base.replace("Der Hafen", "Es riecht nach Regen.\n\n" * 24 + "Der Hafen")
    digest = store.save(store.document, old_digest, "d" * 32, shifted)["revision"]
    current = literary_traces(store, digest)
    fresh = current["reviews"]
    entry, = fresh["queue"]
    assert entry["state"] == "moved"
    group = next(group for group in current["markers"] if group["name"] == "riecht")
    assert tuple(entry["hit"]) not in group["hits"]
    index, start, end = entry["hit"]
    choice = old.model_copy(update={
        "index": index, "start": start, "end": end, "source": digest,
        "revision": fresh["revision"], "analysis": fresh["analysis"],
        "paragraph": fresh["evidence"][index][0], "status": "reviewed",
    })
    saved = record_trace_choice(store, digest, choice)
    assert len(saved["queue"]) == 1 and saved["queue"][0]["item"]["status"] == "reviewed"


def test_trace_choice_revalidates_projection_and_hit(store):
    digest = sha256(TEXT.encode()).hexdigest()
    choice = _marker_choice(literary_traces(store, digest))
    changed = ManuscriptStore(store.root, store.source, language="de",
                              project_config={"chapter_regex": r"(?m)^## Abschied$"})
    assert literary_traces(changed, digest)["reviews"]["anchors"][0][0] != literary_traces(
        store, digest)["reviews"]["anchors"][0][0]
    with pytest.raises(ResearchConflictError):
        record_trace_choice(changed, digest, choice)
    with pytest.raises(ValueError, match="Unlisted literary passage"):
        record_trace_choice(store, digest, choice.model_copy(update={"start": 4, "end": 9}))
    assert not (store.root / review_path("book.md")).exists()


def test_trace_choice_verifies_an_explicit_literal(store):
    digest = sha256(TEXT.encode()).hexdigest()
    initial = _marker_choice(literary_traces(store, digest))
    choice = initial.model_copy(update={
        "scope": '["motifs",null,null,"Hafen | Stadt",false]', "literal": True,
        "start": 4, "end": 9, "role": "review",
    })
    with pytest.raises(ValueError, match="Invalid literal literary passage"):
        record_trace_choice(store, digest, choice.model_copy(update={"end": 10}))
    saved = record_trace_choice(store, digest, choice)
    assert saved["items"][0]["scope"] == choice.scope


@pytest.mark.parametrize("discard_outdated", [False, True])
def test_trace_choice_rejects_settings_change_during_atomic_write(store, monkeypatch, discard_outdated):
    from lixity.io import FileUtils

    digest = sha256(TEXT.encode()).hexdigest()
    choice = _marker_choice(literary_traces(store, digest))
    path = store.root / review_path("book.md")
    text = TEXT
    before = None
    if discard_outdated:
        record_trace_choice(store, digest, choice)
        before = path.read_bytes()
        text = TEXT.replace("nach Salz", "nach Holz")
        store.source.write_text(text)
        digest = sha256(text.encode()).hexdigest()
        reviews = literary_traces(store, digest)["reviews"]
        discard = Discard(source=digest, analysis=reviews["analysis"], revision=reviews["revision"], entry=0)
    write = FileUtils.atomic_write_bytes_if_changed

    def race(path, content, *, before_replace=None):
        def recheck():
            (store.root / "lixity.toml").write_text('chapter_regex = "^## Abschied"\n')
            before_replace()
        return write(path, content, before_replace=recheck)

    monkeypatch.setattr(FileUtils, "atomic_write_bytes_if_changed", race)
    with pytest.raises(ResearchConflictError):
        if discard_outdated:
            discard_trace_choice(store, digest, discard)
        else:
            record_trace_choice(store, digest, choice)
    assert (path.read_bytes() if path.exists() else None) == before
    assert store.source.read_text() == text


def test_variable_windows_and_motif_context(store):
    text = "## A\n\nHafen voller blauer Schiffe.\n\n## B\n\nHafen ohne rote große Schiffe."
    store.source.write_text(text)
    result = literary_traces(store, sha256(text.encode()).hexdigest())
    assert any(g["name"] == "hafen … schiffe" for g in result["patterns"])
    nearby = next(g for g in result["ending"] if g["name"] == "hafen")["nearby"]
    assert ("blauer", 1) in nearby[1] and ("rote", 1) in nearby[2]


def test_frame_uses_all_fills_and_keeps_each_original_span(store):
    a = "Hafen ohne Schiffe. Hafen voller Boote. Hafen ohne Schiffe."
    b = "Hafen ohne Schiffe. Hafen voller Boote. Hafen voller Schiffe."
    text = f"## A\n\n{a}\n\n## B\n\n{b}"
    store.source.write_text(text)
    result = literary_traces(store, sha256(text.encode()).hexdigest())
    frames = {row["name"]: row for row in result["patterns"]}
    assert "hafen … boote" not in frames
    hits = frames["hafen … schiffe"]["hits"]
    assert [(a, b)[i][start:end] for i, start, end in hits] == [
        "Hafen ohne Schiffe", "Hafen ohne Schiffe", "Hafen ohne Schiffe", "Hafen voller Schiffe",
    ]


def test_configured_motif_search_forms_keep_declared_ownership(tmp_path):
    text = "## Hafen\n\nDer Kutter legt an. Die Kiste kippt.\n"
    source = tmp_path / "book.md"
    source.write_text(text)
    store = ManuscriptStore(tmp_path, source, language="de", project_config={"terms": {
        "Boot": {"aliases": ["Kutter"], "scoped_alternatives": [{"term": "Schaluppe", "chapters": [1]}]},
        "Truhe": {"aliases": ["Kiste", "Nussschale"]},
        "Kasten": {"aliases": ["kiste", "Nussschale"], "case_sensitive": True},
    }})
    motifs = literary_traces(store, sha256(text.encode()).hexdigest())["motifs"]
    configured = {group["name"]: group for group in motifs if group.get("configured")}
    assert configured["Boot"]["search_forms"] == {"Kutter": True, "Schaluppe": True}
    assert configured["Truhe"]["search_forms"] == {"Kiste": False, "Nussschale": False}
    assert "Kasten" not in configured  # The shared form still has two declared owners.


def test_named_term_and_regex_share_a_single_motif_and_review_scope(tmp_path):
    text = (
        "## Start\n\nDas Boot kam heim. Ein Fisch sprang.\n\n"
        "## Mitte\n\nDer Kutter ging unter. [Siehe](https://example.test/Boot) `Kutter`\n\n"
        "## Ende\n\nDas Schiff fuhr weiter.\n"
    )
    source = tmp_path / "book.md"
    source.write_text(text)
    dossier_id = "urn:uuid:11111111-1111-4111-8111-111111111111"
    store = ManuscriptStore(tmp_path, source, language="de", project_config={
        "terms": {"Boot": {"aliases": ["Kutter"], "dossier_id": dossier_id}},
        "motif_regexes": {"Boot": "Boot|Schiff"},
    })
    digest = sha256(text.encode()).hexdigest()
    report = literary_traces(store, digest)

    for catalogue in ("motifs", "ending"):
        group, = (group for group in report[catalogue] if group["name"] == "Boot" and group.get("configured"))
        assert group["hits"] == [(0, 4, 8), (1, 4, 10), (2, 4, 10)]
        assert group["count"] == 3
        assert group["chapters"] == {1: 1, 2: 1, 3: 1}
        assert group["dossier"] == dossier_id
        assert group["search_forms"] == {"Kutter": True}
        for chapter, word in [(1, "kam"), (2, "ging"), (3, "fuhr")]:
            assert (word, 1) in group["nearby"][chapter]

    scope = '["motifs",null,null,"Boot",true]'
    reviews = report["reviews"]
    choice = Choice(schema_version="lixity-trace-choice/2", source=digest,
                    revision=reviews["revision"], analysis=reviews["analysis"],
                    paragraph=reviews["evidence"][2][0], scope=scope,
                    index=2, start=4, end=10, role="review", status="keep")
    saved = record_trace_choice(store, digest, choice)
    entry, = saved["queue"]
    assert entry["item"]["scope"] == scope
    assert entry["state"] == "current"
    assert tuple(entry["hit"]) == (2, 4, 10)


@pytest.mark.parametrize(("left", "right", "expected"), [
    (["Regen.", "Sonne."], ["Sonne.", "Regen."], [([1], [2], [1]), ([2], [1], [0])]),
    (["Regen.\n\nSonne."], ["Neu.\n\nRegen.", "Sonne."], [([1], [1, 2], [1, 2])]),
    (["Regen.", "Sonne."], ["Sonne.\n\nRegen."], [([1, 2], [1], [0])]),
    (["Regen.", "Regen."], ["Regen."], []),
])
def test_structural_scene_links(left, right, expected):
    from lixity.revision_passages import _align_scenes

    assert _align_scenes([tuple(s.split("\n\n")) for s in left], [tuple(s.split("\n\n")) for s in right]) == expected


def test_scene_alignment_witnesses_match_the_current_reader(store):
    before = "## Wetter\n\nRegen.\n\nSonne."
    after = "## Wetter\n\nNeu.\n\nRegen.\n\n---\n\nSonne."
    store.source.write_text(before)
    base = store.open()["revision"]
    current = store.save(store.document, base, "e" * 32, after)["revision"]

    row, = literary_traces(store, current, base)["passages"]
    assert row["alignments"][0][:2] == [[1], [1, 2]]
    witnesses, = row["alignment_witnesses"]
    assert [ordinal for ordinal, _ in witnesses] == [1, 2]
    evidence = literary_traces(store, current)["reviews"]["evidence"]
    for ordinal, digest in witnesses:
        assert evidence[ordinal][0] == digest


def test_trace_backup_and_isolation(tmp_path):
    from lixity import project_backup
    from lixity.research import api

    root = tmp_path / "source"
    api.init(root, title="Two editions")
    for edition in ("first.md", "other.md"):
        (root / edition).write_text(TEXT)
    store = ManuscriptStore(root, root / "first.md", language="de")
    digest = sha256(TEXT.encode()).hexdigest()
    choice = _marker_choice(literary_traces(store, digest))
    record_trace_choice(store, digest, choice)
    other = ManuscriptStore(root, root / "other.md", language="de")
    assert not literary_traces(other, digest)["reviews"]["items"]
    with pytest.raises(ResearchConflictError):
        record_trace_choice(other, digest, choice)
    project_backup.backup(root, tmp_path / "bundle", manuscript="first.md")
    restored = tmp_path / "restored"
    project_backup.restore(tmp_path / "bundle", restored)
    path = review_path("first.md")
    assert (restored / path).read_bytes() == (root / path).read_bytes()


def test_motifs_use_counted_chapter_prose_with_exact_reader_ranges(tmp_path):
    paragraph = "Rain. A [cafe\u0301](https://phantom.invalid) `phantom` opens."
    body = paragraph + "\n\nRain again."
    source = tmp_path / "book.md"
    source.write_text(f"## First\n\n{body}\n\n## Last\n\n{body}")
    store = ManuscriptStore(tmp_path, source, language="en", project_config={"motif_regexes": {
        "Hidden": "phantom", "Coffee": "café", "Opening": "^Rain", "Cross": r"opens\.\s+Rain",
    }})
    result = literary_traces(store, sha256(source.read_bytes()).hexdigest())
    groups = {g["name"]: g for g in result["motifs"]}
    assert groups.keys().isdisjoint({"Hidden", "phantom", "https", "invalid", "cafe"})
    for name in ("Coffee", "café"):
        assert groups[name]["count"] == 2
        for index, a, b in groups[name]["hits"]:
            assert index in (0, 2) and paragraph[a:b] == "cafe\u0301"
        assert ("opens", 1) in groups[name]["nearby"][1]
        assert ("phantom", 1) not in groups[name]["nearby"][1]
    assert groups["Opening"]["count"] == 2
    assert groups["Cross"]["count"] == groups["Cross"]["unmapped"] == 2
    assert groups["Cross"]["hits"] == []


def test_trace_tokens_use_project_capture_with_original_offsets(tmp_path):
    source = tmp_path / "book.md"
    source.write_text("## A\n\nThe foxes run.\n\n## B\n\nThe foxes run.")
    store = ManuscriptStore(tmp_path, source, language="en",
                            project_config={"word_regex": r"\b(fox|run)(?:es)?\b"})
    groups = {g["name"]: g for g in literary_traces(store, sha256(source.read_bytes()).hexdigest())["motifs"]}
    assert "foxes" not in groups
    assert groups["fox"]["hits"] == [(0, 4, 7), (1, 4, 7)]


def test_scene_anchors_keep_the_original_counted_paragraph_ordinal(tmp_path):
    source = tmp_path / "book.md"
    phrase = "The wing opened."
    final = "A cafe\u0301 opened."
    source.write_text(f"## First\n\n> {phrase}\n\n---\n\n{phrase}\n\n---\n\n{final}")
    store = ManuscriptStore(tmp_path, source, language="en")
    scenes = literary_traces(store, sha256(source.read_bytes()).hexdigest())["scenes"]
    # The opening blockquote has no reader row. It cannot borrow the identical
    # sentence from the next scene, or shift the following decomposed accent.
    assert [scene["anchors"] for scene in scenes] == [
        [], [[0, 0, len(phrase)]] * 2, [[1, 0, len(final)]] * 2,
    ]
