"""Encode recorded guide walkthroughs, the homepage tour and social clips.

Recordings come from ``scripts/make_screenshots.py --video`` (Playwright WebM in
``.artifacts/screenshots/videos/``). The guide outputs use MP4, GIF and PNG.
The homepage and social tours share reviewed shots. The social cut uses
selected ranges from the homepage timeline. See
``docs/videos/README.md`` for encoding prerequisites and review steps.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from fractions import Fraction
from pathlib import Path

if __package__:
    from .build_evidence import utc_now, write_build_receipt
    from .product_tour_edit import (
        AUDIO_MODES,
        DEFAULT_AUDIO_MODE,
        ICON,
        Edit,
        compose,
        inspect_cut_plan,
        png_size,
        prune_stale_tour_artifacts,
        rebuild_project,
    )
    from .public_demos import DEMOS
else:
    from build_evidence import utc_now, write_build_receipt
    from product_tour_edit import (
        AUDIO_MODES,
        DEFAULT_AUDIO_MODE,
        ICON,
        Edit,
        compose,
        inspect_cut_plan,
        png_size,
        prune_stale_tour_artifacts,
        rebuild_project,
    )
    from public_demos import DEMOS

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / ".artifacts" / "screenshots" / "videos"
OUT_DIR = BASE_DIR / "docs" / "videos"
TOUR_TIMING_PATH = OUT_DIR / "product-tour-timing.json"
LANDSCAPE_SOCIAL = "social-hook-16x9.mp4"
PORTRAIT_SOCIAL = DEMOS["en"].portrait_social_filename
PORTRAIT_MASTER = "product-tour-portrait.mp4"
PORTRAIT_POSTER = "product-tour-portrait.png"
SOCIAL_CLIPS = (
    (LANDSCAPE_SOCIAL, 1600, 900, 3_500_000),
    (PORTRAIT_SOCIAL, 1080, 1920, 4_000_000),
)
TOUR_VARIANTS = ("landscape", "portrait", "social-16x9")
CANONICAL_TOUR_MARKERS = {
    "warehouse-4-1440x900-markers.csv",
    "warehouse-4-1080x1920-markers.csv",
    "warehouse-4-1600x900-markers.csv",
}
CANONICAL_TOUR_RECEIPTS = {
    "receipt-product-tour.json",
    "receipt-landscape.json",
    "receipt-portrait.json",
    "receipt-social.json",
    "receipt-social-16x9.json",
}
TOUR_VIDEO_LIMITS = {name: limit for name, _, _, limit in SOCIAL_CLIPS}
DEFAULT_TOUR_VIDEO_LIMIT = 4_000_000
TOUR_VIDEO_FILTER = (
    "scale=in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p,"
    "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=iec61966-2-1,setsar=1"
)
GUIDE_VIDEO_FILTER = (
    "scale='min(iw,1920)':-2:flags=lanczos:in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p,"
    "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=iec61966-2-1,setsar=1"
)

#: name, poster timestamp, max MP4 bytes, max GIF bytes (None skips GIF output)
WALKTHROUGHS: tuple[tuple[str, str, int, int | None], ...] = (
    ("research-timeline", "6.0", 2_000_000, 4_000_000),
    ("warehouse-4-evidence", "4.0", 2_000_000, None),
    ("analysis-review", "7.6", 2_000_000, None),
    ("editorial-loop", "13.4", 2_000_000, None),
)
LOCALIZED_TOUR_LANGUAGES = tuple(language for language in DEMOS if language != "en")
LIVE_EDITING_FILM_STEMS = ("live-editing-en", "live-editing-de")
OVERVIEW_FILM_STEMS = ("overview-repetition-en", "overview-repetition-de")
MANUSCRIPT_FILM_STEMS = tuple(
    f"manuscript-{stage}-{language}"
    for stage in ("start", "revise", "finish")
    for language in ("en", "de")
)
PUBLIC_VIDEO_FILES = {
    "README.md", "product-tour.mp4", "product-tour.webm", "product-tour.webp",
    "editorial-loop-de.vtt", "warehouse-4-evidence-de.vtt",
    PORTRAIT_MASTER, PORTRAIT_POSTER, LANDSCAPE_SOCIAL,
    *(f"literary-review-{language}.{suffix}"
      for language in ("en", "de") for suffix in ("mp4", "webp", "vtt")),
    *(f"{stem}.{suffix}" for stem in MANUSCRIPT_FILM_STEMS + LIVE_EDITING_FILM_STEMS + OVERVIEW_FILM_STEMS
      for suffix in ("mp4", "webp", "vtt")),
    *(f"{name}.{suffix}" for name, _, _, max_gif in WALKTHROUGHS
      for suffix in (("mp4", "gif", "png") if max_gif is not None else ("mp4", "png"))),
    *(f"{DEMOS[language].tour_asset_stem}.{suffix}"
      for language in LOCALIZED_TOUR_LANGUAGES for suffix in ("mp4", "webp")),
    *(demo.portrait_social_filename for demo in DEMOS.values()),
}


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)  # noqa: S603 - fixed ffmpeg invocation


def _encode_webp(ffmpeg: str, cwebp: str | None, source: Path, target: Path) -> None:
    if cwebp:
        run([cwebp, "-quiet", "-q", "85", str(source), "-o", str(target)])
    else:
        run([ffmpeg, "-y", "-loglevel", "error", "-i", str(source),
             "-frames:v", "1", "-c:v", "libwebp", "-quality", "85", str(target)])


def _verify_guide_outputs(mp4: Path, poster: Path, *, fps: int) -> None:
    video, media = _video_info(mp4)
    problems: list[str] = []
    if len(media.get("streams", [])) != 1:
        problems.append(f"streams: got {len(media.get('streams', []))}, expected 1")
    if Fraction(video["avg_frame_rate"]) != fps:
        problems.append(f"fps: got {video['avg_frame_rate']}, expected {fps}/1")
    if video.get("sample_aspect_ratio") not in (None, "1:1"):
        problems.append(f"sar: got {video.get('sample_aspect_ratio')}, expected 1:1")
    color = (
        video.get("color_range"), video.get("color_space"),
        video.get("color_primaries"), video.get("color_transfer"),
    )
    if any(color) and color != ("tv", "bt709", "bt709", "iec61966-2-1"):
        problems.append(f"color metadata: got {color}, expected ('tv', 'bt709', 'bt709', 'iec61966-2-1')")
    if problems:
        raise SystemExit(f"{mp4.name} failed validation: {'; '.join(problems)}")
    if not poster.is_file() or poster.stat().st_size == 0:
        raise SystemExit(f"{poster.name} is missing or empty")
    try:
        png_size(poster)
    except (OSError, ValueError) as error:
        raise SystemExit(f"{poster.name} is not a valid PNG poster: {error}") from error


def convert(name: str, poster_at: str, max_mp4: int, max_gif: int | None) -> None:
    source = RAW_DIR / f"{name}.webm"
    sidecar = source.with_suffix(".json")
    if not source.is_file() or not sidecar.is_file():
        raise SystemExit(
            f"Missing recording or frame anchor for {name}. "
            f"Run 'python scripts/make_screenshots.py --video --only {name}' first."
        )
    recording = json.loads(sidecar.read_text(encoding="utf-8"))
    if (recording.get("schema_version") != "lixity-guide-recording/1" or recording.get("file") != source.name
            or recording.get("sha256") != hashlib.sha256(source.read_bytes()).hexdigest()):
        raise SystemExit(f"The {name} recording does not match its frame anchor. Record it again.")
    video, _ = _video_info(source)
    start = recording.get("startFrame")
    rate = Fraction(video["avg_frame_rate"])
    if rate != 25 or not isinstance(start, int) or not 0 < start < int(video["nb_read_frames"]):
        raise SystemExit(f"The {name} recording has an invalid frame anchor or frame rate.")
    poster_frame = start + math.ceil(Fraction(poster_at) * rate)
    if poster_frame >= int(video["nb_read_frames"]):
        raise SystemExit(f"The {name} recording does not reach its poster timestamp.")

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise SystemExit("ffmpeg is required to publish walkthrough videos.")
    command = [ffmpeg, "-y", "-loglevel", "error", "-i", str(source)]
    trim = f"trim=start_frame={start},setpts=PTS-STARTPTS"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{name}-", dir=OUT_DIR) as pending:
        staging = Path(pending)
        mp4, gif, poster = (staging / f"{name}.{extension}" for extension in ("mp4", "gif", "png"))
        for quality in ("19", "21", "23"):
            run([*command, "-vf", f"{trim},{GUIDE_VIDEO_FILTER}", "-an", "-map_metadata", "-1",
                 "-r", "25", "-fps_mode", "cfr", "-c:v", "libx264", "-preset", "slow", "-crf", quality,
                 "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)])
            if mp4.stat().st_size <= max_mp4:
                break
        if max_gif is not None:
            gif_input = f"{trim},fps=10,scale=800:-1:flags=lanczos,split[s0][s1];"
            for palette, dither in (("", "bayer"), (":max_colors=192", "none:diff_mode=rectangle")):
                run([*command, "-an", "-vf", f"{gif_input}[s0]palettegen=stats_mode=diff{palette}[p];"
                     f"[s1][p]paletteuse=dither={dither}", "-loop", "0", str(gif)])
                if gif.stat().st_size <= max_gif:
                    break
        run([*command, "-vf", f"trim=start_frame={poster_frame}", "-frames:v", "1", "-update", "1", str(poster)])
        _verify_guide_outputs(mp4, poster, fps=25)
        limits = [(mp4, max_mp4)] + ([(gif, max_gif)] if max_gif is not None else [])
        for path, limit in limits:
            size = path.stat().st_size
            if size > limit:
                raise SystemExit(f"{path.name} is {size:,} bytes; the limit is {limit:,}.")
        outputs = (mp4, gif, poster) if max_gif is not None else (mp4, poster)
        for path in outputs:
            target = path.replace(OUT_DIR / path.name)
            print(f"{target.relative_to(BASE_DIR)} {target.stat().st_size:,} bytes")


def _tour_plan() -> dict:
    """Load the timeline also consumed by the recorder and localized homepages."""
    plan = json.loads(TOUR_TIMING_PATH.read_text(encoding="utf-8"))
    if plan.get("schema_version") != "lixity-product-tour-timing/3":
        raise SystemExit("Unknown product-tour timing schema")
    scenes = plan["scenes"]
    fps = plan["fps"]
    if not isinstance(fps, int) or fps <= 0 or not scenes or len({scene["id"] for scene in scenes}) != len(scenes):
        raise SystemExit("The product tour needs distinct caption cues and a positive integer fps")
    captures = plan["captures"]
    if {shot["theme"] for shot in captures} != {"light", "dark"}:
        raise SystemExit("The product tour needs actual light and dark workspace shots")
    previous_end = 0
    for scene in scenes:
        start, end = scene["start"], scene["end"]
        if start != previous_end or end <= start or (end - start) * fps % 1:
            raise SystemExit("Tour scenes must cover a contiguous, whole-frame timeline")
        previous_end = end
    if previous_end != plan["duration"]:
        raise SystemExit("Tour scenes do not cover the declared duration")
    previous_end = 0
    for start, end in plan["social_ranges"]:
        if not previous_end <= start < end <= plan["duration"] or start * fps % 1 or end * fps % 1:
            raise SystemExit("Social cuts require ordered, non-overlapping whole-frame ranges")
        previous_end = end
    if not 0 < social_duration(plan) < plan["duration"]:
        raise SystemExit("The social cut must be shorter than the homepage tour")
    if (len({shot["id"] for shot in captures}) != len(captures) or
            any(not 0 < shot["duration"] <= shot["record_duration"] or
                shot["record_duration"] * fps % 1 or shot["duration"] * fps % 1 for shot in captures) or
            sum(shot["duration"] for shot in captures) != scenes[-1]["start"]):
        raise SystemExit("Tour captures must cover the whole-frame timeline before the end card")
    audio_mode = plan.get("audio_mode", DEFAULT_AUDIO_MODE)
    if audio_mode not in AUDIO_MODES:
        raise SystemExit(f"Unsupported product-tour audio_mode '{audio_mode}'; expected one of {', '.join(AUDIO_MODES)}")
    return plan


def social_duration(plan: dict) -> int:
    return sum(end - start for start, end in plan["social_ranges"])


def social_review_frames(plan: dict, samples: list[int]) -> tuple[set[int], list[int]]:
    """Translate reviewed master samples to the short cut and include its edits."""
    fps = plan["fps"]
    offset = 0
    cuts = set()
    frames = set()
    for start, end in plan["social_ranges"]:
        first, stop = start * fps, end * fps
        cuts.update((offset, offset + stop - first - 1))
        frames.update(offset + frame - first for frame in samples if first <= frame < stop)
        offset += stop - first
    return cuts, sorted(cuts | frames)


def _video_info(path: Path, *, count_frames: bool = True) -> tuple[dict, dict]:
    """Inspect video streams; count decoded frames when capture capacity must be proven."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise SystemExit("ffprobe is required to validate published walkthrough videos.")
    if not path.is_file():
        raise SystemExit(f"Missing video: {path}")
    command = [ffprobe, "-v", "error"]
    if count_frames:
        command.append("-count_frames")
    command.extend(["-show_streams", "-show_format", "-of", "json", str(path)])
    result = subprocess.run(  # noqa: S603 - fixed ffprobe invocation
        command, check=True, capture_output=True, text=True,
    )
    media = json.loads(result.stdout)
    videos = [stream for stream in media["streams"] if stream["codec_type"] == "video"]
    if len(videos) != 1:
        raise SystemExit(f"{path.name} needs exactly one video stream (got {len(videos)})")
    return videos[0], media


def _verify_export(
    path: Path,
    *,
    fps: int,
    frames: int,
    width: int,
    height: int,
    audio_mode: str = DEFAULT_AUDIO_MODE,
) -> None:
    video, media = _video_info(path)
    problems: list[str] = []
    actual_frames = int(video["nb_read_frames"])
    if actual_frames != frames:
        problems.append(f"frames: got {actual_frames}, expected {frames}")
    actual_fps = Fraction(video["avg_frame_rate"])
    if actual_fps != fps:
        problems.append(f"fps: got {video['avg_frame_rate']}, expected {fps}/1")
    if (video["width"], video["height"]) != (width, height):
        problems.append(f"geometry: got {video['width']}x{video['height']}, expected {width}x{height}")
    if video.get("sample_aspect_ratio") != "1:1":
        problems.append(f"unexpected geometry sar: got {video.get('sample_aspect_ratio')}, expected 1:1")
    expected_duration = frames / fps
    actual_duration = float(media["format"]["duration"])
    if abs(actual_duration - expected_duration) > .002:
        problems.append(f"duration: got {actual_duration:.3f}s, expected {expected_duration:.3f}s")
    streams = media["streams"]
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
    if audio_mode == "silent":
        if len(streams) != 1:
            problems.append(f"audio/streams: got {len(streams)} streams ({len(audio_streams)} audio), expected 1 silent video stream")
    else:
        if len(streams) != 2 or len(audio_streams) != 1:
            problems.append(f"audio/streams: got {len(streams)} streams ({len(audio_streams)} audio), expected 1 video + 1 audio stream")
    if audio_mode == "narrated" and len(audio_streams) == 1:
        audio = audio_streams[0]
        expected_audio = "opus" if path.suffix == ".webm" else "aac"
        audio_duration = audio.get("duration")
        if audio.get("codec_name") != expected_audio:
            problems.append(f"narration codec: expected {expected_audio}")
        if expected_audio == "aac" and (audio_duration is None or abs(float(audio_duration) - expected_duration) > 1 / fps):
            problems.append("narration must end within one video frame of the picture")
    expected_codec = "av1" if path.suffix == ".webm" else "h264"
    if video.get("codec_name") != expected_codec:
        problems.append(f"codec: got {video.get('codec_name')}, expected {expected_codec}")
    if problems:
        raise SystemExit(f"{path.name} failed validation: {'; '.join(problems)}")
    actual_color = (
        video.get("color_range"), video.get("color_space"),
        video.get("color_primaries"), video.get("color_transfer"),
    )
    expected_color = ("tv", "bt709", "bt709", "iec61966-2-1")
    if actual_color != expected_color:
        raise SystemExit(
            f"{path.name} needs sRGB transfer and explicit BT.709 color metadata "
            f"(got {actual_color}, expected {expected_color})"
        )
    max_bytes = TOUR_VIDEO_LIMITS.get(path.name, DEFAULT_TOUR_VIDEO_LIMIT)
    if path.stat().st_size > max_bytes:
        raise SystemExit(f"{path.name} is {path.stat().st_size:,} bytes; exceeds its {max_bytes:,} byte budget")
    print(f"{path.name} {path.stat().st_size:,} bytes")


def _read_source(filename: str, digest: str, base: Path) -> Path:
    if Path(filename).name != filename:
        raise SystemExit("Tour segment filenames must stay in the raw recordings directory")
    source = base / filename
    if not source.is_file():
        raise SystemExit(f"Missing video source: {source}")
    if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"{filename}: source hash mismatch; record the complete tour again")
    return source


def _tour_recordings(plan: dict, *, probe_frames: bool = True) -> tuple[dict, list[tuple[dict, Path, Path]]]:
    recording = json.loads((RAW_DIR / "product-tour.json").read_text(encoding="utf-8"))
    if (recording.get("schema_version") != "lixity-product-tour-recording/5" or
            recording.get("fps") != plan["fps"] or recording.get("duration") != plan["duration"]):
        raise SystemExit("Recording metadata does not match the tour; record the complete tour again")
    segments = recording.get("segments", [])
    if [segment["id"] for segment in segments] != [scene["id"] for scene in plan["captures"]]:
        raise SystemExit("The recording needs one ordered segment per planned camera shot")
    recordings = []
    verified_sources: dict[tuple[str, str], Path] = {}
    streams: dict[Path, dict] = {}
    for scene, segment in zip(plan["captures"], segments, strict=True):
        filename = segment["file"]
        source_key = (filename, segment["sha256"])
        if source_key not in verified_sources:
            verified_sources[source_key] = _read_source(filename, segment["sha256"], RAW_DIR)
        source = verified_sources[source_key]
        if source not in streams:
            streams[source] = _video_info(source, count_frames=probe_frames)[0]
        video = streams[source]
        start = segment["startFrame"]
        frames = scene["record_duration"] * plan["fps"]
        problems: list[str] = []
        if not isinstance(start, int) or start < 0:
            problems.append(f"startFrame: got {start!r}, expected non-negative int")
        if segment["frames"] != frames:
            problems.append(f"frames: got {segment['frames']}, expected {frames}")
        if segment.get("theme") != scene["theme"]:
            problems.append(f"theme: got {segment.get('theme')!r}, expected {scene['theme']!r}")
        if (video["width"], video["height"]) not in {(1440, 900), (2880, 1800)}:
            problems.append(f"geometry: got {video['width']}x{video['height']}, expected 1440x900 or 2880x1800")
        if Fraction(video["avg_frame_rate"]) != plan["fps"]:
            problems.append(f"fps: got {video['avg_frame_rate']}, expected {plan['fps']}/1")
        if problems:
            raise SystemExit(f"{filename} ({scene['id']}) invalid recording metadata: {'; '.join(problems)}")
        segment["sourceSize"] = (video["width"], video["height"])
        if probe_frames and int(video["nb_read_frames"]) < start + frames:
            raise SystemExit(f"{filename} needs {start + frames} frames including its anchor; "
                             f"only {video['nb_read_frames']} were recorded")
        if not 0 < segment["actionEnd"] <= scene["duration"] - .5:
            raise SystemExit(f"{filename} ({scene['id']}) leaves too little time to read the outcome "
                             f"(actionEnd={segment['actionEnd']}s, max={scene['duration'] - .5}s)")
        still_key = (segment["still"], segment["stillSha256"])
        if still_key not in verified_sources:
            verified_sources[still_key] = _read_source(segment["still"], segment["stillSha256"], RAW_DIR)
        still = verified_sources[still_key]
        recordings.append((segment, source, still))
    return recording, recordings


def _webm_codec(encoders: str) -> list[str]:
    if "libsvtav1" in encoders:
        return ["-c:v", "libsvtav1", "-preset", "6", "-crf", "34", "-svtav1-params", "tune=0"]
    if "libaom-av1" in encoders:
        return ["-c:v", "libaom-av1", "-cpu-used", "6", "-crf", "34", "-b:v", "0", "-row-mt", "1"]
    raise SystemExit("FFmpeg needs an AV1 encoder (libsvtav1 or libaom-av1) for the homepage WebM.")


def _chapter_keyframe_args(plan: dict) -> list[str]:
    starts = [str(scene["start"]) for scene in plan["scenes"] if scene["start"] > 0]
    args = ["-g", str(plan["fps"] * 2)]
    if starts:
        args.extend(["-force_key_frames", ",".join(starts)])
    return args


def _tour_tool_versions(tools: dict[str, tuple[str, str]]) -> dict[str, str]:
    versions = {}
    for name, (executable, flag) in tools.items():
        output = subprocess.check_output([executable, flag], text=True)  # noqa: S603 - version query for selected tools
        versions[name] = output.splitlines()[0]
    return versions


def _print_cut_plan(plan: dict, recordings: list, layouts: list[tuple[int, int, tuple]]) -> None:
    fps = plan["fps"]
    for width, height, _ in layouts:
        rows = inspect_cut_plan(plan, recordings, width=width, height=height, fps=fps)
        print(f"=== Cut plan: warehouse-4-{width}x{height} ({len(rows)} cuts, {plan['duration']}s @ {fps}fps) ===")
        for row in rows:
            cw, ch = row["css_crop"]
            flags = []
            if row["inset"]:
                flags.append("inset")
            if row["comparison"]:
                flags.append("compare")
            flag_text = f" [{','.join(flags)}]" if flags else ""
            print(
                f"  {row['shot']:8s}[{row['cut']}] {row['start_s']:5.2f}-{row['end_s']:5.2f}s "
                f"({row['frames']:3d}f, src={row['source_frame']:4d}, hold={row['hold_frames']}f) "
                f"crop={cw:4d}x{ch:<3d} css={row['css_scale']:.2f}x phys={row['physical_scale']:.2f}x{flag_text}"
            )


def convert_product_tour(
    selection: str | None = None,
    *,
    variant: str | None = None,
    inspect_cuts: bool = False,
    keep_projects: bool = True,
    max_workers: int | None = None,
    review_dir: Path | None = None,
) -> None:
    """Encode the editable FilmCraft cut once per destination codec."""
    plan = _tour_plan()
    audio_mode = plan.get("audio_mode", DEFAULT_AUDIO_MODE)
    recording, recordings = (
        _tour_recordings(plan, probe_frames=False) if inspect_cuts else _tour_recordings(plan)
    )
    effective_selection = variant or selection or "product-tour"
    want_landscape = (variant == "landscape") if variant else selection in (None, "product-tour")
    want_portrait = (variant == "portrait") if variant else True
    want_social_16x9 = (variant == "social-16x9") if variant else selection in (None, "product-tour", "social")

    if inspect_cuts:
        preview_layouts: list[tuple[int, int, tuple]] = []
        if want_landscape:
            preview_layouts.append((1440, 900, ()))
        if want_portrait:
            preview_layouts.append((1080, 1920, ()))
        if want_social_16x9:
            preview_layouts.append((1600, 900, ()))
        _print_cut_plan(plan, recordings, preview_layouts)
        return

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg is required to publish walkthrough videos.")
    cwebp = shutil.which("cwebp")
    h264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "21", "-movflags", "+faststart"]
    keyframe_args = _chapter_keyframe_args(plan)
    layouts = []
    if want_landscape:
        encoders = subprocess.check_output([ffmpeg, "-hide_banner", "-encoders"], text=True)  # noqa: S603
        if cwebp is None and "libwebp" not in encoders:
            raise SystemExit("The landscape poster needs cwebp or FFmpeg with libwebp.")
        layouts.append((1440, 900, (
            ("product-tour.mp4", h264),
            ("product-tour.webm", _webm_codec(encoders)),
        )))
    if want_portrait:
        layouts.append((1080, 1920, ((PORTRAIT_MASTER, h264), (PORTRAIT_SOCIAL, h264))))
    if want_social_16x9:
        layouts.append((1600, 900, ((LANDSCAPE_SOCIAL, h264),)))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fps = plan["fps"]
    frames = plan["duration"] * fps
    review = review_dir or BASE_DIR / ".artifacts" / "filmcraft" / "warehouse-4-tour"
    review.mkdir(parents=True, exist_ok=True)
    filmcraft = shutil.which("filmcraft-cli")
    ffprobe = shutil.which("ffprobe")
    if filmcraft is None or ffprobe is None:
        raise SystemExit(
            "FilmCraft CLI (filmcraft-cli) and ffprobe are required to build the product tour. "
            "Check PATH and see docs/videos/README.md."
        )
    tools = {"filmcraft": (filmcraft, "--version"), "ffmpeg": (ffmpeg, "-version"), "ffprobe": (ffprobe, "-version")}
    if cwebp and want_landscape:
        tools["cwebp"] = (cwebp, "-version")
    versions = _tour_tool_versions(tools)
    script = Path(__file__).resolve()
    inputs = (
        TOUR_TIMING_PATH, RAW_DIR / "product-tour.json", script, script.with_name("product_tour_edit.py"),
        script.with_name("product_tour_capture.cjs"),
        BASE_DIR / ICON,
    )
    input_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}
    built_projects: list[Path] = []

    def encode(width: int, height: int, exports: tuple, staging: Path) -> tuple[dict[str, list[int]], Path, Path]:
        stem = f"warehouse-4-{width}x{height}"
        markers = review / f"{stem}-markers.csv"
        with rebuild_project(review, width, height) as project:
            edit = Edit(project, width, height, fps) if audio_mode == DEFAULT_AUDIO_MODE else Edit(
                project, width, height, fps, audio_mode=audio_mode,
            )
            compose(edit, BASE_DIR, plan, recordings)
            edit.export_markers(markers, plan)
            with tempfile.TemporaryDirectory(prefix="frames-", dir=review) as temp:
                temp_dir = Path(temp)
                sequence = edit.render(temp_dir, duration=plan["duration"])
                audio_wav = edit.export_audio(temp_dir / "audio.wav") if audio_mode != DEFAULT_AUDIO_MODE else None
                for name, codec in exports:
                    target = staging / name
                    ffmpeg_cmd = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(sequence)]
                    social = name in (PORTRAIT_SOCIAL, LANDSCAPE_SOCIAL)
                    output_frames = social_duration(plan) * fps if social else frames
                    filters = TOUR_VIDEO_FILTER
                    if social:
                        selected = "+".join(
                            f"between(n,{start * fps},{end * fps - 1})" for start, end in plan["social_ranges"]
                        )
                        filters = f"select='{selected}',setpts=N/({fps}*TB),{filters}"
                    if audio_wav is not None:
                        audio_codec = ["-c:a", "libopus", "-b:a", "96k"] if name.endswith(".webm") else ["-c:a", "aac", "-b:a", "128k"]
                        ffmpeg_cmd.extend(["-i", str(audio_wav), "-map", "0:v:0"])
                        if social:
                            ranges = plan["social_ranges"]
                            split = "".join(f"[part{i}]" for i in range(len(ranges)))
                            trimmed = ";".join(
                                f"[part{i}]atrim=start={start}:end={end},asetpts=PTS-STARTPTS[a{i}]"
                                for i, (start, end) in enumerate(ranges)
                            )
                            inputs = "".join(f"[a{i}]" for i in range(len(ranges)))
                            ffmpeg_cmd.extend(["-filter_complex", f"[1:a]asplit={len(ranges)}{split};{trimmed};"
                                               f"{inputs}concat=n={len(ranges)}:v=0:a=1,apad[short]", "-map", "[short]"])
                        else:
                            ffmpeg_cmd.extend(["-map", "1:a:0", "-af", "apad"])
                        ffmpeg_cmd.extend([*audio_codec, "-t", str(output_frames / fps)])
                    else:
                        ffmpeg_cmd.append("-an")
                    ffmpeg_cmd.extend([
                        "-vf", filters, "-map_metadata", "-1",
                        "-frames:v", str(output_frames), "-r", str(fps), "-fps_mode", "cfr",
                        *(["-g", str(fps * 2)] if social else keyframe_args), *codec, "-pix_fmt", "yuv420p", str(target),
                    ])
                    run(ffmpeg_cmd)
                    if audio_mode == DEFAULT_AUDIO_MODE:
                        _verify_export(target, fps=fps, frames=output_frames, width=width, height=height)
                    else:
                        _verify_export(target, fps=fps, frames=output_frames, width=width, height=height, audio_mode=audio_mode)
                poster = sequence.with_name(sequence.name % (2 * fps))
                if width == 1440:
                    target = staging / "product-tour.webp"
                    _encode_webp(ffmpeg, cwebp, poster, target)
                if width == 1080:
                    run([ffmpeg, "-y", "-loglevel", "error", "-i", str(poster),
                         "-frames:v", "1", str(staging / PORTRAIT_POSTER)])
        return {
            name: social_review_frames(plan, edit.review_frames)[1]
            if name in (PORTRAIT_SOCIAL, LANDSCAPE_SOCIAL) else edit.review_frames
            for name, _ in exports
        }, markers, project

    worker_count = min(len(layouts), max_workers if max_workers is not None else min(3, max(1, (os.cpu_count() or 2) // 2)))
    try:
        with tempfile.TemporaryDirectory(prefix=".tour-", dir=OUT_DIR) as pending:
            staging = Path(pending)
            review_frames = {}
            marker_reports = {}
            if worker_count <= 1:
                for width, height, exports in layouts:
                    samples, markers, project = encode(width, height, exports, staging)
                    built_projects.append(project)
                    review_frames.update(samples)
                    marker_reports[markers.name] = hashlib.sha256(markers.read_bytes()).hexdigest()
            else:
                with ThreadPoolExecutor(max_workers=worker_count) as pool:
                    futures = [pool.submit(encode, width, height, exports, staging) for width, height, exports in layouts]
                    try:
                        for future in as_completed(futures):
                            samples, markers, project = future.result()
                            built_projects.append(project)
                            review_frames.update(samples)
                            marker_reports[markers.name] = hashlib.sha256(markers.read_bytes()).hexdigest()
                    except BaseException:
                        for pending_future in futures:
                            pending_future.cancel()
                        raise
            targets = sorted(staging.iterdir())
            outputs = {target.name: hashlib.sha256(target.read_bytes()).hexdigest() for target in targets}
            for target in targets:
                target.replace(OUT_DIR / target.name)
            receipt_name = f"receipt-{effective_selection}.json"
            write_build_receipt(review / receipt_name, {
                "schema_version": "lixity-product-tour-build/1",
                "built_at": utc_now(),
                "selection": effective_selection,
                "audio_mode": audio_mode,
                "tools": versions,
                "inputs_sha256": input_hashes,
                "recording_sha256": {
                    name: digest
                    for segment in recording["segments"]
                    for name, digest in ((segment["file"], segment["sha256"]), (segment["still"], segment["stillSha256"]))
                },
                "encoders": {name: codec for _, _, exports in layouts for name, codec in exports},
                "outputs_sha256": outputs,
                "review_frames": review_frames,
                "filmcraft_marker_reports_sha256": marker_reports,
            })
            full_tour = effective_selection == "product-tour"
            prune_stale_tour_artifacts(
                review,
                keep_receipts={receipt_name} if full_tour else CANONICAL_TOUR_RECEIPTS,
                keep_markers=set(marker_reports) if full_tour else CANONICAL_TOUR_MARKERS,
            )
    finally:
        if not keep_projects:
            for project in built_projects:
                if project.exists():
                    project.unlink()
                cuts_dir = project.with_name(f"{project.stem}-cuts")
                if cuts_dir.is_dir():
                    shutil.rmtree(cuts_dir)


def verify_published_tours() -> None:
    """Check the English tour, social cuts and bilingual editing and overview films."""
    plan = _tour_plan()
    fps = plan["fps"]
    for name, width, height, duration, audio in (
        ("product-tour.mp4", 1440, 900, plan["duration"], "narrated"),
        ("product-tour.webm", 1440, 900, plan["duration"], "silent"),
        (PORTRAIT_MASTER, 1080, 1920, plan["duration"], "silent"),
        (LANDSCAPE_SOCIAL, 1600, 900, social_duration(plan), "silent"),
        (PORTRAIT_SOCIAL, 1080, 1920, social_duration(plan), "silent"),
    ):
        _verify_export(OUT_DIR / name, fps=fps, frames=duration * fps,
                       width=width, height=height, audio_mode=audio)
    for stem in LIVE_EDITING_FILM_STEMS:
        _verify_export(OUT_DIR / f"{stem}.mp4", fps=25, frames=44 * 25,
                       width=1920, height=1080, audio_mode="silent")
    for stem in OVERVIEW_FILM_STEMS:
        _verify_export(OUT_DIR / f"{stem}.mp4", fps=25, frames=40 * 25,
                       width=1600, height=900, audio_mode="silent")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=["product-tour", "portrait", "social", *(item[0] for item in WALKTHROUGHS)])
    localized = parser.add_mutually_exclusive_group()
    localized.add_argument("--localized-tour", action="store_true",
                           help="Record and build localized homepage tours and their portrait shorts.")
    localized.add_argument("--localized-social", action="store_true",
                           help="Build localized portrait shorts from the existing homepage tours.")
    parser.add_argument("--locale", choices=LOCALIZED_TOUR_LANGUAGES, help="Build only this localized video.")
    parser.add_argument("--verify-published", action="store_true",
                        help="Decode and verify the English tour, social cuts, editing and overview films.")
    parser.add_argument(
        "--variant",
        choices=TOUR_VARIANTS,
        help="Build or inspect a single product-tour variant (landscape, portrait, or social-16x9).",
    )
    parser.add_argument(
        "--inspect-cuts",
        action="store_true",
        help="Dry-run: print cut timing and crop-scale geometry for the selected product-tour variant(s) without rendering.",
    )
    parser.add_argument(
        "--keep-projects",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Keep editable FilmCraft .fcproj files and *-cuts samples under .artifacts/filmcraft/warehouse-4-tour/ (default: true).",
    )
    parser.add_argument("--review-dir", type=Path, help="Separate directory for the tour's editable FilmCraft projects and review files.")
    args = parser.parse_args()
    if args.verify_published:
        if args.only or args.variant or args.inspect_cuts or args.review_dir or args.locale or args.localized_tour or args.localized_social:
            parser.error("--verify-published checks the existing files without building a variant")
        verify_published_tours()
        return 0
    if args.locale and not (args.localized_tour or args.localized_social):
        parser.error("--locale requires --localized-tour or --localized-social")
    if args.localized_tour or args.localized_social:
        if args.only or args.variant or args.inspect_cuts or args.review_dir:
            parser.error("Localized edits use --localized-tour or --localized-social, with an optional --locale")
        if __package__:
            from .localized_social import build_localized_social
            from .localized_tour import build_localized_tours
        else:
            from localized_social import build_localized_social
            from localized_tour import build_localized_tours

        languages = (args.locale,) if args.locale else LOCALIZED_TOUR_LANGUAGES
        if args.localized_tour:
            build_localized_tours(languages)
        build_localized_social(languages)
        return 0
    walkthrough_names = {item[0] for item in WALKTHROUGHS}
    if (args.variant or args.inspect_cuts or args.review_dir) and args.only in walkthrough_names:
        parser.error("Tour-specific options apply only to product-tour builds")
    if args.inspect_cuts:
        convert_product_tour(args.only, variant=args.variant, inspect_cuts=True, keep_projects=args.keep_projects)
        return 0
    # Avoid nested thread pools: run the tour's bounded pool first, then any walkthroughs in one bounded pool.
    max_workers = max(1, min(3, (os.cpu_count() or 2) // 2))
    if args.variant or args.only in (None, "product-tour", "portrait", "social"):
        convert_product_tour(args.only, variant=args.variant, keep_projects=args.keep_projects, max_workers=max_workers, review_dir=args.review_dir)
    walkthrough_jobs = []
    if not args.variant:
        for name, poster_at, max_mp4, max_gif in WALKTHROUGHS:
            if args.only in (None, name):
                walkthrough_jobs.append((name, poster_at, max_mp4, max_gif))
    workers = min(len(walkthrough_jobs), max_workers)
    if workers <= 1:
        for name, poster_at, max_mp4, max_gif in walkthrough_jobs:
            convert(name, poster_at, max_mp4, max_gif)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(convert, *job) for job in walkthrough_jobs]
            try:
                for future in as_completed(futures):
                    future.result()
            except BaseException:
                for pending_future in futures:
                    pending_future.cancel()
                raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
