#!/usr/bin/env python3
"""Manage offloaded rendered video binaries hosted on GitHub Releases.

Lightweight metadata (``README.md``, ``.vtt`` captions, ``.json`` timing plans,
still posters and ``docs/videos/manifest.json``) stay in Git. Heavy rendered
video binaries (``.mp4``, ``.webm``, ``.gif``) are stored as assets on a
dedicated GitHub Release tag (default: ``media-assets-v1``) and verified by
SHA-256 and byte length against ``docs/videos/manifest.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

try:
    from make_videos import PUBLIC_VIDEO_FILES
except ModuleNotFoundError:
    from scripts.make_videos import PUBLIC_VIDEO_FILES

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_SCHEMA_VERSION = "lixity-video-assets/1"
DEFAULT_REPOSITORY = "mfahsold/lixity"
DEFAULT_RELEASE_TAG = "media-assets-v1"
OFFLOADED_VIDEO_SUFFIXES = frozenset({".mp4", ".webm", ".gif"})
MANIFEST_RELATIVE_PATH = Path("docs/videos/manifest.json")

_REPOSITORY_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
_TAG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_ASSET_NAME_RE = re.compile(r"^[a-z0-9-]+\.(?:mp4|webm|gif)$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_USER_AGENT = "lixity-media-assets/1"


def offloaded_video_names() -> tuple[str, ...]:
    """Return the sorted public video filenames eligible for release-asset offloading."""
    return tuple(
        sorted(
            name
            for name in PUBLIC_VIDEO_FILES
            if Path(name).suffix.lower() in OFFLOADED_VIDEO_SUFFIXES
        )
    )


def _validate_repository(repository: str) -> str:
    if not isinstance(repository, str) or not _REPOSITORY_RE.fullmatch(repository):
        raise ValueError(f"Invalid GitHub repository identifier: {repository!r}")
    return repository


def _validate_tag(release_tag: str) -> str:
    if not isinstance(release_tag, str) or not _TAG_RE.fullmatch(release_tag):
        raise ValueError(f"Invalid GitHub release tag: {release_tag!r}")
    return release_tag


def _validate_asset_name(filename: str) -> str:
    if not isinstance(filename, str) or not _ASSET_NAME_RE.fullmatch(filename):
        raise ValueError(f"Invalid video asset filename: {filename!r}")
    return filename


def asset_download_url(repository: str, release_tag: str, filename: str) -> str:
    """Return the canonical HTTPS GitHub Release asset download URL."""
    repo = _validate_repository(repository)
    tag = _validate_tag(release_tag)
    name = _validate_asset_name(filename)
    return f"https://github.com/{repo}/releases/download/{tag}/{name}"


def _sha256_and_size(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def validate_manifest(data: Any) -> dict[str, Any]:
    """Validate a parsed ``docs/videos/manifest.json`` payload."""
    if not isinstance(data, dict):
        raise ValueError("Video asset manifest must be a JSON object")
    expected_keys = {"schema_version", "repository", "release_tag", "assets"}
    if set(data) != expected_keys:
        raise ValueError(f"Video asset manifest keys must be {sorted(expected_keys)}")
    if data["schema_version"] != MANIFEST_SCHEMA_VERSION:
        raise ValueError(f"Unsupported video asset manifest schema: {data['schema_version']!r}")
    _validate_repository(data["repository"])
    _validate_tag(data["release_tag"])
    assets = data["assets"]
    if not isinstance(assets, dict) or not assets:
        raise ValueError("Video asset manifest must contain a non-empty assets mapping")
    for name, entry in assets.items():
        _validate_asset_name(name)
        if not isinstance(entry, dict) or set(entry) != {"sha256", "byte_length"}:
            raise ValueError(f"Invalid manifest entry for {name}")
        sha256 = entry["sha256"]
        byte_length = entry["byte_length"]
        if not isinstance(sha256, str) or not _SHA256_RE.fullmatch(sha256):
            raise ValueError(f"Invalid sha256 in manifest entry for {name}")
        if type(byte_length) is not int or byte_length <= 0:
            raise ValueError(f"Invalid byte_length in manifest entry for {name}")
    return data


def load_manifest(root: Path = ROOT, *, required: bool = True) -> dict[str, Any] | None:
    """Load and validate ``docs/videos/manifest.json`` from ``root``."""
    manifest_path = root / MANIFEST_RELATIVE_PATH
    if manifest_path.is_symlink():
        raise ValueError("Symlink in video asset manifest")
    if not manifest_path.is_file():
        if required:
            raise FileNotFoundError(f"Missing video asset manifest: {manifest_path}")
        return None
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return validate_manifest(data)


def video_asset_sha256(root: Path, relative_docs_path: str) -> str:
    """Return the SHA-256 hex digest of a docs asset, falling back to the video manifest.

    When the file exists locally under ``root / "docs"``, its on-disk bytes are
    hashed so local ``make videos && make docs-sync`` workflows pick up new
    encodes immediately. When an offloaded video binary is absent from a fresh
    checkout, its recorded digest in ``docs/videos/manifest.json`` is used.
    """
    local_path = root / "docs" / relative_docs_path
    if local_path.is_file():
        digest, _ = _sha256_and_size(local_path)
        return digest
    if relative_docs_path.startswith("videos/"):
        filename = relative_docs_path.removeprefix("videos/")
        manifest = load_manifest(root, required=False)
        if manifest is not None and filename in manifest["assets"]:
            return str(manifest["assets"][filename]["sha256"])
    raise FileNotFoundError(f"Missing public media asset: docs/{relative_docs_path}")


def build_manifest(
    root: Path = ROOT,
    *,
    repository: str = DEFAULT_REPOSITORY,
    release_tag: str = DEFAULT_RELEASE_TAG,
) -> dict[str, Any]:
    """Compute a fresh video asset manifest from local ``docs/videos/`` binaries."""
    repo = _validate_repository(repository)
    tag = _validate_tag(release_tag)
    videos_dir = root / "docs" / "videos"
    assets: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for name in offloaded_video_names():
        path = videos_dir / name
        if path.is_symlink() or not path.is_file():
            missing.append(name)
            continue
        sha256, byte_length = _sha256_and_size(path)
        assets[name] = {"sha256": sha256, "byte_length": byte_length}
    if missing:
        raise FileNotFoundError(
            "Cannot build video asset manifest; missing local binaries: " + ", ".join(missing)
        )
    return validate_manifest(
        {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "repository": repo,
            "release_tag": tag,
            "assets": assets,
        }
    )


def write_manifest(
    root: Path = ROOT,
    *,
    repository: str = DEFAULT_REPOSITORY,
    release_tag: str = DEFAULT_RELEASE_TAG,
) -> Path:
    """Write ``docs/videos/manifest.json`` from local ``docs/videos/`` binaries."""
    manifest = build_manifest(root, repository=repository, release_tag=release_tag)
    manifest_path = root / MANIFEST_RELATIVE_PATH
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def _require_manifest(root: Path = ROOT) -> dict[str, Any]:
    manifest = load_manifest(root, required=True)
    if manifest is None:
        raise FileNotFoundError(f"Missing video asset manifest: {root / MANIFEST_RELATIVE_PATH}")
    return manifest


def check_manifest(root: Path = ROOT, *, require_local: bool = False) -> list[str]:
    """Verify manifest completeness and check any present local binaries against it."""
    errors: list[str] = []
    try:
        manifest = _require_manifest(root)
    except (OSError, ValueError) as exc:
        return [str(exc)]
    expected = set(offloaded_video_names())
    actual = set(manifest["assets"])
    errors.extend(
        f"Manifest is missing public video asset: {missing_entry}"
        for missing_entry in sorted(expected - actual)
    )
    errors.extend(
        f"Manifest lists non-public video asset: {extra_entry}"
        for extra_entry in sorted(actual - expected)
    )
    videos_dir = root / "docs" / "videos"
    for name, entry in sorted(manifest["assets"].items()):
        path = videos_dir / name
        if path.is_symlink():
            errors.append(f"Symlink in docs/videos/: {name}")
            continue
        if not path.is_file():
            if require_local:
                errors.append(f"Missing local video asset: docs/videos/{name}")
            continue
        sha256, byte_length = _sha256_and_size(path)
        if byte_length != entry["byte_length"] or sha256 != entry["sha256"]:
            errors.append(
                f"Local video asset differs from manifest: docs/videos/{name} "
                f"(expected {entry['sha256'][:12]} / {entry['byte_length']} bytes, "
                f"got {sha256[:12]} / {byte_length} bytes)"
            )
    return errors


def _default_urlopen(request: urllib.request.Request, timeout: int):
    if not request.full_url.startswith("https://"):
        raise ValueError(f"Refusing non-HTTPS URL: {request.full_url}")
    return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310 - HTTPS enforced above


def fetch_assets(
    root: Path = ROOT,
    *,
    verify_existing: bool = True,
    force: bool = False,
    timeout: int = 60,
    opener: Any = None,
) -> dict[str, int]:
    """Fetch missing or mismatched video binaries from GitHub Releases into ``docs/videos/``."""
    manifest = _require_manifest(root)
    videos_dir = root / "docs" / "videos"
    videos_dir.mkdir(parents=True, exist_ok=True)
    open_url = opener or _default_urlopen
    counts = {"downloaded": 0, "verified": 0, "skipped": 0}

    for name, entry in sorted(manifest["assets"].items()):
        target = videos_dir / name
        if target.is_symlink():
            raise ValueError(f"Refusing to overwrite symlink: {target}")
        if target.is_file() and not force:
            if verify_existing:
                sha256, byte_length = _sha256_and_size(target)
                if byte_length == entry["byte_length"] and sha256 == entry["sha256"]:
                    counts["verified"] += 1
                    continue
            else:
                counts["skipped"] += 1
                continue

        url = asset_download_url(manifest["repository"], manifest["release_tag"], name)
        request = urllib.request.Request(  # noqa: S310 - HTTPS enforced by asset_download_url
            url, headers={"User-Agent": _USER_AGENT}
        )
        digest = hashlib.sha256()
        byte_length = 0
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=videos_dir, prefix=f".{name}.", suffix=".part", delete=False
            ) as tmp:
                temp_path = Path(tmp.name)
                with open_url(request, timeout) as response:
                    status = getattr(response, "status", 200)
                    if status != 200:
                        raise ValueError(f"Unexpected HTTP {status} downloading {url}")
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        tmp.write(chunk)
                        digest.update(chunk)
                        byte_length += len(chunk)
            actual_sha256 = digest.hexdigest()
            if byte_length != entry["byte_length"] or actual_sha256 != entry["sha256"]:
                raise ValueError(
                    f"Downloaded {name} failed integrity verification "
                    f"(expected {entry['sha256'][:12]} / {entry['byte_length']} bytes, "
                    f"got {actual_sha256[:12]} / {byte_length} bytes)"
                )
            os.replace(temp_path, target)
            temp_path = None
            counts["downloaded"] += 1
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink(missing_ok=True)
    return counts


def verify_urls(
    root: Path = ROOT,
    *,
    timeout: int = 30,
    opener: Any = None,
) -> list[str]:
    """Verify every manifest asset URL is reachable on GitHub Releases."""
    manifest = _require_manifest(root)
    open_url = opener or _default_urlopen
    errors: list[str] = []
    for name, entry in sorted(manifest["assets"].items()):
        url = asset_download_url(manifest["repository"], manifest["release_tag"], name)
        request = urllib.request.Request(  # noqa: S310 - HTTPS enforced by asset_download_url
            url, method="HEAD", headers={"User-Agent": _USER_AGENT}
        )
        try:
            with open_url(request, timeout) as response:
                status = getattr(response, "status", 200)
                if status != 200:
                    errors.append(f"{name}: HTTP {status} ({url})")
                    continue
                content_length = response.headers.get("Content-Length") if response.headers else None
                if content_length is not None and int(content_length) != entry["byte_length"]:
                    errors.append(
                        f"{name}: Content-Length {content_length} != manifest {entry['byte_length']}"
                    )
        except urllib.error.HTTPError as exc:
            errors.append(f"{name}: HTTP {exc.code} ({url})")
        except (OSError, ValueError) as exc:
            errors.append(f"{name}: {exc}")
    return errors


def _gh_command(args: list[str]) -> list[str]:
    gh = shutil.which("gh")
    if not gh:
        raise FileNotFoundError("GitHub CLI ('gh') is required on PATH to upload media assets")
    return [gh, *args]


def _gh_env() -> dict[str, str]:
    env = dict(os.environ)
    for var in ("GH_TOKEN", "GITHUB_TOKEN", "GIT_ASKPASS", "SSH_ASKPASS"):
        env.pop(var, None)
    return env


def upload_assets(
    root: Path = ROOT,
    *,
    dry_run: bool = False,
    verify: bool = True,
    refresh_manifest: bool = True,
) -> list[str]:
    """Upload local video binaries to the manifest's GitHub Release tag."""
    if refresh_manifest and not dry_run:
        write_manifest(root)
    errors = check_manifest(root, require_local=True)
    if errors:
        raise ValueError("Cannot upload media assets:\n- " + "\n- ".join(errors))
    manifest = _require_manifest(root)
    repo = manifest["repository"]
    tag = manifest["release_tag"]
    videos_dir = root / "docs" / "videos"
    files = [str(videos_dir / name) for name in sorted(manifest["assets"])]
    urls = [asset_download_url(repo, tag, name) for name in sorted(manifest["assets"])]
    if dry_run:
        return urls

    env = _gh_env()
    view_cmd = _gh_command(["release", "view", tag, "--repo", repo, "--json", "isDraft"])
    view = subprocess.run(view_cmd, env=env, capture_output=True, text=True, check=False)  # noqa: S603
    if view.returncode != 0:
        create_cmd = _gh_command(
            [
                "release",
                "create",
                tag,
                *files,
                "--repo",
                repo,
                "--title",
                f"Public Website Media Assets ({tag})",
                "--notes",
                "Rendered website and guide video binaries referenced by docs/videos/manifest.json.",
                "--draft",
                "--latest=false",
            ]
        )
        subprocess.run(create_cmd, env=env, check=True)  # noqa: S603
        publish_cmd = _gh_command(["release", "edit", tag, "--repo", repo, "--draft=false", "--latest=false"])
        subprocess.run(publish_cmd, env=env, check=True)  # noqa: S603
    else:
        release_info = json.loads(view.stdout or "{}")
        if not release_info.get("isDraft", False):
            raise ValueError(
                f"Release {tag!r} in {repo} is already published (immutable). "
                "Bump DEFAULT_RELEASE_TAG / docs/videos/manifest.json (e.g. media-assets-v2) for new video binaries."
            )
        upload_cmd = _gh_command(["release", "upload", tag, "--repo", repo, "--clobber", *files])
        subprocess.run(upload_cmd, env=env, check=True)  # noqa: S603
        publish_cmd = _gh_command(["release", "edit", tag, "--repo", repo, "--draft=false", "--latest=false"])
        subprocess.run(publish_cmd, env=env, check=True)  # noqa: S603

    if verify:
        url_errors = verify_urls(root)
        if url_errors:
            raise ValueError("Uploaded asset URL verification failed:\n- " + "\n- ".join(url_errors))
    return urls


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository checkout root.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    manifest_cmd = subparsers.add_parser("manifest", help="Generate or validate docs/videos/manifest.json.")
    manifest_cmd.add_argument("--check", action="store_true", help="Validate manifest without modifying it.")
    manifest_cmd.add_argument(
        "--require-local", action="store_true", help="Fail if any manifest asset is missing locally."
    )

    fetch_cmd = subparsers.add_parser("fetch", help="Download missing video binaries from GitHub Releases.")
    fetch_cmd.add_argument(
        "--verify", action="store_true", help="Verify SHA-256 of existing local files and re-fetch on mismatch."
    )
    fetch_cmd.add_argument("--force", action="store_true", help="Re-download all manifest assets.")

    subparsers.add_parser("verify-urls", help="Check that all manifest release asset URLs return HTTP 200.")

    upload_cmd = subparsers.add_parser("upload", help="Upload local video binaries to GitHub Releases.")
    upload_cmd.add_argument("--dry-run", action="store_true", help="Print target asset URLs without uploading.")
    upload_cmd.add_argument("--no-verify", action="store_true", help="Skip HTTP URL verification after upload.")
    upload_cmd.add_argument(
        "--no-refresh-manifest", action="store_true", help="Do not rewrite docs/videos/manifest.json before upload."
    )

    args = parser.parse_args(argv)
    root = args.root.resolve()

    if args.command == "manifest":
        if args.check:
            errors = check_manifest(root, require_local=args.require_local)
            if errors:
                for err in errors:
                    print(f"ERROR: {err}", file=sys.stderr)
                return 1
            print("Video asset manifest is valid.")
            return 0
        manifest_path = write_manifest(root)
        print(f"Wrote {manifest_path}")
        return 0

    if args.command == "fetch":
        counts = fetch_assets(root, verify_existing=args.verify, force=args.force)
        print(
            f"Video assets ready: {counts['downloaded']} downloaded, "
            f"{counts['verified']} verified locally, {counts['skipped']} skipped."
        )
        return 0

    if args.command == "verify-urls":
        errors = verify_urls(root)
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print("All video release asset URLs are reachable and match manifest byte lengths.")
        return 0

    if args.command == "upload":
        urls = upload_assets(
            root,
            dry_run=args.dry_run,
            verify=not args.no_verify,
            refresh_manifest=not args.no_refresh_manifest,
        )
        prefix = "Would upload" if args.dry_run else "Uploaded and verified"
        print(f"{prefix} {len(urls)} video assets:")
        for url in urls:
            print(f"  {url}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
