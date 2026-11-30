"""lixity.diversity – length-robust lexical-diversity indices.

Pure, deterministic implementations of the established indices:

- **HD-D** (McCarthy & Jarvis 2010): hypergeometric expected type-token ratio
  of a 42-token draw without replacement from the whole text.
- **MTLD** (McCarthy & Jarvis 2010): arithmetic mean of forward and backward
  length/factor scores, with factors completed at TTR <= 0.72.
- **MATTR** (Covington & McFall 2010): moving-average TTR over a 50-token window.
- **Maas a²** (Maas 1972): (log10 N − log10 V) / (log10 N)².
- **Yule's K** (Yule 1944): 10^4 · (Σ m² V_m − N) / (N(N−1)).

HD-D, MTLD and Maas use a local short-text policy of at least
:data:`MIN_TOKENS_LD` tokens. MATTR requires a full window; Yule's K returns
zero for empty input. These guards do not establish estimator reliability.
"""

from __future__ import annotations

import math
import warnings
from collections import Counter
from collections.abc import Callable, Iterable
from typing import Any

# Local minimum length for HD-D, MTLD and Maas; not a universal validity boundary.
MIN_TOKENS_LD = 100
HD_D_DRAW_SIZE = 42
DEFAULT_MTLD_THRESHOLD = 0.72
DEFAULT_MTLD_MIN_FACTOR_LEN = 5
DEFAULT_MATTR_WINDOW = 50
DEFAULT_STRATIFIED_WINDOW = 25


_UNSET: Any = object()


def _warn_legacy_sampling_args(seed: Any, min_samples: Any) -> None:
    """Warn about the no-op sampling arguments left over from Monte Carlo HD-D.

    They are accepted for compatibility but have no effect. Deprecated in
    v1.22.0; removal is deferred to a future release. HD-D has been an exact
    expectation since v1.16.0 and needs neither.
    """
    if seed is _UNSET and min_samples is _UNSET:
        return
    passed = [name for name, value in (("seed", seed), ("min_samples", min_samples))
              if value is not _UNSET]
    warnings.warn(
        f"hd_d({'/'.join(passed)}) is accepted but ignored: HD-D has been an exact "
        "hypergeometric expectation since v1.16.0 and performs no sampling. "
        "Call HD-D without sampling arguments; their removal is deferred to a future release.",
        DeprecationWarning,
        stacklevel=3,
    )


def hd_d(
    tokens: list[str], *, seed: Any = _UNSET, min_samples: Any = _UNSET
) -> float | None:
    """
    HD-D: expected TTR of a 42-token hypergeometric draw (McCarthy & Jarvis 2010).

    Each type contributes its probability of occurring at least once in a draw
    without replacement, divided by 42. Return None below MIN_TOKENS_LD.

    ``seed`` and ``min_samples`` are accepted but ignored, and warn. Deprecated
    in v1.22.0; removal is deferred to a future release.
    """
    _warn_legacy_sampling_args(seed, min_samples)
    value, _ = hd_d_stats(tokens)
    return value


def hd_d_stats(
    tokens: list[str], *, seed: Any = _UNSET, min_samples: Any = _UNSET
) -> tuple[float | None, float]:
    """
    Return (exact HD-D expectation, computational standard error).

    The expectation has no Monte Carlo sampling error, hence the second value
    is zero. It does not estimate uncertainty about a larger population.

    ``seed`` and ``min_samples`` are accepted but ignored, and warn. Deprecated
    in v1.22.0; removal is deferred to a future release.
    """
    _warn_legacy_sampling_args(seed, min_samples)
    n = len(tokens)
    if n < MIN_TOKENS_LD:
        return None, 0.0
    # Types with the same frequency have identical draw-presence probabilities.
    frequency_counts = Counter(Counter(tokens).values())
    presence = []
    for frequency, type_count in frequency_counts.items():
        if n - frequency < HD_D_DRAW_SIZE:
            probability = 1.0
        else:
            # P(type absent) = product((N - f - i) / (N - i)), i=0..41.
            # log1p/expm1 retain precision for rare types in long texts.
            log_absence = math.fsum(
                math.log1p(-frequency / (n - i)) for i in range(HD_D_DRAW_SIZE)
            )
            probability = -math.expm1(log_absence)
        presence.append(type_count * probability)
    return math.fsum(presence) / HD_D_DRAW_SIZE, 0.0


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
        ttr = len(types) / seg_len
        if seg_len >= min_factor_len and ttr <= threshold:
            factors += 1.0
            types.clear()
            seg_len = 0
    if seg_len > 0:
        ttr = len(types) / seg_len
        factors += (1.0 - ttr) / (1.0 - threshold)
    return factors


def mtld(tokens: list[str], threshold: float = DEFAULT_MTLD_THRESHOLD) -> float | None:
    """
    Original-style MTLD: arithmetic mean of forward and reverse N/F scores.

    Each local pass completes a factor at TTR <= ``threshold`` once at least
    ``DEFAULT_MTLD_MIN_FACTOR_LEN`` (5) tokens have been seen, resets the
    token/type inventory, and counts a trailing run as
    ``(1 - TTR) / (1 - threshold)`` factors. Returns None below the local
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
    """Finite-sample Yule's K = 10^4 * (Σ m² V_m − N) / (N (N − 1)) (Yule 1944).

    0.0 for fewer than 2 tokens or all-unique tokens (no repetition).
    """
    n = len(tokens)
    if n <= 1:
        return 0.0
    counts = Counter(tokens)
    m2 = sum(c * c for c in counts.values())
    return 10000.0 * (m2 - n) / (n * (n - 1))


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
