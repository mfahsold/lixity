"""Measure selection under a simulated global null for one feature.

Run from the checkout with PYTHONPATH=src python scripts/check_null_selection.py.
Both references use the same independent standard-normal draws and zero SE.
This sensitivity experiment does not establish calibration for literary texts.
"""

import argparse
import json
import math
import random
from collections.abc import Sequence
from platform import python_version

from lixity.math_core import median, normal_two_sided_p, robust_scale, significance_z
from lixity.style_fingerprint import fdr_rejects

if __package__:
    from .evaluate_contemporary_prose import wilson_interval
else:
    from evaluate_contemporary_prose import wilson_interval

SIZES = (5, 10, 26, 100)
TRIALS = 10_000
SEED = 20261214
Q = 0.05


def _probabilities(values: list[float], centre: float, scale: float) -> list[tuple[int, str, float]]:
    return [
        (chapter, "feature", normal_two_sided_p(significance_z(value, centre, scale, 0.0)))
        for chapter, value in enumerate(values, 1)
    ]


def _run_size(n: int, trials: int, seed: int, q: float) -> dict[str, object]:
    rng = random.Random(seed)  # noqa: S311 - reproducible Monte Carlo draws.
    counts = {key: {"bh": 0, "by": 0} for key in ("oracle", "same_sample")}
    for _ in range(trials):
        values = [rng.gauss(0.0, 1.0) for _ in range(n)]
        centre = median(values)
        scale = robust_scale(values, centre)
        if not math.isfinite(scale) or scale <= 0.0:
            raise ValueError(f"Unavailable MAD scale for n={n}, seed={seed}")
        for key, mu, sigma in (("oracle", 0.0, 1.0), ("same_sample", centre, scale)):
            cells = _probabilities(values, mu, sigma)
            for method in counts[key]:
                counts[key][method] += bool(fdr_rejects(cells, q, method))
    result: dict[str, object] = {"chapters": n, "seed": seed, "trials": trials}
    for key, methods in counts.items():
        result[key] = {
            method: {
                "trials_with_selection": count,
                "rate": count / trials,
                "wilson_95": list(wilson_interval(count, trials)),
            } for method, count in methods.items()
        }
    return result


def simulate(*, sizes: Sequence[int] = SIZES, trials: int = TRIALS,
             seed: int = SEED, q: float = Q) -> dict[str, object]:
    """Estimate the chance of at least one selection in a trial at each size."""
    if not sizes or any(type(n) is not int or n < 2 for n in sizes) or len(set(sizes)) != len(sizes):
        raise ValueError("sizes must contain distinct integers of at least 2")
    if type(trials) is not int or trials < 1:
        raise ValueError("trials must be a positive integer")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    if not isinstance(q, int | float) or not 0 < q < 1:
        raise ValueError("q must be between 0 and 1, exclusive")
    return {
        "experiment": "global-null-selection/1",
        "model": "One feature, independent N(0,1) chapters, zero standard error.",
        "references": "Shared draws for known mean and scale versus same-sample median and scaled MAD.",
        "event": "At least one selection in a trial across all chapters.",
        "scope": "Simulation uncertainty only. Calibration for literary texts remains unknown.",
        "generator": "random.Random.gauss",
        "python": python_version(),
        "base_seed": seed,
        "q": q,
        "results": [_run_size(n, trials, seed + n, q) for n in sizes],
    }


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=SIZES)
    parser.add_argument("--trials", type=int, default=TRIALS)
    parser.add_argument("--seed", type=int, default=SEED, help="Base seed plus chapter count per stream")
    parser.add_argument("--q", type=float, default=Q)
    try:
        report = simulate(**vars(parser.parse_args(argv)))
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
