"""Use the optional native Pokka runtime through a private local subprocess."""

from __future__ import annotations

import atexit
import contextlib
import json
import os
import platform
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from string import Template

from .audio_pcm import SPEECH_PCM_FORMAT, read_pcm_wav
from .io import sanitized_subprocess_env
from .speech_engines import POKKA_MODEL, POKKA_MODEL_REVISION, POKKA_SEGMENT_CHARS, POKKA_VOICES
from .speech_pokka_worker import (
    MAX_AUDIO_BYTES,
    MAX_REFERENCE_BYTES,
    MAX_REQUEST_BYTES,
    MODEL_BYTES,
    READY,
    RUNTIME_VERSION,
    receive,
    send,
)

_WORKER_SCRIPT = Path(__file__).with_name("speech_pokka_worker.py")
_STARTUP_TIMEOUT_SECONDS = 120.0
_REQUEST_TIMEOUT_SECONDS = 120.0
_IDLE_TIMEOUT_SECONDS = 300.0


def _paths() -> tuple[Path, Path]:
    home = Path.home()
    runtime = Path(os.environ.get(
        "LIXITY_POKKA_PYTHON", str(home / ".local/share/lixity/runtimes/pokka/bin/python"),
    )).expanduser()
    explicit = os.environ.get("LIXITY_POKKA_MODEL_DIR")
    if explicit:
        return runtime, Path(explicit).expanduser()
    xdg = Path(os.environ.get("XDG_CACHE_HOME", str(home / ".cache"))).expanduser()
    hf_home = Path(os.environ.get("HF_HOME", str(xdg / "huggingface"))).expanduser()
    hub_cache = Path(Template(os.environ.get("HF_HUB_CACHE", str(hf_home / "hub")))
                     .safe_substitute(os.environ)).expanduser()
    model_directory = "models--" + POKKA_MODEL.replace("/", "--")
    return runtime, hub_cache / model_directory / "snapshots" / POKKA_MODEL_REVISION / "pokka-q8"


def _supported() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def _inspect_installation(runtime: Path, model: Path) -> tuple[bool, bool]:
    available = (runtime.is_absolute() and runtime.is_file() and os.access(runtime, os.X_OK)
                 and _WORKER_SCRIPT.is_file())
    try:
        weights = model / "model.safetensors"
        cached = bool(
            model.is_absolute() and weights.is_file() and weights.stat().st_size == MODEL_BYTES
            and all((model / name).is_file() for name in ("config.json", "frontend-pin.json", "tokenizer-v5.json"))
            and (model / "assets").is_dir() and (model / "voices").is_dir()
        )
    except OSError:
        cached = False
    return available, cached


def pokka_status() -> dict[str, object]:
    """Inspect local prerequisites without starting a worker or fetching files."""
    runtime, model = _paths()
    available, cached = _inspect_installation(runtime, model)
    supported = _supported()
    ready = supported and available and cached
    reason = "pokka_worker_ready" if ready else "pokka_worker_or_model_missing"
    if not supported:
        reason = "pokka_requires_apple_silicon"
    return {
        "target": "local", "state": "ready" if ready else "unavailable",
        "transport": "isolated-process", "backend": "metal", "reason": reason,
        "model": POKKA_MODEL, "model_matches": True, "variant": "pokka",
        "model_revision": POKKA_MODEL_REVISION, "runtime_version": RUNTIME_VERSION,
        "runtime_available": supported and available, "model_cached": cached,
    }


class _PokkaSession:
    """Serialize rendering through a socketpair and release the model after inactivity."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None
        self._socket: socket.socket | None = None
        self._key: tuple[Path, Path] | None = None
        self._timer: threading.Timer | None = None
        self._deadline: float | None = None

    def _dispose(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._deadline = None
        self._key = None
        if self._socket is not None:
            self._socket.close()
            self._socket = None
        process, self._process = self._process, None
        if process is not None:
            with contextlib.suppress(ProcessLookupError):
                if process.poll() is None:
                    process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(ProcessLookupError):
                    process.kill()
                process.wait()

    def _expire(self, deadline: float) -> None:
        with self._lock:
            if self._deadline == deadline:
                self._dispose()

    def close(self) -> None:
        with self._lock:
            self._dispose()

    def _start(self, runtime: Path, model: Path) -> socket.socket:
        parent, child = socket.socketpair()
        self._socket = parent
        with child:
            fd = child.fileno()
            self._process = subprocess.Popen(  # noqa: S603 - fixed isolated worker script and explicitly local paths
                [str(runtime), "-I", "-B", str(_WORKER_SCRIPT), str(fd), str(os.getpid()),
                 str(POKKA_SEGMENT_CHARS), str(model)],
                pass_fds=(fd,),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=sanitized_subprocess_env(overrides={
                    "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
                }),
            )
        parent.settimeout(_STARTUP_TIMEOUT_SECONDS)
        if receive(parent, 64) != READY:
            raise RuntimeError("The pinned Pokka Metal worker failed to initialize")
        self._key = runtime, model
        return parent

    def synthesize(self, runtime: Path, model: Path, request: bytes, reference: bytes | None) -> bytes:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
                self._deadline = None
            if self._key != (runtime, model) or (self._process is not None and self._process.poll() is not None):
                self._dispose()
            try:
                sock = self._socket if self._socket is not None else self._start(runtime, model)
                sock.settimeout(_REQUEST_TIMEOUT_SECONDS)
                send(sock, request)
                if reference is not None:
                    send(sock, reference)
                data = receive(sock, MAX_AUDIO_BYTES)
                if data == b"failed":
                    raise RuntimeError("Pokka returned incomplete or invalid audio")
                params, frames = read_pcm_wav(data)
                if params != SPEECH_PCM_FORMAT or not any(frames):
                    raise RuntimeError("Pokka returned invalid PCM audio")
            except TimeoutError:
                from .speech import SpeechBackendTimeout

                self._dispose()
                raise SpeechBackendTimeout("The local Pokka Metal worker timed out") from None
            except (OSError, EOFError, ValueError):
                self._dispose()
                raise RuntimeError("The local Pokka Metal worker failed") from None
            except BaseException:
                self._dispose()
                raise
            self._deadline = time.monotonic() + _IDLE_TIMEOUT_SECONDS
            self._timer = threading.Timer(_IDLE_TIMEOUT_SECONDS, self._expire, (self._deadline,))
            self._timer.daemon = True
            self._timer.start()
            return data


_SESSION = _PokkaSession()
atexit.register(_SESSION.close)


def close_pokka_worker() -> None:
    """Release a Pokka worker started by the current process."""
    _SESSION.close()


def synthesize_pokka(text: str, *, language: str, voice: str, reference_audio: bytes | None = None) -> bytes:
    """Render a bounded segment through Metal using a local validated voice."""
    if not text.strip() or len(text) > POKKA_SEGMENT_CHARS:
        raise ValueError(f"Pokka requires 1–{POKKA_SEGMENT_CHARS} characters")
    if language not in POKKA_VOICES:
        raise ValueError("Unsupported Pokka project language")
    if voice not in (*POKKA_VOICES[language], "reference") or (voice == "reference") != (reference_audio is not None):
        raise ValueError("Pokka requires a known preset or its verified project reference")
    if reference_audio is not None:
        if not 44 < len(reference_audio) <= MAX_REFERENCE_BYTES:
            raise ValueError("Invalid Pokka reference size")
        if read_pcm_wav(reference_audio)[0] != SPEECH_PCM_FORMAT:
            raise ValueError("Pokka reference must use 24 kHz mono PCM WAV")
    request = json.dumps({"text": text, "language": language, "voice": voice},
                         ensure_ascii=False).encode("utf-8")
    if len(request) > MAX_REQUEST_BYTES:
        raise ValueError("Pokka request exceeds its byte limit")
    if not _supported():
        raise RuntimeError("Pokka Metal synthesis requires Apple Silicon")
    runtime, model = _paths()
    available, cached = _inspect_installation(runtime, model)
    if not available or not cached:
        raise FileNotFoundError("Pokka requires the isolated runtime and pinned full local checkpoint")
    return _SESSION.synthesize(runtime, model, request, reference_audio)
