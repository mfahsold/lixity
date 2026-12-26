"""Generate local contact sheets from exact frames of the encoded product tour."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .make_videos import (
        BASE_DIR,
        DEFAULT_AUDIO_MODE,
        ICON,
        LANDSCAPE_SOCIAL,
        OUT_DIR,
        PORTRAIT_MASTER,
        PORTRAIT_SOCIAL,
        RAW_DIR,
        TOUR_TIMING_PATH,
        _tour_plan,
        _verify_export,
        social_duration,
        social_review_frames,
    )
    from .media_assets import load_manifest
else:
    from make_videos import (
        BASE_DIR,
        DEFAULT_AUDIO_MODE,
        ICON,
        LANDSCAPE_SOCIAL,
        OUT_DIR,
        PORTRAIT_MASTER,
        PORTRAIT_SOCIAL,
        RAW_DIR,
        TOUR_TIMING_PATH,
        _tour_plan,
        _verify_export,
        social_duration,
        social_review_frames,
    )
    from media_assets import load_manifest

TOUR = BASE_DIR / ".artifacts" / "filmcraft" / "warehouse-4-tour"
OUTPUT = TOUR / "layout-review" / "final"
FRAME_NAME = re.compile(r"frame-(\d+)\.png")
SHEET_NAME = re.compile(r"sheet-\d+\.png")
SHEET_COLUMNS = 3
SHEET_ROWS = 2
_SIGNAL_STAT = re.compile(r"lavfi\.signalstats\.(YMIN|YMAX|UMIN|UMAX|VMIN|VMAX)=([0-9.]+)")


@dataclass(frozen=True)
class Layout:
    asset: str
    width: int
    height: int
    preview_width: int
    dir_name: str | None = None

    @property
    def name(self) -> str:
        return f"{self.width}x{self.height}"

    @property
    def output_name(self) -> str:
        return self.dir_name or self.name


LAYOUTS = {
    "portrait": Layout(PORTRAIT_MASTER, 1080, 1920, 360),
    "landscape": Layout("product-tour.mp4", 1440, 900, 540),
    "landscape-webm": Layout("product-tour.webm", 1440, 900, 540, dir_name="1440x900-webm"),
    "social": Layout(LANDSCAPE_SOCIAL, 1600, 900, 540),
    "social-portrait": Layout(PORTRAIT_SOCIAL, 1080, 1920, 360, dir_name="1080x1920-social"),
}


def _known_input_paths() -> dict[str, Path]:
    scripts_dir = BASE_DIR / "scripts"
    return {
        TOUR_TIMING_PATH.name: TOUR_TIMING_PATH,
        "product-tour.json": RAW_DIR / "product-tour.json",
        "make_videos.py": scripts_dir / "make_videos.py",
        "product_tour_edit.py": scripts_dir / "product_tour_edit.py",
        "product_tour_capture.cjs": scripts_dir / "product_tour_capture.cjs",
        Path(ICON).name: BASE_DIR / ICON,
    }


def _verify_receipt_inputs(receipt: dict, receipt_path: Path) -> None:
    recorded = receipt.get("inputs_sha256", {})
    if not isinstance(recorded, dict) or TOUR_TIMING_PATH.name not in recorded:
        raise ValueError(f"Receipt {receipt_path.name} is missing inputs_sha256 metadata.")
    known = _known_input_paths()
    for name, expected in recorded.items():
        path = known.get(name)
        if path is None:
            continue
        if not path.is_file():
            if name == "product-tour.json":
                continue
            raise ValueError(f"Required tour input {name} is missing for {receipt_path.name}.")
        if _sha256(path) != expected:
            raise ValueError(f"Tour input {name} changed after {receipt_path.name}. Rebuild this tour variant first.")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _receipts(directory: Path = TOUR) -> list[tuple[Path, dict]]:
    receipts = []
    for path in directory.glob("receipt-*.json"):
        receipt = json.loads(path.read_text(encoding="utf-8"))
        if receipt.get("schema_version") == "lixity-product-tour-build/1":
            receipts.append((path, receipt))
    return sorted(receipts, key=lambda item: (item[1]["built_at"], item[0].stat().st_mtime_ns), reverse=True)


def _review_frames(layout: Layout, receipt: dict, required: set[int], total: int) -> tuple[list[int], str]:
    if "review_frames" in receipt:
        frames = receipt["review_frames"].get(layout.asset)
        source = "Frame indices recorded in the matching build receipt."
    else:
        cuts = TOUR / f"warehouse-4-{layout.name}-cuts"
        if not cuts.is_dir():
            raise ValueError(f"Missing FilmCraft review samples for {layout.asset}. Rebuild this tour variant.")
        frames = sorted(int(match[1]) for path in cuts.iterdir() if (match := FRAME_NAME.fullmatch(path.name)))
        source = "Local FilmCraft cut samples. The older build receipt does not record their indices."
    if (not isinstance(frames, list) or not frames or any(type(frame) is not int for frame in frames)
            or frames != sorted(set(frames)) or frames[0] != 0 or frames[-1] != total - 1
            or not required.issubset(frames)):
        raise ValueError(f"Review samples for {layout.asset} must include the first and last frames and both sides of each scene cut.")
    return frames, source


def _run_ffmpeg(ffmpeg: str, arguments: list[str]) -> None:
    subprocess.run([ffmpeg, "-v", "error", *arguments], check=True)  # noqa: S603 - selected FFmpeg, fixed options


def _decode(ffmpeg: str, video: Path, frames: list[int], width: int, work: Path) -> list[Path]:
    # Adjacent transition samples form one range, keeping the FFmpeg expression shallow.
    ranges: list[tuple[int, int]] = []
    for frame in frames:
        if ranges and frame == ranges[-1][1] + 1:
            ranges[-1] = (ranges[-1][0], frame)
        else:
            ranges.append((frame, frame))
    select = "+".join(f"eq(n,{start})" if start == end else f"between(n,{start},{end})" for start, end in ranges)
    _run_ffmpeg(ffmpeg, [
        "-i", str(video), "-vf", f"select='{select}',scale={width}:-2:flags=lanczos",
        "-fps_mode", "passthrough", "-an", "-threads", "1", "-start_number", "0",
        str(work / "decoded-%04d.png"),
    ])
    decoded = sorted(work.glob("decoded-*.png"))
    if len(decoded) != len(frames):
        raise ValueError(f"Requested {len(frames)} frames from {video.name}, decoded {len(decoded)}")
    return [path.rename(work / f"frame-{frame:04d}.png") for frame, path in zip(frames, decoded, strict=True)]


def _check_uniform_frames(ffmpeg: str, images: list[Path], frames: list[int], video_name: str, work: Path) -> None:
    """Fail if any sampled frame is completely blank or a single uniform color."""
    if not images:
        return
    playlist = work / "signalstats.ffconcat"
    playlist.write_text(
        "ffconcat version 1.0\n" + "".join(f"file {image.name}\n" for image in images),
        encoding="utf-8",
    )
    result = subprocess.run(  # noqa: S603 - selected FFmpeg, fixed signalstats options
        [
            ffmpeg, "-v", "error", "-f", "concat", "-i", str(playlist),
            "-vf", "signalstats,metadata=mode=print:file=-", "-f", "null", "-",
        ],
        check=True, capture_output=True, text=True,
    )
    stats: list[dict[str, float]] = []
    current: dict[str, float] = {}
    for line in result.stdout.splitlines():
        if line.startswith("frame:"):
            if current:
                stats.append(current)
            current = {}
            continue
        match = _SIGNAL_STAT.search(line)
        if match:
            current[match[1]] = float(match[2])
    if current:
        stats.append(current)
    if len(stats) != len(frames):
        raise ValueError(f"Expected signalstats for {len(frames)} frames of {video_name}, got {len(stats)}")
    for frame, values in zip(frames, stats, strict=True):
        y_span = values.get("YMAX", 255.0) - values.get("YMIN", 0.0)
        u_span = values.get("UMAX", 255.0) - values.get("UMIN", 0.0)
        v_span = values.get("VMAX", 255.0) - values.get("VMIN", 0.0)
        if y_span <= 2.0 and u_span <= 2.0 and v_span <= 2.0:
            raise ValueError(
                f"Blank or uniform frame detected in {video_name} at frame {frame} "
                f"(Y={values.get('YMIN')}-{values.get('YMAX')})"
            )


def _contact_sheet(ffmpeg: str, images: list[Path], destination: Path) -> None:
    playlist = destination.with_suffix(".ffconcat")
    playlist.write_text(
        "ffconcat version 1.0\n" + "".join(f"file {image.name}\n" for image in images),
        encoding="utf-8",
    )
    _run_ffmpeg(ffmpeg, [
        "-f", "concat", "-i", str(playlist),
        "-vf", f"tile={SHEET_COLUMNS}x{SHEET_ROWS}:nb_frames={len(images)}:padding=4:margin=4:color=0x909090",
        "-frames:v", "1", "-threads", "1", str(destination),
    ])


def _build(ffmpeg: str, layout: Layout, receipts: list[tuple[Path, dict]], plan: dict,
           *, output: Path | None = None, published: dict | None = None) -> None:
    video = OUT_DIR / layout.asset
    digest = _sha256(video)
    if published is not None:
        asset = published["assets"].get(layout.asset, {})
        if asset.get("sha256") != digest or asset.get("byte_length") != video.stat().st_size:
            raise ValueError(f"{video.name} does not match the published media manifest")
        provenance = f"Published media release `{published['release_tag']}`"
    else:
        latest = next(((path, record) for path, record in receipts if layout.asset in record["outputs_sha256"]), None)
        if latest is None:
            raise ValueError(f"No build receipt for {video.name}. Use --published to review the released bytes.")
        receipt_path, receipt = latest
        if receipt["outputs_sha256"][layout.asset] != digest:
            raise ValueError(f"{video.name} differs from {receipt_path.name}. Rebuild this tour variant first.")
        _verify_receipt_inputs(receipt, receipt_path)
        provenance = f"Build receipt `{receipt_path.name}`"
    fps = plan["fps"]
    if layout.asset in (LANDSCAPE_SOCIAL, PORTRAIT_SOCIAL):
        total = social_duration(plan) * fps
        boundaries, _ = social_review_frames(plan, [])
    else:
        total = plan["duration"] * fps
        boundaries = {index for scene in plan["scenes"] for index in (scene["start"] * fps - 1, scene["start"] * fps)
                      if index >= 0}
    if published is not None:
        frames = sorted(boundaries | {0, total - 1})
        source = "Samples bracket the published timeline’s scene boundaries and include its first and last frames."
        audio_mode = "narrated" if layout.asset == "product-tour.mp4" else DEFAULT_AUDIO_MODE
    else:
        frames, source = _review_frames(layout, receipt, boundaries, total)
        audio_mode = plan.get("audio_mode", DEFAULT_AUDIO_MODE)
    _verify_export(
        video, fps=fps, frames=total, width=layout.width, height=layout.height, audio_mode=audio_mode,
    )

    destination = (output or OUTPUT) / layout.output_name
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="review-", dir=destination) as temporary:
        work = Path(temporary)
        images = _decode(ffmpeg, video, frames, layout.preview_width, work)
        _check_uniform_frames(ffmpeg, images, frames, video.name, work)
        index = [
            f"# {video.name} encoded frame review", "",
            f"Export `{video.relative_to(BASE_DIR)}`", "",
            provenance, "", source, "",
            f"SHA-256 `{digest}`", "",
            f"{layout.width} x {layout.height} at {fps} fps, sampled at {layout.preview_width} px wide", "",
            f"{len(images)} samples in zero-based display order. Read each sheet left to right and top to bottom.", "",
        ]
        sheets = []
        page_size = SHEET_COLUMNS * SHEET_ROWS
        for offset in range(0, len(images), page_size):
            samples = images[offset:offset + page_size]
            sheet = work / f"sheet-{1 + offset // page_size:02d}.png"
            _contact_sheet(ffmpeg, samples, sheet)
            sheets.append(sheet)
            index.extend([f"## [{sheet.name}]({sheet.name})", ""])
            index.extend(f"- [{path.stem}]({path.name}) at {frame / fps:.3f} s"
                         for frame, path in zip(frames[offset:offset + page_size], samples, strict=True))
            index.append("")
        if _sha256(video) != digest:
            raise ValueError(f"{video.name} changed during review. Rerun after encoding finishes.")
        report = work / "index.md"
        report.write_text("\n".join(index), encoding="utf-8")
        outputs = [*images, *sheets, report]
        keep = {path.name for path in outputs}
        for path in outputs:
            path.replace(destination / path.name)
        for path in destination.iterdir():
            if path.name not in keep and (FRAME_NAME.fullmatch(path.name) or SHEET_NAME.fullmatch(path.name)):
                path.unlink()
    print(f"{layout.output_name} · {len(images)} decoded samples · {(destination / 'index.md')}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=LAYOUTS, help="Review one deliverable format")
    parser.add_argument("--review-dir", type=Path, default=TOUR, help="Directory containing the FilmCraft build receipts")
    parser.add_argument("--published", action="store_true", help="Review bytes verified against the public release manifest instead of a local build receipt.")
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        parser.error("FFmpeg is required to extract the encoded frames")
    try:
        plan = _tour_plan()
        published = load_manifest() if args.published else None
        receipts = [] if published else _receipts(args.review_dir)
        output = args.review_dir / "layout-review" / ("published" if published else "final")
        for name in [args.only] if args.only else LAYOUTS:
            _build(ffmpeg, LAYOUTS[name], receipts, plan, output=output, published=published)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
