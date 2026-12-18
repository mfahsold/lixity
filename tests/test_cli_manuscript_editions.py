"""A named edition owns its language, manuscript and prose boundary."""

import json
from hashlib import sha256

import pytest

from lixity.cli import main

ENGLISH = b"## Morning\r\n\r\nThe harbour was quiet. Rain drifted slowly.\r\n\r\n## Notes and Bibliography\r\n\r\nA bibliography entry.\r\n"


@pytest.fixture
def edition_project(tmp_path):
    source = tmp_path / "translations" / "en.md"
    source.parent.mkdir()
    source.write_bytes(ENGLISH)
    (tmp_path / "manuscript.md").write_text("## Morgen\n\nDer Hafen war still.\n\n## Anmerkungen\n\nEin Quellenbeleg.\n")
    (tmp_path / "lixity.toml").write_text(
        'language = "de"\nmanuscript = "manuscript.md"\nappendix_marker = "## Anmerkungen"\n'
        '[manuscript_editions.en]\npath = "translations/en.md"\ntitle = "English edition"\nlanguage = "en"\n',
    )
    return tmp_path


def test_analyze_warns_when_inherited_appendix_marker_has_no_match(edition_project, capsys):
    assert main(["analyze", "--project", str(edition_project), "translations/en.md", "--language", "en", "--json"]) == 0
    captured = capsys.readouterr()
    assert "configured appendix_marker was not found" in captured.err
    metrics = json.loads(captured.out)["metrics"]
    assert [chapter["title"] for chapter in metrics["chapters"]] == ["Morning", "Notes and Bibliography"]


def test_named_and_path_selected_edition_use_same_settings_and_source_digest(edition_project, monkeypatch, capsys):
    config = edition_project / "lixity.toml"
    config.write_text(config.read_text() + 'appendix_marker = "## Notes and Bibliography"\n')
    monkeypatch.chdir(edition_project)
    for selector in (["--edition", "en"], ["--project", ".", "translations/en.md"]):
        assert main(["analyze", *selector, "--json"]) == 0
        captured = capsys.readouterr()
        assert captured.err == ""
        report = json.loads(captured.out)
        assert report["meta"]["language"] == "en"
        assert report["meta"]["manuscript"] == {
            "edition": "en", "path": "translations/en.md", "sha256": sha256(ENGLISH).hexdigest(),
        }
        assert report["metrics"]["clean_words"] == 7
        assert [chapter["title"] for chapter in report["metrics"]["chapters"]] == ["Morning"]

    assert main(["analyze", "--edition", "en", "--language", "de", "--json"]) == 0
    overridden = json.loads(capsys.readouterr().out)
    assert overridden["meta"]["language"] == "de"
    assert len(overridden["metrics"]["chapters"]) == 1

    assert main(["analyze", "--json"]) == 0
    original = json.loads(capsys.readouterr().out)
    assert original["meta"]["language"] == "de"
    assert [chapter["title"] for chapter in original["metrics"]["chapters"]] == ["Morgen"]


def test_edition_selection_rejects_ambiguous_or_unknown_input_and_can_disable_cutoff(edition_project, capsys):
    args = ["analyze", "--project", str(edition_project)]
    with pytest.raises(SystemExit) as stopped:
        main([*args, "--edition", "en", "translations/en.md"])
    assert stopped.value.code == 2
    assert "--edition replaces the manuscript file" in capsys.readouterr().err
    assert main([*args, "--edition", "unknown", "--json"]) == 1
    assert "Unknown edition ID" in capsys.readouterr().err

    config = edition_project / "lixity.toml"
    config.write_text(config.read_text() + 'appendix_marker = ""\n')
    assert main([*args, "--edition", "en", "--json"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert len(json.loads(captured.out)["metrics"]["chapters"]) == 2


def test_edition_analysis_selects_signal_patterns_for_effective_language(edition_project, capsys):
    settings = edition_project / "lixity.toml"
    settings.write_text(
        settings.read_text()
        + 'appendix_marker = "## Notes and Bibliography"\n'
        + '[signal_keywords]\nHafensignal = "Hafen"\n'
        + '[motif_regexes]\nShared = "Hafen|harbour"\n',
    )
    arguments = ["analyze", "--project", str(edition_project), "--json"]

    def analyze(*selector):
        assert main([*arguments, *selector]) == 0
        captured = capsys.readouterr()
        assert not captured.err
        return json.loads(captured.out)

    for selector in (["--edition", "en"], ["translations/en.md"]):
        report = analyze(*selector)
        assert report["meta"]["language"] == "en"
        assert report["metrics"]["signal_counts"] == {}
        chapter, = report["metrics"]["chapters"]
        assert chapter["signal_matches"] == {}
        assert chapter["motif_counts"] == {"Shared": 1}
    assert analyze()["metrics"]["signal_counts"] == {"Hafensignal": 1}

    settings.write_text(
        settings.read_text() + '[signal_keywords_by_language.en]\nPort = "harbour"\nStorm = "storm"\n',
    )
    for selector in (["--edition", "en"], ["translations/en.md"]):
        metrics = analyze(*selector)["metrics"]
        assert metrics["signal_counts"] == {"Port": 1, "Storm": 0}
        assert metrics["chapters"][0]["signal_matches"] == {"Port": 1, "Storm": 0}
    assert analyze("--edition", "en", "--language", "de")["metrics"]["signal_counts"] == {"Hafensignal": 0}
    settings.write_text(settings.read_text().replace('language = "de"', 'language = "auto"', 1))
    assert analyze("--edition", "en", "--language", "de")["metrics"]["signal_counts"] == {}


def test_edition_selects_only_its_language_cues(edition_project, capsys):
    settings = edition_project / "lixity.toml"
    settings.write_text(settings.read_text() + 'appendix_marker = "## Notes and Bibliography"\n'
                        '[cue_patterns_by_language.en]\npassive_regex = "harbour"\n'
                        '[cue_patterns_by_language.de]\npassive_regex = "Hafen"\n')
    args = ["analyze", "--project", str(edition_project), "--json"]
    for selector in ([], ["--edition", "en"], ["translations/en.md"]):
        assert main([*args, *selector]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["metrics"]["passive_density"] > 0


def test_named_translation_does_not_inherit_root_language_cues(edition_project, capsys):
    settings = edition_project / "lixity.toml"
    settings.write_text('passive_regex = "harbour|Hafen"\nfirst_person_starters = ["The", "Der"]\n'
                        + settings.read_text())
    for selector in ([], ["--edition", "en"], ["translations/en.md"]):
        assert main(["analyze", "--project", str(edition_project), "--json", *selector]) == 0
        metrics = json.loads(capsys.readouterr().out)["metrics"]
        assert (metrics["passive_density"] > 0) == (not selector)
        assert (metrics["first_person_start_rate"] > 0) == (not selector)
