"""Optional IMS Toucan worker with explicit local assets and strict controls.

The model stack is imported only inside the worker. Normal application imports
need no torch, phonemizer, SpeechBrain or upstream checkout.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import io
import math
import os
import re
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .log import get_logger
from .speech_controls import phoneme_spans
from .speech_engines import REFERENCE_SET_AGGREGATION_VERSION, TOUCAN_MODEL
from .speech_lifecycle import (
    add_lifecycle_arguments,
    serve_worker,
    set_offline_hf_env,
    validate_worker_compute,
)
from .speech_observability import audio_event
from .speech_profiles import AudioProfile
from .speech_worker import (
    SAMPLE_RATE,
    SpeechRequestValidationError,
    _decode_reference,
    _decode_toucan_reference_parts,
    synthesize_native,
)

if TYPE_CHECKING:
    from .speech_references import VoiceReference

UPSTREAM_REVISION = "3cc2094d9c7123336eda7e299ac0bc90319ca9ff"
_MIN_CHECKPOINT_TORCH = (2, 6, 0)
_LANGUAGES = {"de": ("deu", "de"), "en": ("eng", "en-us")}
_SPEAKER_FILES = ("hyperparams.yaml", "embedding_model.ckpt", "classifier.ckpt",
                  "mean_var_norm_emb.ckpt", "label_encoder.txt")
_SUFFIX_MODIFIERS = frozenset("\u02d0\u02d1\u0306\u0303\u0327\u02b7\u02b0\u02e0\u02c1\u02c0\u02bc"
                              "\u0339\u031e\u032a\u032c\u031d\u0330\u0308\u031c\u0325"
                              "\u02e5\u02e6\u02e7\u02e8\u02e9\u2b67\u2b68\u2b81\u2b83")


def _normalized_mean_speaker_embedding(embeddings: Sequence[Any], numpy: Any) -> Any:
    """Normalize same-shape finite ECAPA vectors, average, then normalize."""
    arrays = [
        embedding.detach().cpu().numpy() if hasattr(embedding, "detach")
        else numpy.asarray(embedding)
        for embedding in embeddings
    ]
    if not arrays:
        raise ValueError("IMS Toucan returned an invalid speaker embedding")
    arrays = [numpy.asarray(embedding, dtype=numpy.float32) for embedding in arrays]
    shape = arrays[0].shape
    normalized = []
    for embedding in arrays:
        norm = float(numpy.linalg.norm(embedding))
        if (embedding.shape != shape or not numpy.isfinite(embedding).all()
                or not math.isfinite(norm) or norm <= 0.0):
            raise ValueError("IMS Toucan returned an invalid speaker embedding")
        normalized.append(embedding / norm)
    mean = numpy.mean(normalized, axis=0)
    norm = float(numpy.linalg.norm(mean))
    if not numpy.isfinite(mean).all() or not math.isfinite(norm) or norm <= 0.0:
        raise ValueError("IMS Toucan returned an invalid combined speaker embedding")
    return mean / norm


def _reference_cache_key(
    decoded_parts: Sequence[tuple[bytes, bytes]], *, reference_set: bool,
) -> str | tuple[str, tuple[bytes, ...]]:
    """Bind set memory to ordered audio hashes and the aggregation version."""
    hashes = tuple(hashlib.sha256(audio).digest() for audio, _frames in decoded_parts)
    if reference_set:
        return REFERENCE_SET_AGGREGATION_VERSION, hashes
    return hashes[0].hex()


def synthesize_toucan(text: str, profile: AudioProfile, *, target: str = "local", opener: Any = None,
                      reference: VoiceReference | None = None) -> bytes:
    """Use the shared transport without changing an unavailable execution target."""
    if profile.engine != "ims-toucan" or profile.instructions:
        raise ValueError("IMS Toucan requires structured controls, not free-text direction")
    return synthesize_native(text, profile, target=target, opener=opener, reference=reference)


def prepare_phones(text: str, overrides: Mapping[str, str], *, phonemize: Callable[[str], str],
                   validate: Callable[[str], None]) -> str:
    """Phonemize plain gaps; preserve each explicit, validated IPA replacement."""
    pieces: list[str] = []
    previous = 0
    for start, end, replacement in phoneme_spans(text, overrides):
        if any(char in replacement for char in "~#.!?"):
            raise SpeechRequestValidationError(
                "reserved_control_token", "Reserved control token in IMS Toucan pronunciation"
            )
        validate(replacement)
        if start > previous:
            pieces.append(phonemize(text[previous:start]))
        pieces.append(replacement)
        previous = end
    if previous < len(text):
        pieces.append(phonemize(text[previous:]))
    phones = "~" + "".join(pieces) + "~#"
    validate(phones)
    return phones


def _validate_phone_order(phones: str, base_phones: Collection[str]) -> None:
    """Prevent upstream modifiers from targeting silence or disappearing."""
    preceding_phone = False
    modifiers: set[str] = set()
    for index, char in enumerate(phones):
        if char == "\u02c8":
            if index + 1 == len(phones) or phones[index + 1] not in base_phones:
                raise SpeechRequestValidationError(
                    "invalid_modifier_order", "Unsupported phoneme modifier order in IMS Toucan pronunciation"
                )
            preceding_phone = False
        elif char in _SUFFIX_MODIFIERS:
            if not preceding_phone or char in modifiers:
                raise SpeechRequestValidationError(
                    "invalid_modifier_order", "Unsupported phoneme modifier order in IMS Toucan pronunciation"
                )
            modifiers.add(char)
        else:
            preceding_phone = char in base_phones
            modifiers.clear()


def _normalize_gap(raw: str, postprocess: Callable[[str], str]) -> str:
    """Normalize G2P output without trimming punctuation pauses inside a sentence."""
    # The pinned frontend strips edge silence and prepends one leading silence.
    # Temporary phones keep meaningful gap-edge pauses away from those edges.
    normalized = postprocess("a" + raw + "a")
    if not isinstance(normalized, str) or not normalized.startswith("~a") or not normalized.endswith("a"):
        raise ValueError("IMS Toucan phonemization returned invalid data")
    return normalized[2:-1]


def _local_files(directory: Path, names: tuple[str, ...]) -> Path:
    try:
        root = directory.expanduser().resolve(strict=True)
    except OSError as exc:
        raise ValueError("IMS Toucan requires complete local assets") from exc
    if not root.is_dir() or any(not (root / name).is_file() or (root / name).stat().st_size == 0 for name in names):
        raise ValueError("IMS Toucan requires complete local assets: " + ", ".join(names))
    return root


def _validate_assets(source_dir: Path, model_dir: Path, speaker_dir: Path, *, device: str = "cpu",
                  threads: int = 4) -> tuple[Path, Path, Path]:
    """Validate local settings without importing the optional inference stack."""
    validate_worker_compute(device, threads)
    source = _local_files(source_dir, ("Modules/ToucanTTS/InferenceToucanTTS.py",
                                      "Modules/Vocoder/HiFiGAN_Generator.py",
                                      "Preprocessing/TextFrontend.py", "Preprocessing/multilinguality/iso_lookup.json"))
    model = _local_files(model_dir, ("ToucanTTS.pt", "Vocoder.pt"))
    speaker = _local_files(speaker_dir, _SPEAKER_FILES)
    return source, model, speaker


def load_renderer(source_dir: Path, model_dir: Path, speaker_dir: Path, *, device: str = "cpu",
                  threads: int = 4) -> Callable[[dict[str, Any]], bytes]:
    """Load only supplied checkpoints; never request missing model resources."""
    source, model, speaker = _validate_assets(source_dir, model_dir, speaker_dir, device=device, threads=threads)
    set_offline_hf_env(datasets=True)
    os.environ.setdefault("MPLBACKEND", "Agg")
    sys.path.insert(0, str(source))
    return _load_runtime(model, speaker, device=device, threads=threads)


def _load_runtime(model_dir: Path, speaker_dir: Path, *, device: str, threads: int) -> Callable[[dict[str, Any]], bytes]:
    torch = importlib.import_module("torch")
    # PyTorch through 2.5.1 is affected even with weights_only=True (CVE-2025-32434).
    reported_version = str(getattr(torch, "__version__", ""))
    version = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)(?:\+[A-Za-z0-9.]+)?", reported_version)
    if version is None or tuple(map(int, version.groups())) < _MIN_CHECKPOINT_TORCH:
        minimum = ".".join(map(str, _MIN_CHECKPOINT_TORCH))
        raise ValueError(f"IMS Toucan checkpoint loading requires PyTorch {minimum} or later (stable release)")
    if device == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA was requested but is unavailable")
    torch.set_num_threads(threads)
    soundfile = importlib.import_module("soundfile")
    numpy = importlib.import_module("numpy")
    resample = importlib.import_module("torchaudio.transforms").Resample
    frontend_module = importlib.import_module("Preprocessing.TextFrontend")
    features = importlib.import_module("Preprocessing.articulatory_features")
    backend_class = importlib.import_module("phonemizer.backend").EspeakBackend
    # Initialize eSpeak explicitly. Do not use upstream's constructor or G2P
    # fallback: missing eSpeak must not download Transphone or print prose.
    backends = {language: backend_class(language=codes[1], preserve_punctuation=True, with_stress=True,
                                        language_switch="remove-flags") for language, codes in _LANGUAGES.items()}
    frontend = frontend_module.ArticulatoryCombinedTextFrontend.__new__(frontend_module.ArticulatoryCombinedTextFrontend)
    frontend.phone_to_vector = features.generate_feature_table()
    base_phones = set(frontend.phone_to_vector) - set("~#.!? ")
    frontend.add_silence_to_end = False
    frontend.use_word_boundaries = True
    frontend.peaking_perms = []
    frontend.dipping_perms = []
    frontend.rising_perms = []
    frontend.falling_perms = []
    if not callable(getattr(frontend, "postprocess_phoneme_string", None)):
        raise ValueError("Unsupported IMS Toucan checkout; use the documented pinned revision")

    checkpoint = torch.load(model_dir / "ToucanTTS.pt", map_location="cpu", weights_only=True)
    acoustic = importlib.import_module("Modules.ToucanTTS.InferenceToucanTTS").ToucanTTS(
        weights=checkpoint["model"], config=checkpoint["config"])
    with torch.no_grad():
        acoustic.store_inverse_all()
    acoustic = acoustic.to(device).eval()
    vocoder = importlib.import_module("Modules.Vocoder.HiFiGAN_Generator").HiFiGAN()
    vocoder.load_state_dict(torch.load(model_dir / "Vocoder.pt", map_location="cpu", weights_only=True))
    vocoder = vocoder.to(device).eval()
    vocoder.remove_weight_norm()
    encoder = importlib.import_module("speechbrain.pretrained").EncoderClassifier.from_hparams(
        source=str(speaker_dir), savedir=str(speaker_dir), overrides={"pretrained_path": str(speaker_dir)},
        run_opts={"device": device})
    language_ids = {language: frontend_module.get_language_id(codes[0]) for language, codes in _LANGUAGES.items()}
    if any(value is None for value in language_ids.values()):
        raise ValueError("IMS Toucan checkout lacks a configured language")
    reference_key: str | tuple[str, tuple[bytes, ...]] | None = None
    reference_embedding: Any = None

    def validate(phones: str) -> None:
        # Upstream normalizes these two symbols even with input_phonemes=True.
        # Explicit pronunciations must not be silently rewritten.
        if any(char in phones for char in "ɚᵻ"):
            raise SpeechRequestValidationError(
                "unsupported_phoneme", "Unsupported phoneme in IMS Toucan pronunciation"
            )
        _validate_phone_order(phones, base_phones)
        try:
            frontend.string_to_tensor(phones, input_phonemes=True, handle_missing=False)
        except (KeyError, IndexError, ValueError) as exc:
            raise SpeechRequestValidationError(
                "unsupported_phoneme", "Unsupported phoneme or modifier order in IMS Toucan pronunciation"
            ) from exc

    def render(request: dict[str, Any]) -> bytes:
        nonlocal reference_key, reference_embedding
        language = request["language"]
        if language not in _LANGUAGES or request.get("instructions"):
            raise ValueError("Unsupported IMS Toucan language or free-text direction")

        def phonemize(text: str) -> str:
            if not text.strip():
                return " "
            try:
                raw = backends[language].phonemize([text], strip=True)[0]
            except Exception as exc:
                raise ValueError("IMS Toucan phonemization failed; no fallback was used") from exc
            if not isinstance(raw, str):
                raise ValueError("IMS Toucan phonemization returned invalid data")
            normalized = _normalize_gap(raw, lambda phones: frontend.postprocess_phoneme_string(phones, True, False, False))
            return (" " if text[0].isspace() else "") + normalized + (" " if text[-1].isspace() else "")

        phones = prepare_phones(request["input"], request["phonemes"], phonemize=phonemize, validate=validate)
        reference_set = "reference_parts" in request
        if reference_set:
            if "reference_audio" in request or "reference_text" in request:
                raise ValueError("IMS Toucan reference parts and singular reference fields are mutually exclusive")
            decoded_parts = _decode_toucan_reference_parts(request["reference_parts"])
        else:
            decoded_parts = [_decode_reference(request["reference_audio"], request["reference_text"])]
        key = _reference_cache_key(decoded_parts, reference_set=reference_set)
        embedding_outcome = "hit" if key == reference_key else "miss"
        with torch.inference_mode():
            if key != reference_key:
                if not reference_set:
                    _reference_audio, frames = decoded_parts[0]
                    waveform = numpy.frombuffer(frames, dtype="<i2").astype(numpy.float32) / 32768.0
                    waveform = torch.tensor(waveform, device=device)
                    waveform = resample(orig_freq=SAMPLE_RATE, new_freq=16000).to(device)(waveform)
                    reference_embedding = encoder.encode_batch(wavs=waveform.unsqueeze(0)).squeeze()
                else:
                    embeddings = []
                    for _audio, frames in decoded_parts:
                        waveform = numpy.frombuffer(frames, dtype="<i2").astype(numpy.float32) / 32768.0
                        waveform = torch.tensor(waveform, device=device)
                        waveform = resample(orig_freq=SAMPLE_RATE, new_freq=16000).to(device)(waveform)
                        embeddings.append(encoder.encode_batch(wavs=waveform.unsqueeze(0)).squeeze())
                    reference_embedding = torch.tensor(
                        _normalized_mean_speaker_embedding(embeddings, numpy), device=device,
                    )
                reference_key = key
            audio_event(get_logger("speech.worker"), "audio_reference", component="reference", feature="embedding",
                        stage="finish", embedding_outcome=embedding_outcome,
                        reference_mode="set" if reference_set else "single", part_count=len(decoded_parts),
                        aggregation_version=1 if reference_set else None,
                        embedding_dimensions=int(reference_embedding.shape[-1]))
            vectors = frontend.string_to_tensor(phones, input_phonemes=True, handle_missing=False).to(device)
            mel, _durations, _pitch, _energy = acoustic(
                vectors, return_duration_pitch_energy=True, utterance_embedding=reference_embedding,
                lang_id=language_ids[language].to(device), **request["prosody"])
            waveform = vocoder(mel.unsqueeze(0)).squeeze().cpu().numpy()
        if waveform.ndim != 1 or not waveform.size or not numpy.isfinite(waveform).all():
            raise ValueError("IMS Toucan returned invalid audio")
        output = io.BytesIO()
        soundfile.write(output, waveform, SAMPLE_RATE, format="WAV", subtype="PCM_16")
        return output.getvalue()

    return render


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Local pinned IMS Toucan checkout")
    parser.add_argument("--model", required=True, type=Path, help="Local ToucanTTS.pt and Vocoder.pt directory")
    parser.add_argument("--speaker", required=True, type=Path, help="Local SpeechBrain ECAPA checkpoint directory")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--threads", type=int, default=4)
    add_lifecycle_arguments(parser)
    args = parser.parse_args()
    source, model, speaker = _validate_assets(args.source, args.model, args.speaker,
                                             device=args.device, threads=args.threads)
    serve_worker(partial(load_renderer, source, model, speaker, device=args.device, threads=args.threads),
                 model=TOUCAN_MODEL, port=8772, idle_timeout_seconds=args.idle_timeout_seconds)


if __name__ == "__main__":
    main()
