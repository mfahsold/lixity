"""Integration boundaries for contextual literary cues and the published probes."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lixity.literary_traces import literary_traces
from lixity.manuscript_editing import ManuscriptStore
from scripts.evaluate_voice_cues import CUES, FIXTURES, SETS, evaluate


def _traces(root, language, text, settings=None):
    source = root / "probe.md"
    source.write_text(f"## A\n\n{text}\n", encoding="utf-8")
    store = ManuscriptStore(root, source, language=language, project_config=settings)
    return literary_traces(store, sha256(source.read_bytes()).hexdigest())


def test_initial_difficult_cases_are_regression_tests():
    result = evaluate("regression")
    for group in result["languages"].values():
        for cue in CUES:
            assert group[cue]["tp"] == group[cue]["tn"] == 4


def test_reproducible_evaluation_inputs_and_coverage():
    samples = Path(__file__).resolve().parents[1] / "samples"
    books = {lang: (samples / name).read_text(encoding="utf-8").splitlines()
             for lang, name in (("en", "pride-and-prejudice.md"), ("de", "effi-briest.md"))}
    unique = set()
    for name in SETS:
        cases = json.loads((FIXTURES / f"{name}.json").read_bytes())
        for case in cases:
            key = (case["language"], case["text"], case["cue"])
            assert key not in unique
            unique.add(key)
            assert case["cue"] in CUES
            if name == "holdout":
                assert case["text"] in books[case["language"]][case["line"] - 1]
            if name != "regression":
                assert case["reason"] and case["review_reason"]
                assert all(case[field] is None or type(case[field]) is bool for field in ("expected", "review"))
        scores = evaluate(name)["total"]
        assert scores["cases"] == len(cases)
        assert scores["unmapped"] == 0
        assert scores["uncertain"] == sum(x["expected"] is None or x.get("review", True) is None for x in cases)


@pytest.mark.parametrize(("language", "text", "cue", "marker"), [
    ("de", "»Warte.« Der letzte Zug.", "fragment", "Der"),
    ("de", "🌊 U\u0308ber der Bru\u0308cke, an der er stand.", "fragment", "U\u0308ber"),
    ("de", "Der Mann, der hier wohnte, ging.", "fragment", None),
    ("de", "Er sagte »weil«, weil er fror.", "explanation", "weil"),
    ("de", "Er fuhr auf vielen Wegen nach Hause.", "explanation", None),
    ("de", "»Weil es spät ist.«", "explanation", "Weil"),
    ("de", "Wohin fährst du denn?", "explanation", None),
    ("de", "Das letzte Wort.", "fragment", "Das"),
    ("de", "»Nein, nein, ich bleibe.«", "correction", None),
    ("de", "Ich schwieg, vielmehr schwieg das ganze Zimmer.", "correction", None),
    ("de", "Der Schnee sei ein Geschenk.", "fragment", None),
    ("de", "Er antwortete »nein«.", "correction", None),
    ("de", "»Ich meine jedes Wort.«", "correction", None),
    ("en", "Wait. Only the last train.", "fragment", "the"),
    ("en", "The woman who came in, sat down.", "fragment", None),
    ("en", "The train which he saw went past.", "fragment", None),
    ("en", "The train that he saw was late.", "fragment", None),
    ("en", "The train that he saw might leave.", "fragment", None),
    ("en", "To know that she would be married was enough.", "fragment", None),
    ("en", "All that way for a tin whistle?", "fragment", "All"),
    ("en", "The train that he saw.", "fragment", "The"),
    ("en", "The train which he saw.", "fragment", "The"),
    ("en", "The old clock that broke down.", "fragment", "The"),
    ("de", "Der Mann möchte ein Stück Kuchen.", "fragment", None),
    ("en", "She whispered “because” twice.", "explanation", None),
    ("en", "I haven't seen him since the day we moved.", "explanation", None),
    ("en", "She left so that we could sleep.", "explanation", "so that"),
    ("en", "She whispered so as to protect the child.", "explanation", "so as"),
    ("en", "He stopped so as not to disturb her.", "explanation", "so as"),
    ("en", "He did so as a favour.", "explanation", None),
    ("en", "We think so as well.", "explanation", None),
    ("en", "He left, for not a trace of fog was visible.", "explanation", "for"),
    ("en", "He hid, for not one witness could help.", "explanation", "for"),
    ("en", "She stayed there, for not a single day longer.", "explanation", None),
    ("en", "He answered, for Not a Moment Too Soon.", "explanation", None),
    ("en", "They stood for not a minute before she was back.", "explanation", None),
    ("en", "She waited, for not a minute. It was warm.", "explanation", None),
    ("en", "The word no was on the page.", "correction", None),
    ("en", "The wind would come again.", "fragment", None),
    ("en", "No, no, she cannot.", "correction", None),
    ("en", "Monday—no, Friday.", "correction", "no"),
])
def test_context_and_original_offsets(tmp_path, language, text, cue, marker):
    report = _traces(tmp_path, language, text)
    assert report["range_cue_method"] == "context/6"
    chapter, = report["chapters"]
    assert chapter["cue_counts"][cue] == int(marker is not None)
    if marker:
        (index, start, end, _words, a, b), = chapter["examples"][cue]
        assert index == 0 and start <= a < b <= end
        assert text[a:b] == marker and a == text.rindex(marker)


@pytest.mark.parametrize("language", ["es", "nl", "fr", "it", "pt", "generic"])
def test_profile_limits(tmp_path, language):
    report = _traces(tmp_path, language, "Mara.")
    if language == "generic":
        assert report["range_cue_method"] == "unavailable"
        assert not report["range_cues"]
    else:
        assert report["range_cue_method"] == "literal/1"
        assert report["chapters"][0]["cue_counts"]["fragment"] == 1


@pytest.mark.parametrize(("language", "text", "fragment"), [
    ("en", "The train left. The train ran. The train came. The train stood still. "
           "The train had gone. The door is open. The last train.", "The last train."),
    ("de", "Der Mann war im Haus. Die Frau kommt nach Hause. U\u0308ber der Brücke.", "U\u0308ber der Brücke."),
    # NFC reorders marks at the end of "war", leaving the predicate start exact.
    ("de", "Der Mann war\u0315\u0300 im Haus. Der letzte Zug.", "Der letzte Zug."),
])
def test_tense_overrides_cannot_add_or_hide_fragment_candidates(tmp_path, language, text, fragment):
    baseline = _traces(tmp_path, language, text)["chapters"][0]
    assert baseline["cue_counts"]["fragment"] == 1
    (_, start, end, *_), = baseline["examples"]["fragment"]
    assert text[start:end] == fragment
    for settings in (
        {"praeteritum_regex": r"\b(?:was|were|sagte|fragte)\b"},
        {"praesens_regex": r"\b(?:says|sagt)\b"},
        {"praesens_regex": "", "praeteritum_regex": ""},
        {"praeteritum_regex": r"\b(?:train|Brücke)\b"},
    ):
        project = {"cue_patterns_by_language": {language: settings}}
        chapter = _traces(tmp_path, language, text, project)["chapters"][0]
        assert chapter["cue_counts"] == baseline["cue_counts"]
        assert chapter["examples"]["fragment"] == baseline["examples"]["fragment"]


def test_fragment_predicates_include_excluded_and_nonindicative_groups(tmp_path, monkeypatch):
    from lixity import grammatical_tense
    from lixity.linguistic_models import SyntaxToken

    text = "„Der Mann war im Haus.“ Der Zug käme am Montag. U\u0308ber der Brücke."

    def annotate(clean, _model):
        start = clean.index("war")
        other = clean.index("käme")
        return (SyntaxToken(0, start, start + 3, "war", "sein", "AUX", "", "Fin", "Ind", "Past", 0, "ROOT"),
                SyntaxToken(1, other, other + 4, "käme", "kommen", "VERB", "", "Fin", "Sub", "Past", 1, "ROOT"))

    monkeypatch.setattr(grammatical_tense, "parse_tokens", annotate)
    monkeypatch.setattr(grammatical_tense, "parser_language", lambda _: "de")
    monkeypatch.setattr(grammatical_tense, "_CACHE", grammatical_tense._CACHE.copy())
    monkeypatch.setattr(grammatical_tense, "model_identity", lambda _: {"model": "de_test"})
    for scope in ("all", "narration"):
        settings = {"tense_model": "de_test", "tense_scope": scope}
        report = _traces(tmp_path, "de", text, settings)
        assert report["range_cue_model"] == {"model": "de_test"}
        chapter = report["chapters"][0]
        assert chapter["cue_counts"]["fragment"] == 1
        (_, start, end, *_), = chapter["examples"]["fragment"]
        assert text[start:end] == "U\u0308ber der Brücke."


@pytest.mark.parametrize(("language", "text", "tokens", "expected"), [
    ("de", "Mit den Händen auf dem Tisch, beide Schultern gesenkt.", [
        ("gesenkt", "VERB", "Part", 0, "ROOT"),
    ], True),
    ("de", "Der Junge, der lachte und winkte.", [
        ("Junge", "NOUN", "", 0, "ROOT"), ("lachte", "VERB", "Fin", 0, "rc"),
        ("winkte", "VERB", "Fin", 1, "cj"),
    ], True),
    ("en", "The kid who said he could swim.", [
        ("kid", "NOUN", "", 0, "ROOT"), ("said", "VERB", "Fin", 0, "relcl"),
        ("could", "AUX", "Fin", 3, "aux"), ("swim", "VERB", "Inf", 1, "ccomp"),
    ], True),
    ("en", "The train which he saw went past.", [
        ("train", "NOUN", "", 2, "nsubj"), ("saw", "VERB", "Fin", 0, "relcl"),
        ("went", "VERB", "Fin", 2, "ROOT"),
    ], False),
    ("en", "The train that arrived might leave.", [
        ("train", "NOUN", "", 3, "nsubj"), ("arrived", "VERB", "Fin", 0, "acl:relcl"),
        ("might", "AUX", "Fin", 3, "aux"), ("leave", "VERB", "Inf", 3, "ROOT"),
    ], False),
])
def test_fragment_uses_finite_predicates_outside_relative_clauses(tmp_path, monkeypatch, language, text, tokens, expected):
    from lixity import grammatical_tense
    from lixity.linguistic_models import SyntaxToken

    def annotate(clean, _model):
        return tuple(
            SyntaxToken(i, clean.index(word), clean.index(word) + len(word), word, word, pos, "", form,
                        "Ind" if form == "Fin" else "", "Past" if form == "Fin" else "", head, dep)
            for i, (word, pos, form, head, dep) in enumerate(tokens)
        )

    model = language + "_test"
    monkeypatch.setattr(grammatical_tense, "parse_tokens", annotate)
    monkeypatch.setattr(grammatical_tense, "parser_language", lambda _: language)
    monkeypatch.setattr(grammatical_tense, "_CACHE", grammatical_tense._CACHE.copy())
    monkeypatch.setattr(grammatical_tense, "model_identity", lambda _: {"model": model})
    chapter, = _traces(tmp_path, language, text, {"tense_model": model})["chapters"]
    assert chapter["cue_counts"]["fragment"] == int(expected)


def test_custom_tense_spans_respect_display_projection_and_mapping_failures(tmp_path):
    display = "Die Tu\u0308r war im Haus. 🌊 U\u0308ber der Bru\u0308cke."
    text = "Die *Tu\u0308r* war im Haus. 🌊 **U\u0308ber der Bru\u0308cke.**\n\nDer `Hut` im Haus."
    for settings in ({}, {"praeteritum_regex": r"(?=Über)"}, {"praesens_regex": r"\bBrücke\b"}):
        chapter = _traces(tmp_path, "de", text, settings)["chapters"][0]
        assert (chapter["mapped_sentences"], chapter["sentences"]) == (2, 3)
        assert chapter["cue_counts"]["fragment"] == 1
        (index, start, end, _, a, b), = chapter["examples"]["fragment"]
        assert index == 0
        assert display[start:end] == "🌊 U\u0308ber der Bru\u0308cke."
        assert display[a:b] == "U\u0308ber"


@pytest.mark.parametrize(("language", "cue", "text", "marker"), [
    ("de", "explanation", "Sie schrieb ⟦weil⟧ an die Wand.", None),
    ("de", "explanation", "U\u0308ber der Tür stand ⟦ weil ⟧. Er ging, weil er fror.", "weil"),
    ("en", "explanation", "She wrote ⟦because⟧ on the wall.", None),
    ("en", "correction", "She wrote ⟦or rather⟧ on the wall.", None),
    ("en", "explanation", "She said ⟦I left because the train came⟧.", "because"),
])
@pytest.mark.parametrize("pattern", [r"⟦([^⟧]+)⟧", r"⟦[^⟧]+⟧"])
def test_isolated_mentions_use_project_quotation_ranges(tmp_path, language, cue, text, marker, pattern):
    report = _traces(tmp_path, language, text, {"dialogue_regex": pattern})
    chapter, = report["chapters"]
    assert chapter["cue_counts"][cue] == int(marker is not None)
    if marker:
        (_, _, _, _, a, b), = chapter["examples"][cue]
        assert a == text.rindex(marker) and text[a:b] == marker


@pytest.mark.parametrize(("language", "text", "tokens", "expected"), [
    ("en", "The last trains.", [("The", "DET", 2), ("last", "ADJ", 2), ("trains", "NOUN", 2)], "trains"),
    ("en", "Blue lights!", [("Blue", "ADJ", 1), ("lights", "NOUN", 1)], "lights"),
    ("de", "Mystische Richtung?", [("Mystische", "ADJ", 1), ("Richtung", "NOUN", 1)], "Richtung"),
    ("de", "Zarte Blu\u0308ten.", [("Zarte", "ADJ", 1), ("Blüten", "NOUN", 1)], "Blu\u0308ten"),
    ("de", "Warte.", [("Warte", "NOUN", 0)], None),
    ("en", "Wait here.", [("Wait", "VERB", 0), ("here", "ADV", 0)], None),
    ("en", "Blue lights shine.", [("Blue", "ADJ", 1), ("lights", "NOUN", 2), ("shine", "VERB", 2)], None),
    ("de", "Viel Spaß noch.", [("Viel", "ADJ", 1), ("Spaß", "NOUN", 1), ("noch", "ADV", 1)], None),
])
def test_nominal_fragment_requires_complete_modified_noun_root(tmp_path, monkeypatch, language, text, tokens, expected):
    from lixity import grammatical_tense as gt
    from lixity.linguistic_models import SyntaxToken

    def annotate(clean, _model):
        return tuple(
            SyntaxToken(i, clean.index(word), clean.index(word) + len(word), word, word, pos, "",
                        "Fin" if pos == "VERB" else "", "", "", head, "ROOT" if head == i else "amod")
            for i, (word, pos, head) in enumerate(tokens)
        )

    monkeypatch.setattr(gt, "parse_tokens", annotate)
    monkeypatch.setattr(gt, "parser_language", lambda _: language)
    monkeypatch.setattr(gt, "model_identity", lambda model: {"model": model})
    monkeypatch.setattr(gt, "_CACHE", gt._CACHE.copy())
    report = _traces(tmp_path, language, text, {"tense_model": language + "_nominal"})
    assert report["range_cue_method"] == "context/7"
    chapter, = report["chapters"]
    assert chapter["cue_counts"]["fragment"] == int(expected is not None)
    if expected:
        (_, _, _, _, a, b), = chapter["examples"]["fragment"]
        assert text[a:b] == expected


@pytest.mark.parametrize(("language", "first", "separator", "second", "marker"), [
    ("de", "Ich wollte gehen.", " ", "Nein, ich musste gehen.", "Nein"),
    ("de", "Wir könnten gehen.", " ", "Nein, wir müssten gehen.", "Nein"),
    ("de", "Ich wäre geblieben.", "\n\n", "Nein, ich wäre gegangen.", "Nein"),
    ("de", "Ich wollte mir nicht helfen lassen.", "\n\n", "Stimmt so auch nicht.", "Stimmt so auch nicht"),
    ("de", "Ich wollte über die Bru\u0308cke.", "\n\n", "Nein, ich musste über die Brücke.", "Nein"),
    ("de", "»Ich wollte bleiben.", " ", "Nein, ich wollte gehen.«", "Nein"),
    ("de", "Es war Dienstag.", " ", "Nein, es war Mittwoch.", "Nein"),
    ("en", "I wanted to go.", "\n\n", "No, I had to go.", "No"),
    ("en", "I could leave.", " ", "No, I had to leave.", "No"),
    ("en", "“I couldn't stay.", " ", "No, I wouldn’t stay.”", "No"),
    ("en", "It was red.", " ", "No, it was blue.", "No"),
    ("en", "I was proud.", " ", "That's not quite right.", "That's not quite right"),
    ("en", "I had a choice.", " ", "I take that back.", "I take that back"),
])
def test_repair_uses_the_previous_mapped_sentence(tmp_path, language, first, separator, second, marker):
    chapter, = _traces(tmp_path, language, first + separator + second)["chapters"]
    context = "in_quotation" if first.startswith(("»", "“")) else "outside_quotation"
    index = int(separator == "\n\n")
    offset = 0 if index else len(first + separator)
    for row in (chapter, chapter["contexts"][context]):
        assert row["sentences"] == 2
        assert row["cue_counts"]["correction"] == 1
        (i, start, end, _words, a, b), = row["examples"]["correction"]
        assert (i, start, end) == (index, offset, offset + len(second))
        assert second[a - offset:b - offset] == marker
        assert row["correction_context"] == [(0, 0, len(first))]


@pytest.mark.parametrize(("language", "text"), [
    ("de", "Nein, das wollte ich nie."),
    ("de", "Ich wollte gehen. Nein, das wollte ich nie."),
    ("de", "Ich wollte gehen. Nein, ich wollte gehen."),
    ("de", "Ich wollte gehen. Nein, ich musste schweigen."),
    ("de", "Ich wollte gehen. Nein, sie musste gehen."),
    ("de", "Ich wollte gehen. Nein, nein, ich musste gehen."),
    ("de", "Ich wollte gehen? Nein, ich musste gehen."),
    ("de", "Ich wollte gehen.\n\n— Nein, ich musste gehen."),
    ("de", "Ich wollte gehen.\n\n## B\n\nNein, ich musste gehen."),
    ("de", "Ich wollte gehen.\n\n***\n\nNein, ich musste gehen."),
    ("de", "Ich wollte gehen.\n***\nNein, ich musste gehen."),
    ("de", "Ich wollte gehen.\n### Schnitt\nNein, ich musste gehen."),
    ("de", "Ich wollte gehen.\n> Er schwieg.\nNein, ich musste gehen."),
    ("de", "Ich wollte gehen.\n\n> Er schwieg.\n\nNein, ich musste gehen."),
    ("de", "Ich wollte gehen.\n\nDie Uhr tickte. Nein, ich musste gehen."),
    ("de", "»Ich wollte gehen.« »Nein, ich musste gehen.«"),
    ("de", "»Ich wollte gehen.«\n\n»Nein, ich musste gehen.«"),
    ("de", "»Ich wollte gehen.«\n\n»Stimmt so nicht.«"),
    ("de", "Ich wollte gehen. »Nein, ich musste gehen.«"),
    ("de", "»Ich wollte gehen. Nein, ich musste gehen."),
    ("en", "I wanted to go. No, I had to eat."),
    ("en", "I wanted to go. No, I had to go?"),
    ("en", "I wanted to go. No, she had to go."),
    ("en", "I wanted to go. No, no, I had to go."),
    ("en", "I wanted to go. No, I never said that."),
    ("en", "I wanted to go. No, I had to go to school."),
    ("en", "I couldn't leave. No, I could not leave."),
    ("en", "“I wanted to go.” “No, I had to go.”"),
    ("en", "“I was curious.” “That's not quite right.”"),
    ("en", "I wanted to go.\n\n## B\n\nNo, I had to go."),
])
def test_repair_does_not_infer_speaker_or_topic_changes(tmp_path, language, text):
    for chapter in _traces(tmp_path, language, text)["chapters"]:
        assert chapter["cue_counts"]["correction"] == 0
        assert "correction_context" not in chapter


def test_context_sampling_keeps_cue_and_prior_indices_in_sync(tmp_path):
    pairs = [
        "It was red. No, it was blue.",
        "I wanted to wait. No, I had to wait.",
        "Monday, or rather Tuesday.",
        "I wanted to sleep. No, I had to sleep.",
        "It was cold. No, it was warm.",
    ]
    chapter, = _traces(tmp_path, "en", "\n\n".join(pairs))["chapters"]
    for row in (chapter, chapter["contexts"]["outside_quotation"]):
        assert row["cue_counts"]["correction"] == 5
        assert [hit[0] for hit in row["examples"]["correction"]] == [0, 2, 4]
        assert row["correction_context"] == [(0, 0, len("It was red.")), None, (4, 0, len("It was cold."))]


def test_repair_respects_custom_quote_boundaries_and_tense_overrides(tmp_path):
    config = {"dialogue_regex": r"⟦([^⟧]+)⟧", "praesens_regex": "", "praeteritum_regex": ""}
    body = "⟦Ich wollte gehen.⟧\n\n⟦Nein, ich musste gehen.⟧\n\n⟦Ich wollte gehen. Nein, ich musste gehen.⟧"
    chapter, = _traces(tmp_path, "de", body, config)["chapters"]
    spoken = chapter["contexts"]["in_quotation"]
    assert spoken["cue_counts"]["correction"] == chapter["cue_counts"]["correction"] == 1
    (idx, start, end), = spoken["correction_context"]
    assert idx == 2 and body.split("\n\n")[idx][start:end] == "⟦Ich wollte gehen."


@pytest.mark.parametrize(("language", "text", "expected"), [
    ("de", "🌊 Sie sagte: Ich bleibe.", "Sie sagte"),
    ("de", "Kommst du? fragte sie.", "fragte sie"),
    ("de", "Ich bleibe, sagte er, bis morgen.", "sagte er"),
    ("en", "Stay, she whispered.", "she whispered"),
    ("en", "Are you ready? he asked.", "he asked"),
    ("en", "Mira replied: I am ready.", "Mira replied"),
    ("de", "Er sagte, dass sie bleibt.", None),
    ("de", "»Kommst du?« fragte sie.", None),
    ("en", "She asked whether I was ready.", None),
    ("en", "“Stay,” she whispered.", None),
    ("en", "She said: “Stay.”", None),
    ("en", "Will you come?\n\nHe asked.", None),
])
def test_unmarked_speech(tmp_path, language, text, expected):
    chapter = _traces(tmp_path, language, text)["chapters"][0]
    assert chapter["cue_counts"]["unmarked"] == int(expected is not None)
    if expected:
        assert chapter["contexts"]["outside_quotation"]["cue_counts"]["unmarked"] == 1
        [(index, start, end, _, a, b)] = chapter["examples"]["unmarked"]
        assert index == 0 and start <= a < b <= end and text[a:b] == expected


@pytest.mark.parametrize(("language", "text", "cue", "expected"), [
    ("de", "Der Zug, der hier hielt, mit den roten Türen.", "fragment", True),
    ("de", "Der Zug, der hier hielt, war leer.", "fragment", False),
    ("en", "The house, which was empty, with the blue door.", "fragment", True),
    ("en", "The house, which was empty, was sold.", "fragment", False),
    ("de", "Es ging darum, leise zu sein.", "explanation", False),
    ("de", "Es regnete, darum blieb sie.", "explanation", True),
    ("en", "So that was the answer.", "explanation", False),
    ("en", "She ran so that he could rest.", "explanation", True),
    ("en", "Since he left, she has lived alone.", "explanation", False),
    ("en", "Since he was tired, he rested.", "explanation", True),
])
def test_clause_context(tmp_path, language, text, cue, expected):
    assert _traces(tmp_path, language, text)["chapters"][0]["cue_counts"][cue] == int(expected)
