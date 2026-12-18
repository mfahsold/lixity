"""Synthetic CoNLL-U controls for the offline lexical cue audit."""

import hashlib
import json
import sys
from types import SimpleNamespace

import pytest

from scripts import check_linguistic_corpus as corpus
from scripts import evaluate_lexical_anchors as audit
from scripts.check_linguistic_corpus import read_conllu

PRESENT = "Mood=Ind|Tense=Pres|VerbForm=Fin"
PAST = "Mood=Ind|Tense=Past|VerbForm=Fin"


def _row(identifier, form, pos="_", features="_", misc="_", *, head="_", relation="_"):
    return f"{identifier}\t{form}\t_\t{pos}\t_\t{features}\t{head}\t{relation}\t_\t{misc}"


def _file(tmp_path, *sentences):
    path = tmp_path / "synthetic-path-marker.conllu"
    path.write_text("\n\n".join(sentences), encoding="utf-8-sig")
    return path


def _score(sentence, *, present=(), past=()):
    return audit.score_sentence(sentence, SimpleNamespace(spans=lambda text: (present, past)))


def test_comment_blocks_do_not_produce_sentences_or_consume_sentence_numbers(tmp_path):
    comments = "# sent_id = ignored\n# text = metadata only\n\n# note"
    assert list(read_conllu("\ufeff" + comments)) == []
    with pytest.raises(ValueError, match="No CoNLL-U sentences"):
        audit.evaluate(_file(tmp_path, comments), "en", {})
    first, second = read_conllu("\n\n".join([
        comments, _row(1, "one"), comments, _row(1, "two"), comments,
    ]))
    assert (first.sent_id, second.sent_id) == ("generated-1", "generated-2")


def test_multiword_range_is_bounded_before_allocating_components(monkeypatch):
    def unexpected_range(*_):
        pytest.fail("A range larger than the word count must never be expanded")

    monkeypatch.setattr(corpus, "range", unexpected_range, raising=False)
    with pytest.raises(ValueError, match="Multiword token range"):
        list(read_conllu(_row("1-1000000000", "test") + "\n" + _row(1, "test")))


def test_multiword_ranges_must_cover_distinct_existing_words():
    rows = [_row(i, str(i)) for i in (1, 2, 3, 4)]
    with pytest.raises(ValueError, match="Overlapping"):
        list(read_conllu("\n".join([_row("1-2", "12"), _row("2-3", "23"), *rows])))
    with pytest.raises(ValueError, match="missing word records"):
        list(read_conllu("\n".join([_row("4-5", "45"), *rows])))
    valid, = read_conllu("\n".join([_row("1-2", "12"), *rows[:2], _row("3-4", "34"), *rows[2:]]))
    assert valid.text == "12 34"


def test_unaligned_authoritative_text_keeps_gold_counts_without_predicting(tmp_path):
    aligned = "\n".join([
        "# text = Lóra  walked.", _row(1, "Lóra", "PROPN"), _row(2, "walked", "VERB", PAST),
        _row(3, ".", "PUNCT"),
    ])
    mismatch = aligned.replace("walked.", "walks.")
    good, bad = read_conllu(aligned + "\n\n" + mismatch)
    assert good.text == "Lóra  walked."
    assert (good.words[1].start, good.words[1].end) == (6, 12)
    assert bad.source_error == "surface_text_mismatch"
    assert bad.text == "Lóra  walks."
    # Neither the authoritative text nor a reconstruction is eligible for prediction.
    counts = audit.score_sentence(bad, SimpleNamespace(spans=lambda _: pytest.fail("unaligned")))
    assert counts["cues"] == 0
    assert counts["finite"] == counts["indicative"] == counts["unaligned_finite"] == 1

    report = audit.evaluate(_file(tmp_path, aligned, mismatch), "en", {})
    assert report["counts"]["sentences"] == 2
    assert report["counts"]["unaligned_sentences"] == report["counts"]["cues"] == 1
    assert report["finite_coverage"] == report["indicative_coverage"] == 0.5
    assert report["cue_support"] == report["single_verb_agreement"] == 1.0


def test_absent_denominators_are_unknown(tmp_path):
    report = audit.evaluate(_file(tmp_path, _row(1, "Qvyn", "PROPN")), "en", {})
    assert report["counts"]["cues"] == report["counts"]["finite"] == 0
    assert report["cue_support"] is report["finite_coverage"] is None
    assert report["indicative_coverage"] is report["single_verb_agreement"] is None


def test_multiword_surface_can_support_one_finite_auxiliary(tmp_path):
    data = "\n".join([
        _row("1-2", "I'm"), _row(1, "I", "PRON"), _row(2, "'m", "AUX", PRESENT),
        _row("2.1", "omitted", "VERB", PAST),
        _row(3, "calm", "ADJ", misc="SpaceAfter=No"), _row(4, ".", "PUNCT"),
    ])
    sentence, = read_conllu(data)
    assert sentence.text == "I'm calm."
    assert [(w.start, w.end) for w in sentence.words] == [(0, 3), (0, 3), (4, 8), (8, 9)]
    assert _score(sentence, present=[(1, 3)])["partial_surface"] == 1
    report = audit.evaluate(_file(tmp_path, data), "en", {})
    counts = report["counts"]
    assert counts["cues"] == counts["finite"] == counts["multiword_anchored"] == 1
    assert counts["indicative_anchored"] == 1
    assert report["single_verb_agreement"] is None


def test_conflicting_duplicates_and_multi_finite_spans_remain_in_support_denominator(tmp_path, monkeypatch):
    data = "\n".join([
        _row(1, "She", "PRON"), _row(2, "walks", "VERB", PRESENT),
        _row(3, "and", "CCONJ"), _row(4, "runs", "VERB", PRESENT),
    ])

    def spans(self, text):
        assert text == "She walks and runs"
        return [(4, 9), (0, 18)], [(4, 9)]

    monkeypatch.setattr(audit.TenseMatcher, "spans", spans)
    report = audit.evaluate(_file(tmp_path, data), "en", {})
    counts = report["counts"]
    assert counts["duplicate"] == counts["multiple_finite"] == counts["anchored"] == 1
    assert report["cue_support"] == 1 / 3
    assert report["finite_coverage"] == report["indicative_coverage"] == 1 / 2
    assert report["single_verb_agreement"] is None


def test_imperative_mood_and_imperfect_tense_are_separate():
    sentence, = read_conllu("\n".join([
        _row(1, "Anda", "VERB", "Mood=Imp|VerbForm=Fin"),
        _row(2, "andaba", "VERB", "Mood=Ind|Tense=Imp|VerbForm=Fin"),
    ]))
    counts = _score(sentence, present=[(0, 4)], past=[(5, 11)])
    assert counts["anchored"] == counts["finite"] == 2
    assert counts["imperative_anchored"] == counts["indicative_anchored"] == 1
    assert counts["simple_compared"] == counts["simple_agree"] == 1
    assert _score(sentence, present=[(5, 11)])["simple_agree"] == 0


@pytest.mark.parametrize(("rows", "indicative"), [
    ([_row(1, "was", "AUX", PAST)], 1),
    ([_row(1, "She", "PRON"), _row(2, "walked", "VERB", PAST)], 1),
    ([_row(1, "walked", "VERB", "VerbForm=Fin")], 0),
    ([_row(1, "read", "VERB", "Mood=Ind|Tense=Past,Pres|VerbForm=Fin")], 0),
])
def test_finite_support_alone_does_not_allow_tense_comparison(rows, indicative):
    sentence, = read_conllu("\n".join(rows))
    counts = _score(sentence, past=[(0, len(sentence.text))])
    assert counts["anchored"] == counts["finite"] == 1
    assert counts["indicative_anchored"] == counts["indicative"] == indicative
    assert counts["simple_compared"] == 0


@pytest.mark.parametrize(("pos", "features", "reason"), [
    ("_", "_", "unknown_morphology"),
    ("VERB", "Mood=Ind|Tense=Pres", "unknown_morphology"),
    ("AUX", "VerbForm=Fin,Inf", "unknown_morphology"),
    ("VERB", "VerbForm=Part", "nonfinite_only"),
    ("NOUN", "_", "no_verb"),
])
def test_unsupported_cues_keep_their_reason(pos, features, reason):
    sentence, = read_conllu(_row(1, "test", pos, features))
    counts = _score(sentence, present=[(0, 4)])
    assert counts["cues"] == counts[reason] == 1
    assert counts["finite"] == counts["anchored"] == 0


def test_cli_outputs_aggregates_hash_and_explicit_provenance_only(tmp_path, monkeypatch, capsys):
    path = _file(tmp_path, "\n".join([
        "# sent_id = synthetic-id-marker", "# text = Qvzara walked.",
        _row(1, "Qvzara", "PROPN"), _row(2, "walked", "VERB", PAST), _row(3, ".", "PUNCT"),
    ]))
    labels = {"corpus": "synthetic", "release": "test", "source": "fixture", "license": "test-only"}
    args = ["audit", "--conllu", str(path), "--language", "en"]
    for key, value in labels.items():
        args.extend(["--" + key, value])
    monkeypatch.setattr(sys, "argv", args)
    audit.main()
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert captured.err == ""
    assert report["schema_version"] == "lexical-anchor-audit/1"
    assert report["caller_supplied_provenance"] == labels
    assert report["corpus_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report["counts"]["sentences"] == report["counts"]["simple_agree"] == 1
    assert all(value not in captured.out for value in (path.name, "synthetic-id-marker", "Qvzara", "walked"))
    assert list(tmp_path.iterdir()) == [path]

    path.write_bytes(b"")
    with pytest.raises(SystemExit) as exc:
        audit.main()
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "No CoNLL-U sentences" in captured.err


@pytest.mark.parametrize("command", [audit.main, corpus.main])
@pytest.mark.parametrize(("data", "diagnostic"), [
    (None, "Cannot read"),
    (b"secret-marker\xff", "UTF-8"),
    (_row("secret-marker", "token").encode(), "word identifier"),
])
def test_cli_diagnostics_exclude_file_paths_and_invalid_content(
    tmp_path, monkeypatch, capsys, command, data, diagnostic,
):
    path = tmp_path / "secret-path-marker.conllu"
    if data is not None:
        path.write_bytes(data)
    args = ["audit", "--conllu", str(path), "--language", "en", "--corpus", "synthetic",
            "--source", "fixture", "--license", "test-only", "--release", "test"]
    if command is corpus.main:
        monkeypatch.setattr(corpus, "model_identity", lambda _: {"language": "en"})
        args.extend(["--model", "test-only"])
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit) as exc:
        command()
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert diagnostic in captured.err
    assert path.name not in captured.err and "secret-marker" not in captured.err


def test_local_model_and_unexpected_errors_do_not_echo_internal_details(tmp_path, monkeypatch):
    def missing_model(_):
        raise ValueError("secret-marker")

    monkeypatch.setattr(corpus, "model_identity", missing_model)
    with pytest.raises(ValueError, match="local model") as exc:
        corpus.check_corpus(tmp_path / "unused", "en", "test", limit=1, provenance={})
    assert "secret-marker" not in corpus.corpus_cli_error(exc.value)
    assert "secret-marker" not in corpus.corpus_cli_error(ValueError("secret-marker"))


def test_filter_audit_separates_lost_verbs_from_removed_nouns(tmp_path, monkeypatch, capsys):
    # A deliberately conflicting annotation exercises the lost-verb bucket.
    path = _file(tmp_path, *[
        "\n".join([_row(1, "du", "ADP"), _row(2, "sens", pos)])
        for pos in ("NOUN", "VERB")
    ], _row(1, "sens", "VERB"), _row(1, "sens", "X"),
        "# text = sens\n" + _row(1, "secret-marker", "NOUN"),
        "\n".join([_row("1-2", "sens"), _row(1, "a", "VERB"), _row(2, "b", "NOUN")]))
    monkeypatch.setattr(sys, "argv", [
        "audit", "--conllu", str(path), "--language", "fr", "--filter-verbs",
        "--corpus", "synthetic", "--release", "test", "--license", "test", "--source", "fixture",
    ])
    audit.main()
    output = capsys.readouterr().out
    result = json.loads(output)
    assert result["schema_version"] == "filter-cue-audit/1"
    assert result["candidates"] == result["sentences"] == 6
    assert result["unaligned_sentences"] == 1
    assert result["decisions"] == {
        "kept": {"verb": 1, "nonverb": 0, "unknown_pos": 1, "ambiguous_span": 1, "unaligned": 1},
        "removed": {"verb": 1, "nonverb": 1, "unknown_pos": 0, "ambiguous_span": 0, "unaligned": 0},
    }
    assert result["corpus_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert all(value not in output for value in (path.name, "secret-marker", "sens"))
    with pytest.raises(corpus.CorpusInputError, match="No CoNLL-U sentences"):
        audit.evaluate_filters(_file(tmp_path, ""), "fr", {})


def test_passive_audit_requires_the_linked_head_in_the_same_span(tmp_path, monkeypatch, capsys):
    def pair(head):
        return "\n".join([
            _row(1, "was", "AUX", head=head, relation="aux:pass"),
            _row(2, "heard", "VERB"), _row(3, "elsewhere", "ADV"),
        ])

    path = _file(tmp_path, pair(2), pair(3), pair(99), "# text = private-marker\n" + pair(2),
                 "\n".join([_row(1, "was", "AUX", relation="cop"), _row(2, "tired", "ADJ")]),
                 "\n".join([_row(1, "Taken", "VERB"), _row(2, "was", "AUX", head=1, relation="aux:pass")]))
    monkeypatch.setattr(sys, "argv", [
        "audit", "--conllu", str(path), "--language", "en", "--passive",
        "--corpus", "synthetic", "--release", "test", "--license", "test", "--source", "fixture",
    ])
    audit.main()
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["schema_version"] == "passive-cue-audit/1"
    assert report["counts"] == {
        "sentences": 6, "unaligned_sentences": 1, "links": 5, "unresolved_links": 2, "covered_links": 1,
        "cues": 4, "paired": 1, "auxiliary_only": 2, "no_link": 1, "unaligned_cues": 0,
    }
    assert all(value not in output for value in (path.name, "private-marker", "heard"))
    with pytest.raises(corpus.CorpusInputError, match="No CoNLL-U sentences"):
        audit.evaluate_passives(_file(tmp_path, ""), "en", {})
