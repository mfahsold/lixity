"""Render chapter take mixes exclusively with the configured SoundCraft engine."""
from __future__ import annotations

import json
import math
import shutil
import tempfile
import wave
from pathlib import Path
from typing import Any

from .audio_editions import open_take
from .io import FileUtils
from .speech_artifacts import MAX_CHAPTER_AUDIO_BYTES
from .speech_trim import _run, _trim_slot, require_soundcraft

RATE = 24000


def _number(value: object, maximum: float, minimum: float = 0) -> float:
    if type(value) not in (int, float) or not isinstance(value, (int, float)) or not minimum <= value <= maximum:
        raise ValueError(f"Choose a number between {minimum:g} and {maximum:g}")
    return float(value)


def render_mix(root: Path, source: str, inputs: list[dict[str, Any]], start: object,
               end: object) -> tuple[bytes, dict[str, Any]]:
    """Bounce a sample-bounded stereo selection with independently adjustable tracks."""
    from .speech_trim import configured_soundcraft

    executable = configured_soundcraft()
    if executable is None:
        raise ValueError("Configure LIXITY_SOUNDCRAFT_CLI to mix chapter takes")
    if len(inputs) not in (1, 2):
        raise ValueError("Select one or two chapter takes")
    if not _trim_slot.acquire(blocking=False):
        raise RuntimeError("SoundCraft is already editing audio")
    try:
        with tempfile.TemporaryDirectory(prefix="lixity-soundcraft-mix-") as directory:
            scratch = Path(directory)
            require_soundcraft(executable, scratch)
            commands: list[tuple[str, dict[str, Any]]] = [("session.new", {"sample_rate": RATE, "bit_depth": 16})]
            length = 0
            tracks = []
            for index, entry in enumerate(inputs):
                gain = _number(entry["gain_db"], 12, -144)
                name = f"take-{index + 1}"
                path = scratch / f"{name}.wav"
                with open_take(root, source, entry["take"]) as stream, path.open("wb") as target:
                    with wave.open(stream, "rb") as wav:
                        length = max(length, round(wav.getnframes() * RATE / wav.getframerate()))
                    stream.seek(0)
                    shutil.copyfileobj(stream, target)
                tracks.append({"take": entry["take"], "gain_db": gain})
                commands.extend([("file.import_audio", {"path": str(path), "at": 0}),
                                 ("mix.volume", {"tracks": [name], "db": gain})])
            begin = round(_number(start, math.ceil(length / RATE)) * RATE)
            stop = length if end is None else round(_number(end, math.ceil(length / RATE)) * RATE)
            if not 0 <= begin < stop <= length or (stop - begin) * 4 + 65536 > MAX_CHAPTER_AUDIO_BYTES:
                raise ValueError("Choose a shorter mix range within the recording")
            output = scratch / "mix.wav"
            commands.append(("file.bounce_mix", {"path": str(output), "bit_depth": 16, "start": begin,
                                                 "end": stop, "normalize": False, "dither": False}))
            args = ["run"]
            for command, params in commands:
                args.extend(("--cmd", command + "=" + json.dumps(params)))
            report = _run(executable, args, scratch, timeout=300, capture=True)
            receipts = [line.partition(b": ")[2] for line in report.splitlines() if line.startswith(b"file.bounce_mix: ")]
            if len(receipts) != 1:
                raise ValueError("SoundCraft did not confirm the mix export")
            bounce = json.loads(receipts[0])
            levels = {key: value for key in ("lufs", "true_peak_db") if
                      type(value := bounce.get(key)) in (int, float) and math.isfinite(value)}
            audio, _ = FileUtils.read_bounded_regular_bytes(output, maximum=MAX_CHAPTER_AUDIO_BYTES, verify_stable=True)
            return audio, {"engine": "soundcraft-cli 0.20.1", "rate": RATE, "start_frame": begin,
                           "end_frame": stop, "tracks": tracks, "levels": levels}
    finally:
        _trim_slot.release()
