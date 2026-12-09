"""One packaged controller for explicitly owned local dashboard processes.

Launch settings persist separately from process ownership. A child records
readiness only after its own HTTP socket is bound; another listener cannot make
a launch succeed. Runtime records omit manuscript text; captured stderr may
include contextual details from other components.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import errno
import json
import logging
import os
import re
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from . import __version__
from .build_identity import package_sha256
from .env import (
    INVALID_SERVICE_PORT,
    MAX_SERVICE_PORT,
    MIN_SERVICE_PORT,
    parse_port_env,
    service_host,
    service_project_dir,
    service_runtime_dir,
    service_state_dir,
    valid_service_port,
    xdg_runtime_dir,
    xdg_state_home,
)
from .log import get_logger, log_event, rotate_service_log
from .status import DEFAULT_HOST, DEFAULT_PORT, LANGUAGE_CHOICES, THRESHOLD_DEFAULTS

_OPTIONS = (
    "language",
    "title",
    "research_project",
    "debug",
    "open_browser",
    "z_mild",
    "z_strong",
    "fdr_q",
    "fdr_method",
    "min_chapters",
    "dim_score_threshold",
    "flag_min_severity",
)
_CHILDREN: dict[int, subprocess.Popen[bytes]] = {}
STATUS_SCHEMA = "lixity-service-status/1"
LOGS_SCHEMA = "lixity-service-logs/1"
_DEFAULT_LOG_LINES = 100
_MAX_LOG_LINES = 2000
_MAX_LOG_TAIL_BYTES = 256 * 1024
_READY_SCHEMA = "lixity-service-ready/1"
_STATUS_MESSAGES = {
    "running": "Lixity is running",
    "starting": "Owned Lixity process is still starting",
    "stopped": "Lixity is stopped",
    "busy": "Port is occupied by an unmanaged process",
    "unknown": "Cannot determine the managed service status",
}
logger = get_logger("service")


class ServiceError(ValueError):
    """An invalid or unverifiable lifecycle operation, without guessed ownership."""

    def __init__(self, message: str, state: str = "unknown") -> None:
        super().__init__(message)
        self.state = state


def _validate_settings(settings: Mapping[str, Any]) -> None:
    strings = ("project", "language", "title", "research_project", "fdr_method")
    if any(settings.get(key) is not None and not isinstance(settings[key], str) for key in strings):
        raise ServiceError("Launch setting strings are invalid")
    if any(isinstance(settings.get(key), str) and "\0" in settings[key] for key in strings):
        raise ServiceError("Launch settings must not contain NUL characters")
    if any(
        settings.get(key) is not None and type(settings[key]) is not bool
        for key in ("debug", "open_browser")
    ):
        raise ServiceError("Launch setting switches must be booleans")
    if settings.get("language") is not None and settings["language"] not in LANGUAGE_CHOICES:
        raise ServiceError("Unknown startup language")
    if any(
        settings.get(key) is not None and type(settings[key]) is not int
        for key in ("min_chapters", "flag_min_severity")
    ):
        raise ServiceError("Startup chapter/severity values must be integers")
    for key in ("z_mild", "z_strong", "fdr_q", "dim_score_threshold", "dim_threshold"):
        if settings.get(key) is not None and type(settings[key]) not in (int, float):
            raise ServiceError("Startup thresholds must be numbers")
    dim_score = settings.get("dim_score_threshold")
    dim_alias = settings.get("dim_threshold")
    if dim_score is not None and dim_alias is not None and dim_score != dim_alias:
        raise ServiceError("Conflicting dim_score_threshold values")
    effective_dim = dim_score if dim_score is not None else dim_alias
    threshold_keys = (
        "z_mild",
        "z_strong",
        "fdr_q",
        "fdr_method",
        "min_chapters",
        "flag_min_severity",
        "dim_score_threshold",
        "dim_threshold",
    )
    if any(settings.get(key) is not None for key in threshold_keys):
        from .config import resolve_thresholds

        resolve_thresholds(
            project_config={},
            z_mild=settings.get("z_mild"),
            z_strong=settings.get("z_strong"),
            fdr_q=settings.get("fdr_q"),
            fdr_method=settings.get("fdr_method"),
            min_chapters=settings.get("min_chapters"),
            flag_min_severity=settings.get("flag_min_severity"),
            dim_score_threshold=effective_dim,
        )


def configure(parser: argparse.ArgumentParser) -> None:
    """Register the four managed lifecycle actions and explicit startup options."""
    parser.description = (
        "Manage the local browser app in the background. Choose start, status,\n"
        "restart or stop; no source checkout is required."
    )
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.epilog = (
        "Examples:\n"
        "  lixity service start --open\n"
        "  lixity service start ./my-novel --open\n"
        "  lixity service restart --open\n"
        "  lixity service status --json\n"
        "  lixity service stop\n\n"
        "Projects share one app address. Use Open Project in the browser to open\n"
        "another project in its own tab. Those view URLs expire on restart.\n\n"
        "For a deliberately separate app instance, repeat --port for every action:\n"
        "  lixity service start --port 8766 --open\n"
        "  lixity service status --port 8766\n"
        "  lixity service restart --port 8766\n"
        "  lixity service stop --port 8766\n\n"
        "Launch settings:\n"
        "  start uses fresh settings: an empty workspace unless a project or\n"
        "  LIXITY_DIR is supplied. If already running, start leaves it unchanged;\n"
        "  use restart to apply changes or load an upgraded installation.\n"
        "  restart reuses saved startup settings, even after stop, plus explicit\n"
        "  overrides. --no-project clears the saved startup project on restart.\n"
        "  Restart checks startup project paths before stopping the listener.\n"
        "  A browser project selection does not change the saved startup project.\n"
        "  stop retains launch settings and logs. Login startup is separate.\n\n"
        "Logs and diagnostics:\n"
        "  start/restart print the log path (JSON: log). The filename is\n"
        "  service-PORT.log; LIXITY_SERVICE_STATE_DIR overrides its state folder.\n"
        "  Default state folders:\n"
        "    Linux: $XDG_STATE_HOME/lixity/service or ~/.local/state/lixity/service\n"
        "    macOS: ~/Library/Application Support/lixity/service\n"
        "    Windows: %LOCALAPPDATA%\\lixity\\service\n"
        "  status --json reports readiness and installed/running versions;\n"
        "  it omits local storage paths. For installation checks: lixity doctor.\n"
        "  For a foreground server in this terminal: lixity serve --help."
    )
    parser.add_argument(
        "action", choices=("start", "stop", "restart", "status", "logs"),
        help="start fresh; stop the owned instance; restart with saved settings; status inspects it; logs tails its log",
    )
    parser.add_argument(
        "project", nargs="?", help="Project folder or manuscript file (start/restart only)"
    )
    workspace = parser.add_argument_group("Workspace", "Startup settings for start/restart only")
    instance = parser.add_argument_group("Instance", "Only processes started by this controller are managed")
    thresholds = parser.add_argument_group(
        "Analysis thresholds", "Start/restart only; saved overrides, project settings, then built-in defaults"
    )
    instance.add_argument(
        "--port", type=int, default=None,
        help=f"Instance port, {MIN_SERVICE_PORT}-{MAX_SERVICE_PORT}, for every action (default: LIXITY_PORT or {DEFAULT_PORT})",
    )
    instance.add_argument(
        "--host", default=None,
        help=f"127.0.0.1 or localhost (start/restart; fresh default: LIXITY_HOST or {DEFAULT_HOST})",
    )
    workspace.add_argument(
        "--no-project", action="store_true", default=None,
        help="Use an empty workspace, overriding LIXITY_DIR or saved project; cannot combine with project",
    )
    workspace.add_argument(
        "--open", dest="open_browser", action="store_true", default=None,
        help="Open the ready workspace in your browser (start/restart)",
    )
    workspace.add_argument(
        "--language", choices=LANGUAGE_CHOICES,
        help="Analysis language override; fresh default: project setting or en; auto requests detection",
    )
    workspace.add_argument("--title", help="Workspace title override (default: project/manuscript title)")
    workspace.add_argument("--research-project", help="Explicit research archive root for the workspace")
    instance.add_argument(
        "--debug", action="store_true", default=None,
        help="Enable verbose server and browser diagnostics (start/restart)",
    )
    instance.add_argument(
        "--backend",
        choices=("auto", "process", "systemd"),
        default="auto",
        help="Launch backend (start/restart; default: auto); auto uses Linux user systemd if available, else process; not saved",
    )
    instance.add_argument(
        "--lines", type=int, default=100,
        help="Trailing log lines to display for 'logs' (1-2000, default: 100)",
    )
    instance.add_argument(
        "--json", action="store_true",
        help="Machine-readable result; status exits 0 for known state, even stopped, and 1 for unknown",
    )
    defaults = THRESHOLD_DEFAULTS
    for flag, key, dest, help_text in (
        ("z-mild", "z_mild", "z_mild", "Notable |z*| threshold; finite, >= 0; no greater than --z-strong"),
        ("z-strong", "z_strong", "z_strong", "Strong |z*| threshold; finite, >= --z-mild"),
        ("fdr-q", "fdr_q", "fdr_q", "Nominal FDR q; finite, 0 < q < 1"),
        ("dim-threshold", "dim_score_threshold", "dim_score_threshold", "Per-axis cutoff in standardized midrank PCA space; finite, > 0"),
    ):
        thresholds.add_argument(
            "--" + flag, dest=dest, type=float,
            help=f"{help_text} (built-in default: {defaults[key]})",
        )
    thresholds.add_argument(
        "--fdr-method", choices=("bh", "by"),
        help=f"FDR method: Benjamini-Hochberg (bh) or Benjamini-Yekutieli (by); built-in default: {defaults['fdr_method']}",
    )
    thresholds.add_argument(
        "--min-chapters", type=int,
        help=f"Minimum chapters for a style baseline (at least 2; built-in default: {defaults['min_chapters']})",
    )
    thresholds.add_argument(
        "--flag-min-severity", type=int, choices=(1, 2, 3),
        help=f"Minimum paragraph severity for the flagged list (built-in default: {defaults['flag_min_severity']})",
    )


def _workspace_scope(selector: str | None) -> Path | None:
    """Resolve a launch selector's scope without reading manuscript text.

    Files use the shared file-to-workspace rule; a folder or a not-yet-created
    path keeps its normalized form so saved settings stay comparable.
    """
    if not selector:
        return None
    path = Path(selector).expanduser().resolve()
    if not path.is_file():
        return path
    from .workspace import resolve_project_target

    return Path(resolve_project_target(path, empty="allow").root)


def _validate_startup_selection(settings: Mapping[str, Any]) -> None:
    """Check project selection without reading manuscript text or starting a worker."""
    project = settings.get("project")
    if project:
        from .workspace import resolve_project_target

        if not Path(project).exists():
            raise ServiceError("Explicit startup project path does not exist")
        resolve_project_target(project, empty="allow")
    research_project = settings.get("research_project")
    if research_project and not Path(research_project).exists():
        raise ServiceError("Explicit startup research project path does not exist")


def resolve_settings(
    port: int, overrides: Mapping[str, Any], saved: Mapping[str, Any] | None
) -> dict[str, Any]:
    """Resolve explicit startup choices; a plain restart retains saved choices."""
    if not valid_service_port(port):
        raise ServiceError(INVALID_SERVICE_PORT)
    settings: dict[str, Any] = (
        dict(saved)
        if saved is not None
        else {
            "port": port,
            "host": service_host(),
            "project": service_project_dir(),
        }
    )
    new_project = overrides.get("project")
    previous_project = settings.get("project")
    settings["port"] = port
    if "dim_threshold" in settings:
        legacy_dim = settings.pop("dim_threshold")
        if settings.get("dim_score_threshold") is None and legacy_dim is not None:
            settings["dim_score_threshold"] = legacy_dim
    for key in ("host", "project", *_OPTIONS):
        if overrides.get(key) is not None:
            settings[key] = overrides[key]
    if overrides.get("dim_threshold") is not None:
        if (
            overrides.get("dim_score_threshold") is not None
            and overrides["dim_score_threshold"] != overrides["dim_threshold"]
        ):
            raise ServiceError("Conflicting dim_score_threshold overrides")
        settings["dim_score_threshold"] = overrides["dim_threshold"]
    if overrides.get("no_project"):
        if overrides.get("project") is not None:
            raise ServiceError("Choose a project or --no-project, not both")
        settings["project"] = None
    if settings["host"] not in ("127.0.0.1", "localhost"):
        raise ServiceError("Only loopback hosts 127.0.0.1 and localhost are permitted")
    _validate_settings(settings)
    for key in ("project", "research_project"):
        if settings.get(key):
            settings[key] = str(Path(settings[key]).expanduser().resolve())
    changed_project = new_project is not None and _workspace_scope(
        settings.get("project")
    ) != _workspace_scope(previous_project)
    if (changed_project or overrides.get("no_project")) and overrides.get("title") is None:
        settings.pop("title", None)
    if settings.get("min_chapters") is not None and settings["min_chapters"] < 2:
        raise ServiceError("--min-chapters must be at least 2")
    return settings


def worker_argv(settings: Mapping[str, Any], token: str) -> list[str]:
    """Invoke this installation, preserving every user value as one argument."""
    argv = [
        sys.executable,
        "-m",
        "lixity",
        "serve",
        f"--host={settings['host']}",
        f"--port={settings['port']}",
    ]
    if settings.get("project"):
        argv.append(str(settings["project"]))
    else:
        argv.append("--no-project")
    for key in _OPTIONS:
        value = settings.get(key)
        if key == "dim_score_threshold" and value is None:
            value = settings.get("dim_threshold")
        if key == "open_browser" or value is None:
            continue
        if key == "debug":
            if value:
                argv.append("--debug")
        elif key == "dim_score_threshold":
            argv.append(f"--dim-threshold={value}")
        else:
            argv.append(f"--{key.replace('_', '-')}={value}")
    argv.append("--_service-token=" + token)
    return argv


def _private_dir(path: Path) -> None:
    if path.is_symlink():
        raise ServiceError("Managed state directories must not be symbolic links")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name != "nt":
        if path.stat().st_uid != os.getuid():
            raise ServiceError("Managed state directory belongs to another user")
        path.chmod(0o700)


class _RecordReplaced(ServiceError):
    """An atomic record replacement permits a bounded inspection retry."""


def _metadata(path: Path) -> os.stat_result | None:
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def _inspect_dir(path: Path) -> tuple[int, int, int, int] | None:
    """Validate existing storage without creating or repairing it."""
    metadata = _metadata(path)
    if metadata is None:
        return None
    if not stat.S_ISDIR(metadata.st_mode):
        raise ServiceError("Managed state directory must be a directory, not a symbolic link or file")
    if os.name != "nt":
        if metadata.st_uid != os.getuid():
            raise ServiceError("Managed state directory belongs to another user")
        if metadata.st_mode & 0o077:
            raise ServiceError("Managed state directory must be private to the current user")
    return metadata.st_dev, metadata.st_ino, metadata.st_mode, metadata.st_uid


def _check_record_change(
    before: os.stat_result | None, after: os.stat_result | None, *, compare_ctime: bool = True
) -> None:
    if before is not None and after is None:
        raise ServiceError("Managed record disappeared during inspection; retry status")
    if before is None and after is None:
        return
    if before is None or (
        after is not None and (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino)
    ):
        raise _RecordReplaced("Managed records changed during inspection; retry status")
    if after is not None and (
        (before.st_mode, before.st_uid, before.st_size, before.st_mtime_ns)
        != (after.st_mode, after.st_uid, after.st_size, after.st_mtime_ns)
        or (compare_ctime and before.st_ctime_ns != after.st_ctime_ns)
    ):
        raise ServiceError("Managed record changed in place during inspection; preserve it for inspection")


def _check_record_changes(
    before: Sequence[os.stat_result | None], after: Sequence[os.stat_result | None]
) -> bool:
    """Check every record so a replacement cannot mask another read's uncertainty."""
    replaced = False
    for previous, current in zip(before, after, strict=True):
        try:
            _check_record_change(previous, current)
        except _RecordReplaced:  # noqa: PERF203 - inspect all records before retrying
            replaced = True
    return replaced


def _validate_record_file(metadata: os.stat_result) -> None:
    if not stat.S_ISREG(metadata.st_mode):
        raise ServiceError("Managed record is not a regular file")
    if os.name != "nt" and (metadata.st_uid != os.getuid() or metadata.st_mode & 0o077):
        raise ServiceError("Managed record must be private to the current user")


def _read_json_once(path: Path) -> dict[str, Any] | None:
    metadata = _metadata(path)
    if metadata is None:
        return None
    _validate_record_file(metadata)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(path, flags)
    except FileNotFoundError as exc:
        raise ServiceError("Managed record disappeared during inspection; retry status") from exc
    with os.fdopen(descriptor, "rb") as handle:
        opened = os.fstat(handle.fileno())
        _validate_record_file(opened)
        _check_record_change(metadata, _metadata(path))
        # Windows lstat may expose creation time as ctime while fstat exposes
        # change time. Compare that clock only within the same API below.
        _check_record_change(metadata, opened, compare_ctime=sys.platform != "win32")
        raw = handle.read(65537)
        after_read = os.fstat(handle.fileno())
        # Replacing the path also changes the unlinked open inode's ctime.
        # Establish replacement before classifying metadata changes in place.
        _check_record_change(metadata, _metadata(path))
        _check_record_change(opened, after_read)
    if len(raw) > 65536:
        raise ServiceError("Managed record exceeds its size limit")
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise ServiceError("Managed record is unreadable; preserve it for inspection") from exc
    if not isinstance(value, dict):
        raise ServiceError("Managed record must be a JSON object")
    return value


def _read_json(path: Path) -> dict[str, Any] | None:
    # Parent and child both publish ownership atomically during startup.
    for attempt in range(3):
        try:
            value = _read_json_once(path)
            if attempt and value is None:
                raise ServiceError("Managed record disappeared during inspection; retry status")
            return value
        except _RecordReplaced:  # noqa: PERF203 - retry only a proven replacement race
            if attempt == 2:
                raise
    raise AssertionError("Unreachable record retry")


def _write_json(path: Path, value: Mapping[str, Any]) -> None:
    _private_dir(path.parent)
    if path.is_symlink():
        raise ServiceError("Managed records must not be symbolic links")
    fd, temporary = tempfile.mkstemp(prefix=".service-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            Path(temporary).unlink()


def _run(
    argv: Sequence[str], *, timeout: float = 5, env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed OS utilities and validated argument arrays
        list(argv),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        env=env,
    )


def process_birth(pid: int) -> str | None:
    """Return a process birth identity; unreadable is an error, not absence."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.OpenProcess.restype = wintypes.HANDLE
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            if ctypes.get_last_error() == 87:
                return None
            raise ServiceError("Cannot inspect the recorded Windows process")
        try:
            kernel.GetProcessTimes.argtypes = (
                wintypes.HANDLE,
                ctypes.POINTER(wintypes.FILETIME),
                ctypes.POINTER(wintypes.FILETIME),
                ctypes.POINTER(wintypes.FILETIME),
                ctypes.POINTER(wintypes.FILETIME),
            )
            kernel.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
                raise ServiceError("Cannot inspect the recorded Windows process state")
            if code.value != 259:
                return None
            created, exited, user, system = (wintypes.FILETIME() for _ in range(4))
            if not kernel.GetProcessTimes(
                handle,
                ctypes.byref(created),
                ctypes.byref(exited),
                ctypes.byref(user),
                ctypes.byref(system),
            ):
                raise ServiceError("Cannot determine the recorded Windows process birth")
            return f"windows:{(created.dwHighDateTime << 32) | created.dwLowDateTime}"
        finally:
            kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError as exc:
        raise ServiceError("Cannot inspect the recorded process") from exc
    if sys.platform.startswith("linux"):
        try:
            parts = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
            if parts[0] in ("Z", "X"):
                return None
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            return f"linux:{boot}:{parts[19]}"
        except (FileNotFoundError, ProcessLookupError) as exc:
            # A process reaped after opening /proc/<pid>/stat can yield ESRCH
            # on read. Confirm absence; an unreadable live/reused PID is unknown.
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return None
            raise ServiceError("Cannot determine the live recorded process birth") from exc
        except (OSError, IndexError) as exc:
            raise ServiceError("Cannot determine the recorded process birth") from exc
    ps = shutil.which("ps")
    if not ps:
        raise ServiceError("Process birth inspection requires ps on this platform")
    result = _run(
        [ps, "-ww", "-p", str(pid), "-o", "lstart=", "-o", "stat="],
        env={"LC_ALL": "C", "TZ": "UTC"},
    )
    if result.returncode != 0 or not result.stdout.strip():
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return None
        raise ServiceError("Cannot determine the live recorded process birth")
    line = result.stdout.strip()
    if line[24:].strip().startswith("Z"):
        return None
    return "posix:" + line[:24]


def _has_marker(pid: int, token: str) -> bool:
    marker = "--_service-token=" + token
    if sys.platform.startswith("linux"):
        try:
            args = Path(f"/proc/{pid}/cmdline").read_bytes().rstrip(b"\0").split(b"\0")
            return bool(args and args[-1] == marker.encode())
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise ServiceError("Cannot verify the recorded process command") from exc
    if sys.platform == "win32":
        powershell = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
        if not powershell:
            raise ServiceError("Windows ownership inspection requires PowerShell")
        command = (
            f'$line=(Get-CimInstance Win32_Process -Filter "ProcessId={pid}").CommandLine;'
            "[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes([string]$line))"
        )
        result = _run([powershell, "-NoProfile", "-NonInteractive", "-Command", command])
        if result.returncode != 0 or not result.stdout.strip():
            raise ServiceError("Cannot verify the recorded Windows process command")
        import ctypes
        from ctypes import wintypes

        try:
            text = base64.b64decode(result.stdout.strip(), validate=True).decode("utf-16-le")
        except (ValueError, UnicodeError) as exc:
            raise ServiceError("Cannot decode the recorded Windows process command") from exc
        shell = ctypes.WinDLL("shell32", use_last_error=True)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        shell.CommandLineToArgvW.argtypes = (wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int))
        shell.CommandLineToArgvW.restype = ctypes.POINTER(wintypes.LPWSTR)
        count = ctypes.c_int()
        values = shell.CommandLineToArgvW(text, ctypes.byref(count))
        if not values:
            raise ServiceError("Cannot parse the recorded Windows argument boundaries")
        try:
            return bool(count.value and values[count.value - 1] == marker)
        finally:
            kernel.LocalFree.argtypes = (wintypes.HLOCAL,)
            kernel.LocalFree(values)
    elif sys.platform == "darwin":
        import ctypes

        library = ctypes.CDLL(None, use_errno=True)
        name = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2, owned PID
        length = ctypes.c_size_t()
        if (
            library.sysctl(name, 3, None, ctypes.byref(length), None, 0) != 0
            or not 4 <= length.value <= 1024 * 1024
        ):
            raise ServiceError("Cannot inspect the recorded macOS argument boundaries")
        buffer = ctypes.create_string_buffer(length.value)
        if library.sysctl(name, 3, buffer, ctypes.byref(length), None, 0) != 0:
            raise ServiceError("Cannot inspect the recorded macOS arguments")
        count = int.from_bytes(buffer.raw[:4], sys.byteorder)
        position = buffer.raw.find(b"\0", 4) + 1  # skip executable path and alignment padding
        while position < length.value and buffer.raw[position] == 0:
            position += 1
        args = []
        for _ in range(count):
            end = buffer.raw.find(b"\0", position)
            if end < position:
                raise ServiceError("The recorded macOS argument vector is incomplete")
            args.append(buffer.raw[position:end])
            position = end + 1
        # Environment bytes after argc arguments are neither decoded nor retained.
        return bool(args and args[-1] == marker.encode())
    else:
        ps = shutil.which("ps")
        if not ps:
            raise ServiceError("Process ownership inspection requires ps")
        result = _run(
            [ps, "-ww", "-p", str(pid), "-o", "command="], env={"LC_ALL": "C", "TZ": "UTC"}
        )
        if result.returncode != 0 or not result.stdout.strip():
            raise ServiceError("Cannot verify the recorded process command")
        return result.stdout.rstrip().endswith(" " + marker)


def _signal_process(pid: int, number: int, birth: str, token: str | None = None) -> None:
    """Recheck identity immediately before signalling, using pidfd where available."""
    if hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal"):
        try:
            descriptor = os.pidfd_open(pid)
        except ProcessLookupError:
            return
        except OSError as exc:
            if exc.errno not in (errno.ENOSYS, errno.ENOTSUP):
                raise
            if token is None:
                raise ServiceError(
                    "This kernel cannot signal a process with verified ownership"
                ) from exc
            if process_birth(pid) == birth and _has_marker(pid, token):
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, number)
            return
        try:
            if process_birth(pid) == birth and (token is None or _has_marker(pid, token)):
                try:
                    signal.pidfd_send_signal(descriptor, number)
                except ProcessLookupError:
                    return
                except OSError as exc:
                    if exc.errno not in (errno.ENOSYS, errno.ENOTSUP):
                        raise
                    if token is None:
                        raise ServiceError(
                            "This kernel cannot signal a process with verified ownership"
                        ) from exc
                    if process_birth(pid) == birth and _has_marker(pid, token):
                        with contextlib.suppress(ProcessLookupError):
                            os.kill(pid, number)
        finally:
            os.close(descriptor)
    elif sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.OpenProcess.restype = wintypes.HANDLE
        handle = kernel.OpenProcess(0x1001, False, pid)
        if not handle:
            if ctypes.get_last_error() == 87:
                return
            raise ServiceError("Cannot open the owned Windows process for termination")
        try:
            kernel.GetProcessTimes.argtypes = (
                wintypes.HANDLE,
                ctypes.POINTER(wintypes.FILETIME),
                ctypes.POINTER(wintypes.FILETIME),
                ctypes.POINTER(wintypes.FILETIME),
                ctypes.POINTER(wintypes.FILETIME),
            )
            created, exited, user, system = (wintypes.FILETIME() for _ in range(4))
            if not kernel.GetProcessTimes(
                handle,
                ctypes.byref(created),
                ctypes.byref(exited),
                ctypes.byref(user),
                ctypes.byref(system),
            ):
                raise ServiceError("Cannot verify the owned Windows process before termination")
            current = f"windows:{(created.dwHighDateTime << 32) | created.dwLowDateTime}"
            if current == birth:
                kernel.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
                if not kernel.TerminateProcess(handle, 0):
                    kernel.GetExitCodeProcess.argtypes = (
                        wintypes.HANDLE,
                        ctypes.POINTER(wintypes.DWORD),
                    )
                    code = wintypes.DWORD()
                    if (
                        not kernel.GetExitCodeProcess(handle, ctypes.byref(code))
                        or code.value == 259
                    ):
                        raise ServiceError("Cannot terminate the owned Windows process")
        finally:
            kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
            kernel.CloseHandle(handle)
    elif process_birth(pid) == birth and token is not None and _has_marker(pid, token):
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, number)


def _port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except OSError:
        return False


def _unit_name(port: int, token: str) -> str:
    return f"lixity-managed-{port}-{token[:16]}.service"


def _runtime_record(path: Path, port: int) -> dict[str, Any] | None:
    record = _read_json(path)
    if record is None:
        return None
    if (
        record.get("schema_version") != "lixity-service-runtime/1"
        or record.get("port") != port
        or not isinstance(record.get("token"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", record["token"])
        or record.get("backend") not in ("process", "systemd")
        or (
            record.get("pid") is not None
            and (type(record["pid"]) is not int or not 0 < record["pid"] <= 2**31 - 1)
        )
        or (record.get("birth") is not None and not isinstance(record["birth"], str))
        or (record["backend"] == "process" and record.get("unit") is not None)
        or (
            record["backend"] == "systemd"
            and record.get("unit") != _unit_name(port, record["token"])
        )
    ):
        raise ServiceError("Unrecognized managed process record; it was left unchanged")
    return record


def _locations() -> tuple[Path, Path]:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = xdg_state_home()
    state = service_state_dir(base)
    runtime_base = xdg_runtime_dir() or (state / "runtime")
    runtime = service_runtime_dir(runtime_base)
    return state, runtime


class ServiceManager:
    """Manage one port without adopting other processes or service managers."""

    def __init__(
        self,
        port: int,
        *,
        state_dir: Path | None = None,
        runtime_dir: Path | None = None,
        backend: str = "auto",
        startup_timeout: float = 15,
        stop_timeout: float = 5,
        lock_timeout: float = 3,
    ) -> None:
        if not valid_service_port(port):
            raise ServiceError(INVALID_SERVICE_PORT)
        state, runtime = _locations()
        self.port, self.backend = port, backend
        state_path, runtime_path = (
            (state_dir or state).expanduser(),
            (runtime_dir or runtime).expanduser(),
        )
        # Keep the directory itself visible to lstat; resolving it would hide a
        # configured symlink. Absolute paths remain stable across child cwd changes.
        self.state_dir, self.runtime_dir = state_path.absolute(), runtime_path.absolute()
        self.startup_timeout, self.stop_timeout, self.lock_timeout = (
            startup_timeout,
            stop_timeout,
            lock_timeout,
        )
        self.runtime_file = self.runtime_dir / f"service-{port}.json"
        self.ready_file = self.runtime_dir / f"service-{port}.ready.json"
        self.settings_file = self.state_dir / f"service-{port}.json"
        self.log_file = self.state_dir / f"service-{port}.log"
        self.work_dir = self.state_dir / f"workspace-{port}"

    def _prepare_storage(self) -> None:
        """Prepare private storage only for an explicit lifecycle write."""
        _private_dir(self.state_dir)
        _private_dir(self.runtime_dir)

    def _inspect_status(self, overrides: Mapping[str, Any]) -> dict[str, Any]:
        """Read a stable observation without acquiring the lifecycle writer lock."""
        directories = (self.state_dir, self.runtime_dir)
        records = (self.settings_file, self.runtime_file, self.ready_file)
        storage = tuple(_inspect_dir(path) for path in directories)
        observed: tuple[os.stat_result | None, ...] | None = None
        for attempt in range(3):
            try:
                if storage != tuple(_inspect_dir(path) for path in directories):
                    raise ServiceError("Managed state directories changed during inspection; retry status")
                before = tuple(_metadata(path) for path in records)
                if observed is not None:
                    # A fresh atomic revision is acceptable on a retry. Lost or
                    # edited evidence from an earlier observation remains unknown.
                    _check_record_changes(observed, before)
                observed = before
                saved = self._settings()
                settings = resolve_settings(self.port, overrides, saved)
                result = self._status(saved or settings)
                if storage != tuple(_inspect_dir(path) for path in directories):
                    raise ServiceError("Managed state directories changed during inspection; retry status")
                after = tuple(_metadata(path) for path in records)
                replaced = _check_record_changes(before, after)
                observed = after
                if replaced:
                    raise _RecordReplaced("Managed records changed during inspection; retry status")
                return result
            except _RecordReplaced:  # noqa: PERF203 - bounded snapshot retry
                if attempt == 2:
                    raise
        raise AssertionError("Unreachable inspection retry")

    @contextlib.contextmanager
    def _locked(self) -> Iterator[None]:
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(self.runtime_dir / f"service-{self.port}.lock", flags, 0o600)
        deadline = time.monotonic() + self.lock_timeout
        try:
            if sys.platform == "win32" and os.fstat(descriptor).st_size == 0:
                os.write(descriptor, b"0")
            while True:
                try:
                    if sys.platform == "win32":
                        import msvcrt

                        os.lseek(descriptor, 0, os.SEEK_SET)
                        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl

                        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError as exc:
                    if time.monotonic() >= deadline:
                        raise ServiceError(
                            "Another lifecycle operation is busy; retry shortly", "busy"
                        ) from exc
                    time.sleep(0.05)
            yield
        finally:
            if sys.platform == "win32":
                with contextlib.suppress(OSError):
                    os.lseek(descriptor, 0, os.SEEK_SET)
                    msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def _settings(self) -> dict[str, Any] | None:
        stored = _read_json(self.settings_file)
        if stored is None:
            return None
        if stored.get("schema_version") != "lixity-service-settings/1" or not isinstance(
            stored.get("settings"), dict
        ):
            raise ServiceError("Unrecognized launch settings; they were left unchanged")
        settings = stored["settings"]
        if (
            settings.get("port") != self.port
            or settings.get("host") not in ("127.0.0.1", "localhost")
            or set(settings) - {"port", "host", "project", *_OPTIONS}
        ):
            raise ServiceError("Invalid saved launch settings; they were left unchanged")
        if any(
            settings.get(key) is not None and not isinstance(settings[key], str)
            for key in ("project", "language", "title", "research_project", "fdr_method")
        ):
            raise ServiceError("Invalid saved launch setting types; they were left unchanged")
        _validate_settings(settings)
        return dict(settings)

    def _unit_pid(self, record: Mapping[str, Any]) -> int:
        executable = shutil.which("systemctl")
        if not executable:
            raise ServiceError("The recorded user-service backend is unavailable")
        result = _run(
            [executable, "--user", "show", str(record["unit"]), "--property=MainPID", "--value"]
        )
        if result.returncode != 0:
            raise ServiceError("Cannot inspect the recorded user service")
        return int(result.stdout.strip() or "0")

    def _unit_has_no_child(self, record: Mapping[str, Any]) -> bool:
        executable = shutil.which("systemctl")
        if not executable:
            raise ServiceError("The recorded user-service backend is unavailable")
        result = _run(
            [
                executable,
                "--user",
                "show",
                str(record["unit"]),
                "--property=MainPID",
                "--property=LoadState",
                "--property=ActiveState",
            ]
        )
        if result.returncode != 0:
            raise ServiceError(
                "Cannot determine whether the pending user service still owns a child"
            )
        values = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
        return bool(
            values.get("MainPID") == "0"
            and (
                values.get("LoadState") == "not-found"
                or values.get("ActiveState") in ("inactive", "failed")
            )
        )

    def _owned(self, record: Mapping[str, Any]) -> bool:
        pid, birth = record.get("pid"), record.get("birth")
        if not pid or not birth or process_birth(pid) != birth:
            return False
        if not _has_marker(pid, str(record["token"])):
            return False
        return bool(record["backend"] != "systemd" or self._unit_pid(record) == pid)

    def _result(
        self,
        state: str,
        settings: Mapping[str, Any],
        record: Mapping[str, Any] | None = None,
        *,
        ok: bool = False,
        message: str = "",
    ) -> dict[str, Any]:
        return {
            "schema_version": "lixity-service-local/1",
            "ok": ok,
            "state": state,
            "url": f"http://{settings['host']}:{self.port}/",
            "pid": record.get("pid") if record else None,
            "backend": record.get("backend") if record else None,
            "installed_version": __version__,
            "running_version": _reported_version(record.get("version"))
            if record and state in ("running", "starting")
            else None,
            "running_package_sha256": _reported_digest(record.get("package_sha256"))
            if record and state == "running"
            else None,
            "startup_project": record.get("startup_project") if record and state == "running" else None,
            "log": str(self.log_file),
            "message": message,
        }

    def _status(
        self, settings: Mapping[str, Any], *, expected_token: str | None = None
    ) -> dict[str, Any]:
        record = _runtime_record(self.runtime_file, self.port)
        if expected_token is not None and (record is None or record["token"] != expected_token):
            return self._result(
                "stopped",
                settings,
                message="This launch was superseded by another lifecycle operation",
            )
        pending = bool(
            record
            and (
                record.get("pid") is None
                or (record.get("birth") is None and process_birth(record["pid"]) is not None)
            )
        )
        if (
            pending
            and record
            and record["backend"] == "systemd"
            and self._unit_has_no_child(record)
        ):
            pending = False
        if pending:
            return self._result(
                "starting",
                settings,
                record,
                message="Launch is awaiting ownership registration; its record was retained",
            )
        if record and self._owned(record):
            ready = _read_json(self.ready_file)
            listening = bool(
                ready
                and ready.get("schema_version") == _READY_SCHEMA
                and ready.get("token") == record["token"]
                and ready.get("pid") == record["pid"]
                and ready.get("birth") == record["birth"]
                and _port_open(str(settings["host"]), self.port)
            )
            state = "running" if listening else "starting"
            # The launch record belongs to the controller. Only the owned
            # child's readiness record identifies the package actually loaded.
            if listening and ready is not None:
                record = {**record, "version": ready.get("version"), "package_sha256": ready.get("package_sha256"),
                          "startup_project": ready.get("startup_project")}
            return self._result(
                state,
                settings,
                record,
                ok=listening,
                message="Lixity is running"
                if listening
                else "Owned Lixity process is still starting",
            )
        if _port_open(str(settings["host"]), self.port):
            return self._result(
                "busy",
                settings,
                message="Port is occupied by an unmanaged process; it will not be stopped",
            )
        return self._result("stopped", settings, message="Lixity is stopped")

    def _remove_ready(self, token: str) -> None:
        ready = _read_json(self.ready_file)
        if (
            ready
            and ready.get("schema_version") == _READY_SCHEMA
            and ready.get("token") == token
        ):
            self.ready_file.unlink()

    def _stop(self, settings: Mapping[str, Any]) -> dict[str, Any]:
        record = _runtime_record(self.runtime_file, self.port)
        if not record or not self._owned(record):
            result = self._status(settings)
            if result["state"] == "stopped":
                if record:
                    self._remove_ready(str(record["token"]))
                    self.runtime_file.unlink()
                elif self.ready_file.exists():
                    ready = _read_json(self.ready_file)
                    if (
                        isinstance(ready, dict)
                        and ready.get("schema_version") == _READY_SCHEMA
                        and ready.get("port") == self.port
                        and ready.get("pid") is not None
                        and ready.get("birth") is not None
                        and process_birth(int(ready["pid"])) != str(ready["birth"])
                        and not _port_open(str(settings.get("host", "127.0.0.1")), self.port)
                    ):
                        self.ready_file.unlink()
                result["ok"] = True
            return result
        pid, birth = int(record["pid"]), str(record["birth"])
        if record["backend"] == "systemd":
            executable = shutil.which("systemctl")
            if (
                not executable
                or _run([executable, "--user", "stop", str(record["unit"])], timeout=10).returncode
            ):
                raise ServiceError("Could not stop the owned user service")
        else:
            _signal_process(
                pid,
                signal.SIGTERM if os.name == "nt" else signal.SIGINT,
                birth,
                str(record["token"]),
            )
        deadline = time.monotonic() + self.stop_timeout
        while process_birth(pid) == birth and time.monotonic() < deadline:
            time.sleep(0.05)
        if process_birth(pid) == birth:
            if record["backend"] == "systemd":
                raise ServiceError("The owned user service has not stopped")
            _signal_process(
                pid,
                signal.SIGTERM if os.name == "nt" else signal.SIGKILL,
                birth,
                str(record["token"]),
            )
            time.sleep(0.1)
        if process_birth(pid) == birth:
            raise ServiceError("The owned process has not stopped")
        child = _CHILDREN.get(pid)
        if child is not None:
            child.wait(timeout=2)
        port_deadline = time.monotonic() + 2.0
        while _port_open(str(settings.get("host", "127.0.0.1")), self.port) and time.monotonic() < port_deadline:
            time.sleep(0.05)
        self._remove_ready(str(record["token"]))
        self.runtime_file.unlink()
        log_event(logger, "service_lifecycle", stage="stopped", port=self.port, pid=pid)
        return self._result("stopped", settings, ok=True, message="Owned Lixity process stopped")

    def _systemd_available(self) -> bool:
        executable, runner = shutil.which("systemctl"), shutil.which("systemd-run")
        return bool(
            sys.platform.startswith("linux")
            and executable
            and runner
            and _run([executable, "--user", "is-active", "default.target"]).returncode == 0
            and "--expand-environment" in _run([runner, "--help"]).stdout
        )

    def _start(self, settings: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
        status = self._status(self._settings() or settings)
        if status["state"] in ("running", "starting", "busy"):
            running_version = status.get("running_version")
            if (
                status["state"] in ("running", "starting")
                and running_version
                and running_version != __version__
            ):
                warning = (
                    f"Running Lixity service version {running_version} differs from installed "
                    f"version {__version__}; run 'lixity service restart --port {self.port}' "
                    "to use this installation"
                )
                status = {
                    **status,
                    "warning": warning,
                    "message": f"{status['message']} ({warning})",
                }
                log_event(
                    logger,
                    "service_version_mismatch",
                    level=logging.WARNING,
                    running_version=running_version,
                    installed_version=__version__,
                )
            return status, None
        previous = _runtime_record(self.runtime_file, self.port)
        if previous:
            self._remove_ready(str(previous["token"]))
        elif self.ready_file.exists():
            ready = _read_json(self.ready_file)
            if (
                isinstance(ready, dict)
                and ready.get("schema_version") == _READY_SCHEMA
                and ready.get("port") == self.port
                and ready.get("pid") is not None
                and ready.get("birth") is not None
                and process_birth(int(ready["pid"])) != str(ready["birth"])
                and not _port_open(str(settings.get("host", "127.0.0.1")), self.port)
            ):
                self.ready_file.unlink()
            else:
                raise ServiceError(
                    "Orphan readiness record was left unchanged; inspect it before starting"
                )
        token = secrets.token_hex(32)
        use_systemd = self.backend != "process" and self._systemd_available()
        if self.backend == "systemd" and not use_systemd:
            raise ServiceError("No usable systemd user manager is available")
        backend = "systemd" if use_systemd else "process"
        record: dict[str, Any] = {
            "schema_version": "lixity-service-runtime/1",
            "port": self.port,
            "token": token,
            "pid": None,
            "birth": None,
            "backend": backend,
            "unit": _unit_name(self.port, token) if use_systemd else None,
            "ready": False,
            "version": __version__,
        }
        _private_dir(self.work_dir)
        if self.log_file.exists() and self._settings() is None:
            raise ServiceError("An unrecognized existing log was left unchanged")
        _write_json(
            self.settings_file,
            {"schema_version": "lixity-service-settings/1", "settings": settings},
        )
        _write_json(self.runtime_file, record)
        argv = worker_argv(settings, token)
        package_parent = str(Path(__file__).resolve().parent.parent)
        inherited = [
            str(Path(part).expanduser().resolve())
            for part in os.environ.get("PYTHONPATH", "").split(os.pathsep)
            if part
        ]
        python_path = os.pathsep.join([package_parent, *inherited])
        environment = {
            **os.environ,
            "LIXITY_SERVICE_RECORD": str(self.runtime_file),
            "PYTHONUNBUFFERED": "1",
            "PYTHONPATH": python_path,
        }
        rotate_service_log(self.log_file)
        log_fd = os.open(
            self.log_file,
            os.O_CREAT | os.O_WRONLY | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        if use_systemd:
            os.close(log_fd)
            executable = shutil.which("systemd-run")
            if executable is None:
                raise ServiceError("The systemd-run executable disappeared before launch")
            command = [
                executable,
                "--user",
                "--quiet",
                "--collect",
                "--unit=" + str(record["unit"]),
                "--property=Type=exec",
                "--property=KillMode=control-group",
                "--property=Restart=no",
                "--expand-environment=no",
                "--property=StandardOutput=append:" + str(self.log_file),
                "--property=StandardError=append:" + str(self.log_file),
                "--working-directory=" + str(self.work_dir),
                "--setenv=LIXITY_SERVICE_RECORD=" + str(self.runtime_file),
                "--setenv=PYTHONUNBUFFERED=1",
                "--setenv=PYTHONPATH=" + python_path,
            ]
            # Pass app environment by name; never serialize its values or place
            # OCR configuration/credentials in command-line arguments or records.
            command.extend(
                "--setenv=" + key
                for key in os.environ
                if key.startswith("LIXITY_") and key != "LIXITY_SERVICE_RECORD"
            )
            command.extend(["--", *argv])
            if _run(command, timeout=10).returncode:
                latest = _runtime_record(self.runtime_file, self.port)
                if latest and latest["token"] == token and self._unit_has_no_child(latest):
                    self._remove_ready(token)
                    self.runtime_file.unlink()
                raise ServiceError(
                    "The managed user service failed to start; inspect the service log"
                )
            pid = self._unit_pid(record)
        else:
            try:
                log_stream = os.fdopen(log_fd, "ab")
            except BaseException:
                os.close(log_fd)
                raise
            with log_stream as log:
                options: dict[str, Any] = {"start_new_session": True}
                if sys.platform == "win32":
                    options = {
                        "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP
                        | subprocess.DETACHED_PROCESS
                    }
                try:
                    child = subprocess.Popen(  # noqa: S603 - current interpreter and validated argument array
                        argv,
                        cwd=self.work_dir,
                        env=environment,
                        stdin=subprocess.DEVNULL,
                        stdout=log,
                        stderr=log,
                        **options,
                    )
                except (OSError, ValueError):
                    # Popen did not return a child: this is positively known
                    # failure, unlike an interrupted or timed-out publication.
                    pending = _runtime_record(self.runtime_file, self.port)
                    if pending and pending["token"] == token and pending.get("pid") is None:
                        self.runtime_file.unlink()
                    raise
            pid = child.pid
            _CHILDREN[pid] = child

            def reap() -> None:
                child.wait()
                _CHILDREN.pop(pid, None)

            threading.Thread(target=reap, daemon=True).start()
        if pid:
            birth = process_birth(pid)
            latest = _runtime_record(self.runtime_file, self.port)
            if latest and latest["token"] == token:
                latest.update(pid=pid, birth=birth)
                _write_json(self.runtime_file, latest)
        log_event(logger, "service_lifecycle", stage="start", port=self.port, backend=record.get("backend", "process"), pid=pid)
        return self._result("starting", settings, record, message="Lixity is starting"), token

    def log_backups(self) -> int:
        """Count rotated backup files beside the active service log."""
        return sum(
            1 for index in range(1, 4) if self.log_file.with_name(f"{self.log_file.name}.{index}").is_file()
        )

    def read_logs(self, *, lines: int = _DEFAULT_LOG_LINES) -> dict[str, Any]:
        """Read a bounded tail of the service log without mutating storage."""
        if type(lines) is not int or lines < 1:
            raise ValueError("--lines must be a positive integer")
        limit = min(lines, _MAX_LOG_LINES)
        backups = self.log_backups()
        try:
            stat = self.log_file.stat()
        except FileNotFoundError:
            return {
                "schema_version": LOGS_SCHEMA,
                "ok": True,
                "port": self.port,
                "exists": False,
                "bytes": 0,
                "backups": backups,
                "lines": [],
                "truncated": False,
                "message": "No service log found for this port yet",
            }
        size = stat.st_size
        byte_truncated = size > _MAX_LOG_TAIL_BYTES
        with self.log_file.open("rb") as handle:
            if byte_truncated:
                handle.seek(size - _MAX_LOG_TAIL_BYTES)
            chunk = handle.read(_MAX_LOG_TAIL_BYTES)
        text = chunk.decode("utf-8", errors="replace")
        all_lines = text.splitlines()
        if byte_truncated and all_lines:
            all_lines = all_lines[1:]
        truncated = byte_truncated or len(all_lines) > limit
        tail = all_lines[-limit:] if all_lines else []
        return {
            "schema_version": LOGS_SCHEMA,
            "ok": True,
            "port": self.port,
            "exists": True,
            "bytes": size,
            "backups": backups,
            "lines": tail,
            "truncated": truncated,
            "message": f"Showing {len(tail)} log line(s)",
        }

    def control(self, action: str, overrides: Mapping[str, Any]) -> dict[str, Any]:
        settings: dict[str, Any] = {"port": self.port, "host": "127.0.0.1", "project": None}
        try:
            if action not in ("start", "stop", "restart", "status", "logs"):
                raise ServiceError("Unknown lifecycle action")
            if action == "status":
                return self._inspect_status(overrides)
            if action == "logs":
                raw_lines = overrides.get("lines", _DEFAULT_LOG_LINES)
                return self.read_logs(lines=_DEFAULT_LOG_LINES if raw_lines is None else int(raw_lines))
            self._prepare_storage()
            with self._locked():
                saved = self._settings()
                settings = resolve_settings(
                    self.port, overrides, saved if action != "start" else None
                )
                if action == "stop":
                    return self._stop(saved or settings)
                _validate_startup_selection(settings)
                if action == "restart":
                    stopped = self._stop(saved or settings)
                    if not stopped["ok"]:
                        return stopped
                result, token = self._start(settings)
            if token is None:
                if result["state"] == "running" and overrides.get("open_browser"):
                    webbrowser.open(str(result["url"]))
                return result
            deadline = time.monotonic() + self.startup_timeout
            while time.monotonic() < deadline:
                result = self._status(settings, expected_token=token)
                if result["state"] != "starting":
                    break
                time.sleep(0.1)
            if result["state"] == "running" and settings.get("open_browser"):
                webbrowser.open(str(result["url"]))
            if result["state"] == "stopped" and "superseded" not in result["message"]:
                result["message"] = "Managed server exited during startup; inspect the service log"
            return result
        except (ServiceError, OSError, ValueError, subprocess.SubprocessError) as exc:
            return self._result(
                exc.state if isinstance(exc, ServiceError) else "unknown",
                settings,
                message=str(exc),
            )


class ManagedServe:
    """Private child-side registration, readiness and signal setup."""

    def __init__(self, token: str, port: int) -> None:
        path = os.environ.get("LIXITY_SERVICE_RECORD")
        if not path:
            raise ServiceError("Managed launch record is missing")
        self.path, self.token, self.port = Path(path), token, port
        record = _runtime_record(self.path, port)
        if not record or record["token"] != token:
            raise ServiceError("Managed launch token does not match its private record")
        self.pid = os.getpid()
        self.birth = process_birth(self.pid)
        record.update(pid=self.pid, birth=self.birth)
        _write_json(self.path, record)
        if os.name != "nt":
            signal.signal(signal.SIGINT, signal.default_int_handler)
            signal.signal(signal.SIGTERM, signal.default_int_handler)

    def ready(self, *, startup_project: bool | None = None) -> None:
        record = _runtime_record(self.path, self.port)
        if record and record["token"] == self.token:
            path = self.path.with_name(f"service-{self.port}.ready.json")
            old = _read_json(path)
            if old and (
                old.get("schema_version") != _READY_SCHEMA
                or old.get("token") != self.token
            ):
                raise ServiceError("Unrecognized readiness file was left unchanged")
            _write_json(
                path,
                {
                    "schema_version": _READY_SCHEMA,
                    "port": self.port,
                    "token": self.token,
                    "pid": self.pid,
                    "birth": self.birth,
                    "version": __version__,
                    "package_sha256": package_sha256(),
                    "startup_project": startup_project,
                },
            )

    def close(self) -> None:
        ready_path = self.path.with_name(f"service-{self.port}.ready.json")
        with contextlib.suppress(ServiceError, OSError):
            ready = _read_json(ready_path)
            if ready and ready.get("token") == self.token and ready.get("pid") == self.pid:
                ready_path.unlink()


def _reported_version(version: object) -> str | None:
    if not isinstance(version, str) or len(version) > 100 or not re.fullmatch(
        r"[0-9]+(?:\.[0-9]+)*(?:(?:a|b|rc|\.dev|\.post)[0-9]+)*"
        r"(?:\+[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*)?", version
    ):
        return None
    return version


def _reported_digest(value: object) -> str | None:
    return value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) else None


def _status_data(
    result: Mapping[str, Any], port: int | None, *, include_package: bool = False
) -> dict[str, Any]:
    """Project one observation without exposing storage, launch settings or errors."""
    state = result.get("state")
    if state not in _STATUS_MESSAGES:
        state = "unknown"
    known = state != "unknown"
    port = port if valid_service_port(port) else None
    url = result.get("url")
    if port is None or url not in (f"http://127.0.0.1:{port}/", f"http://localhost:{port}/"):
        url = None
    pid, backend, version = (
        result.get("pid"), result.get("backend"), result.get("running_version")
    )
    if state not in ("running", "starting"):
        pid = backend = version = None
    if type(pid) is not int or not 0 < pid <= 2**31 - 1:
        pid = None
    if backend not in ("process", "systemd"):
        backend = None
    version = _reported_version(version)
    status = {
        "schema_version": STATUS_SCHEMA,
        "ok": known,
        "running": state == "running" if known else None,
        "state": state,
        "port": port,
        "url": url,
        "pid": pid,
        "backend": backend,
        "installed_version": __version__,
        "running_version": version,
        "message": _STATUS_MESSAGES[state],
    }
    if include_package:
        startup = result.get("startup_project")
        status["startup_project"] = startup if state == "running" and isinstance(startup, bool) else None
        status["running_package_sha256"] = (
            _reported_digest(result.get("running_package_sha256")) if state == "running" else None
        )
    return status


def service_log_summary(port: int) -> dict[str, int | None]:
    """Return non-PII size and rotated backup count for the port's service log."""
    if not valid_service_port(port):
        return {"log_bytes": None, "log_backups": 0}
    try:
        manager = ServiceManager(port)
        backups = manager.log_backups()
        try:
            log_bytes: int | None = manager.log_file.stat().st_size
        except OSError:
            log_bytes = None
        return {"log_bytes": log_bytes, "log_backups": backups}
    except (ServiceError, OSError, ValueError):
        return {"log_bytes": None, "log_backups": 0}


def service_status(port: int, *, include_package: bool = False) -> dict[str, Any]:
    """Inspect the owned instance once, without creating storage or reading projects.

    ``ok`` describes a known observation; ``running`` means the owned instance is
    ready. Unknown or unreadable state stays unknown rather than becoming stopped.
    """
    result: dict[str, Any] = {}
    with contextlib.suppress(ServiceError, OSError, ValueError, RuntimeError):
        result = ServiceManager(port).control("status", {})
    return _status_data(result, port, include_package=include_package)


def run(args: argparse.Namespace) -> int:
    """Print a lifecycle result without interpreting project/source text."""
    port: int | None = None
    try:
        port = (
            args.port
            if args.port is not None
            else parse_port_env()
        )
        manager = ServiceManager(port, backend=args.backend)
        if args.action == "logs":
            result = manager.read_logs(lines=getattr(args, "lines", _DEFAULT_LOG_LINES))
        else:
            choices = {
                key: getattr(args, key, None) for key in ("host", "project", "no_project", *_OPTIONS)
            }
            result = manager.control(args.action, choices)
    except (ServiceError, OSError, ValueError, RuntimeError) as exc:
        result = {
            "schema_version": LOGS_SCHEMA if args.action == "logs" else "lixity-service-local/1",
            "ok": False,
            "state": "unknown",
            "message": str(exc),
        }
    if args.action == "logs":
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        elif not result["ok"] or not result.get("exists") or not result.get("lines"):
            print(f"[--] {result['message']}")
        else:
            for line in result["lines"]:
                print(line)
        return 0 if result["ok"] else 1
    if args.json and args.action == "status":
        result = _status_data(result, port)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["ok"] else 1
    if args.json:
        result.pop("running_package_sha256", None)
        print(json.dumps(result, ensure_ascii=False))
    else:
        prefix = "[OK]" if result["ok"] else "[--]"
        print(
            f"{prefix} {result['message']}" + (f" → {result['url']}" if result.get("url") else "")
        )
        if args.action == "status" and result["state"] in ("running", "starting"):
            version = _status_data(result, port)["running_version"]
            print(f"Running version: {version or 'Unavailable'}")
        if result.get("log") and args.action in ("start", "restart"):
            print(f"Log: {result['log']}")
    return 0 if result["ok"] else 1
