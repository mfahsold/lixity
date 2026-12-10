"""The synthetic example is an ordinary editable project, not a browser fixture."""

from pathlib import Path

import pytest


def test_example_project_is_openable_and_exports_without_screenshot_adapter(tmp_path):
    from lixity.config import read_explicit_project_config
    from lixity.site_export import prepare_site
    from scripts.example_project import create_example_project

    target = tmp_path / "example"
    created = create_example_project(target)
    assert created["project"] == target
    config = read_explicit_project_config(target)
    assert config["manuscript"] == "harbour-manuscript.md"
    assert config["language"] == "en"
    assert config["site_publications"]["readers"]["entries"]
    assert (target / config["manuscript"]).read_bytes() == Path("samples/first-look.md").read_bytes()
    bundle = prepare_site(target, manuscript=target / config["manuscript"], include_research=True)
    assert "index.html" in bundle.files
    assert b"The Crate at Warehouse 4" in bundle.files["index.html"]


def test_example_project_never_replaces_an_existing_destination(tmp_path):
    from scripts.example_project import create_example_project

    target = tmp_path / "existing"
    target.mkdir()
    manuscript = target / "manuscript.md"
    manuscript.write_text("Keep this project.")
    with pytest.raises(FileExistsError):
        create_example_project(target)
    assert manuscript.read_text() == "Keep this project."


def test_shipped_example_restores_current_manuscript_and_evidence(tmp_path):
    from lixity.example_backup import EXAMPLE_BUNDLE, restore_example
    from lixity.research import api

    target = tmp_path / "installed-example"
    restore_example(EXAMPLE_BUNDLE, target)
    assert (target / "harbour-manuscript.md").read_bytes() == Path("samples/first-look.md").read_bytes()
    assert api.audit(target)["ok"]
    dossiers = {dossier["title"]: dossier for dossier in api.list_dossiers(target)["dossiers"]}
    assert dossiers["The road or the weighbridge?"]["origin"] == "manual"
    assert dossiers["Chapter: Morning Handover"]["origin"] == "lixity-manuscript"
    mara = dossiers["Character: Mara"]
    assert mara["revision"] == 2
    assert api.get_dossier(target, mara["id"])["origin"] == "lixity-manuscript"
    assert api.get_record(target, "dossier", mara["id"], revision=1)["origin"] == "lixity-manuscript"
    exhibit = dossiers["Warehouse 4 exhibit book"]
    assert api.get_record(target, "dossier", exhibit["id"])["origin"] == "manual"
    claims = api.list_claims(target)["claims"]
    lead = next(claim for claim in claims if claim["title"] == "The driver may have left by the road")
    links = api.list_evidence_links(target, claim_id=lead["id"])["evidence_links"]
    assert len(links) == 2
    assert {link["relation"] for link in links} == {"qualifies"}


def test_german_wip_example_project_has_markers_directions_dossiers_and_wip_chapter(tmp_path):
    from lixity.analysis_review import review_analysis
    from lixity.config import read_explicit_project_config
    from lixity.markers import list_markers
    from lixity.research import api
    from lixity.speech_direction import direction_state
    from scripts.example_project import create_example_project

    target = tmp_path / "example-de"
    created = create_example_project(target, language="de")
    assert created["project"] == target
    config = read_explicit_project_config(target)
    assert config["manuscript"] == "schuppen-4-manuskript.md"
    assert config["language"] == "de"

    manuscript = target / config["manuscript"]
    text = manuscript.read_text(encoding="utf-8")
    assert manuscript.read_bytes() == Path("samples/first-look-de.md").read_bytes()
    assert "## Die Waage am Südkai (Entwurf)" in text

    markers = list_markers(text)
    assert len(markers) == 12
    assert {m.kind for m in markers} == {"todo", "sachcheck", "pruefen", "achtung"}

    direction = direction_state(target, manuscript)
    directed = direction["directions"]
    assert len(directed) == 3
    assert all(item.get("instructions") and item.get("reader_note") for item in directed)

    review = review_analysis(target, manuscript=manuscript, language="de")
    assert any(obs["status"] == "later" for obs in review["observations"])

    assert api.audit(target)["ok"]
    dossiers = {d["title"]: d for d in api.list_dossiers(target)["dossiers"]}
    assert "Schuppen 4 – Fallakte & Kapitelplan (WIP)" in dossiers
    assert "Kapitel 7 (WIP): Straße oder Brückenwaage?" in dossiers


def test_shipped_german_example_bundle_restores_cleanly(tmp_path):
    from lixity.example_backup import EXAMPLE_BUNDLE_DE, restore_example
    from lixity.research import api

    target = tmp_path / "installed-example-de"
    restore_example(EXAMPLE_BUNDLE_DE, target)
    assert (target / "schuppen-4-manuskript.md").read_bytes() == Path("samples/first-look-de.md").read_bytes()
    assert api.audit(target)["ok"]
    links = api.list_manuscript_links(target)["links"]
    assert len(links) == 12
    source_lines = (target / "schuppen-4-manuskript.md").read_text(encoding="utf-8").splitlines()
    headings = [number for number, line in enumerate(source_lines, start=1) if line.startswith("## ")]
    assert {sum(heading < link["anchor"]["start_line"] for heading in headings) for link in links} == set(range(1, 8))
    assert all(link["note"] for link in links)


def test_packaged_example_rejects_research_inventory_mismatch(tmp_path):
    import json
    from shutil import copyfile, copytree

    from lixity.example_backup import EXAMPLE_BUNDLE, RESEARCH_FILE, RESEARCH_PACK, restore_example
    from lixity.research.repository import ResearchError

    bundle = tmp_path / EXAMPLE_BUNDLE.name
    copytree(EXAMPLE_BUNDLE, bundle)
    copyfile(EXAMPLE_BUNDLE.parent / RESEARCH_PACK, tmp_path / RESEARCH_PACK)
    marker = bundle / "BACKUP.json"
    manifest = json.loads(marker.read_text(encoding="utf-8"))
    manifest["files"][RESEARCH_FILE]["sha256"] = "0" * 64
    marker.write_text(json.dumps(manifest), encoding="utf-8")

    target = tmp_path / "restored"
    with pytest.raises(ResearchError, match="checksum or inventory mismatch"):
        restore_example(bundle, target)
    assert not target.exists()
