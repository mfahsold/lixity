"""Model-neutral speech control semantics and explicit backend support.

These helpers do not interpret manuscript markup or promise that a model will
honour delivery instructions. A spoken-form substitution changes only the text
sent to the model; it is not a phonetic transcription.
"""
from __future__ import annotations

import re
import unicodedata
from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from functools import lru_cache
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SerializerFunctionWrapHandler, model_serializer

MIN_EXPLICIT_PAUSE_SECONDS = 0
MAX_EXPLICIT_PAUSE_SECONDS = 10
ExplicitPauseSeconds = Annotated[float, Field(ge=MIN_EXPLICIT_PAUSE_SECONDS, le=MAX_EXPLICIT_PAUSE_SECONDS)]

_EDITORIAL_MARKER = re.compile(r"\[(?:TODO|PRÜFEN|ACHTUNG|SACHCHECK)[^\]]*\]", re.IGNORECASE)


def strip_spoken_editorial_markers(text: str) -> str:
    """Remove inline editorial flags before projecting manuscript text to speech."""
    return _EDITORIAL_MARKER.sub("", text)

ZONOS3_CONTROL_LIMITS: Mapping[str, tuple[float, float]] = MappingProxyType({
    "delivery.whisper": (-2.0, 2.0),
    "delivery.loud": (-2.0, 2.0),
    "delivery.tempo": (-2.0, 2.0),
    "delivery.conversational": (-2.0, 2.0),
    "expressive.expressive": (0.0, 2.0),
    "mood.arousal": (-4.0, 4.0),
    "mood.loudness": (-4.0, 4.0),
    "mood.tempo": (-4.0, 4.0),
    "emphasis_nv_nodur.emphasis": (0.0, 4.0),
})
ZONOS3_SPAN_ONLY_CONTROLS: frozenset[str] = frozenset({"emphasis_nv_nodur.emphasis"})


def validate_steering_controls(
    controls: Mapping[str, float], *, span_only: bool = False,
) -> None:
    """Validate hidden-space steering control names, placement and numeric bounds."""
    for name, dose in controls.items():
        if span_only:
            if name not in ZONOS3_SPAN_ONLY_CONTROLS:
                raise ValueError("Official ZONOS3 profile spans currently support emphasis only")
        elif name in ZONOS3_SPAN_ONLY_CONTROLS:
            raise ValueError("Official ZONOS3 emphasis is span-only")
        bounds = ZONOS3_CONTROL_LIMITS.get(name)
        if bounds is None:
            raise ValueError(f"Unknown Official ZONOS3 steering control: {name}")
        if not bounds[0] <= dose <= bounds[1]:
            raise ValueError(
                f"Official ZONOS3 control '{name}' must be between {bounds[0]} and {bounds[1]}"
            )


class SpeechProsody(BaseModel):
    """Sparse model controls; omitted values inherit rather than reset a profile.

    Variance scales are dimensionless model parameters, not pitch in Hz, energy
    in dB, or guarantees about absolute audio duration.
    """

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, hide_input_in_errors=True)
    duration_scaling_factor: float | None = Field(default=None, ge=0.5, le=2.0)
    pitch_variance_scale: float | None = Field(default=None, ge=0.0, le=2.0)
    energy_variance_scale: float | None = Field(default=None, ge=0.0, le=2.0)
    pause_duration_scaling_factor: float | None = Field(default=None, ge=0.0, le=3.0)
    prosody_creativity: float | None = Field(default=None, ge=0.0, le=1.2)

    @model_serializer(mode="wrap")
    def serialize_controls(self, handler: SerializerFunctionWrapHandler) -> dict[str, float]:
        return {key: value for key, value in handler(self).items() if value is not None}


def prosody_capabilities() -> dict[str, dict[str, float | str]]:
    """Bounds and actual synthesis semantics shared by configuration and UI."""
    return {key: {"minimum": minimum, "maximum": maximum, "default": default,
                  "implementation": implementation} for key, minimum, maximum, default, implementation in (
        ("duration_scaling_factor", 0.5, 2.0, 1.0, "model-duration-scale"),
        ("pitch_variance_scale", 0.0, 2.0, 1.0, "model-pitch-variance"),
        ("energy_variance_scale", 0.0, 2.0, 1.0, "model-energy-variance"),
        ("pause_duration_scaling_factor", 0.0, 3.0, 1.0, "model-internal-pause-scale"),
        ("prosody_creativity", 0.0, 1.2, 0.1, "model-prosody-sampling"),
    )}


@dataclass(frozen=True)
class SpeechControlSupport:
    """Advertised implementation, separate from an author's desired effect."""

    pronunciation: Literal["text_substitution"]
    direction: Literal["model_interpreted", "unsupported"]
    pauses: Literal["explicit_silence"]
    phonemes: bool
    ssml: bool
    precise_rate: bool
    structured_prosody: bool = False
    emphasis: Literal["unsupported", "model_interpreted", "model_steered"] = "unsupported"
    breaths: Literal["unsupported", "explicit_silence"] = "unsupported"
    hidden_steering: bool = False

    def as_dict(self) -> dict[str, object]:
        result: dict[str, object] = asdict(self)
        result.pop("structured_prosody")
        result["pause_seconds"] = {"minimum": MIN_EXPLICIT_PAUSE_SECONDS, "maximum": MAX_EXPLICIT_PAUSE_SECONDS}
        if self.structured_prosody:
            result["prosody"] = prosody_capabilities()
        return result


_QWEN_SUPPORT = SpeechControlSupport(
    pronunciation="text_substitution", direction="model_interpreted", pauses="explicit_silence",
    phonemes=False, ssml=False, precise_rate=False, emphasis="model_interpreted",
)
_QWEN_BASE_SUPPORT = SpeechControlSupport(
    pronunciation="text_substitution", direction="unsupported", pauses="explicit_silence",
    phonemes=False, ssml=False, precise_rate=False,
)
_TOUCAN_SUPPORT = SpeechControlSupport(
    pronunciation="text_substitution", direction="unsupported", pauses="explicit_silence",
    phonemes=True, ssml=False, precise_rate=False, structured_prosody=True,
)
_ZONOS3_OFFICIAL_SUPPORT = SpeechControlSupport(
    pronunciation="text_substitution", direction="unsupported", pauses="explicit_silence",
    phonemes=False, ssml=False, precise_rate=False, emphasis="model_steered",
    hidden_steering=True,
)


_ENGINE_SUPPORT: Mapping[str, SpeechControlSupport] = MappingProxyType({
    "qwen3": _QWEN_SUPPORT,
    "qwen3-design": _QWEN_SUPPORT,
    "qwen3-base": _QWEN_BASE_SUPPORT,
    "coqui": _QWEN_BASE_SUPPORT,
    "coqui-reference": _QWEN_BASE_SUPPORT,
    "f5-tts": _QWEN_BASE_SUPPORT,
    "ims-toucan": _TOUCAN_SUPPORT,
    "mlx-audio": _QWEN_BASE_SUPPORT,
    "zonos3-official": _ZONOS3_OFFICIAL_SUPPORT,
    "pokka": _QWEN_BASE_SUPPORT,
})


def speech_control_support(engine: str, *, supports_instructions: bool = False) -> SpeechControlSupport:
    """Describe the actual Lixity adapter, not the model's theoretical features."""
    if engine == "openai-compatible":
        return _QWEN_SUPPORT if supports_instructions else _QWEN_BASE_SUPPORT
    try:
        return _ENGINE_SUPPORT[engine]
    except KeyError:
        raise ValueError("Unknown speech engine") from None


def validate_pronunciation_keys(substitutions: Mapping[str, str], *, case_sensitive: bool = True) -> None:
    """Reject keys that Python's case-insensitive regex treats as equivalent."""
    if any(not key for key in substitutions):
        raise ValueError("Pronunciation terms must not be empty")
    if not case_sensitive:
        seen: list[str] = []
        for key in substitutions:
            if any(re.fullmatch(re.escape(other), key, re.IGNORECASE) for other in seen):
                raise ValueError("Case-insensitive pronunciation keys are ambiguous")
            seen.append(key)


@lru_cache(maxsize=64)
def _pronunciation_pattern(terms: tuple[str, ...], case_sensitive: bool,
                           whole_words: bool) -> tuple[list[str], re.Pattern[str]]:
    validate_pronunciation_keys(dict.fromkeys(terms, ""), case_sensitive=case_sensitive)
    keys = sorted(terms, key=len, reverse=True)
    alternatives = "|".join(f"(?P<term{idx}>{re.escape(key)})" for idx, key in enumerate(keys))
    expression = f"(?<!\\w)(?:{alternatives})(?!\\w)" if whole_words else alternatives
    pattern = re.compile(expression, 0 if case_sensitive else re.IGNORECASE)
    return keys, pattern


def pronunciation_spans(text: str, substitutions: Mapping[str, str], *,
                        case_sensitive: bool = True, whole_words: bool = False,
                        left_context: str = "", right_context: str = "") -> list[tuple[int, int, str]]:
    """Return actual longest-first matches in original text, including identity replacements."""
    if not substitutions:
        return []
    keys, pattern = _pronunciation_pattern(tuple(substitutions), case_sensitive, whole_words)
    result: list[tuple[int, int, str]] = []
    for match in pattern.finditer(text):
        if whole_words:
            before = text[match.start() - 1] if match.start() else left_context[-1:]
            after = text[match.end()] if match.end() < len(text) else right_context[:1]
            if any(char and (char.isalnum() or char == "_" or unicodedata.category(char).startswith("M"))
                   for char in (before, after)):
                continue
        group = match.lastgroup
        if group is None:  # All alternatives are named and exactly one must match.
            raise RuntimeError("Pronunciation match has no rule")
        result.append((match.start(), match.end(), substitutions[keys[int(group[4:])]]))
    return result


def apply_pronunciation(text: str, substitutions: Mapping[str, str], *,
                        case_sensitive: bool = True, whole_words: bool = False,
                        left_context: str = "", right_context: str = "") -> str:
    """Apply longest-first literal replacements without recursively matching replacements."""
    return apply_pronunciation_spans(text, pronunciation_spans(
        text, substitutions, case_sensitive=case_sensitive, whole_words=whole_words,
        left_context=left_context, right_context=right_context,
    ))


def apply_pronunciation_spans(text: str, spans: list[tuple[int, int, str]]) -> str:
    """Project ordered, nonoverlapping source spans into spoken text."""
    pieces: list[str] = []
    previous = 0
    for start, end, replacement in spans:
        pieces.extend((text[previous:start], replacement))
        previous = end
    pieces.append(text[previous:])
    return "".join(pieces)


def merge_pronunciation_spans(legacy: list[tuple[int, int, str]],
                              selected: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """Prefer explicit lexicon terms where a legacy text replacement overlaps."""
    if not selected:
        return legacy
    ends = [end for _, end, _ in selected]
    spans = list(selected)
    for start, end, replacement in legacy:
        candidate = bisect_right(ends, start)
        if candidate == len(selected) or end <= selected[candidate][0]:
            spans.append((start, end, replacement))
    return sorted(spans)


def project_phoneme_spans(replacements: list[tuple[int, int, str]],
                          overrides: Mapping[tuple[int, int], str]) -> tuple[tuple[int, int, str], ...]:
    """Translate source offsets for explicitly selected terms to prepared text."""
    delta = 0
    result = []
    for start, end, replacement in replacements:
        length = len(replacement)
        if (start, end) in overrides:
            result.append((start + delta, start + delta + length, overrides[start, end]))
        delta += length - (end - start)
    return tuple(result)


def phoneme_spans(text: str, overrides: Mapping[str, str]) -> list[tuple[int, int, str]]:
    """Exact whole-word IPA overrides on prepared text, with Unicode boundaries."""
    return pronunciation_spans(text, overrides, whole_words=True)


def phonetic_segments(text: str, overrides: Mapping[str, str], *, maximum: int) -> list[str]:
    """Split only at whitespace outside overrides; never truncate an IPA rule.

    Used only for profiles with actual phonetic rules. Plain text keeps the
    established sentence packing algorithm and unchanged cache identities.
    """
    protected = phoneme_spans(text, overrides)
    pieces: list[str] = []
    cursor = 0
    while cursor < len(text):
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        if cursor == len(text):
            break
        limit = min(len(text), cursor + maximum)
        if limit == len(text):
            pieces.append(text[cursor:].rstrip())
            break
        boundaries = [match.start() for match in re.finditer(r"\s+", text[cursor:limit + 1])]
        candidates = [cursor + index for index in boundaries
                      if index and not any(start < cursor + index < end for start, end, _ in protected)]
        if not candidates:
            raise ValueError("A word or phonetic override exceeds the speech segment limit; it was not split")
        end = candidates[-1]
        pieces.append(text[cursor:end].rstrip())
        cursor = end
    return pieces


def combine_delivery(profile_instruction: str, passage_instruction: str) -> str:
    """Combine explicit author instructions; the model decides their effect."""
    return " ".join(part for part in (profile_instruction, passage_instruction.strip()) if part)
