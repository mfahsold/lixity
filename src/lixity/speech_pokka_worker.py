"""Standalone subprocess protocol for the pinned native Pokka model."""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import re
import socket
import struct
import sys
import threading
import time
import wave
from importlib.metadata import version
from pathlib import Path
from typing import Any

RUNTIME_VERSION = "1.0.4"
MODEL_BYTES = 486_576_568
_BUNDLE_BYTES = 497_210_545
# Sorted lines of SHA-256, two spaces, and each relative path in the pinned bundle.
_BUNDLE_DIGEST = "61e8c40086cdf6b9d1b6ff3d848c8aa742b0a8acfed8bc3753c75ad9a168c02d"
MAX_REQUEST_BYTES = 8192
MAX_AUDIO_BYTES = 32 * 1024 * 1024
MAX_REFERENCE_BYTES = 3 * 1024 * 1024
READY = b"pokka-metal-ready"
_HEADER = struct.Struct("!I")


def _read_exact(sock: socket.socket, length: int) -> bytes:
    data = bytearray(length)
    remainder = memoryview(data)
    while remainder:
        count = sock.recv_into(remainder)
        if not count:
            raise EOFError("Pokka worker disconnected")
        remainder = remainder[count:]
    return bytes(data)


def receive(sock: socket.socket, maximum: int) -> bytes:
    size, = _HEADER.unpack(_read_exact(sock, _HEADER.size))
    if not 0 < size <= maximum:
        raise ValueError("Invalid Pokka worker message length")
    return _read_exact(sock, size)


def send(sock: socket.socket, data: bytes) -> None:
    sock.sendall(_HEADER.pack(len(data)))
    sock.sendall(data)


def verify_bundle(bundle: Path) -> None:
    """Verify every file used by the bundled frontend, model and fixed voices."""
    filenames = ["config.json", "frontend-pin.json", "model.safetensors", "tokenizer-v5.json"]
    files = [bundle / name for name in filenames]
    for folder in ("assets", "voices"):
        for path in (bundle / folder).rglob("*"):
            if path.is_file():
                files.append(path)
                if len(files) > 54:
                    raise ValueError("Pokka bundle does not match the pinned release")
    if len(files) != 54 or sum(path.stat().st_size for path in files) != _BUNDLE_BYTES:
        raise ValueError("Pokka bundle does not match the pinned release")
    combined = hashlib.sha256()
    for path in sorted(files):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        combined.update(f"{digest.hexdigest()}  {path.relative_to(bundle).as_posix()}\n".encode("ascii"))
    if combined.hexdigest() != _BUNDLE_DIGEST:
        raise ValueError("Pokka bundle does not match the pinned release")


def _read_request(sock: socket.socket, max_chars: int) -> tuple[str, str, str, bytes | None]:
    request: Any = json.loads(receive(sock, MAX_REQUEST_BYTES))
    if not isinstance(request, dict) or set(request) != {"text", "language", "voice"}:
        raise ValueError("Invalid Pokka request")
    text, language, voice = request["text"], request["language"], request["voice"]
    if (not isinstance(text, str) or not text.strip() or len(text) > max_chars
            or not isinstance(language, str) or not re.fullmatch(r"[a-z]{2}", language)
            or not isinstance(voice, str) or not re.fullmatch(r"[a-z0-9-]{2,20}", voice)):
        raise ValueError("Invalid Pokka request")
    reference = receive(sock, MAX_REFERENCE_BYTES) if voice == "reference" else None
    return text, language, voice, reference


def _render(model: Any, text: str, language: str, voice: str, reference: Any) -> bytes:
    # These imports are only evaluated by the isolated runtime, never Lixity.
    import numpy as np
    import soundfile as sf

    conditioning: Any = voice
    if reference is not None:
        # The host also verifies the WAV format and decoded duration.
        with wave.open(io.BytesIO(reference), "rb") as reader:
            if (reader.getnchannels(), reader.getsampwidth(), reader.getframerate()) != (1, 2, 24_000):
                raise ValueError("Invalid Pokka reference format")
        samples, rate = sf.read(io.BytesIO(reference), dtype="float32")
        conditioning = model.encode_voice(samples, sample_rate=rate)
        if not np.isfinite(conditioning).all() or not np.any(conditioning):
            raise ValueError("Invalid Pokka reference conditioning")
    wav, metadata = model.generate(text, lang=language, voice=conditioning)
    chunks = metadata.get("chunks")
    if (not isinstance(chunks, list) or not chunks
            or any(chunk.get("hit_cap") is not False
                   or not math.isfinite(chunk["seconds"]) or chunk["seconds"] <= 0 for chunk in chunks)
            or wav.ndim != 1 or not 0 < wav.size < (MAX_AUDIO_BYTES - 44) // 2
            or not np.isfinite(wav).all() or not np.any(wav)):
        raise ValueError("Pokka returned incomplete or invalid audio")
    output = io.BytesIO()
    sf.write(output, wav, 24_000, format="WAV", subtype="PCM_16")
    return output.getvalue()


def _exit_with_parent(parent_id: int) -> None:
    while os.getppid() == parent_id:
        time.sleep(0.5)
    os._exit(1)


def main() -> int:
    socket_fd, parent_id, max_chars = (int(value) for value in sys.argv[1:4])
    model_path = Path(sys.argv[4])
    threading.Thread(target=_exit_with_parent, args=(parent_id,), daemon=True).start()
    try:
        if version("pokka-tts") != RUNTIME_VERSION:
            return 1
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        verify_bundle(model_path)
        from pokka import PokkaTTS

        model = PokkaTTS.from_pretrained(model_path, variant="pokka", backend="metal")
        if model.backend != "metal" or model.SAMPLE_RATE != 24_000:
            return 1
        with socket.socket(fileno=socket_fd) as sock:
            send(sock, READY)
            while True:
                try:
                    text, language, voice, reference = _read_request(sock, max_chars)
                except EOFError:
                    return 0
                try:
                    # The upstream loader accepts paths as well as IDs. Keep this
                    # private protocol restricted to the supplied preset catalog.
                    if reference is None and voice not in model.list_voices():
                        raise ValueError("Unknown Pokka preset")
                    send(sock, _render(model, text, language, voice, reference))
                except Exception:  # noqa: BLE001 - prevent dependency errors from echoing private text
                    send(sock, b"failed")
    except Exception:  # noqa: BLE001 - startup errors are deliberately content-free
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
