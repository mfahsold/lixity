"""Use two disposable HTTP listeners to exercise the local collaboration bridge."""

from __future__ import annotations

import json
import socket
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import Event

import pytest

from lixity import collaboration_live
from lixity.server.pdf_context import manuscript_pdf_token
from tests.support import LoopbackServer, make_handler

ROUTE = "/api/collaboration-live"
ROOM = "c" * 64
OWNER = {"id": "owner", "role": "owner", "grant": "a" * 64}


@pytest.fixture
def live(tmp_path: Path):
    source = tmp_path / "draft.md"
    source.write_text("## One\n\nPrivate lamp.\n\n## Two\n\nA red lamp.\n")
    config = tmp_path / "lixity.toml"
    handler = make_handler(tmp_path, source_input=source, debug=True)
    calls = []
    responses = []

    def respond(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        calls.append((self.path, self.headers["Authorization"], json.loads(body)))
        status, content = responses.pop(0)
        if callable(content):
            content = content()
        encoded = content if isinstance(content, bytes) else json.dumps(content).encode()
        self._send(status, encoded, "application/json",
                   headers={"Location": service.base + "/unexpected"})

    remote = make_handler(tmp_path, do_POST=respond)
    with LoopbackServer(remote) as service, LoopbackServer(handler) as app:
        config.write_text(f'[collaboration]\nenabled = true\nreview_url = "{service.base}"\n')

        def action(name, **options):
            context = manuscript_pdf_token(
                handler.source_input, project_root=handler.workspace_root, language=handler.language,
                title=handler.title, thresholds=handler.thresholds,
            )
            return {"action": name, "project_token": context, "origin": service.base + "/",
                    "token": "b" * 64, **options}

        yield app, action, calls, responses


def test_publish_uses_explicit_selection_and_omits_local_metadata(live, tmp_path):
    app, action, calls, responses = live
    source = tmp_path / "draft.md"
    payload = action("publish", room=ROOM, chapter_numbers=[2],
                     expected_source_sha256=sha256(source.read_bytes()).hexdigest())
    status = {"room": ROOM, "role": "owner", "members": [OWNER],
              "chapters": [{"number": 2, "title": "Two"}]}
    responses.append((200, status))
    assert app.request(ROUTE, payload=payload).json == {"ok": True, "schema_version": "lixity-live/1", "live": status}
    assert calls == [("/api/live/v1", "Bearer " + payload["token"], {
        "action": "publish", "room": ROOM,
        "chapters": [{"number": 2, "title": "Two", "text": "A red lamp."}],
    })]
    source.write_text("## One\n\nNew private text.\n")
    assert app.request(ROUTE, payload=payload).status == 409
    assert len(calls) == 1


def test_invalid_or_unapproved_action_never_reaches_service(live, tmp_path):
    app, action, calls, _responses = live
    status = action("status")
    assert app.request(ROUTE, payload=status, headers={"Origin": "https://foreign.test"}).status == 403
    assert app.request(ROUTE, payload=action("status", origin="https://other.test")).status == 403
    assert app.request(ROUTE, payload=action("status", origin=status["origin"] + "?x")).status == 400
    assert app.request(ROUTE, payload=action("invite", room=ROOM, role="owner", id="x")).status == 400
    assert app.request(ROUTE, payload=action("write", room=ROOM, number=True, text="x", revision=2)).status == 400
    assert app.request(ROUTE, payload=action("status", text="secret")).status == 400
    truncated = status["token"][:-1]
    invalid = app.request(ROUTE, payload=action("status", token=truncated))
    assert invalid.status == 400 and truncated.encode() not in invalid.body
    (tmp_path / "lixity.toml").write_text("[collaboration]\nenabled = false\n")
    assert app.request(ROUTE, payload=status).status == 409
    assert app.request(ROUTE, payload=action("status")).status == 403
    assert calls == []


def test_no_redirect_retry_or_unverified_write_receipt(live, monkeypatch):
    app, action, calls, responses = live
    payload = action("write", room=ROOM, number=2, revision=2, text="New text")
    for status in (302, 401, 403, 409, 413, 503):
        responses.append((status, {"error": "private text"}))
        result = app.request(ROUTE, payload=payload)
        assert result.status == (502 if status == 302 else status)
        assert b"private text" not in result.body
        if status == 409:
            assert result.json["code"] == "live-conflict"
    assert len(calls) == 6
    receipt = {"number": 2, "revision": 3, "text": "New text"}
    for change in ({"number": 3}, {"revision": 4}, {"text": "Other text"}, {"rogue": 1}):
        responses.append((200, {**receipt, **change}))
        assert app.request(ROUTE, payload=payload).status == 502
    responses.append((200, receipt))
    assert app.request(ROUTE, payload=payload).json["live"] == receipt
    monkeypatch.setattr(collaboration_live, "MAX_RESPONSE", 8)
    responses.append((200, receipt))
    assert app.request(ROUTE, payload=payload).status == 502


def test_read_only_supplies_unchanged_marker_for_same_revision(live):
    app, action, _calls, responses = live
    marker = {"number": 2, "revision": 2}
    responses.extend([(200, marker), (200, marker)])
    assert app.request(ROUTE, payload=action("read", room=ROOM, **marker)).json["live"] == marker
    assert app.request(ROUTE, payload=action("read", room=ROOM, number=2, revision=1)).status == 502
    original = {**marker, "text": "New text", "original": "Initial text"}
    responses.append((200, original))
    request = action("read", room=ROOM, original=True, **marker)
    assert app.request(ROUTE, payload=request).json["live"] == original


def test_invalid_text_and_size_stop_before_network(live, monkeypatch):
    app, action, calls, _responses = live
    for text in ("\r\n", "a\x00b", "\ud800"):
        write = action("write", room=ROOM, revision=1, number=1, text=text)
        invite = action("invite", room=ROOM, role="editor", id=text)
        for request in (write, invite):
            result = app.request(ROUTE, body=json.dumps(request), headers={"Content-Type": "application/json"})
            assert result.status == 400
    monkeypatch.setattr(collaboration_live, "MAX_REQUEST", 180)
    large = action("write", room=ROOM, revision=1, number=1, text="😀" * 50)
    assert app.request(ROUTE, payload=large).status == 413
    assert not calls


def test_ignore_rollback_and_malformed_text(live):
    app, action, _calls, responses = live
    request = action("read", room=ROOM, number=1, revision=3)
    for body in (
        {"number": 1, "revision": 2, "text": "old"},
        {"number": 1, "revision": 3, "text": "changed"},
        {"number": 1, "revision": 4, "text": "a\x00b"},
        b'{"number":1,"revision":4,"text":"\xff"}',
    ):
        responses.append((200, body))
        assert app.request(ROUTE, payload=request).status == 502


def test_invitation_must_not_return_author_token(live):
    app, action, _calls, responses = live
    invite = action("invite", room=ROOM, id="Guest", role="reader")
    receipt = {"id": "Guest", "role": "reader", "token": invite["token"], "grant": "d" * 64}
    responses.append((200, receipt))
    result = app.request(ROUTE, payload=invite)
    assert result.status == 502 and invite["token"].encode() not in result.body
    receipt["token"] = "e" * 64
    responses.append((200, {key: value for key, value in receipt.items() if key != "grant"}))
    assert app.request(ROUTE, payload=invite).status == 502
    responses.append((200, receipt))
    assert app.request(ROUTE, payload=invite).json["live"] == receipt


def test_revoke_is_bound_to_the_invitation_shown_by_the_owner(live):
    app, action, calls, responses = live
    guest = {"id": "Léa", "grant": "d" * 64}
    room = {"room": ROOM, "role": "owner", "chapters": []}
    for fields in ({"id": guest["id"]}, {**guest, "grant": "A" * 64}, {**guest, "grant": "a" * 63}):
        assert app.request(ROUTE, payload=action("revoke", room=ROOM, **fields)).status == 400
    assert calls == []
    for fields in ({"id": guest["id"]}, {**guest, "grant": OWNER["grant"]}):
        responses.append((200, {**room, "members": [OWNER, {**fields, "role": "editor"}]}))
        assert app.request(ROUTE, payload=action("status")).status == 502
    roster = {**room, "members": [OWNER, {**guest, "role": "editor"}]}
    responses.append((200, roster))
    assert app.request(ROUTE, payload=action("status")).json["live"] == roster
    request = action("revoke", room=ROOM, **guest)
    responses.append((409, {"error": "Participant grant changed"}))
    assert app.request(ROUTE, payload=request).status == 409
    for stale in ({"id": guest["id"]}, {**guest, "grant": "e" * 64}, {**guest, "id": "Other"}):
        responses.append((200, stale))
        assert app.request(ROUTE, payload=request).status == 502
    responses.append((200, guest))
    assert app.request(ROUTE, payload=request).json["live"] == guest
    assert calls[-1][2] == {"action": "revoke", "room": ROOM, **guest}


def test_diagnostics_omit_credentials_and_private_text(live):
    from io import StringIO

    from lixity import log

    app, action, _calls, responses = live
    request = action("write", room=ROOM, number=1, revision=2, text="PRIVATE_SYNTHETIC_PROSE")
    responses.append((500, {"error": request["token"]}))
    output = StringIO()
    log.configure(level="DEBUG", stream=output, force=True)
    try:
        rejected = app.request(ROUTE, payload=request)
        assert rejected.status == 500
        assert app.request(ROUTE, payload={**request, "number": -1}).status == 400
    finally:
        log.configure(level="INFO", force=True)
    lines = output.getvalue()
    assert ROUTE in lines
    for key in ("project_token", "room", "token", "origin", "text"):
        assert request[key] not in lines and request[key].encode() not in rejected.body


def test_pending_reply_cannot_block_workspace_or_leak_into_new_context(live, tmp_path):
    app, action, _calls, responses = live
    arrived = Event()
    release = Event()

    def delayed_chapter():
        arrived.set()
        assert release.wait(5)
        return {"number": 1, "revision": 1, "text": "Other workspace"}

    responses.append((200, delayed_chapter))
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(app.request, ROUTE, payload=action("read", room=ROOM, number=1))
        try:
            assert arrived.wait(3)
            (tmp_path / "lixity.toml").write_text("[collaboration]\nenabled = false\n")
            assert app.request(ROUTE, payload=action("status"), timeout=2).status == 403
        finally:
            release.set()
        result = pending.result()
    assert result.status == 409 and b"Other workspace" not in result.body


def test_nonpublic_dns_resolution_rejected_before_connection(monkeypatch):
    def addresses(*args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (ip, 443))
                for ip in ("8.8.8.8", "192.168.1.1")]

    monkeypatch.setattr(socket, "getaddrinfo", addresses)
    monkeypatch.setattr(socket, "socket", lambda *args: pytest.fail("Unexpected connection"))
    with pytest.raises(ValueError, match="public address"):
        collaboration_live._connection("https://test.example/").connect()


def test_https_pins_resolved_ip_and_verifies_original_hostname(monkeypatch):
    from unittest.mock import Mock, patch

    address = ("8.8.8.8", 443)
    resolved = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", address)]
    context = Mock()
    monkeypatch.setattr(collaboration_live, "_tls_context", lambda: context)
    with patch.object(socket, "getaddrinfo", return_value=resolved) as lookup, patch.object(socket, "socket") as stream:
        connection = collaboration_live._connection("https://review.example/")
        connection.connect()
        lookup.assert_called_once_with("review.example", 443, type=socket.SOCK_STREAM)
        tcp = stream.return_value.__enter__.return_value
        tcp.connect.assert_called_once_with(address)
        context.wrap_socket.assert_called_once_with(tcp, server_hostname="review.example")
        connection.close()
