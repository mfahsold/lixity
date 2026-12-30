"""Word-level annotation and denominator contracts shared across literary corpora."""

import pytest

from scripts.quotation_evaluation import score, summarize


def test_empty_regex_prediction_does_not_invoke_the_scanner():
    text = "🪶 \u201aErzähl!\u2018"
    reference = [True] * len(text)
    assert score(text, "de", reference)["tp"] == 1
    baseline = score(text, "de", reference, pattern_spans=[])
    assert baseline["fn"] == 1 and baseline["tp"] == 0
    assert baseline["precision"] is None and baseline["recall"] == 0


def test_ambiguous_words_and_partial_boundaries_are_excluded_once_each():
    text = "🪶 Alpha Beta Gamma Delta"
    reference = [ch == "m" for ch in text]
    uncertain = [ch == "A" for ch in text]
    spans = ((text.index(word), text.index(word) + 1) for word in ("Alpha", "Beta"))
    row = score(text, "en", reference, uncertain, pattern_spans=spans)
    assert row["excluded_ambiguous"] == 1
    assert row["excluded_boundary"] == 2
    assert (row["tp"], row["fp"], row["fn"], row["tn"]) == (0, 0, 0, 1)


def test_pooled_counts_and_macro_rates_have_independent_denominators():
    def measure(text, spoken):
        return score(text, "de", [spoken] * len(text))

    rows = [measure("„Ja!“", True), measure("„Noch drei Worte.“", False),
            measure("„Spät.", True), measure("Still.", False)]
    result = summarize(rows)
    assert result["documents"] == 4
    assert result["pooled"] == {
        "tp": 1, "fp": 3, "fn": 1, "tn": 1, "excluded_ambiguous": 0, "excluded_boundary": 0,
        "unresolved_tokens": 1, "precision": 1 / 4, "recall": 1 / 2, "f1": 1 / 3,
    }
    assert result["macro"] == {"precision": 1 / 2, "recall": 1 / 2, "f1": 1 / 3}
    assert result["macro_documents"] == {"precision": 2, "recall": 2, "f1": 3}


def test_empty_groups_do_not_claim_zero_performance():
    report = summarize([])
    assert report["documents"] == 0
    for rate in ("precision", "recall", "f1"):
        assert report["pooled"][rate] is None
        assert report["macro"][rate] is None
        assert report["macro_documents"][rate] == 0


@pytest.mark.parametrize("span", [(-1, 1), (2, 1), (0, 3)])
def test_bad_prediction_offsets_are_rejected(span):
    with pytest.raises(ValueError, match="outside"):
        score("ja", "de", [True, True], pattern_spans=[span])


@pytest.mark.parametrize(("reference", "ambiguous"), [([False], None), ([False, False], [True])])
def test_bad_annotation_lengths_are_rejected(reference, ambiguous):
    with pytest.raises(ValueError, match="Unicode code point"):
        score("🪶a", "de", reference, ambiguous)


@pytest.mark.parametrize("count", [-1, 1.5, True, None])
def test_aggregates_require_nonnegative_integer_counts(count):
    row = score("Hi", "en", [False, False])
    with pytest.raises(ValueError, match="token count"):
        summarize([{**row, "tn": count}])


@pytest.mark.parametrize("breaks", [(0,), (2,), (-1,), (1, 1)])
def test_bad_internal_breaks_are_not_silently_reordered(breaks):
    with pytest.raises(ValueError, match="breaks"):
        score("ab", "en", [False, False], breaks=breaks)


def test_pattern_baseline_cannot_silently_ignore_breaks():
    with pytest.raises(ValueError, match="scanner"):
        score("a b", "en", [False] * 3, pattern_spans=[], breaks=(2,))
