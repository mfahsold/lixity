"""Integration boundaries for contextual literary cues and the published probes."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lixity.literary_traces import literary_traces
from lixity.manuscript_editing import ManuscriptStore
from scripts.evaluate_voice_cues import CUES, FIXTURES, SETS, evaluate


def _traces(root, language, text):
    source = root / "probe.md"
    source.write_text(f"## A\n\n{text}\n", encoding="utf-8")
    store = ManuscriptStore(root, source, language=language)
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
    ("en", "She whispered “because” twice.", "explanation", None),
    ("en", "I haven't seen him since the day we moved.", "explanation", None),
    ("en", "She left so that we could sleep.", "explanation", "so that"),
    ("en", "The word no was on the page.", "correction", None),
    ("en", "The wind would come again.", "fragment", None),
    ("en", "No, no, she cannot.", "correction", None),
    ("en", "Monday—no, Friday.", "correction", "no"),
])
def test_context_and_original_offsets(tmp_path, language, text, cue, marker):
    report = _traces(tmp_path, language, text)
    assert report["range_cue_method"] == "context/1"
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
