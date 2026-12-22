"""Computed dossier text follows saved manuscript measurements without archive writes."""

import json
from unittest.mock import patch
from urllib.parse import urlencode

from lixity.analyzer import CorpusAnalyzer
from lixity.cli import main
from lixity.research import api
from lixity.research.dossiers import _get_dossier
from lixity.research.repository import Repository
from tests.support import LoopbackServer, make_handler

_SUMMARY = "<!-- lixity:metrics corpus_summary -->"
_TABLE = "<!-- lixity:metrics chapter_table -->"
_BODY = f"An authored reading.\n\n## Measurements\n\n{_SUMMARY}\n\n{_TABLE}\n\n```md\n{_TABLE}\n```\n"


def test_dossier_metric_view_refreshes_without_revising_the_archive(tmp_path):
    api.init(tmp_path, title="Synthetic archive")
    (tmp_path / "lixity.toml").write_text('manuscript = "draft.md"\nchapter_regex = "^## (.+)$"\n')
    manuscript = tmp_path / "draft.md"
    manuscript.write_text("## First\n\nMira arrived early.\n\n## Second\n\nThe ferry left.\n")
    dossier_id = api.create_dossier(tmp_path, "Read in context", _BODY)["dossier_id"]
    repository = Repository(tmp_path)
    snapshot = repository.snapshot()
    before = {path: path.read_bytes() for path in repository.data.rglob("*") if path.is_file()}

    result = api.get_dossier(tmp_path, dossier_id)
    assert result["body"] == _BODY
    assert "- Words: 6" in result["display_body"]
    assert "| 1 | 3 | 1 | 3.00 | 0.00 |" in result["display_body"]
    assert "| 2 | 3 | 1 | 3.00 | 0.00 |" in result["display_body"]
    assert result["display_body"].count(_TABLE) == 1
    assert result["display_body"].startswith("An authored reading.")

    manuscript.write_text("## First\n\nMira arrived two days early.\n\n## Second\n\nThe ferry left.\n")
    refreshed = api.get_dossier(tmp_path, dossier_id)
    assert "- Words: 8" in refreshed["display_body"]
    assert "| 1 | 5 | 1 | 5.00 | 0.00 |" in refreshed["display_body"]
    assert refreshed["revision"] == result["revision"] == 1
    assert refreshed["snapshot"] == result["snapshot"] == snapshot.digest
    assert "display_body" not in api.get_dossier(tmp_path, dossier_id, revision=1)
    assert "display_body" not in _get_dossier(repository, snapshot, dossier_id)
    assert before == {path: path.read_bytes() for path in repository.data.rglob("*") if path.is_file()}


def test_unavailable_metric_source_preserves_dossier_read(tmp_path):
    project = tmp_path / "project"
    api.init(project, title="Synthetic archive")
    (project / "lixity.toml").write_text('manuscript = "absent.md"\n')
    dossier = api.create_dossier(project, "Notes", _SUMMARY)["dossier_id"]
    missing = api.get_dossier(project, dossier)
    assert missing["body"] == _SUMMARY
    assert "could not be calculated" in missing["display_body"]

    outside = tmp_path / "another-project.md"
    outside.write_text("## Other manuscript\n\nUnrelated excerpt.\n")
    # A configured manuscript may not escape the research project.
    (project / "lixity.toml").write_text('manuscript = "../another-project.md"\n')
    invalid = api.get_dossier(project, dossier)
    assert invalid["body"] == _SUMMARY
    assert invalid["display_body"] == missing["display_body"]


def test_workspace_current_dossier_reads_use_the_selected_edition(tmp_path):
    api.init(tmp_path, title="Synthetic archive")
    (tmp_path / "lixity.toml").write_text('manuscript = "default.md"\nchapter_regex = "^## (.+)$"\n')
    (tmp_path / "default.md").write_text("## Default\n\nMira arrived.\n")
    selected = tmp_path / "selected.md"
    selected.write_text("## Selected\n\nMira arrived this morning.\n")
    dossier = api.create_dossier(tmp_path, "Notes", _SUMMARY)["dossier_id"]
    handler = make_handler(tmp_path, source_input=selected, research_dir=tmp_path)
    handler.refresh()
    record = "/api/research/record?" + urlencode({"kind": "dossier", "id": dossier})
    detail = "/api/research/dossiers?" + urlencode({"id": dossier})
    with LoopbackServer(handler) as server:
        for route in (record, detail):
            status, data = server.request_json(route)
            assert status == 200 and "- Words: 4" in data["display_body"]
            status, pinned = server.request_json(route + "&revision=1")
            assert status == 200 and "display_body" not in pinned
        selected.write_text("## Selected\n\nMira arrived early this morning.\n")
        status, fresh = server.request_json(record)
        assert status == 200 and "- Words: 5" in fresh["display_body"]
        assert fresh["record"]["body"] == _SUMMARY


def test_current_dossier_command_shows_metrics_and_preserves_the_markdown(tmp_path, capsys):
    api.init(tmp_path, title="Synthetic archive")
    (tmp_path / "lixity.toml").write_text('manuscript = "draft.md"\n')
    (tmp_path / "draft.md").write_text("## First\n\nMira arrived early.\n")
    dossier = api.create_dossier(tmp_path, "Notes", _SUMMARY)["dossier_id"]
    command = ["research", "dossier", dossier, "--project", str(tmp_path)]

    assert main([*command, "--format", "text"]) == 0
    assert "- Words: 3" in capsys.readouterr().out
    assert main([*command, "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["record"]["body"] == _SUMMARY and "- Words: 3" in result["display_body"]
    assert main([*command, "--body-only", "--format", "text"]) == 0
    assert capsys.readouterr().out.strip() == _SUMMARY


def test_repeated_dossier_reads_reuse_only_the_same_source_and_settings(tmp_path):
    api.init(tmp_path, title="Synthetic archive")
    settings = tmp_path / "lixity.toml"
    settings.write_text('manuscript = "draft.md"\nchapter_regex = "^## (.+)$"\n')
    manuscript = tmp_path / "draft.md"
    manuscript.write_text("## First\n\nMira arrived early.\n\n## Second\n\nThe ferry left.\n")
    dossier = api.create_dossier(tmp_path, "Notes", _BODY)["dossier_id"]
    analyze = CorpusAnalyzer.analyze_text
    with patch.object(CorpusAnalyzer, "analyze_text", autospec=True, side_effect=analyze) as measured:
        first = api.get_dossier(tmp_path, dossier)
        assert api.get_dossier(tmp_path, dossier)["display_body"] == first["display_body"]
        assert measured.call_count == 1

        manuscript.write_text("## First\n\nMira arrived very early.\n\n## Second\n\nThe ferry left.\n")
        refreshed = api.get_dossier(tmp_path, dossier)
        assert "- Words: 7" in refreshed["display_body"]
        assert measured.call_count == 2

        settings.write_text('manuscript = "draft.md"\nchapter_regex = "^## (First)$"\n')
        reconfigured = api.get_dossier(tmp_path, dossier)
        assert "\n| 2 |" not in reconfigured["display_body"]
        assert measured.call_count == 3
