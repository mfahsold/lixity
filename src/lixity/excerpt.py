"""lixity.excerpt - one excerpt contract for API, CLI, MCP and the GUI.

A selection resolves against the same displayed paragraph projection as the
reader and research anchors. The result is always the ``lixity-excerpt/1``
envelope: exact text, explicit source identity, line-anchored spans and marks
as a separate projection. Marks never enter the text, offsets are Unicode
codepoints with an exclusive end, and unresolved information is reported as
unavailable with a reason instead of being guessed.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    PrivateAttr,
    ValidationError,
    field_validator,
    model_validator,
)

from .markers import MARKER_STATES, Marker, list_markers
from .pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config
from .status import LANGUAGE_CHOICES
from .style_profile import ParagraphText

EXCERPT_SCHEMA: Literal["lixity-excerpt/1"] = "lixity-excerpt/1"
SELECTION_KINDS = ("paragraph", "range", "chapter", "user_selection")
MARK_SOURCES = ("markers", "analysis", "research")
EXCERPT_FORMATS = ("json", "text", "markdown", "html")
MAX_CONTEXT_PARAGRAPHS = 20
MAX_QUOTE_CODEPOINTS = 10000
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_KIND_FIELDS = {
    "paragraph": ("paragraph",),
    "range": ("start", "end"),
    "chapter": ("chapter",),
    "user_selection": ("start_line", "end_line", "paragraph_sha256", "start", "end", "quote"),
}
SpanRole = Literal["selection", "context_before", "context_after"]


class ExcerptError(ValueError):
    """A selection or option problem that every surface reports explicitly."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class _Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ExcerptSelection(_Contract):
    """One of the four selection forms; only the fields of its kind are set."""

    kind: Literal["paragraph", "range", "chapter", "user_selection"]
    paragraph: int | None = None
    start: int | None = None
    end: int | None = None
    chapter: int | None = None
    start_line: int | None = None
    end_line: int | None = None
    paragraph_sha256: str | None = None
    quote: str | None = None

    @model_validator(mode="after")
    def _exactly_kind_fields(self) -> ExcerptSelection:
        allowed = set(_KIND_FIELDS[self.kind])
        present = {
            name for name in type(self).model_fields if name != "kind"
            and getattr(self, name) is not None
        }
        if present != allowed:
            missing = sorted(allowed - present)
            extra = sorted(present - allowed)
            detail = []
            if missing:
                detail.append("missing " + ", ".join(missing))
            if extra:
                detail.append("unexpected " + ", ".join(extra))
            raise ValueError(f"{self.kind} selection requires exactly its fields ({'; '.join(detail)})")
        return self


class ExcerptOptions(_Contract):
    """One option set shared by every surface; project defaults resolve first."""

    context: int = 0
    marks: tuple[str, ...] = ()
    marker_states: tuple[str, ...] = ("open",)
    format: Literal["json", "text", "markdown", "html"] = "json"
    evidence: bool = False
    language: str = "en"

    @field_validator("marks", "marker_states", mode="before")
    @classmethod
    def _tuples(cls, value: Any) -> Any:
        return tuple(value) if isinstance(value, list) else value

    @model_validator(mode="after")
    def _valid(self) -> ExcerptOptions:
        if not 0 <= self.context <= MAX_CONTEXT_PARAGRAPHS:
            raise ValueError(f"context must be between 0 and {MAX_CONTEXT_PARAGRAPHS}")
        if any(name not in MARK_SOURCES for name in self.marks):
            raise ValueError(f"marks must be drawn from {', '.join(MARK_SOURCES)}")
        if len(set(self.marks)) != len(self.marks):
            raise ValueError("marks must not repeat")
        if any(state not in MARKER_STATES for state in self.marker_states):
            raise ValueError(f"marker_states must be drawn from {', '.join(MARKER_STATES)}")
        if len(set(self.marker_states)) != len(self.marker_states):
            raise ValueError("marker_states must not repeat")
        if self.language not in LANGUAGE_CHOICES:
            raise ValueError(f"Unknown language: {self.language}")
        return self


class ExcerptOffsets(_Contract):
    start: int
    end: int
    unit: Literal["unicode_codepoint"] = "unicode_codepoint"


class ExcerptSpan(_Contract):
    index: int
    role: Literal["selection", "context_before", "context_after"]
    chapter: int
    chapter_title: str
    start_line: int
    end_line: int
    paragraph_sha256: str
    offsets: ExcerptOffsets | None = None


class ExcerptMark(_Contract):
    kind: Literal["marker", "analysis", "research"]
    span: int
    paragraph_sha256: str
    line: int
    scope: Literal["paragraph", "selection"]
    state: Literal["open", "done"] | None = None
    data: dict[str, Any]


class ExcerptReason(_Contract):
    code: str
    message: str
    source: Literal["markers", "analysis", "research"] | None = None


class ExcerptAvailability(_Contract):
    state: Literal["available", "partial", "unknown"]
    reasons: list[ExcerptReason]


class ExcerptSource(_Contract):
    path: str | None
    sha256: str


class ExcerptContext(_Contract):
    before: str
    after: str


class ExcerptSelectionInfo(_Contract):
    kind: str
    requested: dict[str, Any]
    resolved: list[dict[str, Any]]


class ExcerptResult(_Contract):
    schema_version: Literal["lixity-excerpt/1"] = EXCERPT_SCHEMA
    selection: ExcerptSelectionInfo
    options: ExcerptOptions
    source: ExcerptSource
    spans: list[ExcerptSpan]
    text: str
    context: ExcerptContext
    marks: list[ExcerptMark]
    availability: ExcerptAvailability
    # Exact paragraph texts by document index for renderers. Private so the
    # public envelope stays identity-only; never serialized.
    _paragraph_texts: dict[int, str] = PrivateAttr(default_factory=dict)


# --------------------------------------------------------------------------
# Option resolution
# --------------------------------------------------------------------------

def _clean_marks(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [part.strip() for part in value.split(",") if part.strip()]
    if not isinstance(value, (list, tuple)) or any(not isinstance(item, str) for item in value):
        raise ExcerptError("invalid_options", "marks must be a list of mark sources")
    items = list(value)
    if "none" in items:
        if len(items) != 1:
            raise ExcerptError("invalid_options", "none cannot be combined with other mark sources")
        return []
    return items


def resolve_excerpt_options(
    explicit: Mapping[str, Any] | ExcerptOptions | None = None,
    project_config: Mapping[str, Any] | None = None,
) -> ExcerptOptions:
    """Resolve explicit values over ``[tool.lixity.excerpt]`` over code defaults."""
    if isinstance(explicit, ExcerptOptions):
        return explicit
    settings = (project_config or {}).get("excerpt", {})
    if not isinstance(settings, Mapping):
        raise ExcerptError("invalid_options", "excerpt settings must be a table")
    # Language is a per-call choice (CLI, API, GUI), never a saved default.
    settings = {key: value for key, value in settings.items() if key != "language"}
    merged: dict[str, Any] = {**settings, **dict(explicit or {})}
    if "marks" in merged:
        merged["marks"] = _clean_marks(merged["marks"])
    if "marker_states" in merged and isinstance(merged["marker_states"], str):
        merged["marker_states"] = [
            part.strip() for part in merged["marker_states"].split(",") if part.strip()
        ]
    try:
        options = ExcerptOptions.model_validate(merged)
    except ValidationError as exc:
        raise ExcerptError("invalid_options", _validation_message(exc)) from None
    return options.model_copy(update={
        "marks": tuple(name for name in MARK_SOURCES if name in options.marks),
        "marker_states": tuple(name for name in MARKER_STATES if name in options.marker_states),
    })


def _validation_message(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "invalid value"
    first = errors[0]
    location = ".".join(str(part) for part in first["loc"])
    message = first["msg"]
    return f"{location}: {message}" if location else message


# --------------------------------------------------------------------------
# Selection resolution
# --------------------------------------------------------------------------

def _resolve_selection(
    paragraphs: Sequence[ParagraphText], selection: ExcerptSelection,
) -> tuple[list[int], ExcerptOffsets | None]:
    """Return 0-based positions of selected paragraphs and optional offsets."""
    total = len(paragraphs)
    if selection.kind == "paragraph":
        ordinal = selection.paragraph
        if not isinstance(ordinal, int) or not 1 <= ordinal <= total:
            raise ExcerptError("selection_out_of_range", f"paragraph must be between 1 and {total}")
        return [ordinal - 1], None
    if selection.kind == "range":
        start, end = selection.start, selection.end
        if not isinstance(start, int) or not isinstance(end, int) or not 1 <= start <= end <= total:
            raise ExcerptError("selection_out_of_range", f"range must satisfy 1 <= start <= end <= {total}")
        return list(range(start - 1, end)), None
    if selection.kind == "chapter":
        chapter = selection.chapter
        if not isinstance(chapter, int) or chapter < 0:
            raise ExcerptError("selection_out_of_range", "chapter must be a non-negative integer")
        positions = [
            index for index, paragraph in enumerate(paragraphs)
            if paragraph.chapter_num == chapter
        ]
        if not positions:
            raise ExcerptError("selection_out_of_range", f"chapter {chapter} has no displayed paragraphs")
        return positions, None

    # user_selection: exact paragraph identity and exact quote, never normalized.
    if not isinstance(selection.start, int) or not isinstance(selection.end, int):
        raise ExcerptError("invalid_selection", "selection offsets must be integers")
    if selection.paragraph_sha256 is None or not _DIGEST.fullmatch(selection.paragraph_sha256):
        raise ExcerptError("invalid_selection", "paragraph_sha256 must be 64 lowercase hex characters")
    if not isinstance(selection.quote, str) or not selection.quote:
        raise ExcerptError("invalid_selection", "selection quote must be a non-empty string")
    identity = {
        "start_line": selection.start_line,
        "end_line": selection.end_line,
        "paragraph_sha256": selection.paragraph_sha256,
    }
    matches = [
        index for index, paragraph in enumerate(paragraphs)
        if paragraph_identity(paragraph) == identity
    ]
    if len(matches) != 1:
        raise ExcerptError(
            "selection_stale",
            "selection does not match exactly one current displayed paragraph; refresh the text",
        )
    paragraph = paragraphs[matches[0]]
    offsets = ExcerptOffsets(start=selection.start, end=selection.end)
    if not 0 <= offsets.start < offsets.end <= len(paragraph.text):
        raise ExcerptError("invalid_selection", "selection offsets are outside the displayed paragraph")
    if offsets.end - offsets.start > MAX_QUOTE_CODEPOINTS:
        raise ExcerptError("invalid_selection", f"selection exceeds {MAX_QUOTE_CODEPOINTS} codepoints")
    if paragraph.text[offsets.start:offsets.end] != selection.quote:
        raise ExcerptError(
            "selection_stale", "selection quote does not match the displayed text at these offsets"
        )
    return matches, offsets


# --------------------------------------------------------------------------
# Marks
# --------------------------------------------------------------------------

def _marker_for_span(
    marker: Marker, spans: Sequence[ExcerptSpan], lines: Sequence[str],
) -> tuple[int, str] | None:
    """Attach a marker to the paragraph it annotates.

    A marker inside a paragraph belongs to it. A marker above a paragraph
    belongs to it only when every line between is blank or another marker;
    otherwise it belongs to an unselected paragraph and is not attached.
    """
    for position, span in enumerate(spans):
        if span.role != "selection":
            continue
        if span.start_line <= marker.line <= span.end_line:
            return position, "inline"
        if marker.line < span.start_line:
            gap = lines[marker.line:span.start_line - 1]
            if all(not line.strip() or "LIXITY-MARKER" in line for line in gap):
                return position, "preceding"
            return None
    return None


def _marker_marks(
    text: str, spans: Sequence[ExcerptSpan], states: Sequence[str],
) -> list[ExcerptMark]:
    lines = text.splitlines()
    marks: list[ExcerptMark] = []
    for marker in list_markers(text):
        if marker.state not in states:
            continue
        attached = _marker_for_span(marker, spans, lines)
        if attached is None:
            continue
        position, anchor = attached
        marks.append(ExcerptMark(
            kind="marker", span=position, paragraph_sha256=spans[position].paragraph_sha256,
            line=marker.line, scope="paragraph", state=marker.state,
            data={"id": marker.id, "kind": marker.kind, "note": marker.note, "anchor": anchor},
        ))
    return marks


def _analysis_marks(
    profiles: Sequence[Any], spans: Sequence[ExcerptSpan], evidence: bool,
) -> tuple[list[ExcerptMark], list[ExcerptReason]]:
    by_lines = {(profile.start_line, profile.end_line): profile for profile in profiles}
    marks: list[ExcerptMark] = []
    reasons: list[ExcerptReason] = []
    for position, span in enumerate(spans):
        if span.role != "selection":
            continue
        profile = by_lines.get((span.start_line, span.end_line))
        if profile is None:
            reasons.append(ExcerptReason(
                code="analysis_unavailable", source="analysis",
                message=f"no profile for paragraph at lines {span.start_line}-{span.end_line}",
            ))
            continue
        data: dict[str, Any] = {"dominant_tense": profile.dominant, "severity": profile.severity}
        if evidence:
            data.update({
                "switch": profile.switch, "mixed": profile.mixed,
                "present_hits": profile.present_hits, "past_hits": profile.past_hits,
                "asl": profile.asl, "dialogue_pct": profile.dialogue_pct, "words": profile.words,
            })
        marks.append(ExcerptMark(
            kind="analysis", span=position, paragraph_sha256=span.paragraph_sha256,
            line=span.start_line, scope="paragraph", data=data,
        ))
    return marks, reasons


def _research_marks(
    supplied: Sequence[Mapping[str, Any]] | None,
    spans: Sequence[ExcerptSpan], evidence: bool,
) -> tuple[list[ExcerptMark], list[ExcerptReason]]:
    if supplied is None:
        return [], [ExcerptReason(
            code="research_not_initialized", source="research",
            message="no research archive is available for this manuscript",
        )]
    by_identity: dict[str, list[tuple[int, ExcerptSpan]]] = {}
    for position, span in enumerate(spans):
        if span.role == "selection":
            by_identity.setdefault(span.paragraph_sha256, []).append((position, span))
    marks: list[ExcerptMark] = []
    seen: set[str] = set()
    for raw in supplied:
        if not isinstance(raw, Mapping) or not isinstance(raw.get("paragraph_sha256"), str):
            raise ExcerptError("invalid_options", "research marks require a paragraph_sha256")
        line = raw.get("line")
        candidates = by_identity.get(raw["paragraph_sha256"], ())
        if isinstance(line, int):
            # The digest identifies the text, not the position: repeated
            # paragraphs share it. The resolved line disambiguates them, and a
            # mark anchored outside the selection is not re-attached to a twin.
            candidates = [
                (position, span) for position, span in candidates
                if span.start_line <= line <= span.end_line
            ]
        for position, span in candidates:
            start, end = raw.get("start"), raw.get("end")
            if (span.offsets is not None and isinstance(start, int) and isinstance(end, int)
                    and (start >= span.offsets.end or end <= span.offsets.start)):
                continue
            summary_raw = raw.get("summary")
            summary: Mapping[str, Any] = summary_raw if isinstance(summary_raw, Mapping) else {}
            evidence_raw = raw.get("evidence")
            extra: Mapping[str, Any] = (
                evidence_raw if evidence and isinstance(evidence_raw, Mapping) else {}
            )
            key = json.dumps([position, raw.get("line"), summary], ensure_ascii=False, sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            data = dict(summary)
            data.update(extra)
            marks.append(ExcerptMark(
                kind="research", span=position, paragraph_sha256=span.paragraph_sha256,
                line=line if isinstance(line, int) else span.start_line,
                scope="selection" if span.offsets is not None else "paragraph",
                data=data,
            ))
    return marks, []


# --------------------------------------------------------------------------
# Public entry point
# --------------------------------------------------------------------------

def excerpt(
    text: str,
    selection: ExcerptSelection | Mapping[str, Any],
    options: ExcerptOptions | Mapping[str, Any] | None = None,
    *,
    source_path: str | None = None,
    source_sha256: str | None = None,
    project_config: Mapping[str, Any] | None = None,
    analysis: Sequence[Any] | None = None,
    research_marks: Sequence[Mapping[str, Any]] | None = None,
    research_reasons: Sequence[ExcerptReason] = (),
) -> ExcerptResult:
    """Extract one excerpt from manuscript text.

    ``analysis`` is an already computed sequence of paragraph profiles
    (reused by the server); otherwise analysis marks profile the text once on
    demand. ``research_marks`` is the optional projection supplied by the
    research adapter. The core never imports ``lixity.research``.
    """
    if not isinstance(text, str):
        raise ExcerptError("invalid_selection", "text must be a string")
    try:
        parsed_selection = (
            selection if isinstance(selection, ExcerptSelection)
            else ExcerptSelection.model_validate(selection)
        )
    except ValidationError as exc:
        raise ExcerptError("invalid_selection", _validation_message(exc)) from None
    resolved_options = resolve_excerpt_options(options, project_config)

    config, language = resolve_document_config(
        text, resolved_options.language, project_config=project_config
    )
    paragraphs = document_paragraph_texts(text, config)
    positions, offsets = _resolve_selection(paragraphs, parsed_selection)

    selected = [paragraphs[index] for index in positions]
    first, last = positions[0], positions[-1]
    before_positions = list(range(max(0, first - resolved_options.context), first))
    after_positions = list(range(last + 1, min(len(paragraphs), last + 1 + resolved_options.context)))
    before = [paragraphs[index] for index in before_positions]
    after = [paragraphs[index] for index in after_positions]

    spans: list[ExcerptSpan] = [
        _span(paragraphs[index], index, "context_before") for index in before_positions
    ]
    for offset, index in enumerate(positions):
        spans.append(_span(
            paragraphs[index], index, "selection",
            offsets if offsets is not None and offset == 0 else None,
        ))
    spans.extend(_span(paragraphs[index], index, "context_after") for index in after_positions)

    if offsets is not None:
        quote = parsed_selection.quote
        if quote is None:  # pragma: no cover - validated together with the offsets
            raise ExcerptError("invalid_selection", "selection quote is required")
        selected_text = quote
    else:
        selected_text = "\n\n".join(paragraph.text for paragraph in selected)

    marks: list[ExcerptMark] = []
    reasons: list[ExcerptReason] = []
    requested = set(resolved_options.marks)
    if "markers" in requested:
        marks.extend(_marker_marks(text, spans, resolved_options.marker_states))
    if "analysis" in requested:
        profiles = analysis if analysis is not None else _profile_paragraphs(
            text, config, project_config
        )
        analysis_marks, analysis_reasons = _analysis_marks(
            profiles, spans, resolved_options.evidence
        )
        marks.extend(analysis_marks)
        reasons.extend(analysis_reasons)
        if language.key == "generic":
            reasons.append(ExcerptReason(
                code="language_unknown", source="analysis",
                message="language detection stayed generic; analysis marks use the generic profile",
            ))
    if "research" in requested:
        research_result, research_mark_reasons = _research_marks(
            research_marks, spans, resolved_options.evidence
        )
        marks.extend(research_result)
        reasons.extend(research_mark_reasons)
        if research_marks is not None:
            reasons.extend(research_reasons)

    marks.sort(key=lambda mark: (
        mark.span, mark.line, mark.kind,
        json.dumps(mark.data, ensure_ascii=False, sort_keys=True),
    ))
    result = ExcerptResult(
        selection=ExcerptSelectionInfo(
            kind=parsed_selection.kind,
            requested=parsed_selection.model_dump(exclude_none=True),
            resolved=[
                {"index": index, **paragraph_identity(paragraphs[index])}
                for index in positions
            ],
        ),
        options=resolved_options,
        source=ExcerptSource(
            path=source_path,
            sha256=source_sha256 or hashlib.sha256(text.encode("utf-8")).hexdigest(),
        ),
        spans=spans,
        text=selected_text,
        context=ExcerptContext(
            before="\n\n".join(paragraph.text for paragraph in before),
            after="\n\n".join(paragraph.text for paragraph in after),
        ),
        marks=marks,
        availability=_availability(reasons, marks),
    )
    result._paragraph_texts = {
        index: paragraph.text for index, paragraph in enumerate(paragraphs)
    }
    return result


def _span(
    paragraph: ParagraphText, index: int, role: SpanRole,
    offsets: ExcerptOffsets | None = None,
) -> ExcerptSpan:
    identity = paragraph_identity(paragraph)
    return ExcerptSpan(
        index=index, role=role,
        chapter=paragraph.chapter_num, chapter_title=paragraph.chapter_title,
        start_line=identity["start_line"], end_line=identity["end_line"],
        paragraph_sha256=identity["paragraph_sha256"], offsets=offsets,
    )


def _profile_paragraphs(
    text: str, config: Any, project_config: Mapping[str, Any] | None,
) -> list[Any]:
    from .config import resolve_thresholds
    from .pipeline import profile_document

    paragraphs, _chapters = profile_document(
        text, config, resolve_thresholds(project_config=project_config)
    )
    return paragraphs


def paragraph_profiles(
    text: str,
    language: str = "en",
    project_config: Mapping[str, Any] | None = None,
) -> list[Any]:
    """Profile every displayed paragraph once for callers that reuse the result."""
    config, _resolved = resolve_document_config(text, language, project_config=project_config)
    return _profile_paragraphs(text, config, project_config)


def _availability(reasons: Sequence[ExcerptReason], marks: Sequence[ExcerptMark]) -> ExcerptAvailability:
    if not reasons:
        return ExcerptAvailability(state="available", reasons=[])
    # Availability describes the requested annotations, never the excerpt
    # text itself: some resolved evidence is partial, none at all is unknown.
    return ExcerptAvailability(
        state="partial" if marks else "unknown", reasons=list(reasons)
    )


# --------------------------------------------------------------------------
# Renderers
# --------------------------------------------------------------------------

def render_excerpt(result: ExcerptResult, output_format: str | None = None) -> str:
    """Render one envelope; every format carries exactly the same content."""
    chosen = output_format or result.options.format
    if chosen == "json":
        return json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2)
    if chosen == "text":
        return _render_text(result)
    if chosen == "markdown":
        return _render_markdown(result)
    if chosen == "html":
        return _render_html(result)
    raise ExcerptError("invalid_options", f"Unknown format: {chosen}")


def span_text(result: ExcerptResult, span: ExcerptSpan) -> str:
    """Exact paragraph text for one span, recovered from the built envelope."""
    try:
        return result._paragraph_texts[span.index]
    except KeyError:
        raise ExcerptError(
            "invalid_selection", "the result was rebuilt without its paragraph texts"
        ) from None


def _mark_detail(mark: ExcerptMark) -> str:
    """The one short detail every renderer shows for a mark."""
    return str(
        mark.data.get("note") or mark.data.get("title") or mark.data.get("dominant_tense") or ""
    )


def _mark_lines(result: ExcerptResult) -> list[str]:
    if not result.marks:
        return ["- none"]
    lines = []
    for mark in result.marks:
        label = f"- line {mark.line} · {mark.kind}"
        if mark.state:
            label += f" ({mark.state})"
        detail = _mark_detail(mark)
        lines.append(label + (f" · {detail}" if detail else ""))
    return lines


def _unavailable_lines(result: ExcerptResult) -> list[str]:
    return [
        f"Unavailable: {reason.code} - {reason.message}"
        for reason in result.availability.reasons
    ]


def _render_text(result: ExcerptResult) -> str:
    blocks: list[str] = []
    if result.context.before:
        blocks.append(result.context.before)
    blocks.append(result.text)
    if result.context.after:
        blocks.append(result.context.after)
    body = "\n\n".join(blocks)
    selection = next((span for span in result.spans if span.role == "selection"), None)
    provenance = "-- " + (result.source.path or "supplied text")
    if selection is not None:
        provenance += f" · lines {selection.start_line}-{selection.end_line}"
    provenance += f" · {result.schema_version}"
    lines = [body, "", provenance]
    if result.options.marks:
        lines.append("Marks:")
        lines.extend(_mark_lines(result))
    lines.extend(_unavailable_lines(result))
    return "\n".join(lines)


def _render_markdown(result: ExcerptResult) -> str:
    parts: list[str] = []
    chapter: tuple[int, str] | None = None
    for span in result.spans:
        if (span.chapter, span.chapter_title) != chapter:
            chapter = (span.chapter, span.chapter_title)
            heading = f"Chapter {span.chapter}" + (
                f" · {span.chapter_title}" if span.chapter_title else ""
            )
            parts.append(f"### {heading}")
        parts.append(span_text(result, span))
    parts.append(f"-- {result.source.path or 'supplied text'} · {result.schema_version}")
    if result.options.marks:
        parts.append("Marks:")
        parts.extend(_mark_lines(result))
    parts.extend(_unavailable_lines(result))
    return "\n\n".join(parts)


def _render_html(result: ExcerptResult) -> str:
    escape = html.escape
    parts = [f'<article class="lixity-excerpt" data-schema="{escape(result.schema_version)}">']
    for span in result.spans:
        offsets = ""
        if span.offsets is not None:
            offsets = f' data-offset-start="{span.offsets.start}" data-offset-end="{span.offsets.end}"'
        parts.append(
            f'<p class="excerpt-span excerpt-{span.role}" data-role="{span.role}" '
            f'data-index="{span.index}" data-chapter="{span.chapter}" '
            f'data-start-line="{span.start_line}" data-end-line="{span.end_line}" '
            f'data-paragraph-sha256="{escape(span.paragraph_sha256)}"{offsets}>'
            f'{escape(span_text(result, span))}</p>'
        )
    if result.options.marks:
        parts.append('<aside class="excerpt-marks"><h3>Marks</h3><ul>')
        for mark in result.marks:
            label = f"{mark.kind} · line {mark.line}"
            if mark.state:
                label += f" · {mark.state}"
            detail = _mark_detail(mark)
            parts.append(
                f'<li data-kind="{mark.kind}" data-span="{mark.span}" data-line="{mark.line}">'
                f'<span class="excerpt-mark-label">{escape(label)}</span>'
                + (f' <span class="excerpt-mark-detail">{escape(str(detail))}</span>' if detail else "")
                + "</li>"
            )
        parts.append("</ul></aside>")
    if result.availability.reasons:
        parts.append('<ul class="excerpt-unavailable">' + "".join(
            f'<li data-code="{escape(reason.code)}">{escape(reason.message)}</li>'
            for reason in result.availability.reasons
        ) + "</ul>")
    parts.append("</article>")
    return "\n".join(parts)
