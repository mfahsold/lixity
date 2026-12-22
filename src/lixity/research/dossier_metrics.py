"""Read-only projections of manuscript measurements in authored dossiers."""

import re
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

from ..analyzer import CorpusAnalyzer
from ..config import read_explicit_project_config
from ..format import num
from ..io import FileUtils
from ..manuscript_editing import MAX_TEXT_BYTES
from ..manuscript_editions import edition_settings
from ..models import CorpusMetrics
from ..pipeline import resolve_document_config
from ..project_structure import MAX_CONFIG_BYTES
from ..workspace import configured_manuscript
from ..workspace_labels import workspace_labels_for
from .images import markdown_code_mask
from .manuscript import resolve_project_manuscript_path
from .repository import Repository

_BLOCK = re.compile(
    r"^ {0,3}<!-- lixity:metrics (corpus_summary|chapter_table) -->[ \t]*\r?$",
    re.MULTILINE,
)
_MEASUREMENT_CACHE_LIMIT = 4
_MEASUREMENTS: OrderedDict[tuple[Path, Path, str, str], CorpusMetrics] = OrderedDict()
_MEASUREMENT_LOCK = Lock()


@dataclass(frozen=True)
class DossierMetricsSource:
    """The selected manuscript and any explicit analysis language."""

    manuscript: str | Path | None = None
    language: str | None = None


def _measure(
    repository: Repository, source: DossierMetricsSource,
) -> tuple[CorpusMetrics, str] | None:
    settings = read_explicit_project_config(repository.root, maximum_bytes=MAX_CONFIG_BYTES)
    selected = source.manuscript or configured_manuscript(repository.root, project_config=settings)
    if selected is None:
        return None
    path, _ = resolve_project_manuscript_path(repository, selected)
    resolved = repository.safe(path.resolve())
    text, checksum = FileUtils.read_source_snapshot(str(resolved), maximum=MAX_TEXT_BYTES)
    settings = edition_settings(path, settings, root=repository.root)
    config, language = resolve_document_config(
        text, source.language or settings.get("language", "en"), project_config=settings,
    )
    key = repository.root, resolved, checksum, config.model_dump_json()
    with _MEASUREMENT_LOCK:
        cached = _MEASUREMENTS.get(key)
        if cached is not None:
            _MEASUREMENTS.move_to_end(key)
            return cached, language.key

    metrics = CorpusAnalyzer(config, sample_text=text).analyze_text(text)
    # Keep only aggregates. Every read verifies the saved source and effective
    # settings before consulting the cache, even when the archive is unchanged.
    with _MEASUREMENT_LOCK:
        _MEASUREMENTS[key] = metrics
        _MEASUREMENTS.move_to_end(key)
        if len(_MEASUREMENTS) > _MEASUREMENT_CACHE_LIMIT:
            _MEASUREMENTS.popitem(last=False)
    return metrics, language.key


def _reports(metrics: CorpusMetrics, language: str, analysis_language: str) -> dict[str, str]:
    labels = workspace_labels_for(language)
    words = labels["research_ground_words"]
    sentences = labels["evidence_sentence_unit"]
    asl = labels["trace_asl"]
    dialogue = labels["analysis_dialogue_share"] + " (%)"
    heading = f"**{labels['reading_text_analysis']} · {labels['research_ground_manuscript']} ({analysis_language})**"

    def rate(value: float, denominator: int) -> str:
        return num(value, language, 2) if denominator else "—"

    summary = [
        heading, "",
        f"- {words}: {num(metrics.clean_words, language, 0)}",
        f"- {sentences}: {num(metrics.total_sentences, language, 0)}",
        f"- {asl}: {rate(metrics.asl, metrics.total_sentences)}",
        f"- {dialogue}: {rate(metrics.dialog_ratio, metrics.tokens)}",
        f"- LIX: {rate(metrics.lix, metrics.total_sentences)}",
    ]
    chapter_table = [
        heading, "",
        f"| {labels['research_chapter']} | {words} | {sentences} | {asl} | {dialogue} |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    chapter_table.extend(
        f"| {num(chapter.num, language, 0)} | {num(chapter.words, language, 0)} | "
        f"{num(chapter.sentences, language, 0)} | {rate(chapter.asl, chapter.sentences)} | "
        f"{rate(chapter.dialog_pct, chapter.words)} |"
        for chapter in metrics.chapters
    )
    if not metrics.chapters:
        chapter_table = [heading, "", f"> {labels['metric_context_missing']}"]
    return {"corpus_summary": "\n".join(summary), "chapter_table": "\n".join(chapter_table)}


def render_dossier_metrics(
    repository: Repository, body: str, language: str, source: DossierMetricsSource,
) -> str:
    """Expand only standalone, authored markers and measure only once per view."""
    if "<!-- lixity:metrics " not in body:
        return body
    blocks = list(_BLOCK.finditer(markdown_code_mask(body)))
    if not blocks:
        return body
    labels = workspace_labels_for(language)
    fallback = labels["research_timeline_source_unavailable"]
    reports: dict[str, str] = {}
    try:
        result = _measure(repository, source)
        if result is not None:
            reports = _reports(result[0], language, result[1])
    except (OSError, ValueError):
        fallback = labels["editor_compare_metrics_unavailable"]
    parts: list[str] = []
    cursor = 0
    for block in blocks:
        parts.extend((body[cursor:block.start()], "\n" + reports.get(block[1], f"> {fallback}") + "\n"))
        cursor = block.end()
    return "".join((*parts, body[cursor:]))
