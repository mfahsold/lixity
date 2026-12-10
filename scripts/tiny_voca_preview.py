#!/usr/bin/env python3
"""Serve the reviewed German tiny-voca-de model in a separate CPU environment."""
from __future__ import annotations

import argparse
import io
import json
import os
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VOICES = ("DE-F", "DE-M")
MAX_REQUEST_BYTES = 16_384
MAX_TEXT_CHARS = 1_000


def serve(port: int, synthesize: Callable[[str, str], bytes]) -> None:
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *args: object) -> None:
            # Preview text and request details do not belong in service logs.
            return

        def do_POST(self) -> None:
            if (self.headers.get("Host") != f"127.0.0.1:{port}" or
                    self.headers.get("Origin") or self.headers.get("Sec-Fetch-Site")):
                self.send_error(403)
                return
            if self.path != "/v1/audio/speech":
                self.send_error(404)
                return
            self.connection.settimeout(4)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_REQUEST_BYTES or self.headers.get_content_type() != "application/json":
                    raise ValueError
                payload = json.loads(self.rfile.read(length))
                if (set(payload) != {"model", "input", "voice", "response_format"}
                        or payload["model"] != "tiny-voca-de" or payload["response_format"] != "wav"
                        or payload["voice"] not in VOICES or not isinstance(payload["input"], str)
                        or not 1 <= len(payload["input"].strip()) <= MAX_TEXT_CHARS):
                    raise ValueError
            except (OSError, ValueError, TypeError, KeyError):
                self.send_error(400)
                return
            if not lock.acquire(blocking=False):
                self.send_error(503)
                return
            try:
                audio = synthesize(payload["input"], payload["voice"])
            except (ValueError, RuntimeError, OSError):
                self.send_error(422)
                return
            finally:
                lock.release()
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(audio)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(audio)

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--port", type=int, default=18790)
    args = parser.parse_args()
    os.environ["TINY_VOCA_FRONTEND"] = "de"
    import soundfile
    import torch
    from tiny_voca.infer import load_model, match_frontend, speak_text

    torch.set_num_threads(2)
    match_frontend(args.checkpoint)
    model = load_model(args.checkpoint)

    def synthesize(text: str, voice: str) -> bytes:
        with torch.inference_mode():
            samples, _spoken = speak_text(model, text, voice)
        output = io.BytesIO()
        soundfile.write(output, samples.numpy(), model.config.sample_rate, format="WAV", subtype="PCM_16")
        return output.getvalue()

    serve(args.port, synthesize)


if __name__ == "__main__":
    main()
