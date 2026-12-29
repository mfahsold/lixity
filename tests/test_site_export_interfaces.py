"""Static website export is discoverable and guards native download scope."""

from pathlib import Path

import pytest

from lixity import api
from lixity.cli import main
from lixity.server.pdf_context import manuscript_pdf_token
from tests.site_export_support import assert_reader_disclosure, make_reader_project
from tests.support import recording_handler


def test_site_export_help_explains_explicit_disclosure(capsys):
    with pytest.raises(SystemExit) as stopped:
        main(["export-site", "--help"])
    assert stopped.value.code == 0
    output = capsys.readouterr().out
    for text in ("--include-research", "--include-source-files", "--project", "--output",
                 "read-only", "history", "new directory"):
        assert text in output


def test_site_export_is_discoverable_with_its_own_contract():
    command = next(item for item in api.about()["commands"] if item["name"] == "export-site")
    assert command["schema_version"] == "lixity-read-only-site/1"
    assert command["output"] == "directory|json"


@pytest.mark.parametrize("extra", [
    {"include_research": "yes"}, {"include_source_files": 1},
    {"include_source_files": True}, {"path": "/elsewhere"}, {"project_token": "stale"},
])
def test_site_download_rejects_ambiguous_scope_before_assembly(tmp_path: Path, extra):
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## One\n\nSynthetic prose remains untouched.\n")
    handler = recording_handler(tmp_path, source_input=manuscript)
    token = manuscript_pdf_token(handler.source_input, project_root=handler.workspace_root,
                                 language=handler.language, title=handler.title,
                                 thresholds=handler.thresholds)
    before = manuscript.read_bytes()
    handler._handle_site_export({"project_token": token, "include_research": False,
                                 "include_source_files": False, **extra})
    assert handler.response[0] == 400
    assert manuscript.read_bytes() == before
    assert not (tmp_path / "exports").exists()


def test_site_download_rejects_changed_selected_context(tmp_path: Path):
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## One\n\nSynthetic prose remains untouched.\n")
    handler = recording_handler(tmp_path, source_input=manuscript)
    token = manuscript_pdf_token(handler.source_input, project_root=handler.workspace_root,
                                 language=handler.language, title=handler.title,
                                 thresholds=handler.thresholds)
    handler.__class__.language = "de"
    handler._handle_site_export({"project_token": token, "include_research": False,
                                 "include_source_files": False})
    assert handler.response[0] == 409


def test_native_site_download_contains_only_selected_project_without_writes(tmp_path: Path):
    import io
    import json
    import zipfile

    from tests.support import LoopbackServer, make_handler, send

    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## One\n\nA synthetic door opens.\n\n## Two\n\nA synthetic window closes.\n")
    (tmp_path / "lixity.toml").write_text('title = "Reading copy"\nlanguage = "de"\n')
    (tmp_path / "private-notes.txt").write_text("Must not be implicitly published")
    handler = make_handler(tmp_path, source_input=manuscript, language="de")
    token = manuscript_pdf_token(handler.source_input, project_root=handler.workspace_root,
                                 language=handler.language, title=handler.title,
                                 thresholds=handler.thresholds)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with LoopbackServer(handler) as server:
        response = send(server.port, "/api/site-export", payload={
            "project_token": token, "include_research": False, "include_source_files": False,
        })
        assert response.status == 200, response.body.decode(errors="replace")[:300]
        assert response.headers["content-type"] == "application/zip"
        assert len(response.headers["x-lixity-export-id"]) == 32
        assert response.headers["content-disposition"].endswith('reading-website.zip"')
        with zipfile.ZipFile(io.BytesIO(response.body)) as archive:
            assert "index.html" in archive.namelist()
            manifest = json.loads(archive.read("manifest.json"))
            assert manifest["schema_version"] == "lixity-read-only-site/1"
            document = archive.read("index.html").decode()
            assert 'data-read-only="true"' in document
            assert "A synthetic door opens." in document
            assert "Must not be implicitly published" not in document
            assert str(tmp_path) not in document
        cross_origin = send(server.port, "/api/site-export", payload={
            "project_token": token, "include_research": False, "include_source_files": False,
        }, headers={"Origin": "https://untrusted.example"})
        assert cross_origin.status == 403
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_native_selected_chapters_bind_to_the_displayed_source(tmp_path: Path):
    from hashlib import sha256

    from tests.support import LoopbackServer, make_handler, send

    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("# Example\n\n## One\n\nA red lamp is on.\n\n## Two\n\nA blue lamp is off.\n")
    handler = make_handler(tmp_path, source_input=manuscript, language="en")
    request = {
        "project_token": manuscript_pdf_token(
            handler.source_input, project_root=handler.workspace_root, language=handler.language,
            title=handler.title, thresholds=handler.thresholds,
        ),
        "mode": "reader", "chapter_numbers": [2], "expected_source_sha256": sha256(manuscript.read_bytes()).hexdigest(),
        "include_research": False, "include_source_files": False,
    }
    with LoopbackServer(handler) as server:
        assert send(server.port, "/api/site-preflight", payload=request).json["preflight"]["chapter_numbers"] == [2]
        assert send(server.port, "/api/site-export", payload=request).status == 200
        assert send(server.port, "/api/site-export", payload={**request, "chapter_numbers": []}).status == 400
        assert send(server.port, "/api/site-export", payload={**request, "chapter_numbers": [2, 2]}).status == 400
        assert send(server.port, "/api/site-export", payload={**request, "chapter_numbers": [3]}).status == 400
        manuscript.write_text(manuscript.read_text().replace("## One", "## Renamed"))
        for route in ("/api/site-preflight", "/api/site-export"):
            assert send(server.port, route, payload=request).status == 409


def test_collaboration_export_projects_only_opted_in_chapters(tmp_path: Path):
    from hashlib import sha256

    from tests.support import LoopbackServer, make_handler, send

    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## One\n\nA red lamp is on.\n\n## Two\n\nA blue lamp is off.\n")
    (tmp_path / "private.txt").write_text("Private synthetic note.")
    settings = tmp_path / "lixity.toml"
    handler = make_handler(tmp_path, source_input=manuscript, language="en")

    def request_payload():
        return {
            "project_token": manuscript_pdf_token(
                handler.source_input, project_root=handler.workspace_root, language=handler.language,
                title=handler.title, thresholds=handler.thresholds,
            ),
            "chapter_numbers": [2],
            "expected_source_sha256": sha256(manuscript.read_bytes()).hexdigest(),
        }

    route = "/api/collaboration-share"
    with LoopbackServer(handler) as server:
        assert send(server.port, route, payload=request_payload()).status == 400
        settings.write_text('[collaboration]\nenabled = true\nreview_url = "https://author:token@example.test/"\n')
        assert send(server.port, route, payload=request_payload()).status == 400
        settings.write_text("[collaboration]\nenabled = true\n")
        payload = request_payload()
        check = send(server.port, route, payload={**payload, "preflight": True})
        assert check.status == 200
        assert b"blue lamp" not in check.body
        result = send(server.port, route, payload=payload)
        assert result.status == 200
        assert result.headers["content-disposition"].endswith('lixity-review-share.json"')
        assert result.json["chapters"] == [{"number": 2, "title": "Two", "text": "A blue lamp is off."}]
        assert check.json["review_share"] == {"chapter_numbers": [2], "byte_length": len(result.body)}
        assert b"red lamp" not in result.body and b"Private synthetic note" not in result.body
        assert send(server.port, route, payload={**payload, "chapter_numbers": [2, 2]}).status == 400
        assert send(server.port, route, payload=payload, headers={"Origin": "https://untrusted.example"}).status == 403
        manuscript.write_text("## Changed\n\nA synthetic passage.\n")
        assert send(server.port, route, payload=payload).status == 409


def test_export_logs_correlate_server_and_browser_without_content(tmp_path: Path):
    import io
    from threading import Event

    from lixity import log
    from tests.support import LoopbackServer, make_handler, send

    manuscript = tmp_path / "private-manuscript-name.md"
    manuscript.write_text("## One\n\nPRIVATE_SYNTHETIC_PROSE remains private.\n")
    handler = make_handler(tmp_path, source_input=manuscript)
    token = manuscript_pdf_token(handler.source_input, project_root=handler.workspace_root,
                                 language=handler.language, title=handler.title,
                                 thresholds=handler.thresholds)
    body_written = Event()

    class ExportLog(io.StringIO):
        def write(self, entry: str) -> int:
            count = super().write(entry)
            if " stage=body_written " in entry:
                body_written.set()
            return count

    output = ExportLog()
    log.configure(level="INFO", stream=output, force=True)
    try:
        with LoopbackServer(handler) as server:
            response = send(server.port, "/api/site-export", payload={
                "project_token": token, "include_research": False, "include_source_files": False,
            })
            assert response.status == 200
            export_id = response.headers["x-lixity-export-id"]
            receipt = send(server.port, "/api/site-export-report", payload={
                "export_id": export_id, "stage": "response_read", "error_name": "AbortError",
            })
            assert receipt.status == 200
            cross_origin = send(server.port, "/api/site-export-report", payload={
                "export_id": export_id, "stage": "response_read", "error_name": "AbortError",
            }, headers={"Origin": "https://untrusted.example"})
            assert cross_origin.status == 403
            assert body_written.wait(timeout=5), "Export handler did not log its completed write"
    finally:
        log.configure(level="INFO", force=True)
    lines = output.getvalue()
    for stage in ("body_written", "response_read"):
        assert f"id={export_id} stage={stage}" in lines
    for stage in ("request", "validated", "zip_preparation", "prepared"):
        assert f"id={export_id} stage={stage}" not in lines
    assert "bytes=" in lines and "duration_ms=" in lines and "error=AbortError" in lines
    for private in (token, str(tmp_path), manuscript.name, "PRIVATE_SYNTHETIC_PROSE"):
        assert private not in lines


@pytest.mark.parametrize("extra", [
    {"export_id": "private text"}, {"stage": "private text"},
    {"error_name": "private text"}, {"message": "private text"}, {"stage": "response_read\nforged"},
    {"profile_count": 51}, {"profile_count": True}, {"http_status": 600},
])
def test_export_receipts_reject_unbounded_diagnostics(tmp_path: Path, extra):
    handler = recording_handler(tmp_path)
    handler._handle_site_export_report({
        "export_id": "a" * 32, "stage": "response_read", "error_name": "AbortError", **extra,
    })
    assert handler.response[0] == 400
    assert handler.response[1]["message"] == "Invalid export receipt"


def test_cli_site_export_uses_project_language_and_prints_manifest(tmp_path: Path, capsys):
    import json

    source = tmp_path / "project"
    source.mkdir()
    (source / "manuscript.md").write_text("## Eins\n\nEine Tür öffnet sich.\n")
    (source / "lixity.toml").write_text('manuscript = "manuscript.md"\nlanguage = "de"\n')
    destination = tmp_path / "reading-copy"
    assert main(["export-site", "--project", str(source), "-o", str(destination), "--json"]) == 0
    result = capsys.readouterr()
    manifest = json.loads(result.out)
    assert manifest == json.loads((destination / "manifest.json").read_text())
    assert manifest["schema_version"] == "lixity-read-only-site/1"
    assert '<html lang="de"' in (destination / "index.html").read_text()
    assert not (source / "exports").exists()
    assert main(["export-site", "--project", str(source), "-o", str(destination)]) == 1
    assert capsys.readouterr().err


def test_publication_profile_settings_require_current_project_token(tmp_path: Path):
    manuscript = tmp_path / 'manuscript.md'
    manuscript.write_text('## One\n\nSynthetic prose.\n')
    handler = recording_handler(tmp_path, source_input=manuscript)
    handler._handle_settings({'site_publications': {}})
    assert handler.response[0] == 409
    assert not (tmp_path / 'lixity.toml').exists()


@pytest.mark.parametrize('mode', ['reader', 'companion'])
def test_publication_cli_cap_is_applied_before_output(tmp_path: Path, capsys, mode):
    import json

    project = tmp_path / 'project'
    make_reader_project(project)
    output = tmp_path / 'website'
    assert main(['export-site', '--project', str(project), '-o', str(output),
                 '--mode', mode, '--publication-profile', 'readers', '--max-chapter', '1', '--json']) == 0
    manifest = json.loads(capsys.readouterr().out)
    assert manifest['mode'] == mode and manifest['publication']['max_chapter'] == 1
    page = (output / 'index.html').read_text()
    assert_reader_disclosure(page, mode)


@pytest.mark.parametrize('mode', ['reader', 'companion'])
def test_native_publication_download_uses_public_title_and_curated_scope(tmp_path: Path, mode):
    import io
    import json
    import zipfile

    from tests.support import LoopbackServer, make_handler, send

    project = tmp_path / 'project'
    manuscript = make_reader_project(project)
    handler = make_handler(project, source_input=manuscript, language='de')
    token = manuscript_pdf_token(handler.source_input, project_root=handler.workspace_root,
                                 language=handler.language, title=handler.title,
                                 thresholds=handler.thresholds)
    with LoopbackServer(handler) as server:
        response = send(server.port, '/api/site-export', payload={
            'project_token': token, 'include_research': False, 'include_source_files': False,
            'mode': mode, 'publication_profile': 'readers', 'max_chapter': 1,
        })
    assert response.status == 200, response.body.decode(errors='replace')[:200]
    assert 'Public_reading_companion-reading-website.zip' in response.headers['content-disposition']
    assert 'private-draft-name' not in response.headers['content-disposition']
    with zipfile.ZipFile(io.BytesIO(response.body)) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        assert manifest['mode'] == mode and manifest['research']['included'] is False
        assert manifest['analysis'] is None
        page = archive.read('index.html').decode()
        assert_reader_disclosure(page, mode)
