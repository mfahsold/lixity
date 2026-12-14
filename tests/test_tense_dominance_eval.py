"""Controls for the paired UD dominance audit using synthetic morphology."""

import json
import sys

import pytest

from scripts import evaluate_tense_dominance as audit


def _sentence(kinds: str) -> str:
    """One present (p) or past (a) lexical verb for each symbol."""
    forms = {"p": ("walk", "Pres"), "a": ("walked", "Past")}
    rows = []
    for i, kind in enumerate(kinds, 1):
        word, tense = forms[kind]
        features = f"Mood=Ind|Tense={tense}|VerbForm=Fin"
        rows.append(f"{i}\t{word}\t_\tVERB\t_\t{features}\t_\t_\t_\t_")
    return "\n".join(rows)


def _file(tmp_path, *blocks):
    path = tmp_path / "synthetic-only.conllu"
    path.write_text("\n\n".join(blocks), encoding="utf-8-sig", newline="\r\n")
    return path


def test_references_disagree_on_strict_boundary_and_only_one_direction_changes(tmp_path):
    path = _file(tmp_path, _sentence("ppaaa"), _sentence("pppaa"))
    result = audit.evaluate(path, "en", {})
    assert result["paragraphs"] is None
    stats = result["sentences"]
    assert stats["raw_eligible"] == stats["gold_eligible"] == 2
    assert stats["raw_changed"] == 1
    assert stats["mirror_failures_before"] == 2
    assert stats["mirror_failures_after"] == 0
    assert (stats["strict_before"], stats["strict_after"]) == (1, 2)
    assert (stats["strict_gains"], stats["strict_losses"]) == (1, 0)
    assert (stats["plurality_before"], stats["plurality_after"]) == (1, 0)
    assert (stats["plurality_gains"], stats["plurality_losses"]) == (0, 1)


def test_sensitivity_uses_default_mixture_not_the_dominance_band(tmp_path):
    # 3:9 is exactly one quarter, 3:3 survives a deletion and 1:1 lacks support.
    path = _file(tmp_path, _sentence("ppp" + "a" * 9), _sentence("pppaaa"), _sentence("pa"))
    stats = audit.evaluate(path, "en", {})["sentences"]
    assert (stats["raw_eligible"], stats["raw_mixed"], stats["raw_sensitive"]) == (3, 2, 1)


def test_rematch_marked_paragraphs_and_never_cross_a_document_boundary(tmp_path, monkeypatch):
    matched = []

    def spans(self, text):
        matched.append(text)
        return [], []

    monkeypatch.setattr(audit.TenseMatcher, "spans", spans)
    path = _file(tmp_path, _sentence("p"), "# newdoc id = x\n# newpar id = x1\n" + _sentence("p"),
                 _sentence("a"), "# newdoc_id = y\n" + _sentence("aa"),
                 "# newpar", "# unrelated metadata", _sentence("pp"))
    result = audit.evaluate(path, "en", {})
    assert result["sentences"]["units"] == 5
    assert result["paragraphs"]["units"] == result["paragraphs"]["gold_eligible"] == 2
    assert matched == ["walk", "walk", "walked", "walk walked", "walked walked", "walk walk", "walk walk"]


def test_missing_includes_unaligned_and_ambiguous_spans(tmp_path, monkeypatch):
    def spans(self, text):
        assert text == "walk walked"
        return [(0, 4), (0, 11)], [(5, 11)]

    monkeypatch.setattr(audit.TenseMatcher, "spans", spans)
    data = _sentence("pa")
    path = _file(tmp_path, data, "# text = x\n" + data)
    stats = audit.evaluate(path, "en", {})["sentences"]
    assert stats["unaligned"] == stats["raw_eligible"] == 1
    assert stats["gold_eligible"] == stats["missing"] == 2
    assert stats["strict_before"] == stats["strict_after"] == 0


def test_omissions_can_cause_real_losses_against_the_strict_reference(tmp_path, monkeypatch):
    # Missing one past verb changes the predicted past share from 4/6 to 3/5.
    def spans(self, text):
        return [(0, 4), (5, 9)], [(10, 16), (17, 23), (24, 30)]

    monkeypatch.setattr(audit.TenseMatcher, "spans", spans)
    stats = audit.evaluate(_file(tmp_path, _sentence("ppaaaa")), "en", {})["sentences"]
    assert stats["gold_eligible"] == 1 and stats["missing"] == 0
    assert stats["strict_losses"] == stats["plurality_losses"] == 1


def test_auxiliaries_and_ambiguous_tenses_cannot_supply_gold_verb_pairs(tmp_path):
    data = _sentence("pa")
    path = _file(tmp_path, data.replace("VERB", "AUX", 1), data.replace("Tense=Pres", "Tense=Past,Pres"))
    stats = audit.evaluate(path, "en", {})["sentences"]
    assert stats["raw_eligible"] == 2
    assert stats["gold_eligible"] == stats["missing"] == 0


def test_cli_exposes_aggregates_without_source_text_or_paths(tmp_path, monkeypatch, capsys):
    path = _file(tmp_path, _sentence("ppaaa"))
    monkeypatch.setattr(sys, "argv", [
        "audit", "--conllu", str(path), "--language", "en", "--corpus", "fixture",
        "--source", "synthetic", "--license", "test-only", "--release", "local",
    ])
    audit.main()
    output = capsys.readouterr().out
    assert json.loads(output)["sentences"]["units"] == 1
    assert "walked" not in output and path.name not in output
    path.write_bytes(b"private-string\xff")
    with pytest.raises(SystemExit) as exc:
        audit.main()
    assert exc.value.code == 2
    diagnostic = capsys.readouterr().err
    assert "UTF-8" in diagnostic and path.name not in diagnostic and "private-string" not in diagnostic
