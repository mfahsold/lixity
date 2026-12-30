"""lixity.language – Pluggable multilingual architecture and automatic language detection.

Manages language profiles (de, en, fr, es, it, pt, nl, generic) and resolves
lexicons, tense markers, and register signals via function-word distribution vectors.
"""

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from unicodedata import normalize

from .language_data import FIRST_PERSON_PLURAL, LANGUAGE_PATTERNS, LEXICON, PROFILE_DATA, STYLE_DATA
from .models import CUE_REGEX_FIELDS, CorpusConfig
from .quotation import quotation_capture_group as quotation_capture_group
from .status import LANGUAGE_CHOICES as LANGUAGE_CHOICES
from .status import LANGUAGE_CODES as LANGUAGE_CODES
from .workspace_labels import analysis_labels_for, workspace_labels_for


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
    custom_cues: frozenset[str] = frozenset()

    def has_rule(self, field: str, config: CorpusConfig | None = None) -> bool:
        """An explicitly disabled rule measures zero even if the profile has no default."""
        return (bool(getattr(self, field)) or field in self.custom_cues
                or (config is not None and getattr(config, field) is not None))

    def has_tense_rules(self, config: CorpusConfig) -> bool:
        return self.has_rule("praesens_regex", config) and self.has_rule("praeteritum_regex", config)


# The effective profile after config overrides is structurally the same object.
ResolvedLanguage = LanguageProfile


def unavailable_style_features(
    language: ResolvedLanguage, config: CorpusConfig | None = None,
) -> frozenset[str]:
    """Features without a language rule. An explicitly empty rule measures zero."""
    return frozenset(name for name, supported in (
        ("function_word_pct", bool(language.function_words)),
        ("dialog_pct", language.has_rule("dialogue_regex", config)),
        ("filter_density", language.has_rule("filter_verbs_regex", config)),
        ("sensory_density", language.has_rule("sensory_regex", config)),
        ("modal_density", bool(language.lexicon.get("modals"))),
        ("nominalization_density", language.has_rule("nominal_regex", config)),
        ("passive_density", language.has_rule("passive_regex", config)),
        ("adjective_density", language.has_rule("adjective_regex", config)),
        ("first_person_start_rate", language.has_rule("first_person_starters", config)),
    ) if not supported)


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
                **analysis_labels_for(key),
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


def starter_presets(language: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return selectable singular and inclusive lists in display order."""
    singular = tuple(sorted(get_language_profile(language).first_person_starters, reverse=True))
    return singular, singular + FIRST_PERSON_PLURAL.get(language, ())


def starter_preset_index(
    presets: tuple[tuple[str, ...], tuple[str, ...]], words: Sequence[str] | None,
) -> int | None:
    """Match the analyzer's case-insensitive membership test, preserving custom lists."""
    if words is None:
        return 0
    current = {word.lower() for word in words}
    return next((i for i, preset in enumerate(presets) if current == set(preset)), None)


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
    overrides = {
        field: getattr(config, field)
        for field in ("word_regex", *CUE_REGEX_FIELDS, "first_person_starters")
        if getattr(config, field, None) is not None
    }
    resolved = replace(
        profile, **overrides, custom_cues=frozenset(overrides).intersection((*CUE_REGEX_FIELDS, "first_person_starters")),
    ) if overrides else profile
    configured_signals = getattr(config, "signal_keywords", None)
    if configured_signals is not None:
        resolved = replace(resolved, signal_keywords=configured_signals)
    return resolved
