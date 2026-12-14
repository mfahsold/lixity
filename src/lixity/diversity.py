"""lixity.diversity – length-robust lexical-diversity indices.

Pure, deterministic implementations of the established indices:

- **HD-D** (McCarthy & Jarvis 2010): hypergeometric expected type-token ratio
  of a 42-token draw without replacement from the whole text.
- **MTLD** (McCarthy & Jarvis 2010): arithmetic mean of forward and backward
  length/factor scores, with factors completed at TTR <= 0.72.
- **MATTR** (Covington & McFall 2010): moving-average TTR over a 50-token window.
- **Maas a²** (Maas 1972): (log10 N − log10 V) / (log10 N)².
- **Yule's K** (finite-sample variant): 10^4 · (Σ m² V_m − N) / (N(N−1)).

HD-D, MTLD and Maas use a local short-text policy of at least
:data:`MIN_TOKENS_LD` tokens. MATTR requires a full window; Yule's K returns
zero for empty input. These guards do not establish estimator reliability.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterable

# Local minimum length for HD-D, MTLD and Maas; not a universal validity boundary.
MIN_TOKENS_LD = 100
HD_D_DRAW_SIZE = 42
DEFAULT_MTLD_THRESHOLD = 0.72
DEFAULT_MTLD_MIN_FACTOR_LEN = 5
DEFAULT_MATTR_WINDOW = 50
DEFAULT_STRATIFIED_WINDOW = 25


def hd_d(tokens: list[str]) -> float | None:
    """
    HD-D: expected TTR of a 42-token hypergeometric draw (McCarthy & Jarvis 2010).

    Each type contributes its probability of occurring at least once in a draw
    without replacement, divided by 42. Return None below MIN_TOKENS_LD.
    """
    value, _ = hd_d_stats(tokens)
    return value


def hd_d_stats(tokens: list[str]) -> tuple[float | None, float]:
    """
    Return (exact HD-D expectation, computational standard error).

    The expectation has no Monte Carlo sampling error, hence the second value
    is zero. It does not estimate uncertainty about a larger population.
    """
    n = len(tokens)
    if n < MIN_TOKENS_LD:
        return None, 0.0
    # All types share a denominator. Count draws containing each type using
    # integers, rounding only the final ratio. In particular a draw from
    # all-unique tokens has TTR exactly one, independent of corpus length.
    frequency_counts = Counter(Counter(tokens).values())
    draws = math.comb(n, HD_D_DRAW_SIZE)
    type_occurrences = sum(
        type_count * (draws - math.comb(n - frequency, HD_D_DRAW_SIZE))
        for frequency, type_count in frequency_counts.items()
    )
    return type_occurrences / (HD_D_DRAW_SIZE * draws), 0.0


def _mtld_pass(
    seq: Iterable[str],
    threshold: float,
    min_factor_len: int = DEFAULT_MTLD_MIN_FACTOR_LEN,
) -> float:
    """Single directional MTLD pass with minimum-run guard ``min_factor_len``."""
    factors = 0.0
    types: set[str] = set()
    seg_len = 0
    for tok in seq:
        types.add(tok)
        seg_len += 1
        if seg_len >= min_factor_len and len(types) / seg_len <= threshold:
            factors += 1.0
            types.clear()
            seg_len = 0
    if seg_len > 0:
        # A run shorter than the minimum may already be below the threshold.
        # Bound its interpolated weight to one factor. Count repeats directly
        # to avoid cancellation when only a few tokens recur in a long run.
        repeats = seg_len - len(types)
        factors += min(1.0, repeats / (seg_len * (1.0 - threshold)))
    return factors


def mtld(tokens: list[str], threshold: float = DEFAULT_MTLD_THRESHOLD) -> float | None:
    """
    Original-style MTLD: arithmetic mean of forward and reverse N/F scores.

    Each local pass completes a factor at TTR <= ``threshold`` once at least
    ``DEFAULT_MTLD_MIN_FACTOR_LEN`` (5) tokens have been seen, resets the
    token/type inventory, and counts a trailing run as
    ``min(1, (1 - TTR) / (1 - threshold))`` factors. Returns None below the local
    ``MIN_TOKENS_LD`` (100) token floor or for zero factors (all-unique tokens).

    Raise ValueError unless threshold is a finite number strictly between 0
    and 1. Boolean values are not accepted as numeric parameters.
    """
    if type(threshold) not in (int, float) or not 0.0 < threshold < 1.0:
        raise ValueError("MTLD threshold must be a finite number strictly between 0 and 1")
    n = len(tokens)
    if n < MIN_TOKENS_LD:
        return None

    fwd = _mtld_pass(tokens, threshold)
    bwd = _mtld_pass(reversed(tokens), threshold)
    if fwd <= 0.0 or bwd <= 0.0:
        return None
    return (n / fwd + n / bwd) / 2.0


def mattr(tokens: list[str], window: int = DEFAULT_MATTR_WINDOW) -> float | None:
    """
    MATTR: moving-average type-token ratio (Covington & McFall 2010).

    Mean TTR over sliding windows of ``window`` tokens. None if text is shorter
    than the window. O(N) via an incremental type counter. Comparisons require
    the same window and tokenization; the result is not independent of these choices.

    Raise ValueError unless window is a positive integer (not a boolean).
    """
    if type(window) is not int or window <= 0:
        raise ValueError("MATTR window must be a positive integer")
    n = len(tokens)
    if n < window:
        return None
    counts: dict[str, int] = dict(Counter(tokens[:window]))
    distinct = len(counts)
    total = distinct
    for i in range(window, n):
        leaving = tokens[i - window]
        c = counts[leaving]
        if c == 1:
            del counts[leaving]
            distinct -= 1
        else:
            counts[leaving] = c - 1
        entering = tokens[i]
        c = counts.get(entering, 0)
        if c == 0:
            distinct += 1
        counts[entering] = c + 1
        total += distinct
    windows = n - window + 1
    return total / (window * windows)


def stratified_mattr(
    tokens: list[str],
    in_category: Callable[[str], bool],
    window: int = DEFAULT_STRATIFIED_WINDOW,
) -> float | None:
    """Calculate MATTR specifically over tokens satisfying in_category predicate.

    Extracts matching tokens preserving order and evaluates MATTR over sliding
    window of ``window`` tokens. Returns None if fewer than ``window`` tokens match.
    """
    if type(window) is not int or window <= 0:
        raise ValueError("MATTR window must be a positive integer")
    matching = [tok for tok in tokens if in_category(tok)]
    if len(matching) < window:
        return None
    return mattr(matching, window=window)


def yules_k(tokens: list[str]) -> float:
    """Finite-sample Yule's K = 10^4 * (Σ m² V_m − N) / (N (N − 1)).

    This scales the probability of drawing an equal pair without replacement.
    For comparison with the N² convention, multiply the result by (N − 1)/N.
    0.0 for fewer than 2 tokens or all-unique tokens (no repetition).
    """
    n = len(tokens)
    if n <= 1:
        return 0.0
    counts = Counter(tokens)
    m2 = sum(c * c for c in counts.values())
    return 10_000 * (m2 - n) / (n * (n - 1))


def maas_a2(n_tokens: int, v_types: int) -> float | None:
    """Maas a² = (log10 N − log10 V) / (log10 N)² (Maas 1972).

    Lower values mean greater diversity. This local base-10 convention requires
    ``MIN_TOKENS_LD`` tokens; shorter texts return None.

    Raise ValueError unless both counts are integers with 0 <= v_types <=
    n_tokens. Boolean counts are rejected. Consistent empty/short inputs and
    zero types retain their unavailable (None) result.
    """
    if type(n_tokens) is not int or type(v_types) is not int or not 0 <= v_types <= n_tokens:
        raise ValueError("Maas counts must be integers with 0 <= v_types <= n_tokens")
    if n_tokens < MIN_TOKENS_LD or v_types <= 0:
        return None
    log_n = math.log10(n_tokens)
    gap = n_tokens - v_types
    if gap <= v_types:
        # Take the log of the ratio without subtracting nearly equal logs.
        return math.log1p(gap / v_types) / (math.log(10.0) * log_n**2)
    log_v = math.log10(v_types)
    return (log_n - log_v) / (log_n**2)
