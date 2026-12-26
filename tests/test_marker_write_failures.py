"""Marker write failures return JSON and preserve synthetic manuscript bytes."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from lixity.server.routes_markers import MarkerRoutesMixin
from tests.support import LoopbackServer, make_handler


class RecordingMarkerHandler(MarkerRoutesMixin):
    def __init__(self, source):
        self.source_input = str(source)
        self.responses = []
        self.refreshed = False

    def _json(self, payload, code=200):
        self.responses.append((code, payload))

    def refresh(self):
        self.refreshed = True


@pytest.mark.parametrize("action,payload", [
    ("marker-add", {"line": 2, "kind": "todo", "note": "Synthetic note"}),
    ("marker-resolve", {"id": "example1"}),
])
def test_marker_write_failure_returns_500_and_preserves_source(tmp_path, action, payload):
    source = tmp_path / "manuscript.md"
    original = (
        b'<!-- LIXITY-MARKER id="example1" kind="todo" note="Synthetic note" -->\n'
        b"Synthetic paragraph.\n"
    )
    source.write_bytes(original)
    handler = RecordingMarkerHandler(source)
    with patch("lixity.io.os.replace", side_effect=OSError("replacement unavailable")):
        handler._handle_marker(action, payload)
    assert len(handler.responses) == 1
    code, body = handler.responses[0]
    assert code == 500
    assert body["ok"] is False
    assert "write manuscript" in body["message"].lower()
    assert not handler.refreshed
    assert source.read_bytes() == original
    assert sorted(path.name for path in tmp_path.iterdir() if path.suffix != ".lock") == ["manuscript.md"]


def test_marker_decode_failure_returns_500_without_changing_source(tmp_path):
    source = tmp_path / "manuscript.md"
    original = b"Synthetic invalid UTF-8: \xff\n"
    source.write_bytes(original)
    handler = RecordingMarkerHandler(source)
    handler._handle_marker("marker-add", {"line": 1, "kind": "todo"})
    code, body = handler.responses[0]
    assert code == 500
    assert body["ok"] is False
    assert "utf-8" in body["message"]
    assert not handler.refreshed
    assert source.read_bytes() == original


@pytest.mark.parametrize("action,payload", [
    ("marker-add", {"line": 2, "kind": "todo", "note": "Synthetic note"}),
    ("marker-resolve", {"id": "example1"}),
])
def test_marker_http_replacement_failure_returns_json_500(tmp_path, action, payload):
    source = tmp_path / "manuscript.md"
    original = (
        b'<!-- LIXITY-MARKER id="example1" kind="todo" note="Synthetic note" -->\n'
        b"Synthetic paragraph.\n"
    )
    source.write_bytes(original)

    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        with patch("lixity.io.os.replace", side_effect=OSError("replacement unavailable")):
            response = server.request(f"/api/{action}", payload=payload)
        assert response.status == 500
        assert response.headers["content-type"] == "application/json; charset=utf-8"
        body = response.json
        assert body["ok"] is False
        assert "write manuscript" in body["message"].lower()
        assert source.read_bytes() == original
        assert sorted(path.name for path in tmp_path.iterdir() if path.suffix != ".lock") == ["manuscript.md"]


def test_marker_http_round_trip_keeps_quoted_note_and_source_bytes(tmp_path):
    from lixity.markers import list_markers

    source = tmp_path / "manuscript.md"
    original = b"\xef\xbb\xbf## Synthetic\r\n\r\nSynthetic paragraph."
    source.write_bytes(original)
    note = 'Check "this" & keep &quot;'

    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        added = server.request("/api/marker-add", payload={"line": 3, "kind": "todo", "note": note})
        assert added.status == 200
        marked = source.read_bytes()
        assert marked.startswith(b"\xef\xbb\xbf## Synthetic\r\n\r\n")
        assert marked.endswith(b" -->\r\nSynthetic paragraph.")
        marker, = list_markers(marked.decode("utf-8-sig"))
        assert marker.note == note
        resolved = server.request("/api/marker-resolve", payload={"id": marker.id})
        assert resolved.status == 200
        completed = source.read_bytes()
        assert b'state="done"' in completed
        assert completed.count(b"\n") == marked.count(b"\n")
        removed = server.request("/api/marker-remove", payload={"id": marker.id})
        assert removed.status == 200
        assert source.read_bytes() == original


def test_marker_http_reopen_and_remove_done(tmp_path):
    from lixity.markers import list_markers

    source = tmp_path / "manuscript.md"
    original = b"## Synthetic\n\nSynthetic paragraph.\n"
    source.write_bytes(original)
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        assert server.request("/api/marker-add", payload={"line": 3, "kind": "todo", "note": "One"}).status == 200
        marker, = list_markers(source.read_text(encoding="utf-8"))
        assert server.request("/api/marker-resolve", payload={"id": marker.id}).status == 200
        assert list_markers(source.read_text(encoding="utf-8"))[0].state == "done"
        assert server.request("/api/marker-reopen", payload={"id": marker.id}).status == 200
        assert list_markers(source.read_text(encoding="utf-8"))[0].state == "open"
        assert server.request("/api/marker-resolve", payload={"id": marker.id}).status == 200
        assert server.request("/api/marker-remove-done", payload={}).status == 200
        assert source.read_bytes() == original


@pytest.mark.parametrize("payload", [
    {"line": 1, "kind": "unknown"},
    {"line": [1], "kind": "todo"},
])
def test_marker_http_invalid_input_preserves_source(tmp_path, payload):
    source = tmp_path / "manuscript.md"
    original = b"Synthetic paragraph.\n"
    source.write_bytes(original)
    with LoopbackServer(make_handler(tmp_path, source_input=source)) as server:
        response = server.request("/api/marker-add", payload=payload)
        assert response.status == 400
        assert response.json["ok"] is False
        assert source.read_bytes() == original
