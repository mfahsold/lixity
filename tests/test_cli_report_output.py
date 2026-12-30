"""Textual report destinations share atomic writing and manuscript guards."""

import json

import pytest

from lixity.cli import main
from lixity.io import FileUtils


@pytest.fixture
def manuscript(tmp_path):
    path = tmp_path / "story.md"
    path.write_text("## Garden\n\n" + "The quiet garden waits for rain. " * 30, encoding="utf-8")
    return path


def test_analyze_explains_language_default_and_unused_settings(manuscript, capsys, monkeypatch):
    monkeypatch.setenv("LIXITY_LANG", "en")
    (manuscript.parent / "lixity.toml").write_text(
        'capabilities = ["example"]\n[phrases]\nexample = "garden"\n', encoding="utf-8"
    )
    args = ["analyze", str(manuscript), "--json"]
    assert main(args) == 0
    default = capsys.readouterr()
    assert json.loads(default.out)["meta"]["language"] == "en"
    assert "the default" in default.err
    assert "--language auto" in default.err
    assert "capabilities, phrases" in default.err

    assert main([*args, "--language", "de"]) == 0
    explicit = capsys.readouterr()
    assert json.loads(explicit.out)["meta"]["language"] == "de"
    assert "the default" not in explicit.err


@pytest.mark.parametrize("command", ["analyze", "profile", "style", "dialogue", "pacing", "showing"])
@pytest.mark.parametrize("json_output", [False, True])
def test_report_destination_matches_stdout_without_duplicate_data(manuscript, tmp_path, capsys, command, json_output):
    options = ["--json"] if json_output else []
    if command == "profile" and not json_output:
        options += ["--layer", "asl"]
    arguments = [command, str(manuscript), "--language", "en", *options]
    assert main(arguments) == 0
    expected = capsys.readouterr()
    destination = tmp_path / "results" / "report.txt"
    assert main([*arguments, "-o", str(destination)]) == 0
    actual = capsys.readouterr()
    assert destination.read_text(encoding="utf-8") == expected.out
    assert actual.out == ""
    assert actual.err == expected.err
    if json_output:
        json.loads(destination.read_text(encoding="utf-8"))


@pytest.mark.parametrize("alias", ["same", "symlink", "hardlink"])
def test_report_must_not_overwrite_manuscript_alias(manuscript, tmp_path, capsys, alias):
    original = manuscript.read_bytes()
    destination = manuscript if alias == "same" else tmp_path / "alias.md"
    if alias == "symlink":
        destination.symlink_to(manuscript)
    elif alias == "hardlink":
        destination.hardlink_to(manuscript)
    assert main(["analyze", str(manuscript), "--json", "-o", str(destination)]) == 1
    output = capsys.readouterr()
    assert not output.out and "alias" in output.err
    assert manuscript.read_bytes() == original


def test_failed_read_keeps_existing_output(tmp_path, capsys):
    destination = tmp_path / "report.json"
    destination.write_text("keep", encoding="utf-8")
    assert main(["analyze", str(tmp_path / "missing.md"), "--json", "-o", str(destination)]) == 1
    assert destination.read_text() == "keep"
    assert not capsys.readouterr().out


def test_directory_output_fails_without_stdout_data(manuscript, tmp_path, capsys):
    assert main(["style", str(manuscript), "-o", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert not output.out and output.err


def test_failed_atomic_write_keeps_existing_output(manuscript, tmp_path, monkeypatch, capsys):
    destination = tmp_path / "report.json"
    destination.write_text("keep", encoding="utf-8")

    def fail(*args, **kwargs):
        raise OSError("synthetic write failure")

    monkeypatch.setattr(FileUtils, "atomic_write_if_changed", fail)
    assert main(["analyze", str(manuscript), "--json", "-o", str(destination)]) == 1
    assert destination.read_text() == "keep"
    output = capsys.readouterr()
    assert not output.out and "synthetic write failure" in output.err


def test_failed_renderer_discards_partial_data(manuscript, tmp_path, monkeypatch, capsys):
    from lixity import cli

    destination = tmp_path / "report.json"
    destination.write_text("keep", encoding="utf-8")

    def fail(args):
        print("incomplete report")
        return 1

    monkeypatch.setattr(cli, "_cmd_dialogue", fail)
    assert main(["dialogue", str(manuscript), "-o", str(destination)]) == 1
    assert destination.read_text() == "keep"
    assert not capsys.readouterr().out


def test_guard_is_rechecked_immediately_before_replacement(manuscript, tmp_path, monkeypatch, capsys):
    destination = tmp_path / "report.json"
    original = manuscript.read_bytes()
    atomic_write = FileUtils.atomic_write_if_changed

    def swap(filepath, content, *, before_replace):
        destination.symlink_to(manuscript)
        return atomic_write(filepath, content, before_replace=before_replace)

    monkeypatch.setattr(FileUtils, "atomic_write_if_changed", swap)
    assert main(["analyze", str(manuscript), "--json", "-o", str(destination)]) == 1
    assert manuscript.read_bytes() == original
    assert destination.is_symlink()
    assert not list(tmp_path.glob("sync_tmp_*"))
    assert not capsys.readouterr().out


def test_profile_pattern_preview_uses_actual_profiles_without_exposing_or_changing_text(tmp_path, capsys):
    from lixity.language import get_language_profile

    source = tmp_path / "draft.md"
    source.write_text("## PrivateTitle\n\nMara has left. She has gone.\n\n"
                      "## PrivateEnd\n\nMara came. She found him.\n", encoding="utf-8")
    config = tmp_path / "lixity.toml"
    config.write_text('manuscript = "draft.md"\nlanguage = "en"\n', encoding="utf-8")
    before = {path: path.read_bytes() for path in tmp_path.iterdir()}
    args = ["profile", "--project", str(tmp_path)]
    assert main(args) == 0
    current = json.loads(capsys.readouterr().out)
    pattern = get_language_profile("en").praeteritum_regex
    assert main([*args, "--preview-past-regex", pattern]) == 0
    response = capsys.readouterr()
    assert not response.err and not any(word in response.out for word in ("Mara", "Private", "draft.md", pattern))
    result = json.loads(response.out)
    assert result["meta"]["schema_version"] == "tense-pattern-preview/1"
    assert result["meta"]["language"] == "en"
    assert result["overrides"] == ["praeteritum_regex"]
    assert result["current"]["method"] == "lexical"
    assert result["proposed"]["method"] == "custom"
    assert result["chapters"]["total"] == result["paragraphs"]["total"] == 2
    assert result["paragraphs"]["by_field"]["present_hits"] > 0
    assert {path: path.read_bytes() for path in tmp_path.iterdir()} == before

    # Compare against an independently loaded configuration in this synthetic project.
    config.write_text(config.read_text() + "[cue_patterns_by_language.en]\npraeteritum_regex = " +
                      json.dumps(pattern) + "\n", encoding="utf-8")
    assert main(args) == 0
    proposed = json.loads(capsys.readouterr().out)
    for name in ("chapters", "paragraphs"):
        for field in ("present_hits", "past_hits", "dominant"):
            expected = sum(a[field] != b[field] for a, b in zip(current[name], proposed[name], strict=True))
            assert result[name]["by_field"][field] == expected
        for field in ("present_hits", "past_hits"):
            assert result["proposed"][field] == sum(row[field] for row in proposed[name])
            assert result["current"][field] == sum(row[field] for row in current[name])


def test_profile_pattern_preview_retains_unsupplied_pattern_and_allows_explicit_empty(tmp_path, capsys):
    (tmp_path / "draft.md").write_text("## Unpublished\n\nOrange violet.\n", encoding="utf-8")
    (tmp_path / "lixity.toml").write_text(
        'manuscript = "draft.md"\nlanguage = "de"\n[cue_patterns_by_language.de]\n'
        'praesens_regex = "orange"\npraeteritum_regex = "violet"\n', encoding="utf-8",
    )
    args = ["profile", "--project", str(tmp_path), "--preview-present-regex", "", "--json"]
    assert main(args) == 0
    response = capsys.readouterr()
    assert "orange" not in response.out.lower() and "violet" not in response.out.lower()
    result = json.loads(response.out)
    assert result["current"] == {"method": "custom", "present_hits": 1, "past_hits": 1, "flagged": 0}
    assert result["proposed"] == {"method": "custom", "present_hits": 0, "past_hits": 1, "flagged": 0}
    assert result["paragraphs"]["changed"] == result["chapters"]["changed"] == 1
    assert main([*args, "--preview-past-regex", ""]) == 0
    assert json.loads(capsys.readouterr().out)["proposed"]["past_hits"] == 0


@pytest.mark.parametrize("extra", [["--layer", "asl"], ["--tense-model", "en_test"], ["--output", "lixity.toml"]])
def test_pattern_preview_rejects_conflicting_options(manuscript, extra, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["profile", str(manuscript), "--preview-past-regex", "", *extra])
    assert exc.value.code == 2
    response = capsys.readouterr()
    assert not response.out and "preview" in response.err


@pytest.mark.parametrize(("config", "pattern", "reason"), [
    ('language = "en"\ntense_model = "en_missing"', ".", "tense_model"),
    ('language = "generic"', ".", "unavailable"),
    ('language = "en"', "[sensitive", "regex"),
])
def test_failed_pattern_preview_withholds_private_data(tmp_path, capsys, config, pattern, reason):
    source = tmp_path / "draft.md"
    source.write_text("## Confidential\n\nPrivateSentence.\n", encoding="utf-8")
    (tmp_path / "lixity.toml").write_text(config + "\n", encoding="utf-8")
    assert main(["profile", str(source), "--preview-past-regex", pattern]) == 1
    output = capsys.readouterr()
    assert not output.out
    assert reason in output.err
    assert not any(word in output.err for word in ("sensitive", "Confidential", "PrivateSentence", "Traceback"))
