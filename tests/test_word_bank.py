"""Word-bank project boundaries and conservative proofreading decisions."""

from __future__ import annotations

from pathlib import Path

import pytest

from lixity.config import configuration_metadata, load_project_config, prepare_project_settings
from lixity.server.pdf_context import project_settings_token
from lixity.word_bank import parse_word_bank, review_word_bank
from tests.support import recording_handler


def match(word: str, *, before="🍁 ", after=".", kind="misspelling", category="TYPOS"):
    length = len(word.encode("utf-16-le")) // 2
    return {
        "message": "Synthetic diagnostic", "offset": 70, "length": length,
        "context": {"text": before + word + after, "offset": len(before.encode("utf-16-le")) // 2, "length": length},
        "rule": {"issueType": kind, "category": {"id": category}},
    }


def test_only_exact_words_are_grouped_without_erasing_grammar_or_compounds():
    matches = [
        match("Flusslicht"), match("Flusslicht", kind="grammar"), match("Flusslicht", category="GRAMMAR"),
        match("flusslicht"), match("Flusslicht", after="er"), match("Flusslicht", before="Im Nord-"),
        match("Flusslicht", after="\u2011Haus"), match("Flusslicht", after="’s"), match("Flusslicht", after="\u0301"),
        match("Flusslicht", before="„", after="“"), match("Cafe\u0301mond"), match("Lumos"),
        match("Flusslicht und"), match("Flusslicht", kind="uncategorized"), {}, match("Wolken-Kai"),
        {**match("Flusslicht"), "length": 1}, {**match("Flusslicht"), "context": {"text": "🍁", "offset": 1, "length": 1}},
    ]
    report = {"matches": matches, "language": {"code": "de-DE"}}
    original = repr(report)
    bank = {"de": ["Flusslicht", "Cafémond", "Wolken-Kai"], "en": ["Lumos"]}
    assert review_word_bank(bank, "de", report) == {
        "schema_version": "word-bank-review/1", "approved_indices": [0, 9, 10, 15], "total": len(matches),
    }
    assert repr(report) == original
    with pytest.raises(ValueError):
        review_word_bank(bank, "en", report)


@pytest.mark.parametrize("bad", [None, {"auto": []}, {"generic": ["Form"]}, {"en": "x"}, {"de": [42]},
                                 {"de": ["1"]}, {"de": ["a" * 101]}, {"de": ["a"] * 5001}, {"de": ["-n"]},
                                 {"de": ["im Haus"]}, {"en": ["a--b"]}, {"en": ["a\nb"]}, {"fr": ["<b>"]}])
def test_bad_configuration_is_explicit(bad):
    with pytest.raises(ValueError, match="word_bank"):
        parse_word_bank(bad)


def test_project_specific_without_leaking_into_analysis_or_ancestor(tmp_path: Path):
    metadata = configuration_metadata()
    assert "word_bank" in metadata["project_only_keys"]
    assert "word_bank" not in metadata["corpus_schema"]["properties"]
    assert "de" in metadata["word_bank_schema"]["propertyNames"]["enum"]
    project = tmp_path / "sub"
    project.mkdir()
    forms = ["Nebel-Kai", "O’Lu", "Élum", "E\u0301lum", "élum", "A8"]
    prepare_project_settings(tmp_path, {"word_bank": {"de": forms}}).commit()
    assert load_project_config(tmp_path)["word_bank"] == {"de": ["Nebel-Kai", "O’Lu", "Élum", "élum", "A8"]}
    assert "word_bank" not in load_project_config(project)


def test_word_bank_settings_merge_languages_and_require_fresh_project(tmp_path: Path):
    source = tmp_path / "draft.md"
    source.write_text("## Morgen\n\nDas Flusslicht blieb.\n")
    original = source.read_bytes()
    config = tmp_path / "lixity.toml"
    config.write_text('language = "de"\n[frequent_word_exclusions]\nde = ["Hof"]\n[word_bank]\nen = ["Moonbow"]\n')
    handler = recording_handler(tmp_path, source_input=source, language="de")
    token = project_settings_token(tmp_path, str(source))
    handler._handle_settings({"project_token": token, "word_bank": {"de": ["Flusslicht"]}})
    assert handler.response[0] == 200, handler.response
    assert "Flusslicht</textarea>" in handler.dashboard_html.body.decode()
    assert "Moonbow" not in handler.dashboard_html.body.decode()
    new_token = handler.response[1]["project_token"]
    assert new_token != token
    saved = config.read_bytes()
    request = {"project_token": token, "language": "de", "report": {
        "language": {"code": "de"}, "matches": [match("Flusslicht"), match("Moonbow")]}}
    handler._handle_word_bank_review(request)
    assert handler.response[0] == 409
    handler._handle_word_bank_review({**request, "project_token": new_token})
    assert handler.response[0] == 200 and handler.response[1]["approved_indices"] == [0]
    handler._handle_settings({"project_token": token, "word_bank": {"de": []}})
    assert handler.response[0] == 409
    handler._handle_settings({"project_token": new_token, "word_bank": {"de": ["bad form"]}})
    assert handler.response[0] == 400
    assert config.read_bytes() == saved
    assert load_project_config(tmp_path)["word_bank"] == {"de": ["Flusslicht"], "en": ["Moonbow"]}
    handler._handle_settings({"project_token": new_token, "word_bank": {"de": []}})
    assert handler.response[0] == 200
    assert load_project_config(tmp_path)["word_bank"] == {"de": [], "en": ["Moonbow"]}
    assert load_project_config(tmp_path)["frequent_word_exclusions"] == {"de": ["Hof"]}
    assert source.read_bytes() == original
