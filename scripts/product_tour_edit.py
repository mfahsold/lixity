"""Build the editable FilmCraft cut from verified Warehouse 4 recordings."""

from __future__ import annotations

import csv
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from shutil import copyfile
from typing import Any

TICKS = 254_016_000_000
MIN_FILMCRAFT_VERSION = (0, 20, 1)
AUDIO_MODES = ("silent", "narrated")
DEFAULT_AUDIO_MODE = "silent"
_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")
INK = "#18283D"
PAPER = "#FAF4E7"
GOLD = "#D5BB89"
LILAC = "#F1EEF7"
VIOLET = "#593E79"
ICON = "docs/assets/brand/icon-192.png"
CSS_VIEWPORT = (1440, 900)
MAX_CSS_SCALE = 2.0
TEXT_SCALE = 0.85
LOGO_SCALE = 0.85
# Leave space for native controls and portrait social overlays.
LANDSCAPE_SAFE_Y = (90.0, 810.0)
PORTRAIT_SAFE_Y = (384.0, 1248.0)
Rect = tuple[float, float, float, float]
TRACK_NAMES = ("Background", "Workspace capture", "Workspace inset", "Scene titles",
               "Lixity wordmark", "Current file label", "Draft label", "Lixity logo")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_HEADER_BYTES = 24
PNG_MAX_DIMENSION = 2**31 - 1


def _type_size(value: int) -> int:
    """Shrink on-frame type while keeping FilmCraft point sizes as integers."""
    return max(1, round(value * TEXT_SCALE))


@dataclass(frozen=True)
class Source:
    item: int
    width: int
    height: int


@dataclass(frozen=True)
class Take:
    start: int
    end: int
    source_frame: int = 0
    hold_end: int = 0


def png_size(path: Path) -> tuple[int, int]:
    """Read positive dimensions from a bounded, structurally valid PNG header."""
    with path.open("rb") as source:
        header = source.read(PNG_HEADER_BYTES)
    if len(header) != PNG_HEADER_BYTES:
        raise ValueError("Truncated PNG header")
    if not header.startswith(PNG_SIGNATURE):
        raise ValueError("Invalid PNG signature")
    if header[8:16] != struct.pack(">I4s", 13, b"IHDR"):
        raise ValueError("Invalid PNG IHDR header")
    width, height = struct.unpack(">II", header[16:24])
    if not (0 < width <= PNG_MAX_DIMENSION and 0 < height <= PNG_MAX_DIMENSION):
        raise ValueError(f"Invalid PNG dimensions: {width}x{height}")
    return width, height


def _parse_version(text: str) -> tuple[int, int, int] | None:
    match = _VERSION_RE.search(text)
    if match is None:
        return None
    return int(match[1]), int(match[2]), int(match[3])


def require_filmcraft() -> str:
    """Resolve filmcraft-cli on PATH and verify it meets the minimum version."""
    cli = shutil.which("filmcraft-cli")
    min_label = ".".join(str(part) for part in MIN_FILMCRAFT_VERSION)
    if cli is None:
        raise SystemExit(
            f"FilmCraft CLI {min_label} or newer is required to build the product tour "
            "(install filmcraft-cli and ensure it is on PATH; see docs/videos/README.md)."
        )
    result = subprocess.run(  # noqa: S603 - fixed FilmCraft version query
        [cli, "--version"], text=True, capture_output=True, check=False,
    )
    output = (result.stdout or result.stderr).strip()
    version = _parse_version(output) if result.returncode == 0 else None
    if version is None or version < MIN_FILMCRAFT_VERSION:
        found = output or f"exit {result.returncode}"
        raise SystemExit(
            f"FilmCraft CLI {min_label} or newer is required to build the product tour "
            f"(found: {found}; see docs/videos/README.md)."
        )
    return cli


def prepare_project_path(review_dir: Path, width: int, height: int) -> Path:
    """Return the deterministic project path without deleting projects or active locks."""
    review_dir.mkdir(parents=True, exist_ok=True)
    stem = f"warehouse-4-{width}x{height}"
    project = review_dir / f"{stem}.fcproj"
    lock = review_dir / f".{stem}.fcproj.lock"
    if lock.exists() or lock.is_symlink():
        raise SystemExit(f"FilmCraft project is locked by another process: {lock.name}")
    return project


def _remove_project_artifact(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()


@contextmanager
def rebuild_project(review_dir: Path, width: int, height: int) -> Iterator[Path]:
    """Keep the prior project until the caller has validated the replacement build."""
    project = prepare_project_path(review_dir, width, height)
    backup = project.with_name(f".{project.stem}.fcproj.previous")
    if backup.exists() or backup.is_symlink():
        raise SystemExit(
            f"An unfinished FilmCraft rebuild left {backup.name}; restore or review it before rebuilding."
        )
    had_previous = project.exists() or project.is_symlink()
    if had_previous:
        project.replace(backup)
    try:
        yield project
        if not project.is_file() or project.is_symlink():
            raise SystemExit(f"FilmCraft did not produce a project file: {project.name}")
    except BaseException:
        _remove_project_artifact(project)
        if had_previous:
            backup.replace(project)
        raise
    else:
        if had_previous:
            backup.unlink()


@contextmanager
def stage_project_review(review: Path, width: int, height: int) -> Iterator[Path]:
    """Keep the previous localized review available during a FilmCraft render."""
    review.mkdir(parents=True, exist_ok=True)
    # Keep the new project at the same depth so FilmCraft's relative media paths
    # still resolve after moving it. Its command lock stays in the temp directory.
    with tempfile.TemporaryDirectory(prefix=f".{review.name}-edit-", dir=review.parent) as directory:
        with rebuild_project(Path(directory), width, height) as project:
            yield project
        evidence = [project.with_name(file) for file in ("markers.csv", "receipt.json")]
        cuts = project.with_name(f"{project.stem}-cuts")
        frames = sorted(cuts.glob("frame-*.png"))
        if not frames or not all(file.is_file() for file in evidence):
            raise SystemExit(f"FilmCraft did not produce the complete review for {review.name}")
        with _review_project_lock(review / f".{project.name}.lock"):
            project.replace(review / project.name)
            for file in evidence:
                file.replace(review / file.name)
            previous_cuts = review / cuts.name
            previous_cuts.mkdir(exist_ok=True)
            for stale in previous_cuts.glob("frame-*.png"):
                stale.unlink()
            for frame in frames:
                frame.replace(previous_cuts / frame.name)


@contextmanager
def _review_project_lock(path: Path) -> Iterator[None]:
    """Keep FilmCraft's advisory sidecar locked while replacing review files."""
    with path.open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise SystemExit(f"FilmCraft is saving the existing review: {path.name}") from error
        yield


def prune_stale_tour_artifacts(
    review_dir: Path,
    *,
    keep_receipts: set[str] | None = None,
    keep_markers: set[str] | None = None,
) -> list[Path]:
    """Remove superseded receipts and marker CSVs while retaining project locks."""
    if not review_dir.is_dir():
        return []
    keep_r = keep_receipts or set()
    keep_m = keep_markers or set()
    removed: list[Path] = []
    for path in sorted(review_dir.iterdir()):
        name = path.name
        if not path.is_file():
            continue
        is_stale_receipt = name.startswith("receipt-") and name.endswith(".json") and name not in keep_r
        is_stale_marker = (
            name.startswith("warehouse-4-") and "-markers" in name and name.endswith(".csv") and name not in keep_m
        )
        if is_stale_receipt or is_stale_marker:
            path.unlink()
            removed.append(path)
    return removed


def inspect_cut_plan(
    plan: dict[str, Any],
    footage: list[tuple[dict[str, Any], Path, Path]],
    *,
    width: int,
    height: int,
    fps: int,
) -> list[dict[str, Any]]:
    """Compute cut-by-cut timing and crop-scale geometry without launching FilmCraft."""
    port = width < height
    clips = {segment["id"]: segment for segment, _, _ in footage}
    rows: list[dict[str, Any]] = []
    cursor = 0
    for capture in plan["captures"]:
        name = capture["id"]
        duration = capture["duration"]
        segment = clips[name]
        source_size = segment.get("sourceSize") or CSS_VIEWPORT
        src_w, src_h = int(source_size[0]), int(source_size[1])
        dpr = src_w / CSS_VIEWPORT[0]
        if src_h / CSS_VIEWPORT[1] != dpr:
            raise SystemExit(f"The {name} recording has a non-uniform scale factor: {src_w}x{src_h}")
        destination_frames = duration * fps
        focus: dict[int, dict[str, Any]] = {}
        for region in segment["focus"]:
            frame = round(float(region["seconds"]) * fps)
            if 0 <= frame < destination_frames:
                focus[frame] = region
        cuts = sorted(focus)
        if not cuts or cuts[0] != 0:
            raise SystemExit(f"The {name} recording has no opening focus region")
        panes = [_crop(pane, dpr) for region in focus.values() for pane in region.get("comparison", {}).values()]
        comparison_extent = (max((pane[2] for pane in panes), default=0.0), max((pane[3] for pane in panes), default=0.0))
        max_physical = MAX_CSS_SCALE / dpr
        for index, (begin, end) in enumerate(zip(cuts, [*cuts[1:], destination_frames], strict=True)):
            region = focus[begin]
            take = _take(segment, region, scene_frame=cursor * fps, begin=begin, end=end,
                         destination_frames=destination_frames, rate=fps)
            if region.get("comparison"):
                row_w, row_h = _comparison_rows(width, height)[0][2:4]
                css_w, css_h = comparison_extent[0] / dpr, comparison_extent[1] / dpr
                phys_scale = min(row_w / comparison_extent[0], row_h / comparison_extent[1], max_physical)
            elif region.get("inset"):
                main_box, _ = _paired_boxes(width, height, name)
                _, _, css_w, css_h = _crop(region, 1.0)
                phys_scale = min(main_box[2] / (css_w * dpr), main_box[3] / (css_h * dpr), max_physical)
            else:
                _, _, box_w, box_h = _body_rect(width, height, name)
                chosen = region.get("portrait", region) if port else region
                _, _, css_w, css_h = _crop(chosen, 1.0)
                phys_scale = min(box_w / (css_w * dpr), box_h / (css_h * dpr), max_physical)
            rows.append({
                "shot": name,
                "cut": index,
                "start_s": round(take.start / fps, 2),
                "end_s": round(take.end / fps, 2),
                "frames": take.end - take.start,
                "source_frame": take.source_frame,
                "hold_frames": take.hold_end,
                "css_crop": (round(css_w), round(css_h)),
                "dpr": dpr,
                "css_scale": round(phys_scale * dpr, 2),
                "physical_scale": round(phys_scale, 2),
                "inset": bool(region.get("inset")),
                "comparison": bool(region.get("comparison")),
            })
        cursor += duration
    return rows


class Edit:
    """Keep the title, picture and logo independently editable in FilmCraft."""

    def __init__(
        self,
        path: Path,
        width: int,
        height: int,
        fps: int,
        *,
        audio_mode: str = DEFAULT_AUDIO_MODE,
    ) -> None:
        if audio_mode not in AUDIO_MODES:
            raise SystemExit(f"Unsupported tour audio mode '{audio_mode}'; expected one of {', '.join(AUDIO_MODES)}")
        self.cli = require_filmcraft()
        self.path = path
        self.width, self.height = width, height
        self.port = width < height
        self.left = 72 if self.port else 76
        self.fps = fps
        self.audio_mode = audio_mode
        self.graphics: dict[int, tuple[float, float]] = {}
        self.graphic_spans: dict[int, tuple[float, float]] = {}
        self.cut_frames: set[int] = set()
        self.hold_frames: set[int] = set()
        self.transition_frames: set[int] = set()
        self.review_frames: list[int] = []
        self._queued: list[tuple[str, dict[str, Any]]] = []
        self.command("file.newSequence", {"name": f"Warehouse 4 | {width}x{height}",
                                         "width": width, "height": height, "fps": fps,
                                         "video": 8, "audio": 0 if audio_mode == "silent" else 1}, first=True)

    def command(self, name: str, params: dict[str, Any], *, first: bool = False, save: bool = True) -> Any:
        if not first and self._queued:
            self.flush()
        project = ["--save-as" if first else "--project", str(self.path)]
        if save and not first:
            project.append("--save")
        result = subprocess.run(  # noqa: S603 - fixed FilmCraft invocation
            [self.cli, *project, "exec", name, json.dumps(params)],
            text=True, capture_output=True, check=False,
        )
        if result.returncode:
            detail = (result.stderr or result.stdout).strip()
            raise SystemExit(f"FilmCraft command '{name}' failed for {self.path.name}: {detail}")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise SystemExit(f"FilmCraft command '{name}' returned non-JSON output for {self.path.name}: {error}") from error

    def batch_commands(self, steps: list[tuple[str, dict[str, Any]]]) -> None:
        if not steps:
            return
        script = "\n".join(json.dumps({"id": name, "params": params}) for name, params in steps)
        result = subprocess.run(  # noqa: S603 - fixed FilmCraft invocation
            [self.cli, "--project", str(self.path), "--save", "run", "-"],
            input=script, text=True, capture_output=True, check=False,
        )
        if result.returncode:
            detail = (result.stderr or result.stdout).strip()
            names = ", ".join(dict.fromkeys(name for name, _ in steps))
            raise SystemExit(f"FilmCraft batch ({names}) failed for {self.path.name}: {detail}")

    def batch(self, name: str, commands: list[dict[str, Any]]) -> None:
        if self._queued:
            self.flush()
        self.batch_commands([(name, params) for params in commands])

    def queue(self, name: str, params: dict[str, Any]) -> None:
        """Buffer fire-and-forget writes to reduce FilmCraft CLI process spawns."""
        self._queued.append((name, params))

    def flush(self) -> None:
        if not self._queued:
            return
        steps = self._queued
        self._queued = []
        self.batch_commands(steps)

    def import_sources(self, paths: list[Path], sizes: list[tuple[int, int]]) -> list[Source]:
        items = self.command("file.import", {"paths": [str(path) for path in paths]})
        if items["errors"]:
            raise SystemExit(f"FilmCraft could not import tour sources: {items['errors']}")
        return [Source(item, *size) for item, size in zip(items["items"], sizes, strict=True)]

    def rectangle(self, start: int, end: int, box: Rect, color: str, *, track: int = 1) -> None:
        left, top, width, height = box
        if width <= 0 or height <= 0:
            raise SystemExit("The tour edit requested an empty rectangle")
        rectangle = self.command("graphics.newRectangle", {
            "position": [left + width / 2, top + height / 2], "size": [width, height],
            "track": track, "time": start * TICKS, "seconds": end - start,
        })
        self.queue("graphics.set", {**rectangle, "props": {"fill_color": color, "stroke": False}})

    def background(self, start: int, end: int, color: str) -> None:
        self.rectangle(start, end, (0, 0, self.width, self.height), color, track=0)

    def text(self, start: float, end: float, label: str, x: float, y: float, size: int,
             color: str, *, serif: bool = False, clip: int | None = None,
             align: str = "left", band: tuple[float, float] | None = None, track: int = 3) -> int:
        params = {"text": label, "position": [x, y], "size": _type_size(size),
                  "font": "Georgia" if serif else "Inter",
                  "fontStyle": "Regular" if serif else "SemiBold"}
        if clip is None:
            params.update({"track": track, "time": round(start * TICKS), "seconds": end - start})
        else:
            params["clip"] = clip
        layer = self.command("graphics.newText", params)
        self.queue("graphics.set", {**layer, "props": {"fill_color": color, "align": align}})
        clip_id = int(layer["clip"])
        if band is not None:
            self.graphics[clip_id] = band
            self.graphic_spans[clip_id] = (float(start), float(end))
        return clip_id

    def heading(self, start: int, end: int, kicker: str, title: str, *, background: str = INK,
                align: str = "left", below: bool = False, serif: bool = False, poster: bool = False) -> int:
        self.background(start, end, background)
        warm = background == INK
        foreground, accent = (PAPER, GOLD) if warm else (INK, VIOLET)
        x = self.width - self.left if align == "right" else self.left
        wordmark_band = (140.0, 280.0) if self.port else (40.0, 130.0)
        self.text(start, end, "Lixity", self.left + (65 if self.port else 50),
                  207 if self.port else 93, 42 if self.port else 32, foreground,
                  band=wordmark_band, track=4)
        band = self.heading_band(below=below, poster=poster)
        if self.port:
            kicker_y, title_y = (1123, 1200) if below else (420, 515 if serif else 494)
        else:
            kicker_y, title_y = (724, 792) if below else (152, 283 if poster else 219)
        clip = self.text(start, end, kicker, x, kicker_y, 33 if self.port else 25,
                         accent, align=align, band=band)
        self.text(start, end, title, x, title_y,
                  (92 if serif else 58) if self.port else (65 if serif else 50),
                  foreground, serif=serif, clip=clip, align=align)
        return clip

    def heading_band(self, *, below: bool = False, poster: bool = False) -> tuple[float, float]:
        low, high = PORTRAIT_SAFE_Y if self.port else LANDSCAPE_SAFE_Y
        if poster:
            return low, high
        if below:
            return (1089 if self.port else 694), high
        return low, (548 if self.port else 242)

    def set_parameters(self, clip: int, effects: dict[int | str, dict[str, Any]]) -> None:
        # Queue all crop edges and transforms so they travel in one batched save.
        for effect, parameters in effects.items():
            for name, value in parameters.items():
                self.queue("effects.setParam", {"clip": clip, "effect": effect, "param": name, "value": value})

    def picture(self, source: Source, take: Take, box: Rect, *, crop: Rect | None = None,
                track: str = "V2", reveal: bool = False, zoom_cap: float = MAX_CSS_SCALE) -> None:
        """Fit the selected area without stretching the recording."""
        if zoom_cap <= 0:
            raise SystemExit("The tour edit requested a non-positive zoom cap")
        x, y, across, down = crop or (0, 0, source.width, source.height)
        if not (0 <= x < x + across <= source.width and 0 <= y < y + down <= source.height):
            raise SystemExit("The tour edit requested a crop outside its source image")
        left, top, width, height = box
        if not (28 <= left < left + width <= self.width - 28 and 0 <= top < top + height <= self.height):
            raise SystemExit("The tour edit requested a picture outside its safe frame")
        if crop is not None:
            low, high = PORTRAIT_SAFE_Y if self.port else LANDSCAPE_SAFE_Y
            if not low <= top < top + height <= high:
                raise SystemExit("The product capture overlaps the player controls or social overlays")
        # Default to <=2.0x CSS (=1.0x physical on a 2x capture). Reframed
        # pre-encoded masters can choose a reviewed cap in their story plan.
        dpr = source.width / CSS_VIEWPORT[0] if crop is not None else 1.0
        max_scale = zoom_cap / dpr if crop is not None else 3.25
        scale = min(width / across, height / down, max_scale) * 100
        motion = {
            "anchor": [x + across / 2, y + down / 2], "position": [left + width / 2, top + height / 2], "scale": scale,
        }
        crop_edges = None
        window = None
        if crop is not None:
            edges = {"left": x / source.width, "right": 1 - (x + across) / source.width,
                     "top": y / source.height, "bottom": 1 - (y + down) / source.height}
            crop_edges = {key: max(0, value) * 100 for key, value in edges.items()}
            window = (across, down)
            self.cut_frames.add(take.start)
        moving_end = take.end - take.hold_end
        self._place_picture(source, track, take.start, moving_end, take.source_frame, motion, crop_edges,
                            window, dpr=dpr, reveal=reveal)
        if take.hold_end:
            self.hold_frames.add(moving_end)
            last_source_frame = take.source_frame + moving_end - take.start - 1
            self._place_picture(source, track, moving_end, take.end, last_source_frame, motion, crop_edges,
                                window, dpr=dpr, hold=True)

    def _place_picture(self, source: Source, track: str, start: int, end: int, source_frame: int,
                       motion: dict[str, Any], crop: dict[str, float] | None, window: tuple[float, float] | None,
                       *, dpr: float = 1.0, hold: bool = False, reveal: bool = False) -> None:
        clip, = self.command("timeline.place", {
            "item": source.item, "track": track, "frame": start,
            "duration": {"frame": end - start}, "sourceIn": {"frame": source_frame}, "audio": False,
        })["clips"]
        effects: dict[int | str, dict[str, Any]] = {"motion": motion}
        if crop is not None:
            effect = self.command("effects.apply", {"clips": [clip], "effect": "crop"})["applied"][0]["index"]
            effects[effect] = crop
        self.set_parameters(clip, effects)
        if window is not None:
            narrow = min(window)
            scale = motion["scale"] / 100
            mask = self.command("masks.add", {
                "clip": clip, "effect": "opacity", "shape": "rectangle", "center": motion["anchor"],
                "size": window, "cornerRadius": min(18 * dpr, narrow * .16, 16 / scale),
            })
            self.queue("masks.set", {"clip": clip, "effect": "opacity", "mask": mask["mask"],
                                     "feather": min(6 * dpr, narrow * .055, 5 / scale)})
        fade = min(round(.28 * self.fps), end - start - 1)
        if reveal and fade >= 2:
            for frame, value in ((start, 38), (start + fade // 2, 82), (start + fade, 100)):
                self.queue("effects.setParam", {
                    "clip": clip, "effect": "opacity", "param": "opacity", "keyframe": True,
                    "time": frame * TICKS // self.fps, "value": value,
                })
            self.transition_frames.update(range(start, start + fade + 1))
        if hold:
            self.queue("clip.frameHoldOptions", {"clips": [clip], "holdOn": "in"})

    def add_chapters(self, plan: dict[str, Any]) -> None:
        for cue in plan["scenes"]:
            self.queue("markers.addChapter", {"time": cue["start"] * TICKS, "name": cue["id"]})
        self.queue("markers.add", {"target": "program", "time": plan["duration"] * TICKS, "name": "end"})

    def export_markers(self, path: Path, plan: dict[str, Any]) -> None:
        """Verify the editable sequence's chapter markers against the website cue plan."""
        self.flush()
        self.command("markers.exportCsv", {"path": str(path)}, save=False)
        rate = f"{self.fps}/1"
        expected = [(cue["id"], "Chapter", str(cue["start"] * TICKS), rate) for cue in plan["scenes"]]
        expected.append(("end", "Comment", str(plan["duration"] * TICKS), rate))
        with path.open(encoding="utf-8", newline="") as report:
            actual = [(row.get("Name"), row.get("Kind"), row.get("Start Ticks"), row.get("Frame Rate"))
                      for row in csv.DictReader(report)]
        if actual != expected:
            raise SystemExit(f"FilmCraft chapter markers differ from the tour timing plan: {path}")

    def name_tracks(self) -> None:
        for index, name in enumerate(TRACK_NAMES, 1):
            self.queue("timeline.setTrack", {"track": f"V{index}", "name": name})
        self.flush()

    def verify_fonts(self) -> None:
        self.flush()
        fonts = self.command("graphics.fonts.used", {}, save=False)
        if {(font["family"], font["style"]) for font in fonts if not font["missing"]} != {
            ("Inter", "SemiBold"), ("Georgia", "Regular"),
        }:
            raise SystemExit("The FilmCraft cut needs Georgia Regular and Inter SemiBold")

    def verify_type_bounds(self) -> None:
        self.flush()
        placed: list[tuple[int, tuple[float, float] | None, Rect, str]] = []
        for clip, (low, high) in self.graphics.items():
            span = self.graphic_spans.get(clip)
            for layer in self.command("graphics.list", {"clip": clip}, save=False)["layers"]:
                x, y = zip(*layer["quad"], strict=True)
                bounds = (min(x), min(y), max(x), max(y))
                left, top, right, bottom = bounds
                label = str(layer.get("text", clip))
                if layer["overflow"] or not (40 <= left < right <= self.width - 40 and low <= top < bottom <= high):
                    raise SystemExit(f"FilmCraft text leaves its layout slot: {label} {bounds}")
                for other_clip, other_span, (x1, y1, x2, y2), other_label in placed:
                    same_clip = other_clip == clip
                    time_overlaps = (
                        span is None or other_span is None
                        or (span[0] < other_span[1] and other_span[0] < span[1])
                    )
                    if (same_clip or time_overlaps) and (left < x2 and right > x1 and top < y2 and bottom > y1):
                        if same_clip:
                            raise SystemExit(f"FilmCraft text layers overlap in clip {clip}: {bounds}")
                        raise SystemExit(
                            f"FilmCraft text layers overlap across clips {other_clip} ({other_label}) "
                            f"and {clip} ({label}): {bounds}"
                        )
                placed.append((clip, span, bounds, label))

    def export_audio(self, path: Path, *, loudness_lufs: float = -16.0) -> Path | None:
        """Export a companion WAV master when audio_mode is 'narrated' (no-op in 'silent' mode)."""
        if self.audio_mode == "silent":
            return None
        self.flush()
        exported = self.command("file.exportMedia", {
            "path": str(path), "format": "wav", "range": "entire",
            "audio": True, "loudnessLufs": loudness_lufs, "wait": True,
        }, save=False)
        if exported.get("offlineMedia") or exported.get("warnings"):
            raise SystemExit(f"FilmCraft could not export tour audio: {exported}")
        return Path(exported.get("path", path))

    def render(self, frames: Path, *, duration: int) -> Path:
        """Render the master once and use its frames for visual review."""
        self.flush()
        media = self.command("media.status", {}, save=False)
        unavailable = [f"{item['name']} ({item['status']})" for item in media if item["status"] != "online"]
        if unavailable:
            raise SystemExit(f"FilmCraft source media unavailable in {self.path.name}: {', '.join(unavailable)}")
        exported = self.command("file.exportMedia", {"path": str(frames / "frame.png"), "format": "png",
                                                        "range": "entire", "audio": False, "wait": True}, save=False)
        if exported["offlineMedia"] or exported["warnings"] or exported["result"]["frames"] != duration * self.fps:
            raise SystemExit(f"FilmCraft could not render the complete tour: {exported}")
        first = Path(exported["path"])
        digits = len(first.stem) - len("frame")
        if digits <= 0 or not first.stem.startswith("frame"):
            raise SystemExit(f"Unexpected FilmCraft frame numbering: {first.name}")
        sequence = first.with_name(f"frame%0{digits}d.png")
        # Copy the exact source frames of the published encodes around every cut, hold, and poster.
        total_frames = duration * self.fps
        cut_points = sorted({0, *self.cut_frames, total_frames})
        boundary_frames = {frame for cut in cut_points for frame in (cut - 1, cut)
                           if 0 <= frame < total_frames}
        midpoints = {(start + end) // 2 for start, end in pairwise(cut_points)}
        hold_boundaries = {frame for frame in self.hold_frames if 0 <= frame < total_frames}
        poster_frames = {2 * self.fps} if 0 <= 2 * self.fps < total_frames else set()
        self.review_frames = sorted(boundary_frames | midpoints | self.transition_frames | hold_boundaries | poster_frames)
        review = self.path.with_name(f"{self.path.stem}-cuts")
        review.mkdir(exist_ok=True)
        for stale in review.glob("frame-*.png"):
            stale.unlink()
        for frame in self.review_frames:
            copyfile(sequence.with_name(sequence.name % frame), review / f"frame-{frame:04d}.png")
        return sequence


SCENE_HEADINGS = {
    "passage": ("PASSAGE", "See what Lixity counts", INK),
    "research": ("RESEARCH", "Who carried the crate?", INK),
    "compare": ("REVISION", "31 words to 12", LILAC),
    "save": ("SAVE", "Apply and save the draft", LILAC),
    "teleprompter": ("TELEPROMPTER", "Read it aloud", INK),
    "export": ("EXPORT", "Choose what to share", PAPER),
    "reader": ("READING COPY", "See what readers get", PAPER),
}

# Stable editorial choices keep the action readable while changing the layout at cuts.
RIGHT_HEADINGS = {"research", "save", "reader"}
LOW_HEADINGS = {"save"}
RIGHT_INSETS = {"research", "reader"}


def _crop(focus: dict[str, Any], dpr: float = 1.0) -> Rect:
    x, y, w, h = (float(focus[axis]) * dpr for axis in ("x", "y", "width", "height"))
    if not all(math.isfinite(value) for value in (x, y, w, h)) or w <= 0 or h <= 0:
        raise SystemExit("The tour capture supplied an invalid focus region")
    return x, y, w, h


def _body_rect(width: int, height: int, name: str) -> Rect:
    """Compute the primary capture box for a given canvas size and beat."""
    right = name in RIGHT_HEADINGS
    below = name in LOW_HEADINGS
    if width < height:
        return (56 if right else 36, 401 if below else 554, width - 88, 680 if below else 694)
    return (60 if right else 36, 125 if below else 250, width - 92, 560)


def _body(edit: Edit, name: str) -> Rect:
    """Give the moving capture more room, varying the visual axis by beat."""
    return _body_rect(edit.width, edit.height, name)


def _paired_boxes(width: int, height: int, name: str) -> tuple[Rect, Rect]:
    """Compute main and inset boxes for a paired picture beat."""
    x, y, w, h = _body_rect(width, height, name)
    right = name in RIGHT_INSETS
    if width < height:
        if right:
            return (x, y, w, h - 172), (x + w * .22, y + h - 148, w * .78, 148)
        return (x, y + 132, w, h - 132), (x, y, w * .60, 108)
    inset_width = w * (.26 if right else .20)
    main_width = w - inset_width - 24
    main_box = (x if right else x + inset_width + 24, y, main_width, h)
    inset_box = (x + main_width + 24 if right else x, y + (34 if right else h - 205), inset_width, 150)
    return main_box, inset_box


def _comparison_rows(width: int, height: int) -> tuple[Rect, Rect]:
    """Compute the two side-by-side or staggered comparison slots."""
    x, y, w, _ = _body_rect(width, height, "compare")
    if width < height:
        return (x, y + 62, w - 46, 290), (x + 46, y + 399, w - 46, 290)
    across = (w - 28) / 2
    return (x, y + 116, across, 320), (x + across + 28, y + 116, across, 320)


def _separate(main: Rect, inset: Rect) -> bool:
    x, y, w, h = main
    a, b, m, n = inset
    return x + w <= a or a + m <= x or y + h <= b or b + n <= y


def _paired_picture(edit: Edit, source: Source, name: str, main: Rect, inset: Rect, take: Take,
                    *, reveal: bool = False) -> None:
    """Add complementary screen context outside the primary image's bounds."""
    if not _separate(main, inset):
        raise SystemExit(f"The {name} insert repeats part of its primary workspace crop")
    main_box, inset_box = _paired_boxes(edit.width, edit.height, name)
    edit.picture(source, take, main_box, crop=main, reveal=reveal)
    edit.picture(source, take, inset_box, crop=inset, track="V3", reveal=reveal)


def _comparison(edit: Edit, source: Source, regions: dict[str, Any], extent: tuple[float, float],
                take: Take, *, dpr: float = 1.0) -> None:
    """Show matched source frames from the two relevant manuscript versions."""
    rows = _comparison_rows(edit.width, edit.height)
    max_scale = MAX_CSS_SCALE / dpr
    for key, label, slot, track in zip(("current", "draft"), ("Saved draft", "Draft to review"),
                                       rows, ("V2", "V3"), strict=True):
        crop = _crop(regions[key], dpr)
        left, top, width, height = slot
        scale = min(width / extent[0], height / extent[1], max_scale)
        left += (width - extent[0] * scale) / 2
        edit.picture(source, take, (left, top, crop[2] * scale, crop[3] * scale), crop=crop, track=track)
        edit.text(take.start / edit.fps, take.end / edit.fps, label, max(44, left), top - 14,
                  37 if edit.port else 32, VIOLET, track=5 if track == "V2" else 6,
                  band=(top - 58, top - 4))


def _take(segment: dict[str, Any], region: dict[str, Any], *, scene_frame: int, begin: int,
          end: int, destination_frames: int, rate: int) -> Take:
    # A cut belongs to the action. With compositor-synced anchors, incoming
    # footage needs at most 1 frame of settle buffer (0 frames for typing), and
    # outgoing freeze-holds are capped at <=2 frames to avoid mid-action stalls.
    recording_buffer = 0 if region.get("noBuffer") else 1
    stable_frame = math.ceil(float(region["sourceSeconds"]) * rate)
    if begin:
        stable_frame += recording_buffer
    source_start = max(begin, stable_frame)
    length = end - begin
    outgoing = 1 if end < destination_frames else 0
    hold_end = min(2, max(outgoing, source_start - begin + outgoing)) if end < destination_frames else 0
    moving = max(1, length - hold_end)
    if source_start + moving > segment["frames"]:
        raise SystemExit(f"The settled {segment['id']} picture extends beyond its native recording")
    return Take(scene_frame + begin, scene_frame + end, segment["startFrame"] + source_start, length - moving)


def compose(edit: Edit, root: Path, plan: dict[str, Any],
            footage: list[tuple[dict[str, Any], Path, Path]]) -> None:
    """Follow the recorded author journey from the evidence to the delivered reading copy."""
    port, rate = edit.port, edit.fps
    movie_sizes: dict[Path, tuple[int, int]] = {}
    for segment, movie, _ in footage:
        if movie not in movie_sizes:
            size = segment.get("sourceSize")
            movie_sizes[movie] = (int(size[0]), int(size[1])) if size else CSS_VIEWPORT
    movies = list(movie_sizes)
    artwork = root / ICON
    logo, *recordings = edit.import_sources(
        [artwork, *movies],
        [png_size(artwork), *(movie_sizes[movie] for movie in movies)],
    )
    sources = dict(zip(movies, recordings, strict=True))
    clips = {segment["id"]: (segment, sources[movie]) for segment, movie, _ in footage}

    cursor = 0
    for capture in plan["captures"]:
        name = capture["id"]
        duration = capture["duration"]
        stop = cursor + duration
        segment, source = clips[name]
        dpr = source.width / CSS_VIEWPORT[0]
        if source.height / CSS_VIEWPORT[1] != dpr:
            raise SystemExit(f"The {name} recording has a non-uniform scale factor: {source.width}x{source.height}")
        destination_frames = duration * rate
        if destination_frames > segment["frames"] or segment["actionEnd"] > duration:
            raise SystemExit(f"The {name} recording does not contain its complete action within the edit")

        heading_start = cursor
        if name == "passage":
            heading_start = plan["scenes"][0]["end"]
            edit.heading(cursor, heading_start, "WAREHOUSE 4", "What can Mara prove?", serif=True)
            edit.cut_frames.add(heading_start * rate)
        kicker, title, color = SCENE_HEADINGS[name]
        edit.heading(heading_start, stop, kicker, title, background=color,
                     align="right" if name in RIGHT_HEADINGS else "left", below=name in LOW_HEADINGS)
        # Keep the overall cue timing and cut around transient UI states.
        focus = {}
        for region in segment["focus"]:
            frame = round(float(region["seconds"]) * rate)
            if 0 <= frame < destination_frames:
                focus[frame] = region
        cuts = sorted(focus)
        if not cuts or cuts[0] != 0:
            raise SystemExit(f"The {name} recording has no opening focus region")
        panes = [_crop(pane, dpr) for region in focus.values() for pane in region.get("comparison", {}).values()]
        comparison_extent = (max((pane[2] for pane in panes), default=0), max((pane[3] for pane in panes), default=0))
        for begin, end in zip(cuts, [*cuts[1:], destination_frames], strict=True):
            region = focus[begin]
            take = _take(segment, region, scene_frame=cursor * rate, begin=begin, end=end,
                         destination_frames=destination_frames, rate=rate)
            if comparison := region.get("comparison"):
                _comparison(edit, source, comparison, comparison_extent, take, dpr=dpr)
            elif inset := region.get("inset"):
                _paired_picture(edit, source, name, _crop(region, dpr), _crop(inset, dpr), take,
                                reveal=region.get("reveal", False))
            else:
                edit.picture(source, take, _body(edit, name),
                             crop=_crop(region.get("portrait", region) if port else region, dpr),
                             reveal=region.get("reveal", False))
        cursor = stop

    if cursor >= plan["duration"]:
        raise SystemExit("The tour needs time for its final demo link")
    duration = plan["duration"]
    edit.cut_frames.add(cursor * rate)
    end_title = edit.heading(cursor, duration, "WAREHOUSE 4", "Read the example novel", serif=True, poster=True)
    edit.text(cursor, duration, "lixity.de", edit.left, 718 if port else 473,
              58 if port else 47, GOLD, clip=end_title)
    logo_size = round((54 if port else 40) * LOGO_SCALE)
    edit.picture(logo, Take(0, duration * rate),
                 (edit.left, (191 if port else 82) - logo_size / 2, logo_size, logo_size), track="V8")
    edit.add_chapters(plan)
    edit.verify_fonts()
    edit.verify_type_bounds()
    edit.name_tracks()
