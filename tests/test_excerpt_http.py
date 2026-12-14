"""HTTP contract tests for POST /api/excerpt (context, formats, staleness)."""

from __future__ import annotations

import hashlib

import pytest

from lixity.pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config
from lixity.research import api
from lixity.server.pdf_context import manuscript_pdf_token
from tests.support import LoopbackServer, make_handler

MANUSCRIPT = (
    "## Chapter 1\n\n"
    "First paragraph with <em>literal tags</em> & ampersand.\n\n"
    "Second paragraph.\n"
)


@pytest.fixture
def excerpt_server(tmp_path):
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text(MANUSCRIPT, encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, title="Synthetic project")
    handler.refresh()
    server = LoopbackServer(handler).start()
    token = manuscript_pdf_token(
        handler.source_input, project_root=handler.workspace_root,
        language=handler.language, title=handler.title, thresholds=handler.thresholds,
    )
    try:
        yield server, tmp_path, manuscript, token
    finally:
        server.close()


def test_json_envelope(tmp_path, excerpt_server):
    server, _project, manuscript, token = excerpt_server
    response = server.request("/api/excerpt", payload={
        "project_token": token,
        "selection": {"kind": "paragraph", "paragraph": 1},
        "options": {"marks": ["markers"]},
    })
    assert response.status == 200
    data = response.json
    assert data["schema_version"] == "lixity-excerpt/1"
    config, _ = resolve_document_config(MANUSCRIPT, "en")
    assert data["text"] == document_paragraph_texts(MANUSCRIPT, config)[0].text
    assert data["source"]["path"] == "manuscript.md"
    assert data["source"]["sha256"] == hashlib.sha256(manuscript.read_bytes()).hexdigest()
    assert data["selection"]["resolved"][0]["index"] == 0


def test_rendered_formats_keep_the_contract_content(excerpt_server):
    server, _project, _manuscript, token = excerpt_server
    payload = {"project_token": token, "selection": {"kind": "paragraph", "paragraph": 1}}
    page = server.request("/api/excerpt", payload={**payload, "options": {"format": "html"}})
    assert page.status == 200
    assert page.headers["content-type"] == "text/html; charset=utf-8"
    assert page.headers["x-lixity-excerpt"] == "lixity-excerpt/1"
    assert "&lt;em&gt;" in page.body.decode("utf-8")
    assert 'data-paragraph-sha256="' in page.body.decode("utf-8")
    plain = server.request("/api/excerpt", payload={**payload, "options": {"format": "text"}})
    assert plain.headers["content-type"] == "text/plain; charset=utf-8"
    assert "First paragraph" in plain.body.decode("utf-8")


def test_stale_token_is_a_conflict(excerpt_server):
    server, _project, _manuscript, _token = excerpt_server
    response = server.request("/api/excerpt", payload={
        "project_token": "0" * 64,
        "selection": {"kind": "paragraph", "paragraph": 1},
    })
    assert response.status == 409
    assert response.json["code"] == "stale-context"


def test_missing_selection_is_rejected(excerpt_server):
    server, _project, _manuscript, token = excerpt_server
    response = server.request("/api/excerpt", payload={"project_token": token})
    assert response.status == 400


def test_expected_source_digest_detects_changed_bytes(excerpt_server):
    server, _project, _manuscript, token = excerpt_server
    stale = server.request("/api/excerpt", payload={
        "project_token": token, "expected_source_sha256": "0" * 64,
        "selection": {"kind": "paragraph", "paragraph": 1},
    })
    assert stale.status == 409
    assert stale.json["code"] == "stale-selection"


def test_user_selection_roundtrip_and_stale_quote(excerpt_server):
    server, _project, _manuscript, token = excerpt_server
    config, _ = resolve_document_config(MANUSCRIPT, "en")
    paragraph = document_paragraph_texts(MANUSCRIPT, config)[0]
    identity = paragraph_identity(paragraph)
    selection = {
        "kind": "user_selection", **identity,
        "start": 6, "end": 15, "quote": paragraph.text[6:15],
    }
    ok = server.request("/api/excerpt", payload={"project_token": token, "selection": selection})
    assert ok.status == 200
    assert ok.json["text"] == paragraph.text[6:15]
    stale = server.request("/api/excerpt", payload={
        "project_token": token, "selection": {**selection, "quote": "wrong"},
    })
    assert stale.status == 409
    assert stale.json["code"] == "selection_stale"


def test_research_marks_without_archive_are_reported_not_dropped(excerpt_server):
    server, _project, _manuscript, token = excerpt_server
    response = server.request("/api/excerpt", payload={
        "project_token": token,
        "selection": {"kind": "paragraph", "paragraph": 1},
        "options": {"marks": ["research"]},
    })
    assert response.status == 200
    assert response.json["availability"]["state"] == "unknown"
    assert response.json["availability"]["reasons"][0]["code"] == "research_not_initialized"


def test_repeated_analysis_marks_reuse_profiles(excerpt_server, monkeypatch):
    from lixity.server import routes_excerpt

    routes_excerpt._ANALYSIS_CACHE.clear()
    calls = []
    real = routes_excerpt.paragraph_profiles

    def counted(*args, **kwargs):
        calls.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(routes_excerpt, "paragraph_profiles", counted)
    server, _project, _manuscript, token = excerpt_server

    def request(**options):
        return server.request("/api/excerpt", payload={
            "project_token": token,
            "selection": {"kind": "paragraph", "paragraph": 1},
            "options": {"marks": ["analysis"], **options},
        })

    first = request()
    second = request(context=1)
    german = request(language="de")
    assert first.status == second.status == german.status == 200
    assert first.json["marks"] and second.json["marks"] and german.json["marks"]
    assert len(calls) == 2, "same source and language reuse; a language change reprofiles"


def test_research_marks_with_empty_archive_are_available(tmp_path):
    api.init(tmp_path, title="Synthetic project", language="en")
    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text(MANUSCRIPT, encoding="utf-8")
    handler = make_handler(tmp_path, source_input=manuscript, research_dir=tmp_path,
                           title="Synthetic project")
    handler.refresh()
    token = manuscript_pdf_token(
        handler.source_input, project_root=handler.workspace_root,
        language=handler.language, title=handler.title, thresholds=handler.thresholds,
    )
    with LoopbackServer(handler) as server:
        response = server.request("/api/excerpt", payload={
            "project_token": token,
            "selection": {"kind": "paragraph", "paragraph": 1},
            "options": {"marks": ["research"]},
        })
    assert response.status == 200
    assert response.json["availability"]["state"] == "available"
    assert response.json["marks"] == []
