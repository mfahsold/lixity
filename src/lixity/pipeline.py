"""Shared, deterministic orchestration for API, CLI and workspace analysis."""

import logging
import time
from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from hashlib import sha256
from typing import Any
from unicodedata import normalize

from .analyzer import CorpusAnalyzer
from .config import (
    CUE_PATTERNS_BY_LANGUAGE,
    project_language_cues,
    project_motif_tables,
    project_signal_keywords,
)
from .corridors import evaluate_genre_corridor, pacing_corridor_observation
from .dialogue import dialogue_report
from .grammatical_tense import reuse_paragraph_syntax
from .language import ResolvedLanguage, resolve_language
from .log import get_logger, log_event
from .markdown_parser import parse_markdown_blocks, reuse_chapter_spans, split_chapters
from .models import CorpusConfig, CorpusMetrics
from .motifs import motif_report, resolve_motif_settings
from .pacing import MEDIUM_SENTENCE_MAX as PACING_MEDIUM_SENTENCE_MAX
from .pacing import pacing_report, sentence_group_intervals
from .paragraph_evidence import ParagraphEvidence, ReaderEvidenceSource, available_paragraph_layers
from .quotation_projection import QuotedProse, project_quotations
from .scenes import scene_report_for_display
from .showing import showing_report
from .style_fingerprint import (
    FingerprintThresholds,
    ParagraphLayerData,
    StyleFingerprint,
    lexical_structural_diagnostics,
    prepare_paragraph_layers,
)
from .style_profile import (
    ChapterProfile,
    ParagraphProfile,
    ParagraphProfiler,
    ParagraphText,
    ProfileThresholds,
)
from .tense import tense_method


class _ChapterProjections:
    """Lazily share exact chapter bodies inside one analysis and its reports."""

    def __init__(self, source: str, config: CorpusConfig, language: ResolvedLanguage) -> None:
        self.source = source
        self.config = config.model_copy(deep=True)
        self.language = language
        self._blocks: dict[str, list[dict[str, Any]]] = {}
        self._prose: dict[str, QuotedProse] = {}

    @cached_property
    def chapters(self) -> tuple[tuple[int, str, str], ...]:
        return tuple(split_chapters(self.source, self.config))

    def blocks(self, body: str) -> list[dict[str, Any]]:
        if body not in self._blocks:
            self._blocks[body] = parse_markdown_blocks(body, _front_matter=False, _quote_lines=True)
        return self._blocks[body]

    def prose(self, body: str) -> QuotedProse:
        if body not in self._prose:
            self._prose[body] = project_quotations(self.blocks(body), self.config, self.language)
        return self._prose[body]

    def text(self, body: str) -> str:
        return self.prose(body).text


@dataclass(frozen=True)
class DocumentAnalysis:
    metrics: CorpusMetrics
    paragraphs: list[ParagraphProfile]
    chapters: list[ChapterProfile]
    fingerprint: StyleFingerprint
    evidence: dict[int, ParagraphEvidence] | None = None
    paragraph_layers: ParagraphLayerData = field(default_factory=dict)
    paragraph_available_layers: frozenset[str] = frozenset()
    projection: QuotedProse | None = field(default=None, repr=False, compare=False)
    _chapter_projections: _ChapterProjections | None = field(default=None, repr=False, compare=False)
    _reader_navigation: dict[int, ParagraphEvidence] | None = field(default=None, repr=False, compare=False)
    reader_sources: dict[int, ReaderEvidenceSource] | None = field(default=None, repr=False, compare=False)
    reader_metadata: dict[int, dict[str, Any]] | None = field(default=None, repr=False, compare=False)
    reader_trends: list[dict[str, int]] = field(default_factory=list, repr=False, compare=False)


    @property
    def navigation_evidence(self) -> dict[int, ParagraphEvidence] | None:
        return self._reader_navigation if self._reader_navigation is not None else self.evidence


def paragraph_identity(paragraph: ParagraphProfile | ParagraphText) -> dict[str, Any]:
    """Identify the exact displayed profile text, without retaining that text."""
    return {"start_line": paragraph.start_line, "end_line": paragraph.end_line,
            "paragraph_sha256": sha256(paragraph.text.encode("utf-8")).hexdigest()}


def resolve_document_config(
    text: str, language: str = "en", *,
    project_config: Mapping[str, Any] | None = None, **overrides: Any,
) -> tuple[CorpusConfig, ResolvedLanguage]:
    """Resolve known corpus settings once; explicit language/overrides win."""
    settings = {key: value for key, value in (project_config or {}).items()
                if key in CorpusConfig.model_fields and key != "language"}
    if project_config and CUE_PATTERNS_BY_LANGUAGE in project_config:
        language = resolve_language(CorpusConfig(language=language), sample_text=text).key
        settings.update(project_language_cues(project_config[CUE_PATTERNS_BY_LANGUAGE], language))
    motif_settings = ({"motif_regexes": overrides["motif_regexes"]} if "motif_regexes" in overrides
                      else project_config or {})
    settings["motif_regexes"] = resolve_motif_settings(None, motif_settings)
    config = CorpusConfig(language=language, **(settings | overrides))
    resolved = resolve_language(config, sample_text=text)
    if "signal_keywords" not in overrides:
        signal_keywords = project_signal_keywords(project_config or {}, resolved.key, config.signal_keywords)
        if signal_keywords != config.signal_keywords:
            config = config.model_copy(update={"language": resolved.key, "signal_keywords": signal_keywords})
            resolved = resolve_language(config)
    localized = project_motif_tables(motif_settings.get("motif_regexes_by_language", {}))
    if resolved.key in localized:
        patterns = {**config.motif_regexes, **localized[resolved.key]}
        config = config.model_copy(update={"motif_regexes": patterns})
    return config.model_copy(update={"language": resolved.key}), resolved


def document_paragraph_texts(text: str, config: CorpusConfig) -> list[ParagraphText]:
    """Reuse the profile's exact displayed-text projection without style analysis."""
    return ParagraphProfiler(config, sample_text=text).text_blocks(parse_markdown_blocks(text, config))


def document_passage_evidence(
    text: str, config: CorpusConfig, start_line: int,
) -> list[tuple[ParagraphText, ParagraphEvidence]]:
    """Build exact lexical evidence using the reader's projection and matcher."""
    return ParagraphProfiler(config, sample_text=text).evidence_at_line(
        parse_markdown_blocks(text, config, _quote_lines=True), start_line,
    )


def profile_document(
    text: str, config: CorpusConfig, thresholds: FingerprintThresholds, *,
    evidence: dict[int, ParagraphEvidence] | None = None,
    include_reader_details: bool = False,
    _blocks: list[dict[str, Any]] | None = None, _projection: QuotedProse | None = None,
    _reader_sources: dict[int, ReaderEvidenceSource] | None = None,
    _reader_metadata: dict[int, dict[str, Any]] | None = None,
    _reader_trends: list[dict[str, int]] | None = None,
    _paragraph_hits: dict[str, tuple[int, int]] | None = None,
) -> tuple[list[ParagraphProfile], list[ChapterProfile]]:
    profile_thresholds = ProfileThresholds(flag_min_severity=thresholds.flag_min_severity)
    return ParagraphProfiler(config, thresholds=profile_thresholds, sample_text=text).profile_blocks(
        _blocks if _blocks is not None else parse_markdown_blocks(text, config, _quote_lines=True),
        evidence=evidence, include_reader_details=include_reader_details, projection=_projection,
        reader_sources=_reader_sources, reader_metadata=_reader_metadata, reader_trends=_reader_trends,
        _paragraph_hits=_paragraph_hits,
    )


TENSE_PREVIEW_SCHEMA = "tense-pattern-preview/1"


def preview_tense_patterns(
    text: str, config: CorpusConfig, thresholds: FingerprintThresholds, *,
    present: str | None = None, past: str | None = None,
) -> dict[str, Any]:
    """Compare two profiles of precisely the same projected manuscript in memory."""
    overrides = {field: pattern for field, pattern in (
        ("praesens_regex", present), ("praeteritum_regex", past),
    ) if pattern is not None}
    if not overrides:
        raise ValueError("A tense pattern preview requires a present or past regex")
    if config.tense_model:
        raise ValueError("Cannot preview independent tense patterns with an active tense_model")
    language = resolve_language(config, sample_text=text)
    if not language.has_tense_rules(config):
        raise ValueError("Tense preview unavailable without baseline patterns for both tenses")
    try:
        proposed = CorpusConfig.model_validate({**config.model_dump(), **overrides})
    except ValueError as exc:
        # Validation errors include the proposed expression and may include other settings.
        raise ValueError("Invalid tense regex. Check the proposed present and past patterns.") from exc
    blocks = parse_markdown_blocks(text, config, _quote_lines=True)
    projection = project_quotations(blocks, config, language)
    current_rows, current_chapters = profile_document(
        text, config, thresholds, _blocks=blocks, _projection=projection,
    )
    proposed_rows, proposed_chapters = profile_document(
        text, proposed, thresholds, _blocks=blocks, _projection=projection,
    )

    def totals(settings: CorpusConfig, chapters: list[ChapterProfile]) -> dict[str, Any]:
        return {"method": tense_method(settings), "present_hits": sum(c.present_hits for c in chapters),
                "past_hits": sum(c.past_hits for c in chapters), "flagged": sum(c.flagged for c in chapters)}

    def changes(before: Sequence[ChapterProfile | ParagraphProfile],
                after: Sequence[ChapterProfile | ParagraphProfile], *extra: str) -> dict[str, Any]:
        counts = dict.fromkeys(("present_hits", "past_hits", "dominant", "flagged", *extra), 0)
        changed = 0
        for a, b in zip(before, after, strict=True):
            differences = False
            for key in counts:
                field_name = "is_flagged" if key == "flagged" and isinstance(a, ParagraphProfile) else key
                if getattr(a, field_name) != getattr(b, field_name):
                    counts[key] += 1
                    differences = True
            changed += differences
        return {"total": len(before), "changed": changed, "by_field": counts}

    return {
        "overrides": list(overrides),
        "current": totals(config, current_chapters), "proposed": totals(proposed, proposed_chapters),
        "paragraphs": changes(current_rows, proposed_rows, "mixed", "switch", "severity"),
        "chapters": changes(current_chapters, proposed_chapters),
    }


def fingerprint_document(
    text: str,
    config: CorpusConfig,
    thresholds: FingerprintThresholds,
    metrics: CorpusMetrics | None = None,
    *, _chapter_projections: _ChapterProjections | None = None,
) -> StyleFingerprint:
    if metrics is None:
        metrics = CorpusAnalyzer(config, sample_text=text).analyze_text(text)
    fingerprint = StyleFingerprint.from_metrics(metrics, thresholds=thresholds, config=config)
    fingerprint.structural_diagnostics.update(lexical_structural_diagnostics(
        text, config, _read_chapter_text=_chapter_projections.text if _chapter_projections else None,
        _chapters=_chapter_projections.chapters if _chapter_projections else None,
    ))
    return fingerprint


logger = get_logger("pipeline")


@reuse_chapter_spans()
@reuse_paragraph_syntax()
def analyze_document(
    text: str, config: CorpusConfig, thresholds: FingerprintThresholds, *,
    include_evidence: bool = False,
    _defer_reader_evidence: bool = False,
) -> DocumentAnalysis:
    started = time.monotonic()
    log_event(logger, "pipeline_analyze", level=logging.DEBUG, stage="start", language=config.language, chars=len(text))
    try:
        blocks = parse_markdown_blocks(text, config, _quote_lines=True)
        analyzer = CorpusAnalyzer(config, sample_text=text)
        projection = project_quotations(blocks, config, analyzer.lang)
        chapter_projections = _ChapterProjections(text, config, analyzer.lang)
        paragraph_hits: dict[str, tuple[int, int]] | None = {} if analyzer.reusable_paragraph_tense else None
        reader_sources: dict[int, ReaderEvidenceSource] | None = {} if _defer_reader_evidence else None
        reader_metadata: dict[int, dict[str, Any]] | None = {} if _defer_reader_evidence else None
        evidence: dict[int, ParagraphEvidence] | None = {} if include_evidence or _defer_reader_evidence else None
        trends: list[dict[str, int]] = []
        paragraphs, chapters = profile_document(
            text, config, thresholds, evidence=evidence, include_reader_details=include_evidence or _defer_reader_evidence,
            _blocks=blocks, _projection=projection, _reader_sources=reader_sources, _reader_metadata=reader_metadata,
            _reader_trends=trends if evidence is not None else None,
            _paragraph_hits=paragraph_hits,
        )
        metrics = analyzer.analyze_text(
            text, projection=projection, _read_chapter=chapter_projections.prose, _paragraph_hits=paragraph_hits,
        )
        fingerprint = fingerprint_document(
            text, config, thresholds, metrics, _chapter_projections=chapter_projections,
        )
        available_layers = available_paragraph_layers(analyzer.lang, config=config)
        paragraph_layers = prepare_paragraph_layers(paragraphs, available_layers=available_layers)
        duration_ms = int((time.monotonic() - started) * 1000)
        log_event(
            logger, "pipeline_analyze", level=logging.DEBUG, stage="completed",
            chapters=len(chapters), paragraphs=len(paragraphs),
            words=metrics.raw_words, duration_ms=duration_ms,
        )
        return DocumentAnalysis(
            metrics, paragraphs, chapters, fingerprint, None if _defer_reader_evidence else evidence,
            paragraph_layers, available_layers, projection, chapter_projections,
            evidence if _defer_reader_evidence else None, reader_sources, reader_metadata, trends,
        )
    except Exception as exc:
        duration_ms = int((time.monotonic() - started) * 1000)
        log_event(logger, "pipeline_analyze", stage="failed", error=type(exc).__name__, duration_ms=duration_ms)
        raise


def _attach_sticky_locations(
    pacing_dict: dict[str, Any], sentence_keys: Sequence[str | None], analysis: DocumentAnalysis,
) -> None:
    """Link unique full sentences when both measured scopes agree."""
    if analysis.navigation_evidence is None or not sentence_keys:
        return
    candidates: dict[tuple[int, str, int, int], list[tuple[int, int, int]]] = defaultdict(list)
    for idx, paragraph in enumerate(analysis.paragraphs):
        ev = analysis.navigation_evidence.get(idx)
        sticky_layer = ev["layers"].get("sticky") if ev else None
        if not sticky_layer:
            continue
        for span_idx, span in enumerate(sticky_layer.get("spans", [])):
            words = span.get("words")
            function_words = span.get("function_words")
            if words is None or function_words is None:
                continue
            quote = paragraph.text[span["start"]:span["end"]].strip()
            # Pacing hashes the NFC counting text; the reader keeps source codepoints.
            digest = sha256(normalize("NFC", quote).encode("utf-8")).hexdigest()
            identity = (paragraph.chapter_num, digest, words, function_words)
            candidates[identity].append((idx, paragraph.start_line, span_idx))
    sticky_items = [dict(item) for item in pacing_dict["sticky_items"]]
    for item, key in zip(sticky_items, sentence_keys, strict=True):
        if key is None:
            continue
        matches = candidates.get((item["chapter_num"], key, item["words"], item["glue_words"]), [])
        if len(matches) == 1:
            idx, start_line, span_idx = matches[0]
            item.update(paragraph_id=f"p-{idx}", start_line=start_line, span_index=span_idx)
    pacing_dict["sticky_items"] = sticky_items


def _collect_sentence_group_matches(
    analysis: DocumentAnalysis,
    keys: Sequence[str],
    bounds: Sequence[int] | None,
) -> dict[str, list[dict[str, Any]]]:
    if analysis.navigation_evidence is None:
        return {}
    intervals = sentence_group_intervals(bounds)
    if len(intervals) != len(keys):
        return {key: [] for key in keys}
    buckets: dict[str, list[dict[str, Any]]] = {key: [] for key in keys}
    for idx in range(len(analysis.paragraphs)):
        ev = analysis.navigation_evidence.get(idx)
        asl_layer = ev["layers"].get("asl") if ev else None
        if not asl_layer:
            continue
        p_id = f"p-{idx}"
        for span_idx, span in enumerate(asl_layer.get("spans", [])):
            words = span.get("words")
            if not isinstance(words, int):
                continue
            for key, interval in zip(keys, intervals, strict=True):
                if interval is None:
                    continue
                min_w, max_w = interval
                if words >= min_w and (max_w is None or words <= max_w):
                    buckets[key].append({"paragraph_id": p_id, "span_index": span_idx})
                    break
    return buckets


def _attach_sentence_group_locations(
    pacing_dict: dict[str, Any],
    config: CorpusConfig,
    analysis: DocumentAnalysis,
) -> None:
    """Precompute sentence-length jump targets when paragraph evidence is present."""
    if analysis.navigation_evidence is None:
        return
    rhythm_bounds = (config.short_sentence_max, PACING_MEDIUM_SENTENCE_MAX)
    dist_bounds = getattr(analysis.metrics.sentence_dist, "_word_bounds", None)
    if dist_bounds is None:
        dist_bounds = (
            config.short_sentence_max,
            config.medium_sentence_max,
            config.long_sentence_max,
        )
    pacing_dict["sentence_group_matches"] = {
        "rhythm": _collect_sentence_group_matches(
            analysis, ("short", "medium", "long"), rhythm_bounds
        ),
        "distribution": _collect_sentence_group_matches(
            analysis, ("short", "medium", "long", "very_long"), dist_bounds
        ),
    }


REPORT_PART_NAMES = frozenset({"dialogue", "pacing", "motifs", "showing", "scenes", "genre_corridor"})
ALL_SUPPLEMENTARY_REPORT_PARTS: tuple[str, ...] = (
    "dialogue",
    "pacing",
    "motifs",
    "showing",
    "scenes",
    "genre_corridor",
)


def report_parts(
    text: str,
    config: CorpusConfig,
    analysis: DocumentAnalysis,
    *,
    include: Collection[str],
    scene_settings: Any = None,
    genre_corridor: str | None = None,
    pov_by_chapter: Mapping[int, Sequence[str]] | None = None,
    include_motif_locations: bool | None = None,
) -> dict[str, Any]:
    """Assemble selected supplementary report parts from one analyzed manuscript.

    Callers select the subset they need via ``include`` (from ``dialogue``,
    ``pacing``, ``motifs``, ``showing``, ``scenes``, ``genre_corridor``).
    Shared quotation projection and premeasured chapter metrics are reused
    across all selected parts. No project settings are read.
    """
    selected = frozenset(include)
    unknown = selected - REPORT_PART_NAMES
    if unknown:
        raise ValueError(f"Unknown report parts: {', '.join(sorted(unknown))}")

    resolved = resolve_language(config, sample_text=text)
    effective_genre = genre_corridor or config.genre_corridor
    need_corridor = "genre_corridor" in selected and bool(effective_genre)
    chapter_projections = analysis._chapter_projections
    if chapter_projections is None or chapter_projections.source != text or chapter_projections.config != config:
        chapter_projections = _ChapterProjections(text, config, resolved)
    chapters = (chapter_projections.chapters
                if need_corridor or selected.intersection(("dialogue", "pacing", "motifs", "scenes")) else None)
    read_prose = chapter_projections.prose

    reports: dict[str, Any] = {}

    if "dialogue" in selected:
        reports["dialogue"] = dialogue_report(text, config, _read_prose=read_prose, _chapters=chapters).to_display_dict(config)

    pacing_obj = None
    if "pacing" in selected or need_corridor:
        pacing_obj = pacing_report(
            text, config, _include_sticky_identity=analysis.navigation_evidence is not None,
            _read_prose=read_prose, _chapters=chapters,
        )
    if "pacing" in selected and pacing_obj is not None:
        pacing_dict = pacing_obj.to_dict()
        pacing_dict["rhythm_word_bounds"] = (config.short_sentence_max, PACING_MEDIUM_SENTENCE_MAX)
        pacing_dict["hook_short_sentence"] = config.hook_short_sentence
        pacing_dict["monotony_min_run"] = config.monotony_min_run
        pacing_dict["sticky_rule"] = {
            "min_words": config.sticky_min_words,
            "min_pct": config.sticky_glue_pct,
        }
        _attach_sticky_locations(pacing_dict, pacing_obj._sticky_sentence_keys, analysis)
        _attach_sentence_group_locations(pacing_dict, config, analysis)
        reports["pacing"] = pacing_dict

    if "motifs" in selected:
        with_locations = analysis.navigation_evidence is not None if include_motif_locations is None else include_motif_locations
        reports["motifs"] = motif_report(
            text,
            config=config,
            _paragraphs=analysis.paragraphs if with_locations else None,
            _projection=analysis.projection,
            _chapters=chapters,
            _read_chapter_blocks=chapter_projections.blocks,
        ).to_display_dict()

    if "showing" in selected:
        reports["showing"] = showing_report(text, config, metrics=analysis.metrics).to_dict()

    if "scenes" in selected:
        reports["scenes"] = scene_report_for_display(
            text,
            config,
            scene_settings,
            premeasured_chapters=analysis.metrics.chapters,
            pov_by_chapter=pov_by_chapter,
            _read_prose=read_prose, _chapters=chapters,
        )

    if need_corridor and pacing_obj is not None and effective_genre:
        reports["genre_corridor"] = evaluate_genre_corridor(
            effective_genre, pacing_corridor_observation(pacing_obj)
        )

    return reports


@reuse_chapter_spans()
def supplementary_reports(
    text: str, config: CorpusConfig, analysis: DocumentAnalysis, *,
    scene_settings: Any = None,
    genre_corridor: str | None = None,
    pov_by_chapter: Mapping[int, Sequence[str]] | None = None,
) -> dict[str, Any]:
    """Prepare the full workspace's optional reports from the same manuscript.

    Reuse measurements from exactly this text/config; explicitly split scenes
    still require their own measurements. Character error policies and reader
    document construction remain with the caller. No project settings are read.
    """
    return report_parts(
        text,
        config,
        analysis,
        include=ALL_SUPPLEMENTARY_REPORT_PARTS,
        scene_settings=scene_settings,
        genre_corridor=genre_corridor,
        pov_by_chapter=pov_by_chapter,
    )
