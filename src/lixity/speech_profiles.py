"""Validated project-local listening profiles and backend control capabilities."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
    model_validator,
)

from .speech_controls import (
    ExplicitPauseSeconds,
    SpeechControlSupport,
    SpeechProsody,
    speech_control_support,
    validate_pronunciation_keys,
    validate_steering_controls,
)
from .speech_engines import (
    COQUI_MODEL as COQUI_MODEL,
)
from .speech_engines import (
    COQUI_REFERENCE_MODEL as COQUI_REFERENCE_MODEL,
)
from .speech_engines import (
    EXTERNAL_ENGINES as EXTERNAL_ENGINES,
)
from .speech_engines import (
    F5_MODEL as F5_MODEL,
)
from .speech_engines import POKKA_MODEL, POKKA_SEGMENT_CHARS, POKKA_VOICES
from .speech_engines import (
    QWEN_BASE_MODEL as QWEN_BASE_MODEL,
)
from .speech_engines import (
    QWEN_DESIGN_MODEL as QWEN_DESIGN_MODEL,
)
from .speech_engines import (
    QWEN_MODEL as QWEN_MODEL,
)
from .speech_engines import (
    REFERENCE_SET_AGGREGATION as REFERENCE_SET_AGGREGATION,
)
from .speech_engines import (
    REFERENCE_SET_AGGREGATION_VERSION as REFERENCE_SET_AGGREGATION_VERSION,
)
from .speech_engines import (
    REFERENCE_SET_FALLBACK as REFERENCE_SET_FALLBACK,
)
from .speech_engines import (
    TOUCAN_MODEL as TOUCAN_MODEL,
)
from .speech_engines import (
    ZONOS3_OFFICIAL_MODEL as ZONOS3_OFFICIAL_MODEL,
)

QWEN_LANGUAGES = {
    "zh": "Chinese", "en": "English", "ja": "Japanese", "ko": "Korean",
    "de": "German", "fr": "French", "ru": "Russian", "pt": "Portuguese",
    "es": "Spanish", "it": "Italian",
}
QWEN_DEFAULT_VOICE = "Ryan"
QWEN_VOICES = ("Vivian", "Serena", "Uncle_Fu", "Dylan", "Eric", QWEN_DEFAULT_VOICE, "Aiden", "Ono_Anna", "Sohee")
MLX_AUDIO_BASE_URL = "http://127.0.0.1:8000/v1"
MLX_AUDIO_TTS_MODEL = "mlx-community/ZONOS3-Mini"
ZONOS3_OFFICIAL_BASE_URL = "http://127.0.0.1:1919"
ZONOS3_OFFICIAL_CHECKPOINT = "backbone-ptq.gguf"
ZONOS3_OFFICIAL_LANGUAGES = ("de", "en", "fr", "es", "it", "pt", "nl")
ZONOS3_OFFICIAL_LANGUAGE_CODES = {"en": "en_us", "pt": "pt_br"}
ZONOS3_OFFICIAL_SEGMENT_CHARS = 600
AUDIO_SCHEMA_VERSIONS: tuple[str, ...] = (
    "lixity-audio-settings/1",
    "lixity-audio-settings/2",
    "lixity-audio-settings/3",
    "lixity-audio-settings/4",
    "lixity-audio-settings/5",
    "lixity-audio-settings/6",
)
CURRENT_AUDIO_SCHEMA = AUDIO_SCHEMA_VERSIONS[-1]
_SCHEMA_SIX_ENGINES = {"zonos3-official": "Official ZONOS3", "pokka": "Pokka"}


def audio_schema_number(schema: object) -> int:
    """Return the integer version for a known audio settings schema, or 0 if unknown."""
    if isinstance(schema, str) and schema in AUDIO_SCHEMA_VERSIONS:
        return int(schema.rsplit("/", 1)[1])
    return 0
MLX_AUDIO_DEFAULT_VOICE = "liesel"
MLX_AUDIO_LANGUAGES = ("de", "en", "fr", "es", "it", "pt", "nl")
# Keep more of each paragraph in one local generation while staying below
# the worker's independent output-frame guard.
MLX_AUDIO_ZONOS_SEGMENT_CHARS = 1500
# IMS-Toucan predicts duration, pitch and energy per utterance, so longer
# fragments keep prosody coherent across sentences. Autoregressive engines
# keep short fragments to bound drift and hallucinations.
TOUCAN_SEGMENT_CHARS = 1800
MLX_AUDIO_TEMPERATURE = 0.0
MLX_AUDIO_VOICES = {
    "en": ("cillian", "imogen", "jett", "morgana", "rupert", "sakura", "savannah", "thaddeus", "willow", "wyatt"),
    "fr": ("gaspard",),
    "de": ("liesel", "wolfgang"),
    "it": ("ginevra", "lorenzo"),
    "pt": ("leonor", "thiago"),
    "es": ("rodrigo", "ximena"),
}
MLX_AUDIO_DEFAULT_MODEL_SPEED = 1.1
DEFAULT_PLAYBACK_SPEED = 1.1
MIN_PLAYBACK_SPEED = 0.5
MAX_PLAYBACK_SPEED = 2.0
DEFAULT_PARAGRAPH_PAUSE = 0.45
DEFAULT_SCENE_PAUSE = 1.2
MAX_AUDIO_PROFILES = 32
_PROFILE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_REMOVED_ENGINE = ("Piper audio profiles are no longer supported. Make a backup and explicitly migrate "
                   "each profile to a Qwen preset voice; the old voice and precise speed are not equivalent. "
                   "Use audio-migrate --project PATH --replace PROFILE=VOICE to review the migration.")
PronunciationMap = dict[Annotated[str, Field(min_length=1, max_length=100)],
                        Annotated[str, Field(min_length=1, max_length=300)]]
SteeringControlMap = dict[
    Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")],
    Annotated[float, Field(allow_inf_nan=False)],
]


def speech_segment_limit(profile: AudioProfile) -> int:
    """Return an adapter-specific fragment bound enforced by the transport."""
    from .speech import MAX_SEGMENT_CHARS

    if profile.engine == "zonos3-official":
        return ZONOS3_OFFICIAL_SEGMENT_CHARS
    if profile.engine == "pokka":
        return POKKA_SEGMENT_CHARS
    if mlx_audio_uses_model_speed(profile):
        if profile.speed >= 1.0:
            return MLX_AUDIO_ZONOS_SEGMENT_CHARS
        return max(MAX_SEGMENT_CHARS, int(MLX_AUDIO_ZONOS_SEGMENT_CHARS * profile.speed))
    if profile.engine == "ims-toucan":
        return TOUCAN_SEGMENT_CHARS
    return MAX_SEGMENT_CHARS


def mlx_audio_profile_defaults(language: str) -> dict[str, str | float]:
    """Return one owner for implicit MLX-Audio profile values."""
    presets = MLX_AUDIO_VOICES.get(language, ())
    defaults: dict[str, str | float] = {
        "base_url": MLX_AUDIO_BASE_URL,
        "model": MLX_AUDIO_TTS_MODEL,
        # Dutch has no fixed preset in the pinned model; require an explicit
        # project reference instead of silently using a German narrator.
        "voice": presets[0] if presets else "reference",
        "speed": MLX_AUDIO_DEFAULT_MODEL_SPEED,
    }
    return defaults


def mlx_audio_uses_model_speed(profile: AudioProfile) -> bool:
    """Identify the pinned local ZONOS worker that applies speed during generation."""
    from .speech_providers import speech_endpoint

    return (profile.engine == "mlx-audio" and profile.model == MLX_AUDIO_TTS_MODEL
            and speech_endpoint(profile.base_url) == speech_endpoint(MLX_AUDIO_BASE_URL))


def zonos3_official_profile_defaults() -> dict[str, str | int | float]:
    """Return explicit experimental defaults without changing existing profiles."""
    return {
        "base_url": ZONOS3_OFFICIAL_BASE_URL,
        "model": ZONOS3_OFFICIAL_MODEL,
        "speaker_mode": "reference",
        "decoder": "keep2_plain",
        "seed": 0,
        "temperature": 0.0,
    }


def profile_uses_reference(profile: AudioProfile) -> bool:
    """Return whether this profile requires a verified project voice reference."""
    if profile.engine in ("mlx-audio", "zonos3-official", "pokka"):
        return profile.voice == "reference"
    if profile.engine in EXTERNAL_ENGINES:
        return False
    from .speech_engines import native_engine

    return native_engine(profile.engine).reference_required


def _text(value: str, *, empty: bool = False) -> str:
    if (not empty and not value.strip()) or value != value.strip():
        raise ValueError("Audio text must be nonempty and have no surrounding whitespace")
    if any(unicodedata.category(char).startswith("C") for char in value):
        raise ValueError("Audio text must not contain control characters")
    return value


class AudioProfile(BaseModel):
    """One narrator's controls and, when explicit, an external provider binding."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, hide_input_in_errors=True)
    name: str = Field(default="Narrator", min_length=1, max_length=100)
    engine: Literal["qwen3", "qwen3-design", "qwen3-base", "coqui", "coqui-reference", "f5-tts", "ims-toucan", "openai-compatible", "mlx-audio", "zonos3-official", "pokka"] = "qwen3"
    language: str = "en"
    voice: str = Field(default=QWEN_DEFAULT_VOICE, min_length=1, max_length=100)
    voice_description: str = Field(default="", max_length=2000)
    reference_id: str = ""
    base_url: str = Field(default="", max_length=2048)
    model: str = Field(default="", max_length=200)
    api_key_env: str | None = Field(default=None, pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
    supports_instructions: bool = False
    speaker_mode: Literal["reference", "embedding"] = "reference"
    decoder: Literal["keep2_plain", "full_mr"] = "keep2_plain"
    seed: int = Field(default=0, ge=0, le=4294967295)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    controls: SteeringControlMap = Field(default_factory=dict, max_length=16)
    span_controls: SteeringControlMap = Field(default_factory=dict, max_length=16)
    # Preserve older explicit and omitted profile values. Only a new implicit
    # profile uses DEFAULT_PLAYBACK_SPEED in parse_audio_settings below.
    speed: float = Field(default=1.0, ge=MIN_PLAYBACK_SPEED, le=MAX_PLAYBACK_SPEED)
    instructions: str = Field(default="", max_length=2000)
    paragraph_pause: ExplicitPauseSeconds = DEFAULT_PARAGRAPH_PAUSE
    scene_pause: ExplicitPauseSeconds = DEFAULT_SCENE_PAUSE
    pronunciations: PronunciationMap = Field(default_factory=dict, max_length=200)
    phonemes: PronunciationMap = Field(default_factory=dict, max_length=200)
    prosody: SpeechProsody = Field(default_factory=SpeechProsody)

    @model_serializer(mode="wrap")
    def serialize_profile(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data: dict[str, Any] = handler(self)
        if not self.voice_description:
            data.pop("voice_description", None)
        if not self.reference_id:
            data.pop("reference_id", None)
        if not self.phonemes:
            data.pop("phonemes", None)
        if not self.prosody.model_dump():
            data.pop("prosody", None)
        if self.engine not in EXTERNAL_ENGINES:
            for key in ("base_url", "model", "api_key_env", "supports_instructions"):
                data.pop(key, None)
        elif self.api_key_env is None:
            data.pop("api_key_env", None)
        if self.engine != "zonos3-official":
            for key in ("speaker_mode", "decoder", "seed", "temperature", "controls", "span_controls"):
                data.pop(key, None)
        return data

    @field_validator("name", "voice", "language")
    @classmethod
    def valid_text(cls, value: str) -> str:
        return _text(value)

    @field_validator("instructions")
    @classmethod
    def valid_instructions(cls, value: str) -> str:
        return _text(value.replace("\r\n", " ").replace("\n", " "), empty=True)

    @field_validator("voice_description")
    @classmethod
    def valid_voice_description(cls, value: str) -> str:
        return _text(value.replace("\r\n", " ").replace("\n", " "), empty=True)

    @field_validator("pronunciations", "phonemes")
    @classmethod
    def valid_pronunciations(cls, values: dict[str, str]) -> dict[str, str]:
        for source, replacement in values.items():
            _text(source)
            _text(replacement)
        return values

    @model_validator(mode="before")
    @classmethod
    def reject_removed_engine(cls, raw: Any) -> Any:
        if isinstance(raw, Mapping) and raw.get("engine") == "piper":
            raise ValueError(_REMOVED_ENGINE)
        if isinstance(raw, Mapping) and raw.get("engine") == "mlx-audio":
            raw = dict(raw)
            for key, value in mlx_audio_profile_defaults(str(raw.get("language", "en"))).items():
                raw.setdefault(key, value)
        if isinstance(raw, Mapping) and raw.get("engine") == "zonos3-official":
            raw = dict(raw)
            for key, value in zonos3_official_profile_defaults().items():
                raw.setdefault(key, value)
        if isinstance(raw, Mapping) and raw.get("engine") == "pokka" and "voice" not in raw:
            language = raw.get("language", "en")
            if isinstance(language, str) and language in POKKA_VOICES:
                raw = {**raw, "voice": next(iter(POKKA_VOICES[language]))}
        if (isinstance(raw, Mapping) and raw.get("engine") in EXTERNAL_ENGINES
                and any(not raw.get(key) for key in ("voice", "model", "base_url"))):
            raise ValueError("External speech profiles require an explicit base URL, model and voice")
        return raw

    @model_validator(mode="after")
    def supported_controls(self) -> AudioProfile:
        support = self.control_support
        if ((self.phonemes and not support.phonemes)
                or (self.prosody.model_dump() and not support.structured_prosody)):
            raise ValueError("Phonetic overrides and structured prosody require IMS-Toucan")
        if not support.hidden_steering and (self.controls or self.span_controls):
            raise ValueError("Hidden steering controls require an adapter with hidden-space steering")
        if self.engine in EXTERNAL_ENGINES:
            from .speech_providers import speech_endpoint

            speech_endpoint(self.base_url)
            _text(self.model)
            if self.voice_description:
                raise ValueError("External speech does not support voice descriptions")
            if self.engine == "zonos3-official":
                if self.model != ZONOS3_OFFICIAL_MODEL or self.language not in ZONOS3_OFFICIAL_LANGUAGES:
                    raise ValueError("Official ZONOS3 requires its fixed model and a supported language")
                if self.instructions or self.supports_instructions:
                    raise ValueError("Official ZONOS3 uses structured controls, not free-text instructions")
                if self.decoder != "keep2_plain":
                    raise ValueError("Official ZONOS3 currently pins keep2_plain")
                validate_steering_controls(self.controls, span_only=False)
                validate_steering_controls(self.span_controls, span_only=True)
                if self.voice == "reference":
                    if re.fullmatch(r"[0-9a-f]{64}", self.reference_id) is None:
                        raise ValueError("Official ZONOS3 reference voice requires a saved reference identity")
                elif self.reference_id:
                    raise ValueError("Official ZONOS3 reference identity requires voice='reference'")
                return self
            if self.engine != "mlx-audio" and self.reference_id:
                raise ValueError("External speech does not support local reference identities")
            if self.engine == "mlx-audio" and self.voice == "reference":
                if self.model != MLX_AUDIO_TTS_MODEL or re.fullmatch(r"[0-9a-f]{64}", self.reference_id) is None:
                    raise ValueError("ZONOS3 reference voice requires a saved reference identity")
            elif self.engine == "mlx-audio" and self.reference_id:
                raise ValueError("ZONOS3 reference identity requires voice='reference'")
            if self.engine == "mlx-audio" and self.language not in MLX_AUDIO_LANGUAGES:
                raise ValueError("MLX-Audio ZONOS3 supports the configured Lixity languages de, en, fr, es, it, pt and nl")
            # Legacy custom MLX bindings can retain authored text for export.
            # The shared synthesis check uses the effective adapter capability.
            if self.instructions and (not self.supports_instructions
                                      or (self.engine == "mlx-audio"
                                          and self.model == MLX_AUDIO_TTS_MODEL)):
                raise ValueError("External speech instructions require explicit provider support")
            return self
        if self.base_url or self.model or self.api_key_env is not None or self.supports_instructions:
            raise ValueError("Provider settings require the openai-compatible engine")
        if self.engine == "pokka":
            self._validate_pokka()
            return self
        if self.engine == "ims-toucan":
            if self.language not in ("de", "en") or self.voice_description:
                raise ValueError("IMS-Toucan supports German and English without voice descriptions")
            if self.voice != "reference" or re.fullmatch(r"[0-9a-f]{64}", self.reference_id) is None:
                raise ValueError("IMS-Toucan requires voice='reference' and a saved reference identity")
            return self
        if self.engine in ("coqui", "coqui-reference"):
            if self.language != "de" or self.instructions or self.voice_description:
                raise ValueError("Coqui supports German without delivery instructions or voice descriptions")
            if self.engine == "coqui-reference":
                if self.voice != "reference" or re.fullmatch(r"[0-9a-f]{64}", self.reference_id) is None:
                    raise ValueError("Coqui reference requires a saved reference identity")
            elif self.voice != "thorsten" or self.reference_id:
                raise ValueError("Coqui requires the Thorsten voice without a reference")
            return self
        if self.engine == "f5-tts":
            if self.language not in ("de", "en") or self.instructions or self.voice_description:
                raise ValueError("F5-TTS supports German and English without delivery instructions or voice descriptions")
            if self.voice != "reference" or re.fullmatch(r"[0-9a-f]{64}", self.reference_id) is None:
                raise ValueError("F5-TTS requires voice='reference' and a saved reference identity")
            return self
        if self.language not in QWEN_LANGUAGES:
            raise ValueError("Unsupported Qwen language")
        if self.engine == "qwen3-base":
            if self.voice != "reference" or re.fullmatch(r"[0-9a-f]{64}", self.reference_id) is None:
                raise ValueError("Qwen Base requires voice='reference' and a saved reference identity")
            if self.instructions or self.voice_description:
                raise ValueError("Qwen Base does not support delivery instructions or voice descriptions")
        elif self.reference_id:
            raise ValueError("Reference identities are only supported by Qwen Base")
        elif self.engine == "qwen3":
            if self.voice not in QWEN_VOICES:
                raise ValueError("Unsupported Qwen preset voice")
            if self.voice_description:
                raise ValueError("CustomVoice does not accept a voice description")
        elif self.voice != "design" or not self.voice_description:
            raise ValueError("VoiceDesign requires voice='design' and a voice description")
        return self

    def _validate_pokka(self) -> None:
        presets = POKKA_VOICES.get(self.language)
        if presets is None:
            raise ValueError("Pokka requires a supported project language")
        if self.instructions or self.voice_description:
            raise ValueError("Pokka does not support delivery instructions or voice descriptions")
        if self.voice == "reference":
            if re.fullmatch(r"[0-9a-f]{64}", self.reference_id) is None:
                raise ValueError("Pokka requires a saved reference recording")
        elif self.voice not in presets or self.reference_id:
            raise ValueError("Choose a Pokka preset for this language or a saved reference recording")

    @property
    def control_support(self) -> SpeechControlSupport:
        """Resolve synthesis controls for this engine and provider declaration."""
        return speech_control_support(self.engine, supports_instructions=self.supports_instructions)


class PronunciationMatching(BaseModel):
    """Explicit project-wide matching policy for schema /2."""

    model_config = ConfigDict(extra="forbid", strict=True)
    case_sensitive: bool = True
    whole_words: bool = False


class PronunciationEntry(BaseModel):
    """Author-supplied IPA, a spoken spelling, or both."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    ipa: str | None = Field(default=None, min_length=1, max_length=300)
    respelling: str | None = Field(default=None, min_length=1, max_length=300)

    @field_validator("ipa", "respelling")
    @classmethod
    def valid_form(cls, value: str | None) -> str | None:
        return _text(value) if value is not None else None

    @model_validator(mode="after")
    def require_form(self) -> PronunciationEntry:
        if self.ipa is None and self.respelling is None:
            raise ValueError("A pronunciation entry requires IPA, a respelling, or both")
        return self

    @model_serializer(mode="wrap")
    def serialize_entry(self, handler: SerializerFunctionWrapHandler) -> dict[str, str]:
        return {key: value for key, value in handler(self).items() if value is not None}


class PronunciationLexicon(BaseModel):
    """Optional, independently versioned project-wide pronunciation table."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    schema_version: Literal["lixity-pronunciation-lexicon/1"]
    entries: dict[Annotated[str, Field(min_length=1, max_length=100)], PronunciationEntry] = Field(max_length=200)

    @field_validator("entries")
    @classmethod
    def valid_terms(cls, entries: dict[str, PronunciationEntry]) -> dict[str, PronunciationEntry]:
        for term in entries:
            _text(term)
        return entries


class AudioSettings(BaseModel):
    """Versioned profiles; /4 permits unconfigured audio and /5 phonetic controls."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    schema_name: Literal["lixity-audio-settings/1", "lixity-audio-settings/2", "lixity-audio-settings/3", "lixity-audio-settings/4", "lixity-audio-settings/5", "lixity-audio-settings/6"] = Field(default="lixity-audio-settings/1", alias="schema_version")
    selected: str
    profiles: dict[str, AudioProfile] = Field(max_length=MAX_AUDIO_PROFILES)
    pronunciations: PronunciationMap = Field(default_factory=dict, max_length=200)
    pronunciation_matching: PronunciationMatching = Field(default_factory=PronunciationMatching)
    pronunciation_lexicon: PronunciationLexicon | None = None

    @model_serializer(mode="wrap")
    def serialize_settings(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data: dict[str, Any] = handler(self)
        if self.pronunciation_lexicon is None:
            data.pop("pronunciation_lexicon", None)
        if self.schema_name == "lixity-audio-settings/1":
            data.pop("pronunciations", None)
            data.pop("pronunciation_matching", None)
        return data

    @field_validator("pronunciations")
    @classmethod
    def valid_pronunciations(cls, values: dict[str, str]) -> dict[str, str]:
        return AudioProfile.valid_pronunciations(values)

    @model_validator(mode="before")
    @classmethod
    def require_explicit_engine(cls, raw: Any) -> Any:
        if isinstance(raw, Mapping):
            version = audio_schema_number(raw.get("schema_version", "lixity-audio-settings/1"))
            if ("pronunciations" in raw or "pronunciation_matching" in raw) and version < 2:
                raise ValueError("Project pronunciations require audio schema lixity-audio-settings/2 or later")
            if isinstance(raw.get("profiles"), Mapping):
                for profile in raw["profiles"].values():
                    if not isinstance(profile, Mapping):
                        continue
                    if (profile.get("engine") == "ims-toucan" or profile.get("phonemes") or profile.get("prosody")) and version < 5:
                        raise ValueError("IMS-Toucan and phonetic or prosody controls require audio schema lixity-audio-settings/5 or later")
                    if "engine" not in profile:
                        raise ValueError("Saved audio profiles require an explicit Qwen engine; "
                                         "review the old profile before replacing it")
                    if profile.get("engine") in ("coqui", "coqui-reference") and version < 3:
                        raise ValueError("Coqui profiles require audio schema lixity-audio-settings/3 or later")
                    if profile.get("engine") in EXTERNAL_ENGINES and version < 4:
                        raise ValueError("External speech profiles require audio schema lixity-audio-settings/4 or later")
                    _validate_engine_schema(profile.get("engine"), version)
        return raw

    @model_validator(mode="after")
    def valid_selection(self) -> AudioSettings:
        version = audio_schema_number(self.schema_name)
        if self.pronunciation_lexicon is not None and version < 5:
            raise ValueError("The project pronunciation lexicon requires audio schema lixity-audio-settings/5 or later")
        if not self.profiles:
            if version < 4 or self.selected:
                raise ValueError("Empty audio profiles require schema /4 or later and an empty selection")
            if not self.pronunciation_matching.case_sensitive:
                validate_pronunciation_keys(self.pronunciations, case_sensitive=False)
            return self
        if version < 4 and any(profile.engine in EXTERNAL_ENGINES for profile in self.profiles.values()):
            raise ValueError("External speech profiles require audio schema lixity-audio-settings/4 or later")
        if version < 5 and any(profile.engine == "ims-toucan" or profile.phonemes or profile.prosody.model_dump() for profile in self.profiles.values()):
            raise ValueError("IMS-Toucan and phonetic or prosody controls require audio schema lixity-audio-settings/5 or later")
        for profile in self.profiles.values():
            _validate_engine_schema(profile.engine, version)
        if any(not _PROFILE_ID.fullmatch(key) for key in self.profiles):
            raise ValueError("Audio profile IDs must be safe identifiers of at most 64 characters")
        if self.selected not in self.profiles:
            raise ValueError("Selected audio profile does not exist")
        if any(len(self.pronunciations.keys() | profile.pronunciations.keys()) > 200
               for profile in self.profiles.values()):
            raise ValueError("Combined project and profile pronunciations must not exceed 200 entries")
        if not self.pronunciation_matching.case_sensitive:
            for profile in self.profiles.values():
                validate_pronunciation_keys({**self.pronunciations, **profile.pronunciations}, case_sensitive=False)
        return self


def _validate_engine_schema(engine: object, version: int) -> None:
    if version < 6 and isinstance(engine, str) and engine in _SCHEMA_SIX_ENGINES:
        name = _SCHEMA_SIX_ENGINES[engine]
        raise ValueError(f"{name} profiles require audio schema lixity-audio-settings/6")


def parse_audio_settings(raw: object | None, *, language: str = "en") -> AudioSettings:
    """Return an explicit default only for absent settings; reject malformed data."""
    if raw is None:
        return AudioSettings(selected="narrator", profiles={
            "narrator": AudioProfile(language=language, speed=DEFAULT_PLAYBACK_SPEED),
        })
    return AudioSettings.model_validate(raw)


def resolve_audio_profile(
    config: Mapping[str, Any] | None, profile_id: str | None = None, *, language: str = "en",
) -> AudioProfile:
    """Resolve an explicit or saved selection without backend fallback."""
    raw = config.get("audio") if config is not None else None
    if raw is None and profile_id not in (None, "narrator"):
        raise ValueError(f"Unknown audio profile: {profile_id}")
    settings = parse_audio_settings(raw, language=language)
    if not settings.profiles and profile_id is None:
        raise ValueError("No audio profile is configured; create a voice profile before exporting or rendering")
    selected = profile_id if profile_id is not None else settings.selected
    if selected not in settings.profiles:
        raise ValueError(f"Unknown audio profile: {selected}")
    return settings.profiles[selected]


def _pokka_capabilities() -> dict[str, Any]:
    return {
        "name": "Pokka 1.0", "short_name": "Pokka", "tier": "recommended", "targets": ["local"],
        "languages": list(POKKA_VOICES),
        "voices": {
            **{voice: {"name": name, "languages": [language]}
               for language, voices in POKKA_VOICES.items() for voice, name in voices.items()},
            "reference": {"name": "Project voice reference", "languages": list(POKKA_VOICES)},
        },
        "guide_url": "https://github.com/mfahsold/lixity/blob/main/docs/AUDIO.md#pokka-on-apple-silicon",
        "local_worker": "isolated-pokka", "runtime_hint": "pokka_runtime_hint",
        "configurable_voice": True, "configurable_language": True,
        "reference_supported": True, "reference_modes": ["single"],
        "configurable_instructions": False, "minimum_audio_schema": 6,
        "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                  "default": 1.0, "implementation": "ffmpeg-atempo"},
        "model": POKKA_MODEL,
    }


def audio_capabilities() -> dict[str, Any]:
    """Describe supported controls independently of optional runtime readiness.

    Existing profiles keep their engine identities and rendering contracts.
    Qwen timbres are multilingual; native-language quality requires auditioning.
    """
    from .speech_providers import speech_base_url_aliases

    capabilities: dict[str, Any] = {
        "pokka": _pokka_capabilities(),
        "mlx-audio": {
            "name": "MLX-Audio ZONOS3 TTS", "short_name": "ZONOS3", "tier": "recommended", "targets": ["local"],
            "languages": list(MLX_AUDIO_LANGUAGES),
            "voices": {
                **{voice: {"name": voice.title(), "languages": [language]}
                   for language, voices in MLX_AUDIO_VOICES.items() for voice in voices},
                "reference": {"name": "Project voice reference", "languages": list(MLX_AUDIO_LANGUAGES)},
            },
            "guide_url": "https://github.com/mfahsold/lixity/blob/main/docs/INSTALLATION.md#mlx-audio-on-apple-silicon",
            "configurable_model": True, "provider_fields": False,
            "configurable_voice": True, "configurable_language": True,
            "reference_supported": True, "local_worker": "isolated-mlx-audio", "runtime_hint": "zonos_runtime_hint",
            "reference_modes": ["single", "set"],
            "reference_set_aggregation": REFERENCE_SET_AGGREGATION,
            "reference_set_aggregation_version": REFERENCE_SET_AGGREGATION_VERSION,
            "configurable_instructions": False,
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": MLX_AUDIO_DEFAULT_MODEL_SPEED, "implementation": "model-condition",
                      "model_base_urls": speech_base_url_aliases(MLX_AUDIO_BASE_URL)},
            "model": MLX_AUDIO_TTS_MODEL, "default_base_url": MLX_AUDIO_BASE_URL,
        },
        "zonos3-official": {
            "name": "Official ZONOS3", "short_name": "ZONOS3 Official",
            "minimum_audio_schema": 6,
            "tier": "advanced", "targets": ["local"], "languages": list(ZONOS3_OFFICIAL_LANGUAGES),
            "voices": {}, "configurable_model": False, "configurable_voice": True,
            "configurable_language": True, "provider_fields": True,
            "reference_supported": True, "reference_modes": ["single"],
            "configurable_instructions": False, "hidden_steering": True,
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": DEFAULT_PLAYBACK_SPEED, "implementation": "ffmpeg-atempo"},
            "model": ZONOS3_OFFICIAL_MODEL, "default_base_url": ZONOS3_OFFICIAL_BASE_URL,
        },
        "openai-compatible": {
            "name": "OpenAI-compatible speech provider", "short_name": "OpenAI-compatible",
            "tier": "recommended", "targets": ["local"],
            "languages": [], "voices": {}, "configurable_model": True,
            "configurable_voice": True, "configurable_language": True,
            "configurable_instructions": True,
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": DEFAULT_PLAYBACK_SPEED, "implementation": "ffmpeg-atempo"},
            "model": None,
        },
        "qwen3": {
            "name": "Qwen3-TTS 1.7B CustomVoice", "short_name": "Qwen3 CustomVoice", "tier": "recommended",
            "targets": ["local", "jetson"], "languages": list(QWEN_LANGUAGES),
            "voices": {voice: {"name": voice, "languages": list(QWEN_LANGUAGES)} for voice in QWEN_VOICES},
            "default_voice": QWEN_DEFAULT_VOICE,
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": DEFAULT_PLAYBACK_SPEED, "implementation": "ffmpeg-atempo"},
            "model": QWEN_MODEL,
        },
        "ims-toucan": {
            "name": "IMS-Toucan", "tier": "advanced", "targets": ["local"], "languages": ["de", "en"],
            "guide_url": "https://github.com/mfahsold/lixity/blob/main/docs/INSTALLATION.md#ims-toucan-author-voice-and-phonetic-direction",
            "voices": {"reference": {"name": "Reference", "languages": ["de", "en"]}},
            "reference_required": True,
            "reference_modes": ["single", "set"],
            "reference_set_aggregation": REFERENCE_SET_AGGREGATION,
            "reference_set_aggregation_version": REFERENCE_SET_AGGREGATION_VERSION,
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": DEFAULT_PLAYBACK_SPEED, "implementation": "ffmpeg-atempo"},
            "model": TOUCAN_MODEL,
        },
        **{engine: {
            "name": name, "short_name": short_name, "tier": "advanced", "targets": ["local"], "languages": ["de"],
            "voices": {voice: {"name": voice_name, "languages": ["de"]}},
            "reference_required": engine == "coqui-reference",
            "reference_modes": ["single"],
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": DEFAULT_PLAYBACK_SPEED, "implementation": "ffmpeg-atempo"},
            "model": model,
        } for engine, name, short_name, voice, voice_name, model in (
            ("coqui", "Coqui Thorsten VITS", "Coqui Thorsten", "thorsten", "Thorsten", COQUI_MODEL),
            ("coqui-reference", "Coqui Thorsten + OpenVoice V2", "Coqui OpenVoice", "reference", "Reference", COQUI_REFERENCE_MODEL),
        )},
        "f5-tts": {
            "name": "F5-TTS Flow-Matching", "short_name": "F5-TTS", "tier": "retired", "targets": ["local"], "languages": ["de", "en"],
            "creation_enabled": False, "runtime_status": "unavailable",
            "runtime_reason": "The bundled F5-TTS runtime is unavailable; existing profiles remain readable for export and cached audio.",
            "voices": {"reference": {"name": "Reference", "languages": ["de", "en"]}},
            "reference_required": True,
            "reference_modes": ["single"],
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": DEFAULT_PLAYBACK_SPEED, "implementation": "ffmpeg-atempo"},
            "model": F5_MODEL,
        },
        "qwen3-design": {
            "name": "Qwen3-TTS 1.7B VoiceDesign", "short_name": "Qwen3 VoiceDesign", "tier": "advanced",
            "targets": ["local", "jetson"], "languages": list(QWEN_LANGUAGES), "voices": {}, "voice_design": True,
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": DEFAULT_PLAYBACK_SPEED, "implementation": "ffmpeg-atempo"},
            "model": QWEN_DESIGN_MODEL,
        },
        "qwen3-base": {
            "name": "Qwen3-TTS 1.7B Base", "short_name": "Qwen3 Base", "tier": "advanced",
            "targets": ["local", "jetson"], "languages": list(QWEN_LANGUAGES),
            "voices": {"reference": {"name": "Reference", "languages": list(QWEN_LANGUAGES)}},
            "reference_required": True,
            "reference_modes": ["single", "set"],
            "reference_set_fallback": REFERENCE_SET_FALLBACK,
            "speed": {"supported": True, "minimum": MIN_PLAYBACK_SPEED, "maximum": MAX_PLAYBACK_SPEED,
                      "default": DEFAULT_PLAYBACK_SPEED, "implementation": "ffmpeg-atempo"},
            "model": QWEN_BASE_MODEL,
        },
    }
    for engine, capability in capabilities.items():
        if engine not in {"mlx-audio", "ims-toucan", "openai-compatible", "zonos3-official", "pokka"}:
            capability["creation_enabled"] = False
        capability.setdefault("reference_modes", ["single"])
        support = speech_control_support(engine)
        capability["instructions"] = support.direction == "model_interpreted"
        capability["control_support"] = support.as_dict()
    return capabilities


def requires_audio_migration(raw: object) -> bool:
    """Identify retained removed-engine profiles without interpreting their data."""
    if not isinstance(raw, Mapping) or not isinstance(raw.get("profiles"), Mapping):
        return False
    return any(isinstance(profile, Mapping) and profile.get("engine") == "piper"
               for profile in raw["profiles"].values())


def migrate_audio_settings(
    raw: object, *, replacements: Mapping[str, str], instructions: Mapping[str, str] | None = None,
) -> AudioSettings:
    """Build an explicit migration candidate without mutating input or writing files.

    Every removed engine profile needs a chosen Qwen preset. Original identity,
    language, structural pauses and pronunciation replacements are retained.
    Exact old speed and timbre have no equivalent: speed becomes 1.0 and style
    instructions require a separate explicit choice. Persist only after backup
    and review through the project settings transaction.
    """
    if not isinstance(raw, Mapping) or not isinstance(raw.get("profiles"), Mapping):
        raise ValueError("Migration requires existing versioned audio settings")
    profiles = raw["profiles"]
    legacy_ids = {key for key, profile in profiles.items()
                  if isinstance(profile, Mapping) and profile.get("engine") == "piper"}
    if set(replacements) != legacy_ids:
        raise ValueError("Provide exactly one explicit Qwen preset replacement for every removed Piper profile")
    styles = instructions if instructions is not None else {}
    if not set(styles).issubset(legacy_ids):
        raise ValueError("Migration instructions must name a replaced profile")
    candidates: dict[str, Any] = dict(profiles)
    for key in legacy_ids:
        original = profiles[key]
        candidate = {**original, "engine": "qwen3", "voice": replacements[key],
                     "speed": 1.0, "instructions": styles.get(key, "")}
        candidates[key] = AudioProfile.model_validate(candidate).model_dump()
    return AudioSettings.model_validate({**raw, "profiles": candidates})
