"""Real native lifecycle checks use only disposable servers and synthetic text."""

import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from lixity import __version__
from lixity.service import ServiceError, ServiceManager, _write_json, process_birth


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux procfs exit race")
def test_process_birth_handles_exit_after_proc_stat_is_opened(monkeypatch):
    """A reaped process can make an already opened procfs stat read raise ESRCH."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    original_read = Path.read_text

    def read_after_exit(path, *args, **kwargs):
        if path == Path(f"/proc/{child.pid}/stat"):
            with path.open() as handle:
                child.terminate()
                child.wait(timeout=10)
                return handle.read()
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_after_exit)
    try:
        assert process_birth(child.pid) is None
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=10)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux procfs inspection")
@pytest.mark.parametrize("error", [ProcessLookupError(), FileNotFoundError(), PermissionError()])
def test_process_birth_keeps_unreadable_live_process_unknown(monkeypatch, error):
    """An inspection error must not classify a still-live PID as stopped."""
    original_read = Path.read_text

    def unreadable_stat(path, *args, **kwargs):
        if path == Path(f"/proc/{os.getpid()}/stat"):
            raise error
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", unreadable_stat)
    with pytest.raises(ServiceError):
        process_birth(os.getpid())


@pytest.fixture(autouse=True)
def darwin_startup_traces(tmp_path, monkeypatch):
    """Trace only synthetic macOS children that stall during native startup."""
    if sys.platform != "darwin":
        return
    diagnostics = tmp_path / "startup-diagnostics"
    diagnostics.mkdir()
    (diagnostics / "sitecustomize.py").write_text(
        "import faulthandler\nfaulthandler.dump_traceback_later(10, repeat=True)\n",
        encoding="utf-8",
    )
    inherited = os.environ.get("PYTHONPATH")
    monkeypatch.setenv(
        "PYTHONPATH", str(diagnostics) + (os.pathsep + inherited if inherited else "")
    )


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def manager(tmp_path, port):
    """Disposable lifecycle manager with budgets that survive a loaded machine.

    The waits are hang detectors, not performance thresholds: a concurrent test
    thread must be able to outwait a slow fork/exec of the spawned worker. The
    3 s product default for interactive ``retry shortly`` is not under test here.
    """
    return ServiceManager(
        port,
        state_dir=tmp_path / "state",
        runtime_dir=tmp_path / "runtime",
        backend="process",
        startup_timeout=30,
        stop_timeout=10,
        lock_timeout=30,
    )


def startup_diagnostics(app, result):
    """Expose only disposable fixture records/logs when native startup fails."""
    if isinstance(result, dict) and result.get("ok"):
        return ""
    files = {}
    for path in (app.runtime_file, app.ready_file, app.log_file):
        files[path.name] = (
            path.read_text(encoding="utf-8", errors="replace")[-12000:]
            if path.exists()
            else "missing"
        )
    return json.dumps({"result": result, "fixture_files": files}, ensure_ascii=False, indent=2)


def start_disposable(tmp_path, overrides):
    """Start a disposable instance, retrying a port claimed by a foreign process.

    ``free_port()`` releases its probe before the spawned worker binds the
    number, so a browser or editor can take it in between. That is an
    environment race, not a lifecycle defect: retry on a fresh port and report
    the last result otherwise.
    """
    for _ in range(3):
        app = manager(tmp_path, free_port())
        result = app.control("start", overrides)
        if result["state"] != "busy" or "unmanaged process" not in result["message"]:
            return app, result
    return app, result


@pytest.mark.portability
def test_native_start_status_restart_and_stop_preserve_explicit_project_and_thresholds(
    tmp_path, monkeypatch
):
    for key in ("LIXITY_DIR", "LIXITY_HOST", "LIXITY_PORT"):
        monkeypatch.delenv(key, raising=False)
    project = tmp_path / "A book – Grüße"
    project.mkdir()
    source = project / "manuscript.md"
    source.write_text(
        "# Synthetic title\n\n## Opening\n\nEin Vogel fliegt über den Garten.\n", encoding="utf-8"
    )
    before = source.read_bytes()
    opened = []
    monkeypatch.setattr("lixity.service.webbrowser.open", opened.append)
    app, started = start_disposable(
        tmp_path, {"project": str(project), "language": "de", "min_chapters": 5}
    )
    try:
        assert started["ok"] and started["state"] == "running", startup_diagnostics(app, started)
        first = started["pid"]
        with urllib.request.urlopen(f"http://127.0.0.1:{app.port}/api", timeout=10) as response:
            data = json.load(response)
        assert data["version"] == __version__ and data["project"]["manuscript_loaded"]
        assert data["project"]["language"] == "de"
        assert json.loads(app.settings_file.read_text())["settings"]["min_chapters"] == 5
        status = app.control("status", {})
        assert status["ok"] and status["pid"] == first
        existing = app.control("start", {"open_browser": True})
        assert existing["ok"] and existing["pid"] == first
        assert opened == [started["url"]], (
            "Daily start --open opens the existing instance without a second process"
        )
        restarted = app.control("restart", {})
        assert restarted["ok"] and restarted["state"] == "running", startup_diagnostics(
            app, restarted
        )
        assert restarted["pid"] != first
        with urllib.request.urlopen(f"http://127.0.0.1:{app.port}/api", timeout=10) as response:
            data = json.load(response)
        assert data["project"]["manuscript_loaded"] and data["project"]["language"] == "de"
        assert json.loads(app.settings_file.read_text())["settings"]["min_chapters"] == 5
        assert source.read_bytes() == before
        stopped = app.control("stop", {})
        assert stopped["ok"] and stopped["state"] == "stopped", stopped
        assert not app.runtime_file.exists()
        assert app.settings_file.exists(), "Stop retains explicit restart settings"
        assert not app.control("status", {})["ok"]
    finally:
        app.control("stop", {})


def test_restart_checks_project_paths_before_stopping_owned_listener(tmp_path, monkeypatch, capsys):
    from lixity.cli import main

    project = tmp_path / "synthetic-project"
    project.mkdir()
    (project / "manuscript.md").write_text("# Synthetic title\n\nA bird crossed the garden.\n", encoding="utf-8")
    invalid = tmp_path / "invalid-project"
    invalid.mkdir()
    (invalid / "lixity.toml").write_text('manuscript = "missing.md"\n', encoding="utf-8")
    missing = tmp_path / "missing-project"
    app, started = start_disposable(tmp_path, {"project": str(project)})
    try:
        assert started["ok"] and started["state"] == "running", startup_diagnostics(app, started)
        monkeypatch.setenv("LIXITY_SERVICE_STATE_DIR", str(app.state_dir))
        monkeypatch.setenv("LIXITY_SERVICE_RUNTIME_DIR", str(app.runtime_dir))
        saved = app.settings_file.read_bytes()
        common = ["service", "restart", "--port", str(app.port), "--json"]
        for options, message in (
            ([str(missing)], "Explicit startup project path does not exist"),
            ([str(invalid)], "Configured manuscript not found"),
            (["--research-project", str(missing)], "Explicit startup research project path does not exist"),
        ):
            assert main([*common, *options]) == 1
            assert message in json.loads(capsys.readouterr().out)["message"]
            status = app.control("status", {})
            assert status["state"] == "running" and status["pid"] == started["pid"]
            assert app.settings_file.read_bytes() == saved
        with urllib.request.urlopen(f"http://127.0.0.1:{app.port}/api", timeout=10) as response:
            assert json.load(response)["project"]["manuscript_loaded"]
    finally:
        app.control("stop", {})


def test_start_rotates_an_oversized_service_log(tmp_path):
    app, started = start_disposable(tmp_path, {})
    try:
        assert started["ok"] and started["state"] == "running", startup_diagnostics(app, started)
        assert app.control("stop", {})["ok"]
        oversized = "x" * 2_100_000
        app.log_file.write_text(oversized, encoding="utf-8")
        restarted = app.control("start", {})
        assert restarted["ok"] and restarted["state"] == "running", startup_diagnostics(
            app, restarted
        )
        rotated = app.log_file.with_name(app.log_file.name + ".1")
        assert rotated.read_text(encoding="utf-8") == oversized
        assert app.log_file.stat().st_size < len(oversized), "The new log starts after rotation"
    finally:
        app.control("stop", {})


def test_live_owned_unready_process_is_still_stoppable(tmp_path):
    app = manager(tmp_path, free_port())
    token = secrets.token_hex(32)
    child = subprocess.Popen(  # noqa: S603 - synthetic owned child, no source data
        [sys.executable, "-c", "import time; time.sleep(60)", "--_service-token=" + token],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        birth = process_birth(child.pid)
        deadline = time.monotonic() + 2.0
        while birth is None and time.monotonic() < deadline:
            time.sleep(0.02)
            birth = process_birth(child.pid)
        _write_json(
            app.runtime_file,
            {
                "schema_version": "lixity-service-runtime/1",
                "port": app.port,
                "pid": child.pid,
                "birth": birth,
                "token": token,
                "backend": "process",
                "unit": None,
                "ready": False,
                "version": __version__,
            },
        )
        status = app.control("status", {})
        deadline = time.monotonic() + 2.0
        while status.get("state") != "starting" and time.monotonic() < deadline:
            time.sleep(0.02)
            status = app.control("status", {})
        assert status["state"] == "starting" and not status["ok"], status
        stopped = app.control("stop", {})
        assert stopped["ok"] and stopped["state"] == "stopped", stopped
        assert child.wait(timeout=10) is not None
        assert not app.runtime_file.exists()
    finally:
        if child.poll() is None:
            child.terminate()
        child.wait(timeout=10)


def test_foreign_listener_is_not_claimed_or_stopped(tmp_path):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        app = manager(tmp_path, port)
        for action in ("status", "start", "stop", "restart"):
            result = app.control(action, {})
            assert result["state"] == "busy" and not result["ok"], result
            assert not app.runtime_file.exists() and not app.settings_file.exists()
        assert listener.getsockname()[1] == port


@pytest.mark.portability
def test_simultaneous_starts_share_one_owned_child(tmp_path, monkeypatch):
    for key in ("LIXITY_DIR", "LIXITY_HOST", "LIXITY_PORT"):
        monkeypatch.delenv(key, raising=False)
    for attempt in range(3):
        port = free_port()
        app = manager(tmp_path, port)
        barrier = threading.Barrier(2)

        def start(port=port, barrier=barrier):  # Bind the attempt state for this closure.
            contender = manager(tmp_path, port)
            barrier.wait(timeout=10)
            return contender.control("start", {})

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: start(), range(2)))
            if attempt < 2 and any("unmanaged process" in result["message"] for result in results):
                # A foreign process claimed the probed port before the child bound it.
                # That is an environment race, not a lifecycle defect: retry on a new port.
                continue
            assert all(result["state"] in ("running", "starting") for result in results), results
            assert any(result["ok"] for result in results), startup_diagnostics(app, results)
            status = app.control("status", {})
            assert status["ok"] and status["state"] == "running", status
            assert all(result["pid"] == status["pid"] for result in results), results
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api", timeout=10) as response:
                assert json.load(response)["version"] == __version__
            stopped = app.control("stop", {})
            assert stopped["ok"], startup_diagnostics(app, stopped)
            assert not app.runtime_file.exists()
            break
        finally:
            app.control("stop", {})


def test_ready_record_writes_port_and_reclaims_orphan_after_crash(tmp_path, monkeypatch):
    import lixity.service as service

    app = manager(tmp_path, free_port())
    token = secrets.token_hex(32)
    service._write_json(
        app.runtime_file,
        {
            "schema_version": "lixity-service-runtime/1",
            "port": app.port,
            "token": token,
            "pid": None,
            "birth": None,
            "backend": "process",
            "unit": None,
            "ready": False,
            "version": __version__,
        },
    )
    monkeypatch.setenv("LIXITY_SERVICE_RECORD", str(app.runtime_file))
    monkeypatch.setattr(service.signal, "signal", lambda *_: None)
    worker = service.ManagedServe(token, app.port)
    worker.ready()
    ready = json.loads(app.ready_file.read_text(encoding="utf-8"))
    assert ready["port"] == app.port

    # Simulate unclean crash removing runtime_file and making pid/birth stale
    app.runtime_file.unlink()
    ready["pid"] = 999999
    ready["birth"] = "stale-birth"
    service._write_json(app.ready_file, ready)
    monkeypatch.setattr(service, "_port_open", lambda *_: False)
    assert app.control("stop", {})["ok"]
    assert not app.ready_file.exists()


def test_service_start_warns_on_version_mismatch_and_handles_dim_score_threshold(tmp_path, monkeypatch):
    import argparse

    import lixity.service as service

    app = manager(tmp_path, free_port())
    monkeypatch.setattr(
        app,
        "_status",
        lambda *_a, **_kw: {
            "schema_version": "lixity-service-local/1",
            "ok": True,
            "state": "running",
            "url": f"http://127.0.0.1:{app.port}/",
            "pid": 12345,
            "backend": "process",
            "installed_version": __version__,
            "running_version": "0.0.1",
            "log": str(app.log_file),
            "message": "Lixity is running",
        },
    )
    started = app.control("start", {})
    assert started["ok"] and started["state"] == "running"
    assert "0.0.1" in started["warning"]
    assert "restart" in started["message"]

    parser = argparse.ArgumentParser()
    service.configure(parser)
    parsed = parser.parse_args(["start", "--dim-threshold", "2.75"])
    assert parsed.dim_score_threshold == 2.75
    resolved = service.resolve_settings(app.port, {"dim_score_threshold": 2.75}, None)
    assert resolved["dim_score_threshold"] == 2.75
    assert "--dim-threshold=2.75" in service.worker_argv(resolved, "a" * 64)
    legacy = service.resolve_settings(app.port, {"dim_threshold": 2.25}, None)
    assert legacy["dim_score_threshold"] == 2.25
    assert "--dim-threshold=2.25" in service.worker_argv({"port": app.port, "host": "127.0.0.1", "dim_threshold": 2.25}, "a" * 64)
