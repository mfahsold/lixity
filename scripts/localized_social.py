"""Reframe three localized homepage tour beats for silent portrait playback."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from textwrap import wrap

if __package__:
    from .build_evidence import utc_now, write_build_receipt
    from .make_videos import (
        BASE_DIR,
        OUT_DIR,
        TOUR_VIDEO_FILTER,
        _chapter_keyframe_args,
        _verify_export,
        run,
    )
    from .product_tour_edit import (
        CSS_VIEWPORT,
        GOLD,
        ICON,
        INK,
        PAPER,
        PORTRAIT_SAFE_Y,
        VIOLET,
        Edit,
        Rect,
        Take,
        png_size,
        stage_project_review,
    )
    from .public_demos import DEMOS, LOCALIZED_SOCIAL_DURATION, LOCALIZED_TOUR_TIMING_PATH
else:
    from build_evidence import utc_now, write_build_receipt
    from make_videos import (
        BASE_DIR,
        OUT_DIR,
        TOUR_VIDEO_FILTER,
        _chapter_keyframe_args,
        _verify_export,
        run,
    )
    from product_tour_edit import (
        CSS_VIEWPORT,
        GOLD,
        ICON,
        INK,
        PAPER,
        PORTRAIT_SAFE_Y,
        VIOLET,
        Edit,
        Rect,
        Take,
        png_size,
        stage_project_review,
    )
    from public_demos import DEMOS, LOCALIZED_SOCIAL_DURATION, LOCALIZED_TOUR_TIMING_PATH

TIMING = BASE_DIR / "docs" / LOCALIZED_TOUR_TIMING_PATH
PORTRAIT_SIZE = (1080, 1920)


@dataclass(frozen=True)
class Beat:
    id: str
    seconds: int
    source_offset: int
    heading: str
    crop: Rect


# The 1440 by 900 master has the same review surfaces in all six languages.
# Frame the metric explanation, the first chapter columns and the retained sources.
BEATS = (
    Beat("localized_passage", 8, 2, "scene_title", (685, 258, 400, 196)),
    Beat("localized_context", 6, 3, "scene_cta", (316, 368, 390, 242)),
    Beat("localized_research", 8, 7, "research_title", (322, 237, 776, 368)),
)

# The German homepage's manuscript link opens its receipt example.
SOCIAL_HEADINGS = {
    ("de", "localized_passage"): "Satzlänge im Text prüfen",
    ("de", "localized_context"): "Kapitel vergleichen",
}


def _copy(
    edit: Edit, start: int, end: int, label: str, *, y: int, size: int, columns: int, color: str,
    track: int = 3, serif: bool = False,
) -> None:
    lines = wrap(label, width=columns, break_long_words=False, break_on_hyphens=False)
    if len(lines) > 3:
        raise SystemExit(f"Social copy needs more than three lines: {label}")
    clip = None
    for row, line in enumerate(lines):
        clip = edit.text(start, end, line, 112, y + row * (size + 5), size, color,
                         band=PORTRAIT_SAFE_Y, track=track, clip=clip, serif=serif)


def _build(language: str, *, ffmpeg: str) -> None:
    plan = json.loads(TIMING.read_text(encoding="utf-8"))
    fps = plan["fps"]
    master_cues = {cue["id"]: cue for cue in plan["scenes"]}
    demo = DEMOS[language]
    source = OUT_DIR / f"{demo.tour_asset_stem}.mp4"
    _verify_export(source, width=CSS_VIEWPORT[0], height=CSS_VIEWPORT[1], fps=fps, frames=plan["duration"] * fps)
    locale = json.loads((BASE_DIR / "docs" / "locales" / f"{language}.json").read_text(encoding="utf-8"))
    review = BASE_DIR / ".artifacts" / "filmcraft" / "localized-social" / language
    brand = BASE_DIR / ICON
    width, height = PORTRAIT_SIZE
    duration = LOCALIZED_SOCIAL_DURATION
    review.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="frames-", dir=review.parent) as directory:
        with stage_project_review(review, width, height) as project:
            work = Path(directory)
            edit = Edit(project, width, height, fps)
            logo, footage = edit.import_sources([brand, source], [png_size(brand), CSS_VIEWPORT])
            invitation_start = sum(beat.seconds for beat in BEATS)
            edit.background(0, invitation_start, INK)
            edit.background(invitation_start, duration, PAPER)
            for start, end, color in [(0, invitation_start, PAPER), (invitation_start, duration, INK)]:
                edit.text(start, end, "Lixity", 187, 241, 53, color, band=(140, 280), track=4)
            edit.picture(logo, Take(0, duration * fps), (112, 193, 56, 56), track="V8")
            timeline = []
            cursor = 0
            for beat in BEATS:
                cue = master_cues[beat.id]
                take_start = cue["start"] + beat.source_offset
                if take_start >= cue["end"]:
                    raise SystemExit(f"Localized social beat misses the source cue: {beat.id}")
                # Use only the settled result. Hold the final frame if the next
                # browser action would change the crop before the title clears.
                hold = max(0, take_start + beat.seconds - cue["end"])
                end = cursor + beat.seconds
                timeline.append({"id": beat.id, "start": cursor, "end": end})
                edit.picture(footage, Take(cursor * fps, end * fps, take_start * fps, hold * fps),
                             (112, 573, 830, 438), crop=beat.crop)
                heading = SOCIAL_HEADINGS.get((language, beat.id), locale[beat.heading])
                _copy(edit, cursor, end, heading, y=438, size=61, columns=27, color=PAPER, serif=True)
                _copy(edit, cursor, end, locale[f"tour_{beat.id}"], y=1066, size=43, columns=41, color=GOLD, track=5)
                cursor = end
            timeline.append({"id": "localized_demo", "start": cursor, "end": duration})
            _copy(edit, cursor, duration, locale["example_cta"], y=642, size=77, columns=23, color=INK, serif=True)
            _copy(edit, cursor, duration, f"lixity.de/{demo.report_path}", y=843, size=44, columns=41, color=VIOLET, track=5)
            social_plan = {"duration": duration, "fps": fps, "scenes": timeline}
            edit.add_chapters(social_plan)
            edit.verify_fonts()
            edit.verify_type_bounds()
            edit.name_tracks()
            edit.export_markers(project.parent / "markers.csv", social_plan)
            sequence = edit.render(work, duration=duration)
            mp4 = work / demo.portrait_social_filename
            run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(sequence),
                 "-vf", TOUR_VIDEO_FILTER, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-threads", "3",
                 "-movflags", "+faststart", *_chapter_keyframe_args(social_plan), "-frames:v", str(duration * fps), str(mp4)])
            _verify_export(mp4, width=width, height=height, fps=fps, frames=duration * fps)
            receipt = {
                "observed_at": utc_now(), "language": language, "timeline": social_plan,
                "source": {"name": source.name, "sha256": hashlib.sha256(source.read_bytes()).hexdigest()},
                "files": {mp4.name: hashlib.sha256(mp4.read_bytes()).hexdigest()},
            }
            write_build_receipt(project.with_name("receipt.json"), receipt)
        shutil.move(mp4, OUT_DIR / mp4.name)


def build_localized_social(languages: tuple[str, ...]) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not (ffmpeg and shutil.which("filmcraft-cli") and shutil.which("ffprobe")):
        raise SystemExit("Localized portrait shorts require FilmCraft CLI, FFmpeg and ffprobe")
    build = partial(_build, ffmpeg=ffmpeg)
    with ThreadPoolExecutor(max_workers=min(len(languages), 3)) as workers:
        for _ in workers.map(build, languages):
            pass
