"""Independent arithmetic checks for robust location and step-up selection."""

import math
from fractions import Fraction

import pytest

from lixity import style_fingerprint as fingerprint
from lixity.math_core import huber_location
from lixity.style_fingerprint import benjamini_hochberg, benjamini_yekutieli, fdr_rejects


def _adjusted_reference(cells, q, method):
    """Compare exact suffix minima of adjusted probabilities with q."""
    m = len(cells)
    correction = sum(Fraction(1, i) for i in range(1, m + 1)) if method == "by" else 1
    ordered = sorted(cells, key=lambda cell: (cell[2], cell[0], cell[1]))
    scaled = [
        Fraction(p) * m * correction / rank
        for rank, (_, _, p) in enumerate(ordered, 1)
    ]
    return [
        (chapter, feature) for i, (chapter, feature, _) in enumerate(ordered)
        if min(scaled[i:]) <= Fraction(q)
    ]


@pytest.mark.parametrize(("method", "m", "q", "boundary"), [
    ("bh", 43, 0.05, 0.05),  # (q * 43) / 43 rounds below q
    ("bh", 29, 0.01, 0.01),
    ("by", 2, 3 / 16, 1 / 8),
    ("by", 3, 11 / 64, 3 / 32),  # H_3 = 11/6, non-dyadic
])
def test_last_rank_includes_every_exact_tie_but_excludes_next_float(method, m, q, boundary):
    cells = [(i, "asl", boundary) for i in reversed(range(m))]
    assert fdr_rejects(cells, q, method) == [(i, "asl") for i in range(m)]
    above = math.nextafter(boundary, math.inf)
    assert fdr_rejects([(i, "asl", above) for i in range(m)], q, method) == []


@pytest.mark.parametrize("method", ["bh", "by"])
@pytest.mark.parametrize("q", [0.0, math.ulp(0.0), 0.05, 0.125, 1.0])
def test_rank_boundaries_match_exact_adjusted_probabilities(method, q):
    for m in (1, 3, 8, 29, 43, 128):
        correction = sum(Fraction(1, i) for i in range(1, m + 1)) if method == "by" else 1
        for rank in {1, (m + 1) // 2, m}:
            limit = float(Fraction(q) * rank / (m * correction))
            for value in (math.nextafter(limit, 0.0), limit, math.nextafter(limit, 1.0)):
                # The last qualifying rank can select cells whose own rank fails.
                cells = [(i // 3, f"feature-{i % 3}", value if i < rank else 1.0)
                         for i in reversed(range(m))]
                assert fdr_rejects(cells, q, method) == _adjusted_reference(cells, q, method)


@pytest.mark.parametrize("selector", [benjamini_hochberg, benjamini_yekutieli])
@pytest.mark.parametrize("invalid", [math.nan, math.inf, -math.inf, -0.01, 1.01, False, None])
def test_invalid_probability_rejects_entire_family(selector, invalid):
    with pytest.raises(ValueError, match="p-values"):
        selector([(1, "asl", invalid), (2, "asl", 0.0001)])
    with pytest.raises(ValueError, match="level q"):
        selector([], q=invalid)


@pytest.mark.parametrize("method", ["bh", "by"])
def test_step_up_validates_and_selects_the_same_observations(method):
    cells = iter([(1, "a", 0.9), (2, "b", 0.001)])
    assert fdr_rejects(cells, method=method) == [(2, "b")]


def test_fdr_method_requires_a_recognized_rule():
    cells = [(1, "a", 0.035), (2, "b", 0.04)]
    assert fdr_rejects(cells, method="Benjamini-Hochberg") == [(1, "a"), (2, "b")]
    assert fdr_rejects(cells, method="Benjamini_Yekutieli") == []
    with pytest.raises(ValueError, match="method"):
        fdr_rejects(cells, method="bhy")


@pytest.mark.parametrize("sample", [[math.nan, 1.0, 2.0], [math.inf, math.inf], [-math.inf, 1.0]])
def test_qn_rejects_unordered_distances_before_selection(monkeypatch, sample):
    # Entering the old selector with NaN distances could loop indefinitely.
    monkeypatch.setattr(fingerprint, "_weighted_median", lambda *_: pytest.fail("entered selection"))
    with pytest.raises(ValueError, match="finite"):
        fingerprint.qn_estimator(sample)


@pytest.mark.parametrize(("offset", "unit"), [
    (0.0, 1.0), (1e9, 1.0), (-1e9, -1.0), (0.0, 1e-10), (0.0, -1e-200), (0.0, 1e250),
])
def test_huber_estimate_follows_translation_and_change_of_units(offset, unit):
    values = [offset + x * unit for x in (0, 0, 1, 4, 4)]
    # MAD = 1. At the root, both fours are clipped and all other scores linear.
    # Thus 1 - 3*mu + 2*k*scale = 0 in the original coordinates.
    expected = (1 + 2 * 1.345 * 1.4826) / 3
    assert (huber_location(values) - offset) / unit == pytest.approx(expected, abs=1e-6)


def test_huber_keeps_bounded_score_when_the_outlier_weight_underflows():
    values = [0.0, 0.0, 1e-200, 4e-200, 1e308]
    expected = (1 + 2 * 1.345 * 1.4826) / 3
    assert huber_location(values) / 1e-200 == pytest.approx(expected, abs=1e-6)


def test_huber_retains_small_terms_when_unclipped_observations_cancel():
    values = [1e16, -1e16, 1e16, -1e16, 1.0]
    assert huber_location(values, tol=0.0) == 0.2


def test_huber_handles_overflowing_total_of_unclipped_residuals():
    values = [0.0, 0.0, 0.0, 1.0, 1e308, 1e308, 1e308]
    assert huber_location(values, k=1e308) == pytest.approx(3 / 7 * 1e308)


@pytest.mark.parametrize("options", [{"k": 0.0}, {"k": math.inf}, {"tol": -1.0}, {"tol": math.nan}])
def test_huber_rejects_invalid_tuning(options):
    with pytest.raises(ValueError, match="Huber"):
        huber_location([0.0, 1.0, 2.0], **options)


def test_huber_rejects_nonfinite_observations():
    with pytest.raises(ValueError, match="finite"):
        huber_location([0.0, math.inf, 1.0])
