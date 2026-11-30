"""lixity.language – Pluggable multilingual architecture and automatic language detection.

Manages language profiles (de, en, fr, es, it, pt, nl, generic) and resolves
lexicons, tense markers, and register signals via function-word distribution vectors.
"""

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from unicodedata import normalize

from .language_data import (
    GROUP_LABELS,
    GUIDANCE_LABELS,
    HELP_TEXTS,
    IDENTITY_LABELS,
    LABELS,
    LANGUAGE_PATTERNS,
    LAYER_LABELS,
    LEXICON,
    METRIC_LABELS,
    PROFILE_DATA,
    SCENE_LABELS,
    STYLE_DATA,
    UI_LABELS,
)
from .models import CorpusConfig
from .status import LANGUAGE_CHOICES as LANGUAGE_CHOICES
from .status import LANGUAGE_CODES as LANGUAGE_CODES
from .workspace_labels import workspace_labels_for


def _suffix_pattern(suffixes: Sequence[str]) -> str:
    """Builds a suffix regex for the style heuristics; empty list -> never matches."""
    if not suffixes:
        return ""
    return r"\b\w+(?:" + "|".join(re.escape(s) for s in suffixes) + r")\b"


@dataclass(frozen=True)
class LanguageProfile:
    """Curated patterns of one language profile (also the resolved, effective view).

    ``_build_profiles()`` creates the static registry; ``resolve_language()``
    derives the effective profile from it via :func:`dataclasses.replace`,
    overriding only the fields the config actually sets.
    """

    key: str
    name: str
    word_regex: str
    dialogue_regex: str
    praesens_regex: str
    praeteritum_regex: str
    filter_verbs_regex: str
    signal_keywords: Mapping[str, str]
    stopwords: frozenset[str]
    labels: Mapping[str, str]
    lexicon: Mapping[str, Sequence[str]]
    function_words: frozenset[str]
    first_person_starters: frozenset[str]
    passive_regex: str
    nominal_regex: str
    adjective_regex: str
    sensory_regex: str = ""


# The effective profile after config overrides is structurally the same object.
ResolvedLanguage = LanguageProfile

# Built-in single-word cue expressions use these boundaries, independently of
# the configurable word counts used as their denominators.
CUE_WORD_RE = re.compile(r"\w+")


FUNCTION_CATEGORIES = (
    "articles",
    "pronouns",
    "prepositions",
    "conjunctions",
    "particles",
    "auxiliaries",
    "modals",
)


def _function_words(key: str) -> frozenset[str]:
    lex = LEXICON.get(key, {})
    return frozenset(w.lower() for cat in FUNCTION_CATEGORIES for w in lex.get(cat, ()))


def _build_profiles() -> dict[str, LanguageProfile]:
    """Builds the registry from the data layer (including productive tense patterns)."""
    profiles: dict[str, LanguageProfile] = {}
    for key, data in PROFILE_DATA.items():
        past_parts = []
        if data["praeteritum_regex"]:
            past_parts.append(f"(?:{data['praeteritum_regex']})")
        past_parts.extend(
            f"(?:{extra})" for extra in LANGUAGE_PATTERNS.get(key, {}).get("praeteritum", [])
        )
        style = STYLE_DATA.get(key, STYLE_DATA["generic"])
        profiles[key] = LanguageProfile(
            key=key,
            name=data["name"],
            word_regex=data["word_regex"],
            dialogue_regex=data["dialogue_regex"],
            praesens_regex=data["praesens_regex"],
            praeteritum_regex="|".join(past_parts),
            filter_verbs_regex=data["filter_verbs_regex"],
            signal_keywords=data["signal_keywords"],
            stopwords=frozenset(data.get("stopwords", ())),
            labels={
                **GUIDANCE_LABELS.get(key, GUIDANCE_LABELS["en"]),
                **SCENE_LABELS.get(key, SCENE_LABELS["en"]),
                **IDENTITY_LABELS.get(key, IDENTITY_LABELS["en"]),
                **LABELS.get(key, LABELS["generic"]),
                **METRIC_LABELS.get(key, METRIC_LABELS["en"]),
                **HELP_TEXTS.get(key, HELP_TEXTS["en"]),
                **GROUP_LABELS.get(key, GROUP_LABELS["en"]),
                **LAYER_LABELS.get(key, LAYER_LABELS["en"]),
                **UI_LABELS.get(key, UI_LABELS["en"]),
                **workspace_labels_for(key),
            },
            lexicon=LEXICON.get(key, {}),
            function_words=_function_words(key),
            first_person_starters=frozenset(style.get("first_person_starters", ())),
            passive_regex=style.get("passive_regex", ""),
            nominal_regex=_suffix_pattern(style.get("nominal_suffixes", ())),
            adjective_regex=_suffix_pattern(style.get("adjective_suffixes", ())),
            sensory_regex=style.get("sensory_regex", ""),
        )
    return profiles


LANGUAGE_PROFILES: dict[str, LanguageProfile] = _build_profiles()
if tuple(LANGUAGE_PROFILES) != LANGUAGE_CODES:
    raise RuntimeError(
        f"LANGUAGE_PROFILES keys {tuple(LANGUAGE_PROFILES)!r} drifted from status.LANGUAGE_CODES {LANGUAGE_CODES!r}"
    )


@lru_cache(maxsize=128)
def compile_pattern(pattern: str) -> "re.Pattern[str]":
    """Compile a case-insensitive cue; empty cues never match (neutral fallback)."""
    try:
        return re.compile(pattern or r"(?!x)x", re.IGNORECASE)
    except re.error as exc:
        raise ValueError(f"Cue pattern must be a valid regular expression: {exc}") from exc


@lru_cache(maxsize=128)
def compile_word_pattern(pattern: str) -> "re.Pattern[str]":
    """Compile string-valued tokens, retaining the pattern's explicit flags."""
    try:
        compiled = re.compile(pattern)
    except re.error as exc:
        raise ValueError(f"word_regex must be a valid regular expression: {exc}") from exc
    if compiled.groups > 1:
        raise ValueError(
            "word_regex supports at most one capturing group; "
            "use noncapturing (?:...) groups for other alternatives or structure"
        )
    return compiled


def quotation_capture_group(pattern: "re.Pattern[str]") -> int:
    """Use the first capture for quoted text, or the entire match without captures."""
    return 1 if pattern.groups else 0


def quotation_texts(pattern: "re.Pattern[str]", text: str) -> Iterator[str]:
    """Yield one quote text per match, preserving unmatched optional captures."""
    group = quotation_capture_group(pattern)
    return (match.group(group) or "" for match in pattern.finditer(text))


def count_nominal_matches(
    text: str, pattern: "re.Pattern[str]", excluded_words: frozenset[str]
) -> int:
    """Count nominal cues without classifying known function words as nominals.

    Default suffix heuristics exclude whole matches from the curated function
    words. Explicit custom regexes pass an empty set to preserve their match
    counts, including capturing groups, phrases and zero-width matches.
    """
    if not excluded_words:
        return sum(1 for _ in pattern.finditer(text))
    if pattern.groups == 0:
        return sum(word.lower() not in excluded_words for word in pattern.findall(text))
    return sum(match.group(0).lower() not in excluded_words for match in pattern.finditer(text))


def get_language_profile(key: str) -> LanguageProfile:
    """Returns the language profile; unknown keys fall back to ``generic``."""
    return LANGUAGE_PROFILES.get((key or "").strip().lower(), LANGUAGE_PROFILES["generic"])


_WORD_CHAR_RE = re.compile(r"[^\W\d_]+")


def detect_language(text: str, min_hits: int = 3) -> str:
    """Detects the language via stop word frequency (dependency-free, offline).

    Returns: language key or ``generic`` if the signal is too weak or
    ambiguous (short texts, proper names, numbers).
    """
    words = _WORD_CHAR_RE.findall(normalize("NFC", text).lower())
    if not words:
        return "generic"

    scores: dict[str, int] = {}
    for key, profile in LANGUAGE_PROFILES.items():
        signal = profile.stopwords | profile.function_words
        if not signal:
            continue
        scores[key] = sum(1 for w in words if w in signal)
    if not scores:
        return "generic"

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_key, best_score = ranked[0]
    if best_score < min_hits:
        return "generic"
    if len(ranked) > 1 and ranked[1][1] == best_score:
        return "generic"  # Tie: no reliable signal
    return best_key


def resolve_language(
    config: CorpusConfig, sample_text: str | None = None
) -> ResolvedLanguage:
    """Combines config overrides (None = profile default) into the effective profile.

    ``language="auto"`` uses stop word detection; without ``sample_text``
    the resolution falls back to the generic profile.
    """
    key = str(getattr(config, "language", "en") or "en").strip().lower()
    if key == "auto":
        key = detect_language(sample_text) if sample_text else "generic"
    profile = get_language_profile(key)

    # Overrides: only fields the config actually sets replace profile defaults.
    resolved = profile
    for field_name in (
        "word_regex",
        "dialogue_regex",
        "praesens_regex",
        "praeteritum_regex",
        "filter_verbs_regex",
        "passive_regex",
        "nominal_regex",
        "adjective_regex",
        "sensory_regex",
        "first_person_starters",
    ):
        value = getattr(config, field_name, None)
        if value is not None:
            resolved = replace(resolved, **{field_name: value})
    configured_signals = getattr(config, "signal_keywords", None)
    if configured_signals is not None:
        resolved = replace(resolved, signal_keywords=configured_signals)
    return resolved
