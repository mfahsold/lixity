"""Contract checks for local model suggestions using synthetic manuscripts."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from lixity.research import passage_suggestions as suggestions
from lixity.research.repository import ResearchError


def hit(quote, start, *, kind="location", attributes=None):
    return SimpleNamespace(
        extraction_class=kind, extraction_text=quote, attributes=attributes,
        char_interval=SimpleNamespace(start_pos=start, end_pos=start + len(quote)),
    )


def test_local_suggestions_use_displayed_text_and_reject_nonliteral_offsets(tmp_path, monkeypatch):
    (tmp_path / "lixity.toml").write_text('language = "de"\n', encoding="utf-8")
    manuscript = tmp_path / "draft.md"
    manuscript.write_text("# Titel\n\n## Tor\n\n🧭 **Osttor** und Südkai.\n\nOsttor im Anhang.", encoding="utf-8")

    def extract(parts, kind, model, port):
        assert [p.text for p in parts] == ["🧭 Osttor und Südkai."]
        assert (kind, model, port) == ("location", "gemma4:test", 11434)
        return [SimpleNamespace(document_id="0", extractions=[
            hit("Osttor", 2), hit("osttor", 2), hit("Osttor", 2), hit("Südkai", 12),
        ])]

    monkeypatch.setattr(suggestions, "_extract", extract)
    result = suggestions.passage_suggestions(
        tmp_path, manuscript, start_line=5, end_line=None, kind="location",
        model="gemma4:test", port=11434, language=None,
    )
    assert result["language"] == "de"
    assert result["source_path"] == "draft.md"
    assert result["rejected"] == 2
    [candidate] = result["suggestions"]
    assert candidate["selection"]["start"] == 2
    assert candidate["verification"] == "unreviewed"
    assert not (tmp_path / ".lixity").exists()


def test_relocation_keeps_reported_status_and_rejects_unquoted_attributes():
    text = "Ivo said Mara went from East Gate to Dock Nine."
    paragraph = suggestions.ParagraphText(1, 1, text)
    attributes = {"person": "Mara", "origin": "East Gate", "destination": "Dock Nine", "status": "reported"}
    assert suggestions._validated_span(hit(text, 0, kind="relocation", attributes=attributes), paragraph,
                                       "relocation", "en") == (0, len(text), text, attributes)
    subordinate = "Mara went from East Gate to Dock Nine."
    attributes["status"] = "narrated"
    assert suggestions._validated_span(
        hit(subordinate, text.index(subordinate), kind="relocation", attributes=attributes),
        paragraph, "relocation", "en",
    ) is None
    attributes["destination"] = "Dock Ten"
    assert suggestions._validated_span(hit(text, 0, kind="relocation", attributes=attributes), paragraph,
                                       "relocation", "en") is None


def test_rejects_ambiguous_names_and_remote_models(tmp_path: Path):
    paragraph = suggestions.ParagraphText(1, 1, "East Gate, then East Gate.")
    assert suggestions._validated_span(hit("East Gate", 0), paragraph, "location", "en") is None
    with pytest.raises(ResearchError, match="installed local Ollama model"):
        suggestions.passage_suggestions(
            tmp_path, "draft.md", start_line=1, end_line=None, kind="location",
            model="gemma4:cloud", port=11434, language="en",
        )


def test_cli_uses_local_project_and_reports_unreviewed_proposals(tmp_path, monkeypatch, capsys):
    import json

    from lixity.cli import main

    (tmp_path / "lixity.toml").write_text('manuscript = "draft.md"\n', encoding="utf-8")
    (tmp_path / "draft.md").write_text("# Novel\n\n## Chapter\n\nNora waited at Old White Gate.", encoding="utf-8")
    monkeypatch.setattr(suggestions, "_extract", lambda *_: [
        SimpleNamespace(document_id="0", extractions=[hit("Old White Gate", 15)]),
    ])
    assert main([
        "research", "passage-suggestions", "--project", str(tmp_path), "--start-line", "5",
        "--kind", "location", "--model", "local-model",
    ]) == 0
    data = json.loads(capsys.readouterr().out)
    [candidate] = data["suggestions"]
    assert candidate["selection"]["quote"] == "Old White Gate"
    assert candidate["verification"] == "unreviewed"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["draft.md", "lixity.toml"]
