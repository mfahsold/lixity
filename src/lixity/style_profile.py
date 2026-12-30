"""lixity.style_profile – Paragraph-accurate style and narrative tense profiling.

Classifies narrative tense (present / past / mixed / neutral), detects tense friction
and switches between consecutive paragraphs, and tracks paragraph-level style densities.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from .language import resolve_language
from .markdown_parser import counting_inline_text, strip_inline_markup
from .math_core import per_mille, percent
from .models import CorpusConfig
from .paragraph_evidence import (
    ParagraphEvidence,
    ParagraphMatcher,
    ReaderEvidenceSource,
    reader_evidence_metadata,
)
from .quotation import QuotationAnalysis, merge_quotation_spans, quotation_context
from .quotation_projection import QuotedProse, project_quotations
from .sentences import split_sentence_spans
from .status import (
    FLAG_MIN_SEVERITY,
    TENSE_MIXED,
    TENSE_NEUTRAL,
    TENSE_PAST,
    TENSE_PRESENT,
)
from .tense import TenseMatcher
from .tense_context import Constructions, EvidenceLocations, default_mix_sensitive

__all__ = [
    "FLAG_MIN_SEVERITY",
    "TENSE_MIXED",
    "TENSE_NEUTRAL",
    "TENSE_PAST",
    "TENSE_PRESENT",
    "ChapterProfile",
    "ParagraphProfile",
    "ParagraphProfiler",
    "ParagraphText",
    "ProfileThresholds",
    "classify_severity",
    "default_mix_sensitive",
    "dominance_from_hits",
    "flagged_paragraphs",
]

def dominance_from_hits(present: int, past: int, neutral_max_hits: int = 1) -> str:
    """Require a strict share above 60% in either direction after the count floor."""
    if present + past <= neutral_max_hits:
        return TENSE_NEUTRAL
    if 2 * present > 3 * past:
        return TENSE_PRESENT
    if 2 * past > 3 * present:
        return TENSE_PAST
    return TENSE_MIXED


@dataclass(frozen=True)
class ProfileThresholds:
    """Thresholds of the style profile heuristic (injectable, documented, reproducible)."""

    neutral_max_hits: int = 1  # fewer than 2 tense markers: no statement
    mix_min_hits: int = 2  # at least 2 markers per tense
    mix_min_ratio: float = 0.25  # minority share from 25 % = mixed
    switch_min_hits: int = 2  # dominant tense requires >= 2 markers
    severe_mix_minority: int = 3  # mixed + >= 3 minority markers = level 2
    flag_min_severity: int = FLAG_MIN_SEVERITY  # editorial cut for the flags panel


_DEFAULT_THRESHOLDS = ProfileThresholds()


def _has_switch(
    previous: str | None, dominant: str, present: int, past: int, thresholds: ProfileThresholds,
) -> bool:
    return (
        previous in (TENSE_PRESENT, TENSE_PAST)
        and dominant in (TENSE_PRESENT, TENSE_PAST)
        and dominant != previous
        and max(present, past) >= thresholds.switch_min_hits
    )


def classify_severity(
    switch: bool,
    mixed: bool,
    minority: int,
    thresholds: ProfileThresholds | None = None,
) -> int:
    """Tense-friction severity of one paragraph (0–3).

    Truth table (t = thresholds):

    ================================  ========
    condition                         severity
    ================================  ========
    switch AND mixed AND minority >= severe   3
    (switch AND minority >= mix_min)
        OR (mixed AND minority >= severe)    2
    switch OR mixed                          1
    otherwise                                0
    ================================  ========

    severe = t.severe_mix_minority, mix_min = t.mix_min_hits.
    """
    t = thresholds or _DEFAULT_THRESHOLDS
    conditions = (
        (3, switch and mixed and minority >= t.severe_mix_minority),
        (2, (switch and minority >= t.mix_min_hits)
            or (mixed and minority >= t.severe_mix_minority)),
        (1, switch or mixed),
    )
    return next((severity for severity, holds in conditions if holds), 0)


def mixed_tense(
    present: int, past: int, thresholds: ProfileThresholds
) -> tuple[bool, float]:
    """Mixed-tense definition: both marker counts at the floor and a minority share.

    Returns ``(mixed, minority_ratio)``; the ratio is 0.0 without markers.
    """
    total = present + past
    minority_ratio = (min(present, past) / total) if total else 0.0
    share_met = (4 * min(present, past) >= total if thresholds.mix_min_ratio == 0.25
                 else minority_ratio >= thresholds.mix_min_ratio)
    mixed = present >= thresholds.mix_min_hits and past >= thresholds.mix_min_hits and share_met
    return mixed, minority_ratio


@dataclass(frozen=True)
class _Sequence:
    """English evidence used for prioritisation only, in sentence order."""

    present: int = 0
    past: int = 0
    leads: int = 0
    changes: int = 0

    @property
    def sustained(self) -> bool:
        return self.leads >= 2 and min(self.present, self.past) == 0


_EMBEDDED = re.compile(
    r"\b(?:what|why|whether|how|where|when|who|whom|which|that|if|because|while|although)\b", re.I
)


# Before a main predicate, one or more cues can belong to a fronted
# adverbial clause or a parenthetical relative clause.
_LEAD_CLAUSE = re.compile(
    r"(?:^\s*(?:although|because|if|when|while|unless|before|after)"
    r"|,\s*(?:who|whom|whose|which|where|when|although|because|while))\b[^,;:–—]+,",
    re.I,
)


def _english_sequence(
    text: str, spans: tuple[list[tuple[int, int]], list[tuple[int, int]]], quotation: QuotationAnalysis,
    *, grammar: dict[str, Any] | None = None,
) -> _Sequence:
    """Keep raw spans intact. Look for independent support outside quotations."""
    if grammar is None:
        events = sorted((start, end, kind) for kind, group in enumerate(spans) for start, end in group
                        if quotation_context(start, end, quotation.quote_ranges, quotation.unclear) == "outside_quotation")
    else:
        # A quotation between auxiliary and participle need not contain either
        # component. Use the same component scope as counts and reader evidence.
        events = sorted((g["components"][0][0], g["components"][-1][1], int(g["bucket"] == "past"))
                        for g in grammar["groups"]
                        if g["selected"] and g["bucket"] and g["scope"] == "narration"
                        and not g.get("in_relative_clause"))
    if not events:
        return _Sequence()
    # A quoted "why" or comma must not open or close an embedded clause
    # between two narrative cues. Preserve offsets and the original sentence spans.
    narrative = text
    if quotation.quote_ranges or quotation.unclear:
        characters = list(text)
        for start, end in merge_quotation_spans((*quotation.quote_ranges, *quotation.unclear)):
            characters[start:end] = " " * (end - start)
        narrative = "".join(characters)
    totals = [0, 0]
    index = leads = changes = 0
    previous = None
    for left, right in split_sentence_spans(text, "en"):
        lead = True
        embedded = False
        cursor = left
        # The first eligible cue must come after a closed insertion.
        # Leave an unclosed sentence fragment available for review.
        clause = _LEAD_CLAUSE.search(narrative[left:right]) if "," in narrative[left:right] else None
        while index < len(events) and events[index][0] < right:
            start, end, kind = events[index]
            index += 1
            if lead and clause and left + clause.start() <= start < left + clause.end():
                continue
            if lead:
                leads += 1
                changes += int(previous is not None and kind != previous)
                previous = kind
                lead = False
            else:
                gap = narrative[cursor:start]
                # Bound explicit subordinate cues to the clause. Ellipsis and
                # implicit complements cannot be resolved by this heuristic.
                boundary = max(gap.rfind(mark) for mark in ",;:–—")
                if boundary >= 0:
                    embedded = False
                if _EMBEDDED.search(gap, boundary + 1):
                    embedded = True
            if not embedded:
                totals[kind] += 1
            cursor = end
    return _Sequence(totals[0], totals[1], leads, changes)


def _english_priority(
    severity: int, switch: bool, mixed: bool, dominant: str, previous_dominant: str | None,
    sequence: _Sequence, prior: _Sequence, thresholds: ProfileThresholds,
) -> tuple[int, str]:
    """Rank supported transitions independently of raw chapter/paragraph counts."""
    if not severity:
        return 0, "counts"
    prior_direction = dominance_from_hits(prior.present, prior.past, thresholds.neutral_max_hits)
    direction = dominance_from_hits(sequence.present, sequence.past, thresholds.neutral_max_hits)
    supported_switch = (
        switch and prior_direction == previous_dominant and direction == dominant
        and _has_switch(prior_direction, direction, sequence.present, sequence.past, thresholds)
    )
    supported_mix = mixed and mixed_tense(sequence.present, sequence.past, thresholds)[0]
    supported = classify_severity(
        supported_switch, supported_mix, min(sequence.present, sequence.past), thresholds,
    )
    alternation = supported_mix and sequence.changes >= 2
    boundary = supported_switch and prior.sustained and sequence.sustained
    level = _contextual_rank(severity, supported, alternation or boundary)
    if level < severity:
        return level, "context"
    if level > min(severity, supported) and level == 2:
        return level, "alternation" if alternation else "boundary"
    return level, "counts"


def _contextual_rank(severity: int, supported: int, reinforced: bool) -> int:
    """Combine count and context evidence. See proofs/Review.lean."""
    if not severity:
        return 0
    floor = 2 if supported and reinforced else 1
    return max(floor, min(severity, supported))


@dataclass
class ParagraphProfile:
    """Style profile of a single body-text paragraph with line anchor."""

    chapter_num: int
    chapter_title: str
    start_line: int
    end_line: int
    words: int
    sentences: int
    present_hits: int
    past_hits: int
    dominant: str
    minority_ratio: float
    mixed: bool
    switch: bool
    severity: int
    asl: float
    dialogue_pct: float
    function_word_pct: float
    filter_density: float = 0.0
    sensory_density: float = 0.0
    modal_density: float = 0.0
    nominal_density: float = 0.0
    passive_density: float = 0.0
    text: str = ""
    flag_min: int = FLAG_MIN_SEVERITY
    tense_analysis: dict[str, Any] | None = None
    tense_priority: str = "counts"
    default_mix_criterion: bool = True

    @property
    def is_flagged(self) -> bool:
        """True when severity reaches this paragraph's flag cut (default FLAG_MIN_SEVERITY)."""
        return self.severity >= self.flag_min

    @property
    def tense_trigger(self) -> str:
        """Describe the measured trigger without diagnosing an author error."""
        return "mixed_switch" if self.mixed and self.switch else "mixed" if self.mixed else "switch" if self.switch else "none"

    def public_fields(self) -> dict[str, Any]:
        """Keep UI explanations and the passage out of existing profile payloads."""
        return {key: value for key, value in vars(self).items()
                if key not in {"text", "tense_priority", "default_mix_criterion"}}


@dataclass(frozen=True)
class ParagraphText:
    """Exact displayed paragraph text and its original line span."""

    start_line: int
    end_line: int
    text: str
    chapter_num: int = 0
    chapter_title: str = ""


@dataclass
class _ProfileChapter:
    num: int
    title: str
    start_line: int
    end_line: int


def flagged_paragraphs(
    paragraphs: list[ParagraphProfile], min_severity: int | None = None
) -> list[ParagraphProfile]:
    """Actionable paragraphs, sorted by severity (desc) then line (asc).

    ``min_severity`` overrides each paragraph's own cut when given (UI/CLI).
    """
    cut = FLAG_MIN_SEVERITY if min_severity is None else min_severity
    return sorted(
        (p for p in paragraphs if p.severity >= (cut if min_severity is not None else p.flag_min)),
        key=lambda p: (-p.severity, p.start_line),
    )


@dataclass
class ChapterProfile:
    """Aggregated tense profile of a chapter (for navigation & metrics)."""

    num: int
    title: str
    start_line: int
    end_line: int
    words: int
    paragraphs: int
    present_hits: int
    past_hits: int
    dominant: str
    flagged: int
    asl: float
    dialog_pct: float
    function_word_pct: float


class ParagraphProfiler:
    """Stateless engine for paragraph-accurate tense and style profiles."""

    def __init__(
        self,
        config: CorpusConfig | None = None,
        thresholds: ProfileThresholds | None = None,
        *,
        sample_text: str | None = None,
    ):
        self.config = config or CorpusConfig()
        self.thresholds = thresholds or _DEFAULT_THRESHOLDS
        self.lang = resolve_language(self.config, sample_text=sample_text)
        self._tense = TenseMatcher(self.config, self.lang)
        self._matcher = ParagraphMatcher(self.config, self.lang)
        self._appendix_title = self.config.appendix_marker.replace("##", "").strip()

    def _dominant(self, present: int, past: int) -> str:
        return dominance_from_hits(present, past, self.thresholds.neutral_max_hits)

    def _profile_texts(
        self, blocks: list[dict[str, Any]],
    ) -> Iterator[tuple[_ProfileChapter, ParagraphText, str]]:
        """Share profile membership and display projection without measuring style."""
        chapter = _ProfileChapter(0, "", 0, 0)
        for block in blocks:
            btype = block.get("type")
            if btype == "h2":
                title = block.get("text", "").strip()
                if self.config.appendix_marker and title == self._appendix_title:
                    break
                chapter = _ProfileChapter(block.get("chapter_num", chapter.num + 1), title,
                                          block.get("start_line", 0), block.get("end_line", 0))
                continue
            if chapter.num == 0 and block.get("chapter_num"):
                chapter = _ProfileChapter(block["chapter_num"], block.get("chapter_title", ""),
                                          block.get("start_line", 0), block.get("end_line", 0))
            if chapter.num == 0 or btype not in ("p", "list_item"):
                continue
            raw_text = block.get("text", "")
            display_text = strip_inline_markup(raw_text)
            if display_text:
                chapter.end_line = block.get("end_line", chapter.end_line)
                yield chapter, ParagraphText(block.get("start_line", 0),
                                             block.get("end_line", 0), display_text,
                                             chapter.num, chapter.title), raw_text

    def text_blocks(self, blocks: list[dict[str, Any]]) -> list[ParagraphText]:
        """Project the exact profile text/anchors without linguistic measurements."""
        return [paragraph for _chapter, paragraph, _raw in self._profile_texts(blocks)]

    def evidence_at_line(
        self, blocks: list[dict[str, Any]], start_line: int,
    ) -> list[tuple[ParagraphText, ParagraphEvidence]]:
        """Build the reader's lexical evidence at a source line without profiling the book."""
        matches = [(paragraph, raw) for _chapter, paragraph, raw in self._profile_texts(blocks)
                   if paragraph.start_line == start_line]
        if not matches:
            return []
        quoted = project_quotations(blocks, self.config, self.lang)
        quotation = quoted.paragraph_analysis(start_line)
        result = []
        for paragraph, raw in matches:
            clean = counting_inline_text(raw)
            counts = self._matcher.count(clean, quotation=quotation)
            result.append((paragraph, self._matcher.evidence(
                clean, paragraph.text, counts, quotation=quotation, include_reader_details=True,
            )))
        return result

    def _chapter_profile(
        self, chapter: _ProfileChapter, chapter_paragraphs: list[ParagraphProfile],
        chapter_sentence_words: int, chapter_dialogue_words: int, chapter_function_words: int,
    ) -> ChapterProfile:
        """Calculate chapter shares from counts before any paragraph rounding."""
        present = sum(p.present_hits for p in chapter_paragraphs)
        past = sum(p.past_hits for p in chapter_paragraphs)
        total_words = sum(p.words for p in chapter_paragraphs)
        total_sentences = sum(p.sentences for p in chapter_paragraphs)

        return ChapterProfile(
            num=chapter.num,
            title=chapter.title,
            start_line=chapter.start_line,
            end_line=chapter.end_line,
            words=total_words,
            paragraphs=len(chapter_paragraphs),
            present_hits=present,
            past_hits=past,
            dominant=self._dominant(present, past),
            flagged=sum(1 for p in chapter_paragraphs if p.is_flagged),
            asl=round(chapter_sentence_words / total_sentences, 2) if total_sentences else 0.0,
            dialog_pct=round(percent(chapter_dialogue_words, total_words), 1),
            function_word_pct=round(percent(chapter_function_words, total_words), 1),
        )

    def profile_blocks(
        self, blocks: list[dict[str, Any]], *, evidence: dict[int, ParagraphEvidence] | None = None,
        include_reader_details: bool = False, projection: QuotedProse | None = None,
        reader_sources: dict[int, ReaderEvidenceSource] | None = None,
        reader_metadata: dict[int, dict[str, Any]] | None = None,
        reader_trends: list[dict[str, int]] | None = None,
        _paragraph_hits: dict[str, tuple[int, int]] | None = None,
    ) -> tuple[list[ParagraphProfile], list[ChapterProfile]]:
        """Builds paragraph and chapter profiles from semantic blocks (with line anchors)."""
        paragraphs: list[ParagraphProfile] = []
        chapters: list[ChapterProfile] = []

        chapter: _ProfileChapter | None = None
        chapter_paragraphs: list[ParagraphProfile] = []
        chapter_sentence_words = 0
        chapter_dialogue_words = 0
        chapter_function_words = 0
        prev_dominant: str | None = None
        previous_sequence = _Sequence()
        english_priority = self._tense.english_defaults

        def close_chapter() -> None:
            if chapter is None or not chapter_paragraphs:
                return  # do not list empty chapters (e.g. an acknowledgements section still open)
            chapters.append(self._chapter_profile(
                chapter, chapter_paragraphs, chapter_sentence_words, chapter_dialogue_words, chapter_function_words,
            ))

        entries = list(self._profile_texts(blocks))
        quoted = projection or project_quotations(blocks, self.config, self.lang)
        locations = EvidenceLocations(blocks, quoted) if evidence is not None else None
        default_criterion = (
            self.thresholds.mix_min_hits == _DEFAULT_THRESHOLDS.mix_min_hits
            and self.thresholds.mix_min_ratio == _DEFAULT_THRESHOLDS.mix_min_ratio
        )
        previous_words: set[str] = set()
        for current_chapter, paragraph, raw_text in entries:
            if current_chapter is not chapter:
                close_chapter()
                previous_words.clear()
                chapter = current_chapter
                chapter_paragraphs = []
                chapter_sentence_words = 0
                chapter_dialogue_words = 0
                chapter_function_words = 0
                prev_dominant = None
                previous_sequence = _Sequence()

            clean = counting_inline_text(raw_text)
            quotation = quoted.paragraph_analysis(paragraph.start_line)
            observation = self._tense.observation(clean, quotation)

            counts = self._matcher.count(clean, quotation=quotation)
            chapter_sentence_words += counts.sentence_words
            chapter_dialogue_words += counts.dialogue
            chapter_function_words += counts.function
            words = counts.words
            # Mirror the chapter metric: a fragment without word tokens is
            # not a sentence, and a resolved auto language picks its own
            # abbreviation table.
            sentences = counts.sentences
            constructions: Constructions | None = {} if evidence is not None else None
            tense_spans = self._tense.spans(clean, observation=observation, constructions=constructions)
            present, past = len(tense_spans[0]), len(tense_spans[1])
            if _paragraph_hits is not None:
                _paragraph_hits[clean] = present, past
            if reader_trends is not None:
                row, previous_words = self._matcher.trend_counts(counts, previous_words)
                reader_trends.append(dict(row, present=present, past=past))
            dominant = self._dominant(present, past)

            mixed, minority_ratio = mixed_tense(present, past, self.thresholds)

            switch = _has_switch(prev_dominant, dominant, present, past, self.thresholds)

            severity = classify_severity(switch, mixed, min(present, past), self.thresholds)
            priority = "counts"
            if english_priority:
                sequence = _english_sequence(clean, tense_spans, quotation, grammar=observation)
                severity, priority = _english_priority(
                    severity, switch, mixed, dominant, prev_dominant, sequence, previous_sequence, self.thresholds,
                )
                previous_sequence = sequence

            dialogue_words = counts.dialogue
            dialogue_pct = (dialogue_words / words * 100.0) if words else 0.0
            function_word_pct = (
                counts.function / words * 100.0
                if words
                else 0.0
            )

            filter_density = per_mille(counts.filter, words)
            sensory_density = per_mille(counts.sensory, words)
            modal_density = per_mille(counts.modal, words)
            nominal_density = per_mille(counts.nominal, words)
            passive_density = per_mille(counts.passive, words)

            profile = ParagraphProfile(
                chapter_num=chapter.num,
                chapter_title=chapter.title,
                start_line=paragraph.start_line,
                end_line=paragraph.end_line,
                words=words,
                sentences=len(sentences),
                present_hits=present,
                past_hits=past,
                dominant=dominant,
                minority_ratio=round(minority_ratio, 3),
                mixed=mixed,
                switch=switch,
                severity=severity,
                asl=round(counts.sentence_words / len(sentences), 2) if sentences else 0.0,
                dialogue_pct=round(dialogue_pct, 1),
                function_word_pct=round(function_word_pct, 1),
                filter_density=round(filter_density, 1),
                sensory_density=round(sensory_density, 1),
                modal_density=round(modal_density, 1),
                nominal_density=round(nominal_density, 1),
                passive_density=round(passive_density, 1),
                text=paragraph.text,
                flag_min=self.thresholds.flag_min_severity,
                tense_analysis=observation,
                tense_priority=priority,
                default_mix_criterion=default_criterion,
            )
            if evidence is not None and locations is not None:
                index = len(paragraphs)
                links = locations.links(paragraph.start_line, switch, default_criterion=default_criterion)
                detail = self._matcher.evidence(
                    clean, paragraph.text, counts, tense_spans=tense_spans,
                    grammar=observation, constructions=constructions, links=links,
                    include_reader_details=include_reader_details,
                    quotation=quotation, summaries_only=reader_sources is not None, review_context=profile.is_flagged,
                )
                detail["tense"]["trigger"] = profile.tense_trigger
                if profile.tense_analysis is not None:
                    detail["tense"]["grammar"] = profile.tense_analysis
                if reader_sources is not None and reader_metadata is not None:
                    reader_sources[index] = ReaderEvidenceSource(clean, quotation, tense_spans, constructions or None, links)
                    reader_metadata[index] = reader_evidence_metadata(detail)
                    # Supplementary reports only consume these two ordered layers.
                    detail["layers"] = {key: detail["layers"][key] for key in ("asl", "sticky")}
                    del detail["tense"]
                evidence[index] = detail
            paragraphs.append(profile)
            chapter_paragraphs.append(profile)
            prev_dominant = dominant

        close_chapter()
        return paragraphs, chapters
