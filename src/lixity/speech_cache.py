"""Private bounded speech segment reuse; no manuscript text in cache metadata."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .audio_pcm import SPEECH_PCM_FORMAT, read_pcm_wav
from .env import xdg_cache_home
from .io import FileUtils
from .log import get_logger
from .speech_engines import POKKA_ADAPTER_ID, POKKA_MODEL, POKKA_MODEL_REVISION, native_engine
from .speech_observability import audio_event, profile_fields, reference_fields
from .speech_profiles import (
    EXTERNAL_ENGINES,
    AudioProfile,
    audio_capabilities,
    mlx_audio_uses_model_speed,
    profile_uses_reference,
)
from .speech_worker import MAX_RESPONSE_BYTES

if TYPE_CHECKING:
    from .speech_references import VoiceReference

CACHE_BYTES = 2 * 1024**3
_SCHEMA = "lixity-speech-segment/1"
_MEMBER = re.compile(r"[0-9a-f]{64}\.(?:wav|json)\Z")


def project_audio_cache(project_root: str | Path) -> Path:
    """Keep private derived audio outside source folders, including read-only ones."""
    base = xdg_cache_home()
    if not base.is_absolute():
        raise ValueError("XDG_CACHE_HOME must be an absolute path")
    project = str(Path(project_root).expanduser().resolve())
    key = hashlib.sha256(project.encode()).hexdigest()
    return base / "lixity" / "speech" / key


class SpeechSegmentCache:
    """Reuse verified PCM for the same named model, voice, language and delivery.

    External entries also bind the endpoint, adapter and credential environment
    name. Clear derived data after changing checkpoint bytes or a provider's
    named model in place; cached audio is not a quality verdict.
    """

    def __init__(self, directory: Path, *, max_bytes: int = CACHE_BYTES) -> None:
        if directory.is_symlink():
            raise ValueError("Symlink speech cache directory is not allowed")
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.directory, self.max_bytes = directory, max_bytes

    def _paths(
        self,
        text: str,
        profile: AudioProfile,
        reference: VoiceReference | None = None,
        *,
        reference_set: bool = False,
    ) -> tuple[str, Path, Path]:
        from .speech_references import SpeechReferenceSet

        if profile.engine == "pokka":
            model = POKKA_MODEL
        else:
            model = profile.model if profile.engine in EXTERNAL_ENGINES else native_engine(profile.engine).model
        request: dict[str, Any] = {"schema_version": _SCHEMA, "model": model, "text": text,
                   "language": profile.language, "voice": profile.voice,
                   "instructions": profile.instructions}
        if profile.engine == "pokka":
            request.update(adapter=POKKA_ADAPTER_ID, model_revision=POKKA_MODEL_REVISION)
        elif profile.engine in EXTERNAL_ENGINES:
            from .speech_providers import (
                ADAPTER_ID,
                _zonos_recovery_limit,
                speech_endpoint,
            )

            request.update(endpoint=speech_endpoint(profile.base_url),
                           adapter=(ADAPTER_ID if profile.engine == "openai-compatible" else
                                    "lixity-zonos3-official/1" if profile.engine == "zonos3-official" else
                                    "lixity-mlx-audio/1"),
                           api_key_env=profile.api_key_env or "")
            if mlx_audio_uses_model_speed(profile):
                request["speed"] = profile.speed
                if not profile.instructions and len(text) > _zonos_recovery_limit(profile):
                    request["recovery_join_version"] = 1
            if profile.engine == "zonos3-official":
                request.update(speaker_mode=profile.speaker_mode, decoder=profile.decoder,
                               seed=profile.seed, temperature=profile.temperature,
                               controls=profile.controls, span_controls=profile.span_controls,
                               checkpoint="backbone-ptq.gguf")
        else:
            if profile.engine == "qwen3-design":
                request["voice_description"] = profile.voice_description
            if profile.engine == "ims-toucan":
                from .speech_controls import phoneme_spans

                request["adapter"] = "lixity-toucan/2"
                request["phonemes"] = {
                    text[start:end]: replacement
                    for start, end, replacement in phoneme_spans(text, profile.phonemes)
                }
                request["prosody"] = profile.prosody.model_dump()
        if profile_uses_reference(profile):
            request["reference_id"] = profile.reference_id
            is_reference_set = reference_set or isinstance(reference, SpeechReferenceSet)
            if is_reference_set:
                if reference is not None and reference.id != profile.reference_id:
                    raise ValueError("Reference set does not match the selected voice profile")
                request["reference_mode"] = "set"
                capability = audio_capabilities()[profile.engine]
                aggregation = capability.get("reference_set_aggregation")
                if aggregation is not None:
                    request["reference_set_aggregation"] = aggregation
                    request["reference_set_aggregation_version"] = capability["reference_set_aggregation_version"]
                fallback = capability.get("reference_set_fallback")
                if fallback is not None:
                    request["reference_set_fallback"] = fallback
                    if isinstance(reference, SpeechReferenceSet):
                        index = reference.fallback_part_index
                        if type(index) is not int or not 1 <= index <= len(reference.parts):
                            raise ValueError("Invalid Qwen Base reference-set fallback part")
                        request["reference_set_fallback_index"] = index
        key = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        audio, metadata = self.directory / (key + ".wav"), self.directory / (key + ".json")
        if audio.is_symlink() or metadata.is_symlink():
            raise ValueError("Symlink speech cache entry is not allowed")
        return key, audio, metadata

    @staticmethod
    def _valid_audio(data: bytes) -> bool:
        try:
            return 44 < len(data) <= MAX_RESPONSE_BYTES and read_pcm_wav(data)[0] == SPEECH_PCM_FORMAT
        except ValueError:
            return False

    def get(
        self,
        text: str,
        profile: AudioProfile,
        reference: VoiceReference | None = None,
        *,
        reference_set: bool = False,
    ) -> bytes | None:
        key, audio, metadata = self._paths(text, profile, reference, reference_set=reference_set)
        reason = 'invalid_metadata'
        try:
            raw_record, _ = FileUtils.read_bounded_regular_bytes(metadata, maximum=4096)
            record = json.loads(raw_record.decode("utf-8"))
            if (not isinstance(record, dict) or record.get("schema_version") != _SCHEMA
                    or record.get("request_sha256") != key):
                audio_event(get_logger('speech'), 'audio_cache', component='cache', feature='segment_reuse',
                            cache_phase='lookup', cache_outcome='miss', reason=reason,
                            **profile_fields(profile), **reference_fields(reference))
                return None
            reason = 'invalid_audio'
            data, _ = FileUtils.read_bounded_regular_bytes(audio, maximum=MAX_RESPONSE_BYTES)
            if (record.get("byte_length") != len(data)
                    or record.get("audio_sha256") != hashlib.sha256(data).hexdigest()
                    or not self._valid_audio(data)):
                audio_event(get_logger('speech'), 'audio_cache', component='cache', feature='segment_reuse',
                            cache_phase='lookup', cache_outcome='miss', reason=reason,
                            entry_bytes=len(data), **profile_fields(profile), **reference_fields(reference))
                return None
            audio_event(get_logger('speech'), 'audio_cache', component='cache', feature='segment_reuse',
                        cache_phase='lookup', cache_outcome='hit', entry_bytes=len(data),
                        **profile_fields(profile), **reference_fields(reference))
            return data
        except FileNotFoundError:
            reason = 'not_found'
        except (OSError, ValueError):
            reason = 'io_or_decode_error'
        audio_event(get_logger('speech'), 'audio_cache', component='cache', feature='segment_reuse',
                    cache_phase='lookup', cache_outcome='miss', reason=reason,
                    **profile_fields(profile), **reference_fields(reference))
        return None

    def put(
        self,
        text: str,
        profile: AudioProfile,
        data: bytes,
        reference: VoiceReference | None = None,
        *,
        reference_set: bool = False,
    ) -> None:
        if not self._valid_audio(data):
            raise ValueError("Only complete mono 24 kHz PCM can be retained")
        key, audio, metadata = self._paths(text, profile, reference, reference_set=reference_set)
        record = json.dumps({"schema_version": _SCHEMA, "request_sha256": key,
                             "audio_sha256": hashlib.sha256(data).hexdigest(), "byte_length": len(data)})
        if len(data) + len(record.encode()) > self.max_bytes:
            audio_event(get_logger('speech'), 'audio_cache', component='cache', feature='segment_reuse',
                        operation='store', cache_phase='store', cache_outcome='skipped', reason='entry_too_large',
                        entry_bytes=len(data), **reference_fields(reference))
            return
        FileUtils.atomic_write_bytes_if_changed(str(audio), data)
        FileUtils.atomic_write_if_changed(str(metadata), record)
        audio_event(get_logger('speech'), 'audio_cache', component='cache', feature='segment_reuse',
                    operation='store', cache_phase='store', cache_outcome='stored', entry_bytes=len(data),
                    **reference_fields(reference))
        self._prune(keep=key)

    def _prune(self, *, keep: str) -> None:
        entries: dict[str, list[Path]] = {}
        for path in self.directory.iterdir():
            if _MEMBER.fullmatch(path.name) and not path.is_symlink() and path.is_file():
                entries.setdefault(path.stem, []).append(path)
        groups = []
        for key, paths in entries.items():
            try:
                stats = [p.stat() for p in paths]
            except FileNotFoundError:
                continue  # Another render may concurrently evict an entry.
            groups.append((max(s.st_mtime for s in stats), key, paths, sum(s.st_size for s in stats)))
        total = sum(group[3] for group in groups)
        evicted_count = evicted_bytes = 0
        for _mtime, key, paths, size in sorted(groups):
            if total <= self.max_bytes:
                break
            if key != keep:
                for path in paths:
                    path.unlink(missing_ok=True)
                total -= size
                evicted_count += 1
                evicted_bytes += size
        if evicted_count:
            audio_event(get_logger('speech'), 'audio_cache', component='cache', feature='segment_reuse',
                        operation='prune', cache_phase='prune', cache_outcome='evicted',
                        evicted_count=evicted_count, evicted_bytes=evicted_bytes)
