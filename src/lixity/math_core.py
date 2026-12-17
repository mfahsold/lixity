"""Mathematical vocabulary shared by every Lixity heuristic.

The module is the single source for the primitives that the analysis core,
the style profile and the structure reports reuse. Conventions in one place:

- A statistic is a partial function of its sample. ``None`` denotes "not
  defined for this sample"; where a public payload requires a number, an
  undefined statistic totalizes to ``0.0`` and that value means *unavailable*,
  never certainty (see ``docs/METHODS.md``).
- Ratios, shares and densities totalize to ``0.0`` on an empty denominator.
- Robust scale follows the normal-consistent MAD with
  ``MAD_TO_SIGMA = 1.4826`` (Rousseeuw & Croux 1993); robust z-scores use the
  inverse factor ``0.6745``.
- Two-sided normal p-values come from ``math.erfc`` (stdlib only, no SciPy).
- Cliff's delta bands follow Romano et al. (2006): 0.147 / 0.33 / 0.474.
- Standard errors of shares and counts use the plug-in binomial and Poisson
  estimators documented in ``docs/METHODS.md`` §2.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from fractions import Fraction
from sys import float_info

#: Normal-consistent MAD factor (Rousseeuw & Croux 1993).
MAD_TO_SIGMA = 1.4826

#: Robust z-score factor: the inverse of :data:`MAD_TO_SIGMA` (0.6745...).
MAD_TO_SIGMA_INVERSE = 1.0 / MAD_TO_SIGMA

#: Gaussian consistency factor of the Sn estimator.
SN_TO_SIGMA = 1.1926

#: Gaussian consistency factor of the Qn estimator.
QN_TO_SIGMA = 2.21914

#: Romano et al. (2006) thresholds for |Cliff's delta|: negligible / small /
#: medium below the bands, large at or above the last one.
CLIFF_BANDS = (0.147, 0.33, 0.474)


def median(values: Sequence[float]) -> float:
    """Sample median; avoid an overflowing sum of two finite central values."""
    ordered = sorted(values)
    size = len(ordered)
    if not size:
        raise statistics.StatisticsError("no median for empty data")
    middle = size // 2
    if size % 2:
        return ordered[middle]
    left, right = ordered[middle - 1:middle + 1]
    result = (left + right) / 2
    if (isinstance(result, float) and not math.isfinite(result)
            and all(isinstance(value, int) or math.isfinite(value) for value in ordered)):
        return statistics.mean((left, right))
    return result


def mad(values: Sequence[float], centre: float) -> float:
    """Median absolute deviation; 0.0 for fewer than two observations."""
    if len(values) < 2:
        return 0.0
    return median([abs(value - centre) for value in values])


def robust_scale(values: Sequence[float], centre: float | None = None) -> float:
    """Normal-consistent robust scale ``sigma = 1.4826 * MAD``."""
    if centre is None:
        centre = median(values)
    return MAD_TO_SIGMA * mad(values, centre)


def _standardized_difference(
    value: float, centre: float, denominator: float, factor: float = 1.0,
) -> float:
    """Divide before subtraction only when finite operands overflow their difference."""
    difference = value - centre
    if math.isinf(difference) and math.isfinite(value) and math.isfinite(centre):
        return factor * value / denominator - factor * centre / denominator
    scaled = factor * difference
    if factor != 1.0 and 0.0 < abs(scaled) < float_info.min:
        return ratio_or_zero(difference, denominator, scale=factor)
    return scaled / denominator


def robust_z(value: float, centre: float, spread: float) -> float:
    """Robust z-score: 0.6745 scales MAD to normal-consistency sigma."""
    if spread == 0.0:
        return 0.0
    return _standardized_difference(value, centre, spread, MAD_TO_SIGMA_INVERSE)


def significance_z(value: float, centre: float, sigma: float, se: float) -> float:
    """Standardize against finite reference spread and estimation noise."""
    if not all(math.isfinite(x) for x in (value, centre, sigma, se)) or sigma < 0.0 or se < 0.0:
        raise ValueError("Scoring requires finite values and nonnegative finite spreads")
    denominator = math.hypot(sigma, se)
    if math.isinf(denominator) or 0.0 < denominator < float_info.min:
        scale = max(sigma, se)
        return _standardized_difference(value, centre, scale, 1.0 / math.hypot(sigma / scale, se / scale))
    return _standardized_difference(value, centre, denominator) if denominator > 0.0 else 0.0


def normal_two_sided_p(z: float) -> float:
    """Two-sided normal p-value via ``math.erfc`` (stdlib, no SciPy)."""
    return math.erfc(abs(z) / math.sqrt(2.0))


def _exact_scaled_ratio(numerator: float, denominator: float, scale: float) -> float:
    exact = Fraction(numerator) * Fraction(scale) / Fraction(denominator)
    try:
        return float(exact)
    except OverflowError:
        # Match floating-point overflow without converting a huge scale to float.
        return -math.inf if exact < 0 else math.inf


def ratio_or_zero(numerator: float, denominator: float, *, scale: float = 1.0) -> float:
    """Totalize a ratio: ``numerator / denominator * scale``, 0.0 on zero divisor."""
    if not denominator:
        return 0.0
    try:
        ratio = numerator / denominator
    except OverflowError:
        return _exact_scaled_ratio(numerator, denominator, scale)
    if ((math.isinf(ratio) or (numerator and abs(ratio) < float_info.min))
            and all(isinstance(value, int) or math.isfinite(value) for value in (numerator, denominator, scale))):
        # Keep the scale factor in the exact ratio when the division alone
        # would overflow, underflow or round prematurely to a subnormal.
        return _exact_scaled_ratio(numerator, denominator, scale)
    return ratio * scale


def percent(part: float, whole: float) -> float:
    """Share in percentage points; 0.0 on a zero whole."""
    return ratio_or_zero(part, whole, scale=100.0)


def per_mille(matches: float, words: float) -> float:
    """Occurrences per 1,000 tokens (shared density convention)."""
    return ratio_or_zero(matches, words, scale=1000.0)


def mean_or_zero(values: Sequence[float]) -> float:
    """Arithmetic mean; 0.0 for an empty sample (unavailable, not zero evidence)."""
    if not values:
        return 0.0
    total = sum(values)
    if (isinstance(total, float) and not math.isfinite(total)
            and all(isinstance(value, int) or math.isfinite(value) for value in values)):
        # Exact-ratio accumulation retains cancellation and subnormal residuals;
        # scaling every observation first could lose those contributions.
        return statistics.mean(values)
    return total / len(values)


def binomial_se_percent(pct: float, n: int) -> float:
    """Continuity-adjusted binomial standard error of a share in percentage points.

    Uses the Jeffreys continuity adjustment ``(count + 0.5) / (n + 1.0)`` when
    ``pct <= 0.0`` or ``pct >= 100.0`` (for ``n > 0``), preventing ``SE = 0.0``
    collapse on zero-hit or 100%-hit chapters.
    """
    if n <= 0:
        return 0.0
    if pct <= 0.0 or pct >= 100.0:
        # The small tail is the same at both endpoints. Subtracting the
        # rounded upper endpoint from one can erase it. Pulling n out
        # of the square root keeps the final correction representable.
        tail = 1 / (2 * (n + 1))
        factor = 100.0 * math.sqrt(0.5 * (n / (n + 1)) * (1.0 - tail))
        return ratio_or_zero(factor, n)
    numerator = math.sqrt(pct * (100.0 - pct))
    if n > float_info.max:
        power = (n.bit_length() - 1) // 2
        return math.ldexp(numerator / math.sqrt(n / (1 << (2 * power))), -power)
    return numerator / math.sqrt(n)


def poisson_se_per_mille(count: float, words: int) -> float:
    """Continuity-adjusted Poisson standard error of a count density (per 1,000 words).

    Uses ``count + 0.5`` when ``count == 0`` and ``words > 0`` to avoid
    ``SE = 0.0`` collapse on zero-hit chapters.
    """
    if words <= 0:
        return 0.0
    effective = 0.5 if count == 0 else max(count, 0.0)
    return ratio_or_zero(math.sqrt(effective) * 1000.0, words)


#: Small-sample MAD consistency factors b_n (Croux & Rousseeuw 1992).
_MAD_FINITE_SAMPLE_FACTORS: dict[int, float] = {
    2: 1.196,
    3: 1.495,
    4: 1.363,
    5: 1.206,
    6: 1.200,
    7: 1.140,
    8: 1.129,
    9: 1.107,
}


def mad_finite_sample_factor(n: int) -> float:
    """Small-sample MAD bias-correction factor ``b_n`` (Croux & Rousseeuw 1992)."""
    if n < 2:
        return 1.0
    if n in _MAD_FINITE_SAMPLE_FACTORS:
        return _MAD_FINITE_SAMPLE_FACTORS[n]
    return n / (n - 0.8)


def split_mad(values: Sequence[float], centre: float | None = None) -> tuple[float, float]:
    """Asymmetric lower and upper normal-consistent MAD around the median.

    Returns ``(lower_sigma, upper_sigma)``; ``(0.0, 0.0)`` for fewer than two
    observations.
    """
    if len(values) < 2:
        return 0.0, 0.0
    med = median(values) if centre is None else centre
    lower_diffs = [med - value for value in values if value <= med]
    upper_diffs = [value - med for value in values if value >= med]
    lower = MAD_TO_SIGMA * median(lower_diffs) if lower_diffs else 0.0
    upper = MAD_TO_SIGMA * median(upper_diffs) if upper_diffs else 0.0
    return lower, upper


def medcouple(values: Sequence[float]) -> float:
    """Medcouple non-parametric skewness in ``[-1.0, 1.0]`` (Brys et al. 2004)."""
    n = len(values)
    if n < 3:
        return 0.0
    ordered = sorted(values)
    med = median(ordered)
    lower = [value for value in ordered if value <= med][::-1]
    upper = [value for value in ordered if value >= med]
    k = sum(1 for value in ordered if value == med)

    kernels: list[float] = []
    for i, x_i in enumerate(lower):
        for j, x_j in enumerate(upper):
            if x_i < x_j:
                left, right = med - x_i, x_j - med
                if math.isinf(left + right):
                    # Halve before subtracting when the distance overflows.
                    left, right = med * 0.5 - x_i * 0.5, x_j * 0.5 - med * 0.5
                kernels.append((right - left) / (right + left))
            else:
                # Tied at the median: symmetric tie-breaking kernel (Brys et al. 2004).
                diff = i + j - (k - 1)
                kernels.append(-1.0 if diff < 0 else (1.0 if diff > 0 else 0.0))
    mc = median(kernels)
    return max(-1.0, min(1.0, mc))


def _linear_quantile(sorted_values: Sequence[float], q: float) -> float:
    """Linear-interpolated quantile on a non-empty sorted sequence."""
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    pos = q * (len(sorted_values) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return float(sorted_values[lo]) * (1.0 - frac) + float(sorted_values[hi]) * frac


def adjusted_boxplot_fences(values: Sequence[float]) -> tuple[float, float]:
    """Medcouple-adjusted boxplot outlier fences (Hubert & Vandervieren 2008)."""
    if not values:
        raise statistics.StatisticsError("no fences for empty data")
    if len(values) == 1:
        only = float(values[0])
        return only, only
    ordered = sorted(values)
    q1 = _linear_quantile(ordered, 0.25)
    q3 = _linear_quantile(ordered, 0.75)
    iqr = q3 - q1
    mc = medcouple(ordered)
    if mc >= 0.0:
        lower_factor = -1.5 * math.exp(-4.0 * mc)
        upper_factor = 1.5 * math.exp(3.0 * mc)
    else:
        lower_factor = -1.5 * math.exp(-3.0 * mc)
        upper_factor = 1.5 * math.exp(4.0 * mc)
    lower_offset = lower_factor * iqr
    upper_offset = upper_factor * iqr
    if (math.isinf(lower_offset) or math.isinf(upper_offset)) and math.isfinite(q1) and math.isfinite(q3):
        half_iqr = q3 * 0.5 - q1 * 0.5
        return 2.0 * (q1 * 0.5 + lower_factor * half_iqr), 2.0 * (q3 * 0.5 + upper_factor * half_iqr)
    return q1 + lower_offset, q3 + upper_offset


def huber_location(
    values: Sequence[float],
    *,
    k: float = 1.345,
    tol: float = 1e-6,
    max_iter: int = 50,
) -> float:
    """IRLS Huber location with fixed MAD scale and tolerance in scale units."""
    if not values:
        raise statistics.StatisticsError("no huber_location for empty data")
    if not math.isfinite(k) or k <= 0.0:
        raise ValueError("Huber clipping constant must be finite and positive")
    if not math.isfinite(tol) or tol < 0.0:
        raise ValueError("Huber tolerance must be finite and nonnegative")
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Huber location requires finite observations")
    if len(values) == 1:
        return float(values[0])
    mu = float(median(values))
    scale = robust_scale(values, mu)
    if scale == 0.0:
        return mu
    if math.isinf(scale):
        # A finite sample can yield an unrepresentable MAD scale. Working
        # at a quarter of the original units makes the scale representable.
        return 4.0 * huber_location([value * 0.25 for value in values], k=k, tol=tol, max_iter=max_iter)
    for _ in range(max_iter):
        # In scale units the IRLS increment is sum(psi(r)) / sum(w(r)).
        # Clip residuals directly so a very remote outlier still contributes
        # its bounded score even if its floating-point weight rounds to zero.
        residuals = [_standardized_difference(value, mu, scale) for value in values]
        if all(abs(r) <= k for r in residuals):
            # Summing centered residuals can lose small terms when much
            # larger observations cancel. Recheck clipping at the new mean.
            mu_new = float(statistics.mean(values))
            step = _standardized_difference(mu_new, mu, scale)
        else:
            weight_total = math.fsum(1.0 if abs(r) <= k else k / abs(r) for r in residuals)
            if weight_total == 0.0:
                break
            # Normalize before adding, even for a very large clipping constant.
            step = math.fsum(max(-k, min(k, r)) / weight_total for r in residuals)
            mu_new = mu + step * scale
        if abs(step) <= tol or mu_new == mu:
            return mu_new
        mu = mu_new
    return mu
