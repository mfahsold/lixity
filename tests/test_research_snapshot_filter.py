"""Filtered snapshots keep list commands fast on large archives."""

import json
from unittest.mock import patch

from lixity.cli import main
from lixity.research import api as research_api
from lixity.research.repository import Repository


def test_claim_list_reads_only_claim_records(tmp_path):
    root = str(tmp_path)
    research_api.init(root, title="Filtered archive", language="en")
    dossier = research_api.create_dossier(root, "Synthetic dossier", "Body", language="en")
    claim = research_api.create_claim(
        root, title="Synthetic claim", statement="Statement", dossier_id=dossier["dossier_id"])
    original = Repository.snapshot
    with patch.object(Repository, "snapshot", autospec=True, side_effect=original) as snapshot:
        result = research_api.list_claims(root)
    assert snapshot.call_args.kwargs["kinds"] == frozenset({"claim"})
    assert [item["id"] for item in result["claims"]] == [claim["claim_id"]]


def test_workspace_status_reads_only_metadata_and_matches_detailed_counts(tmp_path):
    from tests.support import LoopbackServer, make_handler, send

    root = tmp_path / "archive"
    research_api.init(root, title="Synthetic workspace status")
    source = tmp_path / "source.txt"
    source.write_text("A red lantern.\n\nA green door.")
    captured = research_api.ingest(root, source, allow_retention=True)
    dossier = research_api.create_dossier(root, "Review", "The signal changes.")["dossier_id"]
    research_api.create_claim(root, title="Signal", statement="A lamp moved.", dossier_id=dossier)
    research_api.record_decision(root, title="Keep the signal", rationale="The passage needs a landmark.")
    count_keys = ("sources_count", "dossiers_count", "claims_count", "decisions_count")
    handler = make_handler(root, research_dir=root)
    with LoopbackServer(handler) as server:
        detailed = send(server.port, "/api/research/status")
        assert detailed.status == 200 and detailed.json["sources"][0]["id"] == captured["source_id"]
        with patch.object(Repository, "_read_bytes", autospec=True, side_effect=Repository._read_bytes) as reads:
            compact = send(server.port, "/api/research/status?view=summary")
        assert compact.status == 200
        assert {key: compact.json[key] for key in count_keys} == {key: detailed.json[key] for key in count_keys}
        assert compact.json["project_id"] == detailed.json["project_id"]
        assert not {"sources", "dossiers", "claims", "decisions"} & compact.json.keys()
        revision_reads = [str(call.args[1]) for call in reads.call_args_list if "/revisions/" in str(call.args[1])]
        assert revision_reads and not any("/passage/" in path or "/extraction/" in path for path in revision_reads)
        assert send(server.port, "/api/research/status?view=unknown").status == 400
        assert send(server.port, "/api/research/status?view=summary&view=detail").status == 400
        research_api.withdraw(root, captured["source_id"], version_id=captured["source_version_id"])
        after = send(server.port, "/api/research/status?view=summary")
        assert after.status == 200 and after.json["sources_count"] == 0
        assert send(server.port, "/api/research/status").json["sources"] == []
        (root / "research" / "HEAD.json").write_text("corrupt")
        assert send(server.port, "/api/research/status?view=summary").status == 500


def test_filtered_snapshot_does_not_poison_the_full_cache(tmp_path):
    root = str(tmp_path)
    research_api.init(root, title="Filtered archive", language="en")
    research_api.create_dossier(root, "Synthetic dossier", "Body", language="en")
    repository = Repository(root)
    filtered = repository.snapshot(kinds=frozenset({"claim"}))
    full = repository.snapshot()
    assert set(filtered.records) <= set(full.records)
    assert len(full.records) > len(filtered.records)


def test_research_gaps_loads_snapshot_once(tmp_path):
    root = str(tmp_path)
    research_api.init(root, title="Gap archive", language="en")
    dossier = research_api.create_dossier(root, "Synthetic dossier", "Body", language="en")
    claim = research_api.create_claim(
        root,
        title="Synthetic claim",
        statement="Statement without evidence or date.",
        dossier_id=dossier["dossier_id"],
    )
    decision = research_api.record_decision(
        root,
        title="Synthetic decision",
        rationale="Pending editorial review.",
    )
    assert decision["decision_id"]
    original = Repository.snapshot
    with patch.object(Repository, "snapshot", autospec=True, side_effect=original) as snapshot:
        result = research_api.research_gaps(root)

    assert snapshot.call_count == 1
    assert snapshot.call_args.kwargs.get("kinds") is None
    assert result["schema_version"] == "research-gaps-local/1"
    assert result["ok"] is True
    assert result["summary"] == {
        "total_claims": 1,
        "total_decisions": 1,
        "unsupported_claims": 1,
        "disputed_claims": 0,
        "unanchored_claims": 1,
        "unplaced_timeline_claims": 1,
        "pending_decisions": 1,
    }
    assert [item["claim_id"] for item in result["unsupported_claims"]] == [claim["claim_id"]]
    assert [item["claim_id"] for item in result["unanchored_claims"]] == [claim["claim_id"]]
    assert [item["claim_id"] for item in result["unplaced_timeline_claims"]] == [claim["claim_id"]]
    assert result["pending_decisions"] == [{
        "decision_id": decision["decision_id"],
        "title": "Synthetic decision",
        "reasons": ["no_linked_dossier"],
    }]


def test_gaps_details_and_scope_distinguish_evidence_and_count_decisions_once(tmp_path, capsys):
    root = tmp_path / "archive"
    research_api.init(root, title="Synthetic revision notes", language="en")
    plot = research_api.create_dossier(root, "Story", "Plot notes")["dossier_id"]
    sources = research_api.create_dossier(root, "Sources", "Source notes")["dossier_id"]
    story = research_api.create_claim(
        root, title="Story", statement="The gate closes.", dossier_id=plot, time_period="After the bell",
    )["claim_id"]
    context = research_api.create_claim(
        root, title="Context", statement="The gate is green.", dossier_id=plot,
    )["claim_id"]
    outside = research_api.create_claim(
        root, title="Sources", statement="The gate has a lock.", dossier_id=sources, time_period="1924",
    )["claim_id"]
    source = tmp_path / "source.txt"
    source.write_text("A synthetic note about a gate that has a lock.", encoding="utf-8")
    retained = research_api.ingest(root, source, allow_retention=True)
    passage = research_api.get_source(root, retained["source_id"])["passages"][0]["id"]
    research_api.link_evidence(root, claim_id=context, passage_id=passage, relation="contextualizes")
    research_api.link_evidence(root, claim_id=outside, passage_id=passage, relation="supports")
    shared = research_api.record_decision(
        root, title="Shared decision", rationale="Review both dossiers.", dossier_ids=[plot, sources],
    )["decision_id"]
    inherited = research_api.record_decision(
        root, title="Claim decision", rationale="Review the referenced claim.", claim_id=story,
    )["decision_id"]
    snapshot = Repository(root).snapshot()
    detailed = research_api.research_gaps(root, details=True)
    assert detailed["schema_version"] == "research-gaps-local/2"
    assert detailed["dossier_id"] is None
    assert detailed["summary"]["pending_decisions"] == 2
    rows = {row["claim_id"]: row for row in detailed["claims"]}
    assert rows[story]["evidence_counts"]["total"] == 0
    assert rows[story]["timeline_placement"] == "unplaced"
    assert rows[story]["time_period"] == "After the bell"
    assert rows[story]["timeline_reason"] == "unrecognized"
    assert rows[context]["evidence_counts"] == {
        "supports": 0, "contradicts": 0, "qualifies": 0, "contextualizes": 1, "total": 1,
    }
    assert rows[context]["timeline_reason"] == "missing"
    assert rows[outside]["evidence_counts"]["supports"] == 1
    assert rows[outside]["timeline_placement"] == "dated"
    assert rows[outside]["timeline_reason"] is None

    research_api.acknowledge_decision(
        root, shared, plot, expected_snapshot=snapshot.digest,
        expected_decision_revision=1, expected_dossier_revision=1, status="applied",
    )
    before = Repository(root).snapshot()
    assert main(["research", "gaps", "--project", str(root), "--dossier-id", plot]) == 0
    scoped = json.loads(capsys.readouterr().out)
    assert scoped["schema_version"] == "research-gaps-local/2"
    assert scoped["dossier_id"] == plot
    assert [row["claim_id"] for row in scoped["claims"]] == [story, context]
    assert scoped["summary"]["total_decisions"] == 2
    assert scoped["pending_decisions"] == [{
        "decision_id": inherited,
        "title": "Claim decision",
        "reasons": ["decision_after_dossier"],
    }]
    assert Repository(root).snapshot().digest == before.digest

    missing = "urn:uuid:00000000-0000-4000-8000-000000000001"
    assert main(["research", "gaps", "--project", str(root), "--dossier-id", missing]) != 0
    assert "Dossier not found" in capsys.readouterr().err
