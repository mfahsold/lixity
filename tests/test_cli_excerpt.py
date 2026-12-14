"""CLI contract tests for lixity excerpt (selectors, formats, settings, strict)."""

from __future__ import annotations

import contextlib
import io
import json

import pytest

from lixity.cli import main
from lixity.pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config

MANUSCRIPT = (
    "## Kapitel 1\n\n"
    "Erster Absatz.\n\n"
    "<!-- LIXITY-MARKER id=\"ab12cd34\" kind=\"todo\" state=\"open\" note=\"Datum\" -->\n"
    "Zweiter Absatz.\n\n"
    "## Kapitel 2\n\n"
    "Dritter Absatz.\n"
)


def run_cli(*arguments):
    output, errors = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
        status = main(list(arguments))
    return status, output.getvalue(), errors.getvalue()


@pytest.fixture
def project(tmp_path):
    (tmp_path / "manuscript.md").write_text(MANUSCRIPT, encoding="utf-8")
    return tmp_path


def test_default_text_output(project):
    status, out, err = run_cli("excerpt", str(project / "manuscript.md"), "--paragraph", "1")
    assert status == 0
    assert "Erster Absatz." in out
    assert "lixity-excerpt/1" in out
    assert err == ""


def test_json_output(project):
    status, out, _ = run_cli("excerpt", str(project / "manuscript.md"), "--paragraph", "1", "--json")
    assert status == 0
    data = json.loads(out)
    assert data["schema_version"] == "lixity-excerpt/1"
    assert data["options"]["format"] == "json"
    assert data["selection"]["resolved"][0]["index"] == 0


def test_range_chapter_and_context(project):
    path = str(project / "manuscript.md")
    status, out, _ = run_cli("excerpt", path, "--range", "1-2", "--json")
    assert status == 0
    assert len(json.loads(out)["selection"]["resolved"]) == 2
    status, out, _ = run_cli("excerpt", path, "--chapter", "2", "--json")
    assert status == 0
    assert all(span["chapter"] == 2 for span in json.loads(out)["spans"])
    status, out, _ = run_cli("excerpt", path, "--paragraph", "2", "--context", "1", "--json")
    assert status == 0
    roles = [span["role"] for span in json.loads(out)["spans"]]
    assert roles == ["context_before", "selection", "context_after"]


def test_marks_and_marker_states(project):
    path = str(project / "manuscript.md")
    status, out, _ = run_cli("excerpt", path, "--paragraph", "2", "--marks", "markers", "--json")
    assert status == 0
    assert json.loads(out)["marks"][0]["state"] == "open"
    status, out, _ = run_cli(
        "excerpt", path, "--paragraph", "2", "--marks", "markers",
        "--marker-states", "done", "--json",
    )
    assert status == 0
    assert json.loads(out)["marks"] == []


def test_selection_inline_and_file(project, tmp_path):
    path = str(project / "manuscript.md")
    config, _ = resolve_document_config(MANUSCRIPT, "de")
    paragraph = document_paragraph_texts(MANUSCRIPT, config)[0]
    selection = {
        "kind": "user_selection", **paragraph_identity(paragraph),
        "start": 0, "end": 6, "quote": paragraph.text[:6],
    }
    for arguments in (
        ("--selection", json.dumps(selection)),
        ("--selection-file", str(tmp_path / "selection.json")),
    ):
        if arguments[0] == "--selection-file":
            (tmp_path / "selection.json").write_text(json.dumps(selection), encoding="utf-8")
        status, out, _ = run_cli("excerpt", path, *arguments, "--json")
        assert status == 0
        data = json.loads(out)
        assert data["text"] == paragraph.text[:6]
        assert data["spans"][0]["offsets"]["unit"] == "unicode_codepoint"


def test_project_settings_are_defaults_and_explicit_wins(project):
    (project / "lixity.toml").write_text(
        '[excerpt]\ncontext = 1\nformat = "json"\nmarks = ["markers"]\n', encoding="utf-8",
    )
    path = str(project / "manuscript.md")
    status, out, _ = run_cli("excerpt", path, "--paragraph", "2")
    assert status == 0
    data = json.loads(out)
    assert data["options"]["context"] == 1
    assert data["options"]["marks"] == ["markers"]
    status, out, _ = run_cli("excerpt", path, "--paragraph", "2", "--format", "text")
    assert status == 0
    assert "lixity-excerpt/1" in out and not out.lstrip().startswith("{")


def test_strict_and_lenient_research_without_archive(project):
    path = str(project / "manuscript.md")
    status, out, err = run_cli("excerpt", path, "--paragraph", "1", "--marks", "research")
    assert status == 0
    assert "research_not_initialized" in err
    assert "Erster Absatz." in out
    status, _out, err = run_cli(
        "excerpt", path, "--paragraph", "1", "--marks", "research", "--strict",
    )
    assert status == 1
    assert "research_not_initialized" in err


def test_invalid_selection_and_option_conflicts(project):
    path = str(project / "manuscript.md")
    status, _out, err = run_cli("excerpt", path, "--paragraph", "99")
    assert status == 1
    assert "selection_out_of_range" in err
    with pytest.raises(SystemExit):
        run_cli("excerpt", path, "--paragraph", "1", "--json", "--format", "text")


def test_output_file(project, tmp_path):
    target = tmp_path / "excerpt.txt"
    status, out, _ = run_cli(
        "excerpt", str(project / "manuscript.md"), "--paragraph", "1", "-o", str(target),
    )
    assert status == 0
    assert out == ""
    assert "Erster Absatz." in target.read_text(encoding="utf-8")
