"""Source-bound speech direction, export planning and synthesis compilation.

Directions are author choices, never inferred from prose or diagnostic scores.
Offsets address Unicode code points in the advertised spoken projection.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, replace
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    ValidationError,
    field_validator,
    model_serializer,
    model_validator,
)

from .config import read_explicit_project_config
from .io import FileUtils
from .log import get_logger
from .markdown_parser import counting_inline_text
from .pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config
from .research.repository import Repository, ResearchConflictError
from .speech_controls import (
    ExplicitPauseSeconds,
    SpeechProsody,
    apply_pronunciation_spans,
    combine_delivery,
    merge_pronunciation_spans,
    phoneme_spans,
    phonetic_segments,
    project_phoneme_spans,
    pronunciation_spans,
)
from .speech_observability import audio_event
from .speech_profiles import (
    DEFAULT_PARAGRAPH_PAUSE,
    EXTERNAL_ENGINES,
    AudioProfile,
    SteeringControlMap,
    mlx_audio_uses_model_speed,
    parse_audio_settings,
    speech_segment_limit,
)

POLICY = 'lixity-speech-plan/1'
MAX_BYTES = 4 * 1024 * 1024
MAX_PREVIEW_CHARS = 6000


class BaseDirectionConflict(ValueError):
    """The chosen Base voice cannot apply a passage's text direction."""

    def __init__(self) -> None:
        super().__init__(
            "Qwen Base cannot use passage text direction. To vary delivery with the same voice, assign a "
            "profile with a delivery reference of the same narrator instead of instructions, remove the "
            "affected instructions, or use --no-direction for this render; this also ignores passage "
            "voice assignments and pauses."
        )


class MLXDirectionConflict(ValueError):
    """ZONOS3 cannot interpret free-text passage direction."""

    def __init__(self) -> None:
        super().__init__(
            "ZONOS3 cannot render free-text passage direction. Export the direction for another "
            "engine, or clear the profile's instructions and use --no-direction to omit saved passage "
            "direction, including voice assignments and pauses."
        )


class NarratorConflict(ValueError):
    """A passage direction would replace the narrator instead of shaping delivery."""

    def __init__(self) -> None:
        super().__init__(
            "Read-aloud uses one narrator: a passage direction may change delivery, pauses or tempo, "
            "not the voice. Assign only profiles with the same engine, language and voice; Base and "
            "Coqui reference profiles may use another delivery reference of the same speaker."
        )


class VoiceProfileInUse(ValueError):
    """A saved passage direction still refers to a profile marked for removal."""

    def __init__(self) -> None:
        super().__init__(
            "A removed voice profile is used by saved speech direction; "
            "review or remove that direction before deleting the profile"
        )


def same_narrator(narrator: AudioProfile, delivery: AudioProfile) -> bool:
    """Whether ``delivery`` keeps the narrator's voice identity.

    Reference engines cannot verify who speaks in a recording; for them a
    different reference is accepted as a delivery recording of the same
    speaker, which remains the author's responsibility.
    """
    if (narrator.engine, narrator.language) != (delivery.engine, delivery.language):
        return False
    if narrator.engine in ('qwen3-base', 'coqui-reference', 'coqui', 'f5-tts', 'ims-toucan'):
        return True
    if narrator.engine == 'qwen3-design':
        return narrator.voice_description == delivery.voice_description
    if narrator.engine in EXTERNAL_ENGINES:
        from .speech_providers import speech_endpoint

        identity = (speech_endpoint(narrator.base_url), narrator.model, narrator.voice,
                    narrator.reference_id, narrator.api_key_env)
        other = (speech_endpoint(delivery.base_url), delivery.model, delivery.voice,
                 delivery.reference_id, delivery.api_key_env)
        if narrator.engine == "zonos3-official":
            return identity == other and (narrator.speaker_mode, narrator.decoder) == (
                delivery.speaker_mode, delivery.decoder)
        return identity == other
    return narrator.voice == delivery.voice


class CoquiDirectionConflict(ValueError):
    """Coqui cannot apply a passage's free-text delivery instructions."""

    def __init__(self) -> None:
        super().__init__(
            "Coqui cannot use passage text direction. Remove the affected instructions or "
            "use --no-direction for this render; this also ignores passage voice assignments and pauses."
        )


class UnsupportedDirection(ValueError):
    """The selected voice cannot apply the author's free-text direction."""


def require_render_direction(profile: AudioProfile, instructions: str) -> None:
    """Reject free-text delivery instructions on engines that cannot interpret them."""
    if not instructions or profile.control_support.direction == 'model_interpreted':
        return
    if profile.engine == 'mlx-audio':
        raise MLXDirectionConflict()
    if profile.engine in ('coqui', 'coqui-reference'):
        raise CoquiDirectionConflict()
    if profile.engine == 'qwen3-base':
        raise BaseDirectionConflict()
    if profile.engine == 'ims-toucan':
        raise UnsupportedDirection(
            'IMS-Toucan cannot render free-text instructions; use structured prosody or export the direction'
        )
    if profile.engine == 'openai-compatible':
        raise UnsupportedDirection(
            'The selected provider profile does not declare support for free-text instructions. '
            'Use a profile that supports them, clear the instructions before rendering, or export the direction.'
        )
    raise UnsupportedDirection(
        'The selected voice cannot render free-text instructions. '
        'Choose a compatible profile, clear the instructions before rendering, or export the direction.'
    )


def require_render_spans(profile: AudioProfile, direction: Direction) -> None:
    """Reject authored spans the selected adapter cannot execute honestly."""
    if any(span.kind == 'breath' for span in direction.spans):
        raise UnsupportedDirection(
            'No configured speech adapter can synthesize an authored breath yet. Keep it for export or replace it '
            'with an explicit silent pause; no silent fallback was applied.'
        )
    if any(span.kind == 'emphasis' for span in direction.spans) and profile.control_support.emphasis == 'unsupported':
        raise UnsupportedDirection(
            'The selected voice cannot execute word-emphasis spans. Use a model-interpreted instruction profile or '
            'an adapter with hidden-space steering (such as Official ZONOS3), or export the direction.'
        )
    if direction.controls and not profile.control_support.hidden_steering:
        raise UnsupportedDirection(
            'Hidden steering controls require an adapter with hidden-space steering (such as Official ZONOS3); '
            'export retains them.'
        )


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False, hide_input_in_errors=True)


class PassageAnchor(_Strict):
    start_line: Annotated[int, Field(ge=1)]
    end_line: Annotated[int, Field(ge=1)]
    paragraph_sha256: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]


class PauseSpan(_Strict):
    kind: Literal['pause']
    at: Annotated[int, Field(ge=0)]
    seconds: ExplicitPauseSeconds


class BreathSpan(_Strict):
    kind: Literal['breath']
    at: Annotated[int, Field(ge=0)]


class EmphasisSpan(_Strict):
    kind: Literal['emphasis']
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=1)]
    level: Literal['moderate', 'strong'] = 'moderate'


SpeechSpan = Annotated[PauseSpan | BreathSpan | EmphasisSpan, Field(discriminator='kind')]


class Direction(_Strict):
    anchor: PassageAnchor
    start: Annotated[int, Field(ge=0)] = 0
    end: Annotated[int, Field(ge=1)] | None = None
    profile_id: Annotated[str, Field(min_length=1, max_length=64)] | None = None
    instructions: Annotated[str, Field(max_length=2000)] = ''
    reader_note: Annotated[str, Field(max_length=2000)] = ''
    pause_before: ExplicitPauseSeconds = 0.0
    pause_after: ExplicitPauseSeconds | None = None
    prosody: SpeechProsody = Field(default_factory=SpeechProsody)
    spans: list[SpeechSpan] = Field(default_factory=list, max_length=100)
    controls: SteeringControlMap = Field(default_factory=dict, max_length=16)

    def applies_to_render(self) -> bool:
        return bool(not self.reader_note or self.instructions or self.profile_id or self.pause_before
                    or self.pause_after is not None or self.prosody.model_dump() or self.spans or self.controls)

    @model_serializer(mode='wrap')
    def serialize_direction(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data: dict[str, Any] = handler(self)
        if not self.reader_note:
            data.pop('reader_note', None)
        if not self.prosody.model_dump():
            data.pop('prosody', None)
        if not self.spans:
            data.pop('spans', None)
        if not self.controls:
            data.pop('controls', None)
        return data

    @field_validator('instructions')
    @classmethod
    def normalized_instructions(cls, value: str) -> str:
        return AudioProfile(instructions=value).instructions


class _Stored(_Strict):
    source_path: str
    direction: Direction


DirectionSchema = Literal['lixity-audio-directions/1', 'lixity-audio-directions/2',
                          'lixity-audio-directions/3', 'lixity-audio-directions/4']


class _State(_Strict):
    schema_version: DirectionSchema = 'lixity-audio-directions/1'
    entries: Annotated[list[_Stored], Field(max_length=10000)] = Field(default_factory=list)

    @model_validator(mode='after')
    def require_prosody_schema(self) -> _State:
        if not self.schema_version.endswith('/4') and any(row.direction.reader_note for row in self.entries):
            raise ValueError('Reader notes require direction schema lixity-audio-directions/4')
        if self.schema_version == 'lixity-audio-directions/1' and any(row.direction.prosody.model_dump() for row in self.entries):
            raise ValueError('Structured prosody requires direction schema lixity-audio-directions/2')
        if self.schema_version in ('lixity-audio-directions/1', 'lixity-audio-directions/2') and any(
                row.direction.spans or row.direction.controls for row in self.entries):
            raise ValueError('Speech spans and hidden steering require direction schema lixity-audio-directions/3')
        return self


@dataclass(frozen=True)
class SpeechExportInfo:
    """Provenance in the existing spoken projection, before substitutions.

    Export keeps authored ranges intact rather than splitting them for a model's
    transport limit. Offsets in substitutions are local to ``original_text``;
    ``start`` and ``end`` address the source paragraph's spoken projection.
    """

    original_text: str
    start: int
    end: int
    instructions: str
    direction: Direction | None
    substitutions: tuple[tuple[int, int, str], ...]
    kind: str
    chapter: int
    left_context: str = ''
    right_context: str = ''
    unsupported_phonemes: tuple[tuple[int, int, str], ...] = ()
    lexicon_respelling_fallback: bool = False


@dataclass(frozen=True)
class SpeechSegment:
    text: str
    profile: AudioProfile
    pause_before: float = 0.0
    pause_after: float = 0.0
    anchor: dict[str, Any] | None = None
    export_info: SpeechExportInfo | None = None


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':'), default=str).encode()).hexdigest()


def direction_id(direction: Direction) -> str:
    return _digest([direction.anchor.model_dump(), direction.start, direction.end])


def spoken_projection(text: str, *, skip_markers: bool = True) -> str:
    if skip_markers:
        text = re.sub(r'\[(TODO|PRÜFEN|ACHTUNG|SACHCHECK)[^\]]*\]', '', text, flags=re.IGNORECASE)
    return counting_inline_text(text).strip()


def speech_passages(text: str, language: str, project_config: Mapping[str, Any] | None = None,
                    *, skip_markers: bool = True) -> list[dict[str, Any]]:
    config, _resolved = resolve_document_config(text, language, project_config=project_config)
    return [{'anchor': paragraph_identity(p), 'chapter': p.chapter_num,
             'text': spoken_projection(p.text, skip_markers=skip_markers)}
            for p in document_paragraph_texts(text, config)]


def _boundary(text: str, index: int) -> bool:
    # Do not cut a combining sequence, variation selector or joined emoji.
    return index in (0, len(text)) or not (unicodedata.category(text[index]).startswith('M') or
            text[index] == '\u200d' or text[index - 1] == '\u200d')


def _passage_texts(passages: list[dict[str, Any]]) -> dict[str, str]:
    return {_digest(passage['anchor']): passage['text'] for passage in passages}


def _validate_range(direction: Direction, passages: Mapping[str, str]) -> str:
    key = _digest(direction.anchor.model_dump())
    content = passages.get(key)
    if content is None:
        raise ValueError('A directed passage changed or is stale; review its saved direction')
    end = direction.end if direction.end is not None else len(content)
    start = direction.start
    if not start < end <= len(content) or not _boundary(content, start) or not _boundary(content, end):
        raise ValueError('Direction range must select complete Unicode characters in the spoken passage')
    if not content[start:end].strip():
        raise ValueError('Direction range must contain spoken text')
    points: set[int] = set()
    emphasis: list[tuple[int, int]] = []
    for span in direction.spans:
        if isinstance(span, EmphasisSpan):
            if not start <= span.start < span.end <= end or not _boundary(content, span.start) or not _boundary(content, span.end):
                raise ValueError('Emphasis spans must select complete Unicode characters inside the direction range')
            if not content[span.start:span.end].strip():
                raise ValueError('Emphasis spans must contain spoken text')
            if any(span.start < other_end and other_start < span.end for other_start, other_end in emphasis):
                raise ValueError('Emphasis spans overlap; choose one emphasis range at a time')
            emphasis.append((span.start, span.end))
            continue
        if not start < span.at < end or not _boundary(content, span.at):
            raise ValueError('Internal pause and breath positions must stay inside the direction range at a Unicode boundary')
        if span.at in points:
            raise ValueError('Speech spans repeat an internal position')
        points.add(span.at)
        if isinstance(span, PauseSpan) and span.seconds <= 0:
            raise ValueError('Pause spans require a positive duration')
    return key


def _ranges(passages: Mapping[str, str], directions: list[Direction]) -> dict[str, list[Direction]]:
    result: dict[str, list[Direction]] = defaultdict(list)
    for direction in directions:
        result[_validate_range(direction, passages)].append(direction)
    for key, rows in result.items():
        rows.sort(key=lambda d: d.start)
        for a, b in pairwise(rows):
            if b.start < (a.end if a.end is not None else len(passages[key])):
                raise ValueError('Speech direction ranges overlap; choose one direction for each passage')
    return dict(result)


def _emphasis_profile(profile: AudioProfile, span: EmphasisSpan, *, for_export: bool) -> AudioProfile:
    """Compile one authored emphasis range without copying its prose into direction."""
    if for_export or profile.control_support.emphasis == 'unsupported':
        return profile
    if profile.engine == 'zonos3-official':
        dose = 2.0 if span.level == 'moderate' else 4.0
        return AudioProfile.model_validate({**profile.model_dump(), 'span_controls': {
            **profile.span_controls, 'emphasis_nv_nodur.emphasis': dose,
        }})
    instruction = (
        'Emphasize this passage with restrained stress while preserving the narrator, wording and pace.'
        if span.level == 'moderate' else
        'Emphasize this passage with clear, strong stress while preserving the narrator, wording and pace.'
    )
    return AudioProfile.model_validate({**profile.model_dump(),
                                        'instructions': combine_delivery(profile.instructions, instruction)})


def build_speech_plan(text: str, profile: AudioProfile, *, directions: list[Direction] | None = None,
                      profiles: Mapping[str, AudioProfile] | None = None, chapter: int | str | None = None,
                      project_config: Mapping[str, Any] | None = None,
                      skip_markers: bool = True, for_export: bool = False,
                      preview_at: int | Literal['first'] | Mapping[str, Any] | None = None,
                      draft_direction: Direction | None = None) -> list[SpeechSegment]:
    """Compile explicit ranges without interpreting author direction as prose.

    Export preserves source ranges and instructions independently of whether a
    selected synthesis adapter can render them. Render validation is unchanged.
    """
    from .speech import extract_audio_cues
    audio_event(get_logger('speech'), 'audio_access', component='renderer', feature='source_read',
                operation='read', stage='start', scope='chapter' if chapter is not None else 'manuscript')
    audio_settings = parse_audio_settings(project_config.get('audio'), language=profile.language) if project_config and project_config.get('audio') is not None else None
    common = audio_settings.pronunciations if audio_settings else {}
    matching = audio_settings.pronunciation_matching if audio_settings else None
    lexicon = audio_settings.pronunciation_lexicon.entries if audio_settings and audio_settings.pronunciation_lexicon else {}
    lexicon_terms = {term: term for term in lexicon}

    def effective_profile(selected: AudioProfile) -> AudioProfile:
        if not common:
            return selected
        return AudioProfile.model_validate({**selected.model_dump(),
                                            'pronunciations': {**common, **selected.pronunciations}})

    profile = effective_profile(profile)
    passages = speech_passages(text, profile.language, project_config, skip_markers=skip_markers)
    projections = _passage_texts(passages)
    cues = extract_audio_cues(text, profile.language, chapter, skip_markers, project_config, segment=False)
    audio_event(get_logger('speech'), 'audio_access', component='renderer', feature='source_read',
                operation='read', stage='finish', outcome='ok', item_count=len(passages))
    if draft_direction is not None and preview_at is None:
        raise ValueError('A draft direction requires a passage preview')
    if preview_at is not None:
        # A preview validates direction only for the selected spoken passage.
        preview_anchor: dict[str, Any] | None
        if isinstance(preview_at, Mapping):
            preview_anchor = dict(preview_at)
        else:
            preview_anchor = next((cue.anchor for cue in cues if cue.text and cue.anchor and (
                preview_at == 'first' or cue.anchor['start_line'] <= preview_at <= cue.anchor['end_line'])), None)
        if preview_anchor is None:
            raise ValueError('No anchored paragraph or list item found at the selected line or chapter; '
                             'quote blocks cannot currently be selected for preview')
        cues = [cue for cue in cues if cue.anchor == preview_anchor]
        if not cues:
            raise ValueError('Choose a displayed spoken paragraph')
        if draft_direction is not None and draft_direction.anchor.model_dump() != preview_anchor:
            raise ValueError('The draft direction belongs to a different or changed preview passage')
        # Keep stale directions at the selected lines visible as validation
        # errors. A stale hash on the selected passage is not a valid omission.
        directions = [entry for entry in directions or [] if (
            entry.anchor.start_line <= preview_anchor['end_line']
            and entry.anchor.end_line >= preview_anchor['start_line'])]
        if draft_direction is not None:
            directions.append(draft_direction)
    if not for_export:
        directions = [d for d in directions or [] if d.applies_to_render()]
    ranges = _ranges(projections, directions or [])
    if directions and not skip_markers:
        authored = _passage_texts(speech_passages(text, profile.language, project_config))
        if any(projections[key] != authored.get(key) for key in ranges):
            raise ValueError('Saved direction uses marker-stripped offsets; use --no-direction with --keep-markers')
    plan: list[SpeechSegment] = []
    matched: set[str] = set()
    continuous = (not for_export and preview_at is None and mlx_audio_uses_model_speed(profile)
                  and not profile.instructions and profile.paragraph_pause == DEFAULT_PARAGRAPH_PAUSE)
    previous_chapter: int | None = None
    maximum = speech_segment_limit(profile)
    for cue in cues:
        start_index = len(plan)
        anchor = cue.anchor
        key = _digest(anchor) if anchor else ''
        if key in projections:
            cue.text = projections[key]
        records = ranges.get(key, [])
        if records:
            matched.add(key)
        default_pause = profile.scene_pause if cue.kind == 'scene_break' else profile.paragraph_pause if cue.kind != 'heading' and cue.pause_after else cue.pause_after
        cursor = 0
        chunks: list[tuple[int, int, AudioProfile, float, float | None, Direction | None, str]] = []
        for d in records:
            if cursor < d.start:
                gap = cue.text[cursor:d.start]
                if gap.strip():
                    chunks.append((cursor, d.start, profile, 0.0, None, None, profile.instructions))
            selected = (profiles or {}).get(d.profile_id) if d.profile_id else profile
            if selected is None:
                raise ValueError('A saved direction references an unavailable voice profile')
            selected = effective_profile(selected)
            if not same_narrator(profile, selected):
                raise NarratorConflict()
            if not for_export:
                require_render_direction(selected, d.instructions or selected.instructions)
            if d.prosody.model_dump():
                if not selected.control_support.structured_prosody:
                    if not for_export:
                        raise ValueError('Structured prosody requires IMS-Toucan; choose a compatible profile or export the direction')
                else:
                    selected = AudioProfile.model_validate({**selected.model_dump(), 'prosody': {
                        **selected.prosody.model_dump(), **d.prosody.model_dump(),
                    }})
            instructions = combine_delivery(selected.instructions, d.instructions)
            if not for_export:
                require_render_spans(selected, d)
                if d.controls:
                    selected = AudioProfile.model_validate({**selected.model_dump(), 'controls': {
                        **selected.controls, **d.controls,
                    }})
            if not for_export or selected.control_support.direction == 'model_interpreted':
                try:
                    selected = AudioProfile.model_validate({**selected.model_dump(), 'instructions': instructions})
                except ValidationError:
                    if not for_export:
                        raise
                    # Two valid authored instructions can exceed a render
                    # profile's combined length limit. Export retains both in
                    # metadata and keeps the original profile fully validated.
            end = d.end if d.end is not None else len(cue.text)
            chunks.append((d.start, end, selected, d.pause_before, d.pause_after, d, instructions))
            cursor = end
        if cursor < len(cue.text) or not chunks:
            chunks.append((cursor, len(cue.text), profile, 0.0, None, None, profile.instructions))
        lexicon_matches = iter(phoneme_spans(cue.text, lexicon_terms))
        lexicon_match = next(lexicon_matches, None)
        for _index, (chunk_start, chunk_end, chunk_profile, before, after, direction, instructions) in enumerate(chunks):
            atomic: list[tuple[int, int, AudioProfile, float, float]] = []
            if direction is None or not direction.spans:
                atomic.append((chunk_start, chunk_end, chunk_profile, 0.0, 0.0))
            else:
                points: dict[int, list[PauseSpan | BreathSpan]] = {}
                boundaries = {chunk_start, chunk_end}
                for span in direction.spans:
                    if isinstance(span, EmphasisSpan):
                        boundaries.update((span.start, span.end))
                    else:
                        points.setdefault(span.at, []).append(span)
                        boundaries.add(span.at)
                ordered = sorted(boundaries)
                for position, point in enumerate(ordered):
                    if position and ordered[position - 1] < point:
                        left, right = ordered[position - 1], point
                        if cue.text[left:right].strip():
                            emphasis = next((span for span in direction.spans
                                             if isinstance(span, EmphasisSpan)
                                             and span.start <= left and right <= span.end), None)
                            atomic_profile = _emphasis_profile(chunk_profile, emphasis, for_export=for_export) if emphasis else chunk_profile
                            atomic.append((left, right, atomic_profile, 0.0, 0.0))
                    for span in points.get(point, []):
                        seconds = span.seconds if isinstance(span, PauseSpan) else 0.0
                        atomic.append((point, point, chunk_profile, 0.0, seconds))
            for atomic_index, (start, end, atomic_profile, internal_before, internal_after) in enumerate(atomic):
                effective = atomic_profile
                if not for_export:
                    require_render_direction(effective, effective.instructions)
                if start == end:
                    info = SpeechExportInfo('', start, end, instructions, direction, (), cue.kind,
                                            cue.chapter_num) if for_export else None
                    pause = internal_after
                    if atomic_index == len(atomic) - 1:
                        pause = after if after is not None else (effective.paragraph_pause if cue.kind not in ('heading', 'scene_break') else default_pause)
                    plan.append(SpeechSegment('', effective, before if atomic_index == 0 else 0.0,
                                              pause, anchor, info))
                    continue
                raw_content = cue.text[start:end]
                left_context, right_context = cue.text[start - 1:start] if start else '', cue.text[end:end + 1]
                legacy = pronunciation_spans(
                    raw_content, effective.pronunciations,
                    case_sensitive=matching.case_sensitive if matching else True,
                    whole_words=matching.whole_words if matching else False,
                    left_context=left_context, right_context=right_context,
                )
                selected_spans: list[tuple[int, int, str]] = []
                selected_phonemes: dict[str, str] = {}
                expected_phonemes: dict[tuple[int, int], str] = {}
                unsupported_phonemes: dict[tuple[int, int], str] = {}
                respelling_fallback = False
                while lexicon_match is not None and lexicon_match[0] < end:
                    term_start, term_end, term = lexicon_match
                    if term_start < start or term_end > end:
                        raise ValueError('A passage direction or speech span splits a pronunciation term; select the whole term')
                    term_range = term_start - start, term_end - start
                    entry = lexicon[term]
                    spoken = term
                    if entry.ipa is not None and effective.control_support.phonemes:
                        selected_phonemes[term] = entry.ipa
                        expected_phonemes[term_range] = entry.ipa
                    elif entry.respelling is not None:
                        spoken = entry.respelling
                        respelling_fallback |= entry.ipa is not None
                    elif entry.ipa is not None:
                        if not for_export:
                            raise ValueError('The selected voice cannot use a pronunciation entry with only IPA; '
                                             'choose an IPA-capable voice or supply an explicit respelling')
                        unsupported_phonemes[term_range] = entry.ipa
                    selected_spans.append((*term_range, spoken))
                    lexicon_match = next(lexicon_matches, None)
                if selected_phonemes:
                    effective = AudioProfile.model_validate({**effective.model_dump(),
                        'phonemes': {**effective.phonemes, **selected_phonemes}})
                substitutions = merge_pronunciation_spans(legacy, selected_spans)
                content = apply_pronunciation_spans(raw_content, substitutions)
                if expected_phonemes and not set(project_phoneme_spans(substitutions, expected_phonemes)).issubset(
                    phoneme_spans(content, effective.phonemes)
                ):
                    raise ValueError('A profile pronunciation conflicts with the project IPA entry on this passage')
                info = None
                if for_export:
                    previous_spans = set(legacy)
                    info = SpeechExportInfo(
                        original_text=raw_content, start=start, end=end,
                        instructions=instructions,
                        direction=direction, substitutions=tuple(
                            (left, right, replacement) for left, right, replacement in substitutions
                            if (left, right, replacement) in previous_spans or raw_content[left:right] != replacement
                        ), kind=cue.kind, chapter=cue.chapter_num,
                        left_context=left_context, right_context=right_context,
                        unsupported_phonemes=project_phoneme_spans(substitutions, unsupported_phonemes),
                        lexicon_respelling_fallback=respelling_fallback,
                    )
                pieces = [content] if for_export else segment_speech_text(content, effective)
                for n, piece in enumerate(pieces):
                    pause = 0.0
                    if n == len(pieces) - 1 and atomic_index == len(atomic) - 1:
                        pause = after if after is not None else (effective.paragraph_pause if cue.kind not in ('heading', 'scene_break') else default_pause)
                    plan.append(SpeechSegment(piece, effective,
                                              before if atomic_index == 0 and n == 0 else internal_before,
                                              pause if n == len(pieces) - 1 else internal_after,
                                              anchor, info))
        # Default paragraph spacing can be spoken by the model within a block.
        # Keep whole paragraphs together and preserve authored boundaries.
        if (continuous and not records and cue.kind in ('narrative', 'dialogue')
                and len(plan) == start_index + 1 and plan[-1].text
                and plan[-1].pause_before == 0 and plan[-1].pause_after == DEFAULT_PARAGRAPH_PAUSE):
            current = plan[-1]
            if previous_chapter == cue.chapter_num:
                previous = plan[-2]
                combined = previous.text + ' ' + current.text
                if previous.profile == current.profile and len(combined) <= maximum:
                    plan[-2] = replace(previous, text=combined, pause_after=current.pause_after, anchor=None)
                    plan.pop()
            previous_chapter = cue.chapter_num
        else:
            previous_chapter = None
    # A valid anchor must never silently disappear due to a projection mismatch.
    unmatched = ranges.keys() - matched
    if unmatched:
        selected_chapters = {cue.chapter_num for cue in cues}
        if any(_digest(p['anchor']) in unmatched for p in passages if chapter is None or p['chapter'] in selected_chapters):
            raise ValueError('A directed passage cannot be matched to the spoken projection')
    if preview_at is not None and not for_export and sum(len(row.text) for row in plan) > MAX_PREVIEW_CHARS:
        raise ValueError(f'Passage preview exceeds {MAX_PREVIEW_CHARS} characters; render the chapter')
    audio_event(get_logger('speech'), 'audio_plan', component='renderer', feature='plan_compile', stage='finish',
                outcome='ok', scope='preview' if preview_at is not None else 'chapter' if chapter is not None else 'manuscript',
                spoken_segment_count=sum(bool(row.text) for row in plan),
                pause_cue_count=sum(bool(row.pause_before or row.pause_after) for row in plan),
                directed_segment_count=sum(bool(row.export_info and row.export_info.direction) for row in plan),
                profile_count=len({row.profile.model_dump_json() for row in plan}),
                reference_count=len({row.profile.reference_id for row in plan if row.profile.reference_id}),
                has_controls=any(has_span_controls(row) for row in plan))
    return plan


def segment_speech_text(text: str, profile: AudioProfile) -> list[str]:
    """Keep phonetic rules intact while respecting adapter fragment limits."""
    from .speech import _speech_segments
    from .speech_profiles import speech_segment_limit

    maximum = speech_segment_limit(profile)
    if profile.phonemes:
        return phonetic_segments(text, profile.phonemes, maximum=maximum) or ['']
    return _speech_segments(text, profile.language, maximum=maximum) or ['']


def has_extended_controls(row: SpeechSegment) -> bool:
    """Whether serialization needs the phonetic/structured-controls contract."""
    support = row.profile.control_support
    return bool(support.phonemes or support.structured_prosody or support.hidden_steering
                or row.profile.phonemes or row.profile.prosody.model_dump()
                or row.profile.controls or row.profile.span_controls
                or (row.export_info and (row.export_info.unsupported_phonemes or
                    (row.export_info.direction and (row.export_info.direction.prosody.model_dump()
                        or row.export_info.direction.spans or row.export_info.direction.controls)))))


def segment_prosody(row: SpeechSegment) -> dict[str, float]:
    """Retain authored export controls even for a worker that cannot apply them."""
    result = row.profile.prosody.model_dump()
    if row.export_info and row.export_info.direction:
        result.update(row.export_info.direction.prosody.model_dump())
    return result


def has_span_controls(row: SpeechSegment) -> bool:
    """Whether the plan carries passage spans or official hidden steering."""
    return bool(row.profile.controls or row.profile.span_controls
                or (row.export_info and row.export_info.direction
                    and (row.export_info.direction.spans or row.export_info.direction.controls)))


def plan_json(plan: list[SpeechSegment], *, ignore_direction: bool | None = None,
              direction_view: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Keep legacy plans unchanged; version explicit phonetic/structured controls."""
    support = [row.profile.control_support for row in plan]
    extended = any(has_extended_controls(row) for row in plan)
    span_extended = any(has_span_controls(row) for row in plan)
    segments = []
    for row in plan:
        pieces = segment_speech_text(row.text, row.profile) if row.export_info else [row.text]
        for index, piece in enumerate(pieces):
            direction = row.export_info.direction if row.export_info else None
            segments.append({'text': piece, 'profile': row.profile.model_dump(),
                             'pause_before': row.pause_before if index == 0 else 0.0,
                             'pause_after': row.pause_after if index == len(pieces) - 1 else 0.0,
                             'anchor': row.anchor,
                             **({'prosody': segment_prosody(row)} if segment_prosody(row) else {}),
                             **({'instructions': row.export_info.instructions}
                                if row.export_info and row.export_info.instructions != row.profile.instructions else {}),
                             **({'direction': direction.model_dump()}
                                if direction and (direction.spans or direction.controls) else {})})
    anchors = {_digest(row.anchor) for row in plan if row.anchor}
    saved_instructions = None if direction_view is None else sum(
        1 for entry in direction_view['directions']
        if entry.get('instructions') and not entry['stale'] and _digest(entry['anchor']) in anchors
    )
    instructions = 'model-interpreted' if all(item.direction == 'model_interpreted' for item in support) else 'unsupported'
    return {'schema_version': 'lixity-speech-plan/3' if span_extended else 'lixity-speech-plan/2' if extended else POLICY,
            **({'run_summary': {
                'saved_direction': 'ignored' if ignore_direction else 'enabled',
                'matching_saved_instructions': saved_instructions,
                'pronunciation_substitutions': sum(len(row.export_info.substitutions) for row in plan if row.export_info),
                'pause_seconds': sum(row.pause_before + row.pause_after for row in plan),
            }} if ignore_direction is not None else {}),
            'controls': {'instructions': instructions, 'pauses': 'explicit-silence',
                         'phonemes': any(item.phonemes for item in support), 'ssml': False,
                          'emphasis': any(item.emphasis != 'unsupported' for item in support),
                          'breaths': any(item.breaths != 'unsupported' for item in support),
                          'hidden_steering': any(item.hidden_steering for item in support)},
            'segments': segments}


def plan_to_ssml(plan: list[SpeechSegment], *, default_lang: str = 'en') -> str:
    """Return SSML markup; use ``ssml_export`` to also inspect export warnings."""
    from .speech_export import ssml_export

    return str(ssml_export(plan, default_lang=default_lang)['ssml'])


def _read(root: Path) -> tuple[_State, str]:
    repo = Repository(root)
    try:
        raw = repo.read(repo.safe(root / '.lixity/audio-directions.json'), maximum=MAX_BYTES)
    except FileNotFoundError:
        return _State(), hashlib.sha256(b'').hexdigest()
    state = _State.model_validate_json(raw)
    keys = [(e.source_path, direction_id(e.direction)) for e in state.entries]
    if len(keys) != len(set(keys)):
        raise ValueError('Speech direction state repeats a range')
    return state, hashlib.sha256(raw).hexdigest()


def direction_snapshot(project: str | Path) -> str:
    """Read the bounded ledger identity without parsing manuscript paragraphs."""
    return _read(Path(project).resolve())[1]


def _render_digest(directions: list[Direction]) -> str:
    return _digest([d.model_dump(exclude={'reader_note'}) for d in directions if d.applies_to_render()])


def render_direction_snapshot(project: Path, source_path: str) -> str:
    state, _ = _read(project)
    return _render_digest([entry.direction for entry in state.entries if entry.source_path == source_path])


def check_profile_removals(project: str | Path, audio: object) -> None:
    """Reject removal of profiles still referenced by any retained direction.

    Call under the project's repository writer lock, immediately before committing
    the prepared project settings. This includes stale and other-source entries.
    """
    root = Path(project).resolve()
    previous = parse_audio_settings(read_explicit_project_config(root).get('audio')).profiles
    replacement = parse_audio_settings(audio).profiles
    removed = previous.keys() - replacement.keys()
    if removed:
        state, _ = _read(root)
        if any(entry.direction.profile_id in removed for entry in state.entries):
            raise VoiceProfileInUse()


def direction_state(project: str | Path, source: str | Path, *, language: str = 'en') -> dict[str, Any]:
    root = Path(project).resolve()
    path = Path(source).resolve()
    relative = path.relative_to(root).as_posix()
    text, source_hash = FileUtils.read_source_snapshot(str(path))
    settings = read_explicit_project_config(root)
    state, digest = _read(root)
    passages = speech_passages(text, language, settings)
    projections = _passage_texts(passages)
    directions = []
    for entry in state.entries:
        if entry.source_path != relative:
            continue
        try:
            _validate_range(entry.direction, projections)
            stale = False
        except ValueError:
            stale = True
        directions.append({**entry.direction.model_dump(), 'id': direction_id(entry.direction), 'stale': stale})
    view_version = state.schema_version.replace('audio-directions/', 'audio-direction-view/')
    return {'schema_version': view_version, 'source_sha256': source_hash,
            'settings_sha256': _digest(settings), 'direction_sha256': digest,
            'render_direction_sha256': _render_digest([e.direction for e in state.entries if e.source_path == relative]),
            'source_path': relative, 'passages': passages, 'directions': directions}


def saved_directions(view: Mapping[str, Any]) -> list[Direction]:
    return [Direction.model_validate({k:v for k,v in item.items() if k not in ('id','stale')})
            for item in view['directions']]


def save_direction(project: str | Path, source: str | Path, value: Mapping[str, Any] | None, *,
                   expected_source_sha256: str, expected_settings_sha256: str,
                   expected_direction_sha256: str, language: str = 'en', remove_id: str | None = None,
                   replace_id: str | None = None) -> dict[str, Any]:
    root = Path(project).resolve()
    repo = Repository(root)
    with repo.locked():
        current = direction_state(root, source, language=language)
        def check() -> None:
            latest = direction_state(root, source, language=language)
            if any(latest[k] != v for k,v in (('source_sha256',expected_source_sha256),
                    ('settings_sha256',expected_settings_sha256), ('direction_sha256',expected_direction_sha256))):
                raise ResearchConflictError('Manuscript, settings or speech directions changed; reload before saving')
        check()
        state, _digest_before = _read(root)
        if (value is None) == (remove_id is None) or (value is None and replace_id is not None):
            raise ValueError('Choose one direction to save or remove')
        if value is not None:
            d = Direction.model_validate(value)
            settings = read_explicit_project_config(root)
            audio = parse_audio_settings(settings.get('audio'), language=language)
            profiles = audio.profiles
            if d.profile_id is not None and d.profile_id not in profiles:
                raise ValueError('Choose an existing saved voice profile')
            if (d.profile_id is not None and audio.selected in profiles
                    and not same_narrator(profiles[audio.selected], profiles[d.profile_id])):
                raise NarratorConflict()
            if replace_id is not None and not any(e.source_path == current['source_path'] and direction_id(e.direction) == replace_id for e in state.entries):
                raise ValueError('Choose an existing direction to replace')
            target_id = replace_id if replace_id is not None else direction_id(d)
        else:
            if remove_id is None:
                raise ValueError("Choose an existing direction to remove")
            target_id = remove_id
        retained = [e for e in state.entries if not (e.source_path == current['source_path'] and direction_id(e.direction) == target_id)]
        if value is None and len(retained) == len(state.entries):
            raise ValueError('Choose an existing direction to remove')
        if value is not None:
            remaining = [e.direction for e in retained if e.source_path == current['source_path']]
            # Stale records are preserved for explicit review, not silently reassigned.
            projections = _passage_texts(current['passages'])
            fresh = [item for item in remaining if _digest(item.anchor.model_dump()) in projections]
            _ranges(projections, [*fresh, d])
            retained.append(_Stored(source_path=current['source_path'], direction=d))
        retained.sort(key=lambda e: (e.source_path, e.direction.anchor.start_line, e.direction.start, e.direction.end or 0))
        version: DirectionSchema = (
            'lixity-audio-directions/4' if any(entry.direction.reader_note for entry in retained)
            or state.schema_version.endswith('/4') else
            'lixity-audio-directions/3' if any(entry.direction.spans or entry.direction.controls for entry in retained)
            or state.schema_version.endswith('/3') else
            'lixity-audio-directions/2' if any(entry.direction.prosody.model_dump() for entry in retained)
            or state.schema_version.endswith('/2') else 'lixity-audio-directions/1'
        )
        updated = _State(schema_version=version, entries=retained)
        raw = updated.model_dump_json(indent=2).encode()
        if len(raw) > MAX_BYTES:
            raise ValueError('Speech direction state exceeds 4 MiB')
        FileUtils.atomic_write_bytes_if_changed(str(repo.safe(root / '.lixity/audio-directions.json')), raw, before_replace=check)
    return direction_state(root, source, language=language)
