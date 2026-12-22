"""Privacy-safe structured audio events with a strict primitive-field registry."""

from __future__ import annotations

import logging
import math
import re
import time
from contextvars import ContextVar
from secrets import token_hex
from typing import Any

from .log import diagnostic_id, log_event
from .speech_engines import POKKA_VOICES, SPEECH_ENGINES

SCHEMA = 'lixity-audio-event/1'
_KNOWN_ENGINES = frozenset((*SPEECH_ENGINES, 'unknown'))
_EVENTS = frozenset({
    'render_start', 'render_end', 'render_plan', 'render_summary', 'segment_start', 'segment_end',
    'audio_access', 'audio_plan', 'audio_reference', 'audio_cache', 'audio_synthesis',
    'audio_assembly', 'audio_profile_switch', 'audio_publish', 'audio_artifact', 'audio_site_export',
    'zonos_official_generation', 'zonos_recovery',
    'audio_invalid_event',
})
_ID = re.compile(r'^[0-9a-f]{16}$')
_CODE = re.compile(r'^[a-z][a-z0-9_]{0,63}$')

_STRINGS = {
    'component': {'cli', 'server', 'renderer', 'cache', 'reference', 'provider', 'worker', 'assembly', 'artifact', 'publication', 'ui'},
    'feature': {'source_read', 'plan_compile', 'segment_reuse', 'synthesis', 'reference_flow', 'embedding', 'pause', 'tempo', 'level', 'fade', 'encode', 'publish', 'render', 'settings', 'site_export'},
    'stage': {'start', 'finish', 'queued', 'running', 'finished'},
    'outcome': {'ok', 'hit', 'miss', 'skipped', 'failed', 'cancelled', 'stale', 'unknown', 'created', 'reused'},
    'data_kind': {'manuscript', 'project_config', 'direction', 'reference', 'cache', 'artifact'},
    'operation': {'read', 'write', 'validate', 'materialize', 'send', 'receive', 'lookup', 'store', 'prune'},
    'engine': _KNOWN_ENGINES,
    'target': {'local', 'jetson', 'provider', 'unknown'},
    'transport': {'native_loopback', 'native_ssh', 'external_http', 'isolated_process', 'assembly', 'cache', 'none', 'unknown'},
    'cache_mode': {'disabled', 'enabled', 'fresh'},
    'cache_phase': {'preflight', 'lookup', 'store', 'prune'},
    'cache_outcome': {'hit', 'miss', 'disabled', 'fresh', 'stored', 'evicted', 'invalid'},
    'reference_mode': {'none', 'single', 'set', 'default', 'project'},
    'embedding_outcome': {'hit', 'miss', 'created', 'invalid', 'not_used'},
    'assembly_step': {'pause', 'tempo', 'level', 'fade', 'encode', 'publish'},
    'tempo_implementation': {'model', 'ffmpeg', 'none'},
    'output_format': {'wav', 'mp3'},
    'origin': {'generated', 'imported'},
    'error_kind': {'none', 'cancelled', 'interrupted', 'timeout', 'missing', 'validation', 'io', 'runtime', 'other'},
    'speaker_mode': {'reference', 'embedding'},
    'decoder': {'keep2_plain', 'full_mr'},
    'level_mode': {'bounded_rms', 'peak_only', 'none'},
    'plan_source': {'supplied', 'compiled'},
    'scope': {'preview', 'chapter', 'manuscript', 'passage'},
    'status': {'success', 'error', 'cancelled', 'ready', 'running', 'pending', 'stale'},
    'cache': {'hit', 'miss', 'disabled', 'fresh', 'unknown'},
    'requested_engine': _KNOWN_ENGINES,
    'voice': {'Vivian', 'Serena', 'Uncle_Fu', 'Dylan', 'Eric', 'Ryan', 'Aiden', 'Ono_Anna', 'Sohee', 'design',
              'reference', 'thorsten', 'unknown', *(voice for presets in POKKA_VOICES.values() for voice in presets)},
    'language': {'zh', 'en', 'ja', 'ko', 'de', 'fr', 'ru', 'pt', 'es', 'it', 'nl', 'unknown'},
    'error': {'none', 'cancelled', 'interrupted', 'timeout', 'missing', 'validation', 'io', 'runtime', 'other'},
}
_BOOLS = {
    'has_instruction', 'has_description', 'has_reference', 'has_prosody', 'has_controls',
    'instruction_changed', 'description_changed', 'reference_changed', 'pronunciation_changed',
    'prosody_changed', 'controls_changed', 'tempo_changed', 'pause_changed', 'sampling_changed',
    'decoder_changed', 'speaker_mode_changed', 'engine_changed', 'voice_changed', 'language_changed',
    'profile_changed', 'delivery_preserved', 'peak_limited', 'fade_in', 'fade_out',
    'model_identity_checked', 'voice_identity_checked', 'retained', 'include_audio', 'x_vector_only',
}
_NUMBERS = {
    'seq', 'segments', 'duration_ms', 'request_bytes', 'response_bytes', 'audio_bytes', 'output_bytes',
    'audio_duration_ms', 'output_duration_ms', 'http_status', 'token_count', 'segment_index',
    'segment_count', 'profile_count', 'reference_count', 'part_count', 'fallback_index',
    'aggregation_version', 'embedding_dimensions', 'materialized_bytes', 'entry_bytes',
    'evicted_count', 'evicted_bytes', 'item_count', 'pause_before_ms', 'pause_after_ms', 'tempo',
    'level_active_rms_dbfs', 'level_gain_db', 'level_sample_peak_dbfs', 'fade_in_ms', 'fade_out_ms',
    'pcm_start_ms', 'pcm_end_ms', 'frames', 'chapter', 'track_count', 'generated_track_count',
    'imported_track_count', 'chapter_cap', 'control_count', 'span_control_count', 'seed',
    'temperature', 'max_gain_db', 'spoken_segment_count', 'pause_cue_count', 'directed_segment_count',
    'pronunciation_rule_count', 'phoneme_rule_count', 'cache_hits', 'cache_misses',
    'unleveled_segments', 'peak_limited_segments', 'profile_switches', 'invalid_field_count',
}
_IDS = {'id', 'span_id', 'parent_span_id'}
_KNOWN_FIELDS = frozenset(_STRINGS) | _BOOLS | _NUMBERS | _IDS | {'reason'}
_RESERVED = {'event', 'schema_version', 'timestamp', 'level', 'logger', 'message', 'exception'}
_SEQUENCE: ContextVar[tuple[str, int] | None] = ContextVar('lixity_audio_sequence', default=None)


def new_span_id() -> str:
    """Create a random operation identifier unrelated to project data."""
    return token_hex(8)


def _sequence(identifier: str | None) -> int:
    current = _SEQUENCE.get()
    number = 1 if current is None or current[0] != identifier else current[1] + 1
    if identifier is not None:
        _SEQUENCE.set((identifier, number))
    return number


def _primitive(key: str, value: Any) -> str | bool | int | float | None:
    if key in _RESERVED or value is None:
        return None
    if key in _IDS:
        return value if isinstance(value, str) and _ID.fullmatch(value) else None
    if (key in {'instruction_changed', 'description_changed', 'reference_changed'}
            and isinstance(value, str) and value in ('first', 'true', 'false')):
        return value
    if key in _BOOLS:
        return value if type(value) is bool else None
    if key in _NUMBERS:
        if key == 'tempo' and value == 'unknown':
            return 'unknown'
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return None
        return int(value) if isinstance(value, int) else float(value)
    if key == 'reason':
        return value if isinstance(value, str) and _CODE.fullmatch(value) else None
    if key in _STRINGS:
        return value if isinstance(value, str) and value in _STRINGS[key] else None
    return None


def audio_event(logger: logging.Logger, event: str, level: int = logging.DEBUG, **fields: Any) -> str | None:
    """Emit one allowlisted event; unknown fields and objects are never serialized."""
    identifier = fields.get('id') if isinstance(fields.get('id'), str) and _ID.fullmatch(fields['id']) else diagnostic_id()
    event_name = event if event in _EVENTS else 'audio_invalid_event'
    safe: dict[str, Any] = {'schema_version': SCHEMA, 'event': event_name}
    if identifier is not None:
        safe['id'] = identifier
        safe['seq'] = _sequence(identifier)
    invalid = 0
    for key, value in fields.items():
        if key in {'id', 'seq'}:
            continue
        if value is None and key in _KNOWN_FIELDS:
            continue
        primitive = _primitive(key, value)
        if primitive is None:
            invalid += 1
        else:
            safe[key] = primitive
    if invalid:
        safe['invalid_field_count'] = invalid
    event_name = safe.pop('event')
    log_event(logger, event_name, level, **safe)
    span = safe.get('span_id')
    return span if isinstance(span, str) else None


class AudioOperation:
    """Bound one start/finish pair with random span and parent identifiers."""

    def __init__(self, logger: logging.Logger, event: str, *, component: str, feature: str,
                 level: int = logging.DEBUG, **fields: Any) -> None:
        self.logger, self.event, self.component, self.feature, self.level = logger, event, component, feature, level
        self.fields = fields
        self.span_id = new_span_id()
        self.started = 0.0

    def __enter__(self) -> str:
        self.started = time.monotonic()
        audio_event(self.logger, self.event, self.level, component=self.component, feature=self.feature,
                    stage='start', span_id=self.span_id, parent_span_id=diagnostic_id(), **self.fields)
        return self.span_id

    def __exit__(self, _type: Any, _value: Any, _traceback: Any) -> None:
        audio_event(self.logger, self.event, self.level, component=self.component, feature=self.feature,
                    stage='finish', span_id=self.span_id, parent_span_id=diagnostic_id(),
                    duration_ms=round((time.monotonic() - self.started) * 1000), **self.fields)


def profile_fields(profile: Any) -> dict[str, Any]:
    """Project one validated profile to non-sensitive counters and booleans."""
    return {
        'engine': getattr(profile, 'engine', 'unknown'),
        'has_instruction': bool(getattr(profile, 'instructions', '')),
        'has_description': bool(getattr(profile, 'voice_description', '')),
        'has_reference': bool(getattr(profile, 'reference_id', '')),
        'has_prosody': bool(getattr(getattr(profile, 'prosody', None), 'model_dump', dict)()),
        'has_controls': bool(getattr(profile, 'controls', {}) or getattr(profile, 'span_controls', {})),
        'pronunciation_rule_count': len(getattr(profile, 'pronunciations', {})),
        'phoneme_rule_count': len(getattr(profile, 'phonemes', {})),
        'tempo': getattr(profile, 'speed', None),
    }


def reference_fields(reference: Any) -> dict[str, Any]:
    """Describe reference shape without IDs, transcripts, paths or audio bytes."""
    if reference is None:
        return {'reference_mode': 'none', 'part_count': 0}
    from .speech_references import SpeechReferenceSet

    if isinstance(reference, SpeechReferenceSet):
        return {'reference_mode': 'set', 'part_count': len(reference.parts),
                'fallback_index': reference.fallback_part_index}
    return {'reference_mode': 'single', 'part_count': 1}
