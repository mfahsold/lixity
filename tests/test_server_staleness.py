"""The served dashboard rebuilds itself when the manuscript changed on disk."""

import gzip
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from threading import Event
from urllib.parse import urlencode

import pytest

from lixity.server import _state
from lixity.server.views import build_server_dashboard
from tests.locales import LOCALES
from tests.support import LoopbackServer, labels_for, make_handler, preserved_handler_state, send


class _FreshnessNotice(HTMLParser):
    """Read the visible notice, rather than translated strings in script data."""

    def __init__(self, body: bytes) -> None:
        super().__init__()
        self.attributes: dict[str, str | None] = {}
        self.text = ""
        self.retry_href: str | None = None
        self._depth = 0
        self.feed(body.decode("utf-8"))

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if values.get("id") == "dashboard-freshness":
            self.attributes = values
            self._depth = 1
        elif self._depth:
            self._depth += 1
            if tag == "a":
                self.retry_href = values.get("href")

    def handle_endtag(self, tag):
        if self._depth:
            self._depth -= 1

    def handle_data(self, data):
        if self._depth:
            self.text += data


def _assert_notice(response, outcome: str, language: str, label_key: str) -> None:
    assert response.status == 200
    notice = _FreshnessNotice(response.body)
    assert notice.attributes.get("data-dashboard-freshness") == outcome
    assert "hidden" not in notice.attributes
    assert notice.attributes.get("role") == "status"
    assert labels_for(language)[label_key] in notice.text
    assert notice.retry_href == "/"


def _render_project(handler) -> dict:
    html, info = build_server_dashboard(
        str(handler.source_input),
        language=handler.language,
        controls=True,
        exports_dir=handler.exports_dir,
    )
    handler.publish_dashboard(html, info)
    return info


@pytest.mark.parametrize("route", ["/api/editor-bootstrap.js", "/api/vendor/mermaid-tiny-12.4.1.min.js"])
def test_packaged_script_revalidates_each_representation(tmp_path: Path, route: str) -> None:
    with LoopbackServer(make_handler(tmp_path)) as server:
        identity = server.request(route, headers={"Accept-Encoding": "gzip;q=0, *;q=1"})
        compressed = server.request(route, headers={"Accept-Encoding": "br, gzip"})
        assert identity.status == compressed.status == 200
        assert compressed.headers["content-encoding"] == "gzip"
        assert compressed.headers["vary"] == "Accept-Encoding"
        assert len(compressed.body) < len(identity.body)
        assert gzip.decompress(compressed.body) == identity.body
        etag = compressed.headers["etag"]
        assert etag != identity.headers["etag"]
        cached = server.request(route, headers={"Accept-Encoding": "gzip", "If-None-Match": f'W/{etag}'})
        assert cached.status == 304 and cached.body == b""
        assert cached.headers["etag"] == etag
        assert "content-length" not in cached.headers
        assert server.request(route, headers={"If-None-Match": etag}).status == 200


def test_served_dashboard_rebuilds_after_manuscript_edit(tmp_path: Path) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text(
        "## Eins\n\nEr ging nach Hause. Sie blieb am Fenster stehen.\n", encoding="utf-8"
    )
    handler = make_handler(tmp_path, source_input=manuscript, language="de")
    info = _render_project(handler)
    assert info["chapters"] == 1

    with preserved_handler_state(), LoopbackServer(handler) as server:
        first = server.request("/")
        assert first.status == 200 and "Eins" in first.body.decode("utf-8")
        assert handler.dashboard_info["chapters"] == 1

        manuscript.write_text(
            "## Eins\n\nEr ging nach Hause. Sie blieb am Fenster stehen.\n\n"
            "## Zwei\n\nDer Regen fiel den ganzen Abend auf die leeren Straßen.\n",
            encoding="utf-8",
        )
        second = server.request("/")
        assert second.status == 200
        assert handler.dashboard_info["chapters"] == 2
        assert "Zwei" in second.body.decode("utf-8")


def test_unchanged_manuscript_serves_the_cache(tmp_path: Path, monkeypatch) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Eins\n\nEr ging nach Hause.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, language="de")
    _render_project(handler)

    def forbidden(*args, **kwargs):
        raise AssertionError("An unchanged manuscript must serve the cache")

    monkeypatch.setattr(_state, "build_server_dashboard", forbidden)
    with preserved_handler_state(), LoopbackServer(handler) as server:
        response = server.request("/")
        assert response.status == 200 and "Eins" in response.body.decode("utf-8")


def test_reader_evidence_is_scoped_to_the_rendered_view_and_chapter(tmp_path: Path) -> None:
    manuscript = tmp_path / "manuscript.md"
    sentence = "😀 A patient keeper watches the garden."
    second = "Another keeper waited by the river."
    manuscript.write_text(f"## First\n\n{sentence}\n\n## Second\n\n{second}\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, language="en")
    handler.refresh()

    with LoopbackServer(handler) as server:
        response = server.request("/")
        view = re.search(rb'data-paragraph-evidence-view="([a-f0-9]{64})"', response.body)
        paragraph_json = re.search(rb'id="paragraph-content">(.*?)</script>', response.body, re.S)
        assert view and paragraph_json
        entries = json.loads(paragraph_json[1])
        first, following = entries["p-0"], entries["p-1"]
        assert first[3] is None and following[3] is None
        assert first[4]["counts"]["asl"] == 1 and first[4]["batch"] != following[4]["batch"]

        path = "/api/paragraph-evidence?" + urlencode({"view": view[1].decode(), "batch": first[4]["batch"]})
        batch = server.request(path)
        assert batch.status == 200
        payload = json.loads(batch.body)
        assert payload["schema_version"] == "lixity-paragraph-evidence-batch/1"
        evidence = payload["paragraphs"]
        assert set(evidence) == {"p-0"}
        assert evidence["p-0"]["paragraph_sha256"] == hashlib.sha256(sentence.encode()).hexdigest()
        span = evidence["p-0"]["layers"]["asl"]["spans"][0]
        assert sentence[span["start"]:span["end"]] == sentence

        manuscript.write_text("## New\n\nThe text changed.\n", encoding="utf-8")
        assert server.request("/").status == 200
        assert server.request(path).status == 409


def test_reload_observes_externally_changed_audio_settings(tmp_path: Path, monkeypatch) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## First\n\nA small bird sings.\n", encoding="utf-8")
    settings = tmp_path / "lixity.toml"
    settings.write_text('language = "en"\n', encoding="utf-8")
    monkeypatch.setattr("lixity.speech_status.worker_health", lambda target, **kwargs: {
        "target": target, "state": "unavailable", "transport": "loopback", "model": None,
    })
    handler = make_handler(tmp_path, source_input=manuscript, language="en")
    handler.refresh()

    def token(body: bytes) -> str:
        match = re.search(rb'<form id="settings-form"[^>]*data-project-token="([0-9a-f]{64})"', body)
        assert match
        return match.group(1).decode("ascii")

    with LoopbackServer(handler) as server:
        old_token = token(server.request("/").body)
        settings.write_text('language = "en"\n[audio]\nschema_version = "lixity-audio-settings/1"\n'
                            'selected = "voice"\n[audio.profiles.voice]\nname = "Recorded voice"\n'
                            'engine = "qwen3-base"\nlanguage = "de"\nvoice = "reference"\n'
                            f'reference_id = "{"a" * 64}"\n', encoding="utf-8")
        new_token = token(server.request("/").body)
        assert new_token != old_token
        query = urlencode({"project_token": new_token,
                           "source_sha256": hashlib.sha256(manuscript.read_bytes()).hexdigest()})
        response = send(server.port, "/api/speech?" + query)
        assert response.status == 200
        assert json.loads(response.body)["settings"]["selected"] == "voice"


@pytest.mark.parametrize("filename", ["lixity.toml", "pyproject.toml"])
def test_reload_observes_removed_project_configuration(tmp_path: Path, filename: str) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## First\n\nA small bird sings.\n", encoding="utf-8")
    settings = tmp_path / filename
    settings.write_text(('[tool.lixity]\n' if filename == "pyproject.toml" else "")
                        + 'title = "Synthetic title"\n', encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, language="en")
    handler.refresh()
    old_token = handler.dashboard_info["project_settings_token"]

    with LoopbackServer(handler) as server:
        settings.unlink()
        assert server.request("/").status == 200
        assert handler.dashboard_info["project_settings_token"] != old_token
        assert not settings.exists()


def test_configuration_changed_during_refresh_does_not_publish_mixed_dashboard(
    tmp_path: Path, monkeypatch,
) -> None:
    from lixity.server import middleware

    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## First\n\nA small bird sings.\n", encoding="utf-8")
    settings = tmp_path / "lixity.toml"
    settings.write_text('title = "First"\n', encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, language="en")
    handler.refresh()
    old_html, old_info = handler.dashboard_html, handler.dashboard_info
    settings.write_text('title = "Second"\n', encoding="utf-8")
    real_read = middleware.read_explicit_project_config

    def read_during_change(*args, **kwargs):
        result = real_read(*args, **kwargs)
        settings.write_text('title = "Third"\n', encoding="utf-8")
        return result

    with LoopbackServer(handler) as server:
        with monkeypatch.context() as changing:
            changing.setattr(middleware, "read_explicit_project_config", read_during_change)
            response = server.request("/")
            _assert_notice(response, "refresh-failed", "en", "status_refresh_failed")
            assert handler.dashboard_html == old_html
            assert handler.dashboard_info == old_info
        response = server.request("/")
        assert response.status == 200
        assert settings.read_text(encoding="utf-8") == 'title = "Third"\n'
        assert handler.dashboard_info["project_settings_token"] != old_info["project_settings_token"]


@pytest.mark.parametrize("language", LOCALES)
def test_removed_manuscript_keeps_last_good_analysis_with_localized_notice(
    tmp_path: Path, language: str,
) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Original\n\nThe river carries the small boat.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, language=language)
    original_info = _render_project(handler)
    original_html = handler.dashboard_html
    manuscript.unlink()

    with LoopbackServer(handler) as server:
        response = server.request("/")
        _assert_notice(response, "missing", language, "status_source_missing")
        assert "The river carries the small boat." in response.body.decode("utf-8")
        assert handler.dashboard_html == original_html
        assert handler.dashboard_info == original_info


def test_unreadable_snapshot_keeps_cache_until_same_bytes_are_validated(
    tmp_path: Path, monkeypatch,
) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Original\n\nThe river carries the small boat.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, language="de")
    original_info = _render_project(handler)
    original_html = handler.dashboard_html

    def unreadable(*args, **kwargs):
        raise OSError("private /source/location and exception detail")

    def forbidden(*args, **kwargs):
        raise AssertionError("Identical restored bytes must not rebuild the analysis")

    with LoopbackServer(handler) as server:
        with monkeypatch.context() as failure:
            failure.setattr(_state, "read_workspace_source", unreadable)
            for _ in range(2):
                response = server.request("/")
                _assert_notice(response, "unreadable", "de", "status_source_unreadable")
                assert "private /source/location" not in response.body.decode("utf-8")
                assert handler.dashboard_html == original_html
                assert handler.dashboard_info == original_info
        monkeypatch.setattr(_state, "build_server_dashboard", forbidden)
        recovered = server.request("/")
        assert recovered.status == 200
        assert not _FreshnessNotice(recovered.body).attributes
        assert handler.dashboard_info == original_info


@pytest.mark.parametrize("restore_changed", [False, True])
def test_removed_manuscript_recovers_after_restoration(
    tmp_path: Path, restore_changed: bool,
) -> None:
    manuscript = tmp_path / "manuscript.md"
    original = "## Original\n\nThe river carries the small boat.\n"
    manuscript.write_text(original, encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    original_hash = _render_project(handler)["manuscript_source_sha256"]

    with LoopbackServer(handler) as server:
        manuscript.unlink()
        _assert_notice(server.request("/"), "missing", "en", "status_source_missing")
        restored = original + "\n## Restored\n\nThe boat reaches the shore.\n" if restore_changed else original
        manuscript.write_text(restored, encoding="utf-8")
        response = server.request("/index.html")
        assert response.status == 200
        assert not _FreshnessNotice(response.body).attributes
        assert handler.dashboard_info["chapters"] == (2 if restore_changed else 1)
        assert (handler.dashboard_info["manuscript_source_sha256"] != original_hash) == restore_changed


def test_initially_missing_source_recovers_without_claiming_saved_analysis(tmp_path: Path) -> None:
    manuscript = tmp_path / "manuscript.md"
    handler = make_handler(tmp_path, source_input=manuscript)
    _render_project(handler)
    assert handler.dashboard_info["is_missing"] is True
    assert not handler.dashboard_info["manuscript_source_sha256"]

    with LoopbackServer(handler) as server:
        missing = server.request("/")
        assert missing.status == 200
        assert not _FreshnessNotice(missing.body).attributes
        manuscript.write_text("## Restored\n\nThe boat reaches the shore.\n", encoding="utf-8")
        restored = server.request("/")
        assert restored.status == 200
        assert "The boat reaches the shore." in restored.body.decode("utf-8")
        assert handler.dashboard_info["manuscript_source_sha256"]


def test_failed_rebuild_keeps_original_identity_until_render_succeeds(
    tmp_path: Path, monkeypatch,
) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Original\n\nThe river carries the small boat.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    original_info = _render_project(handler)
    original_html = handler.dashboard_html
    manuscript.write_text("## Changed\n\nThe boat reaches the shore.\n", encoding="utf-8")

    def failed_render(*args, **kwargs):
        raise RuntimeError("private /render/location and exception detail")

    with LoopbackServer(handler) as server:
        with monkeypatch.context() as failure:
            failure.setattr(_state, "build_server_dashboard", failed_render)
            for _ in range(2):
                response = server.request("/")
                _assert_notice(response, "refresh-failed", "en", "status_refresh_failed")
                assert "The river carries the small boat." in response.body.decode("utf-8")
                assert "private /render/location" not in response.body.decode("utf-8")
                assert handler.dashboard_html == original_html
                assert handler.dashboard_info == original_info
            failed = server.request("/api/rebuild", payload={})
            assert failed.status == 500 and failed.json["ok"] is False
            assert "private /render/location" not in failed.json["message"]
            assert handler.dashboard_info == original_info
        recovered = server.request("/")
        assert recovered.status == 200
        assert not _FreshnessNotice(recovered.body).attributes
        assert "The boat reaches the shore." in recovered.body.decode("utf-8")
        assert handler.dashboard_info["manuscript_source_sha256"] != original_info["manuscript_source_sha256"]


def test_explicit_refresh_of_removed_source_preserves_last_good_cache(tmp_path: Path) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Original\n\nThe river carries the small boat.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    original_info = _render_project(handler)
    original_html = handler.dashboard_html
    manuscript.unlink()

    with LoopbackServer(handler) as server:
        response = server.request("/api/rebuild", payload={})
        assert response.status == 500 and response.json["ok"] is False
        assert str(tmp_path) not in response.json["message"]
        assert handler.dashboard_info == original_info
        assert handler.dashboard_html == original_html
        _assert_notice(server.request("/"), "missing", "en", "status_source_missing")


@pytest.mark.parametrize("recovery", ["changed", "same", "missing-then-same"])
def test_invalid_config_does_not_replace_last_good_analysis(
    tmp_path: Path, recovery: str,
) -> None:
    manuscript = tmp_path / "manuscript.md"
    original = "## Original\n\nThe river carries the small boat.\n"
    manuscript.write_text(original, encoding="utf-8")
    config = tmp_path / "lixity.toml"
    config.write_text('language = "en"\n', encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    original_info = _render_project(handler)
    original_html = handler.dashboard_html
    manuscript.write_text("## Changed\n\nThe boat reaches the shore.\n", encoding="utf-8")
    config.write_text('language = [private invalid data\n', encoding="utf-8")

    with LoopbackServer(handler) as server:
        response = server.request("/")
        _assert_notice(response, "refresh-failed", "en", "status_refresh_failed")
        assert "private invalid data" not in response.body.decode("utf-8")
        assert handler.dashboard_info == original_info
        assert handler.dashboard_html == original_html
        if recovery != "changed":
            if recovery == "missing-then-same":
                manuscript.unlink()
                _assert_notice(server.request("/"), "missing", "en", "status_source_missing")
            manuscript.write_text(original, encoding="utf-8")
            _assert_notice(server.request("/"), "refresh-failed", "en", "status_refresh_failed")
        config.write_text('language = "en"\n', encoding="utf-8")
        recovered = server.request("/")
        assert recovered.status == 200
        assert not _FreshnessNotice(recovered.body).attributes
        expected = "The boat reaches the shore." if recovery == "changed" else "The river carries the small boat."
        assert expected in recovered.body.decode("utf-8")


def test_failed_old_source_check_cannot_mark_new_project_stale(tmp_path: Path, monkeypatch) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    manuscript = first / "manuscript.md"
    manuscript.write_text("## Original\n\nThe river carries the small boat.\n", encoding="utf-8")
    (second / "manuscript.md").write_text("## Second\n\nA lantern lights the room.\n", encoding="utf-8")
    handler = make_handler(first, source_input=manuscript)
    _render_project(handler)
    read_started, allow_read = Event(), Event()
    read_snapshot = _state.read_workspace_source

    def delayed_snapshot(path, *args, **kwargs):
        if path == str(manuscript):
            read_started.set()
            assert allow_read.wait(5)
            raise OSError("old project snapshot unavailable")
        return read_snapshot(path, *args, **kwargs)

    monkeypatch.setattr(_state, "read_workspace_source", delayed_snapshot)
    with LoopbackServer(handler) as server, ThreadPoolExecutor(max_workers=2) as pool:
        reading = pool.submit(server.request, "/")
        assert read_started.wait(5)
        switching = pool.submit(server.request, "/api/project-open", payload={"path": str(second)})
        allow_read.set()
        old_response = reading.result(timeout=10)
        opened = switching.result(timeout=10)
        assert opened.status == 200 and opened.json["ok"] is True
        current = server.request("/")
        assert current.status == 200
        assert "A lantern lights the room." in current.body.decode("utf-8")
        assert not _FreshnessNotice(current.body).attributes
        _assert_notice(old_response, "unreadable", "en", "status_source_unreadable")
        assert "A lantern lights the room." not in old_response.body.decode("utf-8")


def test_page_refresh_releases_workspace_and_coalesces_duplicate_reads(tmp_path: Path, monkeypatch) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Original\n\nThe boat reaches the shore.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    handler.refresh()
    old_info = handler.dashboard_info
    old_view = old_info["paragraph_evidence_view"]
    old_batch = next(iter(old_info["paragraph_evidence_batches"]))
    manuscript.write_text("## Edited\n\nThe boat reaches the other shore.\n", encoding="utf-8")
    started, release = Event(), Event()
    build = _state.build_server_dashboard
    calls = []

    def delayed_build(*args, **kwargs):
        calls.append(kwargs["source_snapshot"][1])
        started.set()
        assert release.wait(5)
        return build(*args, **kwargs)

    monkeypatch.setattr(_state, "build_server_dashboard", delayed_build)
    query = urlencode({"view": old_view, "batch": old_batch})
    with LoopbackServer(handler) as server, ThreadPoolExecutor(max_workers=3) as pool:
        first = pool.submit(server.request, "/")
        try:
            assert started.wait(5)
            second = pool.submit(server.request, "/")
            evidence = pool.submit(server.request, "/api/paragraph-evidence?" + query)
            assert evidence.result(timeout=2).status == 200
            assert handler.dashboard_info is old_info
        finally:
            release.set()
        for request in (first, second):
            result = request.result(timeout=5)
            assert result.status == 200
            assert b"The boat reaches the other shore." in result.body
        assert calls == [hashlib.sha256(manuscript.read_bytes()).hexdigest()]
        assert server.request("/api/paragraph-evidence?" + query).status == 409


def test_superseded_build_skips_supplementary_reports(tmp_path: Path, monkeypatch) -> None:
    from lixity.server import views

    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Original\n\nThe boat reaches the shore.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    handler.refresh()
    old_info = handler.dashboard_info
    manuscript.write_text("## Edited\n\nThe boat reaches the other shore.\n", encoding="utf-8")
    analyze = views.analyze_document

    def supersede(*args, **kwargs):
        analysis = analyze(*args, **kwargs)
        with handler._workspace_lock:
            handler.publish_dashboard(handler.dashboard_html, old_info)
        return analysis

    def unexpected_reports(*args, **kwargs):
        pytest.fail("A superseded build reached supplementary reporting")

    monkeypatch.setattr(views, "analyze_document", supersede)
    monkeypatch.setattr(views, "supplementary_reports", unexpected_reports)
    result = handler.dashboard_for_read()
    assert result.info is old_info
    assert result.outcome is _state.RefreshOutcome.REBUILT


def test_source_changed_during_unlocked_render_keeps_last_good(tmp_path: Path, monkeypatch) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Original\n\nThe first text.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    handler.refresh()
    first_info = handler.dashboard_info
    manuscript.write_text("## Candidate\n\nThe second text.\n", encoding="utf-8")
    build = _state.build_server_dashboard

    def change_after_build(*args, **kwargs):
        result = build(*args, **kwargs)
        manuscript.write_text("## Current\n\nThe third text.\n", encoding="utf-8")
        return result

    with LoopbackServer(handler) as server:
        with monkeypatch.context() as changing:
            changing.setattr(_state, "build_server_dashboard", change_after_build)
            result = server.request("/")
        _assert_notice(result, "refresh-failed", "en", "status_refresh_failed")
        assert handler.dashboard_info is first_info
        assert b"The second text." not in result.body
        recovered = server.request("/")
        assert b"The third text." in recovered.body
        assert not _FreshnessNotice(recovered.body).attributes


def test_marker_refresh_does_not_hold_editor_lock(tmp_path: Path, monkeypatch) -> None:
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text("## Original\n\nThe boat reaches the shore.\n", encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    handler.refresh()
    started, release = Event(), Event()
    build = _state.build_server_dashboard

    def delayed_build(*args, **kwargs):
        started.set()
        assert release.wait(5)
        return build(*args, **kwargs)

    monkeypatch.setattr(_state, "build_server_dashboard", delayed_build)
    with LoopbackServer(handler) as server, ThreadPoolExecutor(max_workers=2) as pool:
        marker = pool.submit(
            server.request, "/api/marker-add", payload={"line": 3, "kind": "pruefen", "note": "Review"},
        )
        try:
            assert started.wait(5)
            editor = pool.submit(server.request, "/api/manuscript-edit").result(timeout=2)
            assert editor.status == 200
            assert editor.json["revision"] == hashlib.sha256(manuscript.read_bytes()).hexdigest()
        finally:
            release.set()
        result = marker.result(timeout=5)
        assert result.status == 200 and result.json["reload"] is True
        assert handler.dashboard_info["markers"] == 1


def test_deferred_evidence_matches_full_projection_without_reading_source(tmp_path: Path) -> None:
    from lixity.pipeline import analyze_document, resolve_document_config, supplementary_reports
    from lixity.style_fingerprint import FingerprintThresholds

    text = (
        "## First\n\nThe cafe\u0301 was opened. It was very quiet, and it was in the garden.\n\n"
        "“Stay here,” she said. The garden was quiet.\n\n"
        "## Second\n\nA [small boat](https://example.invalid) waited by the shore.\n"
    )
    source = tmp_path / "manuscript.md"
    source.write_text(text, encoding="utf-8")
    config, _ = resolve_document_config(text)
    thresholds = FingerprintThresholds()
    full = analyze_document(text, config, thresholds, include_evidence=True)
    deferred = analyze_document(text, config, thresholds, _defer_reader_evidence=True)
    assert deferred.evidence is None
    assert supplementary_reports(text, config, deferred) == supplementary_reports(text, config, full)
    html, info = build_server_dashboard(str(source), project_root=tmp_path)
    assert isinstance(html, str)
    dialogue_panel = html.split('<section class="panel" id="dialogue">', 1)[1]
    assert "Words in quotes and marked speech" in dialogue_panel.split("</section>", 1)[0]
    batches = info["paragraph_evidence_batches"]
    assert not batches._cache
    source.unlink()
    assert full.evidence is not None
    found = {}
    for batch_id in batches:
        body = batches.get(batch_id)
        assert body is not None
        found.update(json.loads(body)["paragraphs"])
        assert batches.get(batch_id) is body
    assert found == json.loads(json.dumps({f"p-{i}": item for i, item in full.evidence.items()}))


def test_guarded_paragraph_evidence_rejects_an_edit_after_render(tmp_path: Path) -> None:
    manuscript = tmp_path / "draft.md"
    original = "## Chapter\n\nThe boat reaches the shore.\n"
    manuscript.write_text(original, encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript)
    handler.refresh()
    info = handler.dashboard_info
    batch = next(iter(info["paragraph_evidence_batches"]))
    path = f'/api/paragraph-evidence?view={info["paragraph_evidence_view"]}&batch={batch}'
    guarded = f'{path}&source_sha256={info["manuscript_source_sha256"]}'
    with LoopbackServer(handler) as server:
        published = server.request(path)
        assert published.status == 200 and server.request(guarded).body == published.body
        manuscript.write_text(original + "\nSomeone closed the gate.\n", encoding="utf-8")
        assert server.request(guarded).status == 409
        assert server.request(path).body == published.body


@pytest.mark.parametrize(("disabled", "present", "past"), [
    ("praesens_regex", 0, 1),
    ("praeteritum_regex", 1, 0),
])
def test_tense_dashboard_agrees_with_evidence_for_empty_project_pattern(tmp_path, disabled, present, past):
    source = tmp_path / "draft.md"
    source.write_text("## A\n\nShe is here. He was here.", encoding="utf-8")
    (tmp_path / "lixity.toml").write_text(f'{disabled} = ""\n', encoding="utf-8")
    html, info = build_server_dashboard(str(source), language="en", project_root=tmp_path)
    evidence = json.loads(info["paragraph_evidence_batches"].get("0"))["paragraphs"]["p-0"]
    context = evidence["tense"]["context"]
    assert context["basis"] == "custom"
    assert (context["present"]["outside"], context["past"]["outside"]) == (present, past)
    assert 'id="triage-method">Custom patterns' in html


def test_deferred_evidence_identity_binds_schema_and_measured_model(tmp_path, monkeypatch):
    from lixity import grammatical_tense
    from lixity.server import views

    source = tmp_path / "draft.md"
    source.write_text("## A\n\nEr war hier.")
    identity = {"model": "de_test", "version": "1", "policy": "test", "language": "de"}
    monkeypatch.setattr(grammatical_tense, "model_identity", lambda _: identity.copy())
    monkeypatch.setattr(grammatical_tense, "analyze_verbs", lambda *_: (
        grammatical_tense.VerbGroup(((3, 6),), "preterite", "indicative", "active"),
    ))

    def render():
        _, info = build_server_dashboard(str(source), language="de", project_root=tmp_path,
                                         identity_settings_override={"tense_model": "de_test"})
        return info["paragraph_evidence_view"], info["paragraph_evidence_batches"]

    original, batches = render()
    assert render()[0] == original
    identity["version"] = "2"
    changed = render()[0]
    assert changed != original
    monkeypatch.setattr(views, "TENSE_CONTEXT_SCHEMA", "test-other-context")
    assert render()[0] not in {original, changed}
    monkeypatch.setattr(grammatical_tense, "model_identity", lambda _: pytest.fail("Model queried again"))
    row = json.loads(batches.get("0"))["paragraphs"]["p-0"]["tense"]
    assert row["grammar"]["version"] == "1"
    assert row["context"]["past"]["outside"] == 1
