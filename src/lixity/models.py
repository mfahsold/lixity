"""lixity.models – Pydantic data schemas for corpus linguistics and stylometry.

Defines strict, validated models for corpus configuration, sentence distributions,
chapter metrics, tense profiles, and synchronization reports.
"""

from itertools import pairwise
from typing import Any, Literal
from unicodedata import normalize

from pydantic import BaseModel, Field, PrivateAttr, field_validator, model_validator

from .sentences import LONG_SENTENCE_MAX, MEDIUM_SENTENCE_MAX, SHORT_SENTENCE_MAX
from .status import LANGUAGE_CODES, SCHEMA_VERSION_ANALYZE

# Version of the machine-readable JSON contracts (analyze/profile).
# v2: tense values are language-neutral (present/past/mixed/neutral).
SCHEMA_VERSION = SCHEMA_VERSION_ANALYZE

DEFAULT_MIN_PARAGRAPH_LENGTH_FOR_ONELINER = 25
DEFAULT_SHORT_SENTENCE_MAX = SHORT_SENTENCE_MAX
DEFAULT_MEDIUM_SENTENCE_MAX = MEDIUM_SENTENCE_MAX
DEFAULT_LONG_SENTENCE_MAX = LONG_SENTENCE_MAX
DEFAULT_SHORT_TURN_MAX_WORDS = 12
DEFAULT_LONG_TURN_MIN_WORDS = 80
DEFAULT_DIALOGUE_PARAGRAPH_SHARE = 0.5
DEFAULT_HOOK_SHORT_SENTENCE = 8
DEFAULT_MONOTONY_MIN_RUN = 3
DEFAULT_STICKY_GLUE_PCT = 45.0
DEFAULT_STICKY_MIN_WORDS = 8

CUE_REGEX_FIELDS = (
    "dialogue_regex", "filter_verbs_regex", "praesens_regex", "praeteritum_regex",
    "passive_regex", "nominal_regex", "adjective_regex", "sensory_regex",
)

# The author-facing groups use the same field bounds and values as analysis.
CORPUS_LIMIT_ORDERS = {
    "rhythm": ("short_sentence_max", "medium_sentence_max", "long_sentence_max"),
    "dialogue": ("short_turn_max_words", "long_turn_min_words"),
}
CORPUS_DETAIL_GROUPS = {
    "rhythm": (*CORPUS_LIMIT_ORDERS["rhythm"], "monotony_min_run", "hook_short_sentence"),
    "dialogue": (*CORPUS_LIMIT_ORDERS["dialogue"], "dialogue_paragraph_share"),
    "word_patterns": ("sticky_min_words", "sticky_glue_pct"),
}
CORPUS_DETAIL_KEYS = tuple(key for keys in CORPUS_DETAIL_GROUPS.values() for key in keys)


class CorpusConfig(BaseModel):
    """
    Configuration schema for quantitative corpus analysis.

    Language-dependent patterns (tense, dialogue, word tokens, filter verbs,
    signal words) are defined as **optional overrides**: ``None`` means
    "use the default of the selected language profile" (``lixity.language``).
    This makes the engine work for any language and any writing style without
    code changes – new languages are registered as ``LanguageProfile``.
    """

    chapter_regex: str = Field(
        default=r"(?m)^##\s+", description="Regular expression to identify chapter boundaries."
    )
    appendix_marker: str = Field(
        default="## Anmerkungen und Literaturverzeichnis",
        description="Divider marker where narrative prose transitions to scholarly appendix/notes.",
    )
    language: str = Field(
        default="en",
        description=(
            "Registered language profile key; English ('en') is the default. "
            "Automatic detection requires explicit 'auto' and uses stop-word cues; "
            "weak or ambiguous evidence falls back to 'generic'. Profile accuracy differs by language."
        ),
    )
    min_paragraph_length_for_oneliner: int = Field(
        default=DEFAULT_MIN_PARAGRAPH_LENGTH_FOR_ONELINER,
        description="Word threshold below which a paragraph is classified as a potential one-liner.",
    )
    short_sentence_max: int = Field(
        default=DEFAULT_SHORT_SENTENCE_MAX, ge=1,
        description="Word threshold up to which a sentence is classified as short/staccato.",
    )
    medium_sentence_max: int = Field(
        default=DEFAULT_MEDIUM_SENTENCE_MAX, ge=1,
        description="Word threshold up to which a sentence is classified as medium length.",
    )
    long_sentence_max: int = Field(
        default=DEFAULT_LONG_SENTENCE_MAX, ge=1,
        description="Word threshold up to which a sentence is classified as long (above this is complex/kaskade).",
    )
    short_turn_max_words: int = Field(
        default=DEFAULT_SHORT_TURN_MAX_WORDS, ge=1,
        description="Maximum word count for a recognized quotation block to count as short.",
    )
    long_turn_min_words: int = Field(
        default=DEFAULT_LONG_TURN_MIN_WORDS, ge=1,
        description="Minimum word count for a recognized quotation block to count as long.",
    )
    dialogue_paragraph_share: float = Field(
        default=DEFAULT_DIALOGUE_PARAGRAPH_SHARE, gt=0, le=1,
        description="Minimum share of quoted words for a paragraph to count as a dialogue paragraph.",
    )
    hook_short_sentence: int = Field(
        default=DEFAULT_HOOK_SHORT_SENTENCE, ge=1,
        description="Word threshold up to which a chapter closing sentence counts as punchy hook.",
    )
    monotony_min_run: int = Field(
        default=DEFAULT_MONOTONY_MIN_RUN, ge=2,
        description="Minimum consecutive sentences starting with the same word to count as a rhythm monotony run.",
    )
    sticky_glue_pct: float = Field(
        default=DEFAULT_STICKY_GLUE_PCT, gt=0, le=100,
        description="Function-word percentage threshold at or above which a sentence counts as sticky.",
    )
    sticky_min_words: int = Field(
        default=DEFAULT_STICKY_MIN_WORDS, ge=1,
        description="Minimum word count for a sentence to be evaluated for stickiness.",
    )
    genre_corridor: str | None = Field(
        default=None,
        description=(
            "Optional non-prescriptive genre orientation key "
            "(crime_thriller, literary, romance, speculative) for descriptive comparison only."
        ),
    )
    frequent_word_exclusions: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Literal words to omit only from the frequent word ranking, grouped by analysis language.",
    )

    @field_validator("frequent_word_exclusions")
    @classmethod
    def validate_word_exclusions(cls, value: dict[str, list[str]]) -> dict[str, list[str]]:
        result = {}
        for language, words in value.items():
            if language not in LANGUAGE_CODES:
                raise ValueError(f"Unsupported language in frequent_word_exclusions: {language}")
            if any(not word.isprintable() or len(word.split()) != 1 for word in words):
                raise ValueError(f"Expected individual words in frequent_word_exclusions.{language}")
            spellings: dict[str, str] = {}
            for word in words:
                spelling = normalize("NFC", word.strip())
                spellings.setdefault(spelling.lower(), spelling)
            result[language] = list(spellings.values())
        return result

    def measurement_settings(self) -> dict[str, Any]:
        """Word list preferences do not change retained evidence or scene judgments."""
        return self.model_dump(mode="json", exclude={"frequent_word_exclusions"})

    motif_regexes: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Project- or novel-specific motifs as label→regex mapping (e.g., thematic clusters). "
            "Counted per chapter (ChapterMetrics.motif_counts)."
        ),
    )
    register_profiles: dict[str, dict[str, Any]] = Field(
        default_factory=dict,
        description=(
            "Named register profiles (e.g. 'kanzlei_historisch', 'kinderstimme') mapping "
            "metric name to a target range or exact value. Targets are descriptive; "
            "assigned chapters retain book-baseline membership and book-relative z-scores, "
            "while whole-chapter deviation and FDR flags are suppressed."
        ),
    )
    chapter_registers: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Mapping of chapter title (or number as string) to a register profile name. "
            "Assignments declare intentional registers and suppress whole-chapter deviation "
            "and FDR flags. Book-baseline membership and book-relative z-scores are retained; "
            "target comparisons are descriptive."
        ),
    )

    @model_validator(mode="after")
    def validate_registers(self) -> "CorpusConfig":
        """Reject invalid author targets and unknown register assignments."""
        from .registers import validate_register_settings

        profiles, assignments = validate_register_settings(self.register_profiles, self.chapter_registers)
        self.register_profiles = dict(profiles)
        self.chapter_registers = assignments
        return self

    @model_validator(mode="after")
    def validate_thresholds(self) -> "CorpusConfig":
        """Validate structural thresholds and sentence bins."""
        if self.min_paragraph_length_for_oneliner < 1:
            raise ValueError("min_paragraph_length_for_oneliner must be at least 1")
        for keys in CORPUS_LIMIT_ORDERS.values():
            if any(first >= second for first, second in pairwise(getattr(self, key) for key in keys)):
                raise ValueError("Analysis limits must satisfy 0 < " + " < ".join(keys))
        if self.genre_corridor is not None:
            from .corridors import resolve_genre_corridor

            self.genre_corridor = resolve_genre_corridor(self.genre_corridor).key
        return self

    # Optional language overrides (None = language profile default)
    signal_keywords: dict[str, str] | None = Field(
        default=None,
        description="Thematic signal keywords as label→regex mapping (None = language profile default).",
    )
    filter_verbs_regex: str | None = Field(
        default=None,
        description="Regex for perception/filter word cues (lexical matches, not grammatical roles; None = language profile default).",
    )
    praesens_regex: str | None = Field(
        default=None,
        description="Regex for present-tense markers. Setting either tense regex switches both to independent matching.",
    )
    praeteritum_regex: str | None = Field(
        default=None,
        description="Regex for past-tense markers. Setting either tense regex switches both to independent matching.",
    )
    tense_model: str | None = Field(
        default=None, pattern=r"^(?:(?:de|en|fr|es|it|pt|nl)_[a-z0-9_]+|stanza:(?:it_markit|fr_gsd))$", max_length=100,
        description="Explicit installed local syntax model for grammatical verb groups; no download or fallback.",
    )
    tense_scope: Literal["all", "narration"] = Field(
        default="all",
        description="Grammatical tense scope: all predicates or those outside recognized quotations. Not speaker attribution.",
    )

    @model_validator(mode="after")
    def validate_tense_model(self) -> "CorpusConfig":
        """Keep grammatical measurement and user regex contracts distinct."""
        if self.tense_model is not None and (self.praesens_regex is not None or self.praeteritum_regex is not None):
            raise ValueError("tense_model cannot be combined with tense regex overrides")
        if self.tense_scope != "all" and self.tense_model is None:
            raise ValueError("tense_scope=narration requires an explicit tense_model")
        return self
    dialogue_regex: str | None = Field(
        default=None,
        description="Regex for quoted/direct speech detection (None = language profile default).",
    )
    preserve_line_breaks: bool = Field(default=False, description="Preserve soft paragraph breaks in reader and book layout.")
    word_regex: str | None = Field(
        default=None,
        description="Regex for word tokenization (None = language profile default).",
    )

    @field_validator("word_regex")
    @classmethod
    def validate_word_regex(cls, value: str | None) -> str | None:
        """Keep configured tokens string-valued before any analysis runs."""
        # language imports this schema; defer the shared compiler until validation.
        from .language import compile_word_pattern

        if value is not None:
            compile_word_pattern(value)
        return value

    first_person_starters: list[str] | None = Field(
        default=None,
        description="First-person singular pronouns for sentence-starter analysis (None = language profile default).",
    )
    passive_regex: str | None = Field(
        default=None,
        description="Regex for passive-voice markers (None = language profile default).",
    )
    nominal_regex: str | None = Field(
        default=None,
        description="Regex for nominalisation suffixes (None = language profile default).",
    )
    adjective_regex: str | None = Field(
        default=None,
        description="Regex for adjective suffixes (None = language profile default).",
    )
    sensory_regex: str | None = Field(
        default=None,
        description="Regex for sensory perception cues (Show vs. Tell; None = language profile default).",
    )

    @field_validator(*CUE_REGEX_FIELDS)
    @classmethod
    def validate_cue_regex(cls, value: str | None) -> str | None:
        """Reject malformed cues without changing their captures or matching flags."""
        from .language import compile_pattern

        if value is not None:
            compile_pattern(value)
        return value

    @field_validator("signal_keywords", "motif_regexes")
    @classmethod
    def validate_named_cue_regexes(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        """Identify the named cue when a configured pattern table is malformed."""
        from .language import compile_pattern

        patterns = value or {}
        try:
            for name in patterns:
                compile_pattern(patterns[name])
        except ValueError as exc:
            raise ValueError(f"Invalid pattern for {name!r}: {exc}") from exc
        return value


class SentenceDistribution(BaseModel):
    """
    Statistical distribution of the sentence-length architecture.
    Serves the analysis of rhythmic staccato vs. cascading periods.
    """

    # Report labels use the analyzer's effective ranges without adding JSON fields.
    _word_bounds: tuple[int, int, int] | None = PrivateAttr(default=None)

    short_count: int = Field(description="Count of short sentences (<= 6 words, staccato/commands).")
    short_pct: float = Field(description="Percentage of short sentences.")
    medium_count: int = Field(description="Count of medium sentences (7–15 words, standard prose).")
    medium_pct: float = Field(description="Percentage of medium sentences.")
    long_count: int = Field(description="Count of long sentences (16–25 words, extended period).")
    long_pct: float = Field(description="Percentage of long sentences.")
    complex_count: int = Field(description="Count of complex hypotactic sentences (> 25 words).")
    complex_pct: float = Field(description="Percentage of complex hypotactic sentences.")


class ChapterMetrics(BaseModel):
    """
    Linguistic and narratological profile of a single chapter.
    """

    num: int = Field(description="Chapter number (1-based).")
    title: str = Field(description="Cleaned chapter title.")
    words: int = Field(description="Net word count of the chapter excluding Markdown comments.")
    sentences: int = Field(description="Count of sense units / sentences in the chapter.")
    asl: float = Field(description="Average sentence length (ASL) in words.")
    dialog_pct: float = Field(description="Share of counted words in recognized quotations or marked speech.")
    ttr: float = Field(description="Type-Token Ratio of the chapter (lexical density).")
    motif_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Chapter count of configured motifs (CorpusConfig.motif_regexes).",
    )
    filter_verbs: int = Field(default=0, description="Frequency of perception filter verbs.")
    dominance: str = Field(
        default="mixed",
        description="Tense tendency (canonical: present/past/mixed/neutral).",
    )
    signal_matches: dict[str, int] = Field(
        default_factory=dict,
        description="Generic match counts of all signal words (output-only; not shown by the bundled UI).",
    )
    # --- Self-calibrating style features (house-style fingerprint) ---
    staccato_pct: float = Field(
        default=0.0, description="Percentage of very short sentences (≤ 6 words)."
    )
    kaskade_pct: float = Field(
        default=0.0, description="Percentage of sentences longer than 25 words; length does not measure syntactic complexity."
    )
    sentence_cv: float = Field(
        default=0.0, description="Coefficient of variation of sentence lengths (std / mean)."
    )
    start_entropy: float = Field(
        default=0.0, description="Shannon entropy of sentence starters (monotony indicator)."
    )
    first_person_start_rate: float = Field(
        default=0.0, description="Share of sentences opening with first-person singular pronouns."
    )
    passive_density: float = Field(default=0.0, description="Passive-voice markers per 1,000 words.")
    nominalization_density: float = Field(
        default=0.0, description="Nominal suffix/pattern matches per 1,000 counted tokens; not grammatical classifications."
    )
    adjective_density: float = Field(
        default=0.0, description="Adjective suffix matches per 1,000 words."
    )
    modal_density: float = Field(default=0.0, description="Modal verbs per 1,000 words.")
    filter_density: float = Field(default=0.0, description="Perception filter verbs per 1,000 words.")
    sensory_density: float = Field(default=0.0, description="Sensory perception cues per 1,000 words.")
    sensory_count: int = Field(default=0, description="Count of sensory perception cues.")
    verb_mattr: float | None = Field(default=None, description="MATTR over verbal tokens (Action).")
    desc_mattr: float | None = Field(default=None, description="MATTR over descriptive tokens (Nouns/Adjectives).")
    long_word_pct: float = Field(
        default=0.0, description="Percentage of long words (> 6 letters)."
    )
    guiraud_r: float = Field(default=0.0, description="Guiraud index R = V / sqrt(N).")
    hd_d: float | None = Field(
        default=None, description="Expected TTR of a 42-token draw without replacement; null below 100 tokens."
    )
    jsd: float = Field(
        default=0.0, description="Jensen-Shannon divergence of word distribution against remaining corpus."
    )
    jsd_top_words: list[str] = Field(
        default_factory=list,
        description="Strongest driver content words of chapter divergence.",
    )
    function_word_pct: float = Field(
        default=0.0, description="Share of function words among chapter tokens."
    )
    style_se: dict[str, float] = Field(
        default_factory=dict,
        description=(
            "Measurement uncertainty (standard error) per style feature. Documented "
            "approximations: Poisson for count densities, binomial for shares, "
            "ASL/CV/entropy plug-ins. A missing key means no uncertainty estimate; "
            "HD-D has no population SE estimate."
        ),
    )


class CorpusMetrics(BaseModel):
    """
    Holistic quantitative and stylometric metrics of the manuscript.
    """

    # Exact input totals from the live analyzer, outside the JSON contract.
    _starter_hits: tuple[int, int] | None = PrivateAttr(default=None)
    _readability_syllables: int | None = PrivateAttr(default=None)
    _readability_long_words: int | None = PrivateAttr(default=None)
    _unavailable_style_features: frozenset[str] | None = PrivateAttr(default=None)

    raw_words: int = Field(description="Total word count including appendix and directories.")
    clean_words: int = Field(description="Cleaned word count of pure narrative prose.")
    raw_chars: int = Field(description="Total character count including whitespace and appendix.")
    clean_chars: int = Field(description="Cleaned character count of pure narrative prose.")
    tokens: int = Field(description="Total analyzed word tokens (N).")
    vocab_types: int = Field(description="Distinct vocabulary types (V).")
    ttr: float = Field(description="Type-Token Ratio (V / N, lexical diversity).")
    guiraud_r: float = Field(description="Guiraud index R = V / sqrt(N), text-length stabilized.")
    yules_k: float = Field(description="Yule's characteristic K (stability of authorial vocabulary).")
    total_sentences: int = Field(description="Total sentence count of pure narrative prose.")
    asl: float = Field(description="Average sentence length (ASL).")
    median_sl: int = Field(description="Legacy upper median sentence length in words.")
    median_sl_exact: float | None = Field(
        default=None,
        description="Conventional median sentence length; absent in older metric payloads.",
    )
    std_sl: float = Field(description="Standard deviation of sentence length.")
    sentence_dist: SentenceDistribution = Field(description="Sentence-length architectural profile.")
    asw: float = Field(description="Average syllables per word.")
    flesch_de: float = Field(description="Flesch Reading Ease (language-calibrated formula).")
    flesch_variant: str = Field(
        default="",
        description="Name of the applied readability formula (e.g., Amstad, Kandel-Moles).",
    )
    lix: float = Field(description="Läsbarhetsindex (LIX = ASL + % long words > 6 letters).")
    dialog_words: int = Field(description="Counted words in recognized quotations or marked speech.")
    dialog_ratio: float = Field(description="Share of counted prose words in recognized quotations or marked speech.")
    total_paragraphs: int = Field(description="Total count of narrative prose paragraphs.")
    avg_paragraph_len: float = Field(description="Average paragraph length in words.")
    single_line_paragraphs: int = Field(
        description="Count of short or isolated paragraphs (output-only; not shown by the bundled UI)."
    )
    punctuation: dict[str, int] = Field(description="Absolute frequencies of all punctuation marks.")
    signal_counts: dict[str, int] = Field(description="Match counts of signal keywords.")
    filter_count: int = Field(description="Total count of perception filter verbs.")
    chapters: list[ChapterMetrics] = Field(description="Detailed metrics of all individual chapters.")
    # --- Self-calibrating style features (house-style fingerprint, corpus level) ---
    staccato_pct: float = Field(default=0.0, description="Percentage of short sentences (≤ 6 words).")
    kaskade_pct: float = Field(default=0.0, description="Percentage of sentences longer than 25 words; length does not measure syntactic complexity.")
    sentence_cv: float = Field(default=0.0, description="Coefficient of variation of sentence lengths.")
    start_entropy: float = Field(default=0.0, description="Shannon entropy of sentence starters.")
    first_person_start_rate: float = Field(default=0.0, description="Share of first-person sentence openings.")
    function_word_pct: float | None = Field(
        default=None, ge=0.0, le=100.0,
        description="Share of function-word tokens in the full analyzed prose; absent in older metric payloads.",
    )
    passive_density: float = Field(default=0.0, description="Passive-voice markers per 1,000 words.")
    nominalization_density: float = Field(
        default=0.0, description="Nominal suffix/pattern matches per 1,000 counted tokens; not grammatical classifications."
    )
    adjective_density: float = Field(
        default=0.0, description="Adjective suffix matches per 1,000 words."
    )
    modal_density: float = Field(default=0.0, description="Modal verbs per 1,000 words.")
    filter_density: float = Field(default=0.0, description="Perception filter verbs per 1,000 words.")
    sensory_density: float = Field(default=0.0, description="Corpus sensory cues per 1,000 words.")
    sensory_count: int = Field(default=0, description="Total corpus count of sensory cues.")
    verb_mattr: float | None = Field(default=None, description="Corpus MATTR over verbal tokens.")
    desc_mattr: float | None = Field(default=None, description="Corpus MATTR over descriptive tokens.")
    hd_d: float | None = Field(
        default=None, description="Expected TTR of a 42-token draw without replacement; null below 100 tokens."
    )
    mtld: float | None = Field(
        default=None,
        description="MTLD Measure of Textual Lexical Diversity (McCarthy & Jarvis 2010).",
    )
    mattr: float | None = Field(
        default=None,
        description="MATTR Moving-Average Type-Token Ratio (Covington & McFall 2010).",
    )
    maas_a2: float | None = Field(
        default=None, description="Maas a² = (log N − log V) / (log N)² (Maas 1972)."
    )


class DossierStatus(BaseModel):
    """
    Synchronisation and consistency status of a single companion dossier.
    """

    ok: bool = Field(description="True when the dossier is 100% synchronized with the manuscript.")
    details: str = Field(description="Short summary of the verified domain.")
    drift: list[str] = Field(
        default_factory=list, description="List of identified discrepancies."
    )


class CorpusAuditReport(BaseModel):
    """
    Complete audit report to prevent fragmentation and documentation drift.
    """

    manuscript: str = Field(description="Filename of the analyzed manuscript.")
    raw_words: int = Field(description="Total full-text word count.")
    main_words: int = Field(description="Cleaned narrative prose word count.")
    chars: int = Field(description="Total character count.")
    asl: float = Field(description="Average sentence length.")
    ttr: float = Field(description="Lexical diversity.")
    markers: int = Field(description="Count of unresolved work markers (TODO/CHECK).")
    tracked_chapters: dict[str, int] = Field(
        default_factory=dict,
        description="Word counts of project-tracked chapters (label → words).",
    )
    dossiers: dict[str, DossierStatus] = Field(description="Audit results per companion dossier.")
    all_synced: bool = Field(description="True when all dossiers without exception are synchronized.")
