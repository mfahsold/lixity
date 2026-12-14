"""Excerpt settings: UI defaults, project persistence and validation."""

from __future__ import annotations

import pytest

from lixity.config import prepare_project_settings, read_explicit_project_config
from lixity.style_fingerprint import FingerprintThresholds
from lixity.ui.settings import settings_form


def test_settings_form_renders_excerpt_defaults():
    markup = settings_form(
        None, "Title", "en", [], FingerprintThresholds(),
        project_token="a" * 64, author_setting_enabled=True,
        excerpt_settings={"context": 2, "marks": ["markers"], "format": "markdown"},
    )
    assert 'id="settings-excerpt"' in markup
    assert 'data-excerpt-key="excerpt"' in markup
    assert '&quot;context&quot;:2' in markup
    assert 'data-excerpt-field="format"' in markup
    assert 'data-excerpt-mark="research"' in markup


def test_settings_form_omits_excerpt_without_project_token():
    markup = settings_form(None, "Title", "en", [], FingerprintThresholds())
    assert 'id="settings-excerpt"' not in markup


def test_excerpt_settings_roundtrip(tmp_path):
    (tmp_path / "lixity.toml").write_text("", encoding="utf-8")
    prepare_project_settings(tmp_path, {"excerpt": {
        "context": 2, "marks": ["research"], "format": "markdown",
    }}).commit()
    settings = read_explicit_project_config(tmp_path)["excerpt"]
    assert settings == {"context": 2, "marks": ["research"], "format": "markdown"}


def test_invalid_excerpt_settings_are_rejected(tmp_path):
    (tmp_path / "lixity.toml").write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="context"):
        prepare_project_settings(tmp_path, {"excerpt": {"context": 99}})
