"""Historical sentence boundary diagnostics with invented CoNLL examples."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.evaluate_dta import evaluate, parse


def _sample(*units):
    return "\n\n".join("\n".join(f"{word} NN B-NC" for word in unit.split()) for unit in units).encode()


def test_internal_ends_only_and_reconstruction_uses_no_reference_breaks(tmp_path):
    source = tmp_path / "work.conll"
    raw = _sample("🌊 Dr . Heine wartete .", "Mara lief", "Er schwieg .")
    source.write_bytes(raw)
    result = evaluate([source])
    assert result["works"]["work"]["sha256"] == hashlib.sha256(raw).hexdigest()
    assert result["works"]["work"]["sentences"] == 3
    attached, spaced = (result["pooled"][k] for k in ("attached", "spaced"))
    assert attached == {"boundaries": 2, "tp": 1, "fp": 0, "fn": 1, "f1": 2 / 3, "precision": 1, "recall": 0.5}
    assert spaced == {"boundaries": 2, "tp": 1, "fp": 1, "fn": 1, "f1": 0.5, "precision": 0.5, "recall": 0.5}
    assert source.read_bytes() == raw
    assert "Heine" not in json.dumps(result)


def test_ordinal_range_does_not_inflate_boundaries_and_empty_precision_remains_unavailable(tmp_path):
    a, b = tmp_path / "a.conll", tmp_path / "b.conll"
    a.write_bytes(_sample("Vom 2. bis 4. Mai .", "Danach ."))
    b.write_bytes(_sample("Am Tor", "im Regen"))
    result = evaluate([a, b])
    assert result["works"]["a"]["attached"]["f1"] == 1
    assert result["works"]["b"]["spaced"]["precision"] is None
    assert result["pooled"]["attached"] == result["pooled"]["spaced"]
    assert result["pooled"]["attached"]["boundaries"] == 2
    assert result["pooled"]["attached"]["f1"] == 2 / 3


@pytest.mark.parametrize("raw", [
    b"", b"\xff", _sample("Single sentence only ."), b"bad row\n\nword NN O",
    b"bad NN !\n\nword NN O", b"bad\x00 NN O\n\nword NN O",
])
def test_invalid_or_inadequate_controls_stop(raw):
    with pytest.raises(ValueError):
        parse(raw)


def test_duplicate_works_cannot_weight_the_result_twice(tmp_path):
    a, b = tmp_path / "a.conll", tmp_path / "b.conll"
    a.write_bytes(_sample("Er blieb .", "Niemand rief ."))
    b.write_bytes(a.read_bytes().replace(b"\n", b"\r\n"))
    with pytest.raises(ValueError, match="distinct"):
        evaluate([a, a])
    with pytest.raises(ValueError, match="Repeated"):
        evaluate([a, b])


def test_direct_script_and_module_do_not_print_input_or_partial_scores(tmp_path):
    work = tmp_path / "book.conll"
    work.write_bytes(_sample("Mara blieb .", "Tom rief ."))
    invalid = tmp_path / "private.conll"
    invalid.write_bytes(b"Invalid source")
    for args, files in ((["scripts/evaluate_dta.py"], [work]), (["-m", "scripts.evaluate_dta"], [work, invalid])):
        result = subprocess.run(  # noqa: S603 - fixed interpreter and local script
            [sys.executable, *args, *map(str, files)], cwd=Path(__file__).resolve().parents[1],
            env={**os.environ, "PYTHONPATH": "src"}, capture_output=True, check=False, text=True,
        )
        if invalid in files:
            assert result.returncode == 2 and not result.stdout
        else:
            assert result.returncode == 0 and json.loads(result.stdout) == evaluate([work])
        assert all(word not in result.stdout + result.stderr for word in (
            "Mara", "Invalid source", "private.conll", str(tmp_path), "Traceback",
        ))
