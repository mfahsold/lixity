"""Compose localized portrait stories from reviewed homepage tour footage."""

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
        LOCALIZED_TOUR_LANGUAGES,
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
        LOCALIZED_TOUR_LANGUAGES,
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
STORY = BASE_DIR / "docs" / "videos" / "localized-social-story.json"
PORTRAIT_SIZE = (1080, 1920)


@dataclass(frozen=True)
class Beat:
    id: str
    seconds: int
    source_offset: int
    title_key: str
    caption_key: str
    layout: str
    tone: str
    crop: Rect
    crop_by_locale: dict[str, Rect]
    box: Rect

    def crop_for(self, language: str) -> Rect:
        return self.crop_by_locale.get(language, self.crop)


def _rectangle(value: object, label: str) -> Rect:
    if not isinstance(value, list) or len(value) != 4 or any(type(number) not in (int, float) for number in value):
        raise SystemExit(f"Localized social {label} needs four numeric coordinates")
    x, y, width, height = value
    if x < 0 or y < 0 or width <= 0 or height <= 0:
        raise SystemExit(f"Localized social {label} needs positive sizes and non-negative origins")
    return (x, y, width, height)


def _crop_inside_source(crop: Rect, label: str) -> None:
    x, y, width, height = crop
    if x + width > CSS_VIEWPORT[0] or y + height > CSS_VIEWPORT[1]:
        raise SystemExit(f"Localized social {label} leaves the 1440x900 tour master")


def _box_inside_safe_frame(box: Rect, beat_id: str) -> None:
    x, y, width, height = box
    low, high = PORTRAIT_SAFE_Y
    if not (28 <= x < x + width <= PORTRAIT_SIZE[0] - 28 and low <= y < y + height <= high):
        raise SystemExit(f"Localized social picture box for {beat_id} leaves the portrait safe frame")


def _crop_overrides(value: object, beat_id: str) -> dict[str, Rect]:
    if not isinstance(value, dict):
        raise SystemExit(f"Localized social beat {beat_id} needs a crop_by_locale object")
    crops = {}
    for language, rectangle in value.items():
        if language not in LOCALIZED_TOUR_LANGUAGES:
            raise SystemExit(f"Unknown localized social locale in crop_by_locale: {language}")
        crop = _rectangle(rectangle, f"crop for {beat_id}/{language}")
        _crop_inside_source(crop, f"crop for {beat_id}/{language}")
        crops[language] = crop
    return crops


def _story() -> tuple[Beat, ...]:
    data = json.loads(STORY.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != "lixity-localized-social-story/1":
        raise SystemExit("Unsupported localized social story schema")
    items = data.get("beats")
    if not isinstance(items, list) or not items:
        raise SystemExit("The localized social story needs a list of beats")
    beats = []
    for item in items:
        if not isinstance(item, dict):
            raise SystemExit("Each localized social beat needs an object")
        beat_id = item.get("id")
        if not isinstance(beat_id, str) or not beat_id:
            raise SystemExit("Each localized social beat needs a non-empty id")
        seconds, offset = item.get("seconds"), item.get("source_offset")
        if type(seconds) is not int or seconds <= 0 or type(offset) is not int or offset < 0:
            raise SystemExit("Localized social beats need positive durations and non-negative source offsets")
        title_key, caption_key = item.get("title_key"), item.get("caption_key")
        if not all(isinstance(key, str) and key for key in (title_key, caption_key)):
            raise SystemExit(f"Localized social beat {beat_id} needs title and caption locale keys")
        if item.get("layout") not in {"statement", "evidence-first"} or item.get("tone") not in {"paper", "ink"}:
            raise SystemExit("Unknown localized social layout or tone")
        crop = _rectangle(item.get("crop"), f"crop for {beat_id}")
        _crop_inside_source(crop, f"crop for {beat_id}")
        overrides = _crop_overrides(item["crop_by_locale"], beat_id) if "crop_by_locale" in item else {}
        box = _rectangle(item.get("box"), f"box for {beat_id}")
        _box_inside_safe_frame(box, beat_id)
        beats.append(Beat(
            id=beat_id, seconds=seconds, source_offset=offset,
            title_key=title_key, caption_key=caption_key,
            layout=item["layout"], tone=item["tone"],
            crop=crop, crop_by_locale=overrides, box=box,
        ))
    if len({beat.id for beat in beats}) != len(beats):
        raise SystemExit("The localized social story needs distinct beats")
    if sum(beat.seconds for beat in beats) >= LOCALIZED_SOCIAL_DURATION:
        raise SystemExit("The localized social story leaves no room for its invitation")
    return tuple(beats)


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


def _chrome(edit: Edit, start: int, end: int, report_path: str, index: int | None, tone: str) -> None:
    dark = tone == "ink"
    foreground = PAPER if dark else INK
    edit.background(start, end, INK if dark else PAPER)
    edit.rectangle(start, end, (0, 1400, PORTRAIT_SIZE[0], 520), PAPER if dark else INK, track=1)
    edit.text(start, end, "Lixity", 187, 110, 42, foreground, band=(60, 220), track=4)
    destination = f"lixity.de/{report_path}"
    label = f"{index:02d} · {destination}" if index is not None else destination
    edit.text(start, end, label, 112, 1560, 36, INK if dark else PAPER,
              band=(1450, 1700), track=6)


def _beat_copy(edit: Edit, beat: Beat, start: int, end: int, locale: dict) -> None:
    foreground = PAPER if beat.tone == "ink" else INK
    accent = GOLD if beat.tone == "ink" else VIOLET
    if beat.layout == "evidence-first":
        _copy(edit, start, end, locale[beat.title_key], y=968, size=58, columns=30,
              color=foreground, serif=True)
        _copy(edit, start, end, locale[beat.caption_key], y=1136, size=37, columns=47,
              color=accent, track=5)
    else:
        _copy(edit, start, end, locale[beat.title_key], y=440, size=66, columns=27,
              color=foreground, serif=True)
        _copy(edit, start, end, locale[beat.caption_key], y=1090, size=40, columns=44,
              color=accent, track=5)


def _build(language: str, *, ffmpeg: str) -> None:
    plan = json.loads(TIMING.read_text(encoding="utf-8"))
    beats = _story()
    fps = plan["fps"]
    master_cues = {cue["id"]: cue for cue in plan["scenes"]}
    demo = DEMOS[language]
    source = OUT_DIR / f"{demo.tour_asset_stem}.mp4"
    _verify_export(source, width=CSS_VIEWPORT[0], height=CSS_VIEWPORT[1], fps=fps, frames=plan["duration"] * fps)
    locale = json.loads((BASE_DIR / "docs" / "locales" / f"{language}.json").read_text(encoding="utf-8"))
    required_copy = {
        key for beat in beats for key in (beat.title_key, beat.caption_key)
    } | {"example_cta", "scene_note"}
    missing_copy = sorted(
        key for key in required_copy
        if not isinstance(locale.get(key), str) or not locale[key]
    )
    if missing_copy:
        raise SystemExit(f"Localized social copy is missing from {language}.json: {', '.join(missing_copy)}")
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
            edit.picture(logo, Take(0, duration * fps), (112, 96, 56, 56), track="V8")
            timeline = []
            cursor = 0
            for index, beat in enumerate(beats, 1):
                cue = master_cues.get(beat.id)
                if cue is None:
                    raise SystemExit(f"Localized social beat has no tour cue: {beat.id}")
                take_start = cue["start"] + beat.source_offset
                if take_start >= cue["end"]:
                    raise SystemExit(f"Localized social beat misses the source cue: {beat.id}")
                # Use only the settled result. Hold the final frame if the next
                # browser action would change the crop before the title clears.
                hold = max(0, take_start + beat.seconds - cue["end"])
                end = cursor + beat.seconds
                timeline.append({"id": beat.id, "start": cursor, "end": end})
                _chrome(edit, cursor, end, demo.report_path, index, beat.tone)
                edit.picture(footage, Take(cursor * fps, end * fps, take_start * fps, hold * fps),
                             beat.box, crop=beat.crop_for(language), track="V3", reveal=True, zoom_cap=3.0)
                _beat_copy(edit, beat, cursor, end, locale)
                cursor = end
            timeline.append({"id": "localized_demo", "start": cursor, "end": duration})
            _chrome(edit, cursor, duration, demo.report_path, None, "ink")
            _copy(edit, cursor, duration, locale["example_cta"], y=510, size=76, columns=24,
                  color=PAPER, serif=True)
            _copy(edit, cursor, duration, locale["scene_note"], y=760, size=40, columns=44,
                  color=GOLD, track=5)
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
                "story": {"name": STORY.name, "sha256": hashlib.sha256(STORY.read_bytes()).hexdigest()},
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
