"""Explicit experimental client for the official local ZONOS3 v2 API.

The adapter never falls back between reference and embedding conditioning. It
accepts only hidden-space controls, keeps project references in an ephemeral
server session and records content-free transport diagnostics.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import math
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from secrets import token_hex
from typing import Any

from .audio_pcm import read_pcm_wav
from .log import get_logger
from .speech_observability import audio_event
from .speech_profiles import (
    ZONOS3_OFFICIAL_CHECKPOINT,
    ZONOS3_OFFICIAL_LANGUAGE_CODES,
    AudioProfile,
)
from .speech_providers import (
    MAX_RESPONSE_BYTES,
    REQUEST_TIMEOUT_SECONDS,
    _normalize_wav,
    no_redirect_opener,
    speech_endpoint,
    validate_resolved_endpoint,
)
from .speech_worker import MAX_BASE_REQUEST_BYTES, validate_voice_reference

ADAPTER_ID = "lixity-zonos3-official/1"
_MAX_JSON_BYTES = 1024 * 1024
_CAPABILITY_TTL_SECONDS = 30.0
_CONTROL_LIMITS: dict[str, tuple[float, float]] = {
    "delivery.whisper": (-2.0, 2.0),
    "delivery.loud": (-2.0, 2.0),
    "delivery.tempo": (-2.0, 2.0),
    "delivery.conversational": (-2.0, 2.0),
    "expressive.expressive": (0.0, 2.0),
    "mood.arousal": (-4.0, 4.0),
    "mood.loudness": (-4.0, 4.0),
    "mood.tempo": (-4.0, 4.0),
    "emphasis_nv_nodur.emphasis": (0.0, 4.0),
}
_SPAN_ONLY = frozenset({"emphasis_nv_nodur.emphasis"})


class ZonosOfficialError(RuntimeError):
    """A bounded official-server failure with a stable diagnostic category."""

    def __init__(self, code: str, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


def official_endpoint(base_url: str, route: str) -> str:
    """Validate one explicit base URL and derive an official v2 route."""
    validated = speech_endpoint(base_url)
    parsed = urllib.parse.urlsplit(validated)
    path = parsed.path
    if path.endswith('/v1/audio/speech'):
        path = path[:-len('/v1/audio/speech')]
    elif path.endswith('/audio/speech'):
        path = path[:-len('/audio/speech')]
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, path + route, '', ''))


def _language(profile: AudioProfile) -> str:
    return ZONOS3_OFFICIAL_LANGUAGE_CODES.get(profile.language, profile.language)


def _headers(profile: AudioProfile, *, session_id: str | None = None,
             accept: str = 'application/json') -> dict[str, str]:
    headers = {'Accept': accept}
    if profile.api_key_env is not None:
        key = os.environ.get(profile.api_key_env)
        if not key or any(ord(char) < 33 or ord(char) > 126 for char in key):
            raise ZonosOfficialError('missing_credential', 'Official ZONOS3 credential is missing or invalid')
        headers['Authorization'] = 'Bearer ' + key
    if session_id is not None:
        headers['X-TTS-Session-ID'] = session_id
    return headers


def _open(opener: Any, endpoint: str, *, payload: bytes | None, headers: dict[str, str],
          maximum: int, timeout: int = REQUEST_TIMEOUT_SECONDS) -> tuple[Any, int]:
    try:
        validate_resolved_endpoint(endpoint)
    except OSError:
        if opener is None:
            raise ZonosOfficialError('connection_error', 'Official ZONOS3 endpoint could not be resolved') from None
    request = urllib.request.Request(endpoint, data=payload, headers=headers)  # noqa: S310 - explicit validated local provider
    try:
        return no_redirect_opener(opener).open(request, timeout=timeout), maximum
    except urllib.error.HTTPError as exc:
        status = exc.code
        exc.close()
        raise ZonosOfficialError('http_error', 'Official ZONOS3 rejected the request', status=status) from None
    except Exception:  # noqa: BLE001 - transport adapters must not expose private request data
        raise ZonosOfficialError('connection_error', 'Official ZONOS3 request failed') from None


def _read_limited(response: Any, maximum: int) -> bytes:
    size = response.headers.get('Content-Length')
    if size is not None:
        try:
            declared = int(size)
        except ValueError:
            raise ZonosOfficialError('invalid_response', 'Official ZONOS3 returned an invalid size') from None
        if not 0 < declared <= maximum:
            raise ZonosOfficialError('invalid_response', 'Official ZONOS3 response exceeds its bound')
    data = response.read(maximum + 1)
    if not isinstance(data, bytes) or len(data) > maximum:
        raise ZonosOfficialError('invalid_response', 'Official ZONOS3 response exceeds its bound')
    return data


def _request_json(profile: AudioProfile, endpoint: str, *, opener: Any = None,
                  payload: Mapping[str, Any] | None = None, session_id: str | None = None,
                  maximum: int = _MAX_JSON_BYTES) -> dict[str, Any]:
    headers = _headers(profile, session_id=session_id)
    body = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
        if len(body) > maximum:
            raise ZonosOfficialError('request_too_large', 'Official ZONOS3 request exceeds its bound')
    response, limit = _open(opener, endpoint, payload=body, headers=headers, maximum=maximum)
    with response:
        if response.status != 200:
            raise ZonosOfficialError('http_error', 'Official ZONOS3 returned an unexpected status', status=response.status)
        if response.headers.get_content_type() != 'application/json':
            raise ZonosOfficialError('invalid_response', 'Official ZONOS3 returned a non-JSON response')
        raw = _read_limited(response, limit)
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        raise ZonosOfficialError('invalid_response', 'Official ZONOS3 returned invalid JSON') from None
    if not isinstance(value, dict):
        raise ZonosOfficialError('invalid_response', 'Official ZONOS3 returned an invalid JSON object')
    return value


_capability_lock = threading.Lock()
_capability_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_speaker_lock = threading.Lock()
_speaker_cache: dict[tuple[str, str, str], tuple[str, str, tuple[str, ...], tuple[str, ...]]] = {}


def _clear_capability_cache() -> None:
    with _capability_lock:
        _capability_cache.clear()


def _capabilities(profile: AudioProfile, *, opener: Any = None) -> dict[str, Any]:
    base = profile.base_url.rstrip('/')
    now = time.monotonic()
    with _capability_lock:
        cached = _capability_cache.get(base)
        if cached is not None and now - cached[0] < _CAPABILITY_TTL_SECONDS:
            return cached[1]
    audio_event(get_logger('speech.transport'), 'audio_access', component='provider', feature='source_read',
                operation='read', stage='start', item_count=5)
    result = {
        'health': _request_json(profile, official_endpoint(base, '/v2/health'), opener=opener),
        'capabilities': _request_json(profile, official_endpoint(base, '/v2/capabilities'), opener=opener),
        'models': _request_json(profile, official_endpoint(base, '/v1/models'), opener=opener),
        'controls': _request_json(profile, official_endpoint(base, '/v2/controls'), opener=opener),
        'speakers': _request_json(profile, official_endpoint(base, '/v2/speakers'), opener=opener),
    }
    audio_event(get_logger('speech.transport'), 'audio_access', component='provider', feature='source_read',
                operation='read', stage='finish', outcome='ok', item_count=5)
    with _capability_lock:
        _capability_cache[base] = (time.monotonic(), result)
    return result


def _speakers(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = document.get('speakers')
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ZonosOfficialError('invalid_response', 'Official ZONOS3 returned an invalid speaker inventory')
    return rows


def _model_root(document: Mapping[str, Any]) -> str | None:
    rows = document.get('data')
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ZonosOfficialError('invalid_response', 'Official ZONOS3 returned an invalid model inventory')
    root = rows[0].get('root')
    return root if isinstance(root, str) else None


def _validate_runtime(profile: AudioProfile, documents: Mapping[str, Any], *, require_controls: bool = True) -> None:
    if documents['health'].get('status') != 'ok':
        raise ZonosOfficialError('unavailable', 'Official ZONOS3 is not healthy')
    if _model_root(documents['models']) != ZONOS3_OFFICIAL_CHECKPOINT:
        raise ZonosOfficialError('model_mismatch', 'Official ZONOS3 checkpoint does not match the experimental adapter')
    capabilities = documents['capabilities']
    decoders = capabilities.get('decoders')
    decoder_ids = [row.get('id') if isinstance(row, dict) else row for row in decoders] if isinstance(decoders, list) else []
    modes = capabilities.get('speaker_modes')
    languages = capabilities.get('text_norm_languages')
    if (profile.decoder not in decoder_ids
            or not isinstance(modes, list) or profile.speaker_mode not in modes
            or not isinstance(languages, list) or _language(profile) not in languages):
        raise ZonosOfficialError('unsupported_runtime', 'Official ZONOS3 lacks the requested decoder, mode or language')
    if capabilities.get('speaker_cfg_supported') is not False:
        raise ZonosOfficialError('unsupported_runtime', 'Official ZONOS3 speaker CFG must remain unavailable for this adapter')
    if require_controls and (profile.controls or profile.span_controls):
        controls = documents['controls']
        if not isinstance(controls.get('sets'), dict) or not isinstance(controls.get('directions'), dict):
            raise ZonosOfficialError('controls_unavailable', 'Official ZONOS3 steering bundle is unavailable')


def _validate_controls(profile: AudioProfile, documents: Mapping[str, Any], speaker: Mapping[str, Any]) -> None:
    directions = documents['controls'].get('directions')
    sets = documents['controls'].get('sets')
    if not isinstance(directions, dict) or not isinstance(sets, dict):
        raise ZonosOfficialError('controls_unavailable', 'Official ZONOS3 steering bundle is unavailable')
    disabled = speaker.get('disabled_controls')
    disabled_set = set(disabled) if isinstance(disabled, list) and all(isinstance(item, str) for item in disabled) else set()
    for span_only, values in ((False, profile.controls), (True, profile.span_controls)):
        for name, dose in values.items():
            bounds = _CONTROL_LIMITS.get(name)
            definition = directions.get(name)
            set_name = definition.get('set') if isinstance(definition, dict) else None
            specification = sets.get(set_name) if isinstance(set_name, str) else None
            if (bounds is None or not isinstance(definition, dict) or not isinstance(specification, dict)
                    or definition.get('space') != 'attnres_source'
                    or not isinstance(specification.get('modes'), list)
                    or profile.speaker_mode not in specification['modes']
                    or (name in _SPAN_ONLY) != span_only
                    or not math.isfinite(dose) or not bounds[0] <= dose <= bounds[1]
                    or name in disabled_set or (dose < 0 and name + '-' in disabled_set)):
                raise ZonosOfficialError('unsupported_control', 'Official ZONOS3 cannot apply this control dose and mode')


def _resolve_speaker(profile: AudioProfile, documents: Mapping[str, Any], *, opener: Any = None,
                     reference: Any = None) -> tuple[str, dict[str, Any]]:
    if profile.voice != 'reference':
        speaker = next((row for row in _speakers(documents['speakers']) if row.get('id') == profile.voice), None)
        if speaker is None:
            raise ZonosOfficialError('unknown_speaker', 'Official ZONOS3 does not provide the selected voice')
        return profile.voice, speaker
    validate_voice_reference(profile, reference)
    from .speech_references import SpeechReferenceSet

    if isinstance(reference, SpeechReferenceSet):
        raise ZonosOfficialError('unsupported_reference', 'Official ZONOS3 currently accepts one project reference only')
    if reference is None:
        raise ZonosOfficialError('missing_reference', 'Official ZONOS3 requires the selected project reference')
    digest = hashlib.sha256(reference.audio).hexdigest()
    key = (profile.base_url.rstrip('/'), digest, profile.speaker_mode)
    with _speaker_lock:
        cached = _speaker_cache.get(key)
    if cached is not None:
        return cached[0], {'id': cached[0], 'speaker_modes': list(cached[2]),
                           'disabled_controls': list(cached[3])}
    session_id = token_hex(16)
    payload = {'speaker_audio_base64': base64.b64encode(reference.audio).decode('ascii')}
    speaker = _request_json(profile, official_endpoint(profile.base_url, '/v2/speakers'), opener=opener,
                            payload=payload, session_id=session_id, maximum=MAX_BASE_REQUEST_BYTES)
    speaker_id = speaker.get('id')
    modes = speaker.get('speaker_modes')
    if (not isinstance(speaker_id, str) or not speaker_id or not isinstance(modes, list)
            or any(not isinstance(mode, str) for mode in modes)):
        raise ZonosOfficialError('invalid_response', 'Official ZONOS3 returned an invalid uploaded speaker')
    if profile.speaker_mode not in modes:
        raise ZonosOfficialError('reference_mode_unavailable',
                                 'Official ZONOS3 cannot use this reference in the requested mode; no fallback was applied')
    disabled_values = speaker.get('disabled_controls')
    disabled = tuple(disabled_values) if isinstance(disabled_values, list) and all(
        isinstance(item, str) for item in disabled_values) else ()
    with _speaker_lock:
        _speaker_cache[key] = (speaker_id, session_id, tuple(modes), disabled)
    return speaker_id, speaker


def official_request(text: str, profile: AudioProfile, speaker_id: str) -> dict[str, Any]:
    """Build the exact native request; speed remains external FFmpeg processing."""
    request: dict[str, Any] = {
        'text': text,
        'stream': False,
        'format': 'wav',
        'language': _language(profile),
        'text_normalization': True,
        'speaker_mode': profile.speaker_mode,
        'speaker_embedding_id': speaker_id,
        'decoder': profile.decoder,
        'seed': profile.seed,
        'temperature': profile.temperature,
        'max_tokens': 2000,
        'laci': False,
        'short_text': 'off',
        'controls_cfg_scale': 1.0,
        'speaker_cfg_scale': 1.0,
        'steer_hold': 1.0,
        'control_span_follow': 'rate',
    }
    if profile.controls:
        request['controls'] = dict(profile.controls)
    if profile.span_controls:
        request['control_spans'] = [{'start': 0, 'end': len(text), 'controls': dict(profile.span_controls)}]
    return request


def synthesize_zonos3_official(text: str, profile: AudioProfile, *, opener: Any = None,
                               reference: Any = None) -> bytes:
    """Generate one bounded official ZONOS3 segment and normalize it to Lixity PCM."""
    profile = AudioProfile.model_validate(profile.model_dump())
    if profile.engine != 'zonos3-official' or not text.strip() or len(text) > 600:
        raise ZonosOfficialError('invalid_request', 'Invalid official ZONOS3 synthesis request')
    if profile.instructions:
        raise ZonosOfficialError('unsupported_direction', 'Official ZONOS3 does not accept free-text instructions')
    started = time.monotonic()
    documents = _capabilities(profile, opener=opener)
    _validate_runtime(profile, documents)
    speaker_id, speaker = _resolve_speaker(profile, documents, opener=opener, reference=reference)
    audio_event(get_logger('speech.transport'), 'audio_reference', component='reference', feature='reference_flow',
                stage='finish', outcome='ok', speaker_mode=profile.speaker_mode,
                reference_mode='project' if profile.voice == 'reference' else 'default',
                part_count=1 if profile.voice == 'reference' else 0)
    _validate_controls(profile, documents, speaker)
    payload = official_request(text, profile, speaker_id)
    body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
    if len(body) > MAX_BASE_REQUEST_BYTES:
        raise ZonosOfficialError('request_too_large', 'Official ZONOS3 request exceeds its bound')
    endpoint = official_endpoint(profile.base_url, '/v2/generate')
    audio_event(get_logger('speech.transport'), 'audio_synthesis', component='provider', feature='synthesis',
                stage='start', transport='external_http', request_bytes=len(body),
                control_count=len(profile.controls), span_control_count=len(profile.span_controls))
    headers = _headers(profile, accept='audio/wav')
    headers['Content-Type'] = 'application/json'
    response, limit = _open(opener, endpoint, payload=body, headers=headers, maximum=MAX_RESPONSE_BYTES)
    with response:
        if response.status != 200:
            raise ZonosOfficialError('http_error', 'Official ZONOS3 returned an unexpected status', status=response.status)
        if response.headers.get_content_type() != 'audio/wav':
            raise ZonosOfficialError('invalid_response', 'Official ZONOS3 returned a non-WAV response')
        if (response.headers.get('X-Audio-Sample-Rate') != '44100'
                or response.headers.get('X-Audio-Channels') != '1'
                or response.headers.get('X-Audio-Format') != 'pcm16'
                or response.headers.get('X-Seed') != str(profile.seed)
                or response.headers.get('X-Decoder') != profile.decoder):
            raise ZonosOfficialError('invalid_response', 'Official ZONOS3 audio metadata does not match the request')
        if profile.span_controls and response.headers.get('X-Control-Span-Follow') != 'rate':
            raise ZonosOfficialError('invalid_response', 'Official ZONOS3 did not use rate-placed control spans')
        data = _read_limited(response, limit)
    if not 44 < len(data) <= MAX_RESPONSE_BYTES:
        raise ZonosOfficialError('invalid_response', 'Official ZONOS3 audio is empty or exceeds its bound')
    normalized = _normalize_wav(data)
    _params, frames = read_pcm_wav(normalized)
    duration = len(frames) / (1 * 2 * 24000)
    words = len(text.split())
    if not any(frames):
        raise ZonosOfficialError('silent_audio', 'Official ZONOS3 returned silent audio')
    if profile.language not in {'ja', 'zh', 'ko'} and words >= 3 and duration < (words / (3.0 * profile.speed)) * 0.35:
        raise ZonosOfficialError('short_audio', 'Official ZONOS3 output is implausibly short; text may be truncated')
    audio_event(get_logger('speech.transport'), 'zonos_official_generation', logging.DEBUG,
                component='provider', feature='synthesis', stage='finish', outcome='ok',
                speaker_mode=profile.speaker_mode,
              reference_mode='project' if profile.voice == 'reference' else 'default',
              control_count=len(profile.controls), span_control_count=len(profile.span_controls),
              request_bytes=len(body), response_bytes=len(data), duration_seconds=round(duration, 3),
              duration_ms=round((time.monotonic() - started) * 1000), decoder=profile.decoder,
              seed=profile.seed, temperature=profile.temperature)
    return normalized


def official_provider_status(profile: AudioProfile, *, opener: Any = None) -> dict[str, Any]:
    """Report observed official capabilities without paths, speaker labels or text."""
    result: dict[str, Any] = {
        'target': 'provider', 'transport': 'http', 'configured': True,
        'model': 'zonos3', 'model_matches': None, 'state': 'unknown',
    }
    try:
        documents = _capabilities(profile, opener=opener)
        _validate_runtime(profile, documents, require_controls=bool(profile.controls or profile.span_controls))
        capabilities = documents['capabilities']
        tokenizer = capabilities.get('text_tokenizer_spec')
        result.update({
            'state': 'ready', 'model_matches': True, 'reason': 'official_zonos3_ready',
            'steering_available': True,
            'pause_tokens_available': isinstance(tokenizer, dict) and tokenizer.get('pauses') is not None,
            'reading_follow_available': bool(capabilities.get('laci_languages')),
            'speaker_cfg_available': capabilities.get('speaker_cfg_supported') is True,
        })
        if profile.voice == 'reference' and profile.speaker_mode == 'reference':
            result['state'] = 'unknown'
            result['reason'] = 'raw_reference_mode_checked_at_render'
    except ZonosOfficialError as exc:
        result.update({'state': 'unavailable', 'reason': exc.code, 'http_status': exc.status})
    except Exception:  # noqa: BLE001 - status must not expose provider details
        result.update({'state': 'unknown', 'reason': 'official_zonos3_status_unavailable'})
    return result
