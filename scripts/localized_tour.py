"""Record localized public demos and compose their website films with FilmCraft."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

if __package__:
    from .build_evidence import utc_now, write_build_receipt
    from .make_videos import (
        BASE_DIR,
        OUT_DIR,
        RAW_DIR,
        TOUR_VIDEO_FILTER,
        _chapter_keyframe_args,
        _encode_webp,
        _verify_export,
        run,
    )
    from .product_tour_edit import (
        CSS_VIEWPORT,
        GOLD,
        ICON,
        INK,
        Edit,
        Take,
        png_size,
        stage_project_review,
    )
    from .public_demos import DEMOS, LOCALIZED_TOUR_TIMING_PATH
else:
    from build_evidence import utc_now, write_build_receipt
    from make_videos import (
        BASE_DIR,
        OUT_DIR,
        RAW_DIR,
        TOUR_VIDEO_FILTER,
        _chapter_keyframe_args,
        _encode_webp,
        _verify_export,
        run,
    )
    from product_tour_edit import (
        CSS_VIEWPORT,
        GOLD,
        ICON,
        INK,
        Edit,
        Take,
        png_size,
        stage_project_review,
    )
    from public_demos import DEMOS, LOCALIZED_TOUR_TIMING_PATH

TIMING = BASE_DIR / "docs" / LOCALIZED_TOUR_TIMING_PATH
RECORDER = BASE_DIR / "scripts" / "localized_tour_capture.cjs"


def _build(language: str, *, node: str, ffmpeg: str, cwebp: str | None) -> None:
    plan = json.loads(TIMING.read_text(encoding="utf-8"))
    fps = plan["fps"]
    width, height = CSS_VIEWPORT
    demo = DEMOS[language]
    report = demo.report_path
    stem = demo.tour_asset_stem
    movie = RAW_DIR / f"{stem}.webm"
    review = BASE_DIR / ".artifacts" / "filmcraft" / "localized-product-tour" / language
    review.mkdir(parents=True, exist_ok=True)
    record = subprocess.run(  # noqa: S603 - fixed workspace recorder, language validated by DEMOS
        [node, str(RECORDER), language, report, str(movie)],
        cwd=BASE_DIR, text=True, capture_output=True, check=False,
    )
    if record.returncode:
        raise SystemExit(f"Localized demo capture failed for {language}:\n{record.stderr}")
    take = json.loads(record.stdout)
    write_build_receipt(movie.with_suffix(".json"), take)
    print(f"Recorded {language}: {take['title']} · {take['dossier']}", flush=True)
    locale = json.loads((BASE_DIR / "docs" / "locales" / f"{language}.json").read_text(encoding="utf-8"))
    brand = BASE_DIR / ICON
    first_hold = plan["scenes"][0]["end"]
    live_end = plan["scenes"][-1]["start"]
    duration = plan["duration"]
    with tempfile.TemporaryDirectory(prefix="frames-", dir=review) as directory:
        with stage_project_review(review, width, height) as project:
            work = Path(directory)
            edit = Edit(project, width, height, fps)
            logo, source = edit.import_sources([brand, movie], [png_size(brand), (width, height)])
            edit.heading(0, first_hold, "LIXITY", take["title"], serif=True)
            edit.picture(source, Take(0, first_hold * fps, take["frame"]), (60, 260, 1320, 546))
            edit.background(first_hold, live_end, INK)
            edit.picture(source, Take(first_hold * fps, live_end * fps, take["frame"] + first_hold * fps),
                         (32, 32, 1376, 836))
            end_title = edit.heading(live_end, duration, "LIXITY", locale["example_cta"], serif=True, poster=True)
            edit.text(live_end, duration, "lixity.de", edit.left, 400, 47, GOLD, clip=end_title)
            for start, end in [(0, first_hold), (live_end, duration)]:
                edit.picture(logo, Take(start * fps, end * fps), (edit.left, 65, 34, 34), track="V8")
            edit.cut_frames.update(cue["start"] * fps for cue in plan["scenes"])
            edit.add_chapters(plan)
            edit.verify_fonts()
            edit.verify_type_bounds()
            edit.name_tracks()
            edit.export_markers(project.with_name("markers.csv"), plan)
            sequence = edit.render(work, duration=duration)
            mp4 = work / f"{stem}.mp4"
            run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(sequence),
                 "-vf", TOUR_VIDEO_FILTER, "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-threads", "3",
                 "-movflags", "+faststart", *_chapter_keyframe_args(plan), "-frames:v", str(duration * fps), str(mp4)])
            _verify_export(mp4, width=width, height=height, fps=fps, frames=duration * fps)
            poster = work / f"{stem}.webp"
            _encode_webp(ffmpeg, cwebp, sequence.with_name(sequence.name % (2 * fps)), poster)
            if poster.stat().st_size > 250_000:
                raise SystemExit(f"Localized film poster exceeds 250 KB: {poster}")
            receipt = {
                "observed_at": utc_now(), "capture": take, "duration": duration, "fps": fps,
                "files": {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in (mp4, poster)},
                "timeline_sha256": hashlib.sha256(TIMING.read_bytes()).hexdigest(),
            }
            write_build_receipt(project.with_name("receipt.json"), receipt)
        shutil.move(mp4, OUT_DIR / mp4.name)
        shutil.move(poster, OUT_DIR / poster.name)
        print(f"Published {language}: {mp4.name} · {poster.name}", flush=True)


def build_localized_tours(languages: tuple[str, ...]) -> None:
    node, ffmpeg, cwebp = (shutil.which(tool) for tool in ("node", "ffmpeg", "cwebp"))
    if not (node and ffmpeg and shutil.which("filmcraft-cli") and shutil.which("ffprobe")):
        raise SystemExit("Localized tours require Node.js with browser tools, FilmCraft CLI, FFmpeg and ffprobe")
    if not cwebp:
        encoders = subprocess.check_output([ffmpeg, "-hide_banner", "-encoders"], text=True)  # noqa: S603
        if "libwebp" not in encoders:
            raise SystemExit("Localized tour posters require cwebp or FFmpeg with libwebp")
    build = partial(_build, node=node, ffmpeg=ffmpeg, cwebp=cwebp)
    with ThreadPoolExecutor(max_workers=min(len(languages), 3)) as workers:
        for _ in workers.map(build, languages):
            pass
