"""Configured motif patterns agree across chapter measurements and reports."""

import copy
import json
import re
from xml.etree import ElementTree

import pytest

from lixity import api
from lixity.analyzer import CorpusAnalyzer
from lixity.cli import main
from lixity.config import prepare_project_settings, read_project_config
from lixity.models import CorpusConfig
from lixity.motifs import motif_report
from lixity.pipeline import resolve_document_config
from lixity.server.views import build_server_dashboard
from lixity.site import docs_url

TEXT = "## One\n\nA door opens. Another door closes. A window shines.\n"


@pytest.mark.parametrize("settings,expected", [
    ({"motif_regexes": {"Door": r"\bdoor\b"}}, {"Door": 2}),
    ({"motifs": {"Window": r"\bwindow\b"}}, {"Window": 1}),
    ({"motif_regexes": {"Door": "door"}, "motifs": {"Window": "window"}}, {"Door": 2, "Window": 1}),
    ({"motif_regexes": {"Door": "door"}, "motifs": {"Door": "door"}}, {"Door": 2}),
    ({"motif_regexes": {"Disabled": ""}}, {"Disabled": 0}),
])
def test_project_patterns_agree_in_metrics_api_cli_native_and_build(tmp_path, capsys, settings, expected):
    original = copy.deepcopy(settings)
    config, _ = resolve_document_config(TEXT, project_config=settings)
    assert CorpusAnalyzer(config).analyze_text(TEXT).chapters[0].motif_counts == expected
    report = motif_report(TEXT, config=config).to_dict()
    assert {item["name"]: item["mentions"] for item in report["motifs"]} == expected
    assert api.motifs(TEXT, project_config=settings)["motifs"] == report["motifs"]
    assert settings == original

    manuscript = tmp_path / "synthetic.md"
    manuscript.write_text(TEXT, encoding="utf-8")
    configuration = tmp_path / "lixity.toml"
    configuration.write_text('language = "en"\n' + "\n".join(
        f"[{key}]\n" + "\n".join(f"{json.dumps(name)} = {json.dumps(pattern)}" for name, pattern in patterns.items())
        for key, patterns in settings.items()
    ), encoding="utf-8")
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert main(["motifs", str(manuscript), "--project", str(tmp_path), "--json"]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert json.loads(output.out)["motifs"] == report["motifs"]

    document, _ = build_server_dashboard(str(manuscript), project_root=tmp_path)
    panel = re.search(r'<section[^>]*id="motifs".*?</section>', document, re.DOTALL)
    assert panel is not None
    root = ElementTree.fromstring(panel[0])  # noqa: S314
    rows = root.findall("./div/table/tbody/tr")
    assert {"".join(row.find("td").itertext()): int("".join(row.findall("td")[1].itertext()))
            for row in rows} == expected
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before

    assert main(["build", str(manuscript), "--project", str(tmp_path)]) == 0
    capsys.readouterr()
    built = next((tmp_path / "exports").glob("*_dashboard.html"))
    built_panel = re.search(r'<section[^>]*id="motifs".*?</section>', built.read_text(), re.DOTALL)
    assert built_panel is not None
    static_root = ElementTree.fromstring(built_panel[0])  # noqa: S314
    custom_search = root.find("./div[@class='motif-custom-block']")
    assert custom_search is not None and custom_search.find("form[@id='motif-custom-search']") is not None
    assert static_root.find(".//form[@id='motif-custom-search']") is None
    root.remove(custom_search)
    native_reference = root.find("./p[@class='ctl-note']/a")
    static_reference = static_root.find("./p[@class='ctl-note']/a")
    assert native_reference is not None and static_reference is not None
    expected_path = "/guides/metrics/en.html#motifs"
    assert native_reference.get("href") == expected_path
    assert static_reference.get("href") == docs_url(expected_path)
    native_reference.set("href", docs_url(expected_path))
    assert ElementTree.tostring(static_root) == ElementTree.tostring(root)
    assert all((tmp_path / name).read_bytes() == content for name, content in before.items())


def _normalized_motif_panel(html: str, *, expect_native_search: bool = False) -> bytes:
    panel = re.search(r'<section[^>]*id="motifs".*?</section>', html, re.DOTALL)
    assert panel is not None
    root = ElementTree.fromstring(panel[0])  # noqa: S314
    custom_search = root.find("./div[@class='motif-custom-block']")
    if expect_native_search:
        assert custom_search is not None and custom_search.find("form[@id='motif-custom-search']") is not None
        root.remove(custom_search)
    else:
        assert root.find(".//form[@id='motif-custom-search']") is None
    reference = root.find("./p[@class='ctl-note']/a")
    assert reference is not None
    expected_path = "/guides/metrics/en.html#motifs"
    if expect_native_search:
        assert reference.get("href") == expected_path
        reference.set("href", docs_url(expected_path))
    else:
        assert reference.get("href") == docs_url(expected_path)
    return ElementTree.tostring(root)


def test_configured_motifs_agree_across_cli_dashboard_build_api_and_workspace(tmp_path, capsys):
    settings = {"motif_regexes": {"Door": r"\bdoor\b"}, "motifs": {"Window": r"\bwindow\b"}}
    expected = {"Door": 2, "Window": 1}
    manuscript = tmp_path / "synthetic.md"
    manuscript.write_text(TEXT, encoding="utf-8")
    (tmp_path / "lixity.toml").write_text(
        'language = "en"\n[motif_regexes]\nDoor = "\\\\bdoor\\\\b"\n[motifs]\nWindow = "\\\\bwindow\\\\b"\n',
        encoding="utf-8",
    )

    workspace_html, _ = build_server_dashboard(str(manuscript), project_root=tmp_path)

    cli_dashboard_out = tmp_path / "cli-dashboard.html"
    assert main(["dashboard", str(manuscript), "--project", str(tmp_path), "-o", str(cli_dashboard_out)]) == 0
    assert capsys.readouterr().err == ""
    cli_dashboard_html = cli_dashboard_out.read_text(encoding="utf-8")

    assert main(["build", str(manuscript), "--project", str(tmp_path)]) == 0
    assert capsys.readouterr().err == ""
    cli_build_html = next((tmp_path / "exports").glob("*_dashboard.html")).read_text(encoding="utf-8")

    api_dashboard_html = api.dashboard(TEXT, project_config=settings)

    workspace_panel = _normalized_motif_panel(workspace_html, expect_native_search=True)
    for label, html in (
        ("cli-dashboard", cli_dashboard_html),
        ("cli-build", cli_build_html),
        ("api-dashboard", api_dashboard_html),
    ):
        panel_bytes = _normalized_motif_panel(html)
        assert panel_bytes == workspace_panel, f"{label} motif panel diverged from workspace"
        rows = ElementTree.fromstring(panel_bytes).findall("./div/table/tbody/tr")  # noqa: S314
        assert {"".join(row.find("td").itertext()): int("".join(row.findall("td")[1].itertext()))
                for row in rows} == expected


@pytest.mark.parametrize("explicit,expected", [({}, {}), ({"Explicit": "window"}, {"Explicit": 1})])
def test_explicit_report_mapping_replaces_configured_patterns(explicit, expected):
    config = CorpusConfig(motif_regexes={"Configured": "door"})
    result = motif_report(TEXT, explicit, config)
    assert {item.name: item.mentions for item in result.motifs} == expected
    assert {item["name"]: item["mentions"] for item in api.motifs(
        TEXT, explicit, project_config={"motif_regexes": {"Configured": "door"}},
    )["motifs"]} == expected


def test_explicit_corpus_override_replaces_both_project_spellings():
    settings = {"motif_regexes": {"Conflict": "door"}, "motifs": {"Conflict": "window"}}
    config, _ = resolve_document_config(TEXT, project_config=settings, motif_regexes={"Override": "window"})
    assert config.motif_regexes == {"Override": "window"}
    assert {item["name"]: item["mentions"] for item in api.motifs(
        TEXT, {}, project_config=settings,
    )["motifs"]} == {}
    empty, _ = resolve_document_config(TEXT, project_config=settings, motif_regexes={})
    assert empty.motif_regexes == {}


def test_shared_motif_matching_preserves_unicode_case_and_scoped_flags():
    text = "## One\n\nÄpfel. äpfel.\n"
    config = CorpusConfig(motif_regexes={"Folded": "ÄPFEL", "Exact": "(?-i:Äpfel)"})
    expected = {"Folded": 2, "Exact": 1}
    assert CorpusAnalyzer(config).analyze_text(text).chapters[0].motif_counts == expected
    assert {item.name: item.mentions for item in motif_report(text, config=config).motifs} == expected


def test_cli_explicit_motif_replaces_conflicting_project_patterns(tmp_path, capsys):
    manuscript = tmp_path / "synthetic.md"
    manuscript.write_text(TEXT, encoding="utf-8")
    (tmp_path / "lixity.toml").write_text(
        '[motif_regexes]\nConflict = "door"\n[motifs]\nConflict = "window"\n', encoding="utf-8",
    )
    assert main(["motifs", str(manuscript), "--project", str(tmp_path),
                 "--motif", "Explicit=window", "--json"]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert {item["name"]: item["mentions"] for item in json.loads(output.out)["motifs"]} == {"Explicit": 1}


def test_conflicting_labels_fail_explicitly_across_project_entrypoints(tmp_path, capsys):
    settings = {"motif_regexes": {"Conflict": "door"}, "motifs": {"Conflict": "window"}}
    with pytest.raises(ValueError, match=r"motif_regexes.*motifs|motifs.*motif_regexes"):
        api.motifs(TEXT, project_config=settings)
    manuscript = tmp_path / "synthetic.md"
    manuscript.write_text(TEXT, encoding="utf-8")
    (tmp_path / "lixity.toml").write_text(
        '[motif_regexes]\nConflict = "door"\n[motifs]\nConflict = "window"\n', encoding="utf-8",
    )
    assert main(["motifs", str(manuscript), "--project", str(tmp_path), "--json"]) == 1
    output = capsys.readouterr()
    assert output.out == "" and "Conflict" in output.err
    assert main(["build", str(manuscript), "--project", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert output.out == "" and "Conflict" in output.err
    assert not (tmp_path / "exports").exists()
    with pytest.raises(ValueError, match="Conflict"):
        build_server_dashboard(str(manuscript), project_root=tmp_path)


@pytest.mark.parametrize("key,patterns", [
    ("motifs", []), ("motifs", {"Door": 2}), ("motifs", {"Door": "["}),
    ("motif_regexes", {"Door": "["}),
])
def test_invalid_configured_patterns_never_become_an_empty_report(key, patterns):
    with pytest.raises(ValueError, match=key):
        api.motifs(TEXT, project_config={key: patterns})


def test_registered_nested_edition_resolves_cli_language_and_motifs(tmp_path, capsys):
    from lixity.manuscript_editions import edition_settings

    folder = tmp_path / "translations"
    folder.mkdir()
    source = folder / "draft.md"
    source.write_text("## Morning\n\nA red door.")
    (tmp_path / "lixity.toml").write_text(
        'language="de"\ndraft_notice="Original"\n[motif_regexes]\nDoor="Tür"\n'
        '[motif_regexes_by_language.en]\nDoor="door"\n[manuscript_editions.english]\n'
        'path="translations/draft.md"\ntitle="Draft"\nlanguage="en"\ndraft_notice="Editorial copy"\n')
    assert edition_settings(source, {})["draft_notice"] == "Editorial copy"
    for extra, count in (([], 1), (["--language", "de"], 0)):
        assert main(["motifs", str(source), "--json", *extra]) == 0
        motif, = json.loads(capsys.readouterr().out)["motifs"]
        assert motif["mentions"] == count
        assert motif["pattern"] == ("door" if count else "Tür")


@pytest.mark.parametrize("tables,detail", [
    ({"ed": {"Door": "Tür"}}, "ed"),
    ({"fr": {"Door": "("}}, "fr"),
])
def test_localized_motif_errors_agree_on_save_and_analysis(tmp_path, tables, detail):
    settings = {"motif_regexes_by_language": tables}
    with pytest.raises(ValueError) as save:
        prepare_project_settings(tmp_path, settings)
    with pytest.raises(ValueError) as analyze:
        resolve_document_config(TEXT, "en", project_config=settings)
    assert str(save.value) == str(analyze.value)
    assert "motif_regexes_by_language" in str(save.value)
    assert detail in str(save.value).split("motif_regexes_by_language", 1)[1]
    assert not (tmp_path / "lixity.toml").exists()
    assert api.motifs(TEXT, {}, project_config=settings)["motifs"] == []


def test_project_motif_tables_follow_detected_language_without_crossing_editions(tmp_path):
    settings = {
        "motif_regexes": {"Shared": "Mara", "Door": "door"},
        "motif_regexes_by_language": {"de": {"Door": "Tür"}, "fr": {"Door": "porte"}},
    }
    localized = {"motif_regexes_by_language": settings["motif_regexes_by_language"]}
    prepare_project_settings(tmp_path, localized).commit()
    assert read_project_config(tmp_path) == localized
    text = "Die Tür ist zu und Mara steht vor der Tür. Sie hat den Schlüssel in der Hand."
    german, _ = resolve_document_config(text, "auto", project_config=settings)
    english, _ = resolve_document_config(TEXT, "en", project_config=settings)
    assert german.motif_regexes == {"Shared": "Mara", "Door": "Tür"}
    assert english.motif_regexes == {"Shared": "Mara", "Door": "door"}
    assert settings["motif_regexes"]["Door"] == "door"


def test_word_preferences_filter_only_single_words_before_ranking(tmp_path):
    text = "## One\n\n" + "Mara opens doors. " * 4 + "Mara waits."
    settings = {"motif_regexes": {"Name": "Mara"}}
    original, _ = resolve_document_config(text, "en", project_config=settings)
    changes = {"frequent_word_exclusions": {"en": ["Mara", "MARA"], "de": ["doors"]}}
    prepare_project_settings(tmp_path, changes).commit()
    saved = read_project_config(tmp_path)
    assert saved["frequent_word_exclusions"] == {"en": ["Mara"], "de": ["doors"]}
    updated, _ = resolve_document_config(text, "en", project_config=settings | saved)
    assert updated.measurement_settings() == original.measurement_settings()
    before = motif_report(text, config=original, top_words=1).to_dict()
    after = motif_report(text, config=updated, top_words=1).to_dict()
    assert before.pop("top_words") == [{"word": "mara", "count": 5}]
    assert after.pop("top_words") == [{"word": "opens", "count": 4}]
    assert before == after
    assert after["motifs"][0]["mentions"] == 5
    assert any("mara" in row["phrase"] for row in after["repeated_phrases"])
    assert motif_report(text, config=CorpusConfig(language="de", **saved)).top_words[0] == ("mara", 5)
    assert motif_report(text, config=original).top_words[0] == ("mara", 5)


@pytest.mark.parametrize("table", [{"auto": ["Word"]}, {"en": "Word"}, {"de": [""]}, {"fr": ["deux mots"]}])
def test_invalid_word_preferences_fail_before_save(tmp_path, table):
    with pytest.raises(ValueError, match="frequent_word_exclusions"):
        prepare_project_settings(tmp_path, {"frequent_word_exclusions": table})
    assert not (tmp_path / "lixity.toml").exists()


def test_pending_word_and_motif_settings_render_before_project_commit(tmp_path):
    source = tmp_path / "draft.md"
    source.write_text("## A\n\nRain. Rain.", encoding="utf-8")
    settings = {"frequent_word_exclusions": {"en": ["Rain"], "de": ["Privatwort"]},
                "motif_regexes_by_language": {"en": {"Weather": "Rain"}}}
    document, _ = build_server_dashboard(str(source), project_root=tmp_path, identity_settings_override=settings)
    assert 'data-motif-label="Weather"' in document
    assert 'id="frequent-words"' in document
    assert 'data-motif-group="word-' not in document
    assert 'data-word-exclusions=' in document
    assert 'id="set-hidden-words"' in document
    assert document.split('id="set-hidden-words"', 1)[1].split('</textarea>', 1)[0].endswith('>Rain')
    assert not (tmp_path / "lixity.toml").exists()
    exported = api.dashboard(source.read_text(), project_config=settings)
    assert 'data-word-exclusions=' not in exported
    assert 'id="set-hidden-words"' not in exported
    assert 'Privatwort' not in exported
    assert 'data-motif-group="word-' not in exported


def test_frequent_names_are_optional_literal_profile_matches(tmp_path):
    from lixity.characters import resolve_character_settings

    source = tmp_path / "draft.md"
    text = "## Garden\n\nRose greets Rosie. Rose greets Rosie. Berg waits. Berg waits. Mara leaves."
    source.write_text(text, encoding="utf-8")
    settings = {"characters": {"Rose": {"aliases": ["Rosie", "Rose Berg"]}, "Mara": {}},
                "frequent_word_exclusions": {"de": ["Rose"]}}
    document, _ = build_server_dashboard(str(source), project_root=tmp_path, identity_settings_override=settings)
    assert 'data-word-names="[&quot;Rose&quot;,&quot;Rosie&quot;]"' in document
    assert 'id="set-hidden-words"' in document
    assert not (tmp_path / "lixity.toml").exists()
    assert "data-word-names=" not in api.dashboard(text, project_config=settings)
    settings["frequent_word_exclusions"]["en"] = ["Rose", "Rosie"]
    hidden, _ = build_server_dashboard(str(source), project_root=tmp_path, identity_settings_override=settings)
    assert "data-word-names=" not in hidden
    assert source.read_text(encoding="utf-8") == text
    legacy = resolve_character_settings({"R.*": "Rose"}, {})
    assert legacy.frequent_names({"top_words": [{"word": "rose", "count": 3}]}) == ()
