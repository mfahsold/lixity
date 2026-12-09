"""Central logging behaviour: levels, format, idempotence and rotation."""

from __future__ import annotations

import io
import json
import logging
import os
import runpy
from contextlib import redirect_stderr
from datetime import datetime, timezone
from unittest import mock

from lixity import log


def test_stderr_handler_supports_non_generic_logging_stream_handler(monkeypatch):
    def reject_type_parameters(cls, parameters):
        raise TypeError("'type' object is not subscriptable")

    # Python 3.10's logging classes have no runtime generic subscription.
    monkeypatch.setattr(
        logging.StreamHandler,
        "__class_getitem__",
        classmethod(reject_type_parameters),
        raising=False,
    )
    isolated = runpy.run_path(log.__file__)
    handler = isolated["_StderrHandler"]()
    stream = io.StringIO()
    try:
        with redirect_stderr(stream):
            handler.emit(
                logging.LogRecord("lixity", logging.INFO, "", 0, "portable diagnostic", (), None)
            )
    finally:
        handler.close()
    assert stream.getvalue() == "portable diagnostic\n"


def test_level_resolution_prefers_argument_then_env_then_debug_flag():
    with mock.patch.dict(
        os.environ, {"LIXITY_LOG_LEVEL": "warning", "LIXITY_DEBUG": "1"}, clear=False
    ):
        assert log.resolve_level() == logging.WARNING
        assert log.resolve_level("error") == logging.ERROR
        assert log.resolve_level(logging.CRITICAL) == logging.CRITICAL
    with mock.patch.dict(os.environ, {"LIXITY_DEBUG": "1"}, clear=False):
        os.environ.pop("LIXITY_LOG_LEVEL", None)
        assert log.resolve_level() == logging.DEBUG
    with mock.patch.dict(os.environ, {"LIXITY_LOG_LEVEL": "not-a-level"}, clear=False):
        os.environ.pop("LIXITY_DEBUG", None)
        assert log.resolve_level() == logging.INFO


def test_configure_is_idempotent_and_writes_utc_lines():
    stream = io.StringIO()
    first = log.configure(level="DEBUG", stream=stream, force=True)
    second = log.configure(level="DEBUG", stream=stream)
    assert first is second
    assert len(first.handlers) == 1
    log.get_logger("server").debug("synthetic detail")
    line = stream.getvalue().strip()
    assert line.endswith(" DEBUG lixity.server synthetic detail"), line
    parsed = datetime.strptime(line.split(" DEBUG ", 1)[0], log.DATEFMT).replace(
        tzinfo=timezone.utc
    )
    assert parsed.year >= 2026


def test_get_logger_configures_the_tree_on_first_use():
    log.configure(force=True)
    logger = log.get_logger("service")
    assert logger.name == "lixity.service"
    assert logger.getEffectiveLevel() == log.resolve_level()


def test_rotation_bounds_the_captured_service_log(tmp_path):
    path = tmp_path / "service-8765.log"
    path.write_text("x" * 10, encoding="utf-8")
    moved = log.rotate_service_log(path, max_bytes=5, backups=2)
    assert moved == [path.with_name("service-8765.log.1")]
    assert path.with_name("service-8765.log.1").read_text(encoding="utf-8") == "x" * 10
    path.write_text("y" * 10, encoding="utf-8")
    log.rotate_service_log(path, max_bytes=5, backups=2)
    assert path.with_name("service-8765.log.1").read_text(encoding="utf-8") == "y" * 10
    assert path.with_name("service-8765.log.2").read_text(encoding="utf-8") == "x" * 10
    path.write_text("z" * 10, encoding="utf-8")
    log.rotate_service_log(path, max_bytes=5, backups=2)
    assert path.with_name("service-8765.log.2").read_text(encoding="utf-8") == "y" * 10
    assert not path.with_name("service-8765.log.3").exists()
    assert log.rotate_service_log(path, max_bytes=1000, backups=2) == []


def test_rotation_ignores_a_missing_log_file(tmp_path):
    assert log.rotate_service_log(tmp_path / "absent.log") == []


def test_format_event_and_log_event():
    evt = log.format_event("pipeline_test", stage="start", chapters=4, active=True, name="demo run")
    assert evt == 'event=pipeline_test active=true chapters=4 name="demo run" stage=start'

    stream = io.StringIO()
    logger = log.configure(level="INFO", stream=stream, force=True)
    with log.diagnostic_scope("0123456789abcdef"):
        log.log_event(logger, "test_scope", status="ok", count=42)
    line = stream.getvalue().strip()
    assert "event=test_scope id=0123456789abcdef count=42 status=ok" in line


def test_json_logging_format():
    stream = io.StringIO()
    logger = log.configure(level="INFO", stream=stream, force=True, json_format=True)
    label = 'synthetic "quoted value"\twith \\ and =\nnew line'
    try:
        with log.diagnostic_scope("abcdef0123456789"):
            log.log_event(logger, "json_event", stage="ready", duration_ms=15,
                          label=label, code="001", enabled=False, delta=-2, missing=None,
                          timestamp="reserved", message="reserved")
    finally:
        log.configure(force=True, json_format=False)
    line = stream.getvalue().strip()
    assert len(line.splitlines()) == 1
    data = json.loads(line)
    assert data["level"] == "INFO"
    assert data["logger"] == "lixity"
    assert data["event"] == "json_event"
    assert data["id"] == "abcdef0123456789"
    assert data["stage"] == "ready"
    assert data["duration_ms"] == 15
    assert data["label"] == label
    assert data["code"] == "001"
    assert data["enabled"] is False
    assert data["delta"] == -2
    assert "missing" not in data
    assert data["timestamp"] != "reserved" and data["message"].startswith("event=json_event")
    assert len(log.format_event("json_event", label=label).splitlines()) == 1


def test_json_logging_includes_exception_and_stack_info():
    stream = io.StringIO()
    logger = log.configure(level="INFO", stream=stream, force=True, json_format=True)
    try:
        try:
            raise RuntimeError("synthetic boom")
        except RuntimeError:
            logger.exception("handler crashed", stack_info=True)
    finally:
        log.configure(force=True, json_format=False)
    line = stream.getvalue().strip()
    assert len(line.splitlines()) == 1
    data = json.loads(line)
    assert data["level"] == "ERROR"
    assert "RuntimeError: synthetic boom" in data["exception"]
    assert "Stack (most recent call last):" in data["stack_info"]


def test_slow_request_ms_env_parsing(monkeypatch):
    from lixity import env

    monkeypatch.delenv("LIXITY_SLOW_REQUEST_MS", raising=False)
    assert env.slow_request_ms() == 2000
    monkeypatch.setenv("LIXITY_SLOW_REQUEST_MS", "0")
    assert env.slow_request_ms() == 0
    monkeypatch.setenv("LIXITY_SLOW_REQUEST_MS", "750")
    assert env.slow_request_ms() == 750
    for invalid in ("-5", "fast", "1.5"):
        monkeypatch.setenv("LIXITY_SLOW_REQUEST_MS", invalid)
        assert env.slow_request_ms() == 2000


def test_server_run_request_correlates_slow_and_error_logs_without_query_strings(monkeypatch):
    from lixity.server.handler import LixityServerHandler

    stream = io.StringIO()
    log.configure(level="INFO", stream=stream, force=True, json_format=True)
    monkeypatch.setenv("LIXITY_SLOW_REQUEST_MS", "1")
    try:
        handler = object.__new__(LixityServerHandler)
        handler.command = "GET"
        handler.path = "/api/runtime?project_token=secret-token-value"
        handler.debug = False
        handler._workspace_dispatched = False
        handler._audio_request = None
        handler._microphone_operation = None
        handler.close_connection = False
        headers: list[tuple[str, str]] = []
        handler.send_header = lambda name, value: headers.append((name, value))  # type: ignore[method-assign]
        handler._error = lambda _msg, code: setattr(handler, "_response_status", code)  # type: ignore[method-assign]

        def slow_dispatch() -> None:
            import time

            assert log.diagnostic_id() is not None
            time.sleep(0.01)
            handler._response_status = 200

        handler._run_request(slow_dispatch)
        records = [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]
        slow = [rec for rec in records if rec.get("event") == "http_slow_request"]
        assert len(slow) == 1
        assert slow[0]["level"] == "WARNING"
        assert slow[0]["route"] == "/api/runtime"
        assert slow[0]["method"] == "GET"
        assert slow[0]["status"] == 200
        assert slow[0]["duration_ms"] >= 1
        assert len(slow[0]["id"]) == 16
        assert "secret-token-value" not in stream.getvalue()

        # Disabling with 0 suppresses slow-request warnings
        stream.seek(0)
        stream.truncate(0)
        monkeypatch.setenv("LIXITY_SLOW_REQUEST_MS", "0")
        handler._run_request(slow_dispatch)
        assert stream.getvalue().strip() == ""

        # Unexpected exception emits structured http_handler_failed without leaking query or error text
        def failing_dispatch() -> None:
            raise ValueError("private manuscript snippet")

        handler._run_request(failing_dispatch)
        err_records = [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]
        failed = [rec for rec in err_records if rec.get("event") == "http_handler_failed"]
        assert len(failed) == 1
        assert failed[0]["error"] == "ValueError"
        assert failed[0]["route"] == "/api/runtime"
        assert failed[0]["request_id"] == failed[0]["id"]
        assert "private manuscript snippet" not in stream.getvalue()
        assert "secret-token-value" not in stream.getvalue()
    finally:
        log.configure(force=True, json_format=False)


def test_service_logs_read_only_tail_and_backups(tmp_path, monkeypatch, capsys):
    import argparse

    from lixity import service

    monkeypatch.setenv("LIXITY_SERVICE_STATE_DIR", str(tmp_path))
    manager = service.ServiceManager(59992)

    missing = manager.read_logs(lines=10)
    assert missing["schema_version"] == service.LOGS_SCHEMA
    assert missing["ok"] is True and missing["exists"] is False
    assert missing["lines"] == [] and missing["backups"] == 0

    manager.log_file.write_text("\n".join(f"line-{i}" for i in range(1, 21)) + "\n", encoding="utf-8")
    manager.log_file.with_name(f"{manager.log_file.name}.1").write_text("old-1\n", encoding="utf-8")
    manager.log_file.with_name(f"{manager.log_file.name}.2").write_text("old-2\n", encoding="utf-8")

    tail = manager.read_logs(lines=5)
    assert tail["ok"] is True and tail["exists"] is True
    assert tail["lines"] == ["line-16", "line-17", "line-18", "line-19", "line-20"]
    assert tail["truncated"] is True
    assert tail["backups"] == 2
    assert tail["bytes"] > 0

    args = argparse.Namespace(action="logs", port=59992, backend="auto", lines=3, json=True)
    assert service.run(args) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["lines"] == ["line-18", "line-19", "line-20"]
    assert payload["backups"] == 2

    bad_args = argparse.Namespace(action="logs", port=59992, backend="auto", lines=0, json=True)
    assert service.run(bad_args) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False


def test_doctor_reports_logging_configuration_and_service_log_metrics(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from lixity import __version__, diagnostics

    monkeypatch.setenv("LIXITY_SERVICE_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("LIXITY_LOG_LEVEL", "WARNING")
    monkeypatch.setenv("LIXITY_LOG_FORMAT", "json")
    monkeypatch.setenv("LIXITY_SLOW_REQUEST_MS", "1500")
    log_path = tmp_path / "service-59993.log"
    log_path.write_text("sample log line\n", encoding="utf-8")
    (tmp_path / "service-59993.log.1").write_text("backup\n", encoding="utf-8")

    monkeypatch.setattr(diagnostics.metadata, "distribution",
                        lambda _name: SimpleNamespace(version=__version__))
    monkeypatch.setattr(diagnostics, "service_status", lambda port, **_options: {
        "schema_version": "lixity-service-status/1", "ok": True,
        "state": "stopped", "running": False, "port": port,
        "pid": None, "backend": None, "running_version": None,
        "installed_version": __version__, "url": f"http://127.0.0.1:{port}/",
    })
    report = diagnostics.doctor(port=59993)
    assert report["logging"] == {
        "level": "WARNING",
        "json_format": True,
        "debug": False,
        "speech_level": None,
        "slow_request_ms": 1500,
        "service_log_bytes": len("sample log line\n"),
        "service_log_backups": 1,
    }
