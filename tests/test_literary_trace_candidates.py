"""Verify variable phrase candidates and their manuscript ranges."""

from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from lixity.literary_traces import literary_traces
from lixity.manuscript_editing import ManuscriptStore


def _report(root: Path, *passages: str) -> dict[str, Any]:
    source = root / "synthetic.md"
    text = "\n\n".join(f"## Kapitel {n}\n\n{passage}" for n, passage in enumerate(passages, 1))
    source.write_text(text, encoding="utf-8")
    store = ManuscriptStore(root, source, language="de")
    return literary_traces(store, sha256(text.encode()).hexdigest())


def test_case_and_spacing_do_not_create_a_variable_fill(tmp_path: Path) -> None:
    report = _report(tmp_path, "Hafen voller blauer Schiffe.", "HAFEN voller  BLAUER Schiffe.")
    names = {group["name"] for group in report["patterns"]}
    assert "blauer schiffe" in names
    assert not any(" … " in name for name in names)
    assert "hafen … schiffe" not in {group["name"] for group in report["ending"]}


def test_distinct_fills_preserve_exact_passage_offsets(tmp_path: Path) -> None:
    passages = ("🌊 Hafen voller Schiffe.", "Hafen voller blauer Schiffe.", "Hafen voller tiefblauer großer Schiffe.")
    report = _report(tmp_path, *passages)
    for catalogue in ("patterns", "ending"):
        frame = next(group for group in report[catalogue] if group["name"] == "hafen … schiffe")
        assert frame["count"] == 3
        assert frame["hits"][0][1] == 2  # A non-BMP character counts as one code point.
        assert [passages[i][a:b] for i, a, b in frame["hits"]] == [p[p.index("Hafen"):-1] for p in passages]


@pytest.mark.parametrize("later", [
    "Hafen voller, blauer Schiffe.",
    "Hafen voller alter großer blauer Schiffe.",
])
def test_variable_fill_respects_punctuation_and_word_limit(tmp_path: Path, later: str) -> None:
    report = _report(tmp_path, "Hafen birgt rote Schiffe.", later)
    assert "hafen … schiffe" not in {group["name"] for group in report["patterns"]}
