#!/usr/bin/env python3
"""Stage public product documentation without publishing the entire docs tree.

The output mirrors the published GitHub Pages layout: ``docs/<name>`` is
flattened to ``/<name>``. A relative link inside the published documentation
therefore resolves only if its target is also published, which is why nothing
outside ``docs/`` is staged except the canonical packaged design-token and
component stylesheets. Use absolute repository URLs for repository documents.
``tests/test_documentation.py`` enforces the result against the
staged tree rather than the checkout, because a link can be correct in the
checkout and still break on the site.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    import desktop_downloads
    from build_guide_markdown import guide_markdown
    from build_llms_full import SOURCES as LLMS_FULL_SOURCES
    from build_llms_full import build_bundle as build_llms_full_bundle
    from build_public_site import HERO_RESPONSIVE_WIDTHS, LANGUAGES, page_path, tour_timing_path
    from make_videos import PUBLIC_VIDEO_FILES
    from media_assets import validate_manifest as validate_video_manifest
    from public_demos import (
        DEMOS,
        LEGACY_RESEARCH_PATH,
        SHARED_DEMO_ASSETS,
        SHARED_DEMO_MEDIA,
        PublicDemo,
    )
    from public_documents import LOCAL_ONLY_DIRECTORIES as LOCAL_ONLY_DIRECTORIES
    from public_documents import iter_public_paths
except ModuleNotFoundError:
    from scripts import desktop_downloads
    from scripts.build_guide_markdown import guide_markdown
    from scripts.build_llms_full import SOURCES as LLMS_FULL_SOURCES
    from scripts.build_llms_full import build_bundle as build_llms_full_bundle
    from scripts.build_public_site import (
        HERO_RESPONSIVE_WIDTHS,
        LANGUAGES,
        page_path,
        tour_timing_path,
    )
    from scripts.make_videos import PUBLIC_VIDEO_FILES
    from scripts.media_assets import validate_manifest as validate_video_manifest
    from scripts.public_demos import (
        DEMOS,
        LEGACY_RESEARCH_PATH,
        SHARED_DEMO_ASSETS,
        SHARED_DEMO_MEDIA,
        PublicDemo,
    )
    from scripts.public_documents import LOCAL_ONLY_DIRECTORIES as LOCAL_ONLY_DIRECTORIES
    from scripts.public_documents import iter_public_paths

CUSTOM_PAGES_BASE_URL = "https://lixity.de/"

#: Approved files inside ``docs/``, keyed by their path relative to it.
#:
#: The packaged design-token and component stylesheets come from outside ``docs/``.
#: Repository-root documents (README,
#: CONTRIBUTING, SECURITY, LICENSE, CHANGELOG) are written for browsing inside
#: the checkout, where ``docs/`` is a real subdirectory; flattening them onto the
#: site root would break every ``docs/...`` link they contain. The documentation
#: therefore references them by absolute repository URL instead, which resolves
#: correctly in both contexts.
DOCS_ROOT_FILES = {
    ".nojekyll",
    *(page_path(language) for language in LANGUAGES),
    "robots.txt",
    "sitemap.xml",
    "BingSiteAuth.xml",  # Public Bing ownership proof; preserve the downloaded bytes.
    "indexnow-key.txt",  # Public ownership proof, scoped by the deployed keyLocation.
    "favicon.ico",
    "manifest.webmanifest",
    "llms.txt",
    desktop_downloads.CATALOG.name,
    "README.md",
    "ASSETS.md",
    "WORKSPACE.md",
    "PRODUCT.md",
    "PROJECT_BACKUP.md",
    "AUDIO.md",
    "AGENTS.md",
    "AGENT_HTTP.md",
    "AGENT_AUDIO.md",
    "ARCHITECTURE.md",
    "WORKSPACE_ARCHITECTURE.md",
    "RESEARCH_ARCHITECTURE.md",
    "AUDIO_ARCHITECTURE.md",
    "MANUSCRIPT_EDITING_RFC.md",
    "RUST_EVALUATION_RFC.md",
    "FRONTEND_SIMPLIFICATION_RFC.md",
    "INSTALLATION.md",
    "LICENSING.md",
    "FUNDING.md",
    "LOCALIZATION.md",
    "METHODS.md",
    "NARRATIVE_CONTEXT.md",
    "ONBOARDING.md",
    "STABILITY.md",
    "USAGE.md",
    "sandbox/index.html",
    # The former /de/ shortcut redirects to the canonical localized homepage.
    "de/index.html",
    "assets/research/sources.json",
    "assets/analytics.json",
    "assets/research/hamburg-free-port-1900.jpg",
    "assets/research/hamburg-harbour-1890-1900.jpg",
    *("videos/" + name for name in PUBLIC_VIDEO_FILES),
}

#: Approved subtrees, keyed by their first path segment.
PUBLIC_TREES = {
    "assets": {".css", ".js", ".svg", ".png", ".webp", ".woff2"},
    "blog": {".html", ".xml"},
    "guides": {".html", ".md"},
    "screenshots": {".png", ".webp", ".md"},
    "releases": {".md"},
    "examples": {".html", ".pdf", ".md"},
    "research": {".md", ".json", ".txt"},
}
DEMO_READER_AUDIO_CHAPTERS = DEMOS['en'].reader_audio_chapters


def screenshot_manifest(source: Path, *, allow_missing: bool = False) -> list[dict[str, str]]:
    """Read the single reviewed image inventory used by capture and publication."""
    if (source / "screenshots").is_symlink():
        raise ValueError("Symlink in screenshot directory")
    path = source / "screenshots/manifest.json"
    if not path.exists():
        if (source / "screenshots").exists():
            raise ValueError("Screenshots require a reviewed manifest")
        return []
    if path.is_symlink():
        raise ValueError("Symlink in screenshot manifest")
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or set(data) != {"schema_version", "images"}
            or data["schema_version"] != "lixity-screenshot-catalog/1"
            or not isinstance(data["images"], list) or not data["images"]):
        raise ValueError("Invalid screenshot manifest")
    fields = {"file", "role", "question", "alt", "caption", "destination"}
    names = set()
    for item in data["images"]:
        if (not isinstance(item, dict)
                or set(item) - {"locales"} != fields
                or any(not isinstance(value, str) or not value.strip() for value in item.values())
                or ("locales" in item and item["locales"] not in ({"all"} | (DEMOS.keys() - {"en"})))
                or not re.fullmatch(r"[a-z0-9-]+\.(?:png|webp)", item["file"])
                or item["file"] in names
                or item["role"] not in {"lead", "support", "guide", "reference"}
                or item["destination"].startswith(("/", "."))
                or ":" in item["destination"] or ".." in item["destination"].split("/")):
            raise ValueError("Invalid screenshot entry")
        image = path.parent / item["file"]
        if image.is_symlink() or (not image.is_file() and (not allow_missing or image.exists())):
            raise ValueError("Missing reviewed screenshot")
        names.add(item["file"])
    return data["images"]


def localized_screenshot_jobs(screenshots: list[dict[str, str]]) -> list[tuple[str, str, str]]:
    """Expand each reviewed still into (language, base filename, localized filename)."""
    jobs = []
    for item in screenshots:
        locales = item.get("locales")
        if locales is None:
            continue
        filename = item["file"]
        languages = tuple(lang for lang in DEMOS if lang != "en") if locales == "all" else (locales,)
        jobs.extend((lang, filename, DEMOS[lang].screenshot_filename(filename)) for lang in languages)
    return jobs


def _demo_bundle_files(source: Path, demo: PublicDemo, *, mode: str | None = None) -> dict[str, Path]:
    """Select the reviewed website inventory, never a whole demo subtree."""
    directory = demo.directory if mode is None else f'{demo.directory}/{mode}'
    entrypoint = 'report.html' if mode is None else 'index.html'
    manifest = source / directory / "manifest.json"
    if (source / directory).is_symlink() or manifest.is_symlink():
        raise ValueError("Symlink in public demo bundle")
    if not manifest.exists():
        if (source / directory / entrypoint).exists():
            raise ValueError(f'Missing reviewed manifest for {directory}/{entrypoint}')
        return {}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    version = data.get("schema_version") if isinstance(data, dict) else None
    approved_analysis = (mode == "reader" and version in {"lixity-read-only-site/2", "lixity-read-only-site/3"}
                         and isinstance(data.get("publication"), dict)
                         and data["publication"].get("analysis_sections") == ["chapters"])
    if (not isinstance(data, dict) or not (version == "lixity-read-only-site/1" or approved_analysis)
            or data.get("entrypoint") != entrypoint or not isinstance(data.get("files"), dict)
            or entrypoint not in data["files"]):
        raise ValueError("The public demo requires a reviewed website manifest")
    if approved_analysis and "analysis.html" not in data["files"]:
        raise ValueError("The reviewed reader analysis page is missing")
    audio_assets = set()
    if version == "lixity-read-only-site/3":
        audio = data.get("audio")
        chapters = demo.reader_audio_chapters
        if (not approved_analysis or not isinstance(audio, dict)
                or not chapters
                or audio.get("schema_version") != "lixity-reader-audio/1"
                or audio.get("source_sha256") != data.get("manuscript", {}).get("source_sha256")
                or not isinstance(audio.get("tracks"), list)
                or len(audio["tracks"]) != len(chapters)):
            raise ValueError("The reader demo requires its reviewed chapter audio scope")
        for chapter, track in zip(chapters, audio["tracks"], strict=True):
            if (not isinstance(track, dict) or type(track.get("chapter")) is not int
                    or track["chapter"] != chapter or track.get("origin") != "imported"
                    or not isinstance(track.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", track["sha256"])
                    or track.get("file") not in {
                        f"assets/audio/{track['sha256']}.wav",
                        f"assets/audio/{track['sha256']}.m4a",
                    }
                    or data["files"].get(track["file"]) != {"sha256": track["sha256"], "byte_length": track.get("byte_length")}):
                raise ValueError("The reader demo audio does not match its reviewed file inventory")
            audio_assets.add(track["file"])
    if mode is not None and (data.get("mode") != mode
            or not isinstance(data.get("capabilities"), dict)
            or data["capabilities"].get("analysis") is not approved_analysis
            or data["capabilities"].get("research") is not False
            or data["capabilities"].get("automatic_external_requests") is not False):
        raise ValueError("Reader examples require their reviewed publication mode and analysis scope")
    selected = {directory + "/manifest.json": manifest}
    for name, metadata in data["files"].items():
        notice = isinstance(name, str) and re.fullmatch(r"licenses/(?:Lixity-LICENSE|[A-Za-z0-9._-]+\.LICENSE)", name)
        shared_asset = isinstance(name, str) and name in SHARED_DEMO_ASSETS
        approved = isinstance(name, str) and (
            name == entrypoint
            or (mode is None and name in demo.report_downloads)
            or (mode is None and f'{directory}/{name}' == LEGACY_RESEARCH_PATH)
            or (approved_analysis and name == "analysis.html")
            or name in audio_assets
            or ((mode is not None or demo.publish_sources)
                and re.fullmatch(r"assets/sources/[0-9a-f]{64}\.(?:jpg|png|txt|pdf|mp4)", name))
            or notice
            or shared_asset
        )
        if not approved:
            raise ValueError("Unapproved public demo bundle member")
        path = source / ("demo" if (notice or shared_asset) else directory) / name
        canonical = SHARED_DEMO_MEDIA.get(name)
        if canonical is not None and not path.exists() and not path.is_symlink():
            path = source / canonical
        if any(parent.is_symlink() for parent in (path, *path.parents)
               if parent != source and parent.is_relative_to(source)):
            raise ValueError("Symlink in public demo bundle")
        if (not isinstance(metadata, dict) or type(metadata.get("byte_length")) is not int
                or not isinstance(metadata.get("sha256"), str) or not path.is_file()):
            raise ValueError("Missing or invalid public demo bundle member")
        content = path.read_bytes()
        if len(content) != metadata["byte_length"] or hashlib.sha256(content).hexdigest() != metadata["sha256"]:
            raise ValueError("Public demo bundle member changed; regenerate its checksum inventory")
        staged_name = ("demo/" + name) if shared_asset else (directory + "/" + name)
        selected[staged_name] = path
    return selected


def normalize_pages_base_url(base_url: str) -> str:
    """Require the canonical HTTPS base, with or without a terminal slash."""
    normalized = base_url if base_url.endswith("/") else base_url + "/"
    if normalized != CUSTOM_PAGES_BASE_URL:
        raise ValueError("Pages base URL must be a supported public site")
    return normalized


def _canonical_assets_dir(source: Path, checkout_root: Path | None) -> tuple[Path, Path]:
    """Resolve the checkout root and canonical UI asset directory for a docs source."""
    if checkout_root is not None:
        resolved_root = checkout_root.resolve()
        return resolved_root, resolved_root / "src/lixity/ui/assets"
    candidate_root = source.resolve().parent
    candidate_assets = candidate_root / "src/lixity/ui/assets"
    if (
        candidate_assets.exists()
        or candidate_assets.is_symlink()
        or (candidate_root / "src/lixity").exists()
        or (candidate_root / "pyproject.toml").exists()
    ):
        return candidate_root, candidate_assets
    fallback_root = Path(__file__).resolve().parents[1]
    return fallback_root, fallback_root / "src/lixity/ui/assets"


def _stage_file(src: Path, dst: Path, *, link_mode: str = "copy") -> None:
    if link_mode == "hardlink":
        try:
            os.link(src, dst)
            return
        except OSError:
            pass
    shutil.copyfile(src, dst)


def _verify_required_videos(source: Path) -> None:
    """Require all offloaded video binaries in ``videos/manifest.json`` to exist and match."""
    manifest_path = source / "videos" / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Missing videos/manifest.json required to verify offloaded video assets")
    manifest = validate_video_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    for name, entry in sorted(manifest["assets"].items()):
        video_path = source / "videos" / name
        if video_path.is_symlink() or not video_path.is_file():
            raise ValueError(
                f"Missing offloaded video asset: videos/{name}. "
                "Run 'make videos-fetch' or 'python3 scripts/media_assets.py fetch' first."
            )
        content = video_path.read_bytes()
        if (
            len(content) != entry["byte_length"]
            or hashlib.sha256(content).hexdigest() != entry["sha256"]
        ):
            raise ValueError(
                f"Offloaded video asset videos/{name} does not match videos/manifest.json"
            )


def stage(
    source: Path,
    output: Path,
    *,
    base_url: str = CUSTOM_PAGES_BASE_URL,
    checkout_root: Path | None = None,
    link_mode: str = "copy",
    require_videos: bool = False,
) -> int:
    """Stage approved public paths and metadata for the selected deployment base."""
    if link_mode not in {"copy", "hardlink"}:
        raise ValueError(f"Unsupported link_mode: {link_mode}")
    normalize_pages_base_url(base_url)
    if source.is_symlink():
        raise ValueError("Symlink in documentation source root")
    if not source.is_dir():
        raise ValueError("Documentation source directory is missing")
    if checkout_root is not None:
        canonical_root = checkout_root.resolve()
        canonical_docs = canonical_root / "docs"
        if source.resolve() != canonical_docs or canonical_docs.is_symlink():
            raise ValueError("Documentation source must be the checkout's canonical docs directory")
    if output.resolve().is_relative_to(source.resolve()):
        raise ValueError("Pages output must be outside the documentation source")
    if require_videos:
        _verify_required_videos(source)
    screenshots = screenshot_manifest(source)
    screenshot_paths = {"screenshots/" + item["file"] for item in screenshots}
    for _, _, image in localized_screenshot_jobs(screenshots):
        relative = "screenshots/" + image
        candidate = source / relative
        if relative in screenshot_paths or candidate.is_symlink() or not candidate.is_file():
            raise ValueError(f"Missing or duplicate reviewed localized screenshot: {image}")
        screenshot_paths.add(relative)
    for reviewed in sorted(screenshot_paths):
        suffix = Path(reviewed).suffix
        if suffix not in {".png", ".webp"}:
            continue
        alternate = ".webp" if suffix == ".png" else ".png"
        companions = [Path(reviewed).with_suffix(alternate)]
        companions += [
            Path(reviewed).with_name(f"{Path(reviewed).stem}-{width}.webp")
            for width in HERO_RESPONSIVE_WIDTHS
        ]
        for companion_file in companions:
            companion = companion_file.as_posix()
            candidate = source / companion
            if candidate.is_symlink():
                raise ValueError(f"Symlink in screenshot derivative: {companion}")
            if candidate.is_file():
                screenshot_paths.add(companion)
    if screenshots:
        screenshot_paths.update({"screenshots/README.md", "screenshots/manifest.json"})
    # Only these deliberately reviewed publication directories are added;
    # a sibling folder or even its own manifest never grants publication.
    demo_files: dict[str, Path] = {}
    for demo in DEMOS.values():
        demo_files.update(_demo_bundle_files(source, demo))
        for mode in demo.publication_modes:
            demo_files.update(_demo_bundle_files(source, demo, mode=mode))
    selected: dict[str, Path] = {}
    resolved_root, assets = _canonical_assets_dir(source, checkout_root)
    tokens = assets / "design-tokens.css"
    components = assets / "components.css"
    for canonical in (tokens, components):
        if (
            any(
                parent.is_symlink()
                for parent in (canonical, *canonical.parents)
                if parent != resolved_root and parent.is_relative_to(resolved_root)
            )
            or not canonical.is_file()
        ):
            raise ValueError("Canonical design assets must be regular packaged files")
    for path in iter_public_paths(source):
        relative = path.relative_to(source)
        if relative.as_posix() in ("assets/design-tokens.css", "assets/components.css"):
            raise ValueError("Pages must use the packaged canonical design assets")
        if path.is_symlink():
            raise ValueError(f"Symlink in documentation source: {relative}")
        if not path.is_file():
            continue
        if relative.as_posix() == desktop_downloads.CATALOG.name:
            desktop_downloads.validate_catalog(json.loads(path.read_text(encoding="utf-8")))
        approved = relative.as_posix() in DOCS_ROOT_FILES or (
            len(relative.parts) > 1
            and not any(part.startswith(".") for part in relative.parts)
            and path.suffix in PUBLIC_TREES.get(relative.parts[0], set())
            and not (relative.parts[0] in {"blog", "guides"} and path.name.endswith(".html.md"))
        )
        if relative.parts[0] == "screenshots":
            approved = relative.as_posix() in screenshot_paths
        if relative.parts[0] == "demo":
            approved = relative.as_posix() == LEGACY_RESEARCH_PATH
        if approved:
            selected[relative.as_posix()] = path
    selected.update(demo_files)
    output.mkdir(parents=True, exist_ok=False)
    for relative_name, path in selected.items():
        target = output / relative_name
        target.parent.mkdir(parents=True, exist_ok=True)
        _stage_file(path, target, link_mode=link_mode)
    for canonical in (tokens, components):
        target = output / "assets" / canonical.name
        target.parent.mkdir(parents=True, exist_ok=True)
        _stage_file(canonical, target, link_mode=link_mode)
    extra = 2
    # Byte-identical fallback for a Search Console entry whose canonical path
    # stays stuck on a fetch failure; generated here so it cannot drift.
    sitemap = output / "sitemap.xml"
    if sitemap.is_file():
        _stage_file(sitemap, output / "sitemap-alt.xml", link_mode=link_mode)
        extra += 1
    extra += _stage_tour_vtt_tracks(source, output)
    extra += _stage_llms_full(source, output, resolved_root)
    extra += _stage_guide_markdown(source, output)
    return len(selected) + extra


def _stage_llms_full(source: Path, output: Path, resolved_root: Path) -> int:
    """Generate ``llms-full.txt`` directly into the staged site when ``llms.txt`` is present."""
    index_path = source / "llms.txt"
    if index_path.is_symlink():
        raise ValueError("Symlink in llms-full source: llms.txt")
    if not index_path.is_file():
        return 0
    for relative in LLMS_FULL_SOURCES:
        member = source / relative.relative_to("docs")
        if member.is_symlink():
            raise ValueError(f"Symlink in llms-full source: {relative.as_posix()}")
        if not member.is_file():
            raise ValueError(f"Missing llms-full source: {relative.as_posix()}")
    (output / "llms-full.txt").write_text(
        build_llms_full_bundle(root=resolved_root, docs_dir=source),
        encoding="utf-8",
    )
    return 1


def _stage_guide_markdown(source: Path, output: Path) -> int:
    """Generate ``<page>.html.md`` alternates for staged guide and blog HTML pages."""
    written = 0
    for section in ("guides", "blog"):
        directory = source / section
        if directory.is_symlink():
            raise ValueError(f"Symlink in {section} directory")
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.html")):
            if path.is_symlink():
                raise ValueError(f"Symlink in {section} source: {path.name}")
            if not path.is_file():
                continue
            target = output / section / f"{path.name}.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(guide_markdown(path), encoding="utf-8")
            written += 1
    return written


def _vtt_timestamp(seconds: int | float) -> str:
    total_ms = round(float(seconds) * 1000)
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def render_tour_vtt(timing: dict, locale: dict[str, str]) -> str:
    """Render a localized WebVTT caption track from the shared tour timing plan."""
    lines = ["WEBVTT", ""]
    for index, scene in enumerate(timing["scenes"], start=1):
        cue_text = locale["tour_" + scene["id"]].strip()
        lines.extend([
            str(index),
            f"{_vtt_timestamp(scene['start'])} --> {_vtt_timestamp(scene['end'])}",
            cue_text,
            "",
        ])
    return "\n".join(lines)


def _stage_tour_vtt_tracks(source: Path, output: Path) -> int:
    """Generate localized WebVTT tracks for the staged homepage product tour."""
    locales_dir = source / "locales"
    if not locales_dir.is_dir():
        return 0
    if locales_dir.is_symlink():
        raise ValueError("Symlink in product tour caption inputs")
    written = 0
    timelines = {}
    target_dir = output / "videos"
    target_dir.mkdir(parents=True, exist_ok=True)
    for language in LANGUAGES:
        locale_path = locales_dir / f"{language}.json"
        if not locale_path.is_file():
            continue
        if locale_path.is_symlink():
            raise ValueError(f"Symlink in locale file: {language}")
        timing_path = source / tour_timing_path(language)
        if timing_path.is_symlink():
            raise ValueError(f"Symlink in tour timing: {language}")
        if timing_path not in timelines:
            timelines[timing_path] = json.loads(timing_path.read_text(encoding="utf-8"))
        locale = json.loads(locale_path.read_text(encoding="utf-8"))
        (target_dir / f"product-tour-{language}.vtt").write_text(
            render_tour_vtt(timelines[timing_path], locale), encoding="utf-8",
        )
        written += 1
    return written


def _serve_preview(checkout_root: Path, base_url: str, port: int, *, link_mode: str = "hardlink") -> None:
    with TemporaryDirectory(prefix="lixity-pages-") as temporary:
        output = Path(temporary) / "site"
        count = stage(
            checkout_root / "docs", output,
            base_url=base_url, checkout_root=checkout_root, link_mode=link_mode,
        )
        handler = partial(SimpleHTTPRequestHandler, directory=str(output))
        with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
            print(f"Preview of {count} staged files at http://127.0.0.1:{server.server_port}/", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                return


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=Path(__file__).resolve().parents[1], type=Path,
                        help="Checkout root containing docs/ and src/lixity/ui/assets/.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="New directory for the publication files.")
    mode.add_argument("--serve", nargs="?", type=int, const=0, metavar="PORT",
                      help="Stage in a temporary directory and serve on loopback. Defaults to a free port.")
    parser.add_argument("--base-url", default=CUSTOM_PAGES_BASE_URL,
                        help="Public HTTPS base for the staged site.")
    parser.add_argument("--link-mode", choices=("copy", "hardlink"), default="copy",
                        help="File staging mode: copy (default, safe for upload/CI) or hardlink (fast local preview).")
    parser.add_argument("--require-videos", action="store_true",
                        help="Fail if any offloaded video binary in docs/videos/manifest.json is missing or mismatched.")
    args = parser.parse_args()
    checkout_root = args.root.resolve()
    if args.serve is not None:
        if not 0 <= args.serve <= 65535:
            parser.error("--serve expects a port between 0 and 65535")
        _serve_preview(checkout_root, args.base_url, args.serve, link_mode="hardlink")
        return
    count = stage(
        checkout_root / "docs",
        args.output,
        base_url=args.base_url,
        checkout_root=checkout_root,
        link_mode=args.link_mode,
        require_videos=args.require_videos,
    )
    print(f"Staged {count} public documentation files in {args.output}")


if __name__ == "__main__":
    main()
