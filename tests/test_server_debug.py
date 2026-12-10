"""Debug diagnostics share timestamps without changing response behavior."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from unittest.mock import patch

from lixity import log
from tests.support import LoopbackServer, make_handler


class TestServerDebug(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        log.configure(level="DEBUG", force=True)
        self.addCleanup(log.configure, level="INFO", force=True)
        self.handler = make_handler(
            self.temp_dir.name,
            debug=True,
            dashboard_html="<!DOCTYPE html><title>Synthetic debug fixture</title>",
        )
        self.loop = LoopbackServer(self.handler).start()
        self.addCleanup(self.loop.close)

    def request(self, method, path, body=None):
        response = self.loop.request(
            path,
            method=method,
            body=body,
            headers={"Content-Type": "application/json"},
        )
        return response.status

    def test_request_and_error_detail_have_valid_utc_timestamps(self):
        requests_logged = Event()

        class RequestLog(io.StringIO):
            def write(self, text: str) -> int:
                written = super().write(text)
                if self.getvalue().count("event=http_request") == 2:
                    requests_logged.set()
                return written

        output = RequestLog()
        with redirect_stderr(output):
            self.assertEqual(self.request("GET", "/"), 200)
            self.assertEqual(self.request("POST", "/api/marker-add", "invalid JSON"), 400)
            # The worker may finish logging after the client reads the response.
            self.assertTrue(requests_logged.wait(timeout=5))
        lines = output.getvalue().splitlines()
        self.assertEqual(sum("event=http_request" in line for line in lines), 2)
        self.assertTrue(any("HTTP 400" in line for line in lines))
        self.assertTrue(any("GET /" in line and "200" in line for line in lines))
        for line in lines:
            self.assertRegex(line, r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC DEBUG lixity\.server ")
            datetime.strptime(line[:23], "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc)

    def test_debug_output_keeps_context_tokens_out_of_logs(self):
        token = "synthetic-context-token-value"  # noqa: S105 - synthetic fixture value
        output = io.StringIO()
        with redirect_stderr(output):
            self.request("GET", f"/api/research/claims?research_token={token}")
        text = output.getvalue()
        self.assertNotIn(token, text)
        self.assertIn("/api/research/claims", text)

    def test_debug_does_not_log_private_project_path_in_error_response(self):
        private_path = str(Path(self.temp_dir.name) / "lixity-synthetic-private-project-name-24680")
        output = io.StringIO()
        with redirect_stderr(output):
            response = self.loop.request("/api/project-open", payload={"path": private_path})
        self.assertEqual(response.status, 404)
        self.assertIn(private_path, response.json["message"])
        self.assertNotIn(private_path, output.getvalue())
        self.assertIn("/api/project-open", output.getvalue())

    def test_debug_redacts_workspace_token_and_unrecognised_path(self):
        workspace_id = "1234567890abcdef1234567890abcdef"  # synthetic test value
        private_part = "SYNTHETIC-PRIVATE-PATH"
        output = io.StringIO()
        with redirect_stderr(output):
            self.loop.request(f"/w/{workspace_id}/api/speech?token=SECRET-QUERY")
            self.loop.request(f"/unrecognised/{private_part}")
        text = output.getvalue()
        self.assertNotIn(workspace_id, text)
        self.assertNotIn(private_part, text)
        self.assertNotIn("SECRET-QUERY", text)
        self.assertIn("/api/speech", text)

    def test_debug_does_not_log_raw_unrecognised_http_method(self):
        method = "SYNTHETIC_PRIVATE_METHOD"
        output = io.StringIO()
        with redirect_stderr(output):
            response = self.loop.request("/api/speech", method=method)
        self.assertEqual(response.status, 501)
        self.assertNotIn(method, output.getvalue())

    def test_disabled_debug_keeps_requests_and_error_detail_quiet(self):
        self.handler.debug = False
        output = io.StringIO()
        with redirect_stderr(output):
            self.assertEqual(self.request("GET", "/"), 200)
            self.assertEqual(self.request("POST", "/api/marker-add", "invalid JSON"), 400)
        self.assertEqual(output.getvalue(), "")

    def test_audio_post_correlates_response_with_redacted_structured_log(self):
        self.handler.debug = False
        output = io.StringIO()
        log.configure(level="INFO", stream=output, force=True, json_format=True)
        diagnosed = self.loop.request(
            "/api/audio-microphone?token=PRIVATE_QUERY",
            payload={"action": "save_reference", "project_token": "PRIVATE_PAYLOAD"},
            headers={"X-Lixity-Diagnostic-Id": "aaaaaaaaaaaaaaaa"},
        )
        with patch("lixity.speech_record.get_microphone_status", return_value={}):
            unknown = self.loop.request("/api/audio-microphone", payload={"action": "PRIVATE_ACTION"})
        ordinary = self.loop.request("/", method="GET")
        self.assertEqual(diagnosed.status, 400)
        label = "x-lixity-diagnostic-id"
        self.assertEqual(unknown.status, 200)  # Existing microphone status fallback.
        identifier = diagnosed.headers[label]
        self.assertRegex(identifier, r"^[0-9a-f]{16}$")
        self.assertNotEqual(identifier, "aaaaaaaaaaaaaaaa")
        self.assertNotEqual(identifier, unknown.headers[label])
        self.assertNotIn(label, ordinary.headers)
        self.assertNotIn("PRIVATE_", output.getvalue())
        records = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(records), 2)
        for record, response, operation, level in zip(
            records, (diagnosed, unknown), ("save_reference", "unknown"), ("WARNING", "INFO"), strict=True,
        ):
            self.assertEqual(record["event"], "audio_operation")
            self.assertEqual(record["route"], "audio-microphone")
            self.assertEqual(record["operation"], operation)
            self.assertEqual(record["id"], response.headers[label])
            self.assertEqual(record["status"], response.status)
            self.assertEqual(record["level"], level)
            self.assertIs(type(record["duration_ms"]), int)
            self.assertGreaterEqual(record["duration_ms"], 0)


def test_unexpected_error_identifies_response_and_redacted_log(tmp_path, caplog):
    def fail(_handler):
        raise RuntimeError("synthetic private failure")

    handler = make_handler(tmp_path, _handle_api_index=fail)
    with LoopbackServer(handler) as server:
        response = server.request("/api?secret=synthetic-private-query")
        second = server.request("/api")
        assert server.request("/_healthz").json == {"ok": True}
        assert server.request("/_healthz", headers={"Origin": "https://example.invalid"}).status == 403
    assert response.status == 500
    assert response.json == {"ok": False, "message": "Unexpected server error"}
    identifier = response.headers["x-lixity-request-id"]
    assert len(identifier) == 16 and int(identifier, 16) >= 0
    assert second.headers["x-lixity-request-id"] != identifier
    assert f"request_id={identifier}" in caplog.text
    assert "synthetic-private-query" not in caplog.text
    assert "synthetic private failure" not in caplog.text
