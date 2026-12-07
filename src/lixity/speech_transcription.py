"""Explicit transcription through a local MLX-Audio-compatible service."""
from __future__ import annotations

import errno
import hashlib
import json
import mimetypes
import secrets
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .io import FileUtils
from .speech_profiles import MLX_AUDIO_BASE_URL
from .speech_providers import (
    REQUEST_TIMEOUT_SECONDS,
    no_redirect_opener,
    speech_endpoint,
    validate_resolved_endpoint,
)

SCHEMA = "lixity-audio-transcription/1"
DEFAULT_MODEL = "mlx-community/parakeet-tdt-0.6b-v3"
DEFAULT_BASE_URL = MLX_AUDIO_BASE_URL
MAX_AUDIO_BYTES = 200 * 1024 * 1024
MAX_RESPONSE_BYTES = 16 * 1024 * 1024


def transcription_endpoint(base_url: str) -> str:
    """Derive the OpenAI-compatible transcription endpoint from a speech base URL."""
    return speech_endpoint(base_url).replace("/audio/speech", "/audio/transcriptions")


def _read_audio(path: str | Path) -> tuple[Path, bytes, str]:
    requested = Path(path).expanduser()
    try:
        data, _info = FileUtils.read_bounded_regular_bytes(
            requested, maximum=MAX_AUDIO_BYTES, nofollow=True, verify_stable=True
        )
    except OSError as exc:
        if exc.errno == errno.ELOOP or "symlink" in str(exc).lower():
            raise ValueError("Audio transcription input must not be a symlink") from exc
        if "changed" in str(exc).lower():
            raise ValueError("Audio changed while it was being read") from exc
        raise ValueError("Audio transcription requires a nonempty regular file within the size limit") from exc
    if not data or len(data) > MAX_AUDIO_BYTES:
        raise ValueError("Audio transcription requires a nonempty regular file within the size limit")
    return requested.resolve(strict=True), data, hashlib.sha256(data).hexdigest()


def _multipart(audio: Path, data: bytes, *, model: str, language: str | None) -> tuple[bytes, str]:
    boundary = "----lixity-" + secrets.token_hex(16)
    fields = {
        "model": model,
        "response_format": "ndjson",
        "word_timestamps": "true",
    }
    if language:
        fields["language"] = language
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend((
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
            value.encode("utf-8"),
            b"\r\n",
        ))
    content_type = mimetypes.guess_type(audio.name)[0] or "application/octet-stream"
    suffix = audio.suffix.lower()
    filename = "audio" + (suffix if 1 < len(suffix) <= 10 and suffix[1:].isalnum() else ".bin")
    chunks.extend((
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode(),
        f"Content-Type: {content_type}\r\n\r\n".encode(),
        data,
        b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ))
    return b"".join(chunks), boundary


def _word_timestamps(result: dict[str, Any]) -> list[dict[str, Any]]:
    words = result.get("words")
    if isinstance(words, list):
        return [dict(word) for word in words if isinstance(word, dict)]
    timestamps: list[dict[str, Any]] = []
    segments = result.get("segments")
    if isinstance(segments, list):
        for segment in segments:
            if not isinstance(segment, dict) or not isinstance(segment.get("words"), list):
                continue
            timestamps.extend(dict(word) for word in segment["words"] if isinstance(word, dict))
    if timestamps:
        return timestamps
    sentences = result.get("sentences")
    if isinstance(sentences, list):
        for sentence in sentences:
            if not isinstance(sentence, dict) or not isinstance(sentence.get("tokens"), list):
                continue
            for token in sentence["tokens"]:
                if not isinstance(token, dict):
                    continue
                timestamps.append({"word": token.get("text"), "start": token.get("start"),
                                   "end": token.get("end")})
    return timestamps


def transcribe_audio(
    audio_path: str | Path,
    *,
    model: str = DEFAULT_MODEL,
    language: str | None = None,
    base_url: str = DEFAULT_BASE_URL,
    opener: Any = None,
) -> dict[str, Any]:
    """Send one explicit multipart request and return validated transcript JSON."""
    if not model.strip() or model != model.strip() or len(model) > 200 or any(
        ord(character) < 32 for character in model
    ):
        raise ValueError("Transcription model must be bounded text without control characters")
    if language is not None and (
        not language.strip() or language != language.strip() or len(language) > 32
        or any(ord(character) < 32 for character in language)
    ):
        raise ValueError("Transcription language must be a short bounded code")
    endpoint = transcription_endpoint(base_url)
    try:
        validate_resolved_endpoint(endpoint)
    except OSError:
        if opener is None:
            raise RuntimeError("Transcription provider request failed or returned an invalid response") from None
    source, data, digest = _read_audio(audio_path)
    payload, boundary = _multipart(source, data, model=model, language=language)
    request = urllib.request.Request(  # noqa: S310 - explicit validated service URL
        endpoint,
        data=payload,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
    )
    client = no_redirect_opener(opener)
    try:
        with client.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            if response.status != 200 or response.headers.get_content_type() not in (
                "application/json", "application/x-ndjson",
            ):
                raise ValueError("Unexpected transcription response")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        raise RuntimeError(
            f"Transcription provider rejected the request (HTTP {code}); no redirect or retry was attempted"
        ) from None
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise RuntimeError("Transcription provider request failed or returned an invalid response") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("Transcription response exceeds the byte limit")
    try:
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("Transcription provider returned malformed JSON") from None
    results = [row for row in rows if isinstance(row, dict)]
    result = next((row for row in reversed(results) if isinstance(row.get("text"), str)), None)
    if result is None:
        raise ValueError("Transcription provider returned an invalid transcript")
    detected_language = result.get("language")
    return {
        **result,
        "schema_version": SCHEMA,
        "audio_sha256": digest,
        "model": model,
        "language": language if language is not None else detected_language,
        "words": _word_timestamps(result),
    }
