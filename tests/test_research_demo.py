"""The public research example retains reviewed visuals and permits fixture reads only."""

import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from urllib.parse import quote, urlencode

import pytest

from lixity import __version__
from lixity.config import read_explicit_project_config, resolve_thresholds
from lixity.pipeline import analyze_document, resolve_document_config, supplementary_reports
from lixity.research import api

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import make_screenshots  # noqa: E402

from scripts import build_demo_audio, example_project, example_publications  # noqa: E402


def site_data(document):
    match = re.search(r'<script[^>]*id="lixity-site-data"[^>]*>(.*?)</script>', document, re.DOTALL)
    assert match, "The demo must use the production website's frozen read provider"
    return json.loads(match[1])


@pytest.fixture(scope="module")
def research_example(tmp_path_factory):
    """Build the reviewed project and screenshot responses once per worker."""
    root = tmp_path_factory.mktemp("research-example")
    return root / "research-demo", make_screenshots.build_research_fixture(root)


@pytest.fixture
def research_fixture(tmp_path, research_example):
    project, responses = research_example
    shutil.copytree(project, tmp_path / "research-demo")
    return deepcopy(responses)


@pytest.fixture(scope="module")
def public_demo(tmp_path_factory, research_example):
    """Exercise demo publication without requiring native PDF fonts.

    PDF composition is covered by the font-guarded pipeline/export suites. These
    synthetic attachments expose the exact inputs passed through the generator.
    """
    from lixity import pdf_export, pdf_layouts

    def synthetic_pdf(text, **options):
        return b"%PDF-synthetic-demo\n" + json.dumps({"text": text, **options}).encode("utf-8")

    root = tmp_path_factory.mktemp("public-research-source")
    project = root / "research-demo"
    shutil.copytree(research_example[0], project)
    before = {path.relative_to(project): path.read_bytes() for path in project.rglob("*") if path.is_file()}
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(pdf_layouts, "_installed_fonts", dict)
        for role in ("TEXT", "HEADING", "MONO", "SANS", "SANS_BOLD", "ITALIC", "BOLD_ITALIC"):
            monkeypatch.delenv("LIXITY_PDF_FONT_" + role, raising=False)
        monkeypatch.setattr(pdf_export, "compose_pdf", synthetic_pdf)
        target = example_publications.build_research_demo(root, project)
    assert {path.relative_to(project): path.read_bytes() for path in project.rglob("*") if path.is_file()} == before
    return root, target


def test_visual_fixture_refuses_missing_or_changed_reviewed_assets(tmp_path):
    assets = tmp_path / "assets"
    shutil.copytree(ROOT / "docs/assets/research", assets)
    image = assets / "hamburg-free-port-1900.jpg"
    image.write_bytes(image.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="reviewed"):
        example_project.reviewed_visual_sources(assets)
    image.unlink()
    with pytest.raises((OSError, ValueError)):
        example_project.reviewed_visual_sources(assets)


@pytest.mark.portability
def test_example_project_accepts_a_temporary_parent_alias(tmp_path, monkeypatch):
    temporary_root = tmp_path / "physical-temporary-root"
    temporary_root.mkdir()
    alias = tmp_path / "temporary-root-alias"
    try:
        alias.symlink_to(temporary_root, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlinks are unavailable on this platform")

    @contextmanager
    def aliased_temporary_directory(**_options):
        yield str(alias)

    monkeypatch.setattr(example_project, "TemporaryDirectory", aliased_temporary_directory)
    destination = tmp_path / "example-project"
    result = example_project.create_example_project(destination)

    assert result["project"] == destination
    assert (destination / "harbour-manuscript.md").read_bytes() == example_project.DEMO_MANUSCRIPT.read_bytes()
    links = api.list_manuscript_links(destination)["links"]
    assert len(links) == 7
    assert {link["anchor"]["source_path"] for link in links} == {"harbour-manuscript.md"}
    assert api.audit(destination)["ok"]


@pytest.mark.portability
def test_reviewed_demo_source_survives_autocrlf_checkout(tmp_path):
    repository = tmp_path / "checkout-repository"
    repository.mkdir()
    executable = shutil.which("git")
    assert executable is not None, "Git is required to verify reviewed checkout bytes"

    def git(*arguments):
        # Fixed executable/options; every path belongs to this temporary fixture.
        subprocess.run(  # noqa: S603
            [executable, "-C", str(repository), "-c", f"core.attributesfile={os.devnull}",
             "-c", "core.safecrlf=false", *arguments], check=True, capture_output=True,
        )

    git("init", "--quiet")
    (repository / "samples").mkdir()
    source = (ROOT / "samples/first-look.md").read_bytes()
    (repository / "samples/first-look.md").write_bytes(source)
    (repository / ".gitattributes").write_bytes((ROOT / ".gitattributes").read_bytes())
    git("-c", "core.autocrlf=false", "add", ".gitattributes", "samples/first-look.md")
    checkout = tmp_path / "autocrlf-checkout"
    git("-c", "core.autocrlf=true", "checkout-index",
        "--prefix=" + checkout.as_posix() + "/", "--", "samples/first-look.md")

    checked_out = (checkout / "samples/first-look.md").read_bytes()
    provenance = json.loads((ROOT / "docs/assets/audio/warehouse-4-chapter-1.json").read_text(encoding="utf-8"))
    assert checked_out == source
    assert hashlib.sha256(checked_out).hexdigest() == provenance["source_sha256"]


@pytest.mark.parametrize(("fault", "message"), [
    (None, None),
    ("spoken text", "spoken text changed"),
    ("WAV", "WAV differs"),
])
def test_demo_audio_reuses_only_the_reviewed_spoken_text_and_recording(tmp_path, monkeypatch, fault, message):
    original = build_demo_audio.SOURCE.read_bytes()
    source = tmp_path / "first-look.md"
    edited = original + b"\nShe put the notebook away.\n"
    if fault == "spoken text":
        edited = edited.replace(b"Mara stopped beneath the quay lamp.", b"Mara waited beneath the quay lamp.", 1)
    source.write_bytes(edited)
    target = tmp_path / "chapter.wav"
    audio = build_demo_audio.TARGET.read_bytes()
    target.write_bytes(audio + b"corrupt" if fault == "WAV" else audio)
    manifest = target.with_suffix(".json")
    reviewed = build_demo_audio.TARGET.with_suffix(".json").read_bytes()
    manifest.write_bytes(reviewed)
    monkeypatch.setattr(build_demo_audio, "SOURCE", source)
    monkeypatch.setattr(build_demo_audio, "TARGET", target)

    if message is not None:
        with pytest.raises(SystemExit, match=message):
            build_demo_audio.main(["--reuse-recording"])
        assert manifest.read_bytes() == reviewed
    else:
        build_demo_audio.main(["--reuse-recording"])
        expected = {**json.loads(reviewed), "source_sha256": hashlib.sha256(edited).hexdigest()}
        assert json.loads(manifest.read_bytes()) == expected
    assert target.read_bytes() == (audio + b"corrupt" if fault == "WAV" else audio)


def test_research_fixture_retains_reviewed_visuals_with_credit_and_fiction_boundaries(tmp_path, research_fixture):
    project = tmp_path / "research-demo"
    manifest = json.loads((ROOT / "docs/assets/research/sources.json").read_text(encoding="utf-8"))
    sources = api.list_sources(project)["sources"]
    images = [source for source in sources if source["media_type"] == "image/jpeg"]
    assert len(images) == 2
    for item in manifest["sources"]:
        image = next(source for source in images if source["title"] == item["title"])
        assert image["sha256"] == item["sha256"]
        assert image["context"]["origin_url"] == item["origin_url"]
        assert item["credit"] in image["context"]["provenance_note"]
        assert item["rights"] in image["context"]["provenance_note"]
        assert item["source_url"] in image["context"]["provenance_note"]
    dossiers = api.list_dossiers(project)["dossiers"]
    dossier = api.get_dossier(project, next(d["id"] for d in dossiers if d["title"] == "Warehouse 4 case notes"))
    assert len(dossier["images"]) == 2
    assert "not evidence of the invented 1923 incident" in dossier["body"]
    features = dossier["geography"]["features"]
    journeys = [feature for feature in features if feature["geometry"]["type"] == "LineString"]
    assert len(features) == 9 and len(journeys) == 4
    assert {feature["properties"]["transport"] for feature in journeys} == {"walking", "driving", "other"}
    assert all("fictional" in feature["properties"]["label"].lower() for feature in journeys)
    for image in dossier["images"]:
        resource = research_fixture[image["url"]]
        assert resource["asset_path"].startswith("docs/assets/research/")
        assert "content_base64" not in resource
    assert api.audit(project)["ok"]


def test_research_fixture_keeps_the_watchman_and_document_facsimiles_linked_to_their_bytes(tmp_path, research_fixture):
    from lixity.speech_direction import direction_state

    project = tmp_path / "research-demo"
    sources = api.list_sources(project)["sources"]
    assert len(sources) == 11
    exhibits = next(item for item in api.list_dossiers(project)["dossiers"] if item["title"] == "Warehouse 4 exhibit book")
    dossier = api.get_dossier(project, exhibits["id"])
    resources = [*dossier["images"], *dossier["media"]]
    assert sorted(item["media_type"] for item in resources) == ["image/png", "image/png", "video/mp4"]
    for item in resources:
        fixture = research_fixture[item["url"]]
        retained = next(source for source in sources if source["id"] == item["source_id"])
        assert retained["sha256"] == hashlib.sha256((ROOT / fixture["asset_path"]).read_bytes()).hexdigest()
        assert retained["context"]["genre"] == "Fictional scene exhibit"
    direction = direction_state(project, project / "harbour-manuscript.md")
    saved, = direction["directions"]
    assert not saved["stale"] and saved["pause_after"] == 0.8
    passage = next(item for item in direction["passages"] if item["anchor"] == saved["anchor"])
    assert passage["chapter"] == 3
    assert "When I called, they ran towards the basin." in passage["text"]


def test_research_fixture_connects_retained_evidence_to_an_authored_claim_and_manuscript(tmp_path, research_fixture):
    project = tmp_path / "research-demo"
    links = research_fixture["/api/research/manuscript-links"]
    assert len(links["links"]) == 7
    link = next(item for item in links["links"] if item["anchor"]["quote"] ==
                "Someone had tried the eastern gate of Warehouse 4.")
    assert link["anchor"]["source_path"] == "harbour-manuscript.md"
    assert link["anchor"]["quote"] == "Someone had tried the eastern gate of Warehouse 4."
    assert link["claim_title"] == "Attempted warehouse entry"
    assert link["claim_revision"] == 1
    assert link["state"] == "active"
    manuscript_bytes = (ROOT / "samples/first-look.md").read_bytes()
    assert (project / "harbour-manuscript.md").read_bytes() == manuscript_bytes
    assert api.list_manuscript_links(project) == {key: value for key, value in links.items() if key != "ok"}
    evidence = api.list_evidence_links(project, claim_id=link["claim_id"])["evidence_links"]
    assert {item["relation"] for item in evidence} == {"supports", "qualifies"}
    source = next(source for source in api.list_sources(project)["sources"]
                  if source["title"] == "Port Authority Customs Log (synthetic)")
    assert source["context"]["external_reference"]["server_id"] == "synthetic-offline-example"
    assert "No live Zotero connection" in source["context"]["provenance_note"]
    assert all(source["title"] != "harbour-manuscript.md" for source in api.list_sources(project)["sources"])
    review = research_fixture["/api/research/manuscript-review?project_token=synthetic-harbour-manuscript"]
    assert all(item["anchor_state"] == "resolved" for item in review["links"])
    assert review["passage_context"]["schema_version"] == "research-passage-context-local/1"
    assert sum(paragraph["total"] for paragraph in review["passage_context"]["paragraphs"]) == len(review["links"])
    assert review["review_needed_count"] == 2
    assert all(item["flags"] == ["claim_changed"] for item in review["links"]
               if item["review_needed"])
    assert review["current_source_sha256"] == hashlib.sha256((project / "harbour-manuscript.md").read_bytes()).hexdigest()
    assert api.audit(project)["ok"]


def test_first_revision_question_matches_the_shared_manuscript_measurements():
    from lixity.config import resolve_thresholds
    from lixity.pipeline import analyze_document, resolve_document_config

    text = (ROOT / "samples/first-look.md").read_text(encoding="utf-8")
    config, _ = resolve_document_config(text, "en", project_config={})
    measured = analyze_document(text, config, resolve_thresholds(project_config={}))
    opening, action = measured.metrics.chapters[:2]
    assert opening.title == "The Eastern Gate"
    assert action.title == "The Loose Board"
    assert action.asl < opening.asl
    assert "A board moved. Mara turned." in text


def test_demo_draft_has_mapped_examples_and_observable_drafting_patterns(tmp_path, research_fixture):
    project = tmp_path / "research-demo"
    text = (project / "harbour-manuscript.md").read_text(encoding="utf-8")
    settings = read_explicit_project_config(project)
    config, _ = resolve_document_config(text, "en", project_config=settings)
    analysis = analyze_document(text, config, resolve_thresholds(project_config=settings), include_evidence=True)
    assert analysis.evidence is not None
    mapped = {key for evidence in analysis.evidence.values() for key, layer in evidence["layers"].items()
              if layer["mapped_count"]}
    assert analysis.paragraph_available_layers <= mapped
    assert analysis.metrics.chapters[0].dialog_pct == 0

    reports = supplementary_reports(text, config, analysis)
    assert reports["dialogue"]["long_turns"] >= 1
    assert reports["dialogue"]["adverbial_tags"] >= 1
    assert reports["dialogue"]["indirect_speech"] >= 1
    assert reports["pacing"]["explicit_scene_breaks"] >= 1
    assert reports["pacing"]["repeated_start_runs"] >= 1
    motif = next(item for item in reports["motifs"]["motifs"] if item["name"] == "For the time being")
    assert motif["mentions"] == motif["mapped_occurrence_count"] == 3
    assert all(item["quotation_context"] == "in_quotation" for item in motif["occurrences"])

    sticky = next(index for index, paragraph in enumerate(analysis.paragraphs)
                  if paragraph.text.startswith("It was only when she looked at it again"))
    assert analysis.evidence[sticky]["layers"]["sticky"]["mapped_count"] == 1
    tense_slip = next(paragraph for paragraph in analysis.paragraphs
                      if paragraph.text.startswith("The foreman had brought the book"))
    assert tense_slip.chapter_num == 6 and tense_slip.severity >= 2


def test_demo_records_source_disagreement_and_preserves_the_earlier_interpretation(tmp_path, research_fixture):
    project = tmp_path / "research-demo"
    claims = api.list_claims(project)["claims"]
    assert len(claims) == 10
    inspection = next(item for item in claims if item["title"] == "Where the crate was opened")
    before = api.get_record(project, "claim", inspection["id"], revision=1)
    current = api.get_record(project, "claim", inspection["id"])
    assert "opened the crate on the quay" in before["record"]["statement"]
    assert "customs station" in current["record"]["statement"]
    assert current["record"]["revision"] == 2
    evidence = api.list_evidence_links(project, claim_id=inspection["id"])["evidence_links"]
    assert {(item["claim_revision"], item["relation"]) for item in evidence} == {
        (1, "supports"), (1, "contradicts"), (2, "supports")}
    quoted = {item["relation"]: item["citation"]["verbatim"] for item in evidence if item["claim_revision"] == 1}
    assert "opened the crate beside the gate" in quoted["supports"]
    assert "crate was first opened at the customs station" in quoted["contradicts"]
    assert len(current["citations"]) == 1
    assert "first opened at the customs station" in current["citations"][0]["verbatim"]
    relations = api.list_claim_relations(project)["relations"]
    assert len(relations) == 1
    assert relations[0]["to_claim"]["claim_id"] == inspection["id"]
    assert relations[0]["to_claim"]["revision"] == 2
    assert not relations[0]["review_needed"]
    assert api.audit(project)["ok"]


def test_demo_serializes_every_rendered_record_kind_and_exact_version(tmp_path, research_fixture):
    project = tmp_path / "research-demo"
    groups = {
        "dossier": api.list_dossiers(project)["dossiers"],
        "claim": api.list_claims(project)["claims"],
        "decision": api.list_decisions(project)["decisions"],
        "evidence_link": api.list_evidence_links(project)["evidence_links"],
        "claim_relation": api.list_claim_relations(project)["relations"],
    }
    for kind, records in groups.items():
        assert records, kind
        for record in records:
            identifier = record["relation_id"] if kind == "claim_relation" else record["id"]
            endpoint = "?kind=" + kind + "&id=" + quote(identifier, safe="")
            assert research_fixture["/api/research/record" + endpoint] == {
                "ok": True, **api.get_record(project, kind, identifier)}
            history = api.record_history(project, kind, identifier)
            assert research_fixture["/api/research/history" + endpoint] == {"ok": True, **history}
            for version in history["revisions"]:
                key = "/api/research/record" + endpoint + "&revision=" + str(version["revision"])
                expected = {"ok": True, **api.get_record(project, kind, identifier, revision=version["revision"])}
                assert research_fixture[key] == expected
                assert research_fixture[key + "&research_token=synthetic-research-example"] == expected
            if kind in ("claim", "dossier"):
                context = urlencode({"project_token": "synthetic-harbour-manuscript", "id": identifier, "kind": kind})
                assert research_fixture["/api/research/record?" + context] == {
                    "ok": True, **api.get_record(project, kind, identifier)}


def test_public_demo_externalizes_image_bytes_and_preserves_source_records(public_demo):
    root, target = public_demo
    assert target == root / "docs/demo/report.html"
    document = target.read_text(encoding="utf-8")
    data = site_data(document)
    fixture = data["responses"]
    assert 'data-read-only="true"' in document
    assert "research-demo-adapter" not in document
    assert "research-demo-controls" not in document
    assert not target.with_name("research-data.json").exists()
    provenance = re.search(
        r'<details\b(?P<attributes>[^>]*\bid="example-context"[^>]*)>(?P<body>.*?)</details>',
        document, re.DOTALL,
    )
    assert provenance is not None
    assert not re.search(r'(?:^|\s)open(?:\s|=|$)', provenance["attributes"])
    assert '<summary id="example-heading">About this read-only demo</summary>' in provenance["body"]
    assert f"development checkout (base version {__version__})" in provenance["body"]
    assert "cannot import, edit or save" in provenance["body"]
    assert "fictional demonstration records" in provenance["body"]
    assert "Hamburg free-port area, circa 1900" in document
    assert "Ships in the Harbor, Hamburg, Germany" in document
    assert "Zotero normally owns bibliography, reading and source notes" in document
    assert "no live Zotero connection" in document
    assert "exact manuscript quotations" in document
    assert 'href="#ch-2" data-jump="#ch-2" data-layer="asl">Inspect chapter 2</a>' in document
    assert 'href="#matrix" data-jump="#matrix">Compare chapters 1 and 2</a>' in document
    assert 'id="demo-quick-start"><summary>Try the draft examples</summary>' in document
    assert 'Read “A board moved. Mara turned.” aloud.' in document
    assert 'id="demo-chapter-averages">Chapter 2 averages <strong>5.7</strong> words per sentence. ' in document
    assert 'Chapter 1 averages <strong>11.9</strong>.' in document
    assert 'href="#ch-1" data-jump="#ch-1" data-layer="asl"' in document
    assert 'href="../sandbox/index.html">Compare sentence lengths in your own text</a>' in document
    assert "Neither shorter sentences nor matching the manuscript median is a goal." in document
    assert "All PDFs use the same fictional manuscript" in document
    assert len(re.findall(r'<section class="chapter(?: [^\"]*)?" id="ch-\d+"', document)) == 6
    assert 'data-manuscript-links="read"' in document
    source = (ROOT / "samples/first-look.md").read_bytes()
    assert f'data-manuscript-source-sha256="{hashlib.sha256(source).hexdigest()}"' in document
    assert (root / "docs/research/examples/harbour-manuscript.md").read_bytes() == source
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").strip() in html.unescape(document)
    for layout in ("editor", "book", "sheet", "report", "document"):
        filename = f"warehouse-4-{layout}.pdf"
        assert f'href="{filename}"' in document
        attachment = target.with_name(filename).read_bytes()
        assert attachment.startswith(b"%PDF-synthetic-demo\n")
        assert json.loads(attachment.split(b"\n", 1)[1]) == {
            "text": source.decode("utf-8"), "manuscript": "harbour-manuscript.md",
            "layout": layout, "language": "en", "title": "The Crate at Warehouse 4",
            "author": "Example Author", "project_config": {},
        }
    legacy = target.with_name("research.html").read_text(encoding="utf-8")
    assert 'http-equiv="refresh" content="0; url=report.html#research-manager"' in legacy
    assert 'href="report.html#research-manager"' in legacy
    assert 'rel="canonical" href="https://lixity.de/demo/report.html"' in legacy
    assert "research-demo-adapter" not in legacy
    assert "content_base64" not in json.dumps(data)
    assert all(url.startswith("/api/research/") for url in fixture)
    assert not any(url.startswith("/api/research/image") for url in fixture)
    dossiers = fixture["/api/research/dossiers"]["dossiers"]
    dossier_id = next(dossier["id"] for dossier in dossiers if dossier["title"] == "Warehouse 4 case notes")
    details = fixture["/api/research/dossiers?id=" + dossier_id.replace(":", "%3A")]
    assert len(details["images"]) == 2
    assert all(data["resources"][image["url"]].startswith("assets/sources/") for image in details["images"])
    for item in json.loads((ROOT / "docs/assets/research/sources.json").read_text(encoding="utf-8"))["sources"]:
        source_bytes = (ROOT / "docs/assets/research" / item["filename"]).read_bytes()
        assert base64.b64encode(source_bytes).decode("ascii") not in document
        assert hashlib.sha256(source_bytes).hexdigest() == item["sha256"]


def test_public_demo_manifest_covers_the_wrapped_production_site(public_demo):
    _, target = public_demo
    directory = target.parent
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "lixity-read-only-site/1"
    assert manifest["entrypoint"] == "report.html"
    assert manifest["capabilities"]["research"] is True
    assert manifest["capabilities"]["source_files"] is True
    assert manifest["capabilities"]["automatic_external_requests"] is False
    document = target.read_text(encoding="utf-8")
    assert document.count('http-equiv="Content-Security-Policy"') == 1
    assert 'data-site-code="null"' in document
    assert "external_reference" not in json.dumps(site_data(document))
    for name, item in manifest["files"].items():
        content = (directory / name).read_bytes()
        assert item == {"sha256": hashlib.sha256(content).hexdigest(), "byte_length": len(content)}
    assert "report.html" in manifest["files"]
    assert "index.html" not in manifest["files"]
    assert all(f"warehouse-4-{layout}.pdf" in manifest["files"] for layout in ("editor", "book", "sheet", "report", "document"))


def test_demo_read_fixtures_match_native_companion_and_matrix(tmp_path, research_fixture):
    project = tmp_path / "research-demo"
    reader = "/api/research/dossiers?project_token=synthetic-harbour-manuscript"
    assert research_fixture[reader] == {"ok": True, **api.list_dossiers(project)}
    for dossier in api.list_dossiers(project)["dossiers"]:
        endpoint = reader + "&id=" + dossier["id"].replace(":", "%3A")
        assert research_fixture[endpoint] == {"ok": True, **api.get_dossier(project, dossier["id"])}
        assert research_fixture[endpoint + "&research_token=synthetic-research-example"] == research_fixture[endpoint]
    matrix = api.render_claim_matrix(api.claim_matrix_data(project), format="md")
    assert research_fixture["/api/research/matrix?format=md"] == {"text": matrix}


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed to exercise the production read provider")
def test_public_demo_uses_production_transport_without_pdf_write_exceptions(public_demo):
    _, target = public_demo
    document = target.read_text(encoding="utf-8")
    runtime = (ROOT / "src/lixity/ui/assets/read-only-site.js").read_text(encoding="utf-8")
    payload = {"runtime": runtime, "data": site_data(document)}
    script = """
const assert = require('node:assert/strict'), vm = require('node:vm'), fs = require('node:fs');
const {runtime, data} = JSON.parse(fs.readFileSync(0, 'utf8'));
const calls = [];
const window = {fetch: async input => {calls.push(String(input)); return new Response('prepared resource');}};
const document = {baseURI: 'https://demo.invalid/demo/report.html', body: {dataset: {readOnly: 'true'}},
  getElementById(id) {assert.equal(id, 'lixity-site-data'); return {textContent: JSON.stringify(data)};}};
vm.runInNewContext(runtime, {window, document, URL, Request, Response, Map, Set});
(async () => {
  const sources = await (await window.fetch('/api/research/sources')).json();
  assert.equal(sources.sources.length, 11);
  const links = await (await window.fetch('/api/research/manuscript-links')).json();
  assert.equal(links.links.length, 7);
  const reviewKey = Object.keys(data.response_aliases || data.responses).find(key =>
    key.startsWith('/api/research/manuscript-review?') && key.includes('project_token=') && key.includes('research_token='));
  assert.ok(reviewKey, 'The exact project and research context must be prepared');
  const review = await (await window.fetch(reviewKey)).json();
  assert.ok(review.links.some(link => link.anchor.quote === 'Someone had tried the eastern gate of Warehouse 4.'));
  const matrixKey = Object.keys(data.responses).find(key => key.startsWith('/api/research/matrix?') && key.includes('format=md'));
  const matrix = await window.fetch(matrixKey);
  assert.ok(matrix.headers.get('Content-Type').startsWith('text/markdown'));
  assert.match(await matrix.text(), /Attempted warehouse entry/);
  assert.deepEqual(calls, [], 'Reading prepared research never falls back to the network');
  for (const method of ['POST', 'PUT', 'PATCH', 'DELETE']) {
    for (const route of ['/api/manuscript-pdf', '/api/research-dossier', '/api/research-manuscript-link']) {
      await assert.rejects(() => window.fetch(route, {method, body: '{}'}), /read.only/i);
    }
  }
  for (const route of ['/api/project-paths', '/api/research/unknown',
    '/api/research/sources?research_token=unrecognized', 'https://example.org/api/research/sources',
    'zotero://select/library/items/DEMOLOG1']) {
    await assert.rejects(() => window.fetch(route), /not included/i);
  }
  assert.deepEqual(calls, []);
  const image = Object.entries(data.resources).find(([, path]) => path.endsWith('.jpg'));
  assert.ok(image, 'The production export includes the reviewed image resource');
  assert.equal(window.LixitySite.resourceUrl(image[0]), image[1]);
  assert.equal(await (await window.fetch(image[0])).text(), 'prepared resource');
  assert.deepEqual(calls, [new URL(image[1], document.baseURI).href]);
})().catch(error => {console.error(error); process.exitCode = 1;});
"""
    completed = subprocess.run([shutil.which("node"), "-e", script], input=json.dumps(payload),  # noqa: S603
                               text=True, encoding="utf-8", capture_output=True, check=False)
    assert completed.returncode == 0, completed.stderr


@pytest.fixture(scope="module")
def public_publications(tmp_path_factory, research_example):
    root = tmp_path_factory.mktemp("public-reading-source")
    project = root / "research-demo"
    shutil.copytree(research_example[0], project)
    return root, example_publications.build_publication_examples(root, project)


@pytest.fixture
def mutable_publications(tmp_path, public_publications):
    """Give staging and tampering checks their own generated documents."""
    root, publications = public_publications
    shutil.copytree(root / "docs", tmp_path / "docs")
    return {mode: tmp_path / target.relative_to(root) for mode, target in publications.items()}


def test_public_reader_and_companion_use_the_production_scope_and_assets(public_publications):
    from lixity.site_export import prepare_site
    from lixity.ui.dashboard import (
        _CSS_FILES,
        _JS_FILES,
        _PUBLICATION_CSS_FILES,
        _PUBLICATION_JS_FILES,
    )
    from scripts.public_demos import SHARED_DEMO_ASSETS

    root, publications = public_publications
    project = root / 'research-demo'
    demo_assets = root / 'docs/demo/assets'
    pub_css = (demo_assets / 'publication.css').read_text(encoding='utf-8')
    pub_js = (demo_assets / 'publication.js').read_text(encoding='utf-8')
    for asset in _PUBLICATION_CSS_FILES:
        assert pub_css.count((ROOT / 'src/lixity/ui/assets' / asset).read_text(encoding='utf-8').strip()) == 1, asset
    for asset in _PUBLICATION_JS_FILES:
        assert pub_js.count((ROOT / 'src/lixity/ui/assets' / asset).read_text(encoding='utf-8').strip()) == 1, asset
    for asset in set(_CSS_FILES) - set(_PUBLICATION_CSS_FILES):
        assert (ROOT / 'src/lixity/ui/assets' / asset).read_text(encoding='utf-8').strip() not in pub_css, asset
    for asset in set(_JS_FILES) - set(_PUBLICATION_JS_FILES):
        assert (ROOT / 'src/lixity/ui/assets' / asset).read_text(encoding='utf-8').strip() not in pub_js, asset
    for mode, target in publications.items():
        page = target.read_text(encoding='utf-8')
        cap = 3 if mode == 'companion' else None
        native = prepare_site(project, manuscript='harbour-manuscript.md', mode=mode,
            publication_profile='readers', max_chapter=cap, include_source_files=True,
            analysis_sections=['chapters'] if mode == 'reader' else [], include_audio=mode == 'reader')
        page_data = site_data(page)
        native_data = site_data(native.files['index.html'].decode())
        if mode == 'reader':
            # The public web demo serves reviewed .m4a audio instead of raw PCM WAV;
            # every other site-data field must match the native export exactly.
            page_tracks = page_data['publication']['audio']['tracks']
            native_tracks = native_data['publication']['audio']['tracks']
            assert len(page_tracks) == len(native_tracks) == 2
            for pt, nt in zip(page_tracks, native_tracks, strict=True):
                assert pt['file'].endswith('.m4a')
                assert nt['file'].endswith('.wav')
                for key in ('chapter', 'title', 'duration_seconds', 'origin'):
                    assert pt[key] == nt[key]
            page_data['publication']['audio'] = {**page_data['publication']['audio'], 'tracks': native_tracks}
        assert page_data == native_data
        assert 'src="../assets/analytics.js"' not in page
        assert 'src="../../assets/analytics.js"' not in page
        assert f'rel="canonical" href="https://lixity.de/demo/{mode}/index.html"' in page
        assert 'href="../report.html"' in page
        assert 'href="../../guides/first-look.html"' in page
        assert 'href="../../assets/research/sources.json"' in page
        assert site_data(page)['responses'] == {}
        assert '<link rel="stylesheet" href="../assets/publication.css"/>' in page
        assert '<script src="../assets/publication.js"></script>' in page
        manifest = json.loads(target.with_name('manifest.json').read_text(encoding='utf-8'))
        assert manifest['mode'] == mode
        assert manifest['capabilities']['automatic_external_requests'] is False
        assert manifest['capabilities']['analysis'] is (mode == 'reader')
        if mode == 'reader':
            assert manifest['schema_version'] == 'lixity-read-only-site/3'
            assert [track['chapter'] for track in manifest['audio']['tracks']] == [1, 2]
            assert all(track['origin'] == 'imported' for track in manifest['audio']['tracks'])
            assert '<link rel="stylesheet" href="../assets/speech-player.css"/>' in page
            assert '<script src="../assets/reader-audio.js"></script>' in page
            speech_css = (demo_assets / 'speech-player.css').read_text(encoding='utf-8')
            audio_js = (demo_assets / 'reader-audio.js').read_text(encoding='utf-8')
            assert speech_css.count((ROOT / 'src/lixity/ui/assets/speech-player.css').read_text(encoding='utf-8').strip()) == 1
            for asset in ('speech-player.js', 'reader-audio.js'):
                assert audio_js.count((ROOT / 'src/lixity/ui/assets' / asset).read_text(encoding='utf-8').strip()) == 1
            assert manifest['publication']['analysis_sections'] == ['chapters']
            assert 'href="analysis.html"' in page
            analysis = target.with_name('analysis.html').read_text(encoding='utf-8')
            assert '<link rel="stylesheet" href="../assets/analysis.css"/>' in analysis
            assert 'analysis-section-chapters' in analysis
            assert 'analysis-section-language' not in analysis
            assert 'rel="canonical" href="https://lixity.de/demo/reader/analysis.html"' in analysis
            assert 'src="../assets/analytics.js"' not in analysis
            assert 'rel="canonical"' not in native.files['analysis.html'].decode()
        assert manifest['research']['included'] is False
        for name, item in manifest['files'].items():
            # License notices and shared CSS/JS bundles live once under docs/demo/.
            base = target.parent.parent if (name.startswith('licenses/') or name in SHARED_DEMO_ASSETS) else target.parent
            content = (base / name).read_bytes()
            assert item == {'sha256': hashlib.sha256(content).hexdigest(), 'byte_length': len(content)}


def test_public_companion_contains_no_novel_and_actual_cap_omits_late_content(public_publications):
    from lixity.site_export import prepare_site

    root, publications = public_publications
    companion = publications['companion'].read_text(encoding='utf-8')
    source = (ROOT / 'samples/first-look.md').read_text(encoding='utf-8')
    data = site_data(companion)['publication']
    assert data['max_chapter'] == 3
    assert data['chapters'] == [{'number': 1}, {'number': 2}, {'number': 3}]
    for paragraph in (part.strip() for part in source.split('\n\n') if len(part.strip()) > 60):
        assert paragraph not in companion
    assert 'The receiving signature' not in companion
    assert 'A blank signature is an absence, not a name.' not in companion
    assert 'No receiving signature had yet been identified' not in companion
    assert 'Dispatch receipt (authored facsimile)' not in companion
    assert 'Office ledger (authored facsimile)' not in companion
    capped = prepare_site(root / 'research-demo', manuscript='harbour-manuscript.md',
        mode='reader', publication_profile='readers', max_chapter=3, include_source_files=True)
    public = b'\n'.join(capped.files.values())
    assert b'Someone had tried the eastern gate of Warehouse 4.' in public
    assert b'The Customs Note' not in public
    assert b'A blank signature is an absence, not a name.' not in public
    assert b'No receiving signature had yet been identified' not in public


def test_public_demo_staging_rejects_unreviewed_analysis_scope(tmp_path, mutable_publications):
    from scripts.stage_pages import stage

    manifest_file = mutable_publications['reader'].with_name('manifest.json')
    manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
    manifest['publication']['analysis_sections'] = ['full']
    manifest_file.write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(ValueError, match=r'reviewed website manifest|analysis scope'):
        stage(tmp_path / 'docs', tmp_path / 'unreviewed')


def test_public_demo_staging_rejects_another_chapter_audio_scope(tmp_path, mutable_publications):
    from scripts.stage_pages import stage

    manifest_file = mutable_publications['reader'].with_name('manifest.json')
    manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
    manifest['audio']['tracks'][0]['chapter'] = 2
    manifest_file.write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(ValueError, match='reader demo audio'):
        stage(tmp_path / 'docs', tmp_path / 'unreviewed')


def test_pages_stages_only_two_approved_publication_manifest_inventories(tmp_path, mutable_publications):
    from scripts.public_demos import SHARED_DEMO_ASSETS
    from scripts.stage_pages import stage

    docs = tmp_path / 'docs'
    unapproved = ('demo/reader/local-notes.txt', 'demo/companion/extra.html',
                  'demo/other/index.html', 'demo/other/manifest.json')
    for name in unapproved:
        path = docs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('UNREVIEWED_LOCAL_MATERIAL', encoding='utf-8')
    destination = tmp_path / 'published'
    stage(docs, destination)
    expected = set()
    for mode, target in mutable_publications.items():
        manifest = json.loads(target.with_name('manifest.json').read_text(encoding='utf-8'))
        expected.add('demo/' + mode + '/manifest.json')
        for name in manifest['files']:
            expected.add(('demo/' + name) if name in SHARED_DEMO_ASSETS else ('demo/' + mode + '/' + name))
    actual = {path.relative_to(destination).as_posix() for path in (destination / 'demo').rglob('*') if path.is_file()}
    assert actual == expected
    assert not any((destination / name).exists() for name in unapproved)
    mutable_publications['reader'].write_text('Changed after review', encoding='utf-8')
    with pytest.raises(ValueError, match=r'changed|checksum'):
        stage(docs, tmp_path / 'changed-output')


@pytest.mark.parametrize("builder", [
    example_publications.build_research_demo,
    example_publications.build_publication_examples,
])
def test_public_build_rejects_an_unreviewed_manuscript_before_writing(tmp_path, builder):
    project = tmp_path / "project"
    project.mkdir()
    manuscript = project / "harbour-manuscript.md"
    manuscript.write_text("Synthetic but unreviewed replacement.", encoding="utf-8")
    destination = tmp_path / "public"
    with pytest.raises(ValueError, match="reviewed synthetic manuscript"):
        builder(destination, project)
    assert not destination.exists()
    assert manuscript.read_text(encoding="utf-8") == "Synthetic but unreviewed replacement."
