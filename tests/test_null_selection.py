"""Reproduce the global-null experiment against independent small-sample calculations."""

import json
import math
import random
from statistics import median

import pytest

from scripts.check_null_selection import main, simulate


def _any_selected(values, n, q, correction):
    probabilities = sorted(math.erfc(abs(z) / math.sqrt(2)) for z in values)
    return any(p * n * correction <= q * rank for rank, p in enumerate(probabilities, 1))


def test_paired_draws_and_family_denominators_match_direct_calculation():
    trials, seed, q = 50, 934, 0.1
    result = simulate(sizes=(5, 10, 26), trials=trials, seed=seed, q=q)
    assert result["q"] == q
    for row in result["results"]:
        n = row["chapters"]
        assert row["trials"] == trials and row["seed"] == seed + n
        rng = random.Random(seed + n)
        expected = {key: {"bh": 0, "by": 0} for key in ("oracle", "same_sample")}
        for _ in range(trials):
            xs = [rng.gauss(0, 1) for _ in range(n)]
            centre = median(xs)
            scale = 1.4826 * median(abs(x - centre) for x in xs)
            zs = [(x - centre) / scale for x in xs]
            for key, scores in (("oracle", xs), ("same_sample", zs)):
                expected[key]["bh"] += _any_selected(scores, n, q, 1)
                expected[key]["by"] += _any_selected(scores, n, q, sum(1 / i for i in range(1, n + 1)))
        for key, methods in expected.items():
            for method, count in methods.items():
                stats = row[key][method]
                assert stats["trials_with_selection"] == count
                assert stats["rate"] == count / trials
                low, high = stats["wilson_95"]
                assert 0 <= low <= count / trials <= high <= 1


def test_independent_stream_per_size_and_reproducible_cli(capsys):
    main(["--sizes", "10", "5", "--trials", "20", "--seed", "0", "--q", "0.025"])
    report = json.loads(capsys.readouterr().out)
    expected = simulate(sizes=(5, 10), trials=20, seed=0, q=0.025)
    assert report["results"] == expected["results"][::-1]
    assert "literary" in report["scope"]


@pytest.mark.parametrize("invalid", [
    {"sizes": []}, {"sizes": (1,)}, {"sizes": (5, 5)}, {"sizes": (5.0,)},
    {"trials": 0}, {"trials": True}, {"seed": -1}, {"seed": True},
    {"q": 0}, {"q": 1}, {"q": math.nan}, {"q": math.inf},
])
def test_invalid_experiment_parameters_fail_before_sampling(invalid):
    with pytest.raises(ValueError):
        simulate(**invalid)


def test_degenerate_sample_cannot_silently_change_the_denominator(monkeypatch):
    monkeypatch.setattr(random.Random, "gauss", lambda *_: 1.0)
    with pytest.raises(ValueError, match="Unavailable MAD scale"):
        simulate(sizes=(5,), trials=1)
