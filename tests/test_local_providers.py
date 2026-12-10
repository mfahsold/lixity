"""Optional place/text providers must preserve the workspace and artifact boundaries."""

import hashlib
import json
import time
from urllib.parse import urlencode

from lixity.local_providers import LocalProvider
from lixity.research import api
from lixity.server.pdf_context import project_settings_token, research_context_token
from tests.support import LoopbackServer, make_handler, send


def test_place_search_is_token_bound_and_leaves_the_archive_unchanged(tmp_path, monkeypatch):
    root = tmp_path / "example"
    api.init(root, title="Example")
    manuscript = root / "draft.md"
    manuscript.write_text("# Example\n\nLina opens the gate.\n", encoding="utf-8")
    handler = make_handler(root, source_input=manuscript, research_dir=root, language="en")
    handler.refresh()
    results = [{"feature": {"type": "Feature", "geometry": {"type": "Point", "coordinates": [10, 53]},
                            "properties": {"label": "Example harbour"}}, "context": ["harbour"]}]
    calls = []

    def search(provider, query, language):
        calls.append((provider, query, language))
        return results

    provider = LocalProvider(18789, "2026-12-10")
    monkeypatch.setattr("lixity.local_providers.local_provider", lambda _name: provider)
    monkeypatch.setattr("lixity.local_providers.search_places", search)
    snapshot = api.audit(root)
    with LoopbackServer(handler) as server:
        endpoint = "/api/research-place-search"
        assert send(server.port, endpoint, payload={"query": "Example harbour"}).status == 400
        assert send(server.port, endpoint, payload={"query": "Example harbour", "research_token": "0" * 64}).status == 409
        response = send(server.port, endpoint, payload={
            "query": "Example harbour", "research_token": research_context_token(root),
        })
    assert response.status == 200 and json.loads(response.body)["results"] == results
    assert calls == [(provider, "Example harbour", "en")]
    assert api.audit(root) == snapshot


def test_quick_preview_uses_selected_manuscript_and_is_preview_only(tmp_path, monkeypatch):
    from lixity.speech import generate_silence_wav

    manuscript = tmp_path / "draft.md"
    manuscript.write_text("# Beispiel\n\n## Erstes Kapitel\n\nLina öffnet die Tür.\n", encoding="utf-8")
    settings = tmp_path / "lixity.toml"
    settings.write_text('language = "de"\n', encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, language="de")
    handler.refresh()
    monkeypatch.setattr("lixity.local_providers.local_provider", lambda _name: LocalProvider(18790))
    calls = []

    def render(source, output, **kwargs):
        calls.append((source.read_text(encoding="utf-8"), kwargs["plan"][0].profile.voice))
        output.write_bytes(generate_silence_wav(0.01))
        return output

    monkeypatch.setattr("lixity.speech_jobs.render_speech_audio", render)
    context = {
        "project_token": project_settings_token(tmp_path, manuscript),
        "source_sha256": hashlib.sha256(manuscript.read_bytes()).hexdigest(),
    }
    request = {**context, "mode": "preview", "chapter": 1, "quick_voice": "DE-M"}
    with LoopbackServer(handler) as server:
        path = "/api/speech-render"
        assert send(server.port, path, payload={**request, "mode": "chapter"}).status == 400
        assert send(server.port, path, payload={**request, "profile_id": "narrator"}).status == 400
        assert json.loads(send(server.port, "/api/speech?" + urlencode(context)).body)["quick_preview"]
        response = send(server.port, path, payload=request)
        assert response.status == 202, response.body
        identifier = json.loads(response.body)["job"]["id"]
        query = urlencode({**context, "id": identifier})
        for _ in range(100):
            job = json.loads(send(server.port, "/api/speech-job?" + query).body)["job"]
            if job["state"] == "ready":
                break
            time.sleep(0.01)
        assert send(server.port, "/api/speech-audio?" + query).body.startswith(b"RIFF")
    assert calls == [("Lina öffnet die Tür.", "DE-M")]
    assert not (tmp_path / ".lixity/audio/exports").exists()
    assert settings.read_text(encoding="utf-8") == 'language = "de"\n'
