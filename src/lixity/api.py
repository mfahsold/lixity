"""lixity.api – Programmatic API facade for scripts, agents and integrations.

Provides deterministic analysis with explicit language and threshold settings;
pass project settings when several projects are involved. Analysis JSON carries
its schema version in ``meta``. ``inspect_project`` is a separate metadata-only
filesystem observation with its own top-level schema version. Interface
contracts live in ``docs/AGENTS.md``; interpretation limits in ``docs/METHODS.md``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from . import __version__
from .analyzer import CorpusAnalyzer
from .config import configuration_metadata, resolve_thresholds
from .language import LANGUAGE_PROFILES
from .models import SCHEMA_VERSION
from .pipeline import (
    TENSE_PREVIEW_SCHEMA,
    analyze_document,
    fingerprint_document,
    profile_document,
    report_parts,
    resolve_document_config,
)
from .project_structure import PROJECT_STRUCTURE_SCHEMA
from .project_structure import inspect_project as inspect_project
from .status import ABOUT_SECTIONS, LAYER_FEATURES, SCHEMA_VERSION_STYLE
from .style_fingerprint import FingerprintThresholds as FingerprintThresholds
from .ui import render_analysis
from .ui.manuscript_document import reader_blocks
from .ui.render_contracts import DashboardContent

PROFILE_KEYS = tuple(LANGUAGE_PROFILES)


def _meta(language_key: str) -> dict[str, Any]:
    return {
        "tool": "lixity",
        "version": __version__,
        "schema_version": SCHEMA_VERSION,
        "language": language_key,
    }


def analyze(text: str, language: str = "en", **config_overrides: Any) -> dict[str, Any]:
    """
    Corpus analysis: words, sentences, ASL, TTR, Guiraud R, Yule's K, Flesch,
    LIX, dialogue, punctuation, sentence-length architecture, chapters and
    the self-calibrating style features per chapter (incl. standard errors).

    Returns a JSON-safe dict: ``{"meta": {...}, "metrics": {...}}``.
    """
    config, resolved = resolve_document_config(text, language, **config_overrides)
    metrics = CorpusAnalyzer(config, sample_text=text).analyze_text(text)
    return {"meta": _meta(resolved.key), "metrics": metrics.model_dump()}


def profile(
    text: str,
    language: str = "en",
    flag_min_severity: int | None = None,
    project_config: Mapping[str, Any] | None = None,
    **config_overrides: Any,
) -> dict[str, Any]:
    """
    Paragraph-accurate tense and style profiles with line anchors
    (dominant tense, switch/mix severity, ASL, dialogue, function words,
    perception filters, modals, nominalisations, passive).

    ``flag_min_severity`` (1|2|3) floors the paragraph flag cut; ``None``
    resolves from project config / code default (same as the style passport).

    Returns a JSON-safe dict: ``{"meta": {...}, "chapters": [...], "paragraphs": [...]}``.
    """
    config, resolved = resolve_document_config(text, language, project_config=project_config, **config_overrides)
    fp_thresholds = resolve_thresholds(flag_min_severity=flag_min_severity, project_config=project_config)
    paragraphs, chapters = profile_document(text, config, fp_thresholds)
    return {
        "meta": _meta(resolved.key),
        "chapters": [c.__dict__ for c in chapters],
        "paragraphs": [p.public_fields() for p in paragraphs],
    }


def fingerprint(
    text: str,
    language: str = "en",
    z_mild: float | None = None,
    z_strong: float | None = None,
    fdr_q: float | None = None,
    fdr_method: str | None = None,
    dim_score_threshold: float | None = None,
    flag_min_severity: int | None = None,
    min_chapters: int | None = None,
    project_config: Mapping[str, Any] | None = None,
    **config_overrides: Any,
) -> dict[str, Any]:
    """
    Self-calibrated style fingerprint (style reference): house-style bands
    (median ± 2 sigma) per feature, noise-adjusted deviations (z*), nominal
    Benjamini-Hochberg/Yekutieli selections, normal-reference expected hits,
    effect bands (Cliff's δ), baseline dependence diagnostics, exploratory
    style dimensions (standardized midrank PCA on complete chapters), their
    ``dimension_diagnostics`` support/availability metadata and redundant
    feature pairs.

    Thresholds are injectable. ``None`` resolves from project settings, then
    ``FingerprintThresholds`` defaults. ``project_config={}`` disables
    implicit threshold discovery; a mapping supplies thresholds and known corpus settings.
    Language and corpus options remain explicit arguments. Returns the style
    reference dict (see docs/AGENTS.md).

    In addition to the metrics-derived structural block, the passport carries
    token-level ``structural_diagnostics.cooccurrence`` / ``.keyness`` computed
    from ``text`` (Dunning G² early vs late half, approximate degree-tail fit).
    """
    config, _resolved = resolve_document_config(text, language, project_config=project_config, **config_overrides)
    thresholds = resolve_thresholds(
        z_mild,
        z_strong,
        fdr_q,
        fdr_method=fdr_method,
        dim_score_threshold=dim_score_threshold,
        flag_min_severity=flag_min_severity,
        min_chapters=min_chapters,
        project_config=project_config,
    )
    return fingerprint_document(text, config, thresholds).passport()


def passport(
    text: str,
    language: str = "en",
    z_mild: float | None = None,
    z_strong: float | None = None,
    fdr_q: float | None = None,
    **config_overrides: Any,
) -> dict[str, Any]:
    """
    Alias of :func:`fingerprint` – the style passport as structured data.
    """
    return fingerprint(
        text,
        language=language,
        z_mild=z_mild,
        z_strong=z_strong,
        fdr_q=fdr_q,
        **config_overrides,
    )


def dialogue(text: str, language: str = "en", **config_overrides: Any) -> dict[str, Any]:
    """
    Dialogue and interaction structure: turns (quoted segments), turn lengths
    (mean/median/longest), turns per 1,000 words, dialogue paragraph share and
    the per-chapter turn structure. Heuristic: quoted speech via the language
    profile, no speaker attribution.

    Returns ``{"meta": {...}, "dialogue": {...}}``.
    """
    config, resolved = resolve_document_config(text, language, **config_overrides)
    from .dialogue import dialogue_report

    return {
        "meta": _meta(resolved.key),
        "dialogue": dialogue_report(text, config).to_dict(),
    }


def characters(
    text: str,
    names: Mapping[str, str] | Sequence[str] | None = None,
    language: str = "en",
    *, project_config: Mapping[str, Any] | None = None,
    **config_overrides: Any,
) -> dict[str, Any]:
    """
    Curated name mentions, with separately declared POV from explicit project settings.

    ``names`` is a sequence of display names or a mapping
    ``pattern -> display name`` (aliases), e.g. ``{"Matthias|Matze": "Matthias"}``.
    Omitted names use only explicit ``project_config`` profiles or legacy names;
    an explicit empty selection still raises. Name matches do not infer scene presence.
    Returns ``{"meta": {...}, "chapters": n, "figures": [...]}``.
    Raises ``ValueError`` when ``names`` is empty (no NER — names required).
    """
    from .characters import presence_report, resolve_character_settings

    selection = resolve_character_settings(names, project_config or {})
    if not selection.names:
        raise ValueError(
            "characters requires at least one name or alias pattern "
            "(no NER — the caller supplies the names)"
        )
    config, resolved = resolve_document_config(text, language, project_config=project_config, **config_overrides)

    report = presence_report(text, selection.names, config, declared_pov=selection.declared_pov)
    return {"meta": _meta(resolved.key), **report}


def pacing(
    text: str,
    language: str = "en",
    genre: str | None = None,
    **config_overrides: Any,
) -> dict[str, Any]:
    """
    Scene structure, pacing signals and chapter hooks: explicit scene breaks
    (``---``, ``* * *``), per-scene tempo proxies (ASL, staccato, dialogue,
    sticky sentences, entry/exit hook types), the closing sentence of each
    chapter and its documented 0–3 hook score, plus optional non-prescriptive
    genre reference corridor orientation when ``genre`` is supplied.

    When the text has no explicit dividers, ``explicit_scene_breaks`` is 0 and
    ``scenes_are_chapters`` is true (each chapter is one scene).

    Returns ``{"meta": {...}, "pacing": {...}}`` (and ``"genre_corridor"`` when requested).
    """
    config, resolved = resolve_document_config(text, language, **config_overrides)
    from .corridors import evaluate_genre_corridor, pacing_corridor_observation
    from .pacing import pacing_report

    report = pacing_report(text, config)
    payload: dict[str, Any] = {"meta": _meta(resolved.key), "pacing": report.to_dict()}
    effective_genre = genre or config.genre_corridor
    if effective_genre:
        payload["genre_corridor"] = evaluate_genre_corridor(
            effective_genre, pacing_corridor_observation(report)
        )
    return payload


def corridors(
    text: str | None = None,
    genre: str | None = None,
    language: str = "en",
    **config_overrides: Any,
) -> dict[str, Any]:
    """List optional non-prescriptive genre reference corridors and optionally evaluate text."""
    from .corridors import (
        evaluate_genre_corridor,
        list_genre_corridors,
        pacing_corridor_observation,
    )
    from .pacing import pacing_report

    result: dict[str, Any] = {
        "meta": _meta(language),
        "corridors": list_genre_corridors(),
    }
    if text is not None and genre is not None:
        config, resolved = resolve_document_config(text, language, **config_overrides)
        result["meta"] = _meta(resolved.key)
        report = pacing_report(text, config)
        result["genre_corridor"] = evaluate_genre_corridor(
            genre, pacing_corridor_observation(report)
        )
    return result


def scenes(
    text: str, language: str = "en", *,
    project_config: Mapping[str, Any] | None = None, **config_overrides: Any,
) -> dict[str, Any]:
    """Scene features, author targets and explicit manuscript-only registers.

    Settings are explicit; omitted project_config does not discover a project.
    This additive scene envelope has schema version 1; existing analyze/profile
    and style passports retain their contracts.
    """
    from .scenes import scene_report

    config, resolved = resolve_document_config(text, language, project_config=project_config, **config_overrides)
    return {"meta": {**_meta(resolved.key), "schema_version": 1},
            "scenes": scene_report(text, config, (project_config or {}).get("scene_analysis"))}


def motifs(
    text: str,
    motifs: Mapping[str, str] | None = None,
    language: str = "en",
    phrase_size: int = 3,
    **config_overrides: Any,
) -> dict[str, Any]:
    r"""
    Motif tracking and repetition analysis: per-motif presence (mentions,
    density, chapter span, longest gap) plus generic repetition signals —
    the most frequent content words and repeated n-grams (default 3-grams,
    at least 3 occurrences) with their chapter spread.

    ``motifs`` maps a display name to a regular expression
    (``{"Wut": r"\b(Wut|wütend\w*)\b"}``). An explicit mapping, including
    ``{}``, replaces configured motifs; omission inherits the resolved
    ``motif_regexes`` and compatible legacy ``motifs`` project tables.
    Returns ``{"meta", "motifs", "top_words",
    "repeated_phrases", "echoes", "chapters"}``. Echoes use the default local
    window. When the result limit omits eligible rows, ``meta.echoes_omitted``
    reports how many. Configurable echo controls belong to ``motifs.motif_report``.
    """
    if motifs is not None:
        config_overrides = {**config_overrides, "motif_regexes": motifs}
    config, resolved = resolve_document_config(text, language, **config_overrides)
    from .motifs import motif_report

    report = motif_report(text, motifs, config, phrase_size=phrase_size)
    meta = _meta(resolved.key)
    if report.echoes_omitted:
        meta["echoes_omitted"] = report.echoes_omitted
    return {"meta": meta, **report.to_dict()}


def showing(text: str, language: str = "en", **config_overrides: Any) -> dict[str, Any]:
    """
    Compare manuscript-relative cue groups: perception/thought, modal, passive
    and noun-ending patterns versus quoted-word and short-sentence shares.
    ``tell_z`` and ``show_z`` retain their public identities; the difference is
    ``show_z − tell_z``. Rankings order that difference, not validated narrative
    distance or showing/telling. See METHODS.md for scaling and support limits.

    Returns ``{"meta": {...}, "showing": {...}}``.
    """
    config, resolved = resolve_document_config(text, language, **config_overrides)
    from .showing import showing_report

    return {"meta": _meta(resolved.key), "showing": showing_report(text, config).to_dict()}


def dashboard(
    text: str,
    language: str = "en",
    title: str = "Manuscript",
    z_mild: float | None = None,
    z_strong: float | None = None,
    fdr_q: float | None = None,
    fdr_method: str | None = None,
    dim_score_threshold: float | None = None,
    flag_min_severity: int | None = None,
    min_chapters: int | None = None,
    project_config: Mapping[str, Any] | None = None,
    names: Mapping[str, str] | Sequence[str] | None = None,
    **config_overrides: Any,
) -> str:
    """
    Renders the complete single-file HTML dashboard (self-contained, no CDN,
    deterministic). Returns the HTML document as a string.

    ``project_config`` supplies thresholds, known corpus settings, character profiles and scene registers; ``{}`` uses code
    defaults without reading the current directory. Other optional structure
    panels and server controls require the lower-level renderer and an adapter.
    """
    config, resolved = resolve_document_config(text, language, project_config=project_config, **config_overrides)
    thresholds = resolve_thresholds(
        z_mild,
        z_strong,
        fdr_q,
        fdr_method=fdr_method,
        dim_score_threshold=dim_score_threshold,
        flag_min_severity=flag_min_severity,
        min_chapters=min_chapters,
        project_config=project_config,
    )
    analysis = analyze_document(text, config, thresholds)
    from .characters import reader_character_report, resolve_character_settings
    from .markers import list_markers

    marker_items = list_markers(text)
    selection = resolve_character_settings(names, project_config or {})
    selected_parts = ("motifs", "scenes") if config.motif_regexes else ("scenes",)
    parts = report_parts(
        text,
        config,
        analysis,
        include=selected_parts,
        scene_settings=(project_config or {}).get("scene_analysis"),
        include_motif_locations=True,
    )
    return render_analysis(
        analysis,
        resolved,
        title=title,
        flag_min_severity=thresholds.flag_min_severity,
        content=DashboardContent(
            reader_document=reader_blocks(text, config, analysis.paragraphs),
            motifs=parts.get("motifs"),
            scenes=parts.get("scenes"),
            markers=marker_items if marker_items else None,
            characters=reader_character_report(text, selection, config, analysis.paragraphs),
        ),
    )


def _profile_contract() -> dict[str, Any]:
    """Describe the mutually exclusive output shapes of the profile command."""
    return {
        "name": "profile",
        "purpose": "paragraph tense/style estimates for supported body/list blocks",
        "output": "json",
        "schema_version": SCHEMA_VERSION,
        "tense_pattern_preview": {
            "flags": ["--preview-present-regex", "--preview-past-regex"],
            "output": "json", "schema_version": TENSE_PREVIEW_SCHEMA,
        },
        "layer_projection": {
            "flag": "--layer", "choices": list(LAYER_FEATURES),
            "output": "text|json", "schema_version": "paragraph-layer/1",
            "only_notable_flag": "--only-notable", "only_notable_requires": "--layer",
            "evidence_flag": "--evidence", "evidence_requires": "--layer",
            "evidence_schema_version": "paragraph-layer-evidence/1",
            "span_schema_version": "paragraph-evidence/1", "offset_unit": "unicode_codepoint",
            "reference_scope": "all_measurable_paragraphs_within_each_chapter",
        },
    }


def about(*, section: str | None = None) -> dict[str, Any]:
    """Installed metadata and configuration schemas, without project values."""
    from .diagnostics import DOCTOR_SCHEMA
    from .diversity import HD_D_DRAW_SIZE, MIN_TOKENS_LD
    from .excerpt import EXCERPT_SCHEMA, SELECTION_KINDS
    from .research._cli_parser import command_metadata
    from .research.models import ENTITY, Manifest
    from .site_contracts import (
        DATA_SCHEMA,
        SITE_ANALYSIS_SCHEMA,
        SITE_AUDIO_SCHEMA,
        SITE_SCHEMA,
        SiteExportOptions,
    )
    from .style_fingerprint import (
        FEATURES,
        MIN_COMPARABLE_SENTENCES,
        MIN_COMPARABLE_WORDS,
        N_DIMENSIONS,
        REDUNDANCY_RHO,
    )

    if section is not None and section not in ABOUT_SECTIONS:
        raise ValueError("Choose an installed metadata section: " + ", ".join(ABOUT_SECTIONS))
    defaults = FingerprintThresholds()
    record_versions: set[str] = set()
    for definition in ENTITY.json_schema().get("$defs", {}).values():
        version = definition.get("properties", {}).get("schema_version", {})
        record_versions.update(version.get("enum", []))
        if "const" in version:
            record_versions.add(version["const"])
    data = {
        "meta": _meta("generic"),
        "languages": PROFILE_KEYS,
        "configuration": configuration_metadata(),
        "features": [
            {"field": f, "label_key": label_key, "unit": u} for f, label_key, u in FEATURES
        ],
        "heuristics": {
            "z_mild": defaults.z_mild,
            "z_strong": defaults.z_strong,
            "fdr_q": defaults.fdr_q,
            "fdr_method": defaults.fdr_method,
            "flag_min_severity": defaults.flag_min_severity,
            "min_chapters": defaults.min_chapters,
            "n_dimensions": N_DIMENSIONS,
            "dim_score_threshold": defaults.dim_score_threshold,
            "redundancy_rho": REDUNDANCY_RHO,
            "hd_d_samples": 0,
            "hd_d_sample_size": HD_D_DRAW_SIZE,
            "hd_d_method": "hypergeometric_expected_ttr",
            "hd_d_min_tokens": MIN_TOKENS_LD,
            "min_comparable_words": MIN_COMPARABLE_WORDS,
            "min_comparable_sentences": MIN_COMPARABLE_SENTENCES,
        },
        "commands": [
            {
                "name": "scenes", "purpose": "scene features, explicit register references and author targets",
                "output": "text|json", "schema_version": 1,
            },
            {
                "name": "analysis-review",
                "purpose": "project-local author decisions over exact tense observations; no manuscript edits",
                "output": "text|json",
                "schema_version": "lixity-analysis-review/1",
            },
            {
                "name": "analyze",
                "purpose": "corpus metrics and per-chapter style features",
                "output": "text|json",
                "schema_version": SCHEMA_VERSION,
            },
            _profile_contract(),
            {
                "name": "excerpt",
                "purpose": "exact manuscript excerpt with spans, context and separate marks",
                "output": "text|json|markdown|html",
                "schema_version": EXCERPT_SCHEMA,
                "offset_unit": "unicode_codepoint",
                "selection_kinds": list(SELECTION_KINDS),
            },
            {
                "name": "dialogue",
                "purpose": "dialogue turn structure, short/long turn cadence and dialogue-vs-narration ASL contrast",
                "output": "text|json",
                "schema_version": SCHEMA_VERSION,
            },
            {
                "name": "characters",
                "purpose": "curated name mentions per chapter and separate author-declared POV",
                "output": "text|json",
                "schema_version": SCHEMA_VERSION,
            },
            {
                "name": "pacing",
                "purpose": "scene structure, sentence-length signals, paragraph-local cohesion and chapter-ending cues",
                "output": "text|json",
                "schema_version": SCHEMA_VERSION,
            },
            {
                "name": "motifs",
                "purpose": "motif presence, repetition and local phrase echoes (content words, n-grams)",
                "output": "text|json",
                "schema_version": SCHEMA_VERSION,
            },
            {
                "name": "showing",
                "purpose": "word-pattern versus quotation/short-sentence signal groups (self-calibrating)",
                "output": "text|json",
                "schema_version": SCHEMA_VERSION,
            },
            {
                "name": "style",
                "purpose": (
                    "self-calibrating style reference (bands, z*, FDR, dimensions, "
                    "structural diagnostics incl. distribution shift, co-occurrence fitness, keyness)"
                ),
                "output": "text|json",
                "schema_version": SCHEMA_VERSION_STYLE,
            },
            {
                "name": "dashboard",
                "purpose": "single-file HTML dashboard; optional panels depend on supplied analyses",
                "output": "html",
            },
            {
                "name": "export-site",
                "purpose": "static read-only project website with explicitly included research and source files",
                "output": "directory|json",
                "schema_version": SITE_SCHEMA,
                "additional_schema_versions": [SITE_ANALYSIS_SCHEMA, SITE_AUDIO_SCHEMA],
                "preflight_schema_version": "lixity-site-preflight/1",
                "preflight_error_schema_version": "lixity-site-preflight-error/1",
                "data_schema_version": DATA_SCHEMA,
                "scope_schema": SiteExportOptions.model_json_schema(),
            },
            {
                "name": "pdf",
                "purpose": "PDF analysis report, editorial copy, A5 reading copy, 30x60 sheet or neutral A4 document",
                "output": "pdf",
            },
            {
                "name": "read-aloud",
                "purpose": "render explicit project direction through configured speech providers, or export without synthesis",
                "output": "audio",
                "export_formats": ["lixity-speech-plan/1", "lixity-speech-plan/2", "lixity-speech-plan/3", "lixity-audio-timeline/1", "lixity-audio-timeline/2", "lixity-audio-timeline/3", "ssml-1.0"],
            },
            {
                "name": "audio-export-plan", "purpose": "export source-bound direction without synthesis or reference recordings",
                "output": "json-or-ssml", "schema_version": "lixity-audio-timeline/1",
                "schema_versions": ["lixity-audio-timeline/1", "lixity-audio-timeline/2", "lixity-audio-timeline/3"],
            },
            {
                "name": "audio-inspect", "purpose": "read-only local diagnostics for an explicit WAV, FLAC or MP3 file",
                "output": "json", "schema_version": "lixity-audio-audit/1",
            },
            {
                "name": "audio-verify", "purpose": "compare a direction plan with externally transcribed, timestamped audio; no built-in recognition",
                "output": "json", "schema_version": "lixity-audio-audit/1",
                "transcript_schema_version": "lixity-audio-transcript/1",
            },
            {
                "name": "audio-migrate",
                "purpose": "preview explicit Qwen profile replacements and apply after reviewed snapshot and configuration backup",
                "output": "json",
                "schema_version": "lixity-audio-migration/1",
            },
            {
                "name": "serve",
                "purpose": "local HTTP development server and interactive dashboard (127.0.0.1)",
                "output": "server",
                "discovery": "/api",
            },
            {
                "name": "project",
                "purpose": "read-only project sources, output locations and structural findings",
                "output": "text|json",
                "schema_version": PROJECT_STRUCTURE_SCHEMA,
                "writes": False,
            },
            {
                "name": "project-backup",
                "purpose": "verified local bundle of selected manuscript/settings/attachments and retained research",
                "output": "json+directory",
                "schema_version": "lixity-project-backup/1",
            },
            {
                "name": "project-restore",
                "purpose": "verify a project bundle and restore into a new destination",
                "output": "json+directory",
                "schema_version": "lixity-project-backup/1",
            },
            {
                "name": "doctor",
                "purpose": "read-only installation versions, module location and local service diagnostics",
                "output": "text|json",
                "schema_version": DOCTOR_SCHEMA,
            },
            {
                "name": "service",
                "purpose": "start, stop, restart or inspect an explicitly owned local dashboard process",
                "output": "text|json",
                "schema_version": "lixity-service-local/1",
                "status_schema_version": "lixity-service-status/1",
            },
            {
                "name": "build",
                "purpose": "idempotent workspace build (exports/ and archive)",
                "output": "files",
            },
            {
                "name": "about",
                "purpose": "installed metadata (languages, features, thresholds, commands, configuration)",
                "output": "text|json",
            },
            {
                "name": "completion",
                "purpose": "shell completion script",
                "output": "script",
            },
            {
                "name": "research",
                "purpose": "explicit-project archive: retained evidence, authored dossiers/claims/decisions and guarded revision workflows",
                "output": "command-dependent",
                "subcommands": command_metadata(),
                "status": "supported",
                "schema_version": "research-local/1",
                "record_schema_versions": sorted(record_versions),
                "manifest_schema_versions": Manifest.model_json_schema()["properties"]["schema_version"]["enum"],
            },
            {
                "name": "diff", "purpose": "compare two manuscripts or recorded revisions",
                "output": "text|json",
            },
            {
                "name": "mcp", "purpose": "read-only JSON-RPC tools on stdio for analysis, research and managed service status",
                "output": "stdio",
            },
            {
                "name": "canvas", "purpose": "export narrative scenes into a JSON Canvas 1.0 storyboard",
                "output": "files",
            },
            {
                "name": "audio-status", "purpose": "inspect audio profiles and worker readiness",
                "output": "text|json",
            },
            {
                "name": "audio-microphone", "purpose": "inspect and set hardware microphone gain and list devices",
                "output": "text|json",
            },
            {
                "name": "audio-calibrate", "purpose": "record one microphone test and suggest a gain adjustment",
                "output": "text|json",
            },
            {
                "name": "audio-reference", "purpose": "record, create, inspect or generate private voice references; derive project voice probes",
                "output": "text|json",
                "probe_action": "probe-script",
                "probe_schema_version": "lixity-voice-probe-script/1",
                "probe_target_seconds": {"minimum": 120, "maximum": 180, "default": 150},
            },
            {
                "name": "audio-import", "purpose": "retain a chapter WAV for an exact manuscript revision",
                "output": "json",
            },
            {
                "name": "audio-transcribe", "purpose": "transcribe audio through an explicit local MLX-Audio service",
                "output": "json",
            },
            {
                "name": "audio-import-transcript", "purpose": "convert external ASR timestamps to a bound transcript",
                "output": "text|json",
            },
            {
                "name": "audio-direction", "purpose": "inspect and save project-local passage speech direction",
                "output": "json",
            },
        ],
        "license": "AGPL-3.0-or-later",
    }
    return {"meta": data["meta"], section: data[section]} if section is not None else data


def markers(text: str) -> list[dict[str, Any]]:
    """
    Lists the work markers of the manuscript (inline HTML comments with
    stable IDs). Returns JSON-safe marker dicts with 1-based line anchors and
    an ``open``/``done`` state.
    """
    from .markers import list_markers

    return [
        {"id": m.id, "kind": m.kind, "note": m.note, "line": m.line, "state": m.state}
        for m in list_markers(text)
    ]


def add_marker(text: str, kind: str, note: str, line: int) -> tuple[str, dict[str, Any]]:
    """
    Inserts a work marker line directly above ``line`` (1-based).
    Idempotent and deterministic (stable content-hash ID).
    Returns (updated text, marker dict).
    """
    from .markers import add_marker as engine_add_marker

    new_text, marker = engine_add_marker(text, kind, note, line)
    return new_text, {
        "id": marker.id,
        "kind": marker.kind,
        "note": marker.note,
        "line": marker.line,
        "state": marker.state,
    }


def resolve_marker(text: str, marker_id: str) -> str:
    """Marks every marker with the given id as done; the line stays for stable anchors."""
    from .markers import resolve_marker as engine_resolve_marker

    return engine_resolve_marker(text, marker_id)


def reopen_marker(text: str, marker_id: str) -> str:
    """Returns a completed marker to open work."""
    from .markers import reopen_marker as engine_reopen_marker

    return engine_reopen_marker(text, marker_id)


def remove_marker(text: str, marker_id: str) -> str:
    """Deletes every marker with the given id; this shifts later line anchors."""
    from .markers import remove_marker as engine_remove_marker

    return engine_remove_marker(text, marker_id)


def excerpt(
    text: str,
    selection: Mapping[str, Any],
    options: Mapping[str, Any] | None = None,
    *,
    language: str | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """
    One excerpt from manuscript text as the ``lixity-excerpt/1`` envelope.

    ``selection`` is paragraph, range, chapter or an exact user selection
    (paragraph identity plus Unicode codepoint offsets and quote). ``options``
    carries context, mark sources, marker states, format, evidence and language;
    an explicit ``language`` argument wins. Project settings provide defaults
    only when passed explicitly. Offsets are codepoints with an exclusive end.
    """
    from .excerpt import excerpt as engine_excerpt

    merged = dict(options or {})
    if language is not None:
        merged["language"] = language
    return engine_excerpt(
        text, selection, merged, project_config=project_config
    ).model_dump(mode="json")
