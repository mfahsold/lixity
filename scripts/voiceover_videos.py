#!/usr/bin/env python3
"""Generate Pokka voiceovers for the published walkthrough videos.

Reads the existing VTT subtitles of a video, synthesises one Pokka segment per
cue, assembles a single WAV master aligned to the video timeline, optionally
mixes a dynamic background track (ambient tone + ducking), muxes it into the
video with ffmpeg, and derives shorter social-media cuts.

Usage:
    python scripts/voiceover_videos.py --video literary-review-en --language en
    python scripts/voiceover_videos.py --video literary-review-de --language de
    python scripts/voiceover_videos.py --video analysis-review --language en --dynamic
    python scripts/voiceover_videos.py --all
"""

from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
VIDEOS_DIR = BASE_DIR / "docs" / "videos"
OUT_DIR = VIDEOS_DIR / "voiced"

VOICE_MAP = {
    "en": "en-gb-m2",   # Stuart Bell (UK)
    "de": "de",          # Thorsten
}

SAMPLE_RATE = 24000
CHANNELS = 1
SAMPLE_WIDTH = 2


def parse_vtt(path: Path) -> list[tuple[float, float, str]]:
    cues: list[tuple[float, float, str]] = []
    if not path.exists():
        return cues
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})\n(.*?)(?=\n\n|\Z)",
        re.DOTALL,
    )
    for m in pattern.finditer(text):
        start = _to_sec(m.group(1))
        end = _to_sec(m.group(2))
        cue_text = " ".join(line.strip() for line in m.group(3).strip().splitlines() if line.strip())
        if cue_text:
            cues.append((start, end, cue_text))
    return cues


def _to_sec(ts: str) -> float:
    h, m, s = ts.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def synthesize_segment(text: str, language: str) -> bytes:
    sys.path.insert(0, str(BASE_DIR / "src"))
    from lixity.speech_pokka import synthesize_pokka

    voice = VOICE_MAP[language]
    return synthesize_pokka(text, language=language, voice=voice)


def build_wav_master(cues: list[tuple[float, float, str]], language: str) -> bytes:
    if not cues:
        raise ValueError("No cues to synthesise")

    total_duration = cues[-1][1]
    total_frames = int(total_duration * SAMPLE_RATE) + SAMPLE_RATE

    buf = bytearray(total_frames * CHANNELS * SAMPLE_WIDTH)

    cursor = 0
    for start, end, text in cues:
        wav_bytes = synthesize_segment(text, language)
        with wave.open(io.BytesIO(wav_bytes), "rb") as w:
            frames = w.readframes(w.getnframes())
            seg_samples = len(frames) // SAMPLE_WIDTH

        start_sample = int(start * SAMPLE_RATE)
        write_pos = max(start_sample, cursor)
        needed = write_pos + seg_samples
        if needed > total_frames:
            extra = needed - total_frames
            buf.extend(b"\x00" * (extra * CHANNELS * SAMPLE_WIDTH))
            total_frames = needed

        offset = write_pos * CHANNELS * SAMPLE_WIDTH
        buf[offset:offset + len(frames)] = frames
        cursor = write_pos + seg_samples

    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(SAMPLE_WIDTH)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(buf)
    return out.getvalue()


def mix_dynamic_audio(narration_wav: Path, out_wav: Path, duration: float) -> None:
    """Mix narration with a generated ambient background track using sidechain ducking."""
    # Generate a low-frequency ambient drone (60 Hz sine) at low volume.
    bg_path = out_wav.with_suffix(".bg.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"sine=frequency=60:duration={duration}",
            "-af", f"volume=0.08,afade=t=in:st=0:d=2,afade=t=out:st={max(0,duration-2)}:d=2",
            str(bg_path),
        ],
        check=True, capture_output=True,
    )
    # Mix with sidechain compression (ducking): background ducks when narration is present.
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(narration_wav),
            "-i", str(bg_path),
            "-filter_complex",
            "[1:a]asplit=2[sc][bg];"
            "[0:a][sc]sidechaincompress=threshold=0.02:ratio=6:attack=5:release=200[ducked];"
            "[ducked][bg]amix=inputs=2:duration=first:weights=1 0.6[out]",
            "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", str(CHANNELS),
            str(out_wav),
        ],
        check=True, capture_output=True,
    )
    bg_path.unlink(missing_ok=True)


def mux_audio(video_path: Path, wav_path: Path, out_path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-i", str(wav_path),
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            str(out_path),
        ],
        check=True, capture_output=True,
    )


def derive_cut(video_path: Path, out_path: Path, duration: float) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-t", str(duration),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            "-c:a", "aac",
            "-b:a", "128k",
            str(out_path),
        ],
        check=True, capture_output=True,
    )


def process_video(stem: str, language: str, dynamic: bool = False) -> None:
    video_path = VIDEOS_DIR / f"{stem}.mp4"
    vtt_path = VIDEOS_DIR / f"{stem}.vtt"
    if not video_path.exists():
        print(f"  SKIP: {video_path} not found")
        return
    if not vtt_path.exists():
        print(f"  SKIP: {vtt_path} not found")
        return

    print(f"\n=== {stem} ({language}){' [dynamic]' if dynamic else ''} ===")
    cues = parse_vtt(vtt_path)
    print(f"  Parsed {len(cues)} cues from VTT")

    wav_bytes = build_wav_master(cues, language)
    out_dir = OUT_DIR / stem
    out_dir.mkdir(parents=True, exist_ok=True)
    wav_path = out_dir / f"{stem}-voiceover.wav"
    wav_path.write_bytes(wav_bytes)
    print(f"  Wrote WAV master: {wav_path} ({len(wav_bytes)} bytes)")

    if dynamic:
        dyn_wav = out_dir / f"{stem}-voiceover-dynamic.wav"
        mix_dynamic_audio(wav_path, dyn_wav, cues[-1][1])
        wav_path = dyn_wav
        print(f"  Mixed dynamic audio: {dyn_wav}")

    voiced_path = out_dir / f"{stem}-voiced.mp4"
    mux_audio(video_path, wav_path, voiced_path)
    print(f"  Muxed voiced video: {voiced_path}")

    for dur, label in [(15, "15s"), (30, "30s"), (60, "60s")]:
        cut_path = out_dir / f"{stem}-social-{label}.mp4"
        derive_cut(voiced_path, cut_path, dur)
        print(f"  Derived {label} cut: {cut_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Pokka voiceovers for walkthrough videos")
    parser.add_argument("--video", help="Video stem (e.g. literary-review-en)")
    parser.add_argument("--language", help="Language code (en, de)")
    parser.add_argument("--all", action="store_true", help="Process all videos with VTT subtitles")
    parser.add_argument("--dynamic", action="store_true", help="Mix dynamic background track with ducking")
    args = parser.parse_args()

    if args.all:
        for vtt in sorted(VIDEOS_DIR.glob("*.vtt")):
            stem = vtt.stem
            if stem.endswith("-de"):
                lang = "de"
            elif stem.endswith("-en"):
                lang = "en"
            else:
                continue
            process_video(stem, lang, dynamic=args.dynamic)
    elif args.video and args.language:
        process_video(args.video, args.language, dynamic=args.dynamic)
    else:
        parser.error("Provide --video and --language, or --all")


if __name__ == "__main__":
    main()
