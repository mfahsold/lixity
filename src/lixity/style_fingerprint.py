"""lixity.style_fingerprint – Self-calibrating style passport and latent style dimensions.

Derives the manuscript's reference house style using robust statistics (median/MAD),
computes noise-adjusted deviations (z* with approximate standard errors), selects
nominal BH/BY signals, and derives exploratory rank-space dimensions via cyclic
Jacobi eigendecomposition. Structural diagnostics include guarded changepoint
segmentation, monotonic trends (Mann-Kendall), distribution distances (Wasserstein/KS),
keyness (Dunning G²), tail behaviour (Hill estimator), robust scale estimators (Sn/Qn),
and an approximate degree-tail fit. Signals are descriptive, not quality scores
or calibrated inference for ordered literary chapters.
"""

import math
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import pairwise
from sys import float_info
from types import MappingProxyType
from typing import Any, ClassVar, Literal

from .diversity import MIN_TOKENS_LD
from .format import num as format_num
from .format import precise_num
from .language import compile_word_pattern, resolve_language, unavailable_style_features
from .markdown_parser import prose_text, split_chapters
from .math_core import (
    CLIFF_BANDS,
    MAD_TO_SIGMA,
    QN_TO_SIGMA,
    SN_TO_SIGMA,
    mad,
    mean_or_zero,
    median,
    normal_two_sided_p,
    robust_z,
    significance_z,
)
from .models import CorpusConfig
from .registers import resolve_chapter_registers, target_position, validate_register_settings
from .status import (
    DEFAULT_FDR_METHOD as DEFAULT_FDR_METHOD,
)
from .status import (
    DEFAULT_FDR_Q as DEFAULT_FDR_Q,
)
from .status import (
    DEFAULT_MIN_CHAPTERS,
    DEFAULT_Z_MILD,
    DEFAULT_Z_STRONG,
    FLAG_MIN_SEVERITY,
    PASSPORT_LABEL_SEGMENTED,
    PASSPORT_LABEL_SHIFTED,
    PASSPORT_LABEL_STRUCTURAL,
    PASSPORT_LABEL_TRENDING,
    SCHEMA_VERSION_STYLE,
    STRUCTURAL_DIAGNOSTICS_KEY,
    THRESHOLD_DEFAULTS,
    ContractKeys,
)
from .status import (
    DIM_SCORE_THRESHOLD as DIM_SCORE_THRESHOLD,
)
from .status import (
    LAYER_FEATURES as LAYER_FEATURES,
)
from .workspace_labels import analysis_labels_for, workspace_labels_for

# Descriptive, register-neutral feature specs: (model field, label key).
# Every style – staccato or cascading, nominal or verbal – is a legal value;
# only the deviation from the text's own centre is measured.
_FEATURE_SPECS: tuple[tuple[str, str], ...] = (
    ("asl", "feat_asl"),
    ("staccato_pct", "feat_staccato"),
    ("kaskade_pct", "feat_kaskade"),
    ("sentence_cv", "feat_cv"),
    ("dialog_pct", "feat_dialog"),
    ("function_word_pct", "feat_function"),
    ("filter_density", "feat_filter"),
    ("modal_density", "feat_modal"),
    ("passive_density", "feat_passive"),
    ("nominalization_density", "feat_nominal"),
    ("adjective_density", "feat_adjective"),
    ("long_word_pct", "feat_long_words"),
    ("start_entropy", "feat_start_entropy"),
    ("first_person_start_rate", "feat_ich_start"),
    ("guiraud_r", "feat_guiraud"),
    ("hd_d", "feat_hd_d"),
)

#: Chapters below this word count get no feature comparisons at all: rates,
#: shares and deviations from tiny samples are structurally unstable. The same
#: floor already guards the lexical-diversity indices (``MIN_TOKENS_LD``).
MIN_COMPARABLE_WORDS = MIN_TOKENS_LD

#: Sentence-distribution features need at least this many sentences: shares,
#: variance and start entropy from fewer sentences are bound to the sample
#: size, not to the prose.
MIN_COMPARABLE_SENTENCES = 5

#: Features whose comparability the sentence floor above guards.
SENTENCE_DISTRIBUTION_FEATURES = frozenset({
    "staccato_pct",
    "kaskade_pct",
    "sentence_cv",
    "start_entropy",
    "first_person_start_rate",
})

# Localised unit strings per language (FEATURES carries the English defaults).
# Keys are language codes matching resolve_language().key; missing keys fall
# back to the English unit in FEATURES.
FEATURE_UNITS: dict[str, dict[str, str]] = {
    "en": {
        "asl": "words per sentence",
        "staccato_pct": "% of sentences",
        "kaskade_pct": "% of sentences",
        "sentence_cv": "coefficient",
        "dialog_pct": "% of words",
        "function_word_pct": "% of words",
        "filter_density": "per 1,000 words",
        "sensory_density": "per 1,000 words",
        "modal_density": "per 1,000 words",
        "passive_density": "per 1,000 words",
        "nominalization_density": "per 1,000 words",
        "adjective_density": "per 1,000 words",
        "long_word_pct": "% of words",
        "start_entropy": "bit",
        "first_person_start_rate": "% of sentences",
        "guiraud_r": "index",
        "hd_d": "index (0–1)",
    },
    "de": {
        "asl": "Wörter je Satz",
        "staccato_pct": "% der Sätze",
        "kaskade_pct": "% der Sätze",
        "sentence_cv": "Koeffizient",
        "dialog_pct": "% der Wörter",
        "function_word_pct": "% der Wörter",
        "filter_density": "je 1.000 Wörter",
        "sensory_density": "je 1.000 Wörter",
        "modal_density": "je 1.000 Wörter",
        "passive_density": "je 1.000 Wörter",
        "nominalization_density": "je 1.000 Wörter",
        "adjective_density": "je 1.000 Wörter",
        "long_word_pct": "% der Wörter",
        "start_entropy": "bit",
        "first_person_start_rate": "% der Sätze",
        "guiraud_r": "Index",
        "hd_d": "Index (0–1)",
    },
    "fr": {
        "asl": "mots par phrase",
        "staccato_pct": "% des phrases",
        "kaskade_pct": "% des phrases",
        "sentence_cv": "coefficient",
        "dialog_pct": "% des mots",
        "function_word_pct": "% des mots",
        "filter_density": "pour 1 000 mots",
        "sensory_density": "pour 1 000 mots",
        "modal_density": "pour 1 000 mots",
        "passive_density": "pour 1 000 mots",
        "nominalization_density": "pour 1 000 mots",
        "adjective_density": "pour 1 000 mots",
        "long_word_pct": "% des mots",
        "start_entropy": "bit",
        "first_person_start_rate": "% des phrases",
        "guiraud_r": "indice",
        "hd_d": "indice (0–1)",
    },
    "es": {
        "asl": "palabras por frase",
        "staccato_pct": "% de frases",
        "kaskade_pct": "% de frases",
        "sentence_cv": "coeficiente",
        "dialog_pct": "% de palabras",
        "function_word_pct": "% de palabras",
        "filter_density": "por 1.000 palabras",
        "sensory_density": "por 1.000 palabras",
        "modal_density": "por 1.000 palabras",
        "passive_density": "por 1.000 palabras",
        "nominalization_density": "por 1.000 palabras",
        "adjective_density": "por 1.000 palabras",
        "long_word_pct": "% de palabras",
        "start_entropy": "bit",
        "first_person_start_rate": "% de frases",
        "guiraud_r": "índice",
        "hd_d": "índice (0–1)",
    },
    "it": {
        "asl": "parole per frase",
        "staccato_pct": "% delle frasi",
        "kaskade_pct": "% delle frasi",
        "sentence_cv": "coefficiente",
        "dialog_pct": "% delle parole",
        "function_word_pct": "% delle parole",
        "filter_density": "ogni 1.000 parole",
        "sensory_density": "ogni 1.000 parole",
        "modal_density": "ogni 1.000 parole",
        "passive_density": "ogni 1.000 parole",
        "nominalization_density": "ogni 1.000 parole",
        "adjective_density": "ogni 1.000 parole",
        "long_word_pct": "% delle parole",
        "start_entropy": "bit",
        "first_person_start_rate": "% delle frasi",
        "guiraud_r": "indice",
        "hd_d": "indice (0–1)",
    },
    "pt": {
        "asl": "palavras por frase",
        "staccato_pct": "% de frases",
        "kaskade_pct": "% de frases",
        "sentence_cv": "coeficiente",
        "dialog_pct": "% de palavras",
        "function_word_pct": "% de palavras",
        "filter_density": "por 1.000 palavras",
        "sensory_density": "por 1.000 palavras",
        "modal_density": "por 1.000 palavras",
        "passive_density": "por 1.000 palavras",
        "nominalization_density": "por 1.000 palavras",
        "adjective_density": "por 1.000 palavras",
        "long_word_pct": "% de palavras",
        "start_entropy": "bit",
        "first_person_start_rate": "% de frases",
        "guiraud_r": "índice",
        "hd_d": "índice (0–1)",
    },
    "nl": {
        "asl": "woorden per zin",
        "staccato_pct": "% van zinnen",
        "kaskade_pct": "% van zinnen",
        "sentence_cv": "coëfficiënt",
        "dialog_pct": "% van woorden",
        "function_word_pct": "% van woorden",
        "filter_density": "per 1.000 woorden",
        "sensory_density": "per 1.000 woorden",
        "modal_density": "per 1.000 woorden",
        "passive_density": "per 1.000 woorden",
        "nominalization_density": "per 1.000 woorden",
        "adjective_density": "per 1.000 woorden",
        "long_word_pct": "% van woorden",
        "start_entropy": "bit",
        "first_person_start_rate": "% van zinnen",
        "guiraud_r": "index",
        "hd_d": "index (0–1)",
    },
}

FEATURES: tuple[tuple[str, str, str], ...] = tuple(
    (field_name, label_key, FEATURE_UNITS["en"][field_name])
    for field_name, label_key in _FEATURE_SPECS
)

FEATURE_FIELDS: tuple[str, ...] = tuple(f for f, _l, _u in FEATURES)

#: Features whose natural domain is non-negative (rates, shares, densities, lengths).
NON_NEGATIVE_FEATURES: frozenset[str] = frozenset(FEATURE_FIELDS)

# Paragraph-level overlay layers for the chapter strips (chip bottom edge).
# Values are the fingerprint/chapter field names (FEATURES / deviations).
# ParagraphProfile attribute per layer key (dialogue/nominal use shorter names).
LAYER_PARAGRAPH_ATTR: dict[str, str] = {
    "asl": "asl",
    "function": "function_word_pct",
    "dialogue": "dialogue_pct",
    "filter": "filter_density",
    "sensory": "sensory_density",
    "modal": "modal_density",
    "nominal": "nominal_density",
    "passive": "passive_density",
}
PARAGRAPH_LAYER_Z_CUTOFF = 1.5
PARAGRAPH_LAYER_Z_DECIMALS = 2
REFERENCE_BAND_SIGMA = 2.0
MIN_PARAGRAPH_LAYER_WORDS = 5
MIN_PARAGRAPH_LAYER_COUNT = 3

# Dimensions to extract from the feature correlation matrix.
N_DIMENSIONS = 3
MIN_DIMENSION_CHAPTERS = 3
MIN_DIMENSION_FEATURES = 3
REDUNDANCY_RHO = 0.8  # |Spearman rho| from here: features measure (almost) the same


@dataclass(frozen=True)
class ThresholdInputPolicy:
    """Numeric domain shared by threshold validation and input controls."""

    minimum: int | float
    maximum: int | float | None = None
    minimum_exclusive: bool = False
    maximum_exclusive: bool = False

    def validate(self, name: str, value: Any) -> None:
        try:
            finite = not isinstance(value, bool) and isinstance(value, int | float) and math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            raise ValueError(f"{name} must be a finite number")
        if value < self.minimum or (self.minimum_exclusive and value == self.minimum):
            relation = "greater than" if self.minimum_exclusive else "at least"
            raise ValueError(f"{name} must be {relation} {self.minimum}")
        if self.maximum is not None and (
            value > self.maximum or (self.maximum_exclusive and value == self.maximum)
        ):
            relation = "less than" if self.maximum_exclusive else "at most"
            raise ValueError(f"{name} must be {relation} {self.maximum}")


_BALANCED_PRESET: Mapping[str, Any] = MappingProxyType({
    key: THRESHOLD_DEFAULTS[key]
    for key in ("z_mild", "z_strong", "fdr_q", "fdr_method", "dim_score_threshold", "flag_min_severity")
})

THRESHOLD_PRESETS: Mapping[str, Mapping[str, Any]] = MappingProxyType({
    "balanced": _BALANCED_PRESET,
    "developmental": MappingProxyType({
        "z_mild": 3.0,
        "z_strong": 4.0,
        "fdr_q": 0.02,
        "fdr_method": "bh",
        "dim_score_threshold": 3.0,
        "flag_min_severity": 3,
    }),
    "line_editing": MappingProxyType({
        "z_mild": 2.0,
        "z_strong": 3.0,
        "fdr_q": 0.10,
        "fdr_method": "bh",
        "dim_score_threshold": 2.0,
        "flag_min_severity": 1,
    }),
    "conservative_by": MappingProxyType({
        **_BALANCED_PRESET,
        "fdr_method": "by",
    }),
})


@dataclass(frozen=True)
class FingerprintThresholds:
    """Thresholds of the consistency heuristic (injectable, documented)."""

    z_mild: float = DEFAULT_Z_MILD  # significance-adjusted z from here: noticeable deviation
    z_strong: float = DEFAULT_Z_STRONG  # significance-adjusted z from here: strong deviation
    fdr_q: float = DEFAULT_FDR_Q  # Benjamini-Hochberg / Benjamini-Yekutieli false-discovery rate
    fdr_method: str = DEFAULT_FDR_METHOD  # "bh" (default) or "by" (arbitrary dependence)
    min_chapters: int = DEFAULT_MIN_CHAPTERS  # below this chapter count no baseline is derived
    dim_score_threshold: float = DIM_SCORE_THRESHOLD  # |dimension score| from here: flagged
    flag_min_severity: int = int(FLAG_MIN_SEVERITY)  # paragraph severity floor for the flags panel (1|2|3)

    fdr_methods: ClassVar[tuple[str, ...]] = ("bh", "by")
    minimum_chapters: ClassVar[int] = 2
    flag_severities: ClassVar[tuple[int, ...]] = (1, 2, 3)
    presets: ClassVar[tuple[str, ...]] = tuple(THRESHOLD_PRESETS)

    numeric_inputs: ClassVar[Mapping[str, ThresholdInputPolicy]] = MappingProxyType({
        "z_mild": ThresholdInputPolicy(0),
        "z_strong": ThresholdInputPolicy(0),
        "fdr_q": ThresholdInputPolicy(0, 1, minimum_exclusive=True, maximum_exclusive=True),
        "dim_score_threshold": ThresholdInputPolicy(0, minimum_exclusive=True),
    })

    def __post_init__(self) -> None:
        for name, policy in self.numeric_inputs.items():
            policy.validate(name, getattr(self, name))
        if self.z_mild > self.z_strong:
            raise ValueError("Deviation thresholds must satisfy 0 <= z_mild <= z_strong")
        if self.fdr_method not in self.fdr_methods:
            raise ValueError("FDR requires 0 < fdr_q < 1 and method bh or by")
        if isinstance(self.min_chapters, bool) or not isinstance(self.min_chapters, int) or self.min_chapters < self.minimum_chapters:
            raise ValueError("min_chapters must be an integer of at least 2")
        if isinstance(self.flag_min_severity, bool) or not isinstance(self.flag_min_severity, int) or self.flag_min_severity not in self.flag_severities:
            raise ValueError("flag_min_severity must be 1, 2 or 3")

    def preset_name(self) -> str:
        """Return the matching threshold preset key or 'custom'."""
        for name, preset in THRESHOLD_PRESETS.items():
            if all(getattr(self, key) == value for key, value in preset.items()):
                return name
        return "custom"

    @classmethod
    def from_preset(cls, preset: str, **overrides: Any) -> "FingerprintThresholds":
        """Build thresholds from an editorial review preset plus explicit overrides."""
        if preset not in THRESHOLD_PRESETS:
            raise ValueError(f"Unknown threshold preset: {preset}")
        values = {**THRESHOLD_PRESETS[preset], **overrides}
        return cls(**values)


# Robust primitives live in lixity.math_core; re-exported for callers
# and tests that imported them from this module.
normal_tail_probability = normal_two_sided_p


def dimension_loading_poles(
    loadings: Mapping[str, float], limit: int = 3,
) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
    """Describe actual signed coefficients without inventing an opposite pole."""
    positive = sorted(((name, value) for name, value in loadings.items() if value > 0),
                      key=lambda item: item[1], reverse=True)[:limit]
    negative = sorted(((name, value) for name, value in loadings.items() if value < 0),
                      key=lambda item: item[1])[:limit]
    return positive, negative


def _probability(value: float) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and 0 <= value <= 1


def _step_up(
    cells: Iterable[tuple[int, str, float]], q: float, *, harmonic: bool,
) -> list[tuple[int, str]]:
    """Choose the largest rank k with p[k] * m * correction <= q * k.

    Compare exact ratios of the supplied numbers. Rounding q*k/m can even
    exclude the entire family when all p-values equal q at the last rank.
    """
    if not _probability(q):
        raise ValueError("FDR level q must be finite and in [0, 1]")
    ordered = list(cells)
    if any(not _probability(p) for _, _, p in ordered):
        raise ValueError("FDR p-values must be finite and in [0, 1]")
    ordered.sort(key=lambda c: (c[2], c[0], c[1]))
    m = len(ordered)
    q_num, q_den = q.as_integer_ratio()
    lower = upper = denominator = 1
    if harmonic and m:
        # Bound D*H_m by summing floors. Each term loses less than one unit.
        # This keeps integers small even for a large family of comparisons.
        denominator = 1 << 128
        lower = sum(denominator // i for i in range(1, m + 1))
        upper = lower + m
    for k in range(m, 0, -1):
        p_num, p_den = ordered[k - 1][2].as_integer_ratio()
        left, right = p_num * m * q_den, q_num * k * p_den
        if left * lower > right * denominator:
            continue
        if left * upper > right * denominator:
            # Only a boundary case needs the full rational harmonic number.
            exact = sum((Fraction(1, i) for i in range(1, m + 1)), Fraction(0))
            lower = upper = exact.numerator
            denominator = exact.denominator
            if left * lower > right * denominator:
                continue
        return [(ch, feat) for ch, feat, _p in ordered[:k]]
    return []


def benjamini_hochberg(
    cells: Iterable[tuple[int, str, float]], q: float = DEFAULT_FDR_Q
) -> list[tuple[int, str]]:
    """Benjamini-Hochberg step-up selection in deterministic probability order."""
    return _step_up(cells, q, harmonic=False)


def benjamini_yekutieli(
    cells: Iterable[tuple[int, str, float]], q: float = DEFAULT_FDR_Q
) -> list[tuple[int, str]]:
    """
    Benjamini-Yekutieli FDR control: BH step-up with the harmonic factor
    c(m) = sum 1/i. For valid null p-values, this controls FDR under arbitrary
    dependence. Lixity's manuscript-derived normal-tail values are exploratory;
    their calibration as null p-values has not been established.
    """
    return _step_up(cells, q, harmonic=True)


def fdr_rejects(
    cells: Iterable[tuple[int, str, float]], q: float = DEFAULT_FDR_Q, method: str = DEFAULT_FDR_METHOD
) -> list[tuple[int, str]]:
    """Dispatch BH (default) or BY multiplicity control."""
    name = method.lower() if isinstance(method, str) else ""
    if name in ("by", "benjamini-yekutieli", "benjamini_yekutieli"):
        return benjamini_yekutieli(cells, q=q)
    if name in ("bh", "benjamini-hochberg", "benjamini_hochberg"):
        return benjamini_hochberg(cells, q=q)
    raise ValueError("FDR method must be bh or by")


def _all_finite(values: Iterable[float]) -> bool:
    try:
        return all(math.isfinite(value) for value in values)
    except OverflowError:
        return False


def _require_finite_samples(*samples: Sequence[float]) -> None:
    if not _all_finite(value for sample in samples for value in sample):
        raise ValueError("samples must contain only finite values")


def cliff_delta(x: list[float], y: list[float]) -> float:
    """
    Cliff's delta: P(X>Y) - P(X<Y) over all pairs (ties count 0).
    Ordinal effect size for one chapter vs. the rest of the house style.
    """
    _require_finite_samples(x, y)
    if not x or not y:
        return 0.0
    wins = losses = 0
    for a in x:
        for b in y:
            if a > b:
                wins += 1
            elif a < b:
                losses += 1
    n = len(x) * len(y)
    return (wins - losses) / n if n else 0.0


def _chapter_cliff_deltas(values: Mapping[int, float | None]) -> dict[int, float]:
    """Exact singleton-versus-rest effects from finite values in O(n log n).

    Each tie group has the same integer counts of smaller/larger observations.
    The focal observation is a tie, so omitting it changes only the denominator.
    """
    ordered = sorted(((ch, value) for ch, value in values.items() if value is not None),
                     key=lambda item: item[1])
    n = len(ordered)
    result: dict[int, float] = {}
    i = 0
    while i < n:
        j = i + 1
        while j < n and ordered[j][1] == ordered[i][1]:
            j += 1
        delta = (i - (n - j)) / (n - 1) if n > 1 else 0.0
        for chapter, _value in ordered[i:j]:
            result[chapter] = delta
        i = j
    return result


def effect_label(delta: float) -> str:
    """Romano et al. (2006) bands for |Cliff's delta|."""
    magnitude = abs(delta)
    for threshold, label in zip(CLIFF_BANDS, ("negligible", "small", "medium"), strict=True):
        if magnitude < threshold:
            return label
    return "large"


def lag1_autocorrelation(values: list[float]) -> float | None:
    """Lag-1 sample ACF of a finite series; None when n < 3 or zero variance.

    Translation and common scaling cancel in the ratio. Anchor before scaling
    so representable variation at large offsets survives centering.
    """
    _require_finite_samples(values)
    n = len(values)
    if n < 3:
        return None
    shifted = [value - values[0] for value in values]
    if not _all_finite(shifted):
        # Opposite finite extremes can overflow their unscaled difference.
        scale = max(abs(value) for value in values)
        shifted = [value / scale - values[0] / scale for value in values]
    scale = max(abs(value) for value in shifted)
    if scale == 0.0:
        return None
    shifted = [value / scale for value in shifted]
    centre = math.fsum(shifted) / n
    centered = [value - centre for value in shifted]
    denominator = math.fsum(value * value for value in centered)
    return math.fsum(a * b for a, b in pairwise(centered)) / denominator


def runs_above_median_z(values: list[float]) -> float | None:
    """
    Wald-Wolfowitz runs z for a finite series (median ties to the right).
    None when n < 8 or one side is empty (no power).
    """
    _require_finite_samples(values)
    n = len(values)
    if n < 8:
        return None
    med = median(values)
    signs = [1 if v >= med else -1 for v in values]
    n_pos = sum(1 for s in signs if s > 0)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    runs = 1 + sum(1 for i in range(n - 1) if signs[i] != signs[i + 1])
    mu = (2.0 * n_pos * n_neg) / n + 1.0
    var = (2.0 * n_pos * n_neg * (2.0 * n_pos * n_neg - n)) / (n * n * (n - 1.0))
    if var <= 0.0:
        return None
    return (runs - mu) / math.sqrt(var)


def _midranks(values: Sequence[float | Fraction]) -> list[float]:
    """Return one-based average ranks, preserving observation order."""
    n = len(values)
    order = sorted(range(n), key=lambda i: (values[i], i))
    result = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            result[order[k]] = avg
        i = j + 1
    return result


def spearman_rho(x: list[float], y: list[float]) -> float:
    """Spearman rank correlation of two finite paired samples (average ranks on ties).

    Fewer than three pairs return 0.0: the redundancy caller treats an
    unmeasurable correlation as "no redundancy" (see docs/METHODS.md §5).
    """
    if len(x) != len(y):
        raise ValueError("paired samples must have equal lengths")
    _require_finite_samples(x, y)
    n = len(x)
    if n < 3:
        return 0.0
    rx = _midranks(x)
    ry = _midranks(y)
    mx = sum(rx) / n
    my = sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    vx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    vy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if vx == 0.0 or vy == 0.0:
        return 0.0
    return max(-1.0, min(1.0, cov / (vx * vy)))


# ---------------------------------------------------------------------------
#  Structural statistical functions (pure stdlib, no numpy/scipy)
# ---------------------------------------------------------------------------


def pelt_changepoints(values: list[float], penalty: float | None = None) -> list[int]:
    """Exact dynamic-programming segmentation (legacy PELT entrypoint).

    Detects structural breaks (phase shifts) in a chapter-level metric series
    using standardized values (by global SD when > 0) and the guarded Gaussian
    cost ``count·ln(max(var, 1e-9))`` with mBIC-inspired default penalty
    ``3·ln(n)``. A singleton has zero cost before the penalty.
    The variance floor does not meet PELT's pruning condition; therefore
    every predecessor is considered. Incremental centred moments give O(n²)
    time and O(n) memory without unstable raw-moment subtraction.
    Returns the 0-based indices
    of the *first element after* each changepoint, sorted ascending.

    Edge cases:
    - ``n < 3``  → ``[]``  (too short to split)
    - Constant series → ``[]`` (when ``penalty >= 0``), else ``[1, ..., n-1]``
    - ``penalty=None`` → mBIC-inspired default ``3·ln(n)``
    """
    _require_finite_samples(values)
    if penalty is not None and not _all_finite((penalty,)):
        raise ValueError("changepoint penalty must be finite")
    n = len(values)
    if n < 3:
        return []

    if penalty is None:
        penalty = 3.0 * math.log(n)

    first = values[0]
    if all(v == first for v in values[1:]):
        return [] if penalty >= 0.0 else list(range(1, n))

    # A positive scale preserves the minimizer and keeps extreme finite
    # penalties from overflowing when accumulated over multiple segments.
    cost_multiplier = 1.0
    if abs(penalty) >= float_info.max / (2 * n):
        cost_multiplier = 1.0 / abs(penalty)
        penalty = math.copysign(1.0, penalty)

    # Standardize by global SD (when finite and > 0) for scale- and
    # translation-invariance across sub-unit and large-variance metrics.
    diffs = [v - first for v in values]
    if not _all_finite(diffs):
        exponent = math.frexp(max(abs(v) for v in values))[1]
        anchor = math.ldexp(first, -exponent)
        diffs = [math.ldexp(v, -exponent) - anchor for v in values]
    # Power-of-two scaling preserves the relative differences while
    # keeping the mean and squared deviations in a representable range.
    exponent = math.frexp(max(abs(d) for d in diffs))[1]
    normalized = [math.ldexp(d, -exponent) for d in diffs]
    d_mean = math.fsum(normalized) / n
    global_sd = math.sqrt(math.fsum((d - d_mean) ** 2 for d in normalized) / n)
    scaled = [(d - d_mean) / global_sd for d in normalized]

    math_log = math.log
    # opt[j] = minimum cost of segmenting scaled[0:j]
    opt = [0.0] * (n + 1)
    # last_cp[j] = the last changepoint index for opt[j]
    last_cp = [0] * (n + 1)
    for j in range(1, n + 1):
        # Anchor separately at each end. One distant global anchor can erase
        # representable differences within a later, tightly clustered segment.
        anchor = scaled[j - 1]
        mean = 0.0
        m2 = 0.0
        best_cost = opt[j - 1] + penalty
        best_t = j - 1
        for t in range(j - 2, -1, -1):
            count = j - t
            shifted = scaled[t] - anchor
            delta = shifted - mean
            mean += delta / count
            m2 += delta * (shifted - mean)
            segment_cost = count * math_log(max(m2 / count, 1e-9)) * cost_multiplier
            cost = opt[t] + segment_cost + penalty
            # Prefer the earliest predecessor for exactly equal objectives.
            if cost < best_cost or (cost == best_cost and t < best_t):
                best_cost = cost
                best_t = t
        opt[j] = best_cost
        last_cp[j] = best_t

    # Back-trace
    cps: list[int] = []
    idx = n
    while idx > 0:
        cp = last_cp[idx]
        if cp > 0:
            cps.append(cp)
        idx = cp
    cps.sort()
    return cps


def mann_kendall(
    values: list[float],
) -> tuple[float, float, float] | None:
    """Mann-Kendall monotonic trend test on a finite series (non-parametric).

    Returns ``(tau, S, p_value)`` or ``None`` when ``n < 3``.

    - ``tau``: Kendall's tau-a (S divided by all n·(n−1)/2 pairs)
    - ``S``:   the raw Mann-Kendall statistic
    - ``p_value``: two-sided normal approximation (tie-corrected variance)

    Edge cases:
    - ``n < 3``  → ``None``
    - Constant   → ``(0.0, 0.0, 1.0)``
    """
    _require_finite_samples(values)
    n = len(values)
    if n < 3:
        return None

    # Tie groups
    tie_counts = Counter(values)
    tie_groups = [c for c in tie_counts.values() if c > 1]

    # Variance under H0 (tie-corrected)
    var_s = n * (n - 1.0) * (2.0 * n + 5.0) / 18.0
    for t in tie_groups:
        var_s -= t * (t - 1.0) * (2.0 * t + 5.0) / 18.0

    if var_s <= 0.0:
        return (0.0, 0.0, 1.0)

    # O(n log n) discordant pair count via coordinate compression + Fenwick tree.
    # S = total_pairs - tied_pairs - 2 * inversions, where inversions counts
    # pairs (i < j) with values[i] > values[j].
    unique_vals = sorted(tie_counts)
    rank = {val: idx for idx, val in enumerate(unique_vals, 1)}
    m = len(unique_vals)
    tree = [0] * (m + 1)
    inversions = 0
    for seen, val in enumerate(values):
        r = rank[val]
        le_count = 0
        k = r
        while k > 0:
            le_count += tree[k]
            k -= k & -k
        inversions += seen - le_count
        k = r
        while k <= m:
            tree[k] += 1
            k += k & -k

    total_pairs = n * (n - 1) // 2
    tied_pairs = sum(t * (t - 1) // 2 for t in tie_groups)
    s = float(total_pairs - tied_pairs - 2 * inversions)

    n0 = float(total_pairs)
    tau = s / n0 if n0 > 0.0 else 0.0

    # Hamed & Rao (1998) variance correction for autocorrelated series (n >= 8)
    if n >= 8:
        rank_inputs: Sequence[float | Fraction] = values
        lo, hi = unique_vals[0], unique_vals[-1]
        if max(abs(lo), abs(hi)) >= float_info.max / (2 * n) or hi - lo < float_info.min * n:
            # Exact residuals retain order when slope arithmetic can overflow
            # or lose distinctions in the subnormal range.
            rank_inputs = [Fraction(value) for value in values]
        slopes = [
            (rank_inputs[j] - rank_inputs[i]) / (j - i)
            for i in range(n - 1)
            for j in range(i + 1, n)
        ]
        slopes.sort()
        m_slopes = len(slopes)
        if m_slopes % 2 == 1:
            beta = slopes[m_slopes // 2]
        else:
            beta = (slopes[m_slopes // 2 - 1] + slopes[m_slopes // 2]) / 2
        detrended = [value - beta * i for i, value in enumerate(rank_inputs)]
        ranks = _midranks(detrended)
        mean_r = 0.5 * (n + 1.0)
        d = [r - mean_r for r in ranks]
        denom = math.fsum(x * x for x in d)
        if denom > 0.0:
            sig_bound = 1.96 / math.sqrt(n)
            n_prod = n * (n - 1.0) * (n - 2.0)
            ess_sum = 0.0
            for lag in range(1, n - 2):
                rho_k = math.fsum(d[i] * d[i + lag] for i in range(n - lag)) / denom
                if abs(rho_k) > sig_bound:
                    ess_sum += (n - lag) * (n - lag - 1.0) * (n - lag - 2.0) * rho_k
            n_over_n_star = 1.0 + (2.0 / n_prod) * ess_sum
            if n_over_n_star > 0.0:
                var_s *= n_over_n_star

    # Continuity correction
    if s > 0:
        z = (s - 1.0) / math.sqrt(var_s)
    elif s < 0:
        z = (s + 1.0) / math.sqrt(var_s)
    else:
        z = 0.0

    p = normal_tail_probability(z)
    return (tau, s, p)


def wasserstein_1d(x: list[float], y: list[float]) -> float:
    """1-D Wasserstein (earth mover's) distance between two empirical distributions.

    Computed as the exact L¹ integral between empirical CDFs, including ties
    and unequal sample sizes. Sorting is followed by one linear merge.
    Returns 0.0 when either sample is empty.
    """
    _require_finite_samples(x, y)
    if not x or not y:
        return 0.0
    steps = _empirical_cdf_steps(x, y)
    previous, cdf_x, cdf_y = next(steps)
    difference = abs(cdf_x - cdf_y)
    total = 0.0
    for value, cdf_x, cdf_y in steps:
        if difference:
            width = value - previous
            # Weight endpoints separately if an unweighted finite width
            # overflows. Skip zero mass entirely, avoiding 0 * infinity.
            total += (difference * width if math.isfinite(width)
                      else difference * value - difference * previous)
        difference = abs(cdf_x - cdf_y)
        previous = value
    return total


def _empirical_cdf_steps(
    x: list[float], y: list[float]
) -> Iterator[tuple[float, float, float]]:
    """Yield right-continuous CDF pairs at each distinct finite sample knot."""
    sx, sy = sorted(x), sorted(y)
    na, nb = len(sx), len(sy)
    i = j = 0
    while i < na or j < nb:
        value = min(sx[i] if i < na else math.inf, sy[j] if j < nb else math.inf)
        while i < na and sx[i] <= value:
            i += 1
        while j < nb and sy[j] <= value:
            j += 1
        yield value, i / na, j / nb


def ks_2sample(x: list[float], y: list[float]) -> tuple[float, float]:
    """Two-sample Kolmogorov-Smirnov test (approximate p via asymptotic formula).

    Returns ``(D, p_value)`` where D is the maximum absolute CDF difference.
    Returns ``(0.0, 1.0)`` when either sample is empty.
    """
    _require_finite_samples(x, y)
    if not x or not y:
        return (0.0, 1.0)
    na, nb = len(x), len(y)
    d_max = max(abs(a - b) for _value, a, b in _empirical_cdf_steps(x, y))
    if d_max == 0.0:
        return (0.0, 1.0)

    # Asymptotic p-value (Kolmogorov distribution approximation)
    en = math.sqrt(na * nb / (na + nb))
    lam = (en + 0.12 + 0.11 / en) * d_max
    return (d_max, _kolmogorov_survival(lam))


def _kolmogorov_survival(lam: float) -> float:
    """Stable limiting Kolmogorov survival function, not finite-sample calibration."""
    if lam <= 0.0:
        return 1.0
    # The transformed CDF series converges rapidly for small lambda; the
    # alternating survival series is stable for larger lambda.
    if lam < 1.0:
        cdf = math.sqrt(2.0 * math.pi) / lam * sum(
            math.exp(-((2 * k - 1) * math.pi) ** 2 / (8.0 * lam * lam))
            for k in range(1, 11)
        )
        p = 1.0 - cdf
    else:
        p = 2.0 * sum(
            ((-1.0) ** (k - 1)) * math.exp(-2.0 * k * k * lam * lam) for k in range(1, 21)
        )
    p = max(0.0, min(1.0, p))
    return p


def dunning_g2(obs_a: int, obs_b: int, total_a: int, total_b: int) -> float:
    """Dunning's G² (log-likelihood ratio) for keyness of a term.

    Compares the full term/non-term by sub-corpus A/B contingency table
    (Dunning 1993, section 5.3), using natural logarithms.
    Returns a signed G² value: positive = over-represented in A,
    negative = under-represented.  Returns 0.0 when totals are zero
    or the term has the same rate in both corpora. Observed counts must be
    between zero and their respective positive corpus totals.
    """
    if total_a <= 0 or total_b <= 0:
        return 0.0
    if not (0 <= obs_a <= total_a and 0 <= obs_b <= total_b):
        raise ValueError("Term counts must be between zero and corpus totals")
    if obs_a * total_b == obs_b * total_a:
        return 0.0
    c = obs_a + obs_b
    n = total_a + total_b
    exact_cells = (
        (obs_a, total_a * c),
        (obs_b, total_b * c),
        (total_a - obs_a, total_a * (n - c)),
        (total_b - obs_b, total_b * (n - c)),
    )
    if all(10 * abs(observed * n - expected_numerator) <= expected_numerator
           for observed, expected_numerator in exact_cells):
        # Sum centered Poisson deviances: E*((1+x)*log(1+x)-x),
        # x=(O-E)/E. The linear terms cancel over the contingency table.
        # For |x| <= .1, evaluate its convergent series without subtracting
        # nearly equal floats. Integer residuals also avoid rounded O/E.
        terms = []
        for observed, expected_numerator in exact_cells:
            residual = observed * n - expected_numerator
            relative = residual / expected_numerator
            factor = math.fsum((-relative) ** k / ((k + 2) * (k + 1))
                               for k in range(32))
            terms.append((residual / n) * relative * factor)
        g2 = 2.0 * math.fsum(terms)
    else:
        g2 = max(0.0, 2.0 * math.fsum(
            observed * math.log(observed / (expected_numerator / n))
            for observed, expected_numerator in exact_cells if observed > 0
        ))

    # Sign: positive when A is over-represented
    if obs_a * total_b < obs_b * total_a:
        g2 = -g2
    return g2


def hill_estimator(values: list[float], k: int | None = None) -> float | None:
    """Hill estimator for the tail index (power-law exponent) alpha-hat.

    Uses the *k* largest finite observations. ``k=None`` defaults to ``floor(sqrt(n))``.
    Returns ``None`` when fewer than 5 observations or ``k < 2``, or when
    the k-th order statistic is non-positive (log undefined).

    The Hill estimator is alpha = [1/k * sum ln(x_(n-i+1) / x_(n-k))]^-1
    where x_(.) are order statistics.
    """
    _require_finite_samples(values)
    n = len(values)
    if n < 5:
        return None
    if k is None:
        k = max(2, int(math.sqrt(n)))
    if k < 2 or k >= n:
        return None

    sorted_vals = sorted(values)
    # x_{(n-k)} is the threshold
    threshold = sorted_vals[n - k - 1]
    if threshold <= 0.0:
        return None

    log_ratios = []
    for value in sorted_vals[n - k:]:
        relative = (value - threshold) / threshold
        # Preserve near ties and avoid overflow when the ratio is immense.
        log_ratios.append(math.log1p(relative) if math.isfinite(relative)
                          else math.log(value) - math.log(threshold))
    log_sum = math.fsum(log_ratios)

    if log_sum <= 0.0:
        return None
    return k / log_sum


def goh_barabasi_fitness(degrees: list[int]) -> dict[str, float] | None:
    """Approximate degree-tail diagnostic (legacy compatibility name).

    Uses the approximate discrete exponent from Clauset, Shalizi & Newman
    (2009, Eq. 3.7), ``alpha = 1 + n / sum ln(k_i / (k_min - 0.5))``, then
    reports the Kolmogorov–Smirnov distance between the empirical and fitted
    CDFs (truncated continuous approximation). The retained ``p_value`` is an
    uncalibrated limiting-tail statistic: parameters were fitted to the same
    dependent graph degrees, without discrete goodness-of-fit refitting. It
    does not establish a power law, scale-free network or literary structure.

    Returns ``{"exponent", "ks_distance", "p_value"}`` or ``None`` when the
    sequence is empty, shorter than 5, all-zero, or constant (no fit).

    Edge cases:
    - empty / only zeros → ``None``
    - ``n < 5`` → ``None``
    - all equal positive degrees → ``None`` (degenerate fit)
    """
    pos = [d for d in degrees if d > 0]
    n = len(pos)
    if n < 5:
        return None
    k_min = min(pos)
    k_max = max(pos)
    if k_min == k_max:
        return None

    denom = sum(math.log(k / (k_min - 0.5)) for k in pos)
    if denom <= 0.0:
        return None
    alpha = 1.0 + n / denom
    if alpha <= 1.0:
        return None

    sorted_pos = sorted(pos)
    # Continuous power-law CDF truncated to [k_min, k_max] for KS comparison.
    trunc = 1.0 - (k_max / k_min) ** (1.0 - alpha)

    def cdf_theory(k: float) -> float:
        if trunc <= 0.0:
            return 1.0
        value = (1.0 - (k / float(k_min)) ** (1.0 - alpha)) / trunc
        return float(max(0.0, min(1.0, value)))

    d_max = 0.0
    for i, k in enumerate(sorted_pos):
        theo = cdf_theory(float(k))
        d_max = max(d_max, abs((i + 1) / n - theo), abs(i / n - theo))

    en = math.sqrt(n)
    lam = (en + 0.12 + 0.11 / en) * d_max
    p = _kolmogorov_survival(lam)
    return {
        "exponent": round(alpha, 4),
        "ks_distance": round(d_max, 4),
        "p_value": round(p, 4),
    }


def cooccurrence_degrees(tokens: Sequence[str], window: int = 2) -> list[int]:
    """Degree sequence of the undirected word co-occurrence graph.

    Nodes are token types; an undirected edge joins every pair within
    ``window`` positions (excluding self-loops). Returns one degree per
    distinct token (isolates included as 0) in sorted node order, so the
    downstream log-sum is independent of the hash seed; empty for empty input.
    """
    if not tokens or window < 1:
        return []
    nodes: set[str] = set()
    edges: set[tuple[str, str]] = set()
    for i, a in enumerate(tokens):
        nodes.add(a)
        for j in range(i + 1, min(i + 1 + window, len(tokens))):
            b = tokens[j]
            if a != b:
                edges.add((a, b) if a < b else (b, a))
    deg: dict[str, int] = dict.fromkeys(nodes, 0)
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1
    return [deg[key] for key in sorted(deg)]


def sn_estimator(values: list[float]) -> float:
    """Sn robust scale estimator (Rousseeuw & Croux 1993).

    Sn = 1.1926 · low-median_i { high-median_j |xi − xj| }, including self
    distances. Uses Gaussian asymptotic scaling, without a finite-n correction.
    Finite samples use O(n log n) time and O(n) memory: each inner median is
    selected from two monotone distance sequences around a sorted observation.
    Returns 0.0 for fewer than 2 observations. Nonfinite direct inputs retain
    the exhaustive implementation's ordering behavior; production rejects them.
    """
    n = len(values)
    if n < 2:
        return 0.0

    try:
        finite = all(math.isfinite(value) for value in values)
    except OverflowError:
        # Python integers can exceed the float range without their exact
        # differences doing so. Keep the original direct-call behavior.
        finite = False
    if not finite:
        inner_medians = [sorted(abs(value - other) for other in values)[n // 2]
                         for value in values]
        return SN_TO_SIGMA * sorted(inner_medians)[(n - 1) // 2]

    ordered = sorted(values)
    inner_medians = []
    count = n // 2 + 1  # high inner median: number of observations on the left
    for i, value in enumerate(ordered):
        # Distances increase away from value on each side. Include the self
        # distance on the lower side and partition their merged order at count.
        lower_size, upper_size = i + 1, n - i - 1
        low, high = max(0, count - upper_size), min(count, lower_size)
        while low <= high:
            lower = (low + high) // 2
            upper = count - lower
            lower_left = abs(value - ordered[i - lower + 1]) if lower else -math.inf
            lower_right = abs(value - ordered[i - lower]) if lower < lower_size else math.inf
            upper_left = abs(value - ordered[i + upper]) if upper else -math.inf
            upper_right = abs(value - ordered[i + upper + 1]) if upper < upper_size else math.inf
            if lower_left > upper_right:
                high = lower - 1
            elif upper_left > lower_right:
                low = lower + 1
            else:
                inner_medians.append(max(lower_left, upper_left))
                break
    raw = sorted(inner_medians)[(n - 1) // 2]  # low outer median
    return SN_TO_SIGMA * raw


def _weighted_median(items: list[tuple[float, int]], total_weight: int) -> float:
    """Return the weighted lower-median value in O(len(items)) expected time."""
    target = (total_weight + 1) // 2
    candidates = items
    while len(candidates) > 32:
        n = len(candidates)
        a = candidates[0][0]
        b = candidates[n // 2][0]
        c = candidates[-1][0]
        if a > b:
            a, b = b, a
        if b > c:
            b = c
            if a > b:
                b = a
        pivot = b

        less: list[tuple[float, int]] = []
        greater: list[tuple[float, int]] = []
        w_less = 0
        w_eq = 0
        for val, w in candidates:
            if val < pivot:
                less.append((val, w))
                w_less += w
            elif val > pivot:
                greater.append((val, w))
            else:
                w_eq += w

        if target <= w_less:
            candidates = less
        elif target <= w_less + w_eq:
            return pivot
        else:
            target -= w_less + w_eq
            candidates = greater

    candidates.sort(key=lambda pair: pair[0])
    cum = 0
    for val, w in candidates:
        cum += w
        if cum >= target:
            return val
    return candidates[-1][0]


def qn_estimator(values: list[float]) -> float:
    """Qn robust scale estimator (Rousseeuw & Croux 1993).

    Qn = 2.21914 · {|xi − xj|; i < j}_(h) where h = ⌊n/2⌋·(⌊n/2⌋+1)/2 ≈ first
    quartile of all pairwise distances. Requires finite observations and
    returns 0.0 for a sample of size zero or one.
    Uses O(n log n) exact order-statistic selection in O(n) space without
    materializing the O(n²) distance matrix.
    """
    # NaN distances break the ordering invariant and can stall selection.
    if any(not isinstance(value, int) and not math.isfinite(value) for value in values):
        raise ValueError("Qn requires finite observations")
    n = len(values)
    if n < 2:
        return 0.0

    y = sorted(values)
    # h = binomial(floor(n/2)+1, 2) ≈ first quartile index (1-based)
    h_n = n // 2 + 1
    h = h_n * (h_n - 1) // 2
    total_pairs = n * (n - 1) // 2
    h = max(1, min(h, total_pairs))

    # Active column bounds [left[i], right[i]] for each row i in 1..n-1,
    # representing pairwise differences y[i] - y[j] (non-increasing in j).
    left = [0] * n
    right = [i - 1 for i in range(n)]
    p_bounds = [0] * n
    q_bounds = [0] * n

    raw = 0.0
    while True:
        candidates: list[tuple[float, int]] = []
        total_weight = 0
        for i in range(1, n):
            lo = left[i]
            hi = right[i]
            if lo <= hi:
                mid = (lo + hi) // 2
                w = hi - lo + 1
                candidates.append((y[i] - y[mid], w))
                total_weight += w

        trial = _weighted_median(candidates, total_weight)

        count_lt = 0
        count_le = 0
        p = 0
        q = 0
        for i in range(1, n):
            yi = y[i]
            while p < i and yi - y[p] >= trial:
                p += 1
            p_bounds[i] = p
            count_lt += i - p

            while q < i and yi - y[q] > trial:
                q += 1
            q_bounds[i] = q
            count_le += i - q

        if count_lt < h <= count_le:
            raw = 0.0 if trial == 0.0 else trial
            break
        if h <= count_lt:
            for i in range(1, n):
                if p_bounds[i] > left[i]:
                    left[i] = p_bounds[i]
        else:
            for i in range(1, n):
                if q_bounds[i] - 1 < right[i]:
                    right[i] = q_bounds[i] - 1

    # Modern Gaussian asymptotic scaling, without a finite-n correction.
    return QN_TO_SIGMA * raw


def jacobi_eigh(
    matrix: list[list[float]], tol: float = 1e-12, max_sweeps: int = 200
) -> tuple[list[float], list[list[float]]]:
    """
    Eigenvalues and eigenvectors of a symmetric matrix via cyclic Jacobi
    rotations (pure stdlib, deterministic). Returns (eigenvalues, eigenvectors)
    where ``eigenvectors[i]`` is the unit eigenvector belonging to
    ``eigenvalues[i]``; pairs are sorted by eigenvalue descending.
    """
    n = len(matrix)
    a = [row[:] for row in matrix]
    v = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for _ in range(max_sweeps):
        off = sum(a[i][j] ** 2 for i in range(n) for j in range(i + 1, n))
        if off <= tol * tol:
            break
        for p in range(n):
            for q in range(p + 1, n):
                if abs(a[p][q]) <= 1e-300:
                    continue
                theta = (a[q][q] - a[p][p]) / (2.0 * a[p][q])
                t = math.copysign(1.0, theta) / (abs(theta) + math.sqrt(theta**2 + 1.0))
                c = 1.0 / math.sqrt(t**2 + 1.0)
                s = t * c
                app = c * c * a[p][p] - 2.0 * s * c * a[p][q] + s * s * a[q][q]
                aqq = s * s * a[p][p] + 2.0 * s * c * a[p][q] + c * c * a[q][q]
                a[p][q] = a[q][p] = 0.0
                a[p][p] = app
                a[q][q] = aqq
                for k in range(n):
                    if k in (p, q):
                        continue
                    akp = a[k][p]
                    akq = a[k][q]
                    a[k][p] = a[p][k] = c * akp - s * akq
                    a[k][q] = a[q][k] = s * akp + c * akq
                for k in range(n):
                    vkp = v[k][p]
                    vkq = v[k][q]
                    v[k][p] = c * vkp - s * vkq
                    v[k][q] = s * vkp + c * vkq
    eigen = [(a[i][i], [v[j][i] for j in range(n)]) for i in range(n)]
    eigen.sort(key=lambda pair: pair[0], reverse=True)
    return [e for e, _ in eigen], [vec for _, vec in eigen]


Z_COLOR_LIMIT = 2.5


def z_color(z: float) -> str:
    """
    Deterministic diverging colour scale for robust z-scores
    (blue = below house mean, grey = on mean, orange = above).
    Clamped to [-2.5, +2.5]; no external colour libraries.
    """
    stops = (
        (-Z_COLOR_LIMIT, (43, 108, 176)),
        (-1.0, (123, 167, 208)),
        (0.0, (229, 231, 235)),
        (1.0, (232, 176, 122)),
        (Z_COLOR_LIMIT, (192, 86, 33)),
    )
    z = max(stops[0][0], min(stops[-1][0], z))
    for (z0, c0), (z1, c1) in pairwise(stops):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            rgb = tuple(round(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))
            return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
    return f"#{stops[-1][1][0]:02x}{stops[-1][1][1]:02x}{stops[-1][1][2]:02x}"


PASSPORT_TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "style_passport": "STYLE REFERENCE",
        "house_style": "chapter comparison",
        "review_start": "Start with a chapter whose measurements differ. Read the passage to see whether the difference fits the scene.",
        "review_unavailable": "Chapter comparison needs enough measurable text. Try a longer manuscript with chapter headings.",
        "chapter": "chapter",
        "chapters": "chapters",
        "median": "median",
        "band": "band",
        "constant": "constant",
        "zero_mad": "zero MAD; chapter values vary",
        "reference_unavailable": "reference unavailable: {measured}/{required} measurable chapters",
        "consistency": "Comparisons within the limit",
        "cells_in_band": "of measurable cells below the deviation cutoff",
        "multiplicity": "Multiplicity",
        "expected_hits": "normal-model reference hits",
        "fdr_confirmed": "nominal FDR selection",
        "cells": "cells",
        "order_indicators": "Order indicators (exploratory)",
        "order_unavailable": "unavailable",
        "order_features": "features measured",
        "order_flags": "features with a heuristic flag",
        "dimension": "Rank axis",
        "variance": "regularized eigenvalue share",
        "flagged": "flagged",
        "redundant": "Redundant features",
        PASSPORT_LABEL_STRUCTURAL: "Structural diagnostics",
        PASSPORT_LABEL_SEGMENTED: "segmented features",
        PASSPORT_LABEL_TRENDING: "trending features",
        PASSPORT_LABEL_SHIFTED: "shifted features",
    },
    "de": {
        "style_passport": "STILREFERENZ",
        "house_style": "Kapitelvergleich",
        "review_start": "Beginne bei einem Kapitel mit auffälligen Messwerten. Lies die Stelle im Zusammenhang und prüfe, ob der Unterschied zur Szene passt.",
        "review_unavailable": "Für einen Kapitelvergleich braucht Lixity ausreichend messbaren Text. Probiere es mit einem längeren Manuskript mit Kapitelüberschriften.",
        "chapter": "Kapitel",
        "chapters": "Kapitel",
        "median": "Median",
        "band": "Korridor",
        "constant": "konstant",
        "zero_mad": "MAD = 0; Kapitelwerte unterscheiden sich",
        "reference_unavailable": "Referenz nicht verfügbar: {measured}/{required} messbare Kapitel",
        "consistency": "Vergleiche innerhalb der Schwelle",
        "cells_in_band": "der messbaren Zellen unter der Abweichungsschwelle",
        "multiplicity": "Multiplizität",
        "expected_hits": "Treffer als Referenz des Normalmodells",
        "fdr_confirmed": "nominale FDR-Auswahl",
        "cells": "Zellen",
        "order_indicators": "Reihenfolgehinweise (explorativ)",
        "order_unavailable": "nicht verfügbar",
        "order_features": "Merkmale gemessen",
        "order_flags": "Merkmale mit heuristischem Hinweis",
        "dimension": "Rangachse",
        "variance": "regularisierter Eigenwertanteil",
        "flagged": "auffällig",
        "redundant": "Redundante Merkmale",
        PASSPORT_LABEL_STRUCTURAL: "Strukturelle Diagnostik",
        PASSPORT_LABEL_SEGMENTED: "segmentierte Merkmale",
        PASSPORT_LABEL_TRENDING: "trendende Merkmale",
        PASSPORT_LABEL_SHIFTED: "verschobene Merkmale",
    },
}


@dataclass
class StyleFingerprint:
    """
    Descriptive within-manuscript reference and exploratory model selections.

    - values:       feature -> {chapter_num: value} (None = not measurable)
    - baseline:     feature -> {"median", "mad", "sigma", "n"}
    - z_scores:     chapter -> {feature: z*}  (noise-adjusted, uncalibrated)
    - effect_sizes: chapter -> {feature: z}   (deviation in house-style sigma)
    - deviations:   chapter -> {feature: z*}  (only |z*| >= z_mild)
    - fdr_flagged:  chapter -> [feature]      (nominal BH/BY selection)
    - consistency:  share of measurable cells below the z* cutoff [0, 1], or None when unmeasured
    - dimensions:   exploratory rank-space axes (loadings/scores)
    - redundant_features: feature pairs with |Spearman rho| >= 0.8
    """

    values: dict[str, dict[int, float | None]] = field(default_factory=dict)
    baseline: dict[str, dict[str, float | int | str]] = field(default_factory=dict)
    z_scores: dict[int, dict[str, float]] = field(default_factory=dict)
    effect_sizes: dict[int, dict[str, float]] = field(default_factory=dict)
    cliffs_delta: dict[int, dict[str, float]] = field(default_factory=dict)
    deviations: dict[int, dict[str, float]] = field(default_factory=dict)
    fdr_flagged: dict[int, list[str]] = field(default_factory=dict)
    expected_false_positives: float = 0.0
    consistency: float | None = None
    n_chapters: int = 0
    chapter_registers: dict[int, str] = field(default_factory=dict)
    register_profiles: dict[str, dict[str, list[float | None]]] = field(default_factory=dict)
    register_targets: dict[int, dict[str, dict[str, Any]]] = field(default_factory=dict)
    dimensions: list[dict[str, Any]] = field(default_factory=list)
    dimension_diagnostics: dict[str, Any] = field(default_factory=dict)
    mahalanobis_distances: dict[int, float] = field(default_factory=dict)
    redundant_features: list[dict[str, Any]] = field(default_factory=list)
    baseline_diagnostics: dict[str, Any] = field(default_factory=dict)
    structural_diagnostics: dict[str, Any] = field(default_factory=dict)
    thresholds: FingerprintThresholds = field(default_factory=FingerprintThresholds)
    # Internal, unrounded axis scales for interpretation; the passport contract
    # and its raw scores/flags are intentionally unchanged.
    dimension_axis_scales: list[float | None] = field(default_factory=list, repr=False, compare=False)

    @property
    def measured_cells(self) -> int:
        """Number of chapter-feature cells supporting the consistency ratio."""
        return sum(len(cells) for cells in self.z_scores.values())

    def interpretation(self) -> dict[str, Any]:
        """Additive interpretation contract; no claim of calibrated error control."""
        pair_bound = 1.0 / MAD_TO_SIGMA
        pairs = [name for name, _, _ in FEATURES
                 if self.baseline.get(name, {}).get("n") == 2
                 and self.baseline[name].get("comparison_status") == "available"]
        # A floating-point median need not represent the exact midpoint of two
        # adjacent values. Never call a cutoff unreachable if numerical z*
        # already exceeds it; zero SE bounds the implemented nonnegative-SE path.
        numerical_bounds = {
            name: max(pair_bound, max((abs(significance_z(
                value, float(self.baseline[name]["median"]),
                float(self.baseline[name]["sigma"]), 0.0))
                for value in self.values.get(name, {}).values() if value is not None), default=0.0))
            for name in pairs
        }
        return {
            "schema_version": "style-interpretation/1",
            "mode": "exploratory",
            "normal_tail_calibration": "not_established",
            "fdr_guarantee": "not_established",
            "band": {"sigma_multiplier": REFERENCE_BAND_SIGMA, "includes_se": False},
            "deviation": {"absolute_z_star_min": self.thresholds.z_mild, "includes_se": True},
            "consistency": {"absolute_z_star_lt": self.thresholds.z_mild,
                            "excludes_unavailable": True},
            "fdr": {"method": self.thresholds.fdr_method, "q": self.thresholds.fdr_q,
                    "probability_source": "standard_normal_tail_of_same_sample_z_star"},
            "normal_model_reference": {"count": round(self.expected_false_positives, 2),
                                       "measured_cells": self.measured_cells,
                                       "absolute_z_cutoff": self.thresholds.z_mild},
            "paragraph_layer": {
                "absolute_z_min": PARAGRAPH_LAYER_Z_CUTOFF,
                "reference_scope": "all_measurable_paragraphs_within_each_chapter",
                "z_decimals": PARAGRAPH_LAYER_Z_DECIMALS,
                "cutoff_applied_to": "rounded_z",
            },
            "register_excluded_chapters": sorted(self.chapter_registers),
            "two_chapter_features": pairs,
            "two_chapter_abs_z_star_upper_bound": pair_bound,
            "two_chapter_bound_assumption": "exact_arithmetic",
            "two_chapter_abs_z_star_upper_bounds": numerical_bounds,
            "two_chapter_rounding_sensitive_features": [
                name for name in pairs
                if not math.isclose(numerical_bounds[name], pair_bound, rel_tol=1e-12)
            ],
            "unreachable_deviation_features": [
                name for name in pairs if self.thresholds.z_mild > numerical_bounds[name]
            ],
        }

    def interpretation_texts(
        self, labels: Mapping[str, str] | None = None, language_key: str = "en"
    ) -> dict[str, str]:
        """Use the JSON contract's thresholds for the UI and text legend alike."""
        pack = analysis_labels_for(language_key)

        def text(key: str) -> str:
            return (labels or {}).get(key, pack.get(key, analysis_labels_for("en")[key]))

        info = self.interpretation()
        fields = {
            "band": precise_num(info["band"]["sigma_multiplier"], language_key),
            "z": precise_num(info["deviation"]["absolute_z_star_min"], language_key),
            "method": str(info["fdr"]["method"]).upper(),
            "q": precise_num(info["fdr"]["q"], language_key),
            "layer": precise_num(info["paragraph_layer"]["absolute_z_min"], language_key),
            "limit": format_num(info["two_chapter_abs_z_star_upper_bound"], language_key, 5),
            "scale": format_num(MAD_TO_SIGMA, language_key, 4),
            "count": len(info["unreachable_deviation_features"]),
        }
        notes = {key: text(key).format(**fields) for key in (
            "selection_limits", "decision_legend", "decision_band", "decision_deviation",
            "decision_fdr", "decision_layer",
        )}
        if info["unreachable_deviation_features"]:
            notes["small_sample"] = text("selection_two_chapters").format(**fields)
        if info["two_chapter_rounding_sensitive_features"]:
            notes["rounding_sensitive"] = text("selection_pair_rounding")
        if info["register_excluded_chapters"]:
            notes["register_exemptions"] = (labels or {}).get(
                "analysis_scope_exemption",
                workspace_labels_for(language_key)["analysis_scope_exemption"])
        return notes

    @classmethod
    def from_metrics(
        cls, metrics: Any, thresholds: FingerprintThresholds | None = None,
        config: CorpusConfig | None = None,
    ) -> "StyleFingerprint":
        """Derive the fingerprint, rejecting non-finite measurements and invalid SEs."""
        thresholds = thresholds or FingerprintThresholds()
        chapters = getattr(metrics, "chapters", []) or []
        profiles, assignments = validate_register_settings(
            config.register_profiles if config is not None else {},
            config.chapter_registers if config is not None else {},
        )
        # Empty workspaces retain configured profiles for Settings, but have
        # no chapter assignments or target measurements to resolve yet.
        chapter_registers = resolve_chapter_registers(chapters, assignments) if chapters else {}
        # Numeric chapter fields keep their wire format. Use the actual profile
        # for live measurements and the supplied profile for restored metrics.
        unavailable = getattr(metrics, "_unavailable_style_features", None)
        if unavailable is None:
            unavailable = (unavailable_style_features(resolve_language(config), config)
                           if config is not None and config.language != "auto" else frozenset())
        values: dict[str, dict[int, float | None]] = {}
        ses: dict[str, dict[int, float]] = {}
        for field_name, _label, _unit in FEATURES:
            col: dict[int, float | None] = {}
            se_col: dict[int, float] = {}
            for chapter in chapters:
                raw = getattr(chapter, field_name, None)
                if isinstance(raw, int | float):
                    try:
                        finite = math.isfinite(raw)
                    except OverflowError:
                        finite = False
                    if not finite:
                        raise ValueError(f"Chapter {chapter.num} {field_name} must be finite")
                # Comparability floors: tiny chapters and sentence-distribution
                # features with few sentences stay unavailable instead of
                # producing unstable deviations and FDR flags.
                if (field_name in unavailable or chapter.words < MIN_COMPARABLE_WORDS
                        or (field_name == "asl" and not chapter.sentences)
                        or (field_name in SENTENCE_DISTRIBUTION_FEATURES
                            and chapter.sentences < MIN_COMPARABLE_SENTENCES)):
                    col[chapter.num] = None
                else:
                    col[chapter.num] = (
                        float(raw) if isinstance(raw, int | float) and chapter.words > 0 else None
                    )
                se_raw = getattr(chapter, "style_se", {}).get(field_name)
                if se_raw is not None:
                    try:
                        valid_se = (not isinstance(se_raw, bool) and isinstance(se_raw, int | float)
                                    and math.isfinite(se_raw) and se_raw >= 0)
                    except OverflowError:
                        valid_se = False
                    if not valid_se:
                        raise ValueError(
                            f"Chapter {chapter.num} {field_name} standard error must be finite and nonnegative"
                        )
                se_col[chapter.num] = float(se_raw) if isinstance(se_raw, int | float) else 0.0
            values[field_name] = col
            ses[field_name] = se_col

        baseline: dict[str, dict[str, float | int | str]] = {}
        z_scores: dict[int, dict[str, float]] = {c.num: {} for c in chapters}
        effect_sizes: dict[int, dict[str, float]] = {c.num: {} for c in chapters}
        cliffs: dict[int, dict[str, float]] = {c.num: {} for c in chapters}
        measured_cells = 0
        in_band = 0
        p_cells: list[tuple[int, str, float]] = []
        for field_name, _label, _unit in FEATURES:
            obs = [v for v in values[field_name].values() if v is not None]
            if len(obs) < thresholds.min_chapters:
                baseline[field_name] = {"median": 0.0, "mad": 0.0, "sigma": 0.0, "n": len(obs),
                                        "comparison_status": "insufficient_chapters"}
                continue
            centre = median(obs)
            spread = mad(obs, centre)
            is_varying = any(value != centre for value in obs)
            if spread > 0.0:
                sigma = MAD_TO_SIGMA * spread
                if not math.isfinite(sigma):
                    raise ValueError(f"{field_name} reference spread exceeds the finite numerical range")
                status = "available"
            elif is_varying:
                fallback_sigma = sn_estimator(obs)
                if fallback_sigma <= 0.0:
                    fallback_sigma = qn_estimator(obs)
                if fallback_sigma > 0.0 and math.isfinite(fallback_sigma):
                    sigma = fallback_sigma
                    status = "available"
                else:
                    sigma = 0.0
                    status = "zero_mad_varying"
            else:
                sigma = 0.0
                status = "zero_mad_constant"
            baseline[field_name] = {
                "median": centre,
                "mad": spread,
                "sigma": sigma,
                "n": len(obs),
                "comparison_status": status,
            }
            chapter_cliffs = _chapter_cliff_deltas(values[field_name])
            for chapter in chapters:
                value = values[field_name].get(chapter.num)
                if value is None:
                    continue
                cliffs[chapter.num][field_name] = chapter_cliffs[chapter.num]
                if sigma <= 0.0:
                    continue
                z_raw = robust_z(value, centre, spread) if spread > 0.0 else (value - centre) / sigma
                z_sig = significance_z(value, centre, sigma, ses[field_name][chapter.num])
                z_scores[chapter.num][field_name] = z_sig
                effect_sizes[chapter.num][field_name] = z_raw
                measured_cells += 1
                if abs(z_sig) < thresholds.z_mild:
                    in_band += 1
                if chapter.num not in chapter_registers:
                    p_cells.append((chapter.num, field_name, normal_tail_probability(z_sig)))

        deviations: dict[int, dict[str, float]] = {}
        for chapter in chapters:
            flagged = {
                feat: z
                for feat, z in z_scores.get(chapter.num, {}).items()
                if abs(z) >= thresholds.z_mild
            }
            if flagged and chapter.num not in chapter_registers:
                deviations[chapter.num] = flagged

        fdr_cells = fdr_rejects(p_cells, q=thresholds.fdr_q, method=thresholds.fdr_method)
        fdr_flagged: dict[int, list[str]] = {}
        for chapter_num, field_name in fdr_cells:
            fdr_flagged.setdefault(chapter_num, []).append(field_name)

        expected_fp = (
            measured_cells * normal_tail_probability(thresholds.z_mild) if measured_cells else 0.0
        )
        consistency = (in_band / measured_cells) if measured_cells else None
        register_targets: dict[int, dict[str, dict[str, Any]]] = {}
        for chapter_num, name in chapter_registers.items():
            comparisons: dict[str, dict[str, Any]] = {}
            for feature, (lower, upper) in profiles[name].items():
                value = values[feature].get(chapter_num)
                position = target_position(value, lower, upper)
                comparisons[feature] = {"lower": lower, "upper": upper,
                                        "value": value, "position": position}
            register_targets[chapter_num] = comparisons
        fingerprint = cls(
            values=values,
            baseline=baseline,
            z_scores=z_scores,
            effect_sizes=effect_sizes,
            cliffs_delta=cliffs,
            deviations=deviations,
            fdr_flagged=fdr_flagged,
            expected_false_positives=expected_fp,
            consistency=consistency,
            n_chapters=len(chapters),
            thresholds=thresholds,
            chapter_registers=chapter_registers,
            register_profiles=profiles,
            register_targets=register_targets,
        )
        fingerprint.dimensions = fingerprint._derive_dimensions()
        fingerprint.redundant_features = fingerprint._derive_redundancies()
        fingerprint.baseline_diagnostics = fingerprint._derive_baseline_diagnostics()
        fingerprint.structural_diagnostics = fingerprint._derive_structural_diagnostics()
        return fingerprint

    def _derive_baseline_diagnostics(self) -> dict[str, Any]:
        """
        Exploratory order indicators, not a test of exchangeability.

        Only complete chapter series can support the order-based calculations:
        removing an unavailable chapter must not make its neighbours adjacent.
        The local flag thresholds are heuristic and do not establish an error
        rate or independence. Retain per-feature coverage and null for an
        undefined indicator instead of averaging opposing autocorrelations.
        """
        chapters = sorted({chapter for column in self.values.values() for chapter in column})
        features: dict[str, dict[str, Any]] = {}
        runs_flagged: list[str] = []
        lag1_flagged: list[str] = []
        measured_features = 0
        for field_name, _label, _unit in FEATURES:
            column = self.values.get(field_name, {})
            observed = [ch for ch in chapters if column.get(ch) is not None]
            if not observed:
                continue
            missing = [ch for ch in chapters if column.get(ch) is None]
            series = [float(value) for ch in observed if (value := column[ch]) is not None]
            rz = runs_above_median_z(series) if not missing else None
            rho1 = lag1_autocorrelation(series) if not missing else None
            critical = 1.0 / math.sqrt(len(series)) if rho1 is not None else None
            if rz is not None and abs(rz) >= 1.96:
                runs_flagged.append(field_name)
            if rho1 is not None and critical is not None and abs(rho1) >= critical:
                lag1_flagged.append(field_name)
            if rz is not None or rho1 is not None:
                measured_features += 1
            features[field_name] = {
                "observed_chapters": observed,
                "missing_chapters": missing,
                "runs_z": round(rz, 4) if rz is not None else None,
                "lag1_rho": round(rho1, 4) if rho1 is not None else None,
                "lag1_critical": round(critical, 4) if critical is not None else None,
            }
        return {
            "n_chapters": self.n_chapters,
            "features": features,
            "measured_features": measured_features,
            "runs_flagged": sorted(runs_flagged),
            "lag1_flagged": sorted(lag1_flagged),
        }

    def _derive_structural_diagnostics(self) -> dict[str, Any]:
        """Structural diagnostics per usable feature: changepoints, trends, robust scales.

        - **changepoints**: guarded-cost segmentation indices (0-based) per feature
        - **trends**: Mann-Kendall (tau, S, p) per feature
        - **robust_scales**: Sn and Qn estimators per feature, compared to 1.4826·MAD
        - **tail_index**: Hill tail exponent (alpha-hat) per feature (n >= 5)
        - **distribution_shift**: Wasserstein-1D + two-sample KS, first half of
          chapters vs second half (n >= 4 with both halves >= 2)
        """
        fields = self._usable_features()
        changepoints: dict[str, list[int]] = {}
        trends: dict[str, dict[str, float]] = {}
        robust_scales: dict[str, dict[str, float]] = {}
        tail_index: dict[str, float] = {}
        distribution_shift: dict[str, dict[str, float]] = {}
        segmentation_unavailable: list[str] = []
        distribution_unavailable: list[str] = []
        distribution_incomplete: list[str] = []
        trend_incomplete: list[str] = []
        chapter_ids = sorted({chapter for column in self.values.values() for chapter in column})
        midpoint = len(chapter_ids) // 2
        trend_p_cells: list[tuple[int, str, float]] = []
        shift_p_cells: list[tuple[int, str, float]] = []

        for field_name in fields:
            column = self.values[field_name]
            series: list[float] = []
            for ch in chapter_ids:
                value = column.get(ch)
                if value is not None:
                    series.append(float(value))

            if len(series) >= 3 and len(series) == len(chapter_ids):
                cps = pelt_changepoints(series)
                if cps:
                    changepoints[field_name] = cps
            else:
                segmentation_unavailable.append(field_name)

            if len(series) >= 3:
                if len(series) != len(chapter_ids):
                    trend_incomplete.append(field_name)
                mk = mann_kendall(series)
                if mk is not None:
                    tau, s_val, p_val = mk
                    trends[field_name] = {
                        "tau": round(tau, 4),
                        "S": round(s_val, 1),
                        "p": round(p_val, 4),
                    }
                    trend_p_cells.append((0, field_name, p_val))

            if len(series) >= 2:
                sn = sn_estimator(series)
                qn = qn_estimator(series)
                sigma_mad = float(self.baseline.get(field_name, {}).get("sigma", 0.0))
                robust_scales[field_name] = {
                    "sn": round(sn, 6),
                    "qn": round(qn, 6),
                    "sigma_mad": round(sigma_mad, 6),
                }

            if len(series) >= 5:
                alpha = hill_estimator(series)
                if alpha is not None:
                    tail_index[field_name] = round(alpha, 4)

            first = [float(value) for ch in chapter_ids[:midpoint]
                     if (value := column.get(ch)) is not None]
            second = [float(value) for ch in chapter_ids[midpoint:]
                      if (value := column.get(ch)) is not None]
            if len(first) >= 2 and len(second) >= 2:
                if len(first) + len(second) < len(chapter_ids):
                    distribution_incomplete.append(field_name)
                w1 = wasserstein_1d(first, second)
                ks_d, ks_p = ks_2sample(first, second)
                distribution_shift[field_name] = {
                    "wasserstein": round(w1, 6),
                    "ks_d": round(ks_d, 4),
                    "ks_p": round(ks_p, 4),
                }
                shift_p_cells.append((0, field_name, ks_p))
            else:
                distribution_unavailable.append(field_name)

        # Nominal BH trend shortlist; input probabilities are not calibrated
        # for dependent literary chapters, so this is not proven FDR control.
        trending = [
            feat for _ch, feat in benjamini_hochberg(trend_p_cells, q=self.thresholds.fdr_q)
        ]
        # Summary: features with changepoints
        segmented = list(changepoints.keys())
        # Nominal BH early/late shortlist, with the same calibration limits.
        shifted = [
            feat for _ch, feat in benjamini_hochberg(shift_p_cells, q=self.thresholds.fdr_q)
        ]

        return {
            "changepoints": changepoints,
            "trends": trends,
            "robust_scales": robust_scales,
            "tail_index": tail_index,
            "distribution_shift": distribution_shift,
            "trending_features": sorted(trending),
            "segmented_features": sorted(segmented),
            "shifted_features": sorted(shifted),
            "segmentation_unavailable": sorted(segmentation_unavailable),
            "distribution_unavailable": sorted(distribution_unavailable),
            "distribution_incomplete": sorted(distribution_incomplete),
            "trend_incomplete": sorted(trend_incomplete),
        }

    def _usable_features(self) -> list[str]:
        return [
            field
            for field, _label, _unit in FEATURES
            if int(self.baseline.get(field, {}).get("n", 0)) >= max(2, self.thresholds.min_chapters)
            and len({value for value in self.values.get(field, {}).values() if value is not None}) >= 2
        ]

    def _derive_dimensions(self) -> list[dict[str, Any]]:
        """
        PCA of standardized midranks on one complete observation set.

        Covariance, explained variance and chapter scores all use this same
        rank space. No unavailable measurement is imputed. Three complete
        chapters and three varying features are required, but do not establish
        statistical reliability. Jacobi rotations and signs are deterministic.
        """
        self.dimension_axis_scales = []
        self.mahalanobis_distances = {}
        fields = self._usable_features()
        chapter_ids = sorted({ch for column in self.values.values() for ch in column})
        common = [ch for ch in chapter_ids if fields and all(
            self.values[field_name].get(ch) is not None for field_name in fields)]
        diagnostics: dict[str, Any] = {
            "method": "standardized_midranks", "status": "insufficient_features",
            "mahalanobis_space": "standardized_midranks",
            "min_chapters": MIN_DIMENSION_CHAPTERS, "min_features": MIN_DIMENSION_FEATURES,
            "total_chapters": self.n_chapters, "candidate_features": list(fields),
            "complete_chapters": common, "scored_chapters": [], "features": [],
            "omitted_chapters": [
                {"chapter": ch, "missing_features": [name for name in fields
                                                       if self.values[name].get(ch) is None]}
                for ch in chapter_ids if fields and ch not in common
            ],
            "retained_variance": None, "score_threshold": self.thresholds.dim_score_threshold,
        }
        self.dimension_diagnostics = diagnostics
        if len(fields) < MIN_DIMENSION_FEATURES:
            return []
        if len(common) < MIN_DIMENSION_CHAPTERS:
            diagnostics["status"] = "insufficient_complete_chapters"
            return []
        columns: dict[str, list[float]] = {}
        for field_name in fields:
            ranks = _midranks([
                value for ch in common if (value := self.values[field_name][ch]) is not None
            ])
            centre = math.fsum(ranks) / len(ranks)
            squared = math.fsum((value - centre) ** 2 for value in ranks)
            if squared == 0.0:
                continue
            scale = math.sqrt(squared / (len(common) - 1))
            columns[field_name] = [(value - centre) / scale for value in ranks]
        fields = list(columns)
        diagnostics["features"] = fields
        if len(fields) < MIN_DIMENSION_FEATURES:
            diagnostics["status"] = "insufficient_varying_features"
            return []
        n_obs = len(common)
        p_dim = len(fields)
        matrix = [
            [math.fsum(a * b for a, b in zip(columns[x], columns[y], strict=True))
             / (n_obs - 1) for y in fields]
            for x in fields
        ]
        eigenvalues, eigenvectors = jacobi_eigh(matrix)
        max_eig = max(eigenvalues[0], 1e-12)
        min_eig = min(eigenvalues)
        lam = 0.0
        if n_obs <= p_dim:
            lam = min(0.5, max(0.1, (p_dim - n_obs + 1) / (p_dim + n_obs)))
        elif min_eig <= 1e-6 * max_eig:
            lam = 0.05
        if lam > 0.0:
            matrix = [
                [(1.0 - lam) * matrix[i][j] + (lam if i == j else 0.0) for j in range(p_dim)]
                for i in range(p_dim)
            ]
            eigenvalues, eigenvectors = jacobi_eigh(matrix)

        mahalanobis: dict[int, float] = {}
        for row, chapter_num in enumerate(common):
            # Covariance and observations must share the same coordinates.
            # Same-sample z* cells have a different scale and are not inputs.
            z_vec = [columns[f][row] for f in fields]
            d_m_sq = math.fsum(
                (math.fsum(eigenvectors[k][j] * z_vec[j] for j in range(p_dim)) ** 2)
                / max(eigenvalues[k], 1e-6)
                for k in range(p_dim)
            )
            mahalanobis[chapter_num] = round(math.sqrt(max(0.0, d_m_sq)), 4)
        self.mahalanobis_distances = mahalanobis

        leading_scale = math.sqrt(max(0.0, eigenvalues[0]))
        dims: list[dict[str, Any]] = []
        for dim_index in range(min(N_DIMENSIONS, p_dim)):
            loading_vector = eigenvectors[dim_index]
            # Deterministic sign: the largest absolute loading points upward.
            anchor = max(range(len(loading_vector)), key=lambda k: abs(loading_vector[k]))
            if loading_vector[anchor] < 0.0:
                loading_vector = [-v for v in loading_vector]
            loadings = {fields[k]: round(loading_vector[k], 3) for k in range(p_dim)}
            scores: dict[int, float] = {}
            flagged: list[int] = []
            raw_scores: list[float] = []
            for row, chapter_num in enumerate(common):
                score = math.fsum(
                    loading_vector[k] * columns[field_name][row]
                    for k, field_name in enumerate(fields)
                )
                raw_scores.append(score)
                scores[chapter_num] = round(score, 2)
                if abs(score) >= self.thresholds.dim_score_threshold:
                    flagged.append(chapter_num)
            mean = math.fsum(raw_scores) / len(raw_scores)
            scale = math.sqrt(math.fsum((score - mean) ** 2 for score in raw_scores) / (len(raw_scores) - 1))
            # Below the eigensolver's 1e-12 covariance tolerance, division by
            # an axis scale can amplify numerical noise rather than explain it.
            self.dimension_axis_scales.append(scale if scale > leading_scale * 1e-6 else None)
            dims.append(
                {
                    "index": dim_index + 1,
                    "variance": round(eigenvalues[dim_index] / p_dim, 4),
                    "loadings": loadings,
                    "scores": scores,
                    "flagged": flagged,
                }
            )
        diagnostics.update(
            status="available",
            scored_chapters=list(common),
            retained_variance=round(math.fsum(dim["variance"] for dim in dims), 4),
            shrinkage_lambda=round(lam, 4),
            mahalanobis_distances=mahalanobis,
        )
        return dims

    def _derive_redundancies(self) -> list[dict[str, Any]]:
        """Feature pairs that measure (almost) the same thing: |rho| >= 0.8."""
        fields = self._usable_features()
        pairs: list[dict[str, Any]] = []
        for i in range(len(fields)):
            for j in range(i + 1, len(fields)):
                common = [
                    ch
                    for ch in self.values[fields[i]]
                    if ch in self.values[fields[j]]
                    and self.values[fields[i]][ch] is not None
                    and self.values[fields[j]][ch] is not None
                ]
                if len(common) < 3:
                    continue
                xs = [v for ch in common if (v := self.values[fields[i]][ch]) is not None]
                ys = [v for ch in common if (v := self.values[fields[j]][ch]) is not None]
                rho = spearman_rho(xs, ys)
                if abs(rho) >= REDUNDANCY_RHO:
                    pairs.append({"a": fields[i], "b": fields[j], "rho": round(rho, 3)})
        pairs.sort(key=lambda p: abs(float(p["rho"])), reverse=True)
        return pairs[:10]

    def top_deviants(self, n: int = 3, *, metric: str = "mean_abs") -> list[tuple[int, float]]:
        """Chapters with the highest mean absolute significance-adjusted z (or Mahalanobis distance)."""
        if metric == "mahalanobis" and self.mahalanobis_distances:
            scored = sorted(self.mahalanobis_distances.items(), key=lambda kv: kv[1], reverse=True)
            return scored[:n]
        scored = []
        for chapter_num, cells in self.z_scores.items():
            if not cells:
                continue
            mean_abs = mean_or_zero([abs(z) for z in cells.values()])
            scored.append((chapter_num, mean_abs))
        scored.sort(key=lambda kv: kv[1], reverse=True)
        return scored[:n]

    def passport(self) -> dict[str, Any]:
        """Structured style passport (JSON-serialisable constraint data)."""
        features = []
        for field_name, _label, unit in FEATURES:
            base = self.baseline.get(field_name, {})
            sigma = float(base.get("sigma", 0.0))
            centre = float(base.get("median", 0.0))
            status = str(base.get("comparison_status", "insufficient_chapters"))
            measured = status != "insufficient_chapters"
            if status == "available":
                low = centre - REFERENCE_BAND_SIGMA * sigma
                if field_name in NON_NEGATIVE_FEATURES:
                    low = max(0.0, low)
                band: list[float] | None = [round(low, 4), round(centre + REFERENCE_BAND_SIGMA * sigma, 4)]
            else:
                band = None
            features.append(
                {
                    "feature": field_name,
                    "unit": unit,
                    "median": round(centre, 4) if measured else None,
                    "sigma": round(sigma, 4) if measured else None,
                    "band": band,
                    "comparison_status": status,
                    "chapters_measured": int(base.get("n", 0)),
                }
            )
        # Cliff's δ / Vargha-Delaney A bands for nominally selected cells.
        effect_magnitudes: dict[str, dict[str, str]] = {}
        for chapter_num, fields in self.fdr_flagged.items():
            row: dict[str, str] = {}
            for field_name in fields:
                d = self.cliffs_delta.get(chapter_num, {}).get(field_name, 0.0)
                row[field_name] = effect_label(d)
            if row:
                effect_magnitudes[str(chapter_num)] = row
        return {
            "meta": {
                "tool": "lixity",
                "schema_version": SCHEMA_VERSION_STYLE,
                "n_chapters": self.n_chapters,
                "chapter_registers": {str(k): v for k, v in sorted(self.chapter_registers.items())},
                "n_features": len(FEATURES),
                "z_mild": self.thresholds.z_mild,
                "z_strong": self.thresholds.z_strong,
                "fdr_q": self.thresholds.fdr_q,
                "fdr_method": self.thresholds.fdr_method,
                "dim_score_threshold": self.thresholds.dim_score_threshold,
                "dimension_space": "standardized_midranks",
                "dimension_min_chapters": MIN_DIMENSION_CHAPTERS,
                "dimension_min_features": MIN_DIMENSION_FEATURES,
                "dimension_chapters": sorted(self.dimensions[0]["scores"]) if self.dimensions else [],
                "min_chapters": self.thresholds.min_chapters,
                "flag_min_severity": self.thresholds.flag_min_severity,
                "expected_false_positives": round(self.expected_false_positives, 2),
                "interpretation": self.interpretation(),
            },
            "consistency": round(self.consistency, 4) if self.consistency is not None else None,
            "measured_cells": self.measured_cells,
            "baseline_diagnostics": self.baseline_diagnostics,
            STRUCTURAL_DIAGNOSTICS_KEY: self.structural_diagnostics,
            "features": features,
            "deviations": {
                str(chapter_num): {feat: round(z, 2) for feat, z in dev.items()}
                for chapter_num, dev in sorted(self.deviations.items())
            },
            "fdr_flagged": {
                str(chapter_num): fields for chapter_num, fields in sorted(self.fdr_flagged.items())
            },
            "cliffs_delta": {
                str(chapter_num): {feature: round(value, 4) for feature, value in cells.items()}
                for chapter_num, cells in sorted(self.cliffs_delta.items()) if cells
            },
            "effect_magnitudes": effect_magnitudes,
            "register_profiles": self.register_profiles,
            "register_targets": {str(ch): targets for ch, targets in sorted(self.register_targets.items())},
            "dimensions": self.dimensions,
            "dimension_diagnostics": self.dimension_diagnostics,
            "redundant_features": self.redundant_features,
        }

    def passport_text(
        self, labels: Mapping[str, str] | None = None, language_key: str = "en"
    ) -> str:
        """Human-readable descriptive style reference for author review."""
        labels = labels or {}
        pack = PASSPORT_TEXTS.get(language_key, PASSPORT_TEXTS["en"])

        def t(key: str, default: str = "") -> str:
            if labels and key in labels:
                return labels[key]
            return pack.get(key, analysis_labels_for(language_key).get(key, default or key))

        lines = [
            f"{t('style_passport')} – "
            f"{t('house_style')} "
            f"({self.n_chapters} {t('chapters' if self.n_chapters != 1 else 'chapter')})",
            "=" * 72,
        ]
        lines.append(t("review_start" if self.measured_cells else "review_unavailable"))
        notes = self.interpretation_texts(labels, language_key)
        lines.extend(notes[key] for key in (
            "selection_limits", "decision_band", "decision_deviation", "decision_fdr", "decision_layer"
        ))
        if "small_sample" in notes:
            lines.append(notes["small_sample"])
        if "rounding_sensitive" in notes:
            lines.append(notes["rounding_sensitive"])
        if "register_exemptions" in notes:
            lines.append(notes["register_exemptions"])
        for field_name, label_key, unit_default in FEATURES:
            unit_pack = FEATURE_UNITS.get(language_key) or FEATURE_UNITS["en"]
            unit = unit_pack.get(field_name, unit_default)
            base = self.baseline.get(field_name, {})
            if not base.get("n"):
                continue
            label = labels.get(label_key, field_name)
            if int(base["n"]) < self.thresholds.min_chapters:
                support = t("reference_unavailable").format(
                    measured=int(base["n"]), required=self.thresholds.min_chapters
                )
                lines.append(f"{label:<22} –   ({support})   [{unit}]")
                continue
            centre = float(base["median"])
            sigma = float(base["sigma"])
            if sigma > 0.0:
                lines.append(
                    f"{label:<22} {t('median')} {format_num(centre, language_key, 2):>9}   "
                    f"{t('band')} "
                    f"{format_num(centre - REFERENCE_BAND_SIGMA * sigma, language_key, 2):>8} – "
                    f"{format_num(centre + REFERENCE_BAND_SIGMA * sigma, language_key, 2):>7}   [{unit}]"
                )
            else:
                observations = [value for value in self.values.get(field_name, {}).values() if value is not None]
                constant = bool(observations) and all(value == centre for value in observations)
                lines.append(
                    f"{label:<22} {t('median')} {format_num(centre, language_key, 2):>9}   "
                    f"({t('constant' if constant else 'zero_mad')})   [{unit}]"
                )
        lines.append("=" * 72)
        consistency_text = (
            f"{format_num(self.consistency * 100, language_key, 1)} %"
            if self.consistency is not None else "–"
        )
        lines.append(
            f"{t('consistency')}: {consistency_text} "
            f"{t('cells_in_band')} (z*)"
        )
        if self.measured_cells:
            lines.append(
                f"{t('multiplicity')}: {format_num(self.expected_false_positives, language_key, 1)} "
                f"{t('expected_hits')} |z*| >= {format_num(self.thresholds.z_mild, language_key, 1)}; "
                f"{t('fdr_confirmed')} "
                f"({'BY' if self.thresholds.fdr_method.lower().startswith('by') else 'BH'} "
                f"q={format_num(self.thresholds.fdr_q, language_key, 2)}): "
                f"{sum(len(v) for v in self.fdr_flagged.values())} {t('cells')}"
            )
        if self.baseline_diagnostics:
            diag = self.baseline_diagnostics
            count = int(diag.get("measured_features", 0))
            flagged_features = set(diag.get("runs_flagged", ())) | set(diag.get("lag1_flagged", ()))
            detail = (f"{count} {t('order_features')} · {len(flagged_features)} {t('order_flags')}"
                      if count else t("order_unavailable"))
            lines.append(f"{t('order_indicators')}: {detail}")
        if self.structural_diagnostics:
            w2 = self.structural_diagnostics
            seg = w2.get(ContractKeys.SEGMENTED_FEATURES) or []
            trend = w2.get(ContractKeys.TRENDING_FEATURES) or []
            shift = w2.get(ContractKeys.SHIFTED_FEATURES) or []
            bits: list[str] = []
            if seg:
                bits.append(f"{len(seg)} {t(PASSPORT_LABEL_SEGMENTED)}")
            if trend:
                bits.append(f"{len(trend)} {t(PASSPORT_LABEL_TRENDING)}")
            if shift:
                bits.append(f"{len(shift)} {t(PASSPORT_LABEL_SHIFTED)}")
            if bits:
                lines.append(f"{t(PASSPORT_LABEL_STRUCTURAL)}: {' · '.join(bits)}")
        diagnostics = self.dimension_diagnostics
        if diagnostics:
            lines.append("-" * 72)
            lines.append(t("dim_coverage").format(
                scored=len(diagnostics["scored_chapters"]), total=diagnostics["total_chapters"],
                features=len(diagnostics["features"])))
            if diagnostics["status"] != "available":
                lines.append(t("dim_" + diagnostics["status"]).format(
                    chapters=diagnostics["min_chapters"], features=diagnostics["min_features"]))
            else:
                lines.append(t("dim_method"))
                lines.append(t("dim_regularization").format(
                    lam=format_num(diagnostics["shrinkage_lambda"], language_key, 4),
                    chapters=len(diagnostics["scored_chapters"]), features=len(diagnostics["features"])))
                lines.append(t("dim_retained").format(
                    variance=format_num(diagnostics["retained_variance"] * 100, language_key, 1)))
            lines.append(t("dim_cutoff").format(
                threshold=precise_num(diagnostics["score_threshold"], language_key)))
            if diagnostics["omitted_chapters"]:
                omitted = ", ".join(str(item["chapter"]) for item in diagnostics["omitted_chapters"])
                lines.append(f"{t('dim_omitted')}: {omitted}")
        if self.dimensions:
            lines.append("-" * 72)
            field_labels = {f: label_key for f, label_key, _u in FEATURES}
            for dim in self.dimensions:
                loadings = dim["loadings"]
                top_pos, top_neg = dimension_loading_poles(loadings)
                pos_text = ", ".join(
                    f"{labels.get(field_labels.get(f) or f, f)} {format_num(v, language_key, 3, signed=True)}"
                    for f, v in top_pos
                ) or t("dim_no_positive")
                neg_text = ", ".join(
                    f"{labels.get(field_labels.get(f) or f, f)} {format_num(v, language_key, 3, signed=True)}"
                    for f, v in top_neg
                ) or t("dim_no_negative")
                flagged = dim.get("flagged", [])
                lines.append(
                    f"{t('dimension')} {dim['index']} "
                    f"({format_num(dim['variance'] * 100, language_key, 0)} % {t('variance')}): "
                    f"{pos_text}  ⇅  {neg_text}"
                )
                if flagged:
                    lines.append(
                        f"    {t('flagged')}: {t('chapter')} {', '.join(map(str, flagged))}"
                    )
                if dim["variance"] == 0:
                    lines.append(f"    {t('dim_zero_variance')}")
            for chapter in sorted(self.dimensions[0]["scores"]):
                scores = ", ".join(
                    f"D{dim['index']} {format_num(dim['scores'][chapter] or 0.0, language_key, 2, signed=bool(dim['scores'][chapter]))}"
                    for dim in self.dimensions if chapter in dim["scores"])
                flagged = any(chapter in dim["flagged"] for dim in self.dimensions)
                lines.append(f"{t('chapter')} {chapter}: {scores} · "
                             f"{t('flagged') if flagged else t('dim_not_flagged')}")
        if self.redundant_features:
            field_labels = {f: label_key for f, label_key, _u in FEATURES}
            redundant = ", ".join(
                f"{labels.get(field_labels.get(p['a']) or p['a'], p['a'])}↔"
                f"{labels.get(field_labels.get(p['b']) or p['b'], p['b'])} "
                f"({format_num(p['rho'], language_key, 2, signed=True)})"
                for p in self.redundant_features[:4]
            )
            lines.append(f"{t('redundant')} (|\u03c1| >= 0.8): {redundant}")
        lines.append("=" * 72)
        field_labels = {f: label_key for f, label_key, _u in FEATURES}
        for chapter_num, mean_abs in self.top_deviants(5):
            dev = self.deviations.get(chapter_num, {})
            named = ", ".join(
                f"{labels.get(field_labels.get(k, k), k)} z* {format_num(z, language_key, 1, signed=True)}"
                for k, z in sorted(dev.items(), key=lambda kv: abs(kv[1]), reverse=True)[:4]
            )
            lines.append(
                f"{t('chapter')} {chapter_num:>2}: Ø|z*| {format_num(mean_abs, language_key, 2)} – {named}"
            )
        return "\n".join(lines)


def lexical_structural_diagnostics(
    text: str, config: CorpusConfig | None = None, *, window: int = 2, top_n: int = 10,
    _read_chapter_text: Callable[[str], str] | None = None,
    _chapters: Sequence[tuple[int, str, str]] | None = None,
) -> dict[str, Any]:
    """Token-level structural diagnostics: co-occurrence fitness and early/late keyness.

    Returns a JSON-safe fragment for ``structural_diagnostics``:

    - ``cooccurrence``: undirected content-word graph (sliding ``window``) with
      mean degree and approximate degree-tail diagnostics when estimable.
    - ``keyness``: Dunning $G^2$ of the first half of chapters vs the second
      half (content words only); ``early_over`` / ``late_over`` list the
      strongest over-represented words per half (deterministic order).

    Empty or too-short input yields ``{}``. Guards: co-occurrence needs at
    least 50 content tokens; keyness needs both halves with ≥ 20 tokens each.
    """
    config = config or CorpusConfig()
    resolved = resolve_language(config, sample_text=text)
    word_re = compile_word_pattern(resolved.word_regex)
    blacklist = resolved.function_words | resolved.stopwords
    chapters = split_chapters(text, config) if _chapters is None else _chapters
    if not chapters:
        return {}

    mid = len(chapters) // 2
    early: Counter[str] = Counter()
    late: Counter[str] = Counter()
    content_tokens: list[str] = []
    for index, (_num, _title, body) in enumerate(chapters):
        clean = (_read_chapter_text(body) if _read_chapter_text is not None else
                 prose_text(body, _front_matter=False))
        lowered = (word.lower() for word in word_re.findall(clean))
        chapter_content = [word for word in lowered if len(word) > 1 and word not in blacklist]
        content_tokens.extend(chapter_content)
        if mid:
            (early if index < mid else late).update(chapter_content)
    result: dict[str, Any] = {}

    if len(content_tokens) >= 50:
        degrees = cooccurrence_degrees(content_tokens, window=window)
        fitness = goh_barabasi_fitness(degrees)
        cooc: dict[str, Any] = {
            "window": window,
            "n_tokens": len(content_tokens),
            "n_types": len(set(content_tokens)),
            "mean_degree": round(sum(degrees) / len(degrees), 3) if degrees else 0.0,
        }
        if fitness is not None:
            cooc["fitness"] = fitness
        result[ContractKeys.COOCCURRENCE] = cooc

    if mid:
        total_a = sum(early.values())
        total_b = sum(late.values())
        if total_a >= 20 and total_b >= 20:
            scored: list[tuple[str, float]] = []
            for word in sorted(set(early) | set(late)):
                g2 = dunning_g2(early[word], late[word], total_a, total_b)
                if g2 != 0.0:
                    scored.append((word, round(g2, 3)))
            scored.sort(key=lambda kv: (-abs(kv[1]), kv[0]))
            early_over = [{"word": w, "g2": g2} for w, g2 in scored if g2 > 0][:top_n]
            late_pairs = sorted(
                ((w, g2) for w, g2 in scored if g2 < 0),
                key=lambda kv: (kv[1], kv[0]),
            )[:top_n]
            late_over = [{"word": w, "g2": g2} for w, g2 in late_pairs]
            result[ContractKeys.KEYNESS] = {
                "split": "first_half_vs_second_half",
                "n_early_chapters": mid,
                "n_late_chapters": len(chapters) - mid,
                "early_over": early_over,
                "late_over": late_over,
            }

    return result


@dataclass(frozen=True, slots=True)
class ParagraphLayerCell:
    """A paragraph measurement and any chapter-local comparison it supports."""

    value: float
    z: float | None = None
    notable: bool = False
    raw_z: float | None = None
    chapter_median: float | None = None
    reason: Literal["short_paragraph", "too_few_paragraphs", "zero_spread"] | None = None
    zero_majority_near: bool = False


ParagraphLayerData = dict[str, dict[int, ParagraphLayerCell]]


def _zero_majority_near(size: int, zero_count: int) -> bool:
    """One more zero at fixed n would occupy both median ranks."""
    return zero_count == size // 2


def prepare_paragraph_layer(paragraphs: Sequence[Any], layer: str) -> dict[int, ParagraphLayerCell]:
    """Retain measured values even when chapter-local deviations are unavailable."""
    field_name = LAYER_PARAGRAPH_ATTR.get(layer, LAYER_FEATURES.get(layer))
    if field_name is None:
        return {}
    min_words = 1 if field_name in ("asl", "dialogue_pct") else MIN_PARAGRAPH_LAYER_WORDS
    cells: dict[int, ParagraphLayerCell] = {}
    by_chapter: dict[int, list[tuple[int, float]]] = {}
    for index, paragraph in enumerate(paragraphs):
        words = getattr(paragraph, "words", 0)
        value = getattr(paragraph, field_name, None)
        if words <= 0 or not isinstance(value, int | float) or not math.isfinite(value):
            continue
        if words < min_words:
            cells[index] = ParagraphLayerCell(float(value), reason="short_paragraph")
            continue
        by_chapter.setdefault(paragraph.chapter_num, []).append((index, float(value)))
    for pairs in by_chapter.values():
        if len(pairs) < MIN_PARAGRAPH_LAYER_COUNT:
            cells.update(
                (index, ParagraphLayerCell(value, reason="too_few_paragraphs"))
                for index, value in pairs
            )
            continue
        obs = [v for _, v in pairs]
        centre = median(obs)
        spread = mad(obs, centre)
        fallback_sigma = 0.0
        if spread == 0.0 and any(v != centre for v in obs):
            fallback_sigma = sn_estimator(obs)
            if fallback_sigma <= 0.0:
                fallback_sigma = qn_estimator(obs)
        if spread <= 0.0 and (fallback_sigma <= 0.0 or not math.isfinite(fallback_sigma)):
            cells.update(
                (index, ParagraphLayerCell(value, chapter_median=centre, reason="zero_spread"))
                for index, value in pairs
            )
            continue
        # A strict majority of identical zeros makes MAD, Sn and Qn zero.
        # Preserve the measured comparison while drawing attention to its margin.
        near = layer == "filter" and _zero_majority_near(len(obs), obs.count(0.0))
        for index, value in pairs:
            raw_z = robust_z(value, centre, spread) if spread > 0.0 else (value - centre) / fallback_sigma
            z = round(raw_z, PARAGRAPH_LAYER_Z_DECIMALS)
            cells[index] = ParagraphLayerCell(
                value, z, abs(z) >= PARAGRAPH_LAYER_Z_CUTOFF, raw_z, centre, zero_majority_near=near,
            )
    return cells


def layer_stats(paragraphs: Sequence[Any], layer: str) -> dict[int, tuple[float, float]]:
    """Return each comparable paragraph's value and within-chapter robust z-score."""
    return {
        index: (cell.value, cell.raw_z)
        for index, cell in prepare_paragraph_layer(paragraphs, layer).items()
        if cell.raw_z is not None
    }


def paragraph_layer_cells(paragraphs: Sequence[Any], layer: str) -> dict[int, ParagraphLayerCell]:
    """Prepare comparable cells; absent cells represent unavailable comparisons."""
    return {
        index: cell for index, cell in prepare_paragraph_layer(paragraphs, layer).items()
        if cell.z is not None
    }


def prepare_paragraph_layers(
    paragraphs: Sequence[Any], *, available_layers: frozenset[str] | None = None,
) -> ParagraphLayerData:
    """Prepare paragraph measurements and comparisons at the analysis boundary."""
    return {
        layer: prepare_paragraph_layer(paragraphs, layer) for layer in LAYER_FEATURES
        if available_layers is None or layer in available_layers
    }


def paragraph_layer_projection(
    paragraphs: Sequence[Any], layer: str, *, only_notable: bool = False,
    measurements: Mapping[int, ParagraphLayerCell] | None = None,
) -> dict[str, Any]:
    """Project one layer without changing its all-paragraph chapter reference.

    Prepared measurements include values without a local comparison. A
    measured zero remains a value. Filtering selects output rows only after all
    scores are computed. Pass an empty mapping for an unsupported measurement.
    """
    if layer not in LAYER_FEATURES:
        raise ValueError(f"Unknown paragraph layer: {layer}")
    feature = LAYER_FEATURES[layer]
    unit = next((u for f, _l, u in FEATURES if f == feature), FEATURE_UNITS.get("en", {}).get(feature, "per 1,000 words"))
    cells = prepare_paragraph_layer(paragraphs, layer) if measurements is None else measurements
    rows: list[dict[str, Any]] = []
    for index, paragraph in enumerate(paragraphs):
        cell = cells.get(index)
        z = cell.z if cell is not None else None
        rows.append({
            "index": index, "chapter_num": paragraph.chapter_num,
            "chapter_title": paragraph.chapter_title,
            "start_line": paragraph.start_line, "end_line": paragraph.end_line,
            "words": paragraph.words, "sentences": paragraph.sentences,
            "value": cell.value if cell is not None else None, "z": z, "comparable": z is not None,
            "notable": cell.notable if cell is not None and z is not None else None,
        })
    comparable_count = sum(row["comparable"] for row in rows)
    notable_count = sum(row["notable"] is True for row in rows)
    selected = [row for row in rows if row["notable"] is True] if only_notable else rows
    return {
        "layer": layer, "feature": feature, "unit": unit,
        "comparison": {
            "reference_scope": "all_measurable_paragraphs_within_each_chapter",
            "method": "median_mad_robust_z", "minimum_paragraphs": MIN_PARAGRAPH_LAYER_COUNT,
            "requires_nonzero_mad": True, "z_decimals": PARAGRAPH_LAYER_Z_DECIMALS,
            "notable_abs_z": PARAGRAPH_LAYER_Z_CUTOFF,
        },
        "selection": {
            "only_notable": only_notable, "total_count": len(rows),
            "comparable_count": comparable_count, "notable_count": notable_count,
            "selected_count": len(selected),
        },
        "paragraphs": selected,
    }
