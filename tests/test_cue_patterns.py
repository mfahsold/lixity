"""Cue configuration errors stay inside the shared ValueError/CLI boundary."""

import pytest

from lixity import api
from lixity.cli import main
from lixity.language import compile_pattern
from lixity.models import CorpusConfig

CUE_FIELDS = (
    "dialogue_regex", "filter_verbs_regex", "praesens_regex", "praeteritum_regex",
    "passive_regex", "nominal_regex", "adjective_regex", "sensory_regex",
)
PATTERN_TABLES = ("signal_keywords", "motif_regexes")


@pytest.mark.parametrize("pattern", ["(", "[a-"])
def test_cue_compiler_rejects_malformed_syntax_as_value_error(pattern):
    with pytest.raises(ValueError, match="valid regular expression"):
        compile_pattern(pattern)


@pytest.mark.parametrize("field", CUE_FIELDS)
def test_corpus_config_rejects_malformed_cues_before_analysis(field):
    with pytest.raises(ValueError, match=field):
        CorpusConfig(**{field: "("})


@pytest.mark.parametrize("field", PATTERN_TABLES)
def test_corpus_config_identifies_invalid_named_pattern(field):
    with pytest.raises(ValueError, match=field) as error:
        CorpusConfig(**{field: {"Synthetic cue": "("}})
    assert "Synthetic cue" in str(error.value)


@pytest.mark.parametrize("field", (*CUE_FIELDS, *PATTERN_TABLES))
def test_public_analysis_api_keeps_invalid_pattern_errors_actionable(field):
    value = {"Synthetic cue": "("} if field in PATTERN_TABLES else "("
    with pytest.raises(ValueError, match=field):
        api.analyze("## One\n\nMara waits.", **{field: value})


@pytest.mark.parametrize("configuration,field", [
    ('filter_verbs_regex = "("\n', "filter_verbs_regex"),
    ('[signal_keywords]\nSynthetic = "("\n', "signal_keywords"),
    ('[motif_regexes]\nSynthetic = "("\n', "motif_regexes"),
])
def test_invalid_cue_cli_reports_error_without_output_or_traceback(tmp_path, capsys, configuration, field):
    manuscript = tmp_path / "synthetic.md"
    manuscript.write_text("## One\n\nMara waits.\n", encoding="utf-8")
    (tmp_path / "lixity.toml").write_text(configuration, encoding="utf-8")
    destination = tmp_path / "report.json"
    destination.write_text("keep existing report", encoding="utf-8")
    assert main(["analyze", str(manuscript), "--project", str(tmp_path), "--json",
                 "-o", str(destination)]) == 1
    output = capsys.readouterr()
    assert output.out == "" and field in output.err and "Traceback" not in output.err
    assert destination.read_text(encoding="utf-8") == "keep existing report"


def test_valid_cues_keep_empty_capture_and_scoped_flag_semantics():
    assert compile_pattern("").findall("door") == []
    assert compile_pattern(r"(door)|(window)").findall("DOOR window") == [("DOOR", ""), ("", "window")]
    patterns = {"Folded": "(door)", "Exact": "(?-i:Door)"}
    result = api.analyze(
        '## One\n\nDOOR door. "Door"?\n',
        signal_keywords=patterns, motif_regexes=patterns,
        filter_verbs_regex=r"(door)|(window)", passive_regex="", nominal_regex="",
        dialogue_regex=r'"(Door)"(\?)?',
    )["metrics"]
    assert result["signal_counts"] == {"Folded": 3, "Exact": 1}
    assert result["chapters"][0]["motif_counts"] == {"Folded": 3, "Exact": 1}
    assert result["filter_count"] == 3 and result["dialog_words"] == 1
    assert result["passive_density"] == result["nominalization_density"] == 0.0


def test_signal_rules_follow_detected_language_and_allow_explicit_overrides():
    text = "## One\n\nThe door is open and there is a window in the house."
    project = {
        "language": "auto",
        "signal_keywords": {"Unscoped": "door"},
        "signal_keywords_by_language": {"en": {"Window": "window", "Disabled": ""}},
    }
    report = api.analyze(text, language="auto", project_config=project)
    assert report["meta"]["language"] == "en"
    assert report["metrics"]["signal_counts"] == {"Window": 1, "Disabled": 0}
    explicit = api.analyze(text, language="auto", project_config=project, signal_keywords={"Door": "door"})
    assert explicit["metrics"]["signal_counts"] == {"Door": 1}
    assert api.analyze(text, language="auto", project_config={"language": "auto", "signal_keywords": {"Door": "door"}})[
        "metrics"]["signal_counts"] == {"Door": 1}


def test_empty_localized_signal_table_clears_legacy_rules_for_its_language():
    text = "## One\n\nThe door is open."
    legacy = {"language": "en", "signal_keywords": {"Door": "door"}}
    assert api.analyze(text, project_config=legacy)["metrics"]["signal_counts"] == {"Door": 1}
    settings = {**legacy, "signal_keywords_by_language": {"en": {}}}
    assert api.analyze(text, project_config=settings)["metrics"]["signal_counts"] == {}


@pytest.mark.parametrize("localized", [
    {"unknown": {"Door": "door"}}, {"en": "door"}, {"en": {"Door": "("}},
])
def test_malformed_localized_signal_tables_fail_actionably(localized):
    with pytest.raises(ValueError, match="signal_keywords_by_language"):
        api.analyze("## One\n\nThe door is open.", project_config={"signal_keywords_by_language": localized})


@pytest.mark.parametrize(
    "language,text",
    [
        ("de", "## Kapitel 1\n\nDer Duft von frischem Kaffee und das kalte Licht drangen durch den Raum."),
        ("en", "## Chapter 1\n\nThe cold light and sweet scent of coffee filled the silent room."),
        ("fr", "## Chapitre 1\n\nLa lumière froide et le parfum doux du café remplissaient la pièce."),
        ("es", "## Capítulo 1\n\nLa luz fría y el aroma dulce del café llenaban la habitación."),
        ("it", "## Capitolo 1\n\nLa luce fredda e il profumo dolce del caffè riempivano la stanza."),
        ("pt", "## Capítulo 1\n\nA luz fria e o aroma doce do café enchiam o quarto."),
        ("nl", "## Hoofdstuk 1\n\nHet koude licht en de geur van koffie vulden de kamer."),
    ],
)
def test_sensory_cues_multilingual_coverage(language: str, text: str):
    result = api.analyze(text, language=language)["metrics"]
    assert result["sensory_count"] > 0
    assert result["sensory_density"] > 0.0
    assert result["chapters"][0]["sensory_count"] == result["sensory_count"]
    assert result["chapters"][0]["sensory_density"] == result["sensory_density"]



def test_language_cues_follow_detection_and_explicit_overrides():
    text = "## One\n\nThe door is open and there is a window in the house."
    project = {
        "passive_regex": "house",
        "cue_patterns_by_language": {
            "en": {"passive_regex": "door|window", "first_person_starters": ["The"]},
            "de": {"passive_regex": ""},
        },
    }

    def metrics(language, **kwargs):
        return api.analyze(text, language=language, project_config=project, **kwargs)["metrics"]

    assert metrics("auto")["passive_density"] == 2 * metrics("fr")["passive_density"] > 0
    assert metrics("auto")["first_person_start_rate"] == 100
    assert metrics("de")["passive_density"] == 0
    assert metrics("en", passive_regex="")["passive_density"] == 0


@pytest.mark.parametrize("table", [
    {"nl": {"passive_regex": "("}},
    {"de": {"pasive_regex": "wird"}},
    {"auto": {"sensory_regex": "cold"}},
    {"en": {"first_person_starters": "I"}},
    {"it": None},
])
def test_bad_language_cues_identify_the_table_even_in_another_edition(table):
    with pytest.raises(ValueError, match=f"cue_patterns_by_language[.]{next(iter(table))}"):
        api.analyze("## One\n\nThe door was opened.", project_config={"cue_patterns_by_language": table})


@pytest.mark.parametrize(("language", "text"), [
    ("en", "I'm here. We’re ready."), ("de", "Ich warte. Wir gehen."),
    ("es", "Yo espero. Nosotras salimos."), ("it", "Io aspetto. Noi partiamo."),
    ("fr", "J’attends. Nous partons."), ("pt", "Eu espero. Nós vamos."),
    ("nl", "Ik wacht. We gaan."),
])
def test_starter_preview_matches_saved_analysis(language, text):
    from lixity.analyzer import CorpusAnalyzer
    from lixity.config import apply_starter_preset
    from lixity.ui.settings import _starter_settings

    for inclusive in (False, True):
        table = apply_starter_preset({}, {language: inclusive})
        config = CorpusConfig(language=language, **table[language])
        metrics = CorpusAnalyzer(config).analyze_text(text)
        assert metrics.first_person_start_rate == (100 if inclusive else 50)
        assert "_starter_hits" not in metrics.model_dump()
        html = _starter_settings(None, config, metrics)
        assert "1 / 2" in html and "2 / 2" in html
        assert f'value="{int(inclusive)}" selected' in html


def test_starter_preset_preserves_other_project_rules(tmp_path):
    from lixity.config import (
        CUE_PATTERNS_BY_LANGUAGE as key,
    )
    from lixity.config import (
        apply_starter_preset,
        prepare_project_settings,
        read_explicit_project_config,
    )

    (tmp_path / "lixity.toml").write_text(
        '[cue_patterns_by_language.en]\npassive_regex = "got locked"\n'
        '[cue_patterns_by_language.de]\nfirst_person_starters = ["Mara"]\n',
        encoding="utf-8",
    )
    settings = read_explicit_project_config(tmp_path)
    for invalid in ({"en": "yes"}, {"generic": True}, {"de": False}, {"en": True, "de": True}):
        with pytest.raises(ValueError):
            apply_starter_preset(settings, invalid)
    table = apply_starter_preset(settings, {"en": True})
    prepare_project_settings(tmp_path, {key: table}).commit()
    saved = read_explicit_project_config(tmp_path)[key]
    assert saved["de"] == settings[key]["de"]
    assert saved["en"] == {"passive_regex": "got locked", "first_person_starters": ["i", "we"]}


@pytest.mark.parametrize("words", [[], ["Mara", "<Jonas>"]])
def test_custom_starters_require_explicit_replacement(words):
    from lixity.analyzer import CorpusAnalyzer
    from lixity.config import apply_starter_preset
    from lixity.ui.settings import _starter_settings

    config = CorpusConfig(language="de", first_person_starters=words)
    metrics = CorpusAnalyzer(config).analyze_text("Mara wartet. Ich gehe.")
    html = _starter_settings(None, config, metrics)
    assert 'value="custom" selected' in html and 'id="starter-editor" hidden' not in html
    if words:
        assert "1 / 2" in html and "Mara\n&lt;Jonas&gt;" in html
    else:
        assert "empty" in html
    with pytest.raises(ValueError, match="Custom sentence starters"):
        apply_starter_preset({"first_person_starters": words}, {"de": True})


@pytest.mark.parametrize("invalid", [[1], [""], ["a b"], [{}], [None]])
def test_custom_starters_reject_malformed_entries(invalid):
    from lixity.config import apply_starter_preset

    with pytest.raises(ValueError):
        apply_starter_preset({}, {"en": invalid})


def test_explicit_starter_edits_preserve_sibling_rules():
    from lixity.config import CUE_PATTERNS_BY_LANGUAGE, apply_starter_preset

    original = {"de": {"passive_regex": "war", "first_person_starters": ["ich"]},
                "en": {"first_person_starters": ["I"]}}
    for words in ([], ["Ich", "Wir", "Ich"]):
        saved = apply_starter_preset({CUE_PATTERNS_BY_LANGUAGE: original}, {"de": words})
        assert saved["de"] == {"passive_regex": "war", "first_person_starters": list(dict.fromkeys(words))}
        assert saved["en"] == original["en"]


def test_decomposed_custom_starter_matches_composed_manuscript():
    from lixity.analyzer import CorpusAnalyzer

    config = CorpusConfig(language="de", first_person_starters=["A\u0308nne"])
    metrics = CorpusAnalyzer(config).analyze_text("Änne wartet. Anna geht.")
    assert metrics.first_person_start_rate == 50
