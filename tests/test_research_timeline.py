"""Chronology is a conservative read-only view of author-entered claim periods."""

import pytest

from lixity.io import FileUtils
from lixity.research import api
from lixity.research.models import Activity, Reference
from lixity.research.repository import Repository


def authoritative_bytes(project):
    return {path.relative_to(project): path.read_bytes()
            for path in (project / "research").rglob("*") if path.is_file()}


def advance_archive(project, target):
    dossier = api.create_dossier(project, "Synthetic notes", "Synthetic unchanged notes.")["dossier_id"]
    claim = api.create_claim(project, title="Synthetic claim", statement="The gate opened.", time_period="1912",
                             dossier_id=dossier)["claim_id"]
    if target >= 2:
        current = api.get_record(project, "claim", claim)
        api.revise_record(project, "claim", claim, changes={"place": "Garden"},
                          expected_snapshot=current["snapshot"], expected_revision=1,
                          change_kind="correction", reason="Synthetic scope correction.")
    if target >= 3:
        source = project / "synthetic-source.txt"
        source.write_text("A synthetic note records an opened gate.\n", encoding="utf-8")
        captured = api.ingest(project, source, allow_retention=True, context={"external_reference": {
            "provider": "zotero", "server_id": "synthetic-server", "library": "users/0",
            "item_key": "ABCDEFGH", "attachment_key": "IJKLMNOP", "item_version": 1, "attachment_version": 1,
        }})
    if target >= 4:
        repository = Repository(project)
        snapshot = repository.snapshot()
        activity = Activity(**api.envelope(snapshot.project.id, "synthetic-author"),
                            schema_version="research-local/4",
                            source_version_ref=Reference(id=captured["source_version_id"]),
                            operation="extract_ocr", implementation="tesseract-cli/1")
        repository.commit([activity], {}, snapshot)
    if target >= 5:
        decision = api.record_decision(project, title="Synthetic choice", rationale="Keep the garden scene.",
                                       dossier_ids=[dossier])["decision_id"]
        snapshot = Repository(project).snapshot()
        api.acknowledge_decision(project, decision, dossier, expected_snapshot=snapshot.digest,
                                expected_decision_revision=1, expected_dossier_revision=1, status="applied")
    return dossier, claim


@pytest.mark.parametrize("version", [1, 2, 3, 4, 5])
def test_reading_timeline_and_relations_preserves_legacy_archive_bytes(tmp_path, version):
    project = tmp_path / "project"
    api.init(project, title="Synthetic chronology archive")
    dossier, claim = advance_archive(project, version)
    repository = Repository(project)
    assert repository.snapshot().manifest.schema_version == f"research-manifest-local/{version}"
    before = authoritative_bytes(project)
    timeline = api.timeline(project, dossier_id=dossier)
    relations = api.list_claim_relations(project)
    assert timeline["dated"][0]["claim_id"] == claim
    assert relations["relations"] == []
    assert relations["archive_schema_version"] == f"research-manifest-local/{version}"
    assert authoritative_bytes(project) == before


@pytest.mark.parametrize("label,start,end,precision", [
    ("0001", "0001-01-01", "0001-12-31", "year"),
    ("1912", "1912-01-01", "1912-12-31", "year"),
    ("1912–1914", "1912-01-01", "1914-12-31", "year"),
    ("1912 - 1914", "1912-01-01", "1914-12-31", "year"),
    ("2000-02-29", "2000-02-29", "2000-02-29", "day"),
    ("1912-05", "1912-05-01", "1912-05-31", "month"),
    ("2024-02", "2024-02-01", "2024-02-29", "month"),
    ("1912-05/1912-06", "1912-05-01", "1912-06-30", "month"),
    ("1912-05 – 1912-06", "1912-05-01", "1912-06-30", "month"),
    ("1912-05-01 / 1912-05-03", "1912-05-01", "1912-05-03", "day"),
    ("1912-05-01 - 1912-05-03", "1912-05-01", "1912-05-03", "day"),
])
def test_explicit_calendar_periods_keep_label_and_precision(tmp_path, label, start, end, precision):
    project = tmp_path / "project"
    api.init(project, title="Synthetic chronology archive")
    api.create_claim(project, title="Gate", statement="The gate opened.", time_period=label)
    row = api.timeline(project)["dated"][0]
    assert row["time_period"] == label
    assert row["period"] == {"start": start, "end": end, "precision": precision}


@pytest.mark.parametrize("label,reason", [
    (None, "missing"), ("autumn 1912", "unrecognized"), ("44 BCE", "unrecognized"),
    ("2019-02-29", "invalid"), ("0000", "invalid"), ("1912-13", "invalid"),
    ("1914–1912", "invalid"), ("1912-05-03 / 1912-05-01", "invalid"),
    ("1912-05 – 1914", "unrecognized"), ("1912-05-01 - 1912-06", "unrecognized"),
])
def test_unplaced_periods_remain_visible_without_created_date_fallback(tmp_path, label, reason):
    project = tmp_path / "project"
    api.init(project, title="Synthetic chronology archive")
    identifier = api.create_claim(project, title="Gate", statement="The gate opened.", time_period=label)["claim_id"]
    result = api.timeline(project)
    assert result["dated"] == []
    assert result["unplaced"][0]["claim_id"] == identifier
    assert result["unplaced"][0]["time_period"] == label
    assert result["unplaced"][0]["reason"] == reason


def test_chronology_uses_latest_claim_scope_and_period_order_not_creation_order(tmp_path):
    project = tmp_path / "project"
    api.init(project, title="Synthetic chronology archive")
    dossier = api.create_dossier(project, "Garden", "Synthetic garden notes.")["dossier_id"]
    late = api.create_claim(project, title="Later", statement="The leaves fell.", time_period="1914",
                            dossier_id=dossier)["claim_id"]
    early = api.create_claim(project, title="Earlier", statement="The gate opened.", time_period="1912",
                             dossier_id=dossier)["claim_id"]
    api.create_claim(project, title="Other dossier", statement="The rain stopped.", time_period="1900")
    current = api.get_record(project, "claim", late)
    api.revise_record(project, "claim", late, changes={"time_period": "1910", "actors": ["Gardener"]},
                      expected_snapshot=current["snapshot"], expected_revision=1,
                      change_kind="correction", reason="Author revised the period.")
    before = authoritative_bytes(project)
    result = api.timeline(project, dossier_id=dossier)
    assert [row["claim_id"] for row in result["dated"]] == [late, early]
    assert result["dated"][0]["revision"] == 2
    assert result["dated"][0]["actors"] == ["Gardener"]
    assert result["dated"][0]["dossier_id"] == dossier
    assert result["dated"][0]["dossier_revision"] == 1
    assert authoritative_bytes(project) == before

def test_unplaceable_period_warns_without_blocking_the_claim(tmp_path):
    project = tmp_path / "project"
    api.init(project, title="Synthetic chronology archive")
    blocked = api.create_claim(project, title="Approximate", statement="The gate opened.",
                               time_period="circa 1925")
    assert blocked["warnings"] and "not placed in the chronology" in blocked["warnings"][0]
    placed = api.create_claim(project, title="Month", statement="The gate opened.", time_period="2026-03")
    assert placed["warnings"] == []
    assert [row["title"] for row in api.timeline(project)["dated"]] == ["Month"]

    # A claim revision to an unplaceable period warns as well; omission of the
    # snapshot follows the CLI ergonomics and still checks the reviewed revision.
    revised = api.revise_record(
        project, "claim", blocked["claim_id"], changes={"time_period": "present day"},
        expected_revision=1, change_kind="supersession", reason="Synthetic wording update.")
    assert revised["record"]["revision"] == 2
    assert revised["warnings"] and "present day" in revised["warnings"][0]


def test_story_timeline_orders_only_reviewed_precedence_and_preserves_partial_groups(tmp_path):
    project = tmp_path / "project"
    api.init(project, title="Synthetic story chronology")
    dossier = api.create_dossier(project, "Chapter planning", "Story notes.")["dossier_id"]

    def claim(title, in_dossier=True):
        return api.create_claim(project, title=title, statement=f"{title} happens in the draft.",
                                dossier_id=dossier if in_dossier else None)["claim_id"]

    before = claim("Z opens")
    after = claim("A closes")
    fork = claim("B forks")
    fork_left = claim("C leaves")
    fork_right = claim("D stays")
    cycle = claim("E loops")
    cycle_next = claim("F repeats")
    isolated = claim("G no link")
    stale = claim("H outdated")
    foreign = claim("I elsewhere", in_dossier=False)

    def precedes(start, end):
        return api.create_claim_relation(project, start, end, relation="precedes")["relation_id"]

    ordered_link = precedes(before, after)
    precedes(fork, fork_left)
    precedes(fork, fork_right)
    precedes(cycle, cycle_next)
    precedes(cycle_next, cycle)
    stale_link = precedes(stale, after)
    foreign_link = precedes(foreign, after)
    api.create_claim_relation(project, isolated, before, relation="results_in")
    api.revise_record(project, "claim", stale, changes={"place": "Yard"}, expected_revision=1,
                      change_kind="correction", reason="Confirm that the earlier order needs review.")
    accepted = authoritative_bytes(project)

    result = api.timeline(project, dossier_id=dossier, mode="story")
    assert result["schema_version"] == "research-timeline-local/2"
    assert result["mode"] == "story"
    assert result["snapshot"] == Repository(project).snapshot().digest
    groups = {item["state"]: item for item in result["groups"]}
    assert [entry["claim_id"] for entry in groups["ordered"]["entries"]] == [before, after]
    assert [link["relation_id"] for link in groups["ordered"]["relations"]] == [ordered_link]
    assert [entry["claim_id"] for entry in groups["partial"]["entries"]] == [fork, fork_left, fork_right]
    assert {entry["claim_id"] for entry in groups["cycle"]["entries"]} == {cycle, cycle_next}
    assert {entry["claim_id"]: entry["reason"] for entry in result["unplaced"]} == {
        isolated: "unconnected",
        stale: "review_needed",
    }
    needed, = result["review_needed"]
    assert needed["relation_id"] == stale_link and needed["review_needed"]
    assert needed["from_claim"]["revision"] == 1
    assert needed["from_claim"]["current_revision"] == 2
    assert any(link["relation_id"] == foreign_link for group in api.timeline(project, mode="story")["groups"]
               for link in group["relations"])
    assert authoritative_bytes(project) == accepted


def test_precedence_revisions_upgrade_only_on_use_and_preserve_earlier_versions(tmp_path):
    project = tmp_path / "project"
    api.init(project, title="Synthetic relation compatibility")
    first = api.create_claim(project, title="Before", statement="First event.")["claim_id"]
    second = api.create_claim(project, title="After", statement="Second event.")["claim_id"]
    repository = Repository(project)
    identity = api.create_claim_relation(project, first, second, relation="results_in")["relation_id"]
    before = authoritative_bytes(project)
    assert repository.snapshot().manifest.schema_version == "research-manifest-local/6"
    assert api.timeline(project, mode="story")["groups"] == []
    assert authoritative_bytes(project) == before

    def change(revision, relation):
        return api.revise_record(project, "claim_relation", identity, changes={"relation": relation},
                                 expected_revision=revision, change_kind="correction",
                                 reason="Record which author assertion this link expresses.")

    upgraded = change(1, "precedes")
    assert upgraded["record"]["schema_version"] == "research-local/10"
    assert repository.snapshot().manifest.schema_version == "research-manifest-local/10"
    assert api.timeline(project, mode="story")["groups"][0]["state"] == "ordered"
    latest = change(2, "causes")
    assert latest["record"]["schema_version"] == "research-local/10"
    assert repository.snapshot().manifest.schema_version == "research-manifest-local/10"
    assert api.timeline(project, mode="story")["groups"] == []
    stored = repository.snapshot().revisions[(identity, 1)]
    assert stored.schema_version == "research-local/6"


def test_reading_order_uses_all_current_anchors_from_the_selected_edition(tmp_path):
    project = tmp_path / "project"
    api.init(project, title="Synthetic reading order")
    (project / "lixity.toml").write_text(
        'manuscript = "draft.md"\n[manuscript_editions.en]\n'
        'title = "Draft"\nlanguage = "en"\npath = "draft.md"\n'
        '[manuscript_editions.de]\ntitle = "Entwurf"\nlanguage = "de"\npath = "entwurf.md"\n',
        encoding="utf-8",
    )
    english = project / "draft.md"
    german = project / "entwurf.md"
    english.write_bytes(b"## Opening\n\nThe gate opens.\n\nA bus departs.\n\nAnother gate opens.\n")
    german.write_text("## Beginn\n\nEin Bus fährt los.\n\nDas Tor öffnet sich.\n", encoding="utf-8")
    gate = api.create_claim(project, title="Gate", statement="A gate opens.")["claim_id"]
    bus = api.create_claim(project, title="Bus", statement="A bus departs.")["claim_id"]
    missing = api.create_claim(project, title="Other", statement="An unlinked observation.")["claim_id"]

    def link(manuscript, quote, claim, language):
        found = api.resolve_manuscript_anchor(project, manuscript, query=quote, language=language)
        return api.link_manuscript_claim(
            project, manuscript, claim, claim_revision=1,
            selection={key: found[key] for key in ("start_line", "end_line", "paragraph_sha256", "start", "end", "quote")},
            expected_snapshot=found["snapshot"], expected_project_id=found["project_id"],
            expected_source_sha256=FileUtils.read_source_snapshot(str(manuscript))[1],
            allow_retention=True, language=language,
        )

    link(english, "The gate opens.", gate, "en")
    link(english, "A bus departs.", bus, "en")
    link(english, "Another gate opens.", gate, "en")
    link(german, "Ein Bus fährt los.", bus, "de")
    link(german, "Das Tor öffnet sich.", gate, "de")
    before = authoritative_bytes(project)

    first = api.timeline(project, mode="reading")
    assert first["mode"] == "reading" and first["schema_version"] == "research-timeline-local/2"
    assert first["source_path"] == "draft.md" and first["source_state"] == "available"
    assert [entry["claim_id"] for entry in first["entries"]] == [gate, bus, gate]
    assert [entry["start_line"] for entry in first["entries"]] == [3, 5, 7]
    assert [(entry["claim_id"], entry["reason"]) for entry in first["unplaced"]] == [(missing, "unanchored")]
    translation = api.timeline(project, mode="reading", edition="de")
    assert [entry["claim_id"] for entry in translation["entries"]] == [bus, gate]

    german.write_text("## Beginn\n\nEin Bus fährt los.\n\nDas Tor bleibt zu.\n", encoding="utf-8")
    changed = api.timeline(project, mode="reading", edition="de")
    assert [entry["claim_id"] for entry in changed["entries"]] == [bus]
    assert {item["claim_id"]: item["reason"] for item in changed["unplaced"]} == {
        gate: "anchor_review_needed",
        missing: "unanchored",
    }
    german.unlink()
    unavailable = api.timeline(project, mode="reading", edition="de")
    assert unavailable["source_state"] == "missing" and unavailable["entries"] == []
    assert {entry["reason"] for entry in unavailable["unplaced"]} == {"source_unavailable"}
    assert authoritative_bytes(project) == before
