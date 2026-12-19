"""Compose the reviewed literary workflow takes into accessible guide films."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

from build_evidence import utc_now, write_build_receipt
from make_videos import (
    BASE_DIR,
    OUT_DIR,
    TOUR_VIDEO_FILTER,
    _chapter_keyframe_args,
    _encode_webp,
    _verify_export,
    run,
)
from product_tour_edit import CSS_VIEWPORT, GOLD, INK, PAPER, Edit, Take, stage_project_review

TIMING = OUT_DIR / "literary-review-timing.json"
REVIEW = BASE_DIR / ".artifacts" / "filmcraft" / "literary-review"
RECORDER = BASE_DIR / "scripts" / "literary_review_capture.cjs"
SCENE_CROPS = {
    "decision": (270, 102, 1150, 550),
    "return": (265, 0, 1160, 715),
    "transfer": (242, 0, 1183, 780),
    "dossier": (242, 0, 1198, 820),
    "evidence": (252, 0, 1188, 792),
}


def _timestamps(seconds: int) -> str:
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.000"


def _write_captions(path: Path, scenes: list[dict], language: str) -> None:
    cues = []
    for scene in scenes:
        time_range = f"{_timestamps(scene['start'])} --> {_timestamps(scene['end'])}"
        caption = textwrap.fill(scene[f"caption_{language}"], width=64)
        cues.append(f"{scene['id']}\n{time_range}\n{caption}")
    path.write_text("WEBVTT\n\n" + "\n\n".join(cues) + "\n", encoding="utf-8")


def _file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _record(language: str, review: Path, node: str) -> None:
    with tempfile.TemporaryDirectory(prefix="recording-", dir=review) as pending:
        take = Path(pending)
        recorded = subprocess.run(  # noqa: S603 - fixed workspace recorder
            [node, str(RECORDER), language, str(TIMING), str(take)],
            text=True, capture_output=True, check=False, cwd=BASE_DIR,
        )
        if recorded.returncode:
            raise SystemExit(f"The literary review recording failed for {language}:\n{recorded.stderr}")
        details = json.loads(recorded.stdout)
        source = take / "take.webm"
        if _file_digest(source) != details["sha256"]:
            raise SystemExit("The recording and decoded anchors belong to different takes")
        source.replace(review / f"{details['sha256']}.webm")
        details["timing_sha256"] = _file_digest(TIMING)
        write_build_receipt(review / "capture.json", details)


def build(language: str, *, capture: bool) -> None:
    node, ffmpeg, cwebp = (shutil.which(tool) for tool in ("node", "ffmpeg", "cwebp"))
    if not ffmpeg or (capture and not node):
        raise SystemExit("The literary review films need FFmpeg and Node.js for recording")
    review = REVIEW / language
    review.mkdir(parents=True, exist_ok=True)
    if capture and node:
        _record(language, review, node)
    plan = json.loads(TIMING.read_text(encoding="utf-8"))
    take = json.loads((review / "capture.json").read_text(encoding="utf-8"))
    movie = review / f"{take['sha256']}.webm"
    width, height = CSS_VIEWPORT
    if (take["language"] != language or take["timing_sha256"] != _file_digest(TIMING)
            or take["viewport"] != {"width": width, "height": height} or _file_digest(movie) != take["sha256"]):
        raise SystemExit("The saved literary review take no longer matches the timing or source")
    fps, duration = plan["fps"], plan["duration"]
    stem = f"literary-review-{language}"
    with tempfile.TemporaryDirectory(prefix="frames-", dir=review) as pending:
        work = Path(pending)
        with stage_project_review(review, width, height) as project:
            edit = Edit(project, width, height, fps)
            source, = edit.import_sources([movie], [(width, height)])
            for scene, frame in zip(plan["scenes"], take["frames"], strict=True):
                start, end = scene["start"], scene["end"]
                edit.background(start, end, INK)
                edit.text(start, end, "LIXITY", 64, 59, 27, GOLD, band=(28, 89), track=4)
                edit.text(start, end, scene[language], 193, 66, 49, PAPER,
                          serif=True, band=(20, 89))
                edit.picture(source, Take(start * fps, end * fps, frame),
                             (46, 96, 1348, 708), crop=SCENE_CROPS[scene["id"]])
            edit.add_chapters(plan)
            edit.verify_fonts()
            edit.verify_type_bounds()
            edit.name_tracks()
            edit.export_markers(project.with_name("markers.csv"), plan)
            sequence = edit.render(work, duration=duration)
            mp4, poster, captions = (work / f"{stem}.{suffix}" for suffix in ("mp4", "webp", "vtt"))
            run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(sequence),
                 "-vf", TOUR_VIDEO_FILTER, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                 "-threads", "3", "-movflags", "+faststart", *_chapter_keyframe_args(plan), str(mp4)])
            _verify_export(mp4, width=width, height=height, fps=fps, frames=duration * fps)
            _encode_webp(ffmpeg, cwebp, sequence.with_name(sequence.name % (2 * fps)), poster)
            if poster.stat().st_size > 250_000:
                raise SystemExit("The literary review poster exceeds its 250 KB budget")
            _write_captions(captions, plan["scenes"], language)
            write_build_receipt(project.with_name("receipt.json"), {
                "observed_at": utc_now(), "capture": take, "duration": duration,
                "files": {output.name: _file_digest(output) for output in (mp4, poster, captions)},
                "filmcraft": subprocess.check_output([edit.cli, "--version"], text=True).strip(),  # noqa: S603
            })
        for output in (mp4, poster, captions):
            output.replace(OUT_DIR / output.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("language", choices=("de", "en"))
    parser.add_argument("--reuse-capture", action="store_true", help="Use the previous fingerprinted take")
    args = parser.parse_args()
    build(args.language, capture=not args.reuse_capture)
