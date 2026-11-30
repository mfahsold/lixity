"""Shared workspace state for the native server.

Every route group reads selected workspace state here. `refresh()` and prepared
project/settings transitions reuse `build_server_dashboard` for resolution and
`publish_dashboard` for the cached view; no route maintains another renderer.
"""

from __future__ import annotations

import email.message
import os
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from functools import partial
from pathlib import Path
from threading import Lock, RLock
from time import monotonic
from typing import TYPE_CHECKING, Any, ClassVar

from ..style_fingerprint import FingerprintThresholds
from .dashboard_shell import DashboardShell
from .pdf_context import project_settings_token
from .shell_cache import WorkspaceShellCache
from .views import build_server_dashboard, read_workspace_source

if TYPE_CHECKING:
    pass


class RefreshOutcome(str, Enum):
    """Current source availability, separate from the cached analysis identity."""

    UNKNOWN = "unknown"
    CURRENT = "current"
    REBUILT = "rebuilt"
    MISSING = "missing"
    UNREADABLE = "unreadable"
    REFRESH_FAILED = "refresh-failed"


@dataclass(frozen=True)
class DashboardRead:
    """One response snapshot captured under the workspace lock."""

    shell: DashboardShell | None
    info: dict[str, Any]
    outcome: RefreshOutcome
    source: str | None
    language: str
    workspace_wait_ms: int


class WorkspaceState:
    """Mutable workspace state shared by every route group.

    Declared here so route modules can rely on the attributes existing. Candidate
    transitions prepare a view before publishing; ordinary refresh uses the same
    builder and cache publication method.
    """

    if TYPE_CHECKING:
        # Surface supplied by BaseHTTPRequestHandler once the route mixins are
        # composed into LixityServerHandler. Declaring it keeps each route module
        # type-checkable on its own instead of importing the concrete handler.
        command: str
        path: str
        headers: email.message.Message
        rfile: Any
        wfile: Any
        connection: Any
        server: Any
        client_address: Any

        def send_response(self, code: int, message: str | None = ...) -> None: ...
        def send_header(self, keyword: str, value: str) -> None: ...
        def end_headers(self) -> None: ...
        def address_string(self) -> str: ...

    _response_status: int | None = None
    _response_bytes: int = 0
    _workspace_wait_ms: int = 0
    _workspace_dispatched: bool = False
    _workspace_selection: bool = False
    _workspace_selection_ok: bool = False

    _workspace_lock: ClassVar[RLock] = RLock()
    _dashboard_build_lock: ClassVar[Lock] = Lock()
    api_base: ClassVar[str] = "/api"
    source_input: ClassVar[str | None] = None
    workspace_root: ClassVar[str] = os.getcwd()
    project_create_base: ClassVar[str] = ""
    exports_dir: ClassVar[str] = os.path.join(workspace_root, "exports")
    research_dir: ClassVar[str | None] = None
    language: ClassVar[str] = "en"
    title: ClassVar[str | None] = None
    title_custom: ClassVar[bool] = False
    thresholds: ClassVar[FingerprintThresholds] = FingerprintThresholds()
    project_open_overrides: ClassVar[dict[str, Any]] = {}
    _shell_cache: ClassVar[WorkspaceShellCache | None] = None
    dashboard_html: ClassVar[DashboardShell] = DashboardShell()
    dashboard_info: ClassVar[dict[str, Any]] = {}
    refresh_outcome: ClassVar[RefreshOutcome] = RefreshOutcome.UNKNOWN
    _refresh_needs_validation: ClassVar[bool] = False
    _speech_generation: ClassVar[int] = 0
    debug: ClassVar[bool] = False

    @classmethod
    def get_research_root(cls) -> Path | None:
        if cls.research_dir:
            return Path(cls.research_dir)
        candidate = Path(cls.workspace_root) / "research"
        return Path(cls.workspace_root) if candidate.is_dir() else None

    @classmethod
    def get_author_project_root(cls) -> Path | None:
        """Use the selected manuscript/archive project, never the idle cwd."""
        if cls.source_input:
            return Path(cls.workspace_root).resolve()
        root = Path(cls.research_dir) if cls.research_dir else None
        return root.resolve() if root and (root / "research").is_dir() else None

    @classmethod
    def publish_dashboard(cls, html: str | bytes | DashboardShell, info: dict[str, Any]) -> None:
        """Publish an already prepared view under the caller's workspace lock."""
        shell = html if isinstance(html, DashboardShell) else DashboardShell.from_html(html)
        cls._speech_generation += 1
        if cls._shell_cache is None:
            cls.dashboard_html = shell
        else:
            cls._shell_cache.put(cls.api_base, shell)
        cls.dashboard_info = info
        cls.refresh_outcome = RefreshOutcome.REBUILT
        cls._refresh_needs_validation = False

    @classmethod
    def _dashboard_builder(
        cls, *, strict_source: bool, source_snapshot: tuple[str, str] | None = None,
        check_current: Callable[[], None] | None = None,
    ) -> Callable[[], tuple[str | bytes, dict[str, Any]]]:
        """Capture a dashboard build's selected inputs while holding the workspace lock."""
        return partial(
            build_server_dashboard,
            cls.source_input,
            language=cls.language,
            title=cls.title,
            thresholds=cls.thresholds,
            controls=True,
            api_base=cls.api_base,
            exports_dir=cls.exports_dir,
            debug=cls.debug,
            project_root=cls.get_author_project_root(),
            research_root=cls.get_research_root(),
            project_create_base=cls.project_create_base,
            strict_source=strict_source,
            source_snapshot=source_snapshot,
            check_current=check_current,
            encode_html=True,
            identity_settings_override={key: value for key, value in cls.project_open_overrides.items()
                                        if key in ("tense_model", "tense_scope")},
        )

    @classmethod
    def refresh(cls) -> None:
        """Prepare and publish the dashboard in a serialized workspace transition."""
        with cls._workspace_lock:
            try:
                html, info = cls._dashboard_builder(strict_source=False)()
            except (OSError, ValueError, RuntimeError, UserWarning):
                cls.refresh_outcome = RefreshOutcome.REFRESH_FAILED
                cls._refresh_needs_validation = True
                raise
            cls.publish_dashboard(html, info)

    @classmethod
    def _cached_shell(cls) -> DashboardShell | None:
        return cls.dashboard_html if cls._shell_cache is None else cls._shell_cache.get(cls.api_base)

    @classmethod
    def _dashboard_read(cls, workspace_wait_ms: int, shell: DashboardShell | None = None) -> DashboardRead:
        return DashboardRead(
            shell if shell is not None else cls._cached_shell(), cls.dashboard_info, cls.refresh_outcome, cls.source_input,
            cls.dashboard_info.get("language_key", cls.language), workspace_wait_ms,
        )

    @classmethod
    def dashboard_for_read(cls, *, force: bool = False) -> DashboardRead:
        """Serialize page refreshes while allowing other workspace routes to proceed."""
        with cls._dashboard_build_lock:
            lock_requested = monotonic()
            with cls._workspace_lock:
                workspace_wait = round((monotonic() - lock_requested) * 1000)
                source = cls.source_input
                root = cls.get_author_project_root()
                generation = cls._speech_generation
                rendered = cls.dashboard_info
                token = project_settings_token(root, source)
                try:
                    snapshot = read_workspace_source(source) if source else None
                except FileNotFoundError:
                    cls.refresh_outcome = RefreshOutcome.MISSING
                    if force:
                        raise
                    return cls._dashboard_read(workspace_wait)
                except OSError:
                    cls.refresh_outcome = RefreshOutcome.UNREADABLE
                    if force:
                        raise
                    return cls._dashboard_read(workspace_wait)
                rendered_digest = rendered.get("manuscript_source_sha256")
                cached = cls._cached_shell()
                if (cached is not None and not force and (snapshot is None or snapshot[1] == rendered_digest)
                        and token == rendered.get("project_settings_token", "")
                        and not cls._refresh_needs_validation):
                    cls.refresh_outcome = RefreshOutcome.CURRENT
                    return cls._dashboard_read(workspace_wait, cached)
                # The build slot must never wait on the workspace lock. Publication
                # checks the generation again under the lock after all stages finish.
                def check_current() -> None:
                    if generation != cls._speech_generation:
                        raise RuntimeError("The selected dashboard changed during the rebuild")

                build = cls._dashboard_builder(
                    strict_source=True, source_snapshot=snapshot, check_current=check_current,
                )

            try:
                html, info = build()
                shell = DashboardShell.from_html(html)
            except (OSError, ValueError, RuntimeError, UserWarning):
                with cls._workspace_lock:
                    if generation == cls._speech_generation:
                        cls.refresh_outcome = RefreshOutcome.REFRESH_FAILED
                        cls._refresh_needs_validation = True
                    if force:
                        raise
                    return cls._dashboard_read(workspace_wait)

            with cls._workspace_lock:
                if generation != cls._speech_generation:
                    if force:
                        raise RuntimeError("The selected dashboard changed during the rebuild")
                    return cls._dashboard_read(workspace_wait)  # A newer publication owns the response.
                try:
                    current = read_workspace_source(source)[1] if source else ""
                except FileNotFoundError:
                    cls.refresh_outcome = RefreshOutcome.MISSING
                    if force:
                        raise
                    return cls._dashboard_read(workspace_wait)
                except OSError:
                    cls.refresh_outcome = RefreshOutcome.UNREADABLE
                    if force:
                        raise
                    return cls._dashboard_read(workspace_wait)
                if (
                    cls.source_input != source or cls.get_author_project_root() != root
                    or current != info.get("manuscript_source_sha256")
                    or project_settings_token(root, source) != info.get("project_settings_token")
                ):
                    cls.refresh_outcome = RefreshOutcome.REFRESH_FAILED
                    cls._refresh_needs_validation = True
                    if force:
                        raise RuntimeError("The selected manuscript or settings changed during the rebuild")
                else:
                    cls.publish_dashboard(shell, info)
                    return cls._dashboard_read(workspace_wait, shell)
                return cls._dashboard_read(workspace_wait)
