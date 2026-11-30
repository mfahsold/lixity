"""Tests for centralized runtime environment and XDG configuration."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from lixity.env import (
    debug_enabled,
    json_logging_enabled,
    log_level_name,
    ocr_backend,
    ocr_fallback_enabled,
    ocr_languages,
    ocr_timeout_raw,
    ocr_worker,
    parse_bool_env,
    parse_port_env,
    service_host,
    service_project_dir,
    service_runtime_dir,
    service_state_dir,
    soundcraft_cli_path,
    speech_log_level_name,
    xdg_cache_home,
    xdg_data_home,
    xdg_runtime_dir,
    xdg_state_home,
)


@pytest.mark.parametrize("raw", ["1", "true", "TRUE", " yes ", "On", "on"])
def test_parse_bool_env_truthy(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setenv("LIXITY_TEST_FLAG", raw)
    assert parse_bool_env("LIXITY_TEST_FLAG") is True


@pytest.mark.parametrize("raw", ["0", "false", "no", "off", "random"])
def test_parse_bool_env_falsy(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setenv("LIXITY_TEST_FLAG", raw)
    assert parse_bool_env("LIXITY_TEST_FLAG", default=True) is False


def test_parse_bool_env_unset_and_blank_use_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LIXITY_TEST_FLAG", raising=False)
    assert parse_bool_env("LIXITY_TEST_FLAG") is False
    assert parse_bool_env("LIXITY_TEST_FLAG", default=True) is True
    monkeypatch.setenv("LIXITY_TEST_FLAG", "   ")
    assert parse_bool_env("LIXITY_TEST_FLAG", default=True) is True


def test_parse_port_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LIXITY_PORT", raising=False)
    assert parse_port_env() == 8765
    monkeypatch.setenv("LIXITY_PORT", "9100")
    assert parse_port_env() == 9100
    monkeypatch.setenv("LIXITY_PORT", "not-a-port")
    with pytest.raises(ValueError):
        parse_port_env()


def test_logging_and_service_accessors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LIXITY_DEBUG", "on")
    monkeypatch.setenv("LIXITY_LOG_LEVEL", " warning ")
    monkeypatch.setenv("LIXITY_SPEECH_LOG_LEVEL", " debug ")
    monkeypatch.setenv("LIXITY_LOG_FORMAT", "json")
    monkeypatch.setenv("LIXITY_HOST", "localhost")
    monkeypatch.setenv("LIXITY_DIR", str(tmp_path))
    monkeypatch.setenv("LIXITY_SERVICE_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("LIXITY_SERVICE_RUNTIME_DIR", str(tmp_path / "run"))
    monkeypatch.setenv("LIXITY_SOUNDCRAFT_CLI", "/usr/local/bin/soundcraft-cli")
    assert debug_enabled() is True
    assert log_level_name() == "WARNING"
    assert speech_log_level_name() == "DEBUG"
    assert json_logging_enabled() is True
    assert service_host() == "localhost"
    assert service_project_dir() == str(tmp_path)
    assert service_state_dir(tmp_path) == tmp_path / "state"
    assert service_runtime_dir(tmp_path) == tmp_path / "run"
    assert soundcraft_cli_path() == "/usr/local/bin/soundcraft-cli"


@pytest.mark.parametrize(
    ("name", "accessor", "fallback"),
    [
        ("XDG_DATA_HOME", xdg_data_home, Path(".local/share")),
        ("XDG_CACHE_HOME", xdg_cache_home, Path(".cache")),
        ("XDG_STATE_HOME", xdg_state_home, Path(".local/state")),
        ("XDG_RUNTIME_DIR", xdg_runtime_dir, None),
    ],
)
@pytest.mark.parametrize("raw", [None, "", "relative/path"])
def test_xdg_paths_ignore_unset_empty_and_relative_values(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    name: str,
    accessor: Callable[[], Path | None],
    fallback: Path | None,
    raw: str | None,
) -> None:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    if raw is None:
        monkeypatch.delenv(name, raising=False)
    else:
        monkeypatch.setenv(name, raw)
    expected = tmp_path / fallback if fallback is not None else None
    assert accessor() == expected


@pytest.mark.parametrize(
    ("name", "accessor"),
    [
        ("XDG_DATA_HOME", xdg_data_home),
        ("XDG_CACHE_HOME", xdg_cache_home),
        ("XDG_STATE_HOME", xdg_state_home),
        ("XDG_RUNTIME_DIR", xdg_runtime_dir),
    ],
)
def test_xdg_paths_retain_absolute_values(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    name: str,
    accessor: Callable[[], Path | None],
) -> None:
    configured = tmp_path / "configured"
    configured.mkdir()
    monkeypatch.setenv(name, str(configured))
    assert accessor() == configured


def test_ocr_and_xdg_accessors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LIXITY_OCR_BACKEND", " Tesseract ")
    monkeypatch.setenv("LIXITY_OCR_WORKER", "/opt/worker")
    monkeypatch.setenv("LIXITY_OCR_LANGUAGES", "deu+eng")
    monkeypatch.setenv("LIXITY_OCR_TIMEOUT", "45")
    monkeypatch.setenv("LIXITY_OCR_FALLBACK", "on")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    assert ocr_backend() == "tesseract"
    assert ocr_worker() == "/opt/worker"
    assert ocr_languages() == "deu+eng"
    assert ocr_timeout_raw() == "45"
    assert ocr_fallback_enabled() is True
    assert xdg_data_home() == tmp_path / "data"
    assert xdg_cache_home() == tmp_path / "cache"
    assert xdg_state_home() == tmp_path / "state"
    assert xdg_runtime_dir() == tmp_path
