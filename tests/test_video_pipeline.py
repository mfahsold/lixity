"""The homepage transcript and published video share one complete timeline."""

import base64
import copy
import hashlib
import json
import re
import shutil
import struct
import subprocess
from itertools import accumulate
from pathlib import Path

import pytest

from scripts import localized_social, make_videos, product_tour_edit, review_product_tour
from scripts.build_public_site import render_pages
from scripts.product_tour_edit import (
    CSS_VIEWPORT,
    MAX_CSS_SCALE,
    PORTRAIT_SAFE_Y,
    Edit,
    Source,
    Take,
    _comparison_rows,
    _paired_boxes,
    _take,
    inspect_cut_plan,
    prepare_project_path,
    prune_stale_tour_artifacts,
    rebuild_project,
    stage_project_review,
)
from scripts.public_demos import DEMOS, LOCALIZED_SOCIAL_DURATION

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
MEDIA_TOOLS = FFMPEG and FFPROBE
PUBLISHED_VIDEOS = Path(__file__).resolve().parents[1] / "docs" / "videos"
VALID_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_reframing_uses_settled_footage_and_keeps_the_cue_duration() -> None:
    segment = {"id": "reader", "startFrame": 1000, "frames": 225}
    assert _take(segment, {"sourceSeconds": 0}, scene_frame=1350, begin=0, end=29,
                 destination_frames=175, rate=25) == Take(1350, 1379, 1000, 1)
    assert _take(segment, {"sourceSeconds": 1.84}, scene_frame=1350, begin=29, end=175,
                 destination_frames=175, rate=25) == Take(1379, 1525, 1047, 0)
    comparison = {"id": "compare", "startFrame": 832, "frames": 300}
    assert _take(comparison, {"sourceSeconds": 3.061, "comparison": {"current": {}}},
                 scene_frame=650, begin=75, end=133, destination_frames=250, rate=25) == Take(725, 783, 910, 2)
    assert _take(comparison, {"sourceSeconds": 3.0, "noBuffer": True, "comparison": {"current": {}}},
                 scene_frame=650, begin=75, end=133, destination_frames=250, rate=25) == Take(725, 783, 907, 1)


def test_all_homepage_transcripts_follow_the_full_tour() -> None:
    english_plan = make_videos._tour_plan()
    localized_plan = json.loads((PUBLISHED_VIDEOS / "product-tour-localized-timing.json").read_text(encoding="utf-8"))
    for name, page in render_pages().items():
        plan = english_plan if name == "index.html" else localized_plan
        starts = [int(value) for value in re.findall(r'<li data-start="(\d+)">', page)]
        assert starts == [scene["start"] for scene in plan["scenes"]], name
        title = re.search(r'<video id="product-tour"[^>]+aria-label="([^"]+)"', page)
        assert title and str(plan["duration"]) in title.group(1), name


def test_localized_social_story_is_a_bounded_declarative_timeline() -> None:
    plan = json.loads((PUBLISHED_VIDEOS / "product-tour-localized-timing.json").read_text(encoding="utf-8"))
    cues = {cue["id"]: cue for cue in plan["scenes"]}
    beats = localized_social._story()
    assert [beat.id for beat in beats] == [
        "localized_passage", "localized_context", "localized_research",
    ]
    assert all(beat.layout in {"statement", "evidence-first"} for beat in beats)
    assert all(beat.tone in {"paper", "ink"} for beat in beats)
    cursor = 0
    for beat in beats:
        cue = cues[beat.id]
        assert cue["start"] + beat.source_offset < cue["end"]
        left, top, width, height = beat.box
        assert 28 <= left < left + width <= 1080 - 28
        assert PORTRAIT_SAFE_Y[0] <= top < top + height <= PORTRAIT_SAFE_Y[1]
        for language in make_videos.LOCALIZED_TOUR_LANGUAGES:
            x, y, across, down = beat.crop_for(language)
            assert 0 <= x < x + across <= CSS_VIEWPORT[0]
            assert 0 <= y < y + down <= CSS_VIEWPORT[1]
        cursor += beat.seconds
    assert cursor == 22
    assert cursor < LOCALIZED_SOCIAL_DURATION == 26


@pytest.mark.parametrize("language", make_videos.LOCALIZED_TOUR_LANGUAGES)
def test_localized_social_story_copy_exists_in_every_locale(language: str) -> None:
    locale = json.loads((PUBLISHED_VIDEOS.parent / "locales" / f"{language}.json").read_text(encoding="utf-8"))
    keys = {
        key for beat in localized_social._story()
        for key in (beat.title_key, beat.caption_key)
    } | {"demo_start_label", "scene_note"}
    assert all(isinstance(locale.get(key), str) and locale[key].strip() for key in keys)


def test_localized_social_story_locale_crops_fall_back_and_reject_invalid_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = json.loads(localized_social.STORY.read_text(encoding="utf-8"))
    story = tmp_path / "story.json"
    monkeypatch.setattr(localized_social, "STORY", story)

    override = copy.deepcopy(original)
    override["beats"][0]["crop_by_locale"] = {"fr": [1, 2, 300, 200]}
    story.write_text(json.dumps(override), encoding="utf-8")
    beat = localized_social._story()[0]
    assert beat.crop_for("fr") == (1, 2, 300, 200)
    assert beat.crop_for("de") == beat.crop_for("es") == beat.crop

    def rejects(mutator, message: str) -> None:
        data = copy.deepcopy(original)
        mutator(data)
        story.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(SystemExit, match=message):
            localized_social._story()

    rejects(lambda data: data["beats"][0]["crop_by_locale"].update(en=[1, 2, 10, 10]),
            "Unknown localized social locale")
    rejects(lambda data: data["beats"][0]["crop_by_locale"].update(fr=[1300, 800, 200, 150]),
            "leaves the 1440x900 tour master")
    rejects(lambda data: data["beats"][0].update(box=[20, 600, 920, 450]),
            "leaves the portrait safe frame")
    rejects(lambda data: data["beats"][1].update(id=data["beats"][0]["id"]),
            "distinct beats")
    rejects(lambda data: data["beats"][0].update(seconds=30),
            "leaves no room for its invitation")


def test_picture_zoom_cap_allows_reviewed_detail_without_changing_the_default() -> None:
    calls: list[tuple[tuple, dict]] = []
    edit = object.__new__(Edit)
    edit.width, edit.height, edit.port, edit.fps = 1080, 1920, True, 25
    edit.cut_frames, edit.hold_frames = set(), set()
    edit._place_picture = lambda *args, **kwargs: calls.append((args, kwargs))
    source = Source(1, *CSS_VIEWPORT)
    take = Take(0, 200, 0, 0)
    box = (80, 410, 920, 520)
    crop = (360, 374, 312, 171)

    edit.picture(source, take, box, crop=crop, track="V3")
    default_scale = calls[-1][0][5]["scale"]
    assert default_scale == pytest.approx(min(920 / 312, 520 / 171, MAX_CSS_SCALE) * 100)

    edit.picture(source, take, box, crop=crop, track="V3", zoom_cap=3.0)
    reviewed_scale = calls[-1][0][5]["scale"]
    assert reviewed_scale == pytest.approx(min(920 / 312, 520 / 171, 3.0) * 100)
    assert reviewed_scale > default_scale
    with pytest.raises(SystemExit, match="non-positive zoom cap"):
        edit.picture(source, take, box, crop=crop, zoom_cap=0)


@pytest.mark.skipif(not MEDIA_TOOLS, reason="ffmpeg and ffprobe are required for video validation")
@pytest.mark.parametrize("language", make_videos.LOCALIZED_TOUR_LANGUAGES)
def test_localized_tours_follow_their_timing_and_budget(language: str) -> None:
    plan = json.loads((PUBLISHED_VIDEOS / "product-tour-localized-timing.json").read_text(encoding="utf-8"))
    make_videos._verify_export(PUBLISHED_VIDEOS / f"product-tour-{language}.mp4", fps=plan["fps"],
                               frames=plan["duration"] * plan["fps"], width=1440, height=900)
    poster = PUBLISHED_VIDEOS / f"product-tour-{language}.webp"
    assert 0 < poster.stat().st_size <= 250_000
    assert poster.read_bytes()[8:12] == b"WEBP"


@pytest.mark.skipif(not MEDIA_TOOLS, reason="ffmpeg and ffprobe are required for video validation")
@pytest.mark.parametrize("language", make_videos.LOCALIZED_TOUR_LANGUAGES)
def test_localized_social_download_is_a_streamable_portrait(language: str) -> None:
    filename = DEMOS[language].portrait_social_filename
    assert filename in make_videos.PUBLIC_VIDEO_FILES
    path = PUBLISHED_VIDEOS / filename
    plan = json.loads((PUBLISHED_VIDEOS / "product-tour-localized-timing.json").read_text(encoding="utf-8"))
    make_videos._verify_export(path, fps=plan["fps"], frames=LOCALIZED_SOCIAL_DURATION * plan["fps"],
                               width=1080, height=1920)
    stream, _ = make_videos._video_info(path, count_frames=False)
    assert (stream["codec_name"], stream["pix_fmt"]) == ("h264", "yuv420p")
    data = path.read_bytes()
    assert 0 < data.index(b"moov") < data.index(b"mdat")


@pytest.fixture
def short_tour_recording(
    tmp_path: Path, monkeypatch,
) -> Path:
    raw = tmp_path / "raw"
    raw.mkdir()
    source = raw / "product-tour.webm"
    assert FFMPEG
    subprocess.run(  # noqa: S603 - fixed synthetic media fixture invocation
        [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=size=2880x1800:rate=25",
         "-t", "0.4", "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8",
         "-threads", "2", str(source)], check=True, timeout=30,
    )
    plan = make_videos._tour_plan()
    timing = {
        "schema_version": "lixity-product-tour-recording/5", "fps": plan["fps"], "duration": plan["duration"],
        "segments": [{"id": scene["id"], "theme": scene["theme"], "file": source.name, "startFrame": 2,
                      "frames": scene["record_duration"] * plan["fps"],
                      "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
                     for scene in plan["captures"]],
    }
    source.with_suffix(".json").write_text(json.dumps(timing), encoding="utf-8")
    monkeypatch.setattr(make_videos, "RAW_DIR", raw)
    monkeypatch.setattr(make_videos, "OUT_DIR", tmp_path / "output")
    monkeypatch.setattr(make_videos, "BASE_DIR", tmp_path)
    return source


@pytest.mark.skipif(not MEDIA_TOOLS, reason="ffmpeg and ffprobe are required for video validation")
def test_encoder_rejects_a_source_without_the_scene_duration_after_its_anchor(
    short_tour_recording: Path,
) -> None:
    assert short_tour_recording.is_file()
    with pytest.raises(SystemExit, match=r"needs .* frames"):
        make_videos.convert_product_tour()


@pytest.mark.skipif(not MEDIA_TOOLS, reason="ffmpeg and ffprobe are required for video validation")
def test_encoder_rejects_raw_bytes_changed_after_the_frame_anchor_was_measured(
    short_tour_recording: Path,
) -> None:
    with short_tour_recording.open("ab") as source:
        source.write(b"Changed after capture")
    with pytest.raises(SystemExit, match="source hash mismatch"):
        make_videos.convert_product_tour()


@pytest.mark.parametrize("first_gif_size", [3, 5])
def test_guide_retries_gif_only_when_over_budget(tmp_path: Path, monkeypatch, first_gif_size: int) -> None:
    source = tmp_path / "guide.webm"
    source.write_bytes(b"synthetic guide take")
    source.with_suffix(".json").write_text(json.dumps({
        "schema_version": "lixity-guide-recording/1", "file": source.name, "startFrame": 2,
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }), encoding="utf-8")
    output = tmp_path / "output"
    gif_filters: list[str] = []

    def fake_encode(command: list[str]) -> None:
        target = Path(command[-1])
        size = 3
        if target.suffix == ".gif":
            if not gif_filters:
                size = first_gif_size
            gif_filters.append(command[command.index("-vf") + 1])
        target.write_bytes(VALID_PNG if target.suffix == ".png" else b"x" * size)

    monkeypatch.setattr(make_videos, "BASE_DIR", tmp_path)
    monkeypatch.setattr(make_videos, "RAW_DIR", tmp_path)
    monkeypatch.setattr(make_videos, "OUT_DIR", output)
    monkeypatch.setattr(make_videos.shutil, "which", lambda name: name)
    monkeypatch.setattr(
        make_videos,
        "_video_info",
        lambda *_args, **_kwargs: ({"avg_frame_rate": "25/1", "nb_read_frames": "50"}, {"streams": [{"codec_type": "video"}]}),
    )
    monkeypatch.setattr(make_videos, "run", fake_encode)
    make_videos.convert("guide", "1", max_mp4=4, max_gif=4)

    assert (output / "guide.gif").stat().st_size == 3
    assert len(gif_filters) == (1 if first_gif_size <= 4 else 2)
    assert "paletteuse=dither=bayer" in gif_filters[0]
    if len(gif_filters) == 2:
        assert "max_colors=192" in gif_filters[1]
        assert "paletteuse=dither=none" in gif_filters[1]
    assert all("trim=start_frame=2,setpts=PTS-STARTPTS,fps=10,scale=800:" in filters for filters in gif_filters)


@pytest.mark.parametrize(("contents", "message"), [
    (b"arbitrary nonempty poster bytes", "Invalid PNG signature"),
    (VALID_PNG[:23], "Truncated PNG header"),
    (VALID_PNG[:12] + b"IDAT" + VALID_PNG[16:], "Invalid PNG IHDR header"),
    (VALID_PNG[:16] + struct.pack(">II", 0, 1) + VALID_PNG[24:], "Invalid PNG dimensions"),
    (VALID_PNG[:16] + struct.pack(">II", 2**31, 1) + VALID_PNG[24:], "Invalid PNG dimensions"),
])
def test_guide_poster_rejects_invalid_or_truncated_png(
    tmp_path: Path, monkeypatch, contents: bytes, message: str,
) -> None:
    poster = tmp_path / "guide.png"
    poster.write_bytes(contents)
    monkeypatch.setattr(
        make_videos, "_video_info",
        lambda _path: ({"avg_frame_rate": "25/1"}, {"streams": [{}]}),
    )
    with pytest.raises(SystemExit, match=message):
        make_videos._verify_guide_outputs(tmp_path / "guide.mp4", poster, fps=25)


def test_guide_poster_accepts_valid_png(tmp_path: Path, monkeypatch) -> None:
    poster = tmp_path / "guide.png"
    poster.write_bytes(VALID_PNG)
    monkeypatch.setattr(
        make_videos, "_video_info",
        lambda _path: ({"avg_frame_rate": "25/1"}, {"streams": [{}]}),
    )
    make_videos._verify_guide_outputs(tmp_path / "guide.mp4", poster, fps=25)


@pytest.mark.skipif(not MEDIA_TOOLS, reason="ffmpeg and ffprobe are required for video validation")
def test_export_validation_rejects_non_square_pixels(tmp_path: Path, monkeypatch) -> None:
    assert FFMPEG
    source = tmp_path / "stretched.mp4"
    subprocess.run(  # noqa: S603 - fixed synthetic media fixture invocation
        [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=size=160x100:rate=25",
         "-vf", "setsar=2", "-t", "0.4", "-c:v", "libx264", str(source)], check=True,
    )
    monkeypatch.setattr(make_videos, "BASE_DIR", tmp_path)
    with pytest.raises(SystemExit, match="unexpected geometry"):
        make_videos._verify_export(source, fps=25, frames=10, width=160, height=100)


@pytest.mark.parametrize("selection", ["portrait", "social"])
def test_partial_tour_refreshes_one_portrait_and_both_destinations(tmp_path: Path, monkeypatch, selection: str) -> None:
    master = make_videos.PORTRAIT_MASTER
    alias = make_videos.PORTRAIT_SOCIAL
    poster = make_videos.PORTRAIT_POSTER
    horizontal = make_videos.LANDSCAPE_SOCIAL
    output = tmp_path / "videos"
    output.mkdir()
    untouched = output / "product-tour.webm"
    untouched.write_bytes(b"untouched website landscape")
    for name in (master, alias, poster, horizontal):
        (output / name).write_bytes(b"old " + name.encode())
    source = tmp_path / make_videos.ICON
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(b"test artwork")
    recording = {"segments": []}
    (tmp_path / "product-tour.json").write_text(json.dumps(recording), encoding="utf-8")
    rendered = []

    class FakeEdit:
        def __init__(self, project, width, height, _fps):
            project.write_bytes(b"synthetic fcproj")
            rendered.append((width, height))

        def export_markers(self, path, plan):
            assert plan == make_videos._tour_plan()
            path.write_bytes(b"FilmCraft marker report")

        def render(self, frames, *, duration):
            assert duration == make_videos._tour_plan()["duration"]
            self.review_frames = [0, duration * 25 - 1]
            return frames / "frame%04d.png"

    monkeypatch.setattr(make_videos, "BASE_DIR", tmp_path)
    monkeypatch.setattr(make_videos, "OUT_DIR", output)
    monkeypatch.setattr(make_videos, "RAW_DIR", tmp_path)
    monkeypatch.setattr(make_videos, "_tour_recordings", lambda _plan: (recording, []))
    monkeypatch.setattr(make_videos, "Edit", FakeEdit)
    monkeypatch.setattr(make_videos, "compose", lambda *_args: None)
    monkeypatch.setattr(make_videos, "run", lambda command: Path(command[-1]).write_bytes(b"new " + Path(command[-1]).name.encode()))
    monkeypatch.setattr(make_videos, "_verify_export", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(make_videos.shutil, "which", lambda name: name)
    monkeypatch.setattr(make_videos, "_tour_tool_versions", lambda tools: dict.fromkeys(tools, "test version"))
    make_videos.convert_product_tour(selection)

    if selection == "social":
        assert sorted(rendered) == [(1080, 1920), (1600, 900)]
        assert (output / horizontal).read_bytes() == b"new " + horizontal.encode()
    else:
        assert rendered == [(1080, 1920)]
        assert (output / horizontal).read_bytes() == b"old " + horizontal.encode()
    assert untouched.read_bytes() == b"untouched website landscape"
    assert (output / alias).read_bytes() == b"new " + alias.encode()
    assert (output / master).read_bytes() == b"new " + master.encode()
    assert (output / poster).read_bytes() == b"new " + poster.encode()

    receipt_path, = (tmp_path / ".artifacts/filmcraft/warehouse-4-tour").glob("receipt-*.json")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    portrait_hash = hashlib.sha256((output / master).read_bytes()).hexdigest()
    assert receipt["outputs_sha256"][master] == portrait_hash
    assert receipt["outputs_sha256"][alias] != portrait_hash
    plan = make_videos._tour_plan()
    expected_frames = [0, plan["duration"] * plan["fps"] - 1]
    assert receipt["review_frames"][master] == expected_frames
    endings = list(accumulate((end - start) * plan["fps"] for start, end in plan["social_ranges"]))
    assert receipt["review_frames"][alias] == [
        0, *(frame for end in endings[:-1] for frame in (end - 1, end)), endings[-1] - 1,
    ]
    assert (horizontal in receipt["review_frames"]) == (selection == "social")
    marker_reports = receipt["filmcraft_marker_reports_sha256"]
    assert len(marker_reports) == len(rendered)
    assert all(hashlib.sha256((receipt_path.parent / name).read_bytes()).hexdigest() == digest
               for name, digest in marker_reports.items())
    assert receipt["selection"] == selection
    assert "product-tour-timing.json" in receipt["inputs_sha256"]


def test_prepare_project_path_preserves_projects_and_treats_locks_as_conflicts(tmp_path: Path) -> None:
    review = tmp_path / "warehouse-4-tour"
    review.mkdir()
    old_proj = review / "warehouse-4-1440x900.fcproj"
    old_proj.write_bytes(b"previous project")
    prepared = prepare_project_path(review, 1440, 900)
    assert prepared == old_proj
    assert old_proj.read_bytes() == b"previous project"

    old_lock = review / ".warehouse-4-1440x900.fcproj.lock"
    old_lock.write_bytes(b"active lock")
    with pytest.raises(SystemExit, match="locked by another process"):
        prepare_project_path(review, 1440, 900)
    assert old_proj.read_bytes() == b"previous project"
    assert old_lock.read_bytes() == b"active lock"


def test_prune_stale_tour_artifacts_retains_project_locks(tmp_path: Path) -> None:
    review = tmp_path / "warehouse-4-tour"
    review.mkdir()
    old_lock = review / ".warehouse-4-1440x900.fcproj.lock"
    stale_receipt = review / "receipt-abc12345.json"
    keep_receipt = review / "receipt-product-tour.json"
    stale_marker = review / "warehouse-4-1440x900-markers-abc12345.csv"
    keep_marker = review / "warehouse-4-1440x900-markers.csv"
    for path in (old_lock, stale_receipt, keep_receipt, stale_marker, keep_marker):
        path.write_text("x", encoding="utf-8")

    removed = prune_stale_tour_artifacts(
        review,
        keep_receipts={"receipt-product-tour.json"},
        keep_markers={"warehouse-4-1440x900-markers.csv"},
    )
    assert {path.name for path in removed} == {"receipt-abc12345.json", "warehouse-4-1440x900-markers-abc12345.csv"}
    assert old_lock.exists()
    assert keep_receipt.exists()
    assert keep_marker.exists()


@pytest.mark.parametrize("write_partial_project", [False, True])
def test_failed_project_rebuild_restores_the_verified_previous_project(
    tmp_path: Path, write_partial_project: bool,
) -> None:
    project = tmp_path / "warehouse-4-1440x900.fcproj"
    previous = b"complete previous project"
    project.write_bytes(previous)
    with pytest.raises(RuntimeError, match="synthetic rebuild failure"), rebuild_project(
        tmp_path, 1440, 900,
    ) as pending:
        assert pending == project
        assert not project.exists()
        if write_partial_project:
            pending.write_bytes(b"partial replacement")
        raise RuntimeError("synthetic rebuild failure")
    assert project.read_bytes() == previous
    assert not (tmp_path / ".warehouse-4-1440x900.fcproj.previous").exists()


def test_successful_project_rebuild_replaces_the_previous_project(tmp_path: Path) -> None:
    project = tmp_path / "warehouse-4-1440x900.fcproj"
    project.write_bytes(b"previous project")
    with rebuild_project(tmp_path, 1440, 900) as pending:
        pending.write_bytes(b"validated replacement")
    assert project.read_bytes() == b"validated replacement"
    assert not (tmp_path / ".warehouse-4-1440x900.fcproj.previous").exists()


def test_localized_review_refresh_is_isolated_from_a_prior_cli_lock(tmp_path: Path) -> None:
    review = tmp_path / "de"
    review.mkdir()
    project = review / "warehouse-4-1080x1920.fcproj"
    project.write_bytes(b"prior review")
    lock = project.with_name(f".{project.name}.lock")
    lock.touch()

    with stage_project_review(review, 1080, 1920) as pending:
        assert pending.parent.parent == review.parent
        assert project.read_bytes() == b"prior review"
        pending.write_bytes(b"complete build")
        pending.with_name("markers.csv").write_bytes(b"cut markers")
        pending.with_name("receipt.json").write_bytes(b"build receipt")
        cuts = pending.with_name(f"{pending.stem}-cuts")
        cuts.mkdir()
        (cuts / "frame-0000.png").write_bytes(VALID_PNG)

    assert project.read_bytes() == b"complete build"
    assert (review / "receipt.json").read_bytes() == b"build receipt"
    assert (review / cuts.name / "frame-0000.png").exists()
    assert lock.exists()


def test_localized_review_refuses_to_replace_a_project_with_a_live_lock(tmp_path: Path) -> None:
    lock = tmp_path / ".warehouse-4-1080x1920.fcproj.lock"
    with (
        product_tour_edit._review_project_lock(lock),
        pytest.raises(SystemExit, match="FilmCraft is saving"),
        product_tour_edit._review_project_lock(lock),
    ):
        pytest.fail("A concurrent FilmCraft save must retain the existing review")
    assert lock.is_file()


def test_inspect_cut_plan_enforces_2x_scale_cap_and_low_holds() -> None:
    plan = make_videos._tour_plan()
    footage = [
        (
            {
                "id": cap["id"],
                "startFrame": 100,
                "frames": cap["record_duration"] * plan["fps"],
                "sourceSize": (2880, 1800),
                "actionEnd": cap["duration"] - 2,
                "focus": [
                    {"seconds": 0, "sourceSeconds": 0, "x": 100, "y": 100, "width": 200, "height": 50},
                    {"seconds": 2.0, "sourceSeconds": 2.04, "x": 50, "y": 50, "width": 600, "height": 400},
                ],
            },
            Path("product-tour.webm"),
            Path("still.png"),
        )
        for cap in plan["captures"]
    ]
    rows = inspect_cut_plan(plan, footage, width=1440, height=900, fps=plan["fps"])
    assert len(rows) == 2 * len(plan["captures"])
    assert all(row["css_scale"] <= MAX_CSS_SCALE for row in rows)
    assert all(row["physical_scale"] <= 1.0 for row in rows)
    assert all(row["hold_frames"] <= 2 for row in rows)


def test_variant_build_targets_single_layout_and_honors_no_keep_projects(tmp_path: Path, monkeypatch) -> None:
    output = tmp_path / "videos"
    output.mkdir()
    source = tmp_path / make_videos.ICON
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(b"test artwork")
    recording = {"segments": []}
    (tmp_path / "product-tour.json").write_text(json.dumps(recording), encoding="utf-8")
    rendered: list[tuple[int, int]] = []

    class FakeEdit:
        def __init__(self, project: Path, width: int, height: int, _fps: int):
            self.project = project
            project.write_text("fcproj", encoding="utf-8")
            project.with_name(f"{project.stem}-cuts").mkdir(exist_ok=True)
            rendered.append((width, height))

        def export_markers(self, path: Path, _plan: dict) -> None:
            path.write_bytes(b"markers")

        def render(self, frames: Path, *, duration: int) -> Path:
            self.review_frames = [0, duration * 25 - 1]
            return frames / "frame%04d.png"

    monkeypatch.setattr(make_videos, "BASE_DIR", tmp_path)
    monkeypatch.setattr(make_videos, "OUT_DIR", output)
    monkeypatch.setattr(make_videos, "RAW_DIR", tmp_path)
    monkeypatch.setattr(make_videos, "_tour_recordings", lambda _plan: (recording, []))
    monkeypatch.setattr(make_videos, "Edit", FakeEdit)
    monkeypatch.setattr(make_videos, "compose", lambda *_args: None)
    monkeypatch.setattr(make_videos, "run", lambda command: Path(command[-1]).write_bytes(b"new"))
    monkeypatch.setattr(make_videos, "_verify_export", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(make_videos.shutil, "which", lambda name: name)
    monkeypatch.setattr(make_videos, "_tour_tool_versions", lambda tools: dict.fromkeys(tools, "test"))

    make_videos.convert_product_tour(variant="social-16x9", keep_projects=False)
    assert rendered == [(1600, 900)]
    assert (output / make_videos.LANDSCAPE_SOCIAL).is_file()
    assert not (output / make_videos.PORTRAIT_MASTER).exists()
    review = tmp_path / ".artifacts/filmcraft/warehouse-4-tour"
    assert not (review / "warehouse-4-1600x900.fcproj").exists()
    assert not (review / "warehouse-4-1600x900-cuts").exists()
    assert (review / "receipt-social-16x9.json").is_file()


@pytest.mark.parametrize("failure_stage", ["build", "validation"])
def test_failed_tour_rebuild_preserves_previous_project_even_without_keep_projects(
    tmp_path: Path, monkeypatch, failure_stage: str,
) -> None:
    output = tmp_path / "videos"
    output.mkdir()
    source = tmp_path / make_videos.ICON
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(b"test artwork")
    recording = {"segments": []}
    (tmp_path / "product-tour.json").write_text(json.dumps(recording), encoding="utf-8")
    review = tmp_path / ".artifacts/filmcraft/warehouse-4-tour"
    review.mkdir(parents=True)
    project = review / "warehouse-4-1600x900.fcproj"
    project.write_bytes(b"complete previous project")

    class FakeEdit:
        def __init__(self, pending: Path, _width: int, _height: int, _fps: int):
            pending.write_bytes(b"partial replacement" if failure_stage == "build" else b"replacement project")
            if failure_stage == "build":
                raise SystemExit("synthetic rebuild failure")

        def export_markers(self, path: Path, _plan: dict) -> None:
            path.write_bytes(b"markers")

        def render(self, frames: Path, *, duration: int) -> Path:
            self.review_frames = [0, duration * 25 - 1]
            return frames / "frame%04d.png"

    def verify_export(*_args, **_kwargs) -> None:
        if failure_stage == "validation":
            raise SystemExit("synthetic export validation failure")

    monkeypatch.setattr(make_videos, "BASE_DIR", tmp_path)
    monkeypatch.setattr(make_videos, "OUT_DIR", output)
    monkeypatch.setattr(make_videos, "RAW_DIR", tmp_path)
    monkeypatch.setattr(make_videos, "_tour_recordings", lambda _plan: (recording, []))
    monkeypatch.setattr(make_videos, "Edit", FakeEdit)
    monkeypatch.setattr(make_videos, "compose", lambda *_args: None)
    monkeypatch.setattr(make_videos, "run", lambda command: Path(command[-1]).write_bytes(b"encoded"))
    monkeypatch.setattr(make_videos, "_verify_export", verify_export)
    monkeypatch.setattr(make_videos.shutil, "which", lambda name: name)
    monkeypatch.setattr(make_videos, "_tour_tool_versions", lambda tools: dict.fromkeys(tools, "test"))

    message = "synthetic rebuild failure" if failure_stage == "build" else "synthetic export validation failure"
    with pytest.raises(SystemExit, match=message):
        make_videos.convert_product_tour(variant="social-16x9", keep_projects=False, max_workers=1)
    assert project.read_bytes() == b"complete previous project"
    assert not (review / ".warehouse-4-1600x900.fcproj.previous").exists()


@pytest.mark.skipif(not MEDIA_TOOLS, reason="ffmpeg and ffprobe are required for video validation")
@pytest.mark.parametrize(
    ("filename", "width", "height"),
    [("product-tour.mp4", 1440, 900), ("product-tour.webm", 1440, 900),
     ("product-tour-portrait.mp4", 1080, 1920),
     ("social-hook-16x9.mp4", 1600, 900), ("social-hook-9x16.mp4", 1080, 1920)],
)
def test_published_video_has_complete_constant_frame_timing_and_geometry(
    filename: str, width: int, height: int,
) -> None:
    plan = make_videos._tour_plan()
    path = PUBLISHED_VIDEOS / filename
    assert FFPROBE
    result = subprocess.run(  # noqa: S603 - fixed local published video validation
        [FFPROBE, "-v", "error", "-count_frames", "-show_streams", "-show_format",
         "-of", "json", str(path)], check=True, capture_output=True, text=True,
    )
    media = json.loads(result.stdout)
    video, *audio = media["streams"]
    if filename == "product-tour.mp4":
        assert [(stream["codec_type"], stream["codec_name"]) for stream in audio] == [("audio", "aac")]
        assert float(audio[0]["duration"]) == pytest.approx(float(video["duration"]), abs=1 / plan["fps"])
    else:
        assert not audio, "Silent tour variants must contain only video"
    assert video["codec_type"] == "video"
    assert video["codec_name"] == ("av1" if filename.endswith(".webm") else "h264")
    assert (video["width"], video["height"]) == (width, height)
    assert video["sample_aspect_ratio"] == "1:1"
    assert video["color_range"] == "tv"
    assert video["color_space"] == video["color_primaries"] == "bt709"
    assert video["color_transfer"] == "iec61966-2-1"
    assert video["avg_frame_rate"] == f'{plan["fps"]}/1'
    duration = make_videos.social_duration(plan) if filename.startswith("social-hook-") else plan["duration"]
    assert int(video["nb_read_frames"]) == duration * plan["fps"]
    assert float(media["format"]["duration"]) == pytest.approx(duration, abs=.002)
    assert int(media["format"]["size"]) <= make_videos.TOUR_VIDEO_LIMITS.get(filename, make_videos.DEFAULT_TOUR_VIDEO_LIMIT)


@pytest.mark.skipif(not MEDIA_TOOLS, reason="ffmpeg and ffprobe are required for video validation")
def test_voiceover_keeps_frames_after_narration_ends(tmp_path: Path) -> None:
    from lixity.speech import generate_silence_wav
    from scripts.voiceover_videos import mux_audio

    assert FFMPEG and FFPROBE
    source = tmp_path / "source.mp4"
    narration = tmp_path / "short-narration.wav"
    output = tmp_path / "voiced.mp4"
    narration.write_bytes(generate_silence_wav(0.25))
    subprocess.run(  # noqa: S603 - fixed synthetic test clip
        [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=s=64x64:r=25:d=2",
         "-c:v", "libx264", str(source)], check=True,
    )
    mux_audio(FFMPEG, source, narration, output)
    result = subprocess.run(  # noqa: S603 - fixed synthetic output validation
        [FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,duration,nb_frames",
         "-of", "json", str(output)], check=True, capture_output=True, text=True,
    )
    video, audio = json.loads(result.stdout)["streams"]
    assert video["codec_type"] == "video" and int(video["nb_frames"]) == 50
    assert audio["codec_type"] == "audio" and float(audio["duration"]) == pytest.approx(2, abs=1 / 25)


def test_inspect_cut_plan_matches_paired_and_comparison_boxes() -> None:
    plan = make_videos._tour_plan()
    footage = []
    for cap in plan["captures"]:
        if cap["id"] == "passage":
            focus = [
                {
                    "seconds": 0, "sourceSeconds": 0, "x": 0, "y": 0, "width": 700, "height": 500,
                    "inset": {"x": 800, "y": 0, "width": 300, "height": 120},
                },
            ]
        elif cap["id"] == "compare":
            focus = [
                {
                    "seconds": 0, "sourceSeconds": 0, "x": 0, "y": 0, "width": 1200, "height": 700,
                    "comparison": {
                        "current": {"x": 10, "y": 10, "width": 600, "height": 300},
                        "draft": {"x": 650, "y": 10, "width": 600, "height": 300},
                    },
                },
            ]
        else:
            focus = [{"seconds": 0, "sourceSeconds": 0, "x": 10, "y": 10, "width": 600, "height": 400}]
        footage.append((
            {
                "id": cap["id"], "startFrame": 10, "frames": cap["record_duration"] * plan["fps"],
                "sourceSize": (2880, 1800), "actionEnd": cap["duration"] - 2, "focus": focus,
            },
            Path("product-tour.webm"),
            Path("still.png"),
        ))
    rows = inspect_cut_plan(plan, footage, width=1440, height=900, fps=plan["fps"])
    by_shot = {row["shot"]: row for row in rows}
    main_box, _ = _paired_boxes(1440, 900, "passage")
    expected_inset_phys = min(main_box[2] / 1400, main_box[3] / 1000, MAX_CSS_SCALE / 2.0)
    assert by_shot["passage"]["physical_scale"] == round(expected_inset_phys, 2)

    row_box = _comparison_rows(1440, 900)[0]
    expected_cmp_phys = min(row_box[2] / 1200, row_box[3] / 600, MAX_CSS_SCALE / 2.0)
    assert by_shot["compare"]["physical_scale"] == round(expected_cmp_phys, 2)


def test_verify_type_bounds_detects_cross_clip_overlap_and_checks_wordmark(tmp_path: Path) -> None:
    edit = object.__new__(Edit)
    edit.path = tmp_path / "test.fcproj"
    edit.width, edit.height = 1440, 900
    edit.port = False
    edit.left = 76
    edit.fps = 25
    edit._queued = []
    edit.graphics = {1: (40.0, 130.0), 2: (90.0, 242.0)}
    edit.graphic_spans = {1: (0.0, 3.0), 2: (0.0, 3.0)}
    layers = {
        1: [{"text": "Lixity", "overflow": False, "quad": [(126, 70), (260, 70), (260, 115), (126, 115)]}],
        2: [{"text": "Overlap", "overflow": False, "quad": [(150, 100), (300, 100), (300, 150), (150, 150)]}],
    }
    edit.command = lambda _name, params, **_kwargs: {"layers": layers[params["clip"]]}  # type: ignore[method-assign]
    with pytest.raises(SystemExit, match="overlap across clips"):
        edit.verify_type_bounds()

    # Non-overlapping time spans in the same spatial slot must pass.
    edit.graphic_spans = {1: (0.0, 3.0), 2: (3.0, 10.0)}
    edit.verify_type_bounds()


def test_tour_recordings_deduplicates_hashing_and_skips_count_frames_on_inspect(tmp_path: Path, monkeypatch) -> None:
    plan = make_videos._tour_plan()
    movie = tmp_path / "product-tour.webm"
    movie.write_bytes(b"shared movie bytes")
    movie_hash = hashlib.sha256(movie.read_bytes()).hexdigest()
    segments = []
    for cap in plan["captures"]:
        still = tmp_path / f"{cap['id']}.png"
        still.write_bytes(cap["id"].encode())
        segments.append({
            "id": cap["id"], "theme": cap["theme"], "file": movie.name, "sha256": movie_hash,
            "startFrame": 10, "frames": cap["record_duration"] * plan["fps"],
            "actionEnd": cap["duration"] - 1.5, "still": still.name,
            "stillSha256": hashlib.sha256(still.read_bytes()).hexdigest(),
            "focus": [{"seconds": 0, "sourceSeconds": 0, "x": 0, "y": 0, "width": 400, "height": 300}],
        })
    (tmp_path / "product-tour.json").write_text(json.dumps({
        "schema_version": "lixity-product-tour-recording/5",
        "fps": plan["fps"], "duration": plan["duration"], "segments": segments,
    }), encoding="utf-8")
    monkeypatch.setattr(make_videos, "RAW_DIR", tmp_path)

    read_calls: list[str] = []
    real_read_source = make_videos._read_source

    def counting_read_source(filename: str, digest: str, base: Path) -> Path:
        read_calls.append(filename)
        return real_read_source(filename, digest, base)

    probe_flags: list[bool] = []
    monkeypatch.setattr(make_videos, "_read_source", counting_read_source)
    monkeypatch.setattr(
        make_videos,
        "_video_info",
        lambda _path, *, count_frames=True: (
            probe_flags.append(count_frames) or {"width": 2880, "height": 1800, "avg_frame_rate": "25/1"},
            {},
        ),
    )

    make_videos._tour_recordings(plan, probe_frames=False)
    assert read_calls.count(movie.name) == 1
    assert probe_flags == [False]


def test_review_product_tour_forwards_narrated_audio_mode_to_export_verification(
    tmp_path: Path, monkeypatch,
) -> None:
    videos = tmp_path / "videos"
    videos.mkdir()
    video = videos / "product-tour.mp4"
    video.write_bytes(b"synthetic narrated export")
    monkeypatch.setattr(review_product_tour, "BASE_DIR", tmp_path)
    monkeypatch.setattr(review_product_tour, "OUT_DIR", videos)
    monkeypatch.setattr(review_product_tour, "OUTPUT", tmp_path / "review")
    monkeypatch.setattr(review_product_tour, "_verify_receipt_inputs", lambda *_args: None)
    monkeypatch.setattr(review_product_tour, "_review_frames", lambda *_args: ([0, 49], "Synthetic samples"))
    monkeypatch.setattr(review_product_tour, "_check_uniform_frames", lambda *_args: None)

    def fake_decode(_ffmpeg, _video, frames, _width, work):
        paths = [work / f"frame-{frame:04d}.png" for frame in frames]
        for path in paths:
            path.write_bytes(VALID_PNG)
        return paths

    monkeypatch.setattr(review_product_tour, "_decode", fake_decode)
    monkeypatch.setattr(
        review_product_tour, "_contact_sheet",
        lambda _ffmpeg, _images, destination: destination.write_bytes(VALID_PNG),
    )
    verified = []
    monkeypatch.setattr(
        review_product_tour, "_verify_export",
        lambda path, **kwargs: verified.append((path, kwargs)),
    )
    receipt_path = tmp_path / "receipt-product-tour.json"
    receipt = {"outputs_sha256": {video.name: hashlib.sha256(video.read_bytes()).hexdigest()}}
    plan = {"fps": 25, "duration": 2, "scenes": [{"start": 0}, {"start": 1}], "audio_mode": "narrated"}

    review_product_tour._build("ffmpeg", review_product_tour.LAYOUTS["landscape"], [(receipt_path, receipt)], plan)

    assert verified == [(video, {
        "fps": 25, "frames": 50, "width": 1440, "height": 900, "audio_mode": "narrated",
    })]


def test_review_product_tour_includes_webm_verifies_all_inputs_and_flags_blank_frames(
    tmp_path: Path, monkeypatch,
) -> None:
    assert "landscape-webm" in review_product_tour.LAYOUTS
    assert review_product_tour.LAYOUTS["landscape-webm"].asset == "product-tour.webm"
    assert review_product_tour.LAYOUTS["landscape-webm"].output_name == "1440x900-webm"

    timing = tmp_path / "product-tour-timing.json"
    timing.write_text("{}", encoding="utf-8")
    edit_script = tmp_path / "product_tour_edit.py"
    edit_script.write_text("v1", encoding="utf-8")
    monkeypatch.setattr(
        review_product_tour,
        "_known_input_paths",
        lambda: {"product-tour-timing.json": timing, "product_tour_edit.py": edit_script},
    )
    receipt = {
        "inputs_sha256": {
            "product-tour-timing.json": hashlib.sha256(timing.read_bytes()).hexdigest(),
            "product_tour_edit.py": hashlib.sha256(b"different").hexdigest(),
        },
    }
    with pytest.raises(ValueError, match=r"product_tour_edit\.py changed"):
        review_product_tour._verify_receipt_inputs(receipt, tmp_path / "receipt-product-tour.json")

    if FFMPEG:
        blank = tmp_path / "frame-0000.png"
        subprocess.run(  # noqa: S603 - synthetic blank frame fixture
            [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=1",
             "-frames:v", "1", str(blank)],
            check=True,
        )
        with pytest.raises(ValueError, match="Blank or uniform frame detected"):
            review_product_tour._check_uniform_frames(FFMPEG, [blank], [0], "blank.mp4", tmp_path)


def test_audio_mode_seam_and_filmcraft_version_check(tmp_path: Path, monkeypatch) -> None:
    seen_new_seq: list[dict] = []
    monkeypatch.setattr(product_tour_edit, "require_filmcraft", lambda: "/usr/bin/filmcraft-cli")
    monkeypatch.setattr(
        Edit,
        "command",
        lambda self, name, params, **_kwargs: seen_new_seq.append(params) or {"path": str(tmp_path / "a.wav")},
    )
    silent_edit = Edit(tmp_path / "s.fcproj", 1440, 900, 25)
    assert seen_new_seq[-1]["audio"] == 0
    assert silent_edit.export_audio(tmp_path / "a.wav") is None

    narrated_edit = Edit(tmp_path / "n.fcproj", 1440, 900, 25, audio_mode="narrated")
    assert seen_new_seq[-1]["audio"] == 1
    assert narrated_edit.export_audio(tmp_path / "a.wav") == tmp_path / "a.wav"

    with pytest.raises(SystemExit, match="Unsupported tour audio mode"):
        Edit(tmp_path / "bad.fcproj", 1440, 900, 25, audio_mode="surround")

    # Verify require_filmcraft rejects older CLI versions.
    monkeypatch.undo()
    monkeypatch.setattr(product_tour_edit.shutil, "which", lambda _name: "/usr/bin/filmcraft-cli")
    monkeypatch.setattr(
        product_tour_edit.subprocess,
        "run",
        lambda *_args, **_kwargs: subprocess.CompletedProcess([], 0, stdout="filmcraft-cli 0.19.9\n", stderr=""),
    )
    with pytest.raises(SystemExit, match=r"0\.20\.1 or newer"):
        product_tour_edit.require_filmcraft()
