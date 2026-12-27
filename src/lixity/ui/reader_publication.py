"""Read-only, author-curated context with optional manuscript reading."""

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from ..site_contracts import SiteAudio
from ..workspace_labels import workspace_labels_for
from .asset_bundle import (
    DIAGRAM_LIBRARY_FILE,
    MAP_LIBRARY_FILE,
    PUBLICATION_SCRIPTS,
    PUBLICATION_STYLES,
    bundle_assets,
)
from .components import (
    FAVICON_DATA_URI,
    attr_json,
    esc,
    label,
    panel_label,
    product_details,
    script_json,
)
from .manuscript_document import ReaderBlock, reader_block_html


def _chapter_label(labels: Mapping[str, str] | None, number: int) -> str:
    return esc(label(labels, "publication_chapter").format(number=number))


def _publication_progress(cap: int, labels: Mapping[str, str] | None) -> list[str]:
    L = panel_label(labels)
    chapter_options = ''.join(f'<option value="{number}">{_chapter_label(labels, number)}</option>' for number in range(1, cap + 1))
    choices = f'<option value="0">{L("publication_before")}</option>' + (
        f'<optgroup label="{L("manuscript")}">{chapter_options}</optgroup>' if cap > 0 else ""
    )
    return [
        '<section class="publication-progress-controls" aria-labelledby="publication-progress-title">',
        f'<h2 id="publication-progress-title">{L("publication_progress")}</h2>',
        '<form id="publication-progress-form" class="row">',
        f'<label for="publication-progress">{L("publication_finished")}</label>',
        f'<select class="ctl" id="publication-progress">{choices}</select>',
        f'<button type="submit" class="ctl primary" id="publication-progress-apply">{L("apply")}</button>',
        f'<button type="button" class="ctl" id="publication-progress-reset">{L("dim_ctl_reset")}</button></form>',
        f'<button type="button" class="ctl" id="publication-preview-open" aria-expanded="false" aria-controls="publication-preview-form">{L("publication_preview_later")}</button>',
        '<form class="row publication-preview" id="publication-preview-form" hidden>',
        f'<label for="publication-preview-progress">{L("publication_preview_through")}</label>',
        f'<select class="ctl" id="publication-preview-progress">{choices}</select>',
        f'<button type="submit" class="ctl">{L("publication_preview")}</button>',
        f'<button type="button" class="ctl" id="publication-preview-close">{L("publication_preview_close")}</button></form>',
        '<p class="ctl-note" id="publication-progress-status" role="status" aria-live="polite"></p></section>',
        f'<p class="ctl-note publication-scope">{esc(label(labels, "publication_scope").format(chapter=label(labels, "publication_before") if cap == 0 else label(labels, "publication_chapter").format(number=cap)))}</p>',
    ]


def _publication_chapter_picker(
    reader_document: Sequence[ReaderBlock] | None, numbers: Sequence[int], labels: Mapping[str, str] | None,
) -> list[str]:
    L = panel_label(labels)
    chapter_titles = dict(zip(numbers, (esc(block.text) for block in reader_document or () if block.is_chapter),
                              strict=False))
    reader_chapter_options = ''.join(
        f'<option value="publication-chapter-{number}">{_chapter_label(labels, number)}'
        f'{(" · " + chapter_titles[number]) if chapter_titles.get(number) else ""}</option>'
        for number in numbers
    )
    reader_chapter_choices = (
        f'<option value="">{L("reading_chapter")}…</option>'
        + (f'<optgroup label="{L("manuscript")}">{reader_chapter_options}</optgroup>' if numbers else "")
    )
    return [
        f'<label for="publication-reader-chapter">{L("reading_chapter")}</label>',
        f'<select class="ctl" id="publication-reader-chapter">{reader_chapter_choices}</select>',
    ]


def _publication_audio(audio: SiteAudio, cap: int, labels: Mapping[str, str] | None) -> list[str]:
    L = panel_label(labels)
    first = audio.tracks[0]
    return [
        '<details class="publication-audio panel" id="publication-audio">',
        f'<summary id="publication-audio-title">{L("publication_audio_title")}</summary>',
        f'<p class="ctl-note">{esc(label(labels, "publication_audio_coverage_one" if cap == 1 else "publication_audio_coverage").format(count=len(audio.tracks), total=cap))}</p>',
        f'<label class="form-label" for="publication-audio-chapter">{L("reading_chapter")}</label>',
        '<select class="ctl full-width" id="publication-audio-chapter">' + (
            f'<optgroup label="{L("manuscript")}">' + ''.join(
                f'<option value="{track.chapter}">{_chapter_label(labels, track.chapter)}{(" · " + esc(track.title)) if track.title else ""}</option>'
                for track in audio.tracks
            ) + '</optgroup>'
        ) + '</select>',
        f'<audio id="publication-audio-player" controls preload="metadata" src="{esc(first.file)}"></audio>',
        '<p class="ctl-note" id="publication-audio-status" role="status" aria-live="polite"></p>',
        '<div class="row">',
        f'<a class="ctl" id="publication-audio-text" href="#publication-chapter-{first.chapter}">{L("publication_audio_text")}</a>',
        f'<a class="ctl" id="publication-audio-download" href="{esc(first.file)}" download="chapter-{first.chapter}.wav">{L("publication_audio_download")}</a></div>',
        f'<p class="ctl-note">{L("publication_audio_help")}</p></details>',
    ]


def _publication_chapters(
    reader_document: Sequence[ReaderBlock] | None, labels: Mapping[str, str] | None, numbers: Sequence[int],
) -> list[str]:
    parts = ['<main id="chapters" tabindex="-1">']
    note_counts = Counter(block.text.partition("]")[0][1:] for block in reader_document or () if block.kind == "note")
    published_notes = {key for key, count in note_counts.items() if count == 1}
    counters: dict[str, int] = {}
    opened = False
    chapter_numbers = iter(numbers)
    for block in reader_document or ():
        if block.is_chapter:
            if opened:
                parts.append('</section>')
            number = next(chapter_numbers)
            heading = esc(block.text) if block.text else _chapter_label(labels, number)
            parts.append(f'<section class="chapter" id="publication-chapter-{number}"><div class="chapter-head"><h2>{heading}</h2></div>')
            opened = True
        else:
            parts.append(reader_block_html(block, heading_level=block.level + 1,
                                           published_notes=published_notes, counters=counters))
    if opened:
        parts.append('</section>')
    parts.append('</main></section>')
    return parts


def _publication_scripts(publication: Mapping[str, Any], audio: SiteAudio | None) -> list[str]:
    # A keyword is deliberately conservative: false positives retain the library.
    # Inspect every prepared entry, including content revealed after later chapters.
    has_diagrams = any("mermaid" in text.casefold() for text in (
        publication.get("introduction", ""),
        *(entry["body"] for entry in publication.get("entries", ())),
    ))
    has_geography = any(entry.get("geography") is not None for entry in publication.get("entries", ()))
    return [
        *(('<script type="application/json" id="research-diagram-library">' +
           script_json(bundle_assets((DIAGRAM_LIBRARY_FILE,))) + '</script>',)
          if has_diagrams else ()),
        *(('<script type="application/json" id="dossier-map-library">' +
           script_json(bundle_assets((MAP_LIBRARY_FILE,))) + '</script>',)
          if has_geography else ()),
        '<script>' + bundle_assets(PUBLICATION_SCRIPTS + (("speech-player.js", "reader-audio.js") if audio else ())) + '</script></body></html>',
    ]


def _publication_settings(
    publication: Mapping[str, Any], reader_document: Sequence[ReaderBlock] | None,
) -> tuple[bool, int, SiteAudio | None]:
    if publication.get("mode") not in {"reader", "companion"}:
        raise ValueError("A curated publication mode is required")
    if publication["mode"] == "companion" and reader_document:
        raise ValueError("Companion websites must not contain manuscript blocks")
    cap = publication["max_chapter"]
    if type(cap) is not int or cap < 0:
        raise ValueError("A bounded publication chapter cap is required")
    reading = publication["mode"] == "reader"
    audio = SiteAudio.model_validate(publication["audio"]) if publication.get("audio") is not None else None
    if audio and (not reading or audio.source_sha256 != publication.get("source_sha256")
                  or any(track.chapter > cap for track in audio.tracks)):
        raise ValueError("Reader audio must remain within the manuscript chapter cap")
    return reading, cap, audio


def render_publication(
    publication: Mapping[str, Any], *, reader_document: Sequence[ReaderBlock] | None = None,
    labels: Mapping[str, str] | None = None, language_key: str = "en",
    resources: Mapping[str, str] | None = None,
    analysis_available: bool = False,
) -> str:
    """Render only prepared public content; progress is not a privacy boundary.

    The assembler omits material beyond the exported chapter cap before this
    function receives it. Companion mode receives no manuscript blocks.
    """
    reading, cap, audio = _publication_settings(publication, reader_document)
    chapter_selection = publication.get("schema_version") == "lixity-reader-publication/3"
    numbers = [chapter["number"] for chapter in publication["chapters"]] if chapter_selection else range(1, cap + 1)
    L = panel_label(labels)
    language = language_key if language_key not in {"generic", "auto"} else "en"
    title = esc(publication["title"])
    ui_labels = {
        key: value for key, value in {**workspace_labels_for(language), **(labels or {})}.items()
        if not key.startswith(("editor_", "edition_", "site_preflight_", "speech_"))
        or (audio and key.startswith("speech_player_"))
    }
    styles = PUBLICATION_STYLES + (("speech-player.css",) if audio else ())
    parts = [
        '<!DOCTYPE html>', f'<html lang="{esc(language)}"><head><meta charset="utf-8"/>',
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>',
        f'<link rel="icon" type="image/svg+xml" href="{FAVICON_DATA_URI}"/>', f'<title>{title} · Lixity</title>',
        f'<style>{bundle_assets(styles)}</style></head>',
        '<body class="lixity-report publication-site manuscript-reading" data-read-only="true" '
        f'data-ui-labels="{attr_json(ui_labels)}">',
        (f'<a class="skip-link" href="#chapters">{L("manuscript")}</a>' if reading
         else f'<a class="skip-link" href="#publication-context">{L("publication_context")}</a>'),
        '<div class="page" id="reader-publication">',
        f'<header class="publication-header"><h1>{title}</h1><p>{L("publication_read_only")}</p></header>',
    ]
    if publication.get("introduction", "").strip():
        parts.append(f'<div class="research-prose markdown-body publication-introduction">{esc(publication["introduction"])}</div>')
    parts.append(f'<nav class="row publication-navigation" aria-label="{L("research_sections")}">')
    if reading:
        parts.append(f'<a class="ctl" href="#chapters">{L("manuscript")}</a>')
    if not chapter_selection:
        parts.append(f'<a class="ctl" href="#publication-context">{L("publication_context")}</a>')
    if analysis_available:
        parts.append(f'<a class="ctl" href="analysis.html">{esc(ui_labels.get("publication_analysis_link", "Analysis"))}</a>')
    if audio:
        parts.append(f'<a class="ctl" href="#publication-audio">{L("publication_audio_title")}</a>')
    if reading:
        parts.extend(_publication_chapter_picker(reader_document, numbers, labels))
    parts.append('</nav>')
    parts.extend([
        '<div class="publication-reading-layout' + (' publication-selected-chapters' if chapter_selection else '') + '">',
    ])
    if reading:
        parts.append('<section class="publication-novel" aria-label="' + L("manuscript") + '">')
        if audio:
            parts.extend(_publication_audio(audio, cap, labels))
        parts.extend(_publication_chapters(reader_document, labels, numbers))
        if chapter_selection:
            parts.extend(['</div>', '<footer>' + product_details(labels, inline_license=False) + '</footer></div>',
                          *_publication_scripts(publication, audio)])
            return '\n'.join(parts) + '\n'
    context_tag = "aside" if reading else "main"
    parts.extend([
        f'<{context_tag} class="publication-context panel" id="publication-context" '
        'aria-labelledby="publication-context-title" tabindex="-1">',
        f'<h2 id="publication-context-title">{L("publication_context")}</h2>',
        *_publication_progress(cap, labels),
        f'<label for="publication-context-search">{L("publication_search")}</label>',
        '<input type="search" class="ctl" id="publication-context-search"/>',
        '<p class="ctl-note" id="publication-context-count" role="status" aria-live="polite"></p>',
        f'<nav id="publication-contents" aria-label="{L("research_sections")}"></nav>',
        '<div id="publication-entries"></div>',
        f'<noscript><p>{L("publication_javascript")}</p></noscript></{context_tag}></div>',
        '<footer>' + product_details(labels, inline_license=False) + '</footer></div>',
        *_publication_scripts(publication, audio),
    ])
    return '\n'.join(parts) + '\n'
