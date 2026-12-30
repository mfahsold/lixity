"""Synthetic controls for GermAnProse code point offsets and speech membership."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.evaluate_german_prose import evaluate, reference_mask


def _speech(text, *turns):
    return {
        "text": text,
        "direct_speech": {"gold": [{"spans": spans} for spans in turns], "trainee": []},
        "sentences": [], "tokens": [],
    }


def test_nested_and_discontinuous_speech_union_preserves_reporting_clause():
    text = "🌊 »O\u0308l«, sagte er, »und \u203aSalz\u2039.«"
    first, last = text.index("»"), text.rindex("»")
    nested = [text.index("\u203a"), text.index("\u2039") + 1]
    segments = [[first, text.index("«") + 1], [last, len(text)]]
    original, mask, turns = reference_mask(_speech(text, segments, [nested]))
    assert original == text
    assert len(turns) == 2 and len(turns[0]) == 2
    assert len(mask) == len(text)
    assert "".join(c for c, inside in zip(text, mask, strict=True) if inside) == "»O\u0308l«»und \u203aSalz\u2039.«"


@pytest.mark.parametrize("spans", [
    None, [], [None], [[0]], [[0, 1, 2]], [[-1, 2]], [[1, 1]], [[0, 9]], [[False, 3]],
    [[0.0, 2]], [[0, 3], [2, 4]], [[4, 5], [0, 2]], [[2, 3]],
])
def test_invalid_or_empty_gold_spans_are_rejected(spans):
    with pytest.raises(ValueError):
        reference_mask(_speech("Ab cd", spans))


@pytest.mark.parametrize("payload", [
    None, {}, {"text": "Hi", "direct_speech": {"trainee": [{"spans": [[0, 2]]}]}},
    _speech("Hi"), _speech(None, [[0, 2]]), _speech("", [[0, 2]]),
])
def test_missing_gold_does_not_count_as_an_unquoted_work(payload):
    with pytest.raises(ValueError):
        reference_mask(payload)


def test_typographical_quotes_and_gold_speech_are_distinct(tmp_path):
    one, two = tmp_path / "one.json", tmp_path / "two.json"
    one.write_text(json.dumps(_speech("»Halt!«", [[0, 7]])), encoding="utf-8")
    two.write_text(json.dumps(_speech("Lauf! Er nannte sie »Mond«.", [[0, 5]])), encoding="utf-8")
    result = evaluate([one, two])
    assert result["documents"] == 2
    assert result["works"]["one"]["segments_with_recognized_pair_at_edges"] == 1
    assert result["works"]["two"]["segments_with_recognized_pair_at_edges"] == 0
    assert result["pooled"]["tp"] == result["pooled"]["fp"] == result["pooled"]["fn"] == 1
    assert result["pooled"]["tn"] == 3
    assert "Mond" not in json.dumps(result)
    with pytest.raises(ValueError, match="distinct"):
        evaluate([one, one])
    two.write_bytes(one.read_bytes())
    with pytest.raises(ValueError, match="Repeated"):
        evaluate([one, two])


def test_direct_script_and_module_return_the_same_aggregate_without_private_text(tmp_path):
    root = Path(__file__).resolve().parents[1]
    source = tmp_path / "work.json"
    source.write_text(json.dumps(_speech("»Halt!«", [[0, 7]])), encoding="utf-8")
    for args in (["scripts/evaluate_german_prose.py"], ["-m", "scripts.evaluate_german_prose"]):
        result = subprocess.run(  # noqa: S603 - fixed local script and interpreter
            [sys.executable, *args, str(source)], cwd=root, env={**os.environ, "PYTHONPATH": "src"},
            capture_output=True, check=True, text=True,
        )
        assert not result.stderr and json.loads(result.stdout) == evaluate([source])
        assert "Halt" not in result.stdout and str(tmp_path) not in result.stdout
