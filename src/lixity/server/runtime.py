"""Server lifecycle: bind checks, project resolution and shutdown."""

from __future__ import annotations

import errno
import json
import os
import socket
import sys
import threading
import time
import webbrowser
from collections.abc import Callable, Mapping
from http.server import ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from typing import Any

from ..log import configure as configure_logging
from ..log import get_logger
from ..style_fingerprint import FingerprintThresholds
from ..workspace import resolve_project_target
from .constants import DEFAULT_HOST, DEFAULT_PORT
from .desktop import DesktopSession
from .handler import LixityServerHandler
from .workspaces import WorkspaceRegistry


class _LoopbackHTTPServer(ThreadingHTTPServer):
    """Bind the validated local address without an unnecessary reverse-DNS lookup."""

    allow_reuse_address = True
    daemon_threads = True
    workspaces: WorkspaceRegistry
    desktop_session: DesktopSession | None = None

    def get_request(self) -> tuple[socket.socket, Any]:
        request, client_address = super().get_request()
        request.settimeout(15.0)
        return request, client_address

    def server_close(self) -> None:
        manager = getattr(self, "speech_jobs", None)
        if manager is not None:
            manager.close()
        try:
            from ..speech_pokka import close_pokka_worker
            from ..speech_providers import close_zonos_worker

            close_zonos_worker()
            close_pokka_worker()
        except Exception:  # noqa: BLE001 - optional teardown must not prevent socket cleanup
            get_logger("server").warning("Speech worker shutdown could not be confirmed")
        finally:
            super().server_close()

    def server_bind(self) -> None:
        host = self.server_address[0]
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            # On Windows, REUSEADDR can share an active listener's port.
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        TCPServer.server_bind(self)
        self.server_name = str(host)
        self.server_port = self.server_address[1]


def run_server(
    target_path: str | None = None,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    language: str = "en",
    title: str | None = None,
    no_project: bool = False,
    thresholds: FingerprintThresholds | None = None,
    open_browser: bool = False,
    research_dir: str | None = None,
    project_open_overrides: Mapping[str, Any] | None = None,
    announce: bool = False,
    debug: bool = False,
    on_ready: Callable[[], None] | None = None,
    desktop_session: DesktopSession | None = None,
) -> None:
    """Runs the Lixity dashboard development server on loopback."""
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("Only loopback addresses (127.0.0.1, localhost) are permitted")

    # Probe whether an explicit port is already occupied before doing setup work.
    # Port 0 requests an OS-assigned ephemeral loopback port.
    if port != 0:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as _probe:
            _probe.settimeout(0.5)
            _in_use = _probe.connect_ex((host, port)) == 0
        if _in_use:
            raise RuntimeError(
                f"Port {port} is already in use.\n"
                f"      If Lixity is already running, open http://{host}:{port}/ in your browser.\n"
                f"      To start on a different port:  lixity serve --port <PORT>\n"
                f"      To stop an existing instance:  kill $(lsof -ti :{port})  # macOS/Linux\n"
                f"                                     Stop-Process -Id (Get-NetTCPConnection -LocalPort {port}).OwningProcess  # Windows"
            )

    from ..env import debug_enabled

    is_debug = bool(debug or debug_enabled())
    configure_logging(level="DEBUG" if is_debug else None)
    source_input: str | None = None
    workspace_root: str = os.getcwd()
    exports_dir: str = os.path.join(workspace_root, "exports")

    if not no_project:
        selector = target_path if target_path else workspace_root
        target = resolve_project_target(selector, empty="allow")
        source_input = target.manuscript
        workspace_root = target.root
        exports_dir = os.path.join(workspace_root, "exports")

    if not no_project:
        os.makedirs(exports_dir, exist_ok=True)

    LixityServerHandler.debug = is_debug
    LixityServerHandler.source_input = source_input
    LixityServerHandler.workspace_root = workspace_root
    LixityServerHandler.project_create_base = str(Path.home() / "Lixity") if desktop_session is not None else ""
    LixityServerHandler.exports_dir = exports_dir
    LixityServerHandler.research_dir = research_dir
    LixityServerHandler.language = language
    LixityServerHandler.title = title
    overrides = dict(project_open_overrides or {})
    if project_open_overrides is None and title is not None:
        overrides["title"] = title
    LixityServerHandler.title_custom = "title" in overrides
    LixityServerHandler.project_open_overrides = overrides
    LixityServerHandler.thresholds = thresholds or FingerprintThresholds()
    workspaces = WorkspaceRegistry(LixityServerHandler)
    server = None
    for attempt in range(15):
        try:
            server = _LoopbackHTTPServer((host, port), LixityServerHandler)
            break
        except OSError as exc:
            if exc.errno == errno.EADDRINUSE and attempt < 14:
                time.sleep(0.1)
                continue
            raise
    if server is None:
        raise RuntimeError("Failed to bind local HTTP server")
    server.workspaces = workspaces
    server.desktop_session = desktop_session
    bound_port = int(getattr(server, "server_port", port))
    url = f"http://{host}:{bound_port}/"
    info = workspaces.default.dashboard_info
    debug_tag = " (debug mode active)" if is_debug else ""

    if announce and desktop_session is None:
        print(
            f"[OK] Lixity server running: {url}{debug_tag}\n"
            f"     {info.get('chapters')} chapters · {info.get('paragraphs')} paragraphs · "
            f"{info.get('artifacts')} artifacts (profile: {info.get('language')})\n"
            f"     Stop with Ctrl+C"
        )

    if open_browser and desktop_session is None:
        webbrowser.open(url)

    watchdog_stop = threading.Event()
    try:
        if desktop_session is not None:
            desktop_session.start_parent_watchdog(server.shutdown, stop_event=watchdog_stop)
            sys.stdout.write(
                json.dumps(desktop_session.ready_payload(host, bound_port), ensure_ascii=False)
                + "\n"
            )
            sys.stdout.flush()
        if on_ready is not None:
            on_ready()
        server.serve_forever()
    except KeyboardInterrupt:
        if announce and desktop_session is None:
            print("\n[OK] Lixity server stopped.")
    finally:
        watchdog_stop.set()
        server.server_close()
