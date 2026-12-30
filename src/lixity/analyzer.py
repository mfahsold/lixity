"""lixity.analyzer – High-performance text analysis and corpus linguistics engine.

Computes sentence-length architecture (ASL, CV, short/long sentence shares), lexical diversity
(TTR, Guiraud R, HD-D, MTLD, MATTR, Maas, Yule's K), language-calibrated readability
(Flesch family, LIX), dialogue ratios, register signals, and per-chapter metrics
with standard errors.
"""

import math
import os
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from .diversity import DEFAULT_STRATIFIED_WINDOW
from .diversity import (
    hd_d as hd_d_value,
)
from .diversity import (
    maas_a2 as maas_a2_value,
)
from .diversity import (
    mattr as mattr_value,
)
from .diversity import (
    mtld as mtld_value,
)
from .diversity import (
    yules_k as yules_k_value,
)
from .filter_cues import FilterMatcher
from .language import (
    CUE_WORD_RE,
    compile_pattern,
    compile_word_pattern,
    count_nominal_matches,
    resolve_language,
    unavailable_style_features,
)
from .language_data import FIRST_PERSON_PLURAL, READABILITY
from .markdown_parser import (
    before_appendix,
    chapter_body_line_offsets,
    legacy_whitespace_text,
    prose_text,
    reuse_chapter_spans,
    split_chapters,
    strip_html_comments,
)
from .math_core import binomial_se_percent, per_mille, percent, poisson_se_per_mille
from .models import (
    ChapterMetrics,
    CorpusConfig,
    CorpusMetrics,
    SentenceDistribution,
)
from .quotation_projection import QuotedProse, quoted_prose
from .style_profile import dominance_from_hits
from .syllables import count_syllables as count_syllables_for
from .tense import TenseMatcher

_RE_DASHES = re.compile(r"[–—]")
_RE_ELLIPSES = re.compile(r"(?:…|\.{3})")


@dataclass(frozen=True)
class SentenceStats:
    """Sentence-length architecture of a text (shared by corpus and chapters)."""

    total: int
    asl: float
    median: int
    median_exact: float
    std: float
    cv: float
    distribution: SentenceDistribution
    staccato_pct: float
    kaskade_pct: float


@dataclass(frozen=True)
class _Readability:
    syllables: int
    long_words: int
    asw: float
    flesch_de: float
    flesch_variant: str
    lix: float


def share_se(pct: float, n: int) -> float:
    """Binomial standard error of a share in percentage points (plug-in)."""
    return binomial_se_percent(pct, n)


def count_se(cnt: int, words: int) -> float:
    """Poisson standard error of a count density (per 1,000 words)."""
    return poisson_se_per_mille(cnt, words)


class CorpusAnalyzer:
    """
    Stateless, thread-safe analysis engine for literary Markdown texts.
    Performs quantitative corpus linguistics, stylometry and chapter segmentation.
    """

    def __init__(self, config: CorpusConfig | None = None, *, sample_text: str | None = None):
        """Initialises the analyzer with a configuration.

        If no configuration is passed, the default parameters apply.
        An explicit ``language="auto"`` uses a supplied ``sample_text`` for
        all analyses on this instance. Without a sample, each analysis
        resolves against its own input and profile-only helpers use
        the generic profile.
        """
        self.config = config or CorpusConfig()
        automatic = self.config.language.strip().lower() == "auto"
        self._detect_per_input = automatic and sample_text is None
        self.lang = resolve_language(self.config, sample_text=sample_text)
        if self._detect_per_input:
            # Bind the effective profile and its caches to each input.
            return
        self._chapter_config = self.config.model_copy(update={"language": self.lang.key}) if automatic else self.config
        self._tense = TenseMatcher(self.config, self.lang)
        self._filter = FilterMatcher(self.config, self.lang)
        self._word_re = compile_word_pattern(self.lang.word_regex)
        # Style heuristics (self-calibrating house-style fingerprint)
        self._passive_re = compile_pattern(self.lang.passive_regex)
        self._nominal_re = compile_pattern(self.lang.nominal_regex)
        self._nominal_exclusions = (
            self.lang.function_words if self.config.nominal_regex is None else frozenset()
        )
        self._adjective_re = compile_pattern(self.lang.adjective_regex)
        self._sensory_re = compile_pattern(self.lang.sensory_regex)
        self._modals = frozenset(w.lower() for w in self.lang.lexicon.get("modals", ()))
        self._starters = frozenset(unicodedata.normalize("NFC", w).lower() for w in self.lang.first_person_starters)
        self._content_blacklist = self.lang.function_words | self.lang.stopwords
        self._compiled_signals = {
            name: compile_pattern(pat)
            for name, pat in self.lang.signal_keywords.items()
        }
        self._compiled_motifs = {
            name: compile_pattern(pat)
            for name, pat in self.config.motif_regexes.items()
        }
        # Memoized per-token classification: the vocabulary of a manuscript is
        # far smaller than its token count, so caching avoids re-running the
        # same regex fullmatches for every repeated token. The cache is
        # instance-local and the predicates depend only on the fixed language
        # configuration, therefore results are identical with or without it.
        self._token_kind_cache: dict[str, tuple[bool, bool]] = {}
        self._fast_cues = (
            self.config.sensory_regex is None
            and self.config.nominal_regex is None
            and self.config.adjective_regex is None
        )
        self._cue_cache: dict[str, tuple[bool, bool, bool]] = {}

    def _classify_cue_token(self, token: str) -> tuple[bool, bool, bool]:
        """Cache context-independent sensory, nominal and adjective cues."""
        hit = self._cue_cache.get(token)
        if hit is None:
            hit = (
                self._sensory_re.fullmatch(token) is not None,
                self._nominal_re.fullmatch(token) is not None and token.lower() not in self._nominal_exclusions,
                self._adjective_re.fullmatch(token) is not None,
            )
            self._cue_cache[token] = hit
        return hit

    def _count_cue_tokens(self, text: str) -> tuple[int, int, int, int]:
        """Return (filter, sensory, nominal, adjective) match counts for text."""
        f_cnt = self._filter.count(text)
        if not self._fast_cues:
            return (
                f_cnt,
                len(self._sensory_re.findall(text)),
                count_nominal_matches(text, self._nominal_re, self._nominal_exclusions),
                len(self._adjective_re.findall(text)),
            )
        s_cnt = n_cnt = a_cnt = 0
        for word, count in Counter(CUE_WORD_RE.findall(text)).items():
            is_s, is_n, is_a = self._classify_cue_token(word)
            if is_s:
                s_cnt += count
            if is_n:
                n_cnt += count
            if is_a:
                a_cnt += count
        return f_cnt, s_cnt, n_cnt, a_cnt

    def _token_kinds(self, token: str) -> tuple[bool, bool]:
        """Classify a token once as (is_verb, is_descriptive)."""
        hit = self._token_kind_cache.get(token)
        if hit is not None:
            return hit
        is_verb = self._tense.is_verb_token(token)
        if self.lang.adjective_regex or self.lang.nominal_regex:
            if self._fast_cues:
                _s, is_n, is_a = self._classify_cue_token(token)
                is_desc = is_a or is_n
            else:
                is_desc = bool(
                    self._adjective_re.fullmatch(token)
                    or (
                        self._nominal_re.fullmatch(token)
                        and token not in self._nominal_exclusions
                    )
                )
        else:
            is_desc = False
        result = (is_verb, is_desc)
        self._token_kind_cache[token] = result
        return result

    def _category_mattr(self, tokens: Sequence[str]) -> tuple[float | None, float | None]:
        """Preserve both ordered subsequences, including words matching both rules."""
        verbs: list[str] = []
        descriptive: list[str] = []
        for token in tokens:
            is_verb, is_desc = self._token_kinds(token)
            if is_verb:
                verbs.append(token)
            if is_desc:
                descriptive.append(token)
        return mattr_value(verbs, DEFAULT_STRATIFIED_WINDOW), mattr_value(descriptive, DEFAULT_STRATIFIED_WINDOW)

    @staticmethod
    def _entropy(counts: Counter[str]) -> float:
        """Shannon entropy in bits over a token-type counter."""
        total = sum(counts.values())
        if not total:
            return 0.0
        return math.fsum(-(c / total) * math.log2(c / total) for c in counts.values())

    def _sentence_measurements(
        self, text: str, spans: tuple[tuple[int, int], ...],
    ) -> tuple[SentenceStats, tuple[float, float, float], tuple[int, int]]:
        """Measure each isolated sentence once, preserving custom regex boundaries."""
        lengths: list[int] = []
        starters: Counter[str] = Counter()
        plural = FIRST_PERSON_PLURAL.get(self.lang.key, ())
        first_person = plural_hits = 0
        for start, end in spans:
            tokens = self._word_re.findall(text[start:end])
            if not tokens:
                continue
            lengths.append(len(tokens))
            first = tokens[0].lower()
            # Elision-aware match (fr: "J'aime" -> "je"/"j", en: "I'm" -> "i")
            stem = first.replace("’", "'").split("'", 1)[0]
            starters[first] += 1
            if first in self._starters or stem in self._starters:
                first_person += 1
            if first in plural or stem in plural:
                plural_hits += 1
        total = sum(starters.values())
        rate = (first_person / total * 100.0) if total else 0.0
        entropy = self._entropy(starters)
        if not total:
            return self._sentence_stats(lengths), (entropy, rate, 0.0), (first_person, plural_hits)
        second = math.fsum(
            (c / total) * math.log2(c / total) ** 2 for c in starters.values()
        )
        variance = (second - entropy**2) / total
        return self._sentence_stats(lengths), (entropy, rate, math.sqrt(max(0.0, variance))), (first_person, plural_hits)

    @staticmethod
    def _density(matches: int, words: int) -> float:
        """Occurrences per 1,000 tokens (length-comparable density)."""
        return per_mille(matches, words)

    def _jsd_chapter(
        self,
        chapter_counter: Counter[str],
        corpus_counter: Counter[str],
        n_chapter: int,
        n_corpus: int,
        top_n: int = 5,
    ) -> tuple[float, list[str]]:
        """Return Jensen–Shannon divergence and top driver words.

        Compare the chapter with the rest of the corpus. Iterate only chapter
        types and sum the absent types' contributions in closed form from
        uncovered integer token counts. Rank content words by their strictly
        positive contributions.
        """
        rest = n_corpus - n_chapter
        if rest < 1 or n_chapter < 1:
            return 0.0, []
        contribs: dict[str, float] = {}
        uncovered_rest_tokens = rest
        for w in sorted(chapter_counter):  # Stable traversal also breaks ties between driver words.
            frequency = chapter_counter[w]
            rest_frequency = corpus_counter[w] - frequency
            uncovered_rest_tokens -= rest_frequency
            p = frequency / n_chapter
            q = rest_frequency / rest
            m = 0.5 * (p + q)
            # Compute d = (p-q)/(p+q) before rounding the probabilities.
            # Near equality, the equivalent symmetric expression combines
            # O(d²) terms instead of cancelling O(d) logarithmic terms.
            left = frequency * rest
            right = rest_frequency * n_chapter
            d = (left - right) / (left + right)
            if abs(d) <= 0.5:
                contrib = m * (d * math.atanh(d) + 0.5 * math.log1p(-d * d))
            else:
                term = p * math.log(p / m)
                if q > 0.0:
                    term += q * math.log(q / m)
                contrib = 0.5 * term
            contribs[w] = contrib
        # Types absent from the chapter: p = 0, m = q/2 -> contribution q*ln(2)/2.
        absent = 0.5 * math.log(2.0) * (uncovered_rest_tokens / rest)
        jsd = math.fsum([*contribs.values(), absent])
        top = [
            w
            for w, contribution in sorted(contribs.items(), key=lambda kv: kv[1], reverse=True)
            if contribution > 0.0 and len(w) > 1 and w not in self._content_blacklist
        ][:top_n]
        return jsd, top

    def count_syllables(self, word: str) -> int:
        """Language-sensitive syllable counting (see :mod:`lixity.syllables`)."""
        return count_syllables_for(word, self.lang.key)

    def readability(self, asl: float, asw: float) -> tuple[float, str]:
        """Language-calibrated Reading Ease score and formula name; not clipped to 0–100."""
        rd = READABILITY.get(self.lang.key, READABILITY["generic"])
        if asl == 0.0 and asw == 0.0:
            return 0.0, rd["name"]
        score = rd["constant"] - rd["asl_coef"] * asl - rd["asw_coef"] * asw
        return score, rd["name"]

    def long_word_min(self) -> int:
        """Return the exclusive word-length cutoff for LIX."""
        rd = READABILITY.get(self.lang.key, READABILITY["generic"])
        return int(rd["long_word_min"])

    def _sentence_stats(self, lengths: list[int]) -> SentenceStats:
        """Sentence-length architecture (lengths, ASL, median, CV, distribution)."""
        total = len(lengths)
        asl = sum(lengths) / total if total else 0.0
        sorted_lengths = sorted(lengths)
        median_sl = sorted_lengths[total // 2] if total else 0
        median_exact = (
            (sorted_lengths[(total - 1) // 2] + sorted_lengths[total // 2]) / 2.0
            if total
            else 0.0
        )
        variance = sum((x - asl) ** 2 for x in lengths) / total if total else 0.0
        std = math.sqrt(variance)
        short = sum(1 for x in lengths if x <= self.config.short_sentence_max)
        medium = sum(
            1 for x in lengths if self.config.short_sentence_max < x <= self.config.medium_sentence_max
        )
        long_ = sum(
            1 for x in lengths if self.config.medium_sentence_max < x <= self.config.long_sentence_max
        )
        complex_ = sum(1 for x in lengths if x > self.config.long_sentence_max)

        def _pct(count: int) -> float:
            return (count / total * 100.0) if total else 0.0

        distribution = SentenceDistribution(
            short_count=short,
            short_pct=_pct(short),
            medium_count=medium,
            medium_pct=_pct(medium),
            long_count=long_,
            long_pct=_pct(long_),
            complex_count=complex_,
            complex_pct=_pct(complex_),
        )
        distribution._word_bounds = (
            self.config.short_sentence_max, self.config.medium_sentence_max, self.config.long_sentence_max,
        )
        return SentenceStats(
            total=total,
            asl=asl,
            median=median_sl,
            median_exact=median_exact,
            std=std,
            cv=(std / asl) if asl else 0.0,
            distribution=distribution,
            staccato_pct=_pct(short),
            kaskade_pct=_pct(complex_),
        )

    def _paragraph_stats(self, paragraphs: Sequence[str]) -> tuple[int, float, int]:
        """(prose paragraphs, average words per paragraph, one-liner count)."""
        lengths = [len(p.split()) for p in paragraphs]
        total = len(lengths)
        average = sum(lengths) / total if total else 0.0
        one_liners = sum(
            1
            for length in lengths
            if length <= self.config.min_paragraph_length_for_oneliner
        )
        return total, average, one_liners

    def _punctuation_profile(self, text: str) -> dict[str, int]:
        """Language-neutral punctuation counts for the JSON contract."""
        return {
            "periods": text.count("."),
            "commas": text.count(","),
            "dashes": len(_RE_DASHES.findall(text)),
            "colons": text.count(":"),
            "semicolons": text.count(";"),
            "questions": text.count("?"),
            "exclamations": text.count("!"),
            "ellipses": len(_RE_ELLIPSES.findall(text)),
        }

    def measure_unit(self, text: str, *, projection: QuotedProse | None = None) -> ChapterMetrics | None:
        """Measure one prose unit using the chapter feature engine once.

        This omits corpus-level readability, cross-chapter divergence and title
        parsing. It is useful for scenes already segmented by the shared parser.
        A supplied projection belongs to the selected prose unit and profile.
        """
        if self._detect_per_input:
            return CorpusAnalyzer(self.config, sample_text=text).measure_unit(text)
        return self._chapter_metrics(1, "", text, self.long_word_min(), projection=projection)[0]

    def _chapter_metrics(
        self, num: int, title: str, body: str, lw_min: int, *, projection: QuotedProse | None = None,
        paragraph_hits: Mapping[str, tuple[int, int]] | None = None,
    ) -> tuple[ChapterMetrics | None, list[str]]:
        """Per-chapter metrics (style features, uncertainty, tense, JSD input)."""
        prose = projection or quoted_prose(body, self.config, language=self.lang, chapter_body=True)
        cl_b = prose.text
        c_words = self._word_re.findall(cl_b)
        if not c_words:
            return None, []

        n_cw = len(c_words)
        c_lower = [w.lower() for w in c_words]
        stats, (c_start_entropy, c_first_rate, c_entropy_se), _ = self._sentence_measurements(cl_b, prose.sentence_spans)

        c_dial_words = sum(prose.quoted_counts(self._word_re))
        c_dial_pct = (c_dial_words / n_cw) * 100.0 if n_cw else 0.0
        c_ttr = len(set(c_lower)) / n_cw if n_cw else 0.0
        c_signals = {
            s_name: len(s_re.findall(cl_b))
            for s_name, s_re in self._compiled_signals.items()
        }
        c_motifs = {
            m_name: len(m_re.findall(cl_b))
            for m_name, m_re in self._compiled_motifs.items()
        }
        c_fil, c_sensory_cnt, c_nominal_cnt, c_adjective_cnt = self._count_cue_tokens(cl_b)
        dominance = dominance_from_hits(*self._tense.count(
            cl_b, quotation=prose.analysis, _paragraph_hits=paragraph_hits,
        ))

        c_passive_cnt = len(self._passive_re.findall(cl_b))
        c_modal_cnt = sum(1 for t in c_lower if t in self._modals)
        c_sensory_dens = self._density(c_sensory_cnt, n_cw)
        c_verb_mattr, c_desc_mattr = self._category_mattr(c_lower)
        c_long_words = sum(1 for t in c_words if len(t) > lw_min)
        c_long_pct = (c_long_words / n_cw * 100.0) if n_cw else 0.0
        c_guiraud = len(set(c_lower)) / math.sqrt(n_cw) if n_cw else 0.0
        c_hd_d = hd_d_value(c_lower)
        c_func_pct = percent(sum(token in self.lang.function_words for token in c_lower), n_cw)

        # Measurement uncertainty per feature (documented plug-ins)
        c_se: dict[str, float] = {
            "asl": (stats.std / math.sqrt(stats.total - 1)) if stats.total > 1 else 0.0,
            "staccato_pct": share_se(stats.staccato_pct, stats.total),
            "kaskade_pct": share_se(stats.kaskade_pct, stats.total),
            "sentence_cv": (
                (stats.cv / math.sqrt(2.0 * stats.total)) * math.sqrt(1.0 + 2.0 * stats.cv**2)
                if stats.total
                else 0.0
            ),
            "dialog_pct": share_se(c_dial_pct, n_cw),
            "function_word_pct": share_se(c_func_pct, n_cw),
            "filter_density": count_se(c_fil, n_cw),
            "sensory_density": count_se(c_sensory_cnt, n_cw),
            "modal_density": count_se(c_modal_cnt, n_cw),
            "passive_density": count_se(c_passive_cnt, n_cw),
            "nominalization_density": count_se(c_nominal_cnt, n_cw),
            "adjective_density": count_se(c_adjective_cnt, n_cw),
            "long_word_pct": share_se(c_long_pct, n_cw),
            "start_entropy": c_entropy_se,
            "first_person_start_rate": share_se(c_first_rate, stats.total),
            "guiraud_r": (0.5 * c_guiraud / math.sqrt(n_cw)) if n_cw else 0.0,
        }
        # Exact rarefaction has no Monte Carlo SE; population uncertainty is not estimated.

        chapter = ChapterMetrics(
            num=num,
            title=title,
            words=n_cw,
            sentences=stats.total,
            asl=stats.asl,
            dialog_pct=c_dial_pct,
            ttr=c_ttr,
            motif_counts=c_motifs,
            filter_verbs=c_fil,
            dominance=dominance,
            signal_matches=c_signals,
            staccato_pct=stats.staccato_pct,
            kaskade_pct=stats.kaskade_pct,
            sentence_cv=stats.cv,
            start_entropy=c_start_entropy,
            first_person_start_rate=c_first_rate,
            passive_density=self._density(c_passive_cnt, n_cw),
            nominalization_density=self._density(c_nominal_cnt, n_cw),
            adjective_density=self._density(c_adjective_cnt, n_cw),
            modal_density=self._density(c_modal_cnt, n_cw),
            filter_density=self._density(c_fil, n_cw),
            sensory_density=c_sensory_dens,
            sensory_count=c_sensory_cnt,
            verb_mattr=c_verb_mattr,
            desc_mattr=c_desc_mattr,
            long_word_pct=c_long_pct,
            guiraud_r=c_guiraud,
            hd_d=c_hd_d,
            function_word_pct=c_func_pct,
            style_se=c_se,
        )
        return chapter, c_lower

    def _corpus_readability(
        self, tokens: Sequence[str], freqs: Counter[str], stats: SentenceStats, lw_min: int,
    ) -> _Readability:
        """Keep raw counts alongside the indices for the dashboard."""
        n_tokens = len(tokens)
        syllables = sum(self.count_syllables(t) * count for t, count in freqs.items())
        asw = syllables / n_tokens if n_tokens else 0.0
        long_words = sum(1 for t in tokens if len(t) > lw_min)
        if not n_tokens or not stats.total:
            return _Readability(syllables, long_words, asw, 0.0, self.readability(0.0, 0.0)[1], 0.0)
        flesch, variant = (
            self.readability(stats.asl, asw)
            if syllables > 0 else (0.0, self.readability(0.0, 0.0)[1])
        )
        lix = stats.asl + (long_words / n_tokens) * 100.0
        return _Readability(syllables, long_words, asw, flesch, variant, lix)

    @property
    def reusable_paragraph_tense(self) -> bool:
        """Only collect paragraph counts for a known, composable tense profile."""
        return not self._detect_per_input and self._tense.reusable_paragraph_counts

    def _corpus_chapters(
        self, main_text: str, prose: QuotedProse, lw_min: int,
        read_chapter: Callable[[str], QuotedProse] | None,
        paragraph_hits: Mapping[str, tuple[int, int]] | None,
    ) -> list[ChapterMetrics]:
        """Pool the measured partitions so a chapter is always a subset of the JSD reference."""
        chapters: list[ChapterMetrics] = []
        frequencies: list[Counter[str]] = []
        reference: Counter[str] = Counter()
        chapter_parts: list[str] = []
        for number, title, body in split_chapters(main_text, self._chapter_config):
            projection = (read_chapter(body) if read_chapter else
                          quoted_prose(body, self.config, language=self.lang, chapter_body=True))
            chapter_parts.extend(projection.parts)
            chapter, c_lower = self._chapter_metrics(
                number, title, body, lw_min, projection=projection,
                paragraph_hits=paragraph_hits,
            )
            if chapter is None:
                # Preserve structural chapter identity when its old visible
                # text consists entirely of newly excluded inline markup.
                # No diversity or measurement uncertainty can be estimated.
                chapter = ChapterMetrics(num=number, title=title, words=0,
                                         sentences=0, asl=0.0, dialog_pct=0.0, ttr=0.0,
                                         dominance="neutral")
            chapters.append(chapter)
            frequencies.append(Counter(c_lower))
            reference.update(frequencies[-1])

        # A document introduction can belong to the book without being a
        # chapter. Apply the same rule to it in isolation, including ^ and $.
        extra = len(prose.parts) - len(chapter_parts)
        if chapters and extra > 0:
            if prose.parts[extra:] == tuple(chapter_parts):
                intro = "\n\n".join(prose.parts[:extra])
            else:
                # A restrictive token rule may also skip chapters mid-book.
                # Only a verified source prefix belongs to the introduction.
                offset = chapter_body_line_offsets(main_text, self._chapter_config).get(chapters[0].num)
                if offset is None:
                    return chapters
                prefix = "".join(main_text.splitlines(keepends=True)[:offset])
                intro = prose_text(prefix, self._chapter_config)
            if intro:
                reference.update(word.lower() for word in self._word_re.findall(intro))
        total = reference.total()
        for chapter, counts in zip(chapters, frequencies, strict=True):
            chapter.jsd, chapter.jsd_top_words = self._jsd_chapter(counts, reference, chapter.words, total)
        return chapters

    @reuse_chapter_spans()
    def analyze_text(
        self, full_text: str, *, projection: QuotedProse | None = None,
        _read_chapter: Callable[[str], QuotedProse] | None = None,
        _paragraph_hits: Mapping[str, tuple[int, int]] | None = None,
    ) -> CorpusMetrics:
        """Analyze prose, retaining separate legacy whitespace counts for the source."""
        if self._detect_per_input:
            # A precomputed projection has no profile identity. Rebuild it
            # from the input after detection binds the language.
            return CorpusAnalyzer(self.config, sample_text=full_text).analyze_text(full_text)

        main_text = before_appendix(full_text, self.config)
        cleaned_full = strip_html_comments(full_text)
        legacy_clean_main = legacy_whitespace_text(main_text, self.config)

        prose = projection or quoted_prose(main_text, self.config, language=self.lang)
        prose_main = prose.text
        tokens = self._word_re.findall(prose_main)
        n_tokens = len(tokens)
        lower_tokens = [t.lower() for t in tokens]
        freqs = Counter(lower_tokens)
        v_types = len(freqs)
        stats, (start_entropy, first_person_start_rate, _entropy_se), starter_hits = self._sentence_measurements(
            prose_main, prose.sentence_spans,
        )
        lw_min = self.long_word_min()
        reading = self._corpus_readability(tokens, freqs, stats, lw_min)
        dialog_words = sum(prose.quoted_counts(self._word_re))
        total_paras, avg_para_len, single_line_paras = self._paragraph_stats(prose.parts)
        filter_cnt, sensory_cnt, nominal_cnt, adjective_cnt = self._count_cue_tokens(prose_main)
        chapters = self._corpus_chapters(main_text, prose, lw_min, _read_chapter, _paragraph_hits)
        verb_mattr, desc_mattr = self._category_mattr(lower_tokens)

        metrics = CorpusMetrics(
            raw_words=len(cleaned_full.split()),
            clean_words=len(legacy_clean_main.split()),
            raw_chars=len(cleaned_full),
            clean_chars=len(legacy_clean_main),
            tokens=n_tokens,
            vocab_types=v_types,
            ttr=v_types / n_tokens if n_tokens else 0.0,
            guiraud_r=v_types / math.sqrt(n_tokens) if n_tokens else 0.0,
            yules_k=yules_k_value(lower_tokens),
            total_sentences=stats.total,
            asl=stats.asl,
            median_sl=stats.median,
            median_sl_exact=stats.median_exact,
            std_sl=stats.std,
            sentence_dist=stats.distribution,
            asw=reading.asw,
            flesch_de=reading.flesch_de,
            flesch_variant=reading.flesch_variant,
            lix=reading.lix,
            dialog_words=dialog_words,
            dialog_ratio=(dialog_words / n_tokens) * 100.0 if n_tokens else 0.0,
            total_paragraphs=total_paras,
            avg_paragraph_len=avg_para_len,
            single_line_paragraphs=single_line_paras,
            punctuation=self._punctuation_profile(prose_main),
            signal_counts={
                name: len(pattern.findall(prose_main))
                for name, pattern in self._compiled_signals.items()
            },
            filter_count=filter_cnt,
            chapters=chapters,
            staccato_pct=stats.staccato_pct,
            kaskade_pct=stats.kaskade_pct,
            sentence_cv=stats.cv,
            start_entropy=start_entropy,
            first_person_start_rate=first_person_start_rate,
            function_word_pct=(percent(sum(token in self.lang.function_words for token in lower_tokens), n_tokens)
                               if n_tokens and self.lang.function_words else None),
            passive_density=self._density(len(self._passive_re.findall(prose_main)), n_tokens),
            nominalization_density=self._density(nominal_cnt, n_tokens),
            adjective_density=self._density(adjective_cnt, n_tokens),
            modal_density=self._density(sum(1 for t in lower_tokens if t in self._modals), n_tokens),
            filter_density=self._density(filter_cnt, n_tokens),
            sensory_density=self._density(sensory_cnt, n_tokens),
            sensory_count=sensory_cnt,
            verb_mattr=verb_mattr,
            desc_mattr=desc_mattr,
            hd_d=hd_d_value(lower_tokens),
            mtld=mtld_value(lower_tokens),
            mattr=mattr_value(lower_tokens),
            maas_a2=maas_a2_value(n_tokens, v_types),
        )
        metrics._starter_hits = starter_hits
        metrics._readability_syllables = reading.syllables
        metrics._readability_long_words = reading.long_words
        metrics._unavailable_style_features = unavailable_style_features(self.lang, self.config)
        return metrics

    def analyze_file(self, filepath: str) -> CorpusMetrics:
        """
        Reads a UTF-8 text file and delegates to analyze_text.

        Parameters:
            filepath: Absolute or relative file path to the Markdown manuscript.

        Returns:
            CorpusMetrics object.

        Raises:
            FileNotFoundError: If the file does not exist at the given path.
        """
        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Manuscript file not found: {filepath}")
        with open(filepath, encoding="utf-8") as f:
            content = f.read()
        return self.analyze_text(content)
