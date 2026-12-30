"""Review decisions are author assertions bound to exact text and analysis state."""

import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event
from urllib.parse import urlencode
from uuid import uuid4

import pytest

from lixity.analysis_review import historical_review, record_analysis_review, review_analysis
from lixity.cli import main
from lixity.manuscript_editing import ManuscriptStore
from lixity.research.repository import ResearchConflictError
from lixity.style_fingerprint import FingerprintThresholds
from tests.support import LoopbackServer, make_handler

TEXT = (
    "## First\n\nShe walks. She waits. She watches.\n\n"
    "She walks. She waits. She watches. She walked. She waited. She watched.\n\n"
    "## Second\n\nHe walks. He waits. He watches. He walked. He waited. He watched.\n"
)


@pytest.fixture
def project(tmp_path):
    (tmp_path / "manuscript.md").write_text(TEXT)
    (tmp_path / "lixity.toml").write_text('manuscript = "manuscript.md"\nlanguage = "en"\n')
    return tmp_path


def save(project, report, status="kept", **overrides):
    arguments = {"expected_source_sha256": report["source_sha256"],
                 "expected_analysis_sha256": report["analysis_sha256"],
                 "expected_review_sha256": report["review_sha256"]}
    arguments.update(overrides)
    return record_analysis_review(project, report["observations"][0]["id"], status, **arguments)


def files(project):
    return {path.relative_to(project).as_posix(): path.read_bytes() for path in project.rglob("*") if path.is_file()}


def test_read_is_nonmutating_and_decision_does_not_edit_manuscript(project):
    before = files(project)
    report = review_analysis(project)
    assert report["schema_version"] == "lixity-analysis-review/1"
    assert report["total"] >= 2 and report["completed"] == 0
    assert files(project) == before
    saved = save(project, report)
    assert saved["observations"][0]["status"] == "kept"
    assert saved["completed"] == 1
    assert (project / "manuscript.md").read_text() == TEXT
    assert not (project / "research").exists()
    state = json.loads((project / ".lixity/analysis-review.json").read_text())
    assert state["schema_version"] == "lixity-analysis-review-state/1"
    assert "She walks" not in json.dumps(state)
    assert review_analysis(project) == saved


def test_selected_paragraph_history_is_read_only_scoped_and_source_bound(project):
    from lixity.pipeline import (
        document_paragraph_texts,
        paragraph_identity,
        resolve_document_config,
    )
    from lixity.server.pdf_context import manuscript_pdf_token

    source = project / "manuscript.md"
    initial = review_analysis(project)["source_sha256"]
    store = ManuscriptStore(project, source)
    edited = TEXT.replace("She waits.", "She pauses.", 1)
    store.save(store.document, initial, uuid4().hex, edited)
    current = review_analysis(project)["source_sha256"]
    paragraphs = document_paragraph_texts(edited, resolve_document_config(edited, "en")[0])
    handler = make_handler(project, source_input=source)
    handler.refresh()
    token = manuscript_pdf_token(str(source), project_root=project, language=handler.language,
                                 title=handler.title, thresholds=handler.thresholds)
    positions = store.review_positions()
    with LoopbackServer(handler) as server:
        def read(index=0, **changes):
            paragraph = paragraphs[index]
            query = {"project_token": token, "start_line": paragraph.start_line, "source_sha256": current,
                     "paragraph_sha256": paragraph_identity(paragraph)["paragraph_sha256"], **changes}
            return server.request("/api/analysis-review-history?" + urlencode(query))

        result = read()
        assert result.status == 200 and result.json["schema_version"] == "lixity-passage-history/1"
        assert result.json["match"] == "position"
        assert result.json["reviewed_text"] == "She walks. She waits. She watches."
        assert result.json["current_text"] == "She walks. She pauses. She watches."
        assert "He walked" not in result.body.decode()
        assert [row["revision"] for row in result.json["revisions"]] == [initial]
        assert read(1, base=initial).json["match"] == "exact"
        assert read(start_line=0).status == 400
        assert read(observation_id=initial).status == 400
        assert read(base="f" * 64).status == 409
        assert read(source_sha256=initial).status == 409
        assert read(paragraph_sha256=initial).status == 409
        assert store.review_positions() == positions and source.read_text() == edited
        source.write_text(TEXT)
        assert read().status == 409


@pytest.mark.parametrize(("earlier", "later"), [
    ("Old.\n\nOld.", "New."),
    ("Old.", "New.\n\nNew."),
    ("Old.\n\nAlso changed.", "New.\n\nNow different."),
])
def test_selected_paragraph_history_never_assigns_an_ambiguous_neighbour(project, earlier, later):
    from lixity.analysis_review import passage_history
    from lixity.pipeline import (
        document_paragraph_texts,
        paragraph_identity,
        resolve_document_config,
    )

    source = project / "manuscript.md"
    source.write_text("## A\n\n" + earlier)
    store = ManuscriptStore(project, source)

    def read():
        opened = store.open()
        paragraph = document_paragraph_texts(opened["text"], resolve_document_config(opened["text"], "en")[0])[0]
        return passage_history(store, source_sha256=opened["revision"], start_line=paragraph.start_line,
                               paragraph_sha256=paragraph_identity(paragraph)["paragraph_sha256"])

    empty = read()
    assert empty["state"] == "revision-unavailable" and not empty["revisions"]
    store.save(store.document, empty["current_revision"], uuid4().hex, "## A\n\n" + later)
    result = read()
    assert result["state"] == "anchor-unavailable" and "reviewed_text" not in result


def test_historical_review_verifies_retained_revision_and_lists_unmatched_decisions(project):
    original = review_analysis(project)
    saved = save(project, original)
    item = saved["observations"][0]
    source = project / "manuscript.md"
    store = ManuscriptStore(project, source)
    updated = "## New opening\n\nA bell rang.\n\n" + TEXT
    store.save(store.document, original["source_sha256"], uuid4().hex, updated)
    current = review_analysis(project)
    assert current["unmatched_decisions"] == 1
    assert current["unmatched"][0]["id"] == item["id"]
    assert current["unmatched"][0]["status"] == "kept"
    hist = historical_review(store, item["id"], expected_source_sha256=current["source_sha256"],
                             expected_review_sha256=current["review_sha256"])
    assert hist["state"] == "ready"
    assert hist["reviewed_text"] == TEXT
    assert hist["current_text"] == updated
    assert hist["anchor"]["paragraph_sha256"] == item["paragraph_sha256"]
    with pytest.raises(ResearchConflictError):
        historical_review(store, item["id"], expected_source_sha256=original["source_sha256"],
                          expected_review_sha256=current["review_sha256"])


def test_historical_review_reports_unretained_source(project):
    original = review_analysis(project)
    saved = save(project, original)
    source = project / "manuscript.md"
    source.write_text(TEXT + "\nAn external edit.\n")
    current = review_analysis(project)
    assert historical_review(ManuscriptStore(project, source), saved["observations"][0]["id"],
                             expected_source_sha256=current["source_sha256"],
                             expected_review_sha256=current["review_sha256"]) == {"state": "revision-unavailable"}


def test_later_remains_open_and_changed_is_only_an_author_status(project):
    report = review_analysis(project)
    later = save(project, report, "later")
    assert later["completed"] == 0
    changed = save(project, later, "changed")
    assert changed["completed"] == 1
    assert (project / "manuscript.md").read_text() == TEXT


def test_source_settings_and_concurrent_decisions_invalidate_old_context(project):
    report = review_analysis(project)
    saved = save(project, report)
    with pytest.raises(ResearchConflictError):
        save(project, report)
    (project / "manuscript.md").write_text(TEXT + "\nA new unrelated paragraph.\n")
    stale = review_analysis(project)
    assert stale["observations"][0]["status"] == "stale"
    assert stale["observations"][0]["previous_status"] == "kept"
    previous = stale["observations"][0]["previous_decision"]
    assert previous["source_sha256"] == report["source_sha256"]
    assert previous["analysis_sha256"] == report["analysis_sha256"]
    assert previous["updated_at"]
    assert previous["source_changed"] is True
    assert previous["analysis_changed"] is False
    combined = review_analysis(project, thresholds=replace(FingerprintThresholds(), z_mild=2.7))
    assert combined["observations"][0]["previous_decision"] == {**previous, "analysis_changed": True}
    assert stale["completed"] == 0
    with pytest.raises(ResearchConflictError):
        save(project, saved)
    (project / "manuscript.md").write_text(TEXT)
    settings = review_analysis(project, thresholds=replace(FingerprintThresholds(), z_mild=2.7))
    assert settings["observations"][0]["status"] == "stale"
    assert settings["observations"][0]["previous_decision"] == {
        **previous, "source_changed": False, "analysis_changed": True,
    }


@pytest.mark.parametrize("previous_version", ["tense-review/1", "tense-review/2", "tense-review/3", "tense-review/4"])
def test_marker_policy_changes_invalidate_saved_decisions(project, monkeypatch, previous_version):
    import lixity.analysis_review as review_module

    with monkeypatch.context() as previous_policy:
        previous_policy.setattr(review_module, "_ANALYSIS_POLICY", previous_version)
        previous = review_analysis(project)
        save(project, previous)
    current = review_analysis(project)
    assert current["source_sha256"] == previous["source_sha256"]
    assert current["analysis_sha256"] != previous["analysis_sha256"]
    assert current["observations"][0]["status"] == "stale"
    assert current["observations"][0]["previous_status"] == "kept"


def test_german_default_policy_invalidates_previous_decision_without_rewriting_state(project, monkeypatch):
    import lixity.analysis_review as review_module

    (project / "manuscript.md").write_text(
        "## Eins\n\nSie denkt an den Garten und sie denkt an den Weg. "
        "Sie denkt an das Haus. Sie fand den Garten und sie fand den Weg. "
        "Sie fand auch das Haus.\n")
    (project / "lixity.toml").write_text('manuscript = "manuscript.md"\nlanguage = "de"\n')
    with monkeypatch.context() as old:
        old.setattr(review_module, "_GERMAN_LEXICAL_POLICY", None)
        previous = review_analysis(project)
        save(project, previous)
    state = (project / ".lixity/analysis-review.json").read_bytes()
    current = review_analysis(project)
    assert current["analysis_sha256"] != previous["analysis_sha256"]
    assert current["observations"][0]["status"] == "stale"
    assert current["observations"][0]["previous_status"] == "kept"
    assert (project / ".lixity/analysis-review.json").read_bytes() == state
    with pytest.raises(ResearchConflictError):
        save(project, previous)


@pytest.mark.parametrize("language,patterns", [
    ("en", ""),
    ("de", 'praesens_regex = "present"\npraeteritum_regex = "past"\n'),
])
def test_unaffected_review_context_retains_identity(project, monkeypatch, language, patterns):
    import lixity.analysis_review as review_module

    (project / "lixity.toml").write_text(
        f'manuscript = "manuscript.md"\nlanguage = "{language}"\n' + patterns)
    with monkeypatch.context() as old:
        old.setattr(review_module, "_GERMAN_LEXICAL_POLICY", None)
        previous = review_analysis(project)
    assert review_analysis(project)["analysis_sha256"] == previous["analysis_sha256"]


@pytest.mark.parametrize("patterns", [
    'praesens_regex = "present"\n',
    'praeteritum_regex = "past"\n',
])
def test_german_partial_override_retains_changed_default_policy(project, monkeypatch, patterns):
    import lixity.analysis_review as review_module

    (project / "lixity.toml").write_text(
        'manuscript = "manuscript.md"\nlanguage = "de"\n' + patterns)
    with monkeypatch.context() as old:
        old.setattr(review_module, "_GERMAN_LEXICAL_POLICY", None)
        previous = review_analysis(project)
    assert review_analysis(project)["analysis_sha256"] != previous["analysis_sha256"]


def test_german_contextual_model_does_not_use_lexical_policy(project, monkeypatch):
    import lixity.analysis_review as review_module
    import lixity.grammatical_tense as grammatical_tense

    (project / "lixity.toml").write_text('manuscript = "manuscript.md"\nlanguage = "de"\n')
    monkeypatch.setattr(review_module, "profile_document", lambda *args: ([], []))
    monkeypatch.setattr(grammatical_tense, "model_identity", lambda name: {"model": name})
    with monkeypatch.context() as old:
        old.setattr(review_module, "_GERMAN_LEXICAL_POLICY", None)
        previous = review_analysis(project, tense_model="de_core_news_md")
    assert review_analysis(project, tense_model="de_core_news_md")["analysis_sha256"] == previous["analysis_sha256"]


def test_corrupt_or_foreign_review_state_never_looks_unreviewed(project):
    report = review_analysis(project)
    with pytest.raises(ValueError):
        record_analysis_review(project, "0" * 64, "kept",
            expected_source_sha256=report["source_sha256"], expected_analysis_sha256=report["analysis_sha256"],
            expected_review_sha256=report["review_sha256"])
    save(project, report)
    path = project / ".lixity/analysis-review.json"
    path.write_text('{"schema_version":"unknown","decisions":[]}')
    with pytest.raises(ValueError):
        review_analysis(project)
    with pytest.raises(ValueError):
        review_analysis(project, manuscript="../outside.md")


def test_cli_read_and_guarded_write_share_the_same_state(project, capsys):
    assert main(["analysis-review", "--project", str(project), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    args = ["analysis-review", "--project", str(project), "--json", "--observation",
            report["observations"][0]["id"], "--status", "later",
            "--expected-source-sha256", report["source_sha256"],
            "--expected-analysis-sha256", report["analysis_sha256"],
            "--expected-review-sha256", report["review_sha256"]]
    assert main(args) == 0
    saved = json.loads(capsys.readouterr().out)
    assert saved["observations"][0]["status"] == "later"
    assert main(args) == 1
    assert "changed" in capsys.readouterr().err


def test_registered_edition_review_respects_appendix_and_guarded_save(project, capsys):
    source = project / "translations" / "en.md"
    source.parent.mkdir()
    source.write_text(TEXT + "\n## Notes and Bibliography\n\nHe walks. He waits. He watches. He walked. He waited. He watched.\n")
    (project / "lixity.toml").write_text(
        'manuscript = "manuscript.md"\nlanguage = "de"\nappendix_marker = "## Anmerkungen"\n'
        '[manuscript_editions.translation]\npath = "translations/en.md"\n'
        'title = "Translated novel"\nlanguage = "en"\nappendix_marker = "## Notes and Bibliography"\n',
    )
    assert main(["analysis-review", "--project", str(project), "--manuscript", "translations/en.md", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["language"] == "en"
    assert {observation["chapter_title"] for observation in report["observations"]} == {"First", "Second"}
    saved = save(project, report, manuscript="translations/en.md")
    assert saved["completed"] == 1
    assert review_analysis(project, manuscript="translations/en.md") == saved


@pytest.mark.parametrize("count, wording", [(1, "1 previously saved decision for this manuscript no longer matches"),
                                           (2, "2 previously saved decisions for this manuscript no longer match")])
def test_cli_reports_retained_unmatched_decisions_without_writing(project, capsys, count, wording):
    assert main(["analysis-review", "--project", str(project)]) == 0
    assert "previously saved decision" not in capsys.readouterr().out

    report = review_analysis(project)
    saved = save(project, report)
    if count == 2:
        record_analysis_review(project, saved["observations"][1]["id"], "later",
                               expected_source_sha256=saved["source_sha256"],
                               expected_analysis_sha256=saved["analysis_sha256"],
                               expected_review_sha256=saved["review_sha256"])
    state = project / ".lixity/analysis-review.json"
    original = state.read_bytes()
    (project / "manuscript.md").write_text("## First\n\nShe walks. She waits.\n")
    assert main(["analysis-review", "--project", str(project)]) == 0
    output = capsys.readouterr().out
    assert wording in output
    assert "retained" in output
    assert state.read_bytes() == original

    assert main(["analysis-review", "--project", str(project), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema_version"] == "lixity-analysis-review/1"
    assert report["unmatched_decisions"] == count
    assert report["observations"] == []


def test_renamed_manuscript_does_not_reassign_or_count_other_path_decisions(project):
    report = review_analysis(project)
    saved = save(project, report)
    assert saved["observations"][0]["status"] == "kept"
    state = project / ".lixity/analysis-review.json"
    previous = state.read_bytes()
    (project / "manuscript.md").rename(project / "renamed.md")
    (project / "lixity.toml").write_text('manuscript = "renamed.md"\nlanguage = "en"\n')

    renamed = review_analysis(project)
    assert renamed["source_path"] == "renamed.md"
    assert renamed["unmatched_decisions"] == 0
    assert renamed["observations"][0]["status"] == "unreviewed"
    assert state.read_bytes() == previous
    assert json.loads(previous)["decisions"][0]["source_path"] == "manuscript.md"


def test_native_context_guards_and_static_state_exclusion(project):
    from lixity.server.pdf_context import manuscript_pdf_token
    from lixity.site_export import prepare_site

    handler = make_handler(project, source_input=project / "manuscript.md")
    handler.refresh()
    token = manuscript_pdf_token(str(project / "manuscript.md"), project_root=project,
                                language=handler.language, title=handler.title, thresholds=handler.thresholds)
    with LoopbackServer(handler) as server:
        url = "/api/analysis-review?" + urlencode({"project_token": token})
        response = server.request(url)
        assert response.status == 200, response.body
        report = response.json
        payload = {"project_token": token, "observation_id": report["observations"][0]["id"], "status": "kept",
                   "expected_source_sha256": report["source_sha256"],
                   "expected_analysis_sha256": report["analysis_sha256"],
                   "expected_review_sha256": report["review_sha256"]}
        assert server.request("/api/analysis-review", payload=payload).status == 200
        assert server.request("/api/analysis-review", payload=payload).status == 409
        assert server.request(url, headers={"Origin": "https://other.invalid"}).status == 403
        assert server.request("/api/analysis-review?project_token=wrong").status == 409
        assert server.request("/api/analysis-review", payload={**payload, "text": "not allowed"}).status == 400
        (project / "manuscript.md").write_text(TEXT + "\nChanged source.\n")
        assert server.request(url).status == 409
    bundle = prepare_site(project)
    assert not any("analysis-review.json" in name for name in bundle.files)
    assert b'data-review-capable="false"' in bundle.files["index.html"]
    assert b'data-review-capable="true"' not in bundle.files["index.html"]


def test_manuscript_delta_can_bind_measurements_to_the_review_page(project):
    from lixity.server.pdf_context import manuscript_pdf_token

    source = project / "manuscript.md"
    settings = project / "lixity.toml"
    handler = make_handler(project, source_input=source)
    handler.refresh()

    def review_query():
        token = manuscript_pdf_token(str(source), project_root=project, language=handler.language,
                                    title=handler.title, thresholds=handler.thresholds)
        return "?" + urlencode({"project_token": token})

    with LoopbackServer(handler) as server:
        query = review_query()
        review = server.request("/api/analysis-review" + query)
        assert review.status == 200
        original = server.request("/api/manuscript-delta" + query)
        assert original.status == 200
        settings.write_text(settings.read_text() + 'word_regex = "[A-Z][a-z]+"\n')
        assert server.request("/api/manuscript-delta" + query).status == 409
        assert server.request("/api/manuscript-delta?project_token=").status == 400

        unbound = server.request("/api/manuscript-delta")
        assert unbound.status == 200
        assert unbound.json["current"]["revision"] == review.json["source_sha256"]
        assert unbound.json["current"]["asl"] == 1.0
        assert original.json["current"]["asl"] != unbound.json["current"]["asl"]
        assert server.request("/api/manuscript-delta" + review_query()).json == unbound.json


def test_pending_manuscript_delta_allows_open_and_rechecks_the_review_context(project, monkeypatch):
    from lixity.manuscript_editing import ManuscriptStore
    from lixity.server.pdf_context import manuscript_pdf_token

    source = project / "manuscript.md"
    settings = project / "lixity.toml"
    handler = make_handler(project, source_input=source)
    handler.refresh()
    token = manuscript_pdf_token(str(source), project_root=project, language=handler.language,
                                title=handler.title, thresholds=handler.thresholds)
    measuring, release = Event(), Event()
    measure = ManuscriptStore._measure_snapshot

    def pending_measurement(store, text, config):
        measuring.set()
        assert release.wait(timeout=5)
        return measure(store, text, config)

    monkeypatch.setattr(ManuscriptStore, "_measure_snapshot", pending_measurement)
    with LoopbackServer(handler) as server, ThreadPoolExecutor(max_workers=2) as pool:
        comparison = pool.submit(server.request, "/api/manuscript-delta?" + urlencode({"project_token": token}))
        try:
            assert measuring.wait(timeout=3)
            opened = pool.submit(server.request, "/api/manuscript-edit").result(timeout=2)
            assert opened.status == 200
            assert opened.json["text"] == TEXT
            settings.write_text(settings.read_text() + 'word_regex = "[A-Z][a-z]+"\n')
        finally:
            release.set()
        assert comparison.result(timeout=3).status == 409


@pytest.mark.parametrize("route", ["analysis-review", "manuscript-delta"])
def test_native_analysis_reads_recheck_project_settings_before_response(project, monkeypatch, route):
    from lixity.manuscript_editing import ManuscriptStore
    from lixity.server import routes_analysis_review
    from lixity.server.pdf_context import manuscript_pdf_token

    source = project / "manuscript.md"
    settings = project / "lixity.toml"
    handler = make_handler(project, source_input=source)
    handler.refresh()
    token = manuscript_pdf_token(str(source), project_root=project, language=handler.language,
                                title=handler.title, thresholds=handler.thresholds)
    owner, operation = ((routes_analysis_review, "review_analysis") if route == "analysis-review"
                        else (ManuscriptStore, "delta"))
    measure = getattr(owner, operation)

    def change_settings_during_read(*args, **kwargs):
        result = measure(*args, **kwargs)
        settings.write_text(settings.read_text() + 'word_regex = "[A-Z][a-z]+"\n')
        return result

    monkeypatch.setattr(owner, operation, change_settings_during_read)
    with LoopbackServer(handler) as server:
        response = server.request(f"/api/{route}?" + urlencode({"project_token": token}))
        assert response.status == 409
        assert not response.json["ok"]


@pytest.fixture
def model_project(tmp_path, monkeypatch):
    from lixity import grammatical_tense
    from lixity.grammatical_tense import VerbGroup

    text = "## Test\n\n" + "Sie wippt. Er ging. " * 5 + "\n"
    (tmp_path / "manuscript.md").write_text(text)
    (tmp_path / "lixity.toml").write_text('manuscript = "manuscript.md"\nlanguage = "de"\n')

    def annotated(text, _model):
        return tuple(VerbGroup(((match.start(), match.end()),),
                               "present" if match.group() == "wippt" else "preterite", "indicative", "active")
                     for match in re.finditer(r"wippt|ging", text))

    # Replace only the optional inference/identity boundary. Real profile,
    # observation, guard, route and persistence paths remain under test.
    monkeypatch.setattr(grammatical_tense, "analyze_verbs", annotated)
    monkeypatch.setattr(grammatical_tense, "model_identity", lambda name: {
        "policy": grammatical_tense.POLICY, "model": name, "version": "test-1", "language": "de"})
    return tmp_path


def test_model_override_review_read_and_save_share_exact_analysis(model_project):
    before = files(model_project)
    disk = review_analysis(model_project)
    assert disk["total"] == 0
    selected = {"tense_model": "de_test", "tense_scope": "narration"}
    report = review_analysis(model_project, **selected)
    assert report["total"] == 1
    assert (report["observations"][0]["present_hits"], report["observations"][0]["past_hits"]) == (5, 5)
    assert report["project_settings_sha256"] == disk["project_settings_sha256"]
    assert report["analysis_sha256"] != disk["analysis_sha256"]
    assert files(model_project) == before
    with pytest.raises(ResearchConflictError):
        save(model_project, report)
    with pytest.raises(ResearchConflictError):
        save(model_project, report, tense_model="de_test", tense_scope="all")
    saved = save(model_project, report, **selected)
    assert saved["completed"] == 1
    assert review_analysis(model_project, **selected) == saved
    for path, content in before.items():
        assert (model_project / path).read_bytes() == content


def test_model_override_keeps_before_replace_disk_settings_guard(model_project, monkeypatch):
    from lixity.io import FileUtils

    selected = {"tense_model": "de_test", "tense_scope": "narration"}
    report = review_analysis(model_project, **selected)
    original = FileUtils.atomic_write_bytes_if_changed

    def race(path, content, **kwargs):
        with (model_project / "lixity.toml").open("a") as config:
            config.write('title = "Changed during save"\n')
        return original(path, content, **kwargs)

    monkeypatch.setattr(FileUtils, "atomic_write_bytes_if_changed", race)
    with pytest.raises(ResearchConflictError):
        save(model_project, report, **selected)
    assert not (model_project / ".lixity/analysis-review.json").exists()


def test_cli_model_override_review_read_and_save_agree(model_project, capsys):
    flags = ["analysis-review", "--project", str(model_project), "--json",
             "--tense-model", "de_test", "--tense-scope", "narration"]
    assert main(flags) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["total"] == 1
    assert main([*flags, "--observation", report["observations"][0]["id"], "--status", "kept",
                 "--expected-source-sha256", report["source_sha256"],
                 "--expected-analysis-sha256", report["analysis_sha256"],
                 "--expected-review-sha256", report["review_sha256"]]) == 0
    assert json.loads(capsys.readouterr().out)["completed"] == 1


def test_review_model_flags_complete_in_bash(capsys):
    shell = shutil.which("bash")
    if shell is None:
        pytest.skip("Bash is not installed")
    assert main(["completion", "bash"]) == 0
    script = capsys.readouterr().out
    probe = ('\nCOMP_WORDS=(lixity analysis-review --tense-); COMP_CWORD=2; '
             '_lixity_complete; printf "%s\\n" "${COMPREPLY[@]}"\n')
    # Only generated product completion and the literal probe reach Bash.
    result = subprocess.run([shell], input=script + probe, capture_output=True, text=True, check=True)  # noqa: S603
    assert set(result.stdout.splitlines()) == {"--tense-model", "--tense-scope"}


def test_native_model_override_survives_review_and_reopen(model_project):
    from lixity.server.pdf_context import manuscript_pdf_token

    before = files(model_project)
    handler = make_handler(model_project, source_input=model_project / "manuscript.md", language="de",
                           project_open_overrides={"tense_model": "de_test", "tense_scope": "narration"})
    handler.refresh()
    assert handler.dashboard_info["flagged"] == 1
    token = manuscript_pdf_token(str(model_project / "manuscript.md"), project_root=model_project,
                                language=handler.language, title=handler.title, thresholds=handler.thresholds)
    with LoopbackServer(handler) as server:
        url = "/api/analysis-review?" + urlencode({"project_token": token})
        response = server.request(url)
        assert response.status == 200, response.body
        report = response.json
        assert report["total"] == 1
        payload = {"project_token": token, "observation_id": report["observations"][0]["id"], "status": "kept",
                   "expected_source_sha256": report["source_sha256"],
                   "expected_analysis_sha256": report["analysis_sha256"],
                   "expected_review_sha256": report["review_sha256"]}
        assert server.request("/api/analysis-review", payload=payload).status == 200
        reopened = server.request("/api/project-open", payload={"path": str(model_project)})
        assert reopened.status == 200, reopened.body
        assert handler.dashboard_info["flagged"] == 1
        assert server.request(url).json["completed"] == 1
    for path, content in before.items():
        assert (model_project / path).read_bytes() == content


def test_new_workspace_does_not_inherit_grammatical_override(model_project):
    from lixity.server.pdf_context import manuscript_pdf_token
    from lixity.server.workspaces import WorkspaceRegistry

    handler = make_handler(model_project, source_input=model_project / "manuscript.md", language="de",
                           project_open_overrides={"tense_model": "de_test", "tense_scope": "narration"})
    registry = WorkspaceRegistry(handler)
    assert registry.default.dashboard_info["flagged"] == 1
    token = manuscript_pdf_token(str(model_project / "manuscript.md"), project_root=model_project,
                                language=handler.language, title=handler.title, thresholds=handler.thresholds)
    with LoopbackServer(handler) as server:
        server._server.workspaces = registry
        opened = server.request("/api/project-open", payload={"path": str(model_project)})
        assert opened.status == 200, opened.body
        workspace = opened.json["workspace_url"]
        query = "api/analysis-review?" + urlencode({"project_token": token})
        assert server.request(workspace + query).json["total"] == 0
        default = registry.default.api_base.removesuffix("api")
        assert server.request(default + query).json["total"] == 1
        registry.close(workspace.split("/")[2])
        assert server.request(workspace + query).status == 410


def test_reapplying_view_settings_preserves_grammar_and_source_bytes(model_project):
    before = files(model_project)
    handler = make_handler(model_project, source_input=model_project / "manuscript.md", language="de",
                           project_open_overrides={"tense_model": "de_test", "tense_scope": "narration"})
    handler.refresh()
    assert handler.dashboard_info["flagged"] == 1
    with LoopbackServer(handler) as server:
        applied = server.request("/api/settings", payload={"z_mild": 2.6})
        assert applied.status == 200, applied.body
        assert handler.dashboard_info["flagged"] == 1
        first = handler.dashboard_html
        reapplied = server.request("/api/settings", payload={"z_mild": 2.6})
        assert reapplied.status == 200, reapplied.body
        assert handler.dashboard_html == first
    assert files(model_project) == before


@pytest.mark.parametrize("pattern", ['praesens_regex = "custom"', 'praeteritum_regex = "custom"'])
def test_spanish_review_identity_changes_only_for_default_lexical_analysis(project, monkeypatch, pattern):
    import lixity.analysis_review as review_module
    from lixity.analysis_review import review_analysis

    settings = project / "lixity.toml"
    settings.write_text('manuscript = "manuscript.md"\nlanguage = "es"\n')
    with monkeypatch.context() as old:
        old.setattr(review_module, "_SPANISH_LEXICAL_POLICY", None)
        previous = review_analysis(project)
    assert review_analysis(project)["analysis_sha256"] != previous["analysis_sha256"]

    settings.write_text('manuscript = "manuscript.md"\nlanguage = "es"\n' + pattern + "\n")
    with monkeypatch.context() as old:
        old.setattr(review_module, "_SPANISH_LEXICAL_POLICY", None)
        previous = review_analysis(project)
    assert review_analysis(project)["analysis_sha256"] == previous["analysis_sha256"]


def test_spanish_contextual_model_does_not_use_lexical_policy(project, monkeypatch):
    import lixity.analysis_review as review_module
    import lixity.grammatical_tense as grammatical_tense

    (project / "lixity.toml").write_text('manuscript = "manuscript.md"\nlanguage = "es"\n')
    monkeypatch.setattr(review_module, "profile_document", lambda *args: ([], []))
    monkeypatch.setattr(grammatical_tense, "model_identity", lambda name: {"model": name})
    with monkeypatch.context() as old:
        old.setattr(review_module, "_SPANISH_LEXICAL_POLICY", None)
        previous = review_analysis(project, tense_model="es_test")
    assert review_analysis(project, tense_model="es_test")["analysis_sha256"] == previous["analysis_sha256"]



def test_spanish_default_policy_marks_saved_decision_stale_without_rewriting_it(project, monkeypatch):
    import lixity.analysis_review as review_module

    (project / "manuscript.md").write_text(
        "## Uno\n\nElla vive. Ella tiene tiempo. Él vive. "
        "Ella habló. Él habló. Ella habló.\n"
    )
    (project / "lixity.toml").write_text('manuscript = "manuscript.md"\nlanguage = "es"\n')
    with monkeypatch.context() as old:
        old.setattr(review_module, "_SPANISH_LEXICAL_POLICY", None)
        previous = review_analysis(project)
        save(project, previous)
    state = (project / ".lixity/analysis-review.json").read_bytes()
    current = review_analysis(project)
    assert current["observations"][0]["status"] == "stale"
    assert current["observations"][0]["previous_status"] == "kept"
    assert (project / ".lixity/analysis-review.json").read_bytes() == state
    with pytest.raises(ResearchConflictError):
        save(project, previous)


@pytest.mark.parametrize(("layer", "quote"), [("passive", "was opened"), ("echo", "lantern")])
def test_passage_decision_matches_reader_evidence_and_retained_source(project, layer, quote):
    from lixity.analysis_review import PassageReviewScope
    from lixity.pipeline import analyze_document, resolve_document_config
    from lixity.server.pdf_context import manuscript_pdf_token

    source = project / "manuscript.md"
    original = "## Garden\n\n😀 The **lantern** was opened by the keeper. The lantern fell.\n"
    source.write_text(original)
    config, _ = resolve_document_config(original)
    analysis = analyze_document(original, config, FingerprintThresholds(), include_evidence=True)
    evidence = analysis.evidence[0]
    scope = PassageReviewScope(layer=layer, start_line=3, paragraph_sha256=evidence["paragraph_sha256"])
    handler = make_handler(project, source_input=source)
    handler.refresh()
    token = manuscript_pdf_token(str(source), project_root=project, language=handler.language,
                                 title=handler.title, thresholds=handler.thresholds)
    with LoopbackServer(handler) as server:
        url = "/api/analysis-review?" + urlencode({"project_token": token, **scope.model_dump()})
        response = server.request(url)
        assert response.status == 200, response.body
        report = response.json
        assert report["schema_version"] == "lixity-passage-review/1"
        spans = evidence["layers"][layer]["spans"]
        assert [(row["start"], row["end"]) for row in report["observations"]] == [
            (span["start"], span["end"]) for span in spans
        ]
        first = report["observations"][0]
        assert analysis.paragraphs[0].text[first["start"]:first["end"]] == quote
        payload = {"project_token": token, "scope": scope.model_dump(), "observation_id": first["id"], "status": "later",
                   "expected_source_sha256": report["source_sha256"], "expected_analysis_sha256": report["analysis_sha256"],
                   "expected_review_sha256": report["review_sha256"]}
        saved = server.request("/api/analysis-review", payload=payload)
        assert saved.status == 200, saved.body
        assert saved.json["observations"][0]["status"] == "later"
        assert server.request("/api/analysis-review", payload=payload).status == 409
        assert server.request("/api/analysis-review", payload={
            **payload, "expected_review_sha256": saved.json["review_sha256"],
            "scope": {**scope.model_dump(), "layer": "passive" if layer == "echo" else "echo"},
        }).status == 400
        tense_report = review_analysis(project)
        assert tense_report["unmatched_decisions"] == 0
        assert [row["id"] for row in tense_report["deferred_passages"]] == [first["id"]]
        assert tense_report["deferred_passages"][0]["analysis_changed"] is False
        assert source.read_text() == original
    store = ManuscriptStore(project, source)
    updated = original + "\nThe garden fell quiet.\n"
    store.save(store.document, report["source_sha256"], uuid4().hex, updated)
    current = review_analysis(project, scope=scope)
    assert current["observations"][0]["status"] == "stale"
    assert review_analysis(project)["deferred_passages"][0]["source_changed"] is True
    history = historical_review(store, first["id"], expected_source_sha256=current["source_sha256"],
                                expected_review_sha256=current["review_sha256"])
    assert history["state"] == "ready"
    assert history["reviewed_text"] == original
    assert history["anchor"]["start"] == first["start"]


@pytest.mark.parametrize("old_policy", [None, "en-tense-review/verb-groups-and-order-1"])
def test_english_rule_revision_marks_saved_decision_stale_without_rewriting_it(project, monkeypatch, old_policy):
    import lixity.analysis_review as review_module

    with monkeypatch.context() as old:
        old.setattr(review_module, "_ENGLISH_REVIEW_POLICY", old_policy)
        prior = review_analysis(project)
        save(project, prior)
    before = files(project)
    fresh = review_analysis(project)
    assert fresh["analysis_sha256"] != prior["analysis_sha256"]
    assert fresh["observations"][0]["status"] == "stale"
    assert fresh["observations"][0]["previous_status"] == "kept"
    assert files(project) == before


def test_direction_rule_rechecks_custom_tense_decisions_but_preserves_passage_identity(project, monkeypatch):
    import lixity.analysis_review as review_module

    (project / "lixity.toml").write_text(
        'manuscript = "manuscript.md"\nlanguage = "en"\n'
        'praesens_regex = "walks|waits|watches"\npraeteritum_regex = "walked|waited|watched"\n'
    )
    with monkeypatch.context() as old:
        old.setattr(review_module, "_DIRECTION_POLICY", None)
        previous = review_analysis(project)
        save(project, previous)
        first = previous["observations"][0]
        scope = review_module.PassageReviewScope(layer="echo", start_line=first["start_line"],
                                                 paragraph_sha256=first["paragraph_sha256"])
        passage = review_analysis(project, scope=scope)
    before = files(project)
    assert review_analysis(project)["observations"][0]["status"] == "stale"
    assert review_analysis(project, scope=scope)["analysis_sha256"] == passage["analysis_sha256"]
    assert files(project) == before


@pytest.mark.parametrize("language", ["en", "de", "nl", "es", "pt", "fr", "it"])
@pytest.mark.parametrize("pattern", ["", 'praesens_regex = "own"', 'praeteritum_regex = "own"'])
def test_finite_anchor_policy_invalidates_only_default_lexical_tense_reviews(project, monkeypatch, language, pattern):
    import lixity.analysis_review as review_module

    (project / "lixity.toml").write_text(f'manuscript = "manuscript.md"\nlanguage = "{language}"\n{pattern}\n')
    with monkeypatch.context() as old:
        old.setattr(review_module, "_LEXICAL_ANCHOR_POLICY", None)
        previous = review_module.review_analysis(project)
    changed = review_module.review_analysis(project)["analysis_sha256"] != previous["analysis_sha256"]
    assert changed == (not pattern)


def test_hiding_a_frequent_word_preserves_reviewed_evidence(project):
    saved = save(project, review_analysis(project))
    with (project / "lixity.toml").open("a") as settings:
        settings.write('[frequent_word_exclusions]\nen = ["walks"]\n')
    current = review_analysis(project)
    assert current["analysis_sha256"] == saved["analysis_sha256"]
    assert current["observations"][0]["status"] == "kept"
    assert current["completed"] == 1


@pytest.mark.parametrize(("language", "model", "changed"), [
    ("de", None, True), ("de", "de_test", False), ("en", None, False), ("en", "en_test", True),
])
def test_boundary_and_component_policy_rechecks_only_affected_tense_reviews(
    project, monkeypatch, language, model, changed,
):
    from lixity import analysis_review as review
    from lixity import grammatical_tense

    # Isolate method identity from changes to the measured values.
    monkeypatch.setattr(grammatical_tense, "model_identity", lambda model: {"model": model})
    monkeypatch.setattr(grammatical_tense, "analyze_verbs", lambda *_: ())
    args = {"language": language, "tense_model": model}
    with monkeypatch.context() as old:
        old.setattr(review, "_GERMAN_ANCHOR_POLICY", review._LEXICAL_ANCHOR_POLICY)
        old.setattr(review, "_ENGLISH_GRAMMAR_REVIEW_POLICY", review._ENGLISH_REVIEW_POLICY)
        prior = review_analysis(project, **args)
    assert (review_analysis(project, **args)["analysis_sha256"] != prior["analysis_sha256"]) is changed
