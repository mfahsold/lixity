"""Cross-check the Lean specification and the executable English review rules."""

import os
import shutil
import subprocess
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import pytest

from lixity.style_fingerprint import (
    _zero_majority_near,
    prepare_paragraph_layer,
    qn_estimator,
    sn_estimator,
)
from lixity.style_profile import ProfileThresholds, _contextual_rank, classify_severity, mixed_tense


def test_strict_zero_majority_disables_comparison_for_even_and_odd_sizes():
    for n in range(3, 65):
        values = [0] * (n // 2) + list(range(1, n - n // 2 + 1))
        rows = [SimpleNamespace(words=100, chapter_num=1, filter_density=v) for v in values]
        before = prepare_paragraph_layer(rows, "filter")
        assert all(cell.zero_majority_near and cell.z is not None for cell in before.values())
        rows[-1].filter_density = values[-1] = 0
        assert sn_estimator(values) == qn_estimator(values) == 0
        after = prepare_paragraph_layer(rows, "filter")
        assert all(cell.reason == "zero_spread" and cell.z is None and not cell.zero_majority_near
                   for cell in after.values())
        assert [after[i].value for i in range(n - 1)] == values[:-1]


def test_margin_uses_only_eligible_paragraphs_and_only_the_filter_layer():
    rows = [SimpleNamespace(words=words, chapter_num=1, filter_density=v, sensory_density=v)
            for words, v in [(4, 0), (5, 0), (5, 0), (5, 1), (5, 2), (5, 3)]]
    assert not any(c.zero_majority_near for c in prepare_paragraph_layer(rows, "sensory").values())
    result = prepare_paragraph_layer(rows, "filter")
    assert not result[0].zero_majority_near
    assert all(result[i].zero_majority_near for i in range(1, 6))
    rows[2].filter_density = 1
    assert not any(c.zero_majority_near for c in prepare_paragraph_layer(rows, "filter").values())


def test_rank_is_the_running_maximum_of_the_previous_combiner():
    def previous(raw, support, extra):
        if not raw:
            return 0
        if raw == 1 and support and extra:
            return 2
        return max(1, min(raw, support))

    for raw, support, extra in product(range(4), range(4), (False, True)):
        expected = max(previous(i, support, extra) for i in range(raw + 1))
        assert _contextual_rank(raw, support, extra) == expected


def test_rank_limits_and_quarter_boundary():
    for raw, support, extra in product(range(4), range(4), (False, True)):
        level = _contextual_rank(raw, support, extra)
        assert 0 <= level <= 3
        assert _contextual_rank(level, support, extra) == level
        assert (level == 3) == (raw == support == 3)
        assert (level > 0) == (raw > 0)
        if support == 0:
            assert level <= 1
        if raw < 3:
            assert level <= _contextual_rank(raw + 1, support, extra)
        if support < 3:
            assert level <= _contextual_rank(raw, support + 1, extra)
    for minority in range(2, 101):
        assert mixed_tense(minority, 3 * minority, ProfileThresholds())[0]
        assert not mixed_tense(minority, 3 * minority + 1, ProfileThresholds())[0]


def test_lean_arithmetic_agrees_with_python():
    lean = os.environ.get("LEAN") or shutil.which("lean")
    if not lean:
        pytest.skip("Optional Lean 4 toolchain unavailable")
    path = Path(__file__).resolve().parents[1] / "proofs" / "Review.lean"
    out = subprocess.run(  # noqa: S603 - local compiler and the checked-in specification only.
        [lean, "--run", str(path)], text=True, capture_output=True, timeout=60, check=False,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    expected = [
        f"{mixed_tense(p, a, ProfileThresholds())[0]} {_zero_majority_near(p, a)}".lower()
        for p, a in product(range(32), repeat=2)
    ]
    expected.extend(str(classify_severity(*args)) for args in product((False, True), (False, True), range(32)))
    expected.extend(str(_contextual_rank(*args)) for args in product(range(4), range(4), (False, True)))
    assert out.stdout.splitlines() == expected
