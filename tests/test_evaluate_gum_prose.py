"""Public-domain GUM audit contracts exercised only with synthetic CoNLL-U."""

import json
from hashlib import sha256

import pytest

from lixity.linguistic_models import SyntaxToken
from scripts import evaluate_gum_prose as audit


def _word(index, word, pos="NOUN", dep="root", feats="_", misc="_"):
    return f"{index}\t{word}\t_\t{pos}\t_\t{feats}\t0\t{dep}\t_\t{misc}"


def _block(number, text, words, scope="p"):
    return "\n".join([
        *([f"# newpar_block = {scope} (1 s)"] if scope else []),
        f"# sent_id = synthetic-{number}", "# s_type = decl", f"# text = {text}", *words,
    ])


def _sample():
    blocks = [_block(0, "Street", [_word(1, "Street")], "head")]
    for n in range(5):
        number = 4 + 6 * n
        blocks.append(_block(n + 1, "He left because she called.", [
            _word(1, "He", "PRON", "nsubj"),
            _word(2, "left", "VERB", "root", "VerbForm=Fin"),
            _word(3, "because", "SCONJ", "mark", misc=(
                f"Discourse=causal-cause:3->1:0:_|PDTB=Explicit:Contingency.Cause.Reason:because:{number}:_:_"
            )),
            _word(4, "she", "PRON", "nsubj"),
            _word(5, "called", "VERB", "advcl", "Tense=Past|VerbForm=Fin"),
            _word(6, ".", "PUNCT", "punct"),
        ], "p" if n in (0, 3) else None))
    return "\n\n".join(blocks).encode()


def test_reader_counts_every_marker_beyond_three_examples(tmp_path, monkeypatch, capsys):
    source = tmp_path / "synthetic.conllu"
    raw = _sample()
    source.write_bytes(raw)
    monkeypatch.setattr(audit, "ASSETS", {"synthetic": sha256(raw).hexdigest()})
    audit.main([str(source)])
    output = capsys.readouterr().out
    assert "He left" not in output and "Street" not in output
    result = json.loads(output)
    assert result["body_paragraphs"] == 2
    assert result["surface_tokens"] == 30
    assert result["sentence_types"] == {"decl": 5}
    assert result["structural_features"] == {"causal-cause": 5}
    assert "optional" not in result
    assert result["default"]["sentence_spans"]["exact_overlap"] == 5
    assert result["default"]["cue_counts"]["explanation"] == 5
    assert result["default"]["explicit_gdtb_cause_or_purpose"] == {
        "reference": 5, "measured": 5, "exact_overlap": 5, "reference_only": 0, "measured_only": 0,
    }
    assert len(result["default"]["marker_checks"]) == 5
    assert all(row["exact_overlap"] for row in result["default"]["marker_checks"])


def test_empty_nodes_and_multiword_wrappers_do_not_shift_markers():
    raw = _block(1, "Guests’ voices fell so that he could sleep.", [
        _word("1-2", "Guests’"), _word(1, "Guests"), _word(2, "’"),
        _word(3, "voices"), _word("3.1", "faded"), _word(4, "fell"),
        _word(5, "so", misc="PDTB=Explicit:Contingency.Purpose.Arg2-as-goal:so that:5-6:_:_"),
        _word(6, "that"), _word(7, "he"), _word(8, "could"), _word(9, "sleep"), _word(10, "."),
    ]).encode()
    ref = audit._parse(raw)
    assert len(ref.tokens) == 10
    assert ref.markers == {(0, 20, 27): ("synthetic-1", "Contingency.Purpose.Arg2-as-goal")}
    assert audit._check(ref)["explicit_gdtb_cause_or_purpose"]["exact_overlap"] == 1


@pytest.mark.parametrize(("before", "after"), [
    (b"# text = He left", b"# text = He came"),
    (b"she called.", b"she called. More."),
    (b":because:4:", b":because:5:"),
    (b":because:4:", b":bec:4:"),
    (b":because:4:", b":because:4,6:"),
    (b":because:4:", b":because:"),
    (b"# newpar_block = p", b"# newpar_block = head"),
])
def test_bad_token_or_connective_alignment_fails_before_scoring(before, after):
    with pytest.raises(ValueError):
        audit._parse(_sample().replace(before, after))


def test_equal_token_counts_can_hide_parser_disagreement(monkeypatch):
    ref = audit._parse(_block(1, "Cats play.", [
        _word(1, "Cats"), _word(2, "play", "VERB", "acl:relcl", "VerbForm=Fin"), _word(3, "."),
    ]).encode())
    tokens = (
        SyntaxToken(0, 0, 4, "Cats", "cat", "VERB", "VBZ", "Fin", "", "", 0, "ROOT"),
        SyntaxToken(1, 5, 9, "play", "play", "NOUN", "NN", "", "", "", 0, "relcl"),
        SyntaxToken(2, 9, 10, ".", ".", "PUNCT", ".", "", "", "", 0, "punct"),
    )
    monkeypatch.setattr(audit, "parse_tokens", lambda text, name: tokens)
    monkeypatch.setattr(audit, "model_identity", lambda model: {"model": model})
    results = audit._parser(ref, "mock")
    assert results["tokens"]["exact_overlap"] == 3
    assert results["finite_token_spans"] == {
        "reference": 1, "measured": 1, "exact_overlap": 0, "reference_only": 1, "measured_only": 1,
    }
    assert results["relative_heads"]["exact_overlap"] == 1


def test_rejects_modified_file_and_never_partially_reports(tmp_path, capsys):
    source = tmp_path / "GUM_fiction_time.conllu"
    source.write_bytes(_sample())
    with pytest.raises(SystemExit) as exc:
        audit.main([str(source)])
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out and "SHA-256" in captured.err
