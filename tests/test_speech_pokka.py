"""Verify the optional Pokka adapter without installing native dependencies."""

from __future__ import annotations

import hashlib
import socket
import struct
import sys
from pathlib import Path

import pytest

from lixity import speech_pokka, speech_pokka_worker
from lixity.audio_pcm import SPEECH_PCM_FORMAT, read_pcm_wav


def test_pokka_status_does_not_accept_a_mini_only_snapshot(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(speech_pokka, "_supported", lambda: True)
    monkeypatch.setenv("LIXITY_POKKA_PYTHON", sys.executable)
    monkeypatch.delenv("LIXITY_POKKA_MODEL_DIR", raising=False)
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path))
    snapshot = tmp_path / "models--bgub--pokka" / "snapshots" / speech_pokka.POKKA_MODEL_REVISION
    for dirname in ("pokka-mini-q8", "pokka-q8"):
        bundle = snapshot / dirname
        bundle.mkdir(parents=True)
        (bundle / "model.safetensors").write_bytes(b"weights")
        for name in ("config.json", "frontend-pin.json", "tokenizer-v5.json"):
            (bundle / name).write_bytes(b"{}")
        for folder in ("assets", "voices"):
            (bundle / folder).mkdir()
        if dirname == "pokka-mini-q8":
            assert speech_pokka.pokka_status()["model_cached"] is False
    monkeypatch.setattr(speech_pokka, "MODEL_BYTES", len(b"weights"))
    assert speech_pokka.pokka_status()["state"] == "ready"


def test_pokka_bundle_rejects_a_preset_changed_without_changing_file_sizes(monkeypatch, tmp_path: Path) -> None:
    names = ["config.json", "frontend-pin.json", "model.safetensors", "tokenizer-v5.json"]
    names += [f"assets/{i}.txt" for i in range(49)]
    names += ["voices/speaker.safetensors"]
    for name in names:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"checkpoint")
    asset_hash = hashlib.sha256(b"checkpoint").hexdigest()
    checksum_inventory = "".join(f"{asset_hash}  {name}\n" for name in sorted(names)).encode("ascii")
    monkeypatch.setattr(speech_pokka_worker, "_BUNDLE_BYTES", len(names) * len(b"checkpoint"))
    monkeypatch.setattr(speech_pokka_worker, "_BUNDLE_DIGEST", hashlib.sha256(checksum_inventory).hexdigest())
    speech_pokka_worker.verify_bundle(tmp_path)
    (tmp_path / "voices/speaker.safetensors").write_bytes(b"voice-bits")
    with pytest.raises(ValueError, match="pinned release"):
        speech_pokka_worker.verify_bundle(tmp_path)


def test_pokka_protocol_rejects_invalid_frames() -> None:
    writer, reader = socket.socketpair()
    with writer, reader:
        writer.sendall(struct.pack("!I", speech_pokka_worker.MAX_REQUEST_BYTES + 1))
        with pytest.raises(ValueError, match="message length"):
            speech_pokka_worker.receive(reader, speech_pokka_worker.MAX_REQUEST_BYTES)
        writer.sendall(struct.pack("!I", 3) + b"x")
        writer.shutdown(socket.SHUT_WR)
        with pytest.raises(EOFError, match="disconnected"):
            speech_pokka_worker.receive(reader, speech_pokka_worker.MAX_REQUEST_BYTES)


@pytest.mark.skipif(sys.platform == "win32", reason="Pokka subprocess transport uses POSIX socket descriptors")
def test_pokka_worker_reuses_a_local_process_and_disposes_it_on_failure(monkeypatch, tmp_path: Path) -> None:
    worker = tmp_path / "worker.py"
    worker.write_text(
        'import io, os, socket, struct, sys, wave\n'
        'assert os.environ["HF_HUB_OFFLINE"] == "1"\n'
        'assert "HF_TOKEN" not in os.environ\n'
        'with socket.socket(fileno=int(sys.argv[1])) as conn:\n'
        '    protocol = conn.makefile("rb")\n'
        '    conn.sendall(struct.pack("!I", 17) + b"pokka-metal-ready")\n'
        '    while size := protocol.read(4):\n'
        '        raw = protocol.read(struct.unpack("!I", size)[0])\n'
        '        output = io.BytesIO()\n'
        '        with wave.open(output, "wb") as wav:\n'
        '            wav.setparams((1, 2, 24000, 0, "NONE", ""))\n'
        '            wav.writeframes(b"\\x01\\x00" * 6)\n'
        '        data = b"failed" if raw == b"fail" else output.getvalue()\n'
        '        conn.sendall(struct.pack("!I", len(data)) + data)\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(speech_pokka, "_WORKER_SCRIPT", worker)
    monkeypatch.setenv("HF_TOKEN", "test-token")
    session = speech_pokka._PokkaSession()
    try:
        runtime = Path(sys.executable)
        first = session.synthesize(runtime, tmp_path, b"one", None)
        process = session._process
        assert process is not None
        assert read_pcm_wav(first) == (SPEECH_PCM_FORMAT, b"\x01\x00" * 6)
        assert session.synthesize(runtime, tmp_path, b"two", None) == first
        assert session._process is process
        with pytest.raises(RuntimeError, match="incomplete or invalid"):
            session.synthesize(runtime, tmp_path, b"fail", None)
        assert process.poll() is not None
        assert session.synthesize(runtime, tmp_path, b"restart", None) == first
        assert session._process is not process
    finally:
        session.close()
