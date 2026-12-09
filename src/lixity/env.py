"""Shared runtime environment and XDG directory configuration for Lixity.

Centralizes common ``LIXITY_*`` and ``XDG_*`` accessors with consistent boolean,
integer and path parsing semantics. Domain-specific variables remain with their
owners. Never reads project files or mutates process state.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TypeGuard

from .status import DEFAULT_HOST, DEFAULT_PORT

TRUE_VALUES: frozenset[str] = frozenset({"1", "true", "yes", "on"})
MIN_SERVICE_PORT = 1
MAX_SERVICE_PORT = 65535
INVALID_SERVICE_PORT = f"Service port must be an integer between {MIN_SERVICE_PORT} and {MAX_SERVICE_PORT}"


class InvalidServicePort(ValueError):
    """The selected service port cannot be used."""


def valid_service_port(port: object) -> TypeGuard[int]:
    return type(port) is int and MIN_SERVICE_PORT <= port <= MAX_SERVICE_PORT


def parse_bool_env(name: str, *, default: bool = False) -> bool:
    """Parse an environment flag with consistent truthy values."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in TRUE_VALUES


def parse_port_env(name: str = "LIXITY_PORT", *, default: int = DEFAULT_PORT) -> int:
    """Read a valid service port, reporting invalid values without echoing them."""
    raw = os.environ.get(name)
    try:
        port = int(raw) if raw else default
    except ValueError:
        raise InvalidServicePort(INVALID_SERVICE_PORT) from None
    if not valid_service_port(port):
        raise InvalidServicePort(INVALID_SERVICE_PORT)
    return port


def debug_enabled() -> bool:
    """Return whether ``LIXITY_DEBUG`` is enabled."""
    return parse_bool_env("LIXITY_DEBUG")


def log_level_name() -> str:
    """Return the normalized ``LIXITY_LOG_LEVEL`` name, or empty string if unset."""
    return os.environ.get("LIXITY_LOG_LEVEL", "").strip().upper()


def speech_log_level_name() -> str:
    """Return the normalized ``LIXITY_SPEECH_LOG_LEVEL`` name, or empty string if unset."""
    return os.environ.get("LIXITY_SPEECH_LOG_LEVEL", "").strip().upper()


def json_logging_enabled() -> bool:
    """Return whether structured JSON logging is requested via environment."""
    fmt = os.environ.get("LIXITY_LOG_FORMAT", "").strip().lower()
    return fmt == "json" or parse_bool_env("LIXITY_LOG_JSON")


DEFAULT_SLOW_REQUEST_MS = 2000


def slow_request_ms(*, default: int = DEFAULT_SLOW_REQUEST_MS) -> int:
    """Return ``LIXITY_SLOW_REQUEST_MS`` threshold in ms (0 disables slow-request warnings)."""
    raw = os.environ.get("LIXITY_SLOW_REQUEST_MS", "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= 0 else default


def service_host(default: str = DEFAULT_HOST) -> str:
    """Return ``LIXITY_HOST`` or ``default``."""
    return os.environ.get("LIXITY_HOST") or default


def service_project_dir() -> str | None:
    """Return ``LIXITY_DIR`` if set and nonempty, else ``None``."""
    return os.environ.get("LIXITY_DIR") or None


def service_state_dir(default_base: Path) -> Path:
    """Resolve the managed service state directory."""
    configured = os.environ.get("LIXITY_SERVICE_STATE_DIR")
    return Path(configured) if configured else default_base / "lixity" / "service"


def service_runtime_dir(default_base: Path) -> Path:
    """Resolve the managed service runtime directory."""
    configured = os.environ.get("LIXITY_SERVICE_RUNTIME_DIR")
    return Path(configured) if configured else default_base / "lixity-service"


def xdg_data_home() -> Path:
    """Return ``XDG_DATA_HOME`` if absolute, else ``~/.local/share``."""
    configured = os.environ.get("XDG_DATA_HOME")
    if configured and Path(configured).is_absolute():
        return Path(configured)
    return Path.home() / ".local" / "share"


def xdg_cache_home() -> Path:
    """Return ``XDG_CACHE_HOME`` if absolute, else ``~/.cache``."""
    configured = os.environ.get("XDG_CACHE_HOME")
    if configured and Path(configured).is_absolute():
        return Path(configured)
    return Path.home() / ".cache"


def xdg_state_home() -> Path:
    """Return ``XDG_STATE_HOME`` if absolute, else ``~/.local/state``."""
    configured = os.environ.get("XDG_STATE_HOME")
    if configured and Path(configured).is_absolute():
        return Path(configured)
    return Path.home() / ".local" / "state"


def xdg_runtime_dir() -> Path | None:
    """Return a usable absolute ``XDG_RUNTIME_DIR`` path, or ``None``."""
    configured = os.environ.get("XDG_RUNTIME_DIR")
    if configured and Path(configured).is_absolute():
        candidate = Path(configured)
        if candidate.is_dir() or (
            not candidate.exists() and candidate.parent.exists() and os.access(candidate.parent, os.W_OK)
        ):
            return candidate
    return None


def soundcraft_cli_path() -> str | None:
    """Return the explicitly configured ``LIXITY_SOUNDCRAFT_CLI`` path, if set."""
    return os.environ.get("LIXITY_SOUNDCRAFT_CLI") or None


def ocr_backend() -> str:
    """Return the normalized ``LIXITY_OCR_BACKEND`` value."""
    return os.environ.get("LIXITY_OCR_BACKEND", "").strip().lower()


def ocr_worker() -> str | None:
    """Return ``LIXITY_OCR_WORKER`` if set and nonempty, else ``None``."""
    return os.environ.get("LIXITY_OCR_WORKER") or None


def ocr_languages(default: str = "eng") -> str:
    """Return ``LIXITY_OCR_LANGUAGES`` or ``default``."""
    return os.environ.get("LIXITY_OCR_LANGUAGES", default)


def ocr_timeout_raw(default: str = "120") -> str:
    """Return the raw ``LIXITY_OCR_TIMEOUT`` string."""
    return os.environ.get("LIXITY_OCR_TIMEOUT", default)


def ocr_fallback_enabled() -> bool:
    """Return whether ``LIXITY_OCR_FALLBACK`` is enabled."""
    return parse_bool_env("LIXITY_OCR_FALLBACK")
