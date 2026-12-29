"""Explicit manuscript selections retain only reviewed quotes and exact claim pins."""

import contextlib
import hashlib
import io
import json
from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from lixity.pipeline import profile_document, resolve_document_config
from lixity.research import api, cli
from lixity.research.manuscript import ManuscriptLinkExistsError, manuscript_links_data
from lixity.research.models import Head, Manifest, Reference, Tombstone
from lixity.research.repository import (
    Repository,
    ResearchConflictError,
    ResearchError,
    digest,
    encode,
)
from lixity.style_fingerprint import FingerprintThresholds
from tests.research_support import research_parser
from tests.research_support import revise_record as revise


@pytest.fixture
def manuscript_archive(tmp_path):
    project = tmp_path / "project"
    api.init(project, title="Synthetic manuscript archive")
    dossier = api.create_dossier(project, "Reading room", "Synthetic research notes.")["dossier_id"]
    claim = api.create_claim(project, title="Room", statement="The room was open.", dossier_id=dossier)["claim_id"]
    manuscript = project / "draft.md"
    # Binary writing keeps the fixture bytes identical on every platform; a
    # text-mode write would translate LF on Windows and break byte-level checks.
    content = "## Chapter One\n\nThe **reading room** was open. 🦉 A visitor arrived.\n"
    manuscript.write_bytes(content.encode("utf-8"))
    return project, manuscript, claim, dossier


def selection(quote="🦉 A visitor arrived."):
    paragraph = "The reading room was open. 🦉 A visitor arrived."
    start = paragraph.index(quote)
    return {"start_line": 3, "end_line": 3, "paragraph_sha256": hashlib.sha256(paragraph.encode()).hexdigest(),
            "start": start, "end": start + len(quote), "quote": quote}


def save_link(archive, **overrides):
    project, manuscript, claim, _ = archive
    snapshot = Repository(project).snapshot()
    values = {"claim_revision": 1, "selection": selection(), "expected_project_id": snapshot.project.id,
              "expected_snapshot": snapshot.digest, "expected_source_sha256": digest(manuscript.read_bytes()),
              "allow_retention": True}
    values.update(overrides)
    return api.link_manuscript_claim(project, manuscript, claim, **values)


def accepted_bytes(project):
    return {path.relative_to(project).as_posix(): path.read_bytes()
            for path in (project / "research").rglob("*") if path.is_file()}


def shift_and_edit_paragraph(manuscript):
    text = manuscript.read_text(encoding="utf-8").replace("was open.", "was open until dawn.")
    manuscript.write_text("Extra paragraph.\n\n" + text, encoding="utf-8")


def test_language_variants_share_claim_and_dossier_but_review_each_anchor(manuscript_archive):
    project, english, claim, dossier = manuscript_archive
    german = project / "fassung-de.md"
    sentence = "Der Lesesaal war geöffnet."
    german.write_text(f"## Kapitel eins\n\n{sentence}\n", encoding="utf-8")
    save_link(manuscript_archive)
    save_link((project, german, claim, dossier), selection={
        "start_line": 3, "end_line": 3, "start": 0, "end": len(sentence),
        "quote": sentence, "paragraph_sha256": digest(sentence.encode()),
    })

    for manuscript in (english, german):
        report = api.review_manuscript_links(project, manuscript, include_context=True)
        link, = report["links"]
        assert link["claim_id"] == claim and link["anchor_state"] == "resolved"
        group, = report["passage_context"]["paragraphs"][0]["groups"]
        assert group["dossier"]["current"]["id"] == dossier

    english.write_text("## Chapter One\n\nThe room was closed.\n", encoding="utf-8")
    assert api.review_manuscript_links(project, english)["links"][0]["review_needed"]
    assert not api.review_manuscript_links(project, german)["links"][0]["review_needed"]


def test_passage_context_groups_current_records_and_preserves_each_historical_pin(manuscript_archive):
    project, manuscript, claim, dossier = manuscript_archive
    save_link(manuscript_archive)
    revise(project, "dossier", dossier, changes={"title": "Second room"})
    other = api.create_claim(project, title="Second claim", statement="Another reading.", dossier_id=dossier)["claim_id"]
    save_link((project, manuscript, other, dossier))
    revise(project, "dossier", dossier, changes={"title": "Current room"})
    revise(project, "claim", claim, changes={"title": "Current claim"})
    api.record_decision(project, title="Review the room", rationale="Synthetic choice.", dossier_ids=[dossier])
    before = accepted_bytes(project)
    report = api.review_manuscript_links(project, manuscript, include_context=True)
    context = report["passage_context"]
    assert context["schema_version"] == "research-passage-context-local/1"
    paragraph = context["paragraphs"][0]
    assert (paragraph["start_line"], paragraph["end_line"], paragraph["paragraph_sha256"]) == (
        3, 3, selection()["paragraph_sha256"])
    assert (paragraph["state"], paragraph["total"], paragraph["shown"]) == ("ready", 2, 2)
    assert len(paragraph["groups"]) == 1
    group = paragraph["groups"][0]
    assert group["dossier"]["current"] == {"id": dossier, "title": "Current room", "revision": 3}
    assert [pin["revision"] for pin in group["dossier"]["pins"]] == [1, 2]
    assert [(item["versions"][0]["pinned"]["revision"], item["versions"][0]["dossier_revision"]) for item in group["claims"]] == [(1, 1), (1, 2)]
    assert group["claims"][0]["current"]["title"] == "Current claim"
    assert group["claims"][0]["versions"][0]["associations"][0]["anchor"]["quote"] == "🦉 A visitor arrived."
    assert [decision["title"] for decision in group["decisions"]] == ["Review the room"]
    assert "body" not in group["dossier"]["current"]
    assert accepted_bytes(project) == before


def test_passage_context_bounds_links_and_follows_exact_passage(manuscript_archive):
    project, manuscript, claim, _dossier = manuscript_archive
    for quote in ("The", "reading", "room", "was", "open", "🦉", "visitor"):
        save_link(manuscript_archive, selection=selection(quote))
    report = api.review_manuscript_links(project, manuscript, include_context=True)
    paragraph = report["passage_context"]["paragraphs"][0]
    assert (paragraph["total"], paragraph["shown"]) == (7, 5)
    group = paragraph["groups"][0]
    assert len(group["claims"]) == 1 and group["claims"][0]["versions"][0]["pinned"]["id"] == claim
    assert len(group["claims"][0]["versions"][0]["associations"]) == 5
    manuscript.write_bytes(b"\n\n" + manuscript.read_bytes())
    shifted = api.review_manuscript_links(project, manuscript, include_context=True)
    assert shifted["links"] and all(row["anchor_state"] == "resolved" for row in shifted["links"])
    live, = shifted["passage_context"]["paragraphs"]
    assert (live["start_line"], live["total"], live["shown"]) == (5, 7, 5)


def test_passage_context_is_opt_in_and_empty_or_missing_sources_are_explicit(manuscript_archive):
    project, manuscript, _claim, _dossier = manuscript_archive
    assert "passage_context" not in api.review_manuscript_links(project, manuscript)
    assert api.review_manuscript_links(project, manuscript, include_context=True)["passage_context"]["paragraphs"] == []
    save_link(manuscript_archive)
    manuscript.unlink()
    result = api.review_manuscript_links(project, manuscript, include_context=True)
    assert result["source_state"] == "missing"
    assert result["passage_context"]["paragraphs"] == []


@pytest.mark.parametrize("kind", ["claim", "dossier"])
def test_passage_context_withdrawal_is_unavailable_not_empty(manuscript_archive, kind):
    project, manuscript, claim, dossier = manuscript_archive
    save_link(manuscript_archive)
    repository = Repository(project)
    snapshot = repository.snapshot()
    target = claim if kind == "claim" else dossier
    withdrawn = Tombstone(**api.envelope(snapshot.project.id, "synthetic-author"),
                          target_kind=kind, target_ref=Reference(id=target, revision=1),
                          operation="withdraw", reason="Synthetic context withdrawal")
    repository.commit([withdrawn], {}, snapshot)
    before = accepted_bytes(project)
    paragraph = api.review_manuscript_links(project, manuscript, include_context=True)["passage_context"]["paragraphs"][0]
    assert paragraph["state"] == "unavailable" and paragraph["total"] == 1
    assert paragraph["shown"] == 0 and paragraph["groups"] == []
    assert accepted_bytes(project) == before


def test_passage_context_uses_one_archive_snapshot(manuscript_archive, monkeypatch):
    project, manuscript, _claim, _dossier = manuscript_archive
    save_link(manuscript_archive)
    original = Repository.snapshot
    reads = 0

    def observed(repository, *, kinds=None):
        nonlocal reads
        reads += 1
        assert kinds == {"claim", "dossier", "manuscript_claim_link", "decision", "decision_acknowledgement"}
        return original(repository, kinds=kinds)

    monkeypatch.setattr(Repository, "snapshot", observed)
    result = api.review_manuscript_links(project, manuscript, include_context=True, verify_entire_archive=False)
    assert reads == 1
    assert result["passage_context"]["paragraphs"][0]["groups"][0]["claims"][0]["versions"][0]["pinned"]["title"] == "Room"


def test_passage_context_shows_each_current_claim_once_for_distinct_historical_versions(manuscript_archive):
    project, manuscript, claim, _dossier = manuscript_archive
    save_link(manuscript_archive)
    revise(project, "claim", claim, {"title": "Second claim version"})
    save_link(manuscript_archive, claim_revision=2, selection=selection("reading room"))
    revise(project, "claim", claim, {"title": "Current claim version"})
    paragraph = api.review_manuscript_links(project, manuscript, include_context=True)["passage_context"]["paragraphs"][0]
    claims = paragraph["groups"][0]["claims"]
    assert len(claims) == 1
    assert claims[0]["current"]["title"] == "Current claim version"
    assert [version["pinned"]["revision"] for version in claims[0]["versions"]] == [1, 2]
    assert [version["associations"][0]["anchor"]["quote"] for version in claims[0]["versions"]] == [
        "🦉 A visitor arrived.", "reading room"]


def test_identical_active_link_is_rejected_without_an_archive_write(manuscript_archive):
    project, _manuscript, _claim, _dossier = manuscript_archive
    original = save_link(manuscript_archive)
    before = accepted_bytes(project)
    with pytest.raises(ResearchConflictError, match=r"already.*active") as error:
        save_link(manuscript_archive)
    assert original["link_id"] in str(error.value)
    assert accepted_bytes(project) == before


def test_quote_aliases_share_the_existing_cli_destinations():
    parser = research_parser()
    assert parser.parse_args(["find-anchor", "--project", ".", "draft.md", "--quote", "Room"]).query == "Room"
    assert parser.parse_args(["reconcile-manuscript", "--project", ".", "draft.md", "--quote", "Room"]).new_quote == "Room"


@pytest.mark.parametrize("location", ["other-file", "other-paragraph"])
def test_identical_wording_in_distinct_occurrences_can_be_linked(manuscript_archive, location):
    project, manuscript, claim, dossier = manuscript_archive
    first = save_link(manuscript_archive)
    if location == "other-file":
        other = project / "second.md"
        other.write_bytes(manuscript.read_bytes())
        second = save_link((project, other, claim, dossier))
    else:
        manuscript.write_bytes(manuscript.read_bytes() + b"\nThe **reading room** was open. " +
                               "🦉 A visitor arrived.\n".encode())
        second = save_link(manuscript_archive, selection={**selection(), "start_line": 5, "end_line": 5})
    assert first["link_id"] != second["link_id"]


def test_review_derives_current_chapter_without_revising_the_archive(manuscript_archive):
    project, manuscript, _claim, _dossier = manuscript_archive
    save_link(manuscript_archive)
    before = accepted_bytes(project)
    row = api.review_manuscript_links(project, manuscript)["links"][0]
    assert (row["resolved_chapter_num"], row["resolved_chapter_title"]) == (1, "Chapter One")
    from lixity.research.presentation import manuscript_report
    rendered = manuscript_report("review-manuscript", api.review_manuscript_links(project, manuscript), table=False)
    assert "Current chapter" in rendered and "Chapter One" in rendered
    manuscript.write_text("## Chapter One\n\nAn empty room.\n\n## Chapter Two\n\n"
                          "The **reading room** was open. 🦉 A visitor arrived.\n", encoding="utf-8")
    row = api.review_manuscript_links(project, manuscript)["links"][0]
    assert row["anchor_state"] == "resolved"
    assert row["flags"] == ["source_changed", "chapter_changed"]
    assert row["review_needed"] and row["anchor"]["chapter_title"] == "Chapter One"
    assert (row["resolved_chapter_num"], row["resolved_chapter_title"]) == (2, "Chapter Two")
    manuscript.write_text(manuscript.read_text(encoding="utf-8") +
                          "\n## Chapter Three\n\nThe **reading room** was open. 🦉 A visitor arrived.\n",
                          encoding="utf-8")
    row = api.review_manuscript_links(project, manuscript)["links"][0]
    assert row["anchor_state"] == "ambiguous"
    assert row["resolved_chapter_num"] is None and row["resolved_chapter_title"] is None
    assert accepted_bytes(project) == before


def test_chapter_warning_tracks_the_heading_until_explicit_confirmation(manuscript_archive):
    project, manuscript, claim, _ = manuscript_archive
    sentence = "Der Beleg lag im Handschuhfach."
    manuscript.write_text(f"## Dienstag\n\n{sentence}\n\n## Mittwoch\n\nAm Kai.\n", encoding="utf-8")
    saved = save_link(manuscript_archive, selection={
        "quote": sentence, "start": 0, "end": len(sentence), "paragraph_sha256": digest(sentence.encode()),
        "start_line": 3, "end_line": 3,
    })
    manuscript.write_text("## Montag\n\nAm Kai.\n\n" + manuscript.read_text(encoding="utf-8"), encoding="utf-8")
    shifted = api.review_manuscript_links(project, manuscript)
    assert shifted["links"][0]["resolved_chapter_num"] == 2 and shifted["review_needed_count"] == 0

    manuscript.write_text(f"## Dienstag\n\nAm Kai.\n\n## Mittwoch\n\n{sentence}\n", encoding="utf-8")
    report = api.review_manuscript_links(project, manuscript, include_context=True)
    assert report["review_needed_count"] == 1
    row, = report["links"]
    assert row["anchor_state"] == "resolved" and row["resolved_chapter_title"] == "Mittwoch"
    version = report["passage_context"]["paragraphs"][0]["groups"][0]["claims"][0]["versions"][0]
    assert "chapter_changed" in version["associations"][0]["flags"]
    result = api.reanchor_manuscript_link(
        project, manuscript, saved["link_id"], expected_revision=1, expected_project_id=report["project_id"],
        expected_snapshot=report["snapshot"], expected_source_sha256=report["current_source_sha256"],
    )
    assert result["record"]["claim_ref"] == {"id": claim, "revision": 1}
    assert result["record"]["anchor"]["chapter_title"] == "Mittwoch"
    original = api.get_record(project, "manuscript_claim_link", saved["link_id"], revision=1)["record"]
    assert original["anchor"]["chapter_title"] == "Dienstag"
    assert original["anchor"]["paragraph_sha256"] == result["record"]["anchor"]["paragraph_sha256"]
    assert api.review_manuscript_links(project, manuscript)["review_needed_count"] == 0
    assert api.audit(project)["ok"]


def test_older_anchor_stores_no_invented_context_and_can_confirm_current_chapter(manuscript_archive):
    from lixity.research.models import ManuscriptClaimLink

    project, manuscript, claim, _ = manuscript_archive
    repository = Repository(project)
    before = repository.snapshot()
    link = ManuscriptClaimLink.model_validate({
        **api.envelope(before.project.id, "local-author"), "claim_ref": {"id": claim, "revision": 1},
        "anchor": {**selection(), "source_path": "draft.md", "source_sha256": digest(manuscript.read_bytes()),
                   "retention_confirmed": True},
    })
    assert b"chapter_title" not in encode(link)
    repository.commit([link], {}, before)
    report = api.review_manuscript_links(project, manuscript)
    assert "chapter_title" not in report["links"][0]["anchor"]
    assert report["review_needed_count"] == 0
    result = api.reanchor_manuscript_link(
        project, manuscript, link.id, expected_revision=1, expected_project_id=report["project_id"],
        expected_snapshot=report["snapshot"], expected_source_sha256=report["current_source_sha256"],
    )
    assert result["record"]["anchor"]["chapter_title"] == "Chapter One"
    assert api.audit(project)["ok"]


@pytest.mark.parametrize("target_kind,expected", [("claim", True), ("source", False)])
def test_manuscript_link_availability_uses_indexed_claim_lifecycle(manuscript_archive, target_kind, expected):
    project, _manuscript, claim, _dossier = manuscript_archive
    save_link(manuscript_archive)
    repository = Repository(project)
    snapshot = repository.snapshot()
    tombstone = Tombstone(**api.envelope(snapshot.project.id, "synthetic-author"),
                          target_kind=target_kind, target_ref=Reference(id=claim, revision=2),
                          operation="withdraw", reason="Synthetic availability review")
    snapshot = repository.commit([tombstone], {}, snapshot)

    class CountedRecords(dict):
        scans = 0

        def values(self):
            self.scans += 1
            return super().values()

    records = CountedRecords(snapshot.records)
    snapshot = replace(snapshot, records=records)
    records.scans = 0
    result = manuscript_links_data(snapshot)
    assert result["links"][0]["claim_withdrawn"] is expected
    assert result["links"][0]["review_needed"] is expected
    assert records.scans == 1


def test_save_preserves_old_records_and_retains_only_selected_quote(manuscript_archive):
    project, manuscript, claim, _ = manuscript_archive
    repository = Repository(project)
    before = repository.snapshot()
    records = {entry.ref: repository.record_path(entry).read_bytes() for entry in before.manifest.entries}
    result = save_link(manuscript_archive)
    assert result["schema_version"] == "research-manuscript-link-local/1"
    assert result["project_id"] == before.project.id
    after = repository.snapshot()
    assert after.manifest.schema_version == "research-manifest-local/7"
    record = after.records[result["link_id"]]
    assert record.schema_version == "research-local/7"
    assert record.kind == "manuscript_claim_link"
    assert record.claim_ref == Reference(id=claim, revision=1)
    assert record.anchor.source_path == "draft.md"
    assert record.anchor.source_sha256 == digest(manuscript.read_bytes())
    assert record.anchor.quote == "🦉 A visitor arrived."
    assert record.anchor.offset_unit == "unicode_codepoint" and record.anchor.retention_confirmed
    assert record.anchor.selector_version == "paragraph-profile-text/1"
    assert "The reading room was open." not in encode(record).decode()
    assert not (project / "research" / "blobs").exists()
    for entry in before.manifest.entries:
        assert repository.record_path(entry).read_bytes() == records[entry.ref]
    assert api.audit(project)["ok"]


def test_shared_paragraph_identity_matches_rendered_profile_text(manuscript_archive):
    from lixity.pipeline import paragraph_identity

    _, manuscript, _, _ = manuscript_archive
    text = manuscript.read_text(encoding="utf-8")
    config, _ = resolve_document_config(text)
    paragraphs, _ = profile_document(text, config, FingerprintThresholds())
    assert paragraph_identity(paragraphs[0]) == {key: selection()[key]
                                                for key in ("start_line", "end_line", "paragraph_sha256")}


@pytest.mark.parametrize("manifest_version", range(1, 7))
def test_reads_and_review_do_not_upgrade_supported_archives(manuscript_archive, manifest_version):
    project, manuscript, _, _ = manuscript_archive
    repository = Repository(project)
    old = repository.snapshot()
    manifest = Manifest(schema_version=f"research-manifest-local/{manifest_version}",
                        project_id=old.project.id, generation=old.manifest.generation + 1,
                        parent=old.digest, entries=old.manifest.entries)
    content = encode(manifest)
    repository.write_manifest(digest(content), content)
    (repository.data / "HEAD.json").write_bytes(encode(Head(sha256=digest(content))))
    before = accepted_bytes(project)
    assert api.list_manuscript_links(project)["links"] == []
    assert api.review_manuscript_links(project, manuscript)["links"] == []
    assert accepted_bytes(project) == before


@pytest.mark.parametrize("changes", [
    {"allow_retention": False},
    {"allow_retention": 1},
    {"expected_project_id": f"urn:uuid:{uuid4()}"},
    {"expected_snapshot": "0" * 64},
    {"expected_source_sha256": "0" * 64},
    {"claim_revision": 2},
    {"selection": {**selection(), "paragraph_sha256": "0" * 64}},
    {"selection": {**selection(), "quote": "A fabricated selection."}},
    {"selection": {**selection(), "end_line": 4}},
    {"selection": {**selection(), "start": True}},
    {"selection": {**selection(), "start": selection()["start"] + 1, "end": selection()["end"] + 1}},
    {"selection": {**selection(), "offset_unit": "utf16"}},
])
def test_invalid_or_stale_save_never_retains_text_or_upgrades(manuscript_archive, changes):
    project, _, _, _ = manuscript_archive
    before = accepted_bytes(project)
    with pytest.raises(ResearchError):
        save_link(manuscript_archive, **changes)
    assert accepted_bytes(project) == before


def test_changed_claim_requires_current_review_before_initial_save(manuscript_archive):
    project, _, claim, _ = manuscript_archive
    revise(project, "claim", claim, {"statement": "The room may have been open."})
    before = accepted_bytes(project)
    with pytest.raises(ResearchConflictError, match="Claim revision changed"):
        save_link(manuscript_archive)
    assert accepted_bytes(project) == before


def test_save_rejects_utf16_offsets_after_non_bmp_character(manuscript_archive):
    selected = selection("A visitor arrived.")
    assert selected["start"] != len("The reading room was open. 🦉 ".encode("utf-16-le")) // 2
    shifted = {**selected, "start": selected["start"] + 1, "end": selected["end"] + 1}
    with pytest.raises(ResearchError):
        save_link(manuscript_archive, selection=shifted)
    saved = save_link(manuscript_archive, selection=selected)
    assert saved["record"]["anchor"]["quote"] == "A visitor arrived."


@pytest.mark.parametrize("escape", ["../outside.md", "/outside.md", "linked.md"])
def test_save_refuses_paths_outside_explicit_project(manuscript_archive, tmp_path, escape):
    project, _, claim, dossier = manuscript_archive
    outside = tmp_path / "outside.md"
    outside.write_text("## Chapter One\n\nThe **reading room** was open. 🦉 A visitor arrived.\n", encoding="utf-8")
    if escape == "/outside.md":
        target = outside
    elif escape == "linked.md":
        target = project / escape
        target.symlink_to(outside)
    else:
        target = project / escape
    before = accepted_bytes(project)
    with pytest.raises(ResearchError):
        save_link((project, target, claim, dossier))
    assert accepted_bytes(project) == before


def test_newer_claim_and_dossier_pins_do_not_retarget_saved_link(manuscript_archive):
    project, manuscript, claim, dossier = manuscript_archive
    result = save_link(manuscript_archive)
    revise(project, "dossier", dossier, {"title": "New notes"})
    revise(project, "claim", claim, {"statement": "The room was closed.", "dossier_revision": 2})
    listed = api.list_manuscript_links(project)["links"][0]
    assert listed["link_id"] == result["link_id"]
    assert listed["claim_revision"] == 1 and listed["claim_current_revision"] == 2
    assert listed["claim_changed"] and listed["review_needed"]
    assert listed["dossier_id"] == dossier and listed["dossier_revision"] == 1
    reviewed = api.review_manuscript_links(project, manuscript)["links"][0]
    assert reviewed["flags"] == ["claim_changed"] and reviewed["anchor_state"] == "resolved"
    assert reviewed["claim_revision"] == 1


def test_changed_source_and_paragraph_report_drift_without_silent_reanchor(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    result = save_link(manuscript_archive)
    before = accepted_bytes(project)
    manuscript.write_text("## Chapter One\n\nThe reading room was closed. A visitor left.\n", encoding="utf-8")
    reviewed = api.review_manuscript_links(project, manuscript)["links"][0]
    assert reviewed["flags"] == ["source_changed", "anchor_changed"]
    assert reviewed["anchor_state"] == "changed" and reviewed["review_needed"]
    assert api.get_record(project, "manuscript_claim_link", result["link_id"])["record"]["anchor"]["start_line"] == 3
    assert accepted_bytes(project) == before


@pytest.mark.parametrize("introduction", ["", "A new introduction.\n\n"])
def test_duplicate_edited_paragraph_needs_explicit_selection(manuscript_archive, introduction):
    project, manuscript, _, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    before = accepted_bytes(project)
    paragraph = "The **reading room** was open. 🦉 A visitor arrived."
    manuscript.write_text(f"## Chapter One\n\n{introduction}{paragraph}\n\n{paragraph}\n", encoding="utf-8")
    reviewed = api.review_manuscript_links(project, manuscript)["links"][0]
    assert reviewed["flags"] == ["source_changed", "anchor_ambiguous"]
    assert reviewed["anchor_state"] == "ambiguous"
    assert reviewed["resolved_start_line"] is None
    assert reviewed["candidate_lines"] == ([5, 7] if introduction else [3, 5])
    assert accepted_bytes(project) == before
    target = reviewed["candidate_lines"][-1]
    repinned = api.reanchor_manuscript_link(
        project, manuscript, saved["link_id"], expected_project_id=saved["project_id"],
        expected_snapshot=saved["snapshot"], expected_revision=1,
        expected_source_sha256=reviewed["current_source_sha256"], new_quote=selection()["quote"], line=target,
    )
    assert repinned["record"]["revision"] == 2
    updated, = api.review_manuscript_links(project, manuscript)["links"]
    assert updated["anchor_state"] == "resolved" and updated["resolved_start_line"] == target


def test_unchanged_paragraph_resolves_at_live_lines_without_a_revision(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    manuscript.write_text("## Chapter One\n\nAn introduction.\n\nThe **reading room** was open. 🦉 A visitor arrived.\n", encoding="utf-8")
    before = accepted_bytes(project)
    report = api.review_manuscript_links(project, manuscript, include_context=True)
    reviewed = report["links"][0]
    assert reviewed["flags"] == ["source_changed"]
    assert reviewed["anchor_state"] == "resolved" and reviewed["candidate_lines"] == [5]
    assert not reviewed["review_needed"] and report["review_needed_count"] == 0
    assert reviewed["resolved_start_line"] == 5 and reviewed["resolved_end_line"] == 5
    assert reviewed["resolved_start"] == selection()["start"]
    assert reviewed["resolved_end"] == selection()["end"]
    assert reviewed["anchor"]["start_line"] == 3
    projected, = report["passage_context"]["paragraphs"]
    assert projected["start_line"] == 5
    reconciled = api.reconcile_manuscript_links(
        project, manuscript, report["links"], accept_all_moved=True,
        expected_source_sha256=report["current_source_sha256"], expected_snapshot=report["snapshot"],
    )
    assert reconciled["accepted"] == [] and reconciled["snapshot"] == report["snapshot"]
    for changes in ({"accept_moved": True}, {"selection": {**selection(), "start_line": 5, "end_line": 5}}):
        revised = api.apply_record_revisions(project, [{
            "kind": "manuscript_claim_link", "id": saved["link_id"], "expected_revision": 1,
            "changes": {**changes, "expected_source_sha256": report["current_source_sha256"]},
            "change_kind": "correction", "reason": "Check the current location",
        }], expected_snapshot=report["snapshot"])
        assert revised["snapshot"] == report["snapshot"] and revised["records"][0]["revision"] == 1
    assert accepted_bytes(project) == before


def test_shifted_anchor_retains_pinned_occurrence_among_repeated_quotes(manuscript_archive):
    from lixity.research.excerpt import manuscript_marks

    project, manuscript, _, _ = manuscript_archive
    paragraph = "A quiet bell. She listened for a quiet bell."
    quote = "quiet bell"
    start = paragraph.rindex(quote)
    original = {
        "quote": quote, "start": start, "end": start + len(quote),
        "paragraph_sha256": digest(paragraph.encode()), "start_line": 3, "end_line": 3,
    }
    manuscript.write_text(f"## Chapter One\n\n{paragraph}\n\nA quiet bell rang again.\n", encoding="utf-8")
    created = save_link(manuscript_archive, selection=original)
    before = accepted_bytes(project)
    manuscript.write_bytes(b"\n\n" + manuscript.read_bytes())
    marks, reasons = manuscript_marks(project, manuscript)
    (mark,) = marks
    assert (mark["line"], mark["start"], mark["end"]) == (5, start, start + len(quote))
    assert not reasons
    with pytest.raises(ManuscriptLinkExistsError, match="already has an active association") as error:
        save_link(manuscript_archive, selection={**original, "start_line": 5, "end_line": 5})
    assert error.value.link_id == created["link_id"]
    assert accepted_bytes(project) == before


def test_missing_source_and_withdrawn_claim_are_explicit_review_states(manuscript_archive):
    project, manuscript, claim, _ = manuscript_archive
    save_link(manuscript_archive)
    repository = Repository(project)
    snapshot = repository.snapshot()
    repository.commit([Tombstone(**api.envelope(snapshot.project.id, "synthetic-author"),
                                target_ref=Reference(id=claim), target_kind="claim", operation="withdraw",
                                reason="Synthetic author withdrew claim")], {}, snapshot)
    manuscript.unlink()
    before = accepted_bytes(project)
    reviewed = api.review_manuscript_links(project, manuscript)
    assert reviewed["source_state"] == "missing" and reviewed["current_source_sha256"] is None
    assert reviewed["links"][0]["flags"] == ["claim_withdrawn", "source_missing"]
    assert reviewed["links"][0]["anchor_state"] == "unavailable"
    assert accepted_bytes(project) == before


def test_invalid_utf8_source_is_unreadable_not_missing(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    save_link(manuscript_archive)
    manuscript.write_bytes(b"\xff\xfe")
    reviewed = api.review_manuscript_links(project, manuscript)
    assert reviewed["source_state"] == "unreadable"
    assert reviewed["links"][0]["flags"] == ["source_unreadable"]


def test_retraction_and_pin_revision_reuse_history_and_disallow_generic_anchor_changes(manuscript_archive):
    project, _, claim, _ = manuscript_archive
    result = save_link(manuscript_archive)
    identifier = result["link_id"]
    original = api.get_record(project, "manuscript_claim_link", identifier)["record"]
    revise(project, "claim", claim, {"statement": "A revised author assertion."})
    preview = api.prepare_record_revision(project, "manuscript_claim_link", identifier, base_revision=1,
                                           changes={"claim_id": claim, "note": "The previous version remains relevant."})
    assert preview["ready"] and preview["changes"] == {"note": "The previous version remains relevant."}
    changed = revise(project, "manuscript_claim_link", identifier, {"state": "retracted", "claim_revision": 2})
    assert changed["record"]["revision"] == 2 and changed["record"]["schema_version"] == "research-local/7"
    assert changed["record"]["anchor"] == original["anchor"]
    assert changed["record"]["claim_ref"] == {"id": claim, "revision": 2}
    assert api.list_manuscript_links(project)["links"] == []
    assert api.list_manuscript_links(project, include_retracted=True)["links"][0]["state"] == "retracted"
    assert api.get_record(project, "manuscript_claim_link", identifier, revision=1)["record"] == original
    assert [row["revision"] for row in api.record_history(project, "manuscript_claim_link", identifier)["revisions"]] == [2, 1]
    before = accepted_bytes(project)
    with pytest.raises(ResearchError, match="unknown or immutable"):
        revise(project, "manuscript_claim_link", identifier, {"anchor": {**original["anchor"], "quote": "Changed quote"}})
    assert accepted_bytes(project) == before


def test_archive_round_trip_keeps_link_quote_and_history_without_manuscript(manuscript_archive, tmp_path):
    project, _, _, _ = manuscript_archive
    result = save_link(manuscript_archive)
    revise(project, "manuscript_claim_link", result["link_id"], {"note": "Reviewed synthetic quote."})
    archive = tmp_path / "links.tar.gz"
    api.export_archive(project, archive)
    restored = tmp_path / "restored"
    api.restore_archive(archive, restored)
    assert api.list_manuscript_links(restored)["links"] == api.list_manuscript_links(project)["links"]
    assert not (restored / "draft.md").exists()
    assert api.audit(restored)["ok"]
    assert api.review_manuscript_links(restored, restored / "draft.md")["source_state"] == "missing"


def test_explicit_project_settings_control_supported_manuscript_paragraphs(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    manuscript.write_text("## Anmerkungen und Literaturverzeichnis\n\nThe **reading room** was open. 🦉 A visitor arrived.\n", encoding="utf-8")
    before = accepted_bytes(project)
    with pytest.raises(ResearchError):
        save_link(manuscript_archive)
    assert accepted_bytes(project) == before
    (project / "lixity.toml").write_text('appendix_marker = "## Other appendix"\n', encoding="utf-8")
    saved = save_link(manuscript_archive)
    assert api.review_manuscript_links(project, manuscript)["links"][0]["anchor_state"] == "resolved"
    assert saved["record"]["anchor"]["quote"] == selection()["quote"]


def test_review_can_reuse_current_pipeline_paragraphs(manuscript_archive):
    from lixity.research.manuscript import manuscript_review_data

    project, manuscript, _, _ = manuscript_archive
    save_link(manuscript_archive)
    text = manuscript.read_text(encoding="utf-8")
    config, _ = resolve_document_config(text)
    paragraphs, _ = profile_document(text, config, FingerprintThresholds())
    report = manuscript_review_data(Repository(project).snapshot(), source_path="draft.md",
                                    source_sha256=digest(manuscript.read_bytes()), paragraphs=paragraphs)
    assert report["links"][0]["anchor_state"] == "resolved"
    assert report["review_needed_count"] == 0


def test_crlf_source_hash_preserves_raw_bytes_and_normalized_profile(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    manuscript.write_bytes(manuscript.read_bytes().replace(b"\n", b"\r\n"))
    original = manuscript.read_bytes()
    saved = save_link(manuscript_archive)
    assert saved["record"]["anchor"]["source_sha256"] == digest(original)
    assert manuscript.read_bytes() == original
    assert api.review_manuscript_links(project, manuscript)["links"][0]["flags"] == []


def test_ancestor_settings_never_participate_in_anchor_resolution(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    (project.parent / "lixity.toml").write_text('appendix_marker = "## Chapter One"\n', encoding="utf-8")
    save_link(manuscript_archive)
    assert api.review_manuscript_links(project, manuscript)["links"][0]["anchor_state"] == "resolved"


def test_path_changed_to_escaping_symlink_before_publication_is_rejected(manuscript_archive, monkeypatch):
    from lixity.io import FileUtils

    project, manuscript, _, _ = manuscript_archive
    outside = project.parent / "outside.md"
    outside.write_bytes(manuscript.read_bytes())
    before = accepted_bytes(project)
    read = FileUtils.read_source_snapshot
    reads = []

    def change_path_after_read(filepath, encoding="utf-8"):
        reads.append(filepath)
        result = read(filepath, encoding)
        if len(reads) == 1:
            manuscript.unlink()
            manuscript.symlink_to(outside)
        return result

    monkeypatch.setattr(FileUtils, "read_source_snapshot", change_path_after_read)
    with pytest.raises(ResearchError, match="escapes"):
        save_link(manuscript_archive)
    assert len(reads) == 1
    assert accepted_bytes(project) == before


def test_archive_anchor_retention_flag_is_strict_boolean(manuscript_archive):
    from pydantic import ValidationError

    from lixity.research.models import ManuscriptAnchor

    saved = save_link(manuscript_archive)["record"]["anchor"]
    with pytest.raises(ValidationError):
        ManuscriptAnchor.model_validate({**saved, "retention_confirmed": 1})


def test_unrelated_source_edit_stays_informational(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    save_link(manuscript_archive)
    assert api.review_manuscript_links(project, manuscript)["review_needed_count"] == 0
    manuscript.write_bytes(manuscript.read_bytes() + b"\n## Chapter Two\n\nA later scene arrives.\n")
    report = api.review_manuscript_links(project, manuscript)
    row = report["links"][0]
    assert row["anchor_state"] == "resolved"
    assert "source_changed" in row["flags"]
    assert row["review_needed"] is False
    assert report["review_needed_count"] == 0


def test_cli_link_list_and_review_round_trip(manuscript_archive, capsys):
    project, _, claim, _ = manuscript_archive
    parser = research_parser()
    link_args = parser.parse_args([
        "link-manuscript", "--project", str(project), "--manuscript", "draft.md",
        "--claim-id", claim, "--claim-revision", "1",
        "--selection", json.dumps(selection()), "--allow-retention"])
    assert cli.run(link_args) == 0
    linked = json.loads(capsys.readouterr().out)
    assert linked["claim_id"] == claim
    assert linked["record"]["kind"] == "manuscript_claim_link"
    list_args = parser.parse_args(["manuscript-links", "--project", str(project)])
    assert cli.run(list_args) == 0
    listed = json.loads(capsys.readouterr().out)
    assert [row["link_id"] for row in listed["links"]] == [linked["link_id"]]
    review_args = parser.parse_args([
        "review-manuscript", "--project", str(project), "--manuscript", "draft.md", "--format", "json"])
    assert cli.run(review_args) == 0
    reviewed = json.loads(capsys.readouterr().out)
    assert reviewed["links"][0]["anchor_state"] == "resolved"
    assert reviewed["review_needed_count"] == 0


def test_reanchor_accepts_unique_adjusted_anchor_and_keeps_history(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    linked = save_link(manuscript_archive)
    shift_and_edit_paragraph(manuscript)
    report = api.review_manuscript_links(project, manuscript)
    row = report["links"][0]
    assert row["anchor_state"] == "adjusted" and row["candidate_lines"] == [5]
    snapshot = Repository(project).snapshot()
    result = api.reanchor_manuscript_link(
        project, manuscript, linked["link_id"], expected_project_id=snapshot.project.id,
        expected_snapshot=snapshot.digest, expected_revision=1,
        expected_source_sha256=digest(manuscript.read_bytes()))
    assert result["record"]["revision"] == 2
    assert result["record"]["anchor"]["start_line"] == 5
    assert result["record"]["anchor"]["source_sha256"] == digest(manuscript.read_bytes())
    reviewed = api.review_manuscript_links(project, manuscript)
    assert reviewed["links"][0]["anchor_state"] == "resolved"
    assert reviewed["review_needed_count"] == 0
    history = api.record_history(project, "manuscript_claim_link", linked["link_id"])
    assert [entry["revision"] for entry in history["revisions"]] == [2, 1]
    pinned = api.get_record(project, "manuscript_claim_link", linked["link_id"], revision=1)
    assert pinned["record"]["anchor"]["start_line"] == 3


def test_reanchor_refuses_ambiguous_or_unchanged_anchors(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    linked = save_link(manuscript_archive)
    snapshot = Repository(project).snapshot()
    with pytest.raises(ResearchError, match="still resolves"):
        api.reanchor_manuscript_link(
            project, manuscript, linked["link_id"], expected_project_id=snapshot.project.id,
            expected_snapshot=snapshot.digest, expected_revision=1,
            expected_source_sha256=digest(manuscript.read_bytes()))
    manuscript.write_bytes(
        "## Chapter One\n\nA new note.\n\nThe **reading room** was open. \U0001F989 A visitor arrived.\n\n"
        "The **reading room** was open. \U0001F989 A visitor arrived.\n".encode("utf-8"))
    report = api.review_manuscript_links(project, manuscript)
    assert report["links"][0]["anchor_state"] == "ambiguous"
    snapshot = Repository(project).snapshot()
    with pytest.raises(ResearchError, match="uniquely resolvable"):
        api.reanchor_manuscript_link(
            project, manuscript, linked["link_id"], expected_project_id=snapshot.project.id,
            expected_snapshot=snapshot.digest, expected_revision=1,
            expected_source_sha256=digest(manuscript.read_bytes()))


def test_resolve_manuscript_anchor_reports_exact_fields(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    resolved = api.resolve_manuscript_anchor(project, "draft.md", query="\U0001F989 A visitor arrived.")
    expected = selection()
    assert {key: resolved[key] for key in expected} == expected
    with pytest.raises(ResearchError, match="Markdown"):
        api.resolve_manuscript_anchor(project, "draft.md", query="**reading room**")
    manuscript.write_bytes(manuscript.read_bytes() + b"\nA second room. Another visitor arrives.\n")
    with pytest.raises(ResearchError, match="ambiguous"):
        api.resolve_manuscript_anchor(project, "draft.md", query="room")
    narrowed = api.resolve_manuscript_anchor(project, "draft.md", query="room", line=3)
    assert narrowed["start_line"] == 3


@pytest.mark.parametrize("query,quote", [
    ("**reading room**", "reading room"),
    ("*reading* room", "reading room"),
    ("___reading room___", "reading room"),
    ("**read<!-- private comment -->ing room**[^note]", "reading room"),
    ("**🦉 A visitor arrived.**", "🦉 A visitor arrived."),
])
def test_markdown_query_returns_the_exact_displayed_selection(manuscript_archive, query, quote):
    project, manuscript, _, _ = manuscript_archive
    before = accepted_bytes(project)
    source = manuscript.read_bytes()
    resolved = api.resolve_manuscript_anchor(
        project, manuscript, query=query, query_format="markdown")
    assert {key: resolved[key] for key in selection(quote)} == selection(quote)
    assert accepted_bytes(project) == before
    assert manuscript.read_bytes() == source


@pytest.mark.parametrize("query", ["snake_case", "`data_key`", "[window](https://example.org/a_b)"])
def test_markdown_query_preserves_link_code_and_literal_underscores(manuscript_archive, query):
    project, manuscript, _, _ = manuscript_archive
    paragraph = "A [window](https://example.org/a_b) beside `data_key` and snake_case."
    manuscript.write_text(f"## One\n\n{paragraph}\n", encoding="utf-8")
    result = api.resolve_manuscript_anchor(project, manuscript, query=query, query_format="markdown")
    assert result["quote"] == query
    assert (result["start"], result["end"]) == (paragraph.index(query), paragraph.index(query) + len(query))
    assert result["paragraph_sha256"] == hashlib.sha256(paragraph.encode()).hexdigest()


@pytest.mark.parametrize("query", ["**ana**", "*ana*"])
def test_markdown_query_still_rejects_overlapping_matches(manuscript_archive, query):
    project, manuscript, _, _ = manuscript_archive
    manuscript.write_text("## Fruit\n\nbanana\n", encoding="utf-8")
    with pytest.raises(ResearchError, match="ambiguous"):
        api.resolve_manuscript_anchor(project, manuscript, query=query, query_format="markdown", line=3)


@pytest.mark.parametrize("query", ["# Chapter One", "**READING ROOM**", "**reading room**\n\nA visitor"])
def test_markdown_query_does_not_expand_anchor_scope_or_fold_case(manuscript_archive, query):
    project, manuscript, _, _ = manuscript_archive
    with pytest.raises(ResearchError, match="not found"):
        api.resolve_manuscript_anchor(project, manuscript, query=query, query_format="markdown")


@pytest.mark.parametrize("query", ["<!-- comment only -->", "[^note]"])
def test_markdown_query_requires_visible_nonblank_text(manuscript_archive, query):
    project, manuscript, _, _ = manuscript_archive
    with pytest.raises(ResearchError, match="nonempty"):
        api.resolve_manuscript_anchor(project, manuscript, query=query, query_format="markdown")


def test_markdown_query_disambiguates_by_source_line(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    manuscript.write_text("## One\n\nA **quiet room**.\n\nAnother *quiet room*.\n", encoding="utf-8")
    with pytest.raises(ResearchError, match="ambiguous"):
        api.resolve_manuscript_anchor(project, manuscript, query="**quiet room**", query_format="markdown")
    result = api.resolve_manuscript_anchor(
        project, manuscript, query="**quiet room**", query_format="markdown", line=5)
    assert (result["start_line"], result["end_line"], result["start"], result["end"]) == (5, 5, 8, 18)
    assert result["quote"] == "quiet room"


def test_markdown_query_does_not_normalize_unicode(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    manuscript.write_text("## One\n\nA café opens.\n", encoding="utf-8")
    with pytest.raises(ResearchError, match="not found"):
        api.resolve_manuscript_anchor(project, manuscript, query="*cafe\u0301*", query_format="markdown")
    result = api.resolve_manuscript_anchor(project, manuscript, query="*café*", query_format="markdown")
    assert (result["quote"], result["start"], result["end"]) == ("café", 2, 6)


def test_anchor_query_format_rejects_unknown_modes(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    with pytest.raises(ResearchError, match="query format"):
        api.resolve_manuscript_anchor(project, manuscript, query="reading room", query_format="html")


@pytest.mark.parametrize("text, quote", [("banana", "ana"), ("aaa", "aa"), ("Owl 🦉🦉🦉", "🦉🦉")])
def test_resolve_manuscript_anchor_rejects_overlapping_occurrences(manuscript_archive, text, quote):
    project, manuscript, _, _ = manuscript_archive
    manuscript.write_text(f"## Fruit\n\n{text}\n", encoding="utf-8")
    for line in (None, 3):
        with pytest.raises(ResearchError, match="ambiguous"):
            api.resolve_manuscript_anchor(project, manuscript, query=quote, line=line)


def test_anchor_resolution_does_not_measure_linguistic_features(manuscript_archive, monkeypatch):
    from lixity.paragraph_evidence import ParagraphMatcher

    def unexpected_measurement(*args, **kwargs):
        raise AssertionError("Literal anchor lookup must not measure paragraph style")

    monkeypatch.setattr(ParagraphMatcher, "count", unexpected_measurement)
    project, manuscript, _, _ = manuscript_archive
    result = api.resolve_manuscript_anchor(project, manuscript, query="🦉 A visitor arrived.")
    assert {key: result[key] for key in selection()} == selection()


def test_paragraph_edit_outside_the_quote_stays_resolvable(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    linked = save_link(manuscript_archive)
    before = accepted_bytes(project)
    # The quoted evidence stays verbatim; only surrounding text changes.
    manuscript.write_text(
        "## Chapter One\n\nThe **reading room** was open until midnight. 🦉 A visitor arrived.\n",
        encoding="utf-8")
    reviewed = api.review_manuscript_links(project, manuscript)["links"][0]
    assert reviewed["flags"] == ["source_changed", "anchor_adjusted"]
    assert reviewed["anchor_state"] == "adjusted" and reviewed["review_needed"]
    assert reviewed["candidate_lines"] == [3]
    assert reviewed["resolved_start_line"] == 3 and reviewed["resolved_end_line"] == 3
    assert accepted_bytes(project) == before

    snapshot = Repository(project).snapshot()
    result = api.reanchor_manuscript_link(
        project, manuscript, linked["link_id"], expected_project_id=snapshot.project.id,
        expected_snapshot=snapshot.digest, expected_revision=1,
        expected_source_sha256=digest(manuscript.read_bytes()))
    anchor = result["record"]["anchor"]
    adjusted = "The reading room was open until midnight. 🦉 A visitor arrived."
    assert anchor["quote"] == "🦉 A visitor arrived."
    assert anchor["start_line"] == 3 and anchor["end_line"] == 3
    assert anchor["paragraph_sha256"] == hashlib.sha256(adjusted.encode()).hexdigest()
    assert anchor["start"] == adjusted.index("🦉 A visitor arrived.")
    assert anchor["end"] == anchor["start"] + len("🦉 A visitor arrived.")
    assert result["record"]["change"]["reason"].startswith("Re-anchor to the adjusted")
    resolved = api.review_manuscript_links(project, manuscript)
    assert resolved["links"][0]["anchor_state"] == "resolved"
    assert resolved["review_needed_count"] == 0


def test_edited_quote_still_requires_review(manuscript_archive):
    project, manuscript, _, _ = manuscript_archive
    save_link(manuscript_archive)
    before = accepted_bytes(project)
    # The quoted wording itself changed: the retained evidence no longer exists.
    manuscript.write_text(
        "## Chapter One\n\nThe **reading room** was open. 🦉 A visitor came by.\n",
        encoding="utf-8")
    reviewed = api.review_manuscript_links(project, manuscript)["links"][0]
    assert reviewed["flags"] == ["source_changed", "anchor_changed"]
    assert reviewed["anchor_state"] == "changed" and reviewed["review_needed"]
    snapshot = Repository(project).snapshot()
    with pytest.raises(ResearchError, match="uniquely resolvable"):
        api.reanchor_manuscript_link(
            project, manuscript, api.list_manuscript_links(project)["links"][0]["link_id"],
            expected_project_id=snapshot.project.id, expected_snapshot=snapshot.digest,
            expected_revision=1, expected_source_sha256=digest(manuscript.read_bytes()))
    assert accepted_bytes(project) == before


@pytest.mark.parametrize("anchor_state,content,line", [
    ("adjusted", "## Chapter One\n\nThe **reading room** was open until midnight. 🦉 A visitor arrived.\n", 3),
    ("adjusted", "## Chapter One\n\nA new note.\n\nThe **reading room** was open at dusk. 🦉 A visitor arrived.\n", 5),
], ids=["same-lines", "shifted-lines"])
def test_cli_reconcile_previews_then_accepts_unique_anchor(manuscript_archive, capsys, anchor_state, content, line):
    project, manuscript, _, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    manuscript.write_bytes(content.encode("utf-8"))
    before = accepted_bytes(project)
    parser = research_parser()
    argv = ["reconcile-manuscript", "--project", str(project), "--manuscript", "draft.md"]
    assert cli.run(parser.parse_args(argv)) == 0
    planned = json.loads(capsys.readouterr().out)
    assert planned["dry_run"] is True
    assert len(planned["candidates"]) == 1
    assert planned["candidates"][0]["link_id"] == saved["link_id"]
    assert planned["candidates"][0]["anchor_state"] == anchor_state
    assert planned["candidates"][0]["candidate_lines"] == [line]
    assert accepted_bytes(project) == before
    assert cli.run(parser.parse_args([*argv, "--accept-moved"])) == 0
    done = json.loads(capsys.readouterr().out)
    assert done["dry_run"] is False and done["skipped"] == []
    assert done["accepted"] == [{"link_id": saved["link_id"], "revision": 2}]
    reviewed = api.review_manuscript_links(project, manuscript)
    assert reviewed["review_needed_count"] == 0
    assert reviewed["links"][0]["anchor_state"] == "resolved"
    assert reviewed["links"][0]["anchor"]["start_line"] == line


def test_cli_reconcile_previews_and_repins_changed_quote_explicitly(manuscript_archive, capsys):
    project, manuscript, _, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    link_id = saved["link_id"]
    manuscript.write_text(
        "## Chapter One\n\nThe **study room** was open until midnight. 🦉\n",
        encoding="utf-8",
    )
    assert api.review_manuscript_links(project, manuscript)["links"][0]["anchor_state"] == "changed"
    parser = research_parser()
    preview = parser.parse_args([
        "reconcile-manuscript", "--project", str(project), "draft.md",
        "--link-id", link_id, "--new-quote", "The study room was open",
    ])
    assert cli.run(preview) == 0
    planned = json.loads(capsys.readouterr().out)
    assert planned["dry_run"] is True
    assert planned["candidates"][0]["old_quote"] == "🦉 A visitor arrived."
    assert planned["candidates"][0]["new_quote"] == "The study room was open"
    assert planned["candidates"][0]["candidate_lines"] == [3]

    apply = parser.parse_args([
        "reconcile-manuscript", "--project", str(project), "draft.md",
        "--link-id", link_id, "--new-quote", "The study room was open",
        "--reason", "Glättung des Satzes", "--accept-moved",
    ])
    assert cli.run(apply) == 0
    done = json.loads(capsys.readouterr().out)
    assert done["record"]["revision"] == 2
    assert done["record"]["anchor"]["quote"] == "The study room was open"
    assert done["record"]["change"]["reason"] == "Glättung des Satzes"
    review = api.review_manuscript_links(project, manuscript)
    assert review["review_needed_count"] == 0
    assert review["links"][0]["anchor_state"] == "resolved"
    history = api.record_history(project, "manuscript_claim_link", link_id)
    assert len(history["revisions"]) == 2


def test_cli_review_allows_configured_default_but_rejects_two_explicit_paths():
    parser = research_parser()
    args = parser.parse_args(["review-manuscript", "--project", "/synthetic"])
    assert getattr(args, "manuscript", None) is None
    with pytest.raises(SystemExit) as error:
        parser.parse_args(["review-manuscript", "--project", "/synthetic", "draft.md", "--manuscript", "draft.md"])
    assert error.value.code == 2


def test_cli_find_anchor_and_quote_convenience(manuscript_archive, capsys):
    project, _, claim, _ = manuscript_archive
    parser = research_parser()
    find_args = parser.parse_args(["find-anchor", "--project", str(project),
                                   "--manuscript", "draft.md", "--query", "\U0001F989 A visitor arrived."])
    assert cli.run(find_args) == 0
    anchored = json.loads(capsys.readouterr().out)
    assert {key: anchored[key] for key in selection()} == selection()
    link_args = parser.parse_args([
        "link-manuscript", "--project", str(project), "--manuscript", "draft.md",
        "--claim-id", claim, "--claim-revision", "1", "--quote", "\U0001F989 A visitor arrived.",
        "--allow-retention"])
    assert cli.run(link_args) == 0
    linked = json.loads(capsys.readouterr().out)
    assert linked["record"]["anchor"]["start_line"] == 3


def test_cli_markdown_anchor_can_be_reviewed_and_saved_as_selection(manuscript_archive, capsys):
    project, manuscript, claim, _ = manuscript_archive
    parser = research_parser()
    before = accepted_bytes(project)
    source = manuscript.read_bytes()
    args = parser.parse_args([
        "find-anchor", "--project", str(project), "draft.md",
        "--query", "**reading room**", "--query-format", "markdown"])
    assert cli.run(args) == 0
    output = capsys.readouterr()
    assert not output.err
    resolved = json.loads(output.out)
    expected = selection("reading room")
    reviewed = {key: resolved[key] for key in expected}
    assert reviewed == expected
    assert accepted_bytes(project) == before
    selection_file = project / "selection.json"
    selection_file.write_text(json.dumps(reviewed), encoding="utf-8")
    args = parser.parse_args([
        "link-manuscript", "--project", str(project), "draft.md",
        "--claim-id", claim, "--claim-revision", "1", "--selection", str(selection_file),
        "--expected-snapshot", resolved["snapshot"], "--allow-retention"])
    assert cli.run(args) == 0
    saved = json.loads(capsys.readouterr().out)
    assert saved["record"]["anchor"]["quote"] == "reading room"
    assert saved["record"]["anchor"]["source_sha256"] == digest(source)
    assert api.review_manuscript_links(project, manuscript)["review_needed_count"] == 0


@pytest.mark.parametrize("source_missing", [False, True], ids=["existing-source", "missing-source"])
def test_unlink_manuscript_retracts_link_and_preserves_history(manuscript_archive, capsys, source_missing):
    project, manuscript, _, _ = manuscript_archive
    link = save_link(manuscript_archive)
    link_id = link["link_id"]
    if source_missing:
        manuscript.unlink()
    parser = research_parser()
    args = parser.parse_args(["unlink-manuscript", "--project", str(project),
                              "--manuscript", "draft.md", "--link-id", link_id])
    assert cli.run(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["link_id"] == link_id
    # Link should no longer appear in default list.
    listing = api.list_manuscript_links(project)
    assert listing["links"] == []
    # But should appear with include_retracted.
    listing2 = api.list_manuscript_links(project, include_retracted=True)
    assert len(listing2["links"]) == 1
    assert listing2["links"][0]["state"] == "retracted"
    assert result["record"]["revision"] == 2
    original = api.get_record(project, "manuscript_claim_link", link_id, revision=1)
    assert original["record"] == link["record"]


@pytest.mark.parametrize("moved,selected,accept_moved", [
    (False, False, False), (False, False, True), (False, True, False), (False, True, True),
    (True, False, True), (True, True, True),
])
def test_cli_accepts_claim_updates_once(manuscript_archive, capsys, moved, selected, accept_moved):
    project, manuscript, claim, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    revise(project, "claim", claim, {"statement": "The room was closed."})
    if moved:
        manuscript.write_text("Extra paragraph.\n\n" + manuscript.read_text(encoding="utf-8"), encoding="utf-8")
    parser = research_parser()
    argv = ["reconcile-manuscript", "--project", str(project), "draft.md", "--accept-claim-updates"]
    if accept_moved:
        argv.append("--accept-moved")
    if selected:
        argv.extend(["--link-id", saved["link_id"]])
    assert cli.run(parser.parse_args(argv)) == 0
    result = json.loads(capsys.readouterr().out)
    assert result.get("dry_run") is not True
    if not selected:
        assert result["accepted"] == [{"link_id": saved["link_id"], "revision": 2}]
        assert result["skipped"] == []
    reviewed = api.review_manuscript_links(project, manuscript)["links"][0]
    assert reviewed["claim_revision"] == 2
    assert reviewed["revision"] == 2  # Moving and accepting the claim share one revision.
    assert reviewed["review_needed"] is False
    snapshot = Repository(project).snapshot()
    assert snapshot.revisions[(saved["link_id"], 1)].claim_ref.revision == 1
    if not moved:
        assert snapshot.records[saved["link_id"]].change.reason == "Accept current claim revision"


@pytest.mark.parametrize("output_format", ["text", "table"])
@pytest.mark.parametrize("command", ["find-anchor", "link-manuscript", "manuscript-links",
                                     "review-manuscript", "reconcile-manuscript", "unlink-manuscript"])
def test_manuscript_commands_render_requested_format(manuscript_archive, capsys, command, output_format):
    project, _, claim, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    argv = [command, "--project", str(project), "--format", output_format]
    if command != "manuscript-links":
        argv.append("draft.md")
    if command == "find-anchor":
        argv.extend(["--query", "A visitor arrived."])
    elif command == "link-manuscript":
        argv.extend(["--claim-id", claim, "--claim-revision", "1", "--quote", "reading room",
                     "--allow-retention"])
    elif command == "unlink-manuscript":
        argv.extend(["--link-id", saved["link_id"]])
    parser = research_parser()
    assert cli.run(parser.parse_args(argv)) == 0
    output = capsys.readouterr().out
    assert output.strip() and not output.lstrip().startswith("{")
    if command == "find-anchor":
        assert "A visitor arrived." in output and "3" in output
    elif command in ("manuscript-links", "review-manuscript"):
        assert "Room" in output and "3" in output
    elif command == "unlink-manuscript":
        assert "retracted" in output
    elif command == "link-manuscript":
        assert "reading room" in output
    else:
        assert "preview" in output.lower()




def test_record_grammar_rejects_unknown_action(manuscript_archive, capsys):
    project, _, _, dossier = manuscript_archive
    parser = research_parser()
    assert cli.run(parser.parse_args(["dossier", "typo", dossier, "--project", str(project)])) != 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("selectors", [("show",), ("list", "unused-id")])
def test_sources_grammar_rejects_missing_or_extra_id(manuscript_archive, capsys, selectors):
    project, _, _, _ = manuscript_archive
    parser = research_parser()
    assert cli.run(parser.parse_args(["sources", *selectors, "--project", str(project)])) != 0
    assert capsys.readouterr().out == ""


def test_reconcile_quote_preview_text_shows_replacement(manuscript_archive, capsys):
    project, _, _, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    parser = research_parser()
    args = parser.parse_args(["reconcile-manuscript", "--project", str(project), "draft.md",
                              "--link-id", saved["link_id"], "--new-quote", "reading room", "--format", "text"])
    assert cli.run(args) == 0
    output = capsys.readouterr().out
    assert "preview" in output.lower()
    assert "🦉 A visitor arrived." in output and "reading room" in output
    assert "ManuscriptState" not in output




@pytest.mark.parametrize("failure_point", [
    "source_read", "head_publication", "head_read", "nested_head_read", "lock_io", "lock_busy", "unsafe_lock",
])
def test_reconcile_system_failures_exit_nonzero(manuscript_archive, monkeypatch, capsys, failure_point):
    from lixity.io import FileUtils
    from lixity.research import repository as storage

    project, manuscript, _, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    shift_and_edit_paragraph(manuscript)
    before = Repository(project).snapshot().digest
    if failure_point == "source_read":
        read = FileUtils.read_source_snapshot
        reads = 0

        def unavailable_source(path):
            nonlocal reads
            reads += 1
            if reads == 3:  # The source becomes unreadable after the command's initial review.
                raise PermissionError(13, "Permission denied", str(manuscript))
            return read(path)

        monkeypatch.setattr(FileUtils, "read_source_snapshot", unavailable_source)
    elif failure_point == "head_publication":
        publish = storage.publish

        def readonly_head(path, content, **kwargs):
            if path.name == "HEAD.json":
                raise OSError(30, "Read-only file system", str(path))
            return publish(path, content, **kwargs)

        monkeypatch.setattr(storage, "publish", readonly_head)
    elif failure_point in ("head_read", "nested_head_read"):
        read = Repository.read
        review = api.review_manuscript_links
        remaining_reads = None

        def reviewed(*args, **kwargs):
            nonlocal remaining_reads
            result = review(*args, **kwargs)
            remaining_reads = 1 if failure_point == "head_read" else 2
            return result

        def unavailable_head(self, path, **kwargs):
            nonlocal remaining_reads
            if path.name == "HEAD.json" and remaining_reads:
                remaining_reads -= 1
                if remaining_reads == 0:
                    raise FileNotFoundError(2, "Synthetic HEAD unavailable", str(path))
            return read(self, path, **kwargs)

        monkeypatch.setattr(api, "review_manuscript_links", reviewed)
        monkeypatch.setattr(Repository, "read", unavailable_head)
    elif failure_point == "unsafe_lock":
        lock = Repository(project).cache / "writer.lock"
        lock.unlink(missing_ok=True)
        try:
            lock.symlink_to(project / "synthetic-lock-target")
        except (OSError, NotImplementedError):
            pytest.skip("Symlinks unavailable")
    else:
        import errno
        import sys

        def failed_lock(*args):
            code = errno.EIO if failure_point == "lock_io" else errno.EAGAIN
            raise OSError(code, "Synthetic lock failure")

        if sys.platform == "win32":
            import msvcrt
            monkeypatch.setattr(msvcrt, "locking", failed_lock)
        else:
            import fcntl
            monkeypatch.setattr(fcntl, "flock", failed_lock)
    parser = research_parser()
    args = parser.parse_args(["reconcile-manuscript", "--project", str(project), "draft.md", "--accept-moved"])
    assert cli.run(args) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert any(detail in output.err for detail in (
        "Permission denied", "Read-only file system", "Synthetic HEAD unavailable", "Synthetic lock failure",
        "Symlinks are not allowed",
    ))
    after = Repository(project).snapshot()
    assert after.digest == before
    assert after.records[saved["link_id"]].revision == 1


@pytest.mark.parametrize("operation", ["reanchor", "claim_revision", "retract"])
def test_manuscript_revision_records_current_actor_and_timestamp(manuscript_archive, operation):
    project, manuscript, claim, _ = manuscript_archive
    saved = save_link(manuscript_archive)
    if operation == "reanchor":
        shift_and_edit_paragraph(manuscript)
    elif operation == "claim_revision":
        revise(project, "claim", claim, {"statement": "The room was closed."})
    snapshot = Repository(project).snapshot()
    values = {"expected_project_id": snapshot.project.id, "expected_snapshot": snapshot.digest,
              "expected_revision": 1, "actor": "synthetic-reviewer"}
    before = datetime.now(timezone.utc)
    if operation == "retract":
        result = api.retract_manuscript_link(project, manuscript, saved["link_id"], **values)
    elif operation == "claim_revision":
        result = api.reanchor_manuscript_claim_revision(
            project, manuscript, saved["link_id"], **values,
            expected_source_sha256=digest(manuscript.read_bytes()), new_claim_revision=2)
    else:
        result = api.reanchor_manuscript_link(
            project, manuscript, saved["link_id"], **values,
            expected_source_sha256=digest(manuscript.read_bytes()))
    after = datetime.now(timezone.utc)
    record = result["record"]
    assert record["created_by"] == "synthetic-reviewer"
    timestamp = datetime.strptime(record["created_at"], "%Y-%m-%dT%H:%M:%S.%f%z")
    assert before <= timestamp <= after
    original = api.get_record(project, "manuscript_claim_link", saved["link_id"], revision=1)["record"]
    assert original == saved["record"]
    assert original["created_by"] == "local-author" and original["created_at"] != record["created_at"]


@pytest.mark.parametrize("strict", [False, True])
def test_reconcile_explicit_snapshot_rejects_late_external_edit(manuscript_archive, monkeypatch, capsys, strict):
    project, manuscript, _, dossier = manuscript_archive
    saved = save_link(manuscript_archive)
    shift_and_edit_paragraph(manuscript)
    expected = Repository(project).snapshot().digest
    review = api.review_manuscript_links

    def concurrent_edit(*args, **kwargs):
        reviewed = review(*args, **kwargs)
        revise(project, "dossier", dossier, {"title": "Concurrent unrelated change"})
        return reviewed

    monkeypatch.setattr(api, "review_manuscript_links", concurrent_edit)
    parser = research_parser()
    argv = ["reconcile-manuscript", "--project", str(project), "draft.md", "--accept-moved"]
    if strict:
        argv.extend(["--expected-snapshot", expected])
    assert cli.run(parser.parse_args(argv)) == (1 if strict else 0)
    output = capsys.readouterr()
    if strict:
        assert output.out == "" and "snapshot" in output.err.lower()
    snapshot = Repository(project).snapshot()
    assert snapshot.records[saved["link_id"]].revision == (1 if strict else 2)
    assert snapshot.records[dossier].revision == 2


def test_reconcile_strict_snapshot_allows_own_prior_commits(manuscript_archive, capsys):
    project, manuscript, _, _ = manuscript_archive
    first = save_link(manuscript_archive)
    second = save_link(manuscript_archive, selection=selection("reading room"))
    shift_and_edit_paragraph(manuscript)
    expected = Repository(project).snapshot().digest
    parser = research_parser()
    args = parser.parse_args(["reconcile-manuscript", "--project", str(project), "draft.md",
                              "--accept-moved", "--expected-snapshot", expected])
    assert cli.run(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["skipped"] == []
    assert {row["link_id"] for row in result["accepted"]} == {first["link_id"], second["link_id"]}
    assert [row["revision"] for row in result["accepted"]] == [2, 2]


def test_reconcile_batch_parses_once_and_publishes_single_manifest_generation(manuscript_archive, monkeypatch, capsys):
    from lixity.research import manuscript as manuscript_module

    project, manuscript, claim, _ = manuscript_archive
    first = save_link(manuscript_archive)
    second = save_link(manuscript_archive, selection=selection("reading room"))
    revise(project, "claim", claim, {"statement": "The reading room was open until dusk."})
    shift_and_edit_paragraph(manuscript)
    before = Repository(project).snapshot()
    parse = manuscript_module._paragraphs
    parse_calls = 0

    def counted_paragraphs(*args, **kwargs):
        nonlocal parse_calls
        parse_calls += 1
        return parse(*args, **kwargs)

    monkeypatch.setattr(manuscript_module, "_paragraphs", counted_paragraphs)
    parser = research_parser()
    args = parser.parse_args(["reconcile-manuscript", "--project", str(project), "draft.md",
                              "--accept-moved", "--accept-claim-updates"])
    assert cli.run(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["skipped"] == []
    assert {row["link_id"] for row in result["accepted"]} == {first["link_id"], second["link_id"]}
    after = Repository(project).snapshot()
    assert after.manifest.generation == before.manifest.generation + 1
    assert parse_calls == 2  # Once for initial review-manuscript, once for the reconciliation batch.
    for link_id in (first["link_id"], second["link_id"]):
        record = after.records[link_id]
        assert record.revision == 2
        assert record.claim_ref.revision == 2
        assert record.anchor.start_line == 5


def test_dossier_manuscript_evidence_projection(manuscript_archive, capsys, monkeypatch):
    project, manuscript, claim, _ = manuscript_archive
    dossier_id = api.create_dossier(project, "Coffee and Reading", "Author notes about coffee.")["dossier_id"]
    # Update claim to point to this dossier
    revise(project, "claim", claim, {"dossier_id": dossier_id})
    save_link(manuscript_archive, claim_revision=2)

    # Configure a term linked to this dossier
    config_file = project / "lixity.toml"
    config_text = f"""
[terms.Kaffee]
dossier_id = "{dossier_id}"
aliases = ["coffee"]
"""
    config_file.write_text(config_text, encoding="utf-8")

    manuscript.write_text("## Chapter One\n\nThe **reading room** was open. 🦉 A visitor arrived. A cup of coffee sat on the desk.\n", encoding="utf-8")

    evidence = api.dossier_manuscript_evidence(project, dossier_id, manuscript="draft.md")
    assert evidence["schema_version"] == "research-dossier-manuscript-evidence-local/1"
    assert evidence["dossier_id"] == dossier_id
    assert evidence["manuscript_available"] is True
    assert evidence["summary"]["quote_link_count"] == 1
    assert evidence["summary"]["term_count"] == 1
    assert evidence["summary"]["term_occurrence_count"] == 1
    assert evidence["quote_links"][0]["claim_id"] == claim
    assert evidence["terms"][0]["term"] == "Kaffee"
    assert evidence["term_occurrences"][0]["matched_form"] == "coffee"

    snapshot_reads = []
    read_snapshot = Repository.snapshot

    def observe_snapshot(repository, kinds=None):
        snapshot_reads.append(kinds)
        return read_snapshot(repository, kinds)

    with monkeypatch.context() as patch:
        patch.setattr(Repository, "snapshot", observe_snapshot)
        dos = api.get_dossier(project, dossier_id, manuscript="draft.md")
    assert snapshot_reads == [None]
    assert dos["snapshot"] == evidence["snapshot"]
    assert dos["manuscript_evidence"] == evidence

    # Check CLI integration
    parser = research_parser()
    args = parser.parse_args(["dossier", dossier_id, "--project", str(project),
                              "--manuscript", "draft.md", "--format", "json"])
    assert cli.run(args) == 0
    cli_out = json.loads(capsys.readouterr().out)
    assert "manuscript_evidence" in cli_out
    assert cli_out["manuscript_evidence"]["dossier_id"] == dossier_id


def test_reconcile_manuscript_accept_all_moved_skips_unchanged_paragraphs(manuscript_archive, capsys):
    project, manuscript, _claim, _dossier = manuscript_archive
    save_link(manuscript_archive)
    review_before = api.review_manuscript_links(project, "draft.md")
    assert review_before["links"][0]["flags"] == []
    before = accepted_bytes(project)

    # Modify manuscript elsewhere (adding another paragraph at the end)
    manuscript.write_text(manuscript.read_text(encoding="utf-8") + "\n\nA new unrelated paragraph.\n", encoding="utf-8")
    review_after = api.review_manuscript_links(project, "draft.md")
    assert "source_changed" in review_after["links"][0]["flags"]
    assert review_after["links"][0]["anchor_state"] == "resolved"

    parser = research_parser()
    args = parser.parse_args(["reconcile-manuscript", "--project", str(project), "draft.md", "--accept-all-moved"])
    assert cli.run(args) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["accepted"] == [] and output["skipped"] == []

    review_reconciled = api.review_manuscript_links(project, "draft.md")
    assert review_reconciled["links"][0]["flags"] == ["source_changed"]
    assert not review_reconciled["links"][0]["review_needed"]
    assert review_reconciled["snapshot"] == review_before["snapshot"]
    assert accepted_bytes(project) == before


def test_find_anchor_two_explicit_paths_reports_helpful_guidance():
    parser = research_parser()
    errors = io.StringIO()
    with contextlib.redirect_stderr(errors), pytest.raises(SystemExit) as error:
        parser.parse_args(["find-anchor", "--project", "/synthetic", "draft.md", "--manuscript", "draft.md", "--quote", "Room"])
    assert error.value.code == 2
    assert "Supply manuscript as either positional PATH or --manuscript, not both" in errors.getvalue()
    assert "In configured projects, PATH may be omitted entirely" in errors.getvalue()




@pytest.mark.parametrize(("updated", "state"), [
    ("\n\n## Chapter One\n\nThe **reading room** was open. 🦉 A visitor arrived.\n", "resolved"),
    ("## Chapter One\n\nThe **reading room** closed. 🦉 A visitor arrived.\n", "adjusted"),
    ("## Chapter One\n\nThe room closed.\n", "changed"),
    ("## Chapter One\n\n🦉 A visitor arrived.\n\n🦉 A visitor arrived.\n", "ambiguous"),
])
def test_editor_save_preserves_archive_and_exposes_review_state(manuscript_archive, updated, state):
    from lixity.manuscript_editing import ManuscriptStore

    project, manuscript, _claim, _dossier = manuscript_archive
    save_link(manuscript_archive)
    before = accepted_bytes(project)
    store = ManuscriptStore(project, manuscript)
    opened = store.open()
    saved = store.save(opened["document"], opened["revision"], "d" * 32, updated)
    review = api.review_manuscript_links(project, manuscript, include_context=True)
    assert review["current_source_sha256"] == saved["revision"]
    assert review["links"][0]["anchor_state"] == state
    assert review["review_needed_count"] == (0 if state == "resolved" else 1)
    assert accepted_bytes(project) == before


def test_paragraph_quote_index_matches_linear_scan():
    from types import SimpleNamespace

    from lixity.research.manuscript import _ParagraphQuoteIndex, _quote_occurrences

    paragraphs = [
        SimpleNamespace(text="Alpha beta gamma delta."),
        SimpleNamespace(text="Second paragraph with gamma delta epsilon."),
        SimpleNamespace(text="ab"),
        SimpleNamespace(text="Repeating xy and xy again."),
    ]
    index = _ParagraphQuoteIndex(paragraphs)
    for query in ("gamma delta", "Alpha", "not present", "xy", "ab", "epsilon."):
        expected = _quote_occurrences(paragraphs, query)
        actual = _quote_occurrences(paragraphs, query, index=index)
        assert [(p.text, off) for p, off in actual] == [(p.text, off) for p, off in expected]


def test_source_path_accepts_parent_symlink_and_rejects_escaping_symlinks(tmp_path):
    from lixity.research.manuscript import resolve_project_manuscript_path
    from lixity.research.repository import Repository

    real_parent = tmp_path / "real_parent"
    project = real_parent / "book"
    chapters = project / "chapters"
    chapters.mkdir(parents=True)
    manuscript = chapters / "ch1.md"
    manuscript.write_text("## Chapter One\n\nSynthetic prose.\n", encoding="utf-8")
    outside = tmp_path / "outside.md"
    outside.write_text("## Outside\n\nNot part of this project.\n", encoding="utf-8")

    # Simulate an OS parent symlink (such as macOS /var -> /private/var).
    alias_parent = tmp_path / "alias_parent"
    alias_parent.symlink_to(real_parent, target_is_directory=True)
    repo = Repository(alias_parent / "book")
    via_alias = alias_parent / "book" / "chapters" / "ch1.md"
    canonical, relative = resolve_project_manuscript_path(repo, via_alias)
    assert canonical == manuscript.resolve()
    assert relative == "chapters/ch1.md"

    # Contained internal aliases keep their relative identity even via an OS parent symlink.
    internal_link = project / "alias.md"
    internal_link.symlink_to(manuscript)
    alias_canonical, alias_relative = resolve_project_manuscript_path(
        repo, alias_parent / "book" / "alias.md"
    )
    assert alias_canonical == repo.root / "alias.md"
    assert alias_relative == "alias.md"

    # Escaping symlinks and parent traversal still fail.
    escape_link = project / "escape.md"
    escape_link.symlink_to(outside)
    with pytest.raises(ResearchError, match="escapes"):
        resolve_project_manuscript_path(repo, alias_parent / "book" / "escape.md")
    with pytest.raises(ResearchError, match="remain inside"):
        resolve_project_manuscript_path(repo, alias_parent / "book" / ".." / "outside.md")


def test_reconcile_manuscript_links_accepts_new_quote_in_single_batch_commit(manuscript_archive):
    project, manuscript, _claim, _dossier = manuscript_archive
    saved = save_link(manuscript_archive)
    manuscript.write_text(
        "## Chapter One\n\nThe room closed at midnight.\n",
        encoding="utf-8",
    )
    reviewed = api.review_manuscript_links(project, manuscript)
    row = reviewed["links"][0]
    assert row["anchor_state"] == "changed"
    result = api.reconcile_manuscript_links(
        project,
        manuscript,
        [
            {
                "link_id": saved["link_id"],
                "revision": row["revision"],
                "new_quote": "The room closed at midnight.",
                "line": 3,
                "reason": "Re-anchor to revised prose in batch",
            }
        ],
        expected_source_sha256=reviewed["current_source_sha256"],
        expected_project_id=reviewed["project_id"],
        expected_snapshot=reviewed["snapshot"],
    )
    assert len(result["accepted"]) == 1 and not result["skipped"]
    after = api.review_manuscript_links(project, manuscript)
    assert after["review_needed_count"] == 0
    assert after["links"][0]["anchor_state"] == "resolved"
    assert after["links"][0]["anchor"]["quote"] == "The room closed at midnight."


def test_research_gaps_excludes_retracted_manuscript_links_from_anchored_claims(manuscript_archive):
    project, manuscript, claim, dossier = manuscript_archive
    other = api.create_claim(
        project, title="Visitor", statement="A visitor arrived.", dossier_id=dossier
    )["claim_id"]
    first_link = save_link(manuscript_archive)
    save_link((project, manuscript, other, dossier), selection=selection("reading room"))

    before = api.research_gaps(project)
    assert before["schema_version"] == "research-gaps-local/1"
    assert before["summary"]["total_claims"] == 2
    assert before["summary"]["unanchored_claims"] == 0
    assert before["unanchored_claims"] == []

    snapshot = Repository(project).snapshot()
    api.retract_manuscript_link(
        project,
        manuscript,
        first_link["link_id"],
        expected_revision=1,
        reason="Retracted during gap audit",
        expected_project_id=snapshot.project.id,
        expected_snapshot=snapshot.digest,
    )

    after = api.research_gaps(project)
    assert after["schema_version"] == "research-gaps-local/1"
    assert after["summary"]["unanchored_claims"] == 1
    assert [entry["claim_id"] for entry in after["unanchored_claims"]] == [claim]
    detailed = api.research_gaps(project, dossier_id=dossier)
    assert {row["claim_id"]: row["manuscript_anchor_count"] for row in detailed["claims"]} == {claim: 0, other: 1}
    assert first_link["link_id"] not in [row["link_id"] for row in api.list_manuscript_links(project)["links"]]
    history = api.list_manuscript_links(project, include_retracted=True)["links"]
    retracted_row = next(row for row in history if row["link_id"] == first_link["link_id"])
    assert retracted_row["state"] == "retracted"
