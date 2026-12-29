"""One HTTP origin retains independent synthetic project workspaces."""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Event, RLock

from lixity.server import LixityServerHandler
from tests.support import LoopbackServer


def test_two_projects_keep_their_tabs_and_routes_independent(tmp_path, monkeypatch):
    from lixity.server.workspaces import WorkspaceRegistry

    files = []
    projects = (('First', 7, 47.25, 4), ('Second', 10, 52.5, 7))
    for name, cutoff, minimum_share, min_chapters in projects:
        project = tmp_path / name
        project.mkdir()
        (project / 'lixity.toml').write_text(f'title = "{name}"\nlanguage = "en"\n'
                                            f'short_sentence_max = {cutoff}\nsticky_glue_pct = {minimum_share}\n'
                                            f'min_chapters = {min_chapters}\n')
        source = project / 'manuscript.md'
        source.write_text(f'## {name}\n\nA bird watches the {name.lower()} courtyard.\n')
        files.append(source)
    entered, release = Event(), Event()
    def slow_open(self, payload):
        entered.set()
        release.wait(2)
        return LixityServerHandler._handle_project_open(self, payload)
    handler = type('SyntheticApp', (LixityServerHandler,), {
        '_handle_project_open': slow_open,
        '_workspace_lock': RLock(), 'workspace_root': str(tmp_path), 'source_input': None,
        'exports_dir': str(tmp_path / 'exports'), 'dashboard_info': {},
        'project_open_overrides': {'language': 'fr'},
    })
    handler.refresh()
    with LoopbackServer(handler) as server:
        registry = WorkspaceRegistry(handler)
        server._server.workspaces = registry
        def request(method, path, body=None):
            connection = HTTPConnection('127.0.0.1', server.port)
            payload = json.dumps(body) if body is not None else None
            connection.request(method, path, payload, {'Content-Type': 'application/json'})
            response = connection.getresponse()
            value = response.read().decode()
            connection.close()
            return response.status, value
        status, raw = request('GET', '/')
        assert status == 303
        urls = []
        for source in files:
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(request, 'POST', '/api/project-open/', {'path': str(source)})
                assert entered.wait(1)
                if not release.is_set():
                    assert len(registry.items()) == 1, 'An unprepared candidate is not advertised'
                release.set()
                status, raw = pending.result(timeout=3)
            assert status == 200, raw
            urls.append(json.loads(raw)['workspace_url'])
        assert urls[0] != urls[1]
        monkeypatch.setattr('lixity.speech_status.worker_health', lambda target, **kwargs: {
            'target': target, 'state': 'ready' if target == 'local' else 'unavailable',
            'transport': 'loopback' if target == 'local' else 'ssh'})
        status, raw = request('GET', urls[0] + 'api/runtime')
        assert status == 200
        observation = json.loads(raw)
        assert observation['schema_version'] == 'lixity-runtime-local/1'
        assert [item['state'] for item in observation['audio']['targets']] == ['ready', 'unavailable', 'ready', 'ready']
        assert str(tmp_path) not in raw and 'courtyard' not in raw

        for index, (url, (_, _, minimum_share, min_chapters)) in enumerate(zip(urls, projects, strict=True)):
            status, html = request('GET', url)
            assert status == 200
            assert f'data-api="{url}api"' in html
            guide_path = "guides/metrics/en.html"
            assert f'href="{url}{guide_path}#' in html
            status, guide = request('GET', url + guide_path)
            assert status == 200 and f"{minimum_share:g}%" in guide
            assert "The limits for sentence rhythm" in guide
            assert f"Each measure needs at least {min_chapters} measurable chapters." in guide
            status, raw = request('GET', url + 'api')
            assert status == 200
            assert json.loads(raw)['project']['manuscript_loaded']
            assert json.loads(raw)['project']['language'] == 'en', 'Startup language must not override another project'
            assert registry.items()[index + 1]['url'] == url
        first_html = request('GET', urls[0])[1]
        token = re.search(r'<form id="settings-form"[^>]*data-project-token="([^"]+)"', first_html)[1]
        # Matching origin is insufficient: a project's token cannot cross scopes.
        status, _ = request('GET', urls[1] + 'api/project-structure?project_token=' + token)
        assert status == 409
        export = files[0].parent / 'exports'
        export.mkdir(exist_ok=True)
        (export / 'result.json').write_text('{"synthetic":true}')
        assert request('GET', urls[0] + 'artifact/result.json?project_token=' + token)[0] == 200
        assert request('GET', urls[1] + 'artifact/result.json?project_token=' + token)[0] == 409
        assert 'First' in request('GET', urls[0])[1]
        assert 'Second' in request('GET', urls[1])[1]
        status, _ = request('GET', '/w/' + '0' * 32 + '/')
        assert status == 410
        # A failed project open cannot replace an existing project.
        status, _ = request('POST', urls[0] + 'api/project-open', {'path': str(tmp_path / 'missing')})
        assert status == 404
        assert len(registry.items()) == 3
        # A second view of the same source still owns distinct audio jobs.
        from lixity.speech import generate_silence_wav
        from lixity.speech_jobs import SpeechJobs
        status, raw = request('POST', '/api/project-open', {'path': str(files[0])})
        same_project = json.loads(raw)['workspace_url']
        def render(_source, output, **_kwargs):
            output.write_bytes(generate_silence_wav(0.01))
        server._server.speech_jobs = SpeechJobs(renderer=render)
        digest = re.search(r'data-manuscript-source-sha256="([^"]+)"', first_html)[1]
        payload = {'project_token': token, 'source_sha256': digest, 'mode': 'preview', 'chapter': 1,
                   'profile': {'engine': 'qwen3', 'voice': 'Ryan', 'language': 'en'}}
        status, raw = request('POST', urls[0] + 'api/speech-render', payload)
        assert status == 202, raw
        identifier = json.loads(raw)['job']['id']
        query = f'?project_token={token}&source_sha256={digest}&id={identifier}'
        for _ in range(100):
            status, raw = request('GET', urls[0] + 'api/speech-job' + query)
            if json.loads(raw)['job']['state'] == 'ready':
                break
            time.sleep(0.01)
        assert json.loads(raw)['job']['state'] == 'ready'
        assert request('GET', same_project + 'api/speech-job' + query)[0] == 400
        assert request('GET', same_project + 'api/speech-audio' + query)[0] == 400
        status, raw = request('POST', urls[0] + 'api/workspace-close', {'id': urls[1].split('/')[2]})
        assert status == 200, raw
        assert request('GET', urls[1])[0] == 410
        assert files[1].is_file()
        assert 'First' in request('GET', urls[0])[1]


def test_marker_writes_and_editor_reads_finish_concurrently(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from tests.support import LoopbackServer, make_handler

    source = tmp_path / "manuscript.md"
    source.write_text("# Synthetic\n\nA bird crosses the garden.\n")
    handler = make_handler(tmp_path, source_input=source)
    handler.refresh()

    def add_marker(server):
        return server.request("/api/marker-add", payload={"line": 3, "kind": "todo", "note": "Check"},
                              timeout=5).status

    def open_editor(server):
        opened = server.request("/api/manuscript-edit", timeout=5)
        assert opened.status == 200
        from urllib.parse import urlencode

        query = urlencode({key: opened.json[key] for key in ("document", "revision")})
        return server.request("/api/manuscript-view?" + query, timeout=5).status

    with LoopbackServer(handler) as server, ThreadPoolExecutor(max_workers=4) as executor:
        operations = [(executor.submit(add_marker, server), executor.submit(open_editor, server))
                      for _ in range(100)]
        for marker, editor in operations:
            assert marker.result(timeout=10) == 200
            assert editor.result(timeout=10) in (200, 409)


def test_live_dashboard_omits_duplicate_fallback_and_keeps_nonce_per_response(tmp_path):
    import re

    from lixity.server.views import build_server_dashboard
    from tests.support import LoopbackServer, make_handler

    source = tmp_path / "manuscript.md"
    source.write_text("# Synthetic\n\nThe compass 🧭 stayed on the table.\n")
    handler = make_handler(tmp_path, source_input=source)
    handler.refresh()

    with LoopbackServer(handler) as server:
        first, second = server.request("/"), server.request("/")
    assert first.status == second.status == 200
    assert b"<noscript><div class=\"ptext-inner\">" not in first.body
    assert b"Generate an offline HTML report" in first.body
    nonces = []
    for response in (first, second):
        assert len(response.body) == int(response.headers["content-length"])
        match = re.search(r"'nonce-([^']+)'", response.headers["content-security-policy"])
        assert match is not None
        nonces.append(match[1])
        assert f'<script nonce="{match[1]}"'.encode() in response.body
        assert b"<script>" not in response.body
    assert nonces[0] != nonces[1]
    html, _ = build_server_dashboard(str(source))
    encoded, _ = build_server_dashboard(str(source), encode_html=True)
    assert isinstance(html, str) and encoded == html.encode("utf-8")
    offline, _ = build_server_dashboard(str(source), controls=False)
    assert '<noscript><div class="ptext-inner"><p>The compass 🧭 stayed on the table.' in offline


def test_workspace_limit_rejects_large_source_and_retains_current_view(tmp_path):
    from lixity.server.constants import MAX_DASHBOARD_SOURCE_BYTES
    from tests.support import LoopbackServer, make_handler

    source = tmp_path / "manuscript.md"
    source.write_text("# Synthetic\n\nThe compass stayed on the table.\n")
    handler = make_handler(tmp_path, source_input=source)
    handler.refresh()

    other = tmp_path / "large"
    other.mkdir()
    with (other / "manuscript.md").open("wb") as stream:
        stream.truncate(MAX_DASHBOARD_SOURCE_BYTES + 1)

    with LoopbackServer(handler) as server:
        response = server.request("/api/project-open", payload={"path": str(other)})
        assert response.status == 413
        assert "16 MiB" in response.json["message"]
        assert handler.source_input == str(source)
        with source.open("r+b") as stream:
            stream.truncate(MAX_DASHBOARD_SOURCE_BYTES + 1)
        assert server.request("/api/analyze", payload={}).status == 413
        page = server.request("/")
        assert page.status == 200 and b"The compass stayed on the table." in page.body
        assert b'data-dashboard-freshness="unreadable"' in page.body


def test_unexpected_route_failure_returns_one_generic_response(tmp_path, caplog):
    from tests.support import LoopbackServer, make_handler

    def unexpected(_self):
        raise KeyError("private response details")

    handler = make_handler(tmp_path, _handle_api_index=unexpected)
    handler.refresh()
    with LoopbackServer(handler) as server:
        failed = server.request("/api")
        assert failed.status == 500
        assert failed.json["message"] == "Unexpected server error"
        assert server.request("/").status == 200
    assert "event=http_handler_failed" in caplog.text
    assert "method=GET" in caplog.text
    assert "error=KeyError" in caplog.text
    assert "private response details" not in caplog.text


def test_workspace_shell_eviction_restores_or_reports_missing_source(tmp_path):
    from lixity.server.workspaces import WorkspaceRegistry
    from tests.support import LoopbackServer, make_handler

    files = []
    for name in ("First", "Second"):
        root = tmp_path / name
        root.mkdir()
        source = root / "manuscript.md"
        source.write_text(f"## {name}\n\nThe {name.lower()} courtyard was quiet.\n", encoding="utf-8")
        files.append(source)
    handler = make_handler(files[0].parent, source_input=files[0])
    handler.refresh()
    limit = len(handler.dashboard_html.body) + 32 * 1024
    registry = WorkspaceRegistry(handler, html_budget=limit)
    with LoopbackServer(handler) as server:
        server._server.workspaces = registry
        first = server.request("/").headers["location"]
        second = server.request("/api/project-open", payload={"path": str(files[1])}).json["workspace_url"]
        assert registry.default._cached_shell() is None
        assert registry._shell_cache._size <= limit
        assert b"The first courtyard was quiet." in server.request(first).body
        assert registry.default._cached_shell() is not None
        files[1].unlink()
        failure = server.request(second)
        assert failure.status == 503
        assert failure.headers["retry-after"] == "1"
        assert not registry._shell_cache.get(second + "api")
        files[1].write_text("## Recovered\n\nThe source is available again.\n", encoding="utf-8")
        assert b"The source is available again." in server.request(second).body
        assert registry._shell_cache._size <= limit


def test_registered_translation_opens_under_shared_project(tmp_path):
    import pytest

    from lixity.config import prepare_project_settings
    from lixity.project_structure import inspect_project
    from lixity.speech import generate_silence_wav
    from lixity.speech_artifacts import retain_chapter_audio
    from tests.support import make_handler

    (tmp_path / "lixity.toml").write_text(
        'language = "de"\nmanuscript = "roman.md"\nappendix_marker = "## Anmerkungen"\n'
    )
    original = tmp_path / "roman.md"
    original.write_text("## Beginn\n\nDer Anfang.\n\n## Anmerkungen\n\nEin Quellenverweis.\n")
    translation = tmp_path / "translations" / "en.md"
    translation.parent.mkdir()
    translation.write_text("## Beginning\n\nThe beginning.\n\n## Notes and Bibliography\n\nA reference.\n")
    row = {"path": "translations/en.md", "language": "en", "title": "English edition",
           "appendix_marker": "## Notes and Bibliography"}
    prepare_project_settings(tmp_path, {"manuscript_editions": {"english": row}}).commit()
    handler = make_handler(tmp_path, source_input=original)
    with LoopbackServer(handler) as server:
        opened = server.request("/api/project-open", payload={"path": str(tmp_path), "edition": "english"})
        assert opened.status == 200, opened.json
        assert opened.json["language"] == "en"
        assert opened.json["workspace_root"] == str(tmp_path)
        assert opened.json["manuscript"] == str(translation)
        assert handler.dashboard_info["chapters"] == 1
        assert b'<html lang="de">' in server.request("/").body
        import hashlib
        import io
        import zipfile

        from lixity.server.pdf_context import manuscript_pdf_token, project_settings_token

        digest = hashlib.sha256(translation.read_bytes()).hexdigest()
        audio = server.request("/api/audio-editions", payload={
            "project_token": project_settings_token(tmp_path, str(translation)), "source_sha256": digest,
            "action": "create", "name": "English reading", "language": "en", "import_current": False})
        assert audio.status == 200, audio.json
        assert [chapter["title"] for chapter in audio.json["chapters"]] == ["Beginning"]
        with pytest.raises(ValueError, match="Unknown chapter for this manuscript"):
            retain_chapter_audio(tmp_path, generate_silence_wav(0.1), source_sha256=digest, chapter=2,
                                 origin="imported", manuscript=translation)
        package = server.request("/api/site-export", payload={
            "project_token": manuscript_pdf_token(str(translation), project_root=str(tmp_path), language="en",
                                                  title="English edition", thresholds=handler.thresholds),
            "include_research": False, "include_source_files": False})
        assert package.status == 200
        assert package.headers["content-disposition"].endswith('-en-reading-website.zip"')
        with zipfile.ZipFile(io.BytesIO(package.body)) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            reader = archive.read("index.html")
        assert manifest["manuscript"]["source_sha256"] == digest
        assert b'id="ch-1"' in reader and b'id="ch-2"' not in reader
        assert b"Notes and Bibliography" in reader
        missing = server.request("/api/project-open", payload={"path": str(tmp_path), "edition": "unknown"})
        assert missing.status == 400
        saved = server.request("/api/settings", payload={
            "project_token": project_settings_token(tmp_path, str(translation)),
            "manuscript_editions": {"english": {**row, "appendix_marker": ""}},
        })
        assert saved.status == 200, saved.json
        assert handler.dashboard_info["chapters"] == 2
        assert b'<html lang="de">' in server.request("/").body
        assert server.request("/api/project-open", payload={"path": str(tmp_path)}).status == 200
        assert handler.dashboard_info["chapters"] == 1
    report = inspect_project(tmp_path, selected_manuscript=translation)
    assert report["manuscript_editions"] == {"english": {**row, "appendix_marker": ""}}
    assert "manuscript-selection-mismatch" not in [issue["code"] for issue in report["issues"]]
    moved = translation.rename(tmp_path / "moved.md")
    missing_report = inspect_project(tmp_path, selected_manuscript=original)
    assert any(issue["code"] == "manuscript-missing" and issue["path"] == row["path"]
               for issue in missing_report["issues"])
    moved.rename(translation)
    assert inspect_project(tmp_path, selected_manuscript=original)["has_errors"] is False


def test_edition_review_read_releases_workspace_and_rejects_stale_result(tmp_path, monkeypatch):
    from lixity import edition_review
    from lixity.server.pdf_context import project_settings_token
    from tests.support import make_handler, send

    source = tmp_path / "source.md"
    source.write_text("## One\n\nThe light is on.")
    replacement = tmp_path / "replacement.md"
    replacement.write_text("## Two\n\nThe light is off.")
    handler = make_handler(tmp_path, source_input=source, _workspace_lock=RLock())
    entered, release = Event(), Event()

    def delayed_review(root, manuscript, settings, payload):
        assert manuscript == str(source)
        entered.set()
        assert release.wait(5)
        return {"links": [{"source_title": "The original selection"}]}

    monkeypatch.setattr(edition_review, "review", delayed_review)
    with LoopbackServer(handler) as server, ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(send, server.port, "/api/edition-review", payload={
            "action": "list", "project_token": project_settings_token(tmp_path, str(source)),
        })
        try:
            assert entered.wait(5)
            assert handler._workspace_lock.acquire(timeout=2)
            try:
                handler.source_input = str(replacement)
            finally:
                handler._workspace_lock.release()
        finally:
            release.set()
        response = future.result(timeout=5)
        assert response.status == 409
        assert b"The original selection" not in response.body


def test_edition_review_keeps_each_baseline_and_rejects_stale_confirmation(tmp_path):
    import pytest

    from lixity.edition_review import review
    from lixity.research.repository import ResearchConflictError

    source = tmp_path / "de.md"
    target = tmp_path / "en.md"
    source.write_text("## Beginn\n\nDer Beginn.\n\n## Ende\n\nDas Ende.\n")
    target.write_text("## One\n\nThe beginning.\n\n## Two\n\nThe rest.\n")
    settings = {"manuscript_editions": {lang: {"path": lang + ".md", "title": lang, "language": lang}
                                       for lang in ("de", "en")}}

    def call(action, **fields):
        return review(tmp_path, str(target), settings, {"source": "de", "target": "en", "action": action,
                                                       "source_chapter": 1, "target_chapter": 1, **fields})

    preview = call("compare")
    assert preview["previous"] is None and not (tmp_path / "edition-reviews").exists()
    call("confirm", token=preview["token"])
    second = call("compare", target_chapter=2)
    call("confirm", target_chapter=2, token=second["token"])
    source.write_text(source.read_text().replace("Der Beginn.", "Ein neuer Beginn."))
    assert [row["state"] for row in call("list")["links"]] == ["source_changed", "source_changed"]
    original_target = target.read_text()
    target.write_text(original_target.replace("The beginning.", "A new beginning."))
    assert [row["state"] for row in call("list")["links"]] == ["both_changed", "source_changed"]
    both = call("compare")
    assert "The beginning." in both["previous_translation"] and "A new beginning." in both["translation"]
    target.write_text(original_target)
    with pytest.raises(ResearchConflictError):
        call("confirm", token=both["token"], decision="independent")
    newer = call("compare")
    assert "Der Beginn." in newer["previous"] and "Ein neuer Beginn." in newer["original"]
    with pytest.raises(ResearchConflictError):
        call("confirm", token=preview["token"])
    call("confirm", token=newer["token"])
    source.write_text(source.read_text().replace("## Beginn", "## Anfang"))
    assert [row["state"] for row in call("list")["links"]] == ["reviewed", "unresolved"]

    from lixity.config import prepare_project_settings
    from lixity.project_backup import backup, restore

    prepare_project_settings(tmp_path, settings).commit()
    bundle = tmp_path.parent / (tmp_path.name + "-bundle")
    restored = tmp_path.parent / (tmp_path.name + "-restored")
    backup(tmp_path, bundle, manuscript="de.md", include_manuscript_editions=True)
    restore(bundle, restored)
    restored_report = review(restored, str(restored / "en.md"), settings,
                             {"action": "list", "source": "de", "target": "en"})
    assert restored_report == call("list")
    original_review, = (tmp_path / "edition-reviews").glob("*.json")
    assert (restored / "edition-reviews" / original_review.name).read_bytes() == original_review.read_bytes()


def test_edition_review_preserves_legacy_evidence_and_explicit_literary_decision(tmp_path):
    import pytest

    from lixity.edition_review import review
    from lixity.research.repository import ResearchConflictError

    source, target = tmp_path / "de.md", tmp_path / "en.md"
    source.write_text("## Beginn\n\nEr wartet.")
    target.write_text("## Start\n\nHe waits.")
    settings = {"manuscript_editions": {lang: {"path": lang + ".md", "title": lang, "language": lang}
                                       for lang in ("de", "en")}}

    def call(action, **fields):
        return review(tmp_path, str(target), settings, {"source": "de", "target": "en", "action": action,
                                                       "source_chapter": 1, "target_chapter": 1, **fields})

    token = call("compare")["token"]
    with pytest.raises(ValueError, match="decision"):
        call("confirm", token=token, decision="independent")
    call("confirm", token=token)
    path, = (tmp_path / "edition-reviews").glob("*.json")
    record = json.loads(path.read_bytes())
    assert record["version"] == 5
    legacy, = record["links"]
    del legacy["target_body"], legacy["decision"]
    for version in (1, 2, 3, 4):
        path.write_text(json.dumps({"version": version, "links": [legacy]}))
        before = path.read_bytes()
        assert call("compare")["previous_translation"] is None
        assert path.read_bytes() == before

    source.write_text("## Beginn\n\nEr bleibt.")
    target.write_text("## Start\n\nHe waits by the gate.")
    both = call("compare")
    assert both["previous_translation"] is None and both["previous"] == "Er wartet."
    assert call("list")["links"][0]["state"] == "both_changed"
    with pytest.raises(ValueError, match="decision"):
        call("confirm", token=both["token"], decision="guess")
    assert path.read_bytes() == before
    call("confirm", token=both["token"], decision="independent")
    with pytest.raises(ResearchConflictError):
        call("confirm", token=both["token"])
    row, = call("list")["links"]
    assert (row["state"], row["decision"]) == ("reviewed", "independent")
    latest = call("compare")
    assert latest["previous_translation"] == latest["translation"] == "He waits by the gate."
    assert latest["decision"] == "independent"
    kept = path.read_bytes()
    call("confirm", token=latest["token"], decision="independent")
    assert path.read_bytes() == kept
    baseline, = json.loads(kept)["links"]
    assert baseline.pop("history") == [legacy]
    target.write_text("## Start\n\nHe stands by the gate.")
    assert call("list")["links"][0]["state"] == "target_changed"
    call("confirm", token=call("compare")["token"])
    data = json.loads(path.read_bytes())
    assert data["links"][0]["history"] == [legacy, baseline]
    sample, = call("sample", ids=[0])["sample"]
    assert "He waits" not in json.dumps(sample)
    data["links"][0]["target_body"] = "Misattributed translation."
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="does not match"):
        call("compare")


def test_edition_passages_track_split_translation_and_require_reassignment(tmp_path):
    from lixity.edition_review import review

    source = tmp_path / "de.md"
    target = tmp_path / "en.md"
    source.write_text("## Beginn\n\nAlpha.\n\nBravo.\n\nCharlie.")
    target.write_text("## One\n\nFirst.\n\n## Two\n\nSecond.")
    settings = {"manuscript_editions": {lang: {"path": lang + ".md", "title": lang, "language": lang}
                                       for lang in ("de", "en")}}

    def call(action, **fields):
        return review(tmp_path, str(target), settings, {"source": "de", "target": "en", "action": action,
                                                       "source_chapter": 1, **fields})

    a = {"source_paragraph": 1, "target_chapter": 1, "target_paragraph": 1}
    b = {"source_paragraph": 2, "target_chapter": 2, "target_paragraph": 1}
    for pair in (a, b):
        call("confirm", **pair, token=call("compare", **pair)["token"])
    source.write_text(source.read_text().replace("Bravo.", "Bravo again."))
    assert [r["state"] for r in call("list")["links"]] == ["reviewed", "source_changed"]
    preview = call("compare", **b)
    assert (preview["previous"], preview["original"], preview["translation"]) == ("Bravo.", "Bravo again.", "Second.")
    source.write_text(source.read_text().replace("Bravo again.", ""))
    assert call("list")["links"][1]["state"] == "unresolved"


def test_edition_ranges_reader_hints_and_guarded_confirmation(tmp_path):
    import pytest

    from lixity.edition_review import review
    from lixity.research.repository import ResearchConflictError

    settings = {"manuscript_editions": {lang: {"path": lang + ".md", "title": lang, "language": lang}
                                       for lang in ("de", "en")}}
    original, translation = tmp_path / "de.md", tmp_path / "en.md"
    original.write_text("## Hafen\n\nDer Hafen.\n\nEine Lampe.\n\nDer Mond.")
    translation.write_text("## Port\n\nThe harbour.\n\nA red light.")
    pair = {"source": "de", "target": "en", "source_chapter": 1, "target_chapter": 1,
            "source_paragraph": 1, "source_end": 2, "target_paragraph": 1, "target_end": 2}

    def call(action, workspace=translation, **params):
        return review(tmp_path, str(workspace), settings, {"action": action, **pair, **params})

    preview = call("compare")
    assert preview["original"] == "Der Hafen.\n\nEine Lampe."
    with pytest.raises(ResearchConflictError):
        call("confirm", token=preview["token"], target_end=1)
    call("confirm", token=preview["token"])
    original.write_text(original.read_text().replace("Eine Lampe.", "Eine rote Lampe."))
    for workspace in (original, translation):
        hint, = (row for row in call("reader", workspace)["hints"] if row["state"] == "source_changed")
        assert hint["state"] == "source_changed"
        comparison = call("reader_compare", workspace, id=hint["id"])
        assert comparison["previous"] == preview["original"]
        assert comparison["previous_translation"] == preview["translation"]
        assert comparison["original"].endswith("Eine rote Lampe.")
    with pytest.raises(ValueError):
        call("confirm", original, token=comparison["token"])


def test_new_paragraph_coverage_omission_and_selected_sample(tmp_path):
    from lixity.edition_review import review

    editions = {lang: {"path": lang + ".md", "title": lang, "language": lang} for lang in ("de", "en")}
    source, target = tmp_path / "de.md", tmp_path / "en.md"
    source.write_text("## Hafen\n\nAlpha.\n\nBravo.")
    target.write_text("## Port\n\nFirst.\n\nSecond.")

    def call(action, **fields):
        return review(tmp_path, str(target), {"manuscript_editions": editions},
                      {"source": "de", "target": "en", "action": action, **fields})

    for n in (1, 2):
        fields = {'source_chapter': 1, 'target_chapter': 1, 'source_paragraph': n, 'target_paragraph': n}
        call("confirm", token=call("compare", **fields)["token"], **fields)
    source.write_text(source.read_text().replace("Bravo.", "Inserted.\n\nBravo."))
    gap, = call("list")["coverage"]
    assert gap["excerpt"] == "Inserted." and gap["paragraph"] == 2
    assert [row["state"] for row in call("list")["links"]] == ["reviewed", "reviewed"]
    sample, = call("sample", ids=[1])["sample"]
    assert sample["texts"] == {"source": "Bravo.", "target": "Second."}
    fields = {k: gap[k] for k in ("side", "chapter", "paragraph", "digest")}
    call("omit", **fields)
    assert call("list")["coverage"][0]["state"] == "omitted"
    call("restore", **fields)
    assert call("list")["coverage"] == [gap]


def test_edition_reader_passage_finds_reviewed_range_by_verified_source_lines(tmp_path):
    import pytest

    from lixity.edition_review import review
    from lixity.pipeline import (
        document_paragraph_texts,
        paragraph_identity,
        resolve_document_config,
    )
    from lixity.research.repository import ResearchConflictError

    original, translation = tmp_path / "de.md", tmp_path / "en.md"
    original.write_text("## Hafen\n\nDer *Hafen*.\nMit einer Kaimauer.\n\nDie Lampe.\n\nDer Mond.\n\n## Anhang\n\nQuellen.")
    translation.write_text("## Port\n\nThe harbour has a quay and a light.\n\n## Notes and Bibliography\n\nReferences.")
    settings = {"appendix_marker": "## Anhang", "manuscript_editions": {
        "de": {"path": "de.md", "title": "Deutsch", "language": "de"},
        "en": {"path": "en.md", "title": "English", "language": "en", "appendix_marker": "## Notes and Bibliography"},
    }}
    pair = {"source": "de", "target": "en", "source_chapter": 1, "target_chapter": 1,
            "source_paragraph": 1, "source_end": 2, "target_paragraph": 1}
    previews = review(tmp_path, str(translation), settings, {**pair, "action": "list"})
    assert [chapter["title"] for chapter in previews["sources"]] == ["Hafen"]
    assert [chapter["title"] for chapter in previews["targets"]] == ["Port"]
    comparison = review(tmp_path, str(translation), settings, {**pair, "action": "compare"})
    review(tmp_path, str(translation), settings, {**pair, "action": "confirm", "token": comparison["token"]})

    def request(file, index):
        language = file.stem
        content = file.read_text()
        config, _ = resolve_document_config(content, language, project_config={
            **settings, **settings["manuscript_editions"][language],
        })
        paragraph = document_paragraph_texts(content, config)[index]
        return {"action": "reader_passage", "chapter": paragraph.chapter_num, **paragraph_identity(paragraph)}

    for file, index in ((original, 0), (original, 1), (translation, 0)):
        match, = review(tmp_path, str(file), settings, request(file, index))["comparisons"]
        assert match["state"] == "reviewed"
        assert match["original"] == "Der *Hafen*.\nMit einer Kaimauer.\n\nDie Lampe."
        assert match["translation"] == "The harbour has a quay and a light."
        assert match["previous_translation"] == match["translation"]
        assert match["source_end"] == 2 and "target_end" not in match
    assert review(tmp_path, str(original), settings, request(original, 2)) == {"comparisons": []}

    old = request(original, 1)
    original.write_text(original.read_text().replace("Die Lampe.", "Die rote Lampe."))
    with pytest.raises(ResearchConflictError, match="Reader paragraph changed"):
        review(tmp_path, str(original), settings, old)
    changed, = review(tmp_path, str(translation), settings, request(translation, 0))["comparisons"]
    assert changed["state"] == "source_changed"
    assert changed["previous"].endswith("Die Lampe.")
    assert changed["original"].endswith("Die rote Lampe.")
