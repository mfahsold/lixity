"""Character report refreshes preserve authored text and accepted revisions."""

import json
from pathlib import Path
from urllib.parse import urlencode

import pytest
from support import LoopbackServer, make_handler

from lixity.research import api
from lixity.research.dossier_analysis import (
    _LEGACY_REPORTS,
    mark_character_analysis,
    prepare_character_analysis,
)
from lixity.research.dossier_pdf import compose_dossier_pdf
from lixity.research.models import Reference
from lixity.research.repository import ResearchConflictError
from lixity.research.sections import update_section
from lixity.server.pdf_context import manuscript_pdf_token, research_context_token
from tests.research_support import capture_research, revise_record


def _legacy_report(title: str, *, previous_label: bool, evidence: str = "Mira closed the gate.") -> str:
    summary, table, excerpts, old_gap, new_gap = _LEGACY_REPORTS[title]
    return (f"## {title}\n\n### {summary}\n\n- **{old_gap if previous_label else new_gap}:** 1\n\n"
            f"### {table}\n\n| 1 | 2 |\n\n### {excerpts}\n\n> {evidence}")


@pytest.mark.parametrize("heading", _LEGACY_REPORTS)
def test_legacy_copy_projection_ignores_only_confirmed_label_change(tmp_path: Path, heading: str) -> None:
    api.init(tmp_path, title="Synthetic review")
    authored = "## Author notes\n\nKeep the old key symbolic.\n\n```markdown\n" + _legacy_report(
        heading, previous_label=True, evidence="Literal fenced example.",
    ) + "\n```"
    earlier = _legacy_report(heading, previous_label=True)
    later = _legacy_report(heading, previous_label=False)
    separate = _legacy_report(heading, previous_label=False, evidence="Mira did not close the gate.")
    raw = "\n\n".join((authored, earlier, later, separate, "## Ending\n\nKeep the running joke."))
    created = api.create_dossier(tmp_path, "Character: Mira", raw, tags=["manuscript-draft", "character"])
    dossier = api.get_dossier(tmp_path, created["dossier_id"])
    assert dossier["body"] == raw
    display = dossier["display_body"]
    assert display.startswith(authored)
    assert display.count("Mira closed the gate.") == 1
    assert display.count("Mira did not close the gate.") == 1
    assert f"## {heading} (1)" in display and f"## {heading} (2)" in display
    assert display.endswith("## Ending\n\nKeep the running joke.")
    manual = api.create_dossier(tmp_path, "Named notes", raw, tags=["character"])
    assert "display_body" not in api.get_dossier(tmp_path, manual["dossier_id"])


def test_historical_preview_folds_only_when_quote_and_facts_are_present(tmp_path: Path, monkeypatch) -> None:
    api.init(tmp_path, title="Synthetische Auswertung", language="de")
    original = ("## Überblick\n- **Figur:** Mira\n- **Erwähnungen:** 3 in 2 von 3 Kapiteln (Kapitel 1, 3)\n\n"
                "## Erste Textstelle\n- Kapitel 1 (Am Tor), Zeile 4: „Mira zog den Schlü“")
    analysis = ("## Auswertung aus dem Manuskript\n\n### Figur im Manuskript\n\n"
                "Für Mira zählt Lixity 3 Namensnennungen in 2 von 3 Kapiteln.\n\n"
                "- **Längste Lücke zwischen Treffern (Kapitel):** 1\n\n### Namensnennungen pro Kapitel\n\n"
                "| Kapitel | Namensnennungen |\n| --- | --- |\n| 1 | 2 |\n| 2 | 0 |\n| 3 | 1 |\n\n"
                "### Fundstellen lesen\n\n#### Kapitel 1 · Am Tor\n\n**Kapiteltext · Zeilen 4–5**\n\n"
                "> **Textstelle**\n>\n> Mira zog den Schlüssel aus der Tasche. Mira hielt inne.")
    created = api.create_dossier(tmp_path, "Figur: Mira", original, tags=["manuscript-draft", "character"])
    identifier = created["dossier_id"]
    refreshed = analysis.replace("zwischen Treffern (Kapitel)", "zwischen Namensnennungen (Kapitel ohne Treffer)")
    raw = "\n\n".join((original, analysis, refreshed, "## Eigene Notizen\n\nDen Schlüssel später wieder erwähnen."))
    revise_record(tmp_path, "dossier", identifier, {"body": raw})
    reading = api.get_record(tmp_path, "dossier", identifier, revision=2)
    assert reading["record"]["body"] == raw
    assert "Erste Textstelle" not in reading["display_body"]
    assert reading["display_body"].count("Mira zog") == 1
    assert "Den Schlüssel später wieder erwähnen." in reading["display_body"]
    assert api.get_record(tmp_path, "dossier", identifier, revision=1)["record"]["body"] == original

    rendered = []

    def capture_pdf(**kwargs):
        rendered.append((kwargs["revision_label"], kwargs["body"]))
        return b"synthetic PDF"

    monkeypatch.setattr("lixity.research.dossier_pdf.dossier_pdf", capture_pdf)
    for revision in (1, 2):
        assert compose_dossier_pdf(tmp_path, Reference(id=identifier, revision=revision))
    assert rendered == [("Fassung 1", original), ("Fassung 2", reading["display_body"])]

    edited = original.replace("Mira zog den Schlü", "Mira zog den Schlü…") + "\n\n" + refreshed
    revise_record(tmp_path, "dossier", identifier, {"body": edited})
    assert "display_body" not in api.get_record(tmp_path, "dossier", identifier, revision=3)


def test_current_updates_replace_only_intact_generated_content() -> None:
    initial = mark_character_analysis("## Overview\n\nA short generated overview.")
    notes = "## Author notes\n\nKeep the key motif.\n"
    later_notes = "\n## Corrections\n\nCheck Mira’s resolve.\n"
    proposal = "## Evidence\n\n> Mira turned the key."
    first_refresh = prepare_character_analysis(notes + "\n" + initial + later_notes, proposal, "en")
    assert first_refresh.startswith(notes) and first_refresh.endswith(later_notes)
    assert "A short generated overview." not in first_refresh
    assert first_refresh.count("Mira turned the key.") == 1
    assert prepare_character_analysis(first_refresh, proposal, "en") == first_refresh
    revised_notes = update_section(first_refresh, "Author notes", "Keep the revised motif.")
    assert prepare_character_analysis(revised_notes, proposal, "en") == revised_notes

    with_edits = first_refresh.replace("Mira turned the key.", "Mira turned the key (verify setting).")
    updated = prepare_character_analysis(with_edits, proposal + " Then the lock clicked.", "en")
    assert updated.startswith(with_edits)
    assert updated.count("verify setting") == 1
    assert updated.count("Then the lock clicked.") == 1
    rerun = prepare_character_analysis(updated, proposal + " The door opened.", "en")
    assert rerun.startswith(with_edits)
    assert "Then the lock clicked." not in rerun
    assert rerun.count("The door opened.") == 1


def test_http_stages_selected_revision_without_mutating_archive(tmp_path: Path) -> None:
    api.init(tmp_path, title="Synthetic workbook")
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("# Novel\n\n## Chapter 1: The gate\n\nMira kept the key. Mira turned the lock.\n")
    (tmp_path / "lixity.toml").write_text("[characters.Mira]\naliases = []\n")
    drafts = api.manuscript_dossier_drafts(tmp_path, manuscript, kind="character")
    preview = drafts["drafts"][0]
    created = api.create_dossier_from_manuscript(tmp_path, manuscript, draft_id=preview["id"],
                                               preview_sha256=preview["preview_sha256"])
    identifier = created["dossier_id"]
    accepted = api.get_record(tmp_path, "dossier", identifier)
    assert accepted["record"]["body"] == preview["body"]
    assert "lixity:character-analysis" not in accepted["display_body"]
    listed = api.list_dossiers(tmp_path)["dossiers"][0]
    assert "lixity:character-analysis" not in listed["excerpt"]

    query = urlencode({"research_token": research_context_token(tmp_path), "id": identifier, "format": "markdown"})
    endpoint = "/api/research/dossier-character?" + query
    with LoopbackServer(make_handler(tmp_path, source_input=manuscript)) as server:
        status, markdown = server.request_json(endpoint)
        assert status == 200 and "staged_body" not in markdown
        status, proposal = server.request_json(endpoint + "&prepare=1")
        assert status == 200 and proposal["body"] == markdown["body"]
        assert proposal["existing_dossier"]["snapshot"] == accepted["snapshot"]
        assert proposal["staged_body"].count("Mira kept the key.") + proposal["staged_body"].count("**Mira** kept the key.") == 1
        assert proposal["staged_body"].count("<!-- lixity:character-analysis ") == 1
    assert api.get_record(tmp_path, "dossier", identifier) == accepted


def test_cli_character_refresh_requires_exact_current_preview(tmp_path: Path) -> None:
    api.init(tmp_path, title="Synthetic refresh")
    source = tmp_path / "draft.md"
    source.write_text("## Gate\n\nMira turned the key.\n", encoding="utf-8")
    (tmp_path / "lixity.toml").write_text('manuscript = "draft.md"\n[characters.Mira]\naliases = []\n')
    draft, = api.manuscript_dossier_drafts(tmp_path, source, kind="character")["drafts"]
    identifier = api.create_dossier_from_manuscript(
        tmp_path, source, draft_id=draft["id"], preview_sha256=draft["preview_sha256"],
    )["dossier_id"]
    initial = api.get_record(tmp_path, "dossier", identifier)["record"]["body"]
    authored = "\n## Author notes\n\nKeep the key motif.\n"
    manual = initial.replace("turned the key", "turned the key (reviewed)") + authored
    revise_record(tmp_path, "dossier", identifier, {"body": manual})
    args = ("--project", str(tmp_path))
    status, output, _ = capture_research("dossier-drafts", *args, "--kind", "character", "--include-existing")
    assert status == 0
    covered, = json.loads(output)["drafts"]
    assert covered["existing_dossier"]["id"] == identifier

    command = ("dossier-refresh-character", *args, "--dossier-id", identifier)
    status, output, _ = capture_research(*command)
    assert status == 0
    preview = json.loads(output)
    assert preview["schema_version"] == "research-character-dossier-refresh-preview-local/1"
    assert preview["changed"] and preview["staged_body"].startswith(manual)
    assert api.get_record(tmp_path, "dossier", identifier)["record"]["body"] == manual

    source.write_text("## Gate\n\nMira checked the lock.\n", encoding="utf-8")
    status, _, error = capture_research(*command, "--expected-preview-sha256", preview["preview_sha256"])
    assert status != 0 and "preview changed" in error
    assert api.get_record(tmp_path, "dossier", identifier)["record"]["body"] == manual

    status, output, _ = capture_research(*command)
    assert status == 0
    preview = json.loads(output)
    status, output, _ = capture_research(*command, "--expected-preview-sha256", preview["preview_sha256"])
    assert status == 0
    accepted = json.loads(output)["record"]
    assert accepted["body"] == preview["staged_body"]
    assert accepted["body"].startswith(manual)
    assert "checked the lock" in accepted["body"]

    status, output, _ = capture_research(*command)
    assert status == 0
    preview = json.loads(output)
    assert preview["changed"] is False
    status, output, _ = capture_research(*command, "--expected-preview-sha256", preview["preview_sha256"])
    assert status == 0 and json.loads(output)["record"]["revision"] == accepted["revision"]


@pytest.mark.parametrize("registered_edition", [False, True])
def test_character_refresh_checks_settings_after_revision_validation(tmp_path: Path, monkeypatch, registered_edition) -> None:
    from lixity.research import revisions

    api.init(tmp_path, title="Synthetic refresh boundary")
    source = tmp_path / "draft.md"
    source.write_text("## Gate\n\nMira turned the key.\n", encoding="utf-8")
    config = tmp_path / "lixity.toml"
    original = 'title = "Root draft"\n[characters.Mira]\naliases = []\n'
    if registered_edition:
        original += '[manuscript_editions.en]\npath = "draft.md"\n' \
                    'title = "English draft"\nlanguage = "en"\n'
    config.write_text(original, encoding="utf-8")
    draft, = api.manuscript_dossier_drafts(tmp_path, source, kind="character")["drafts"]
    identifier = api.create_dossier_from_manuscript(tmp_path, source, draft_id=draft["id"])["dossier_id"]
    source.write_text("## Gate\n\nMira turned the lock.\n", encoding="utf-8")
    preview = api.refresh_character_dossier(tmp_path, "draft.md", identifier)
    accepted = api.get_record(tmp_path, "dossier", identifier)
    candidate = revisions._revision_candidate

    def change_config(*args, **kwargs):
        result = candidate(*args, **kwargs)
        changed = (original.replace("Root draft", "Changed root draft") if registered_edition
                   else original.replace("[]", '["Miriam"]'))
        config.write_text(changed, encoding="utf-8")
        return result

    monkeypatch.setattr(revisions, "_revision_candidate", change_config)
    with pytest.raises(ResearchConflictError, match="settings changed before saving"):
        api.refresh_character_dossier(
            tmp_path, "draft.md", identifier, expected_preview_sha256=preview["preview_sha256"],
        )
    assert api.get_record(tmp_path, "dossier", identifier) == accepted

def test_companion_refresh_endpoint_requires_exact_preview_and_source(tmp_path: Path) -> None:
    api.init(tmp_path, title="Synthetic companion")
    source = tmp_path / "draft.md"
    source.write_text("## Gate\n\nMira turned the key.\n", encoding="utf-8")
    (tmp_path / "lixity.toml").write_text('[characters.Mira]\naliases = []\n', encoding="utf-8")
    draft, = api.manuscript_dossier_drafts(tmp_path, source, kind="character")["drafts"]
    identifier = api.create_dossier_from_manuscript(tmp_path, source, draft_id=draft["id"])["dossier_id"]
    source.write_text("## Gate\n\nMira checked the lock.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=source)
    handler.refresh()
    payload = {"project_token": manuscript_pdf_token(str(source), project_root=tmp_path, language=handler.language,
                                                      title=handler.title, thresholds=handler.thresholds),
               "research_token": research_context_token(tmp_path), "dossier_id": identifier,
               "source_sha256": handler.dashboard_info["manuscript_source_sha256"]}
    current = api.get_record(tmp_path, "dossier", identifier)["record"]
    with LoopbackServer(handler) as server:
        endpoint = "/api/research-character-refresh"
        result = server.request(endpoint, payload=payload)
        assert result.status == 200, result.body
        preview = result.json
        assert preview["changed"] and "checked the lock" in preview["staged_body"]
        assert api.get_record(tmp_path, "dossier", identifier)["record"] == current
        assert server.request(endpoint, payload={**payload, "expected_preview_sha256": "f" * 64}).status == 409
        applied = server.request(endpoint, payload={**payload, "expected_preview_sha256": preview["preview_sha256"]})
        assert applied.status == 200, applied.body
        assert applied.json["record"]["body"] == preview["staged_body"]
        assert server.request(endpoint, payload={**payload, "source_sha256": "f" * 64}).status == 409
