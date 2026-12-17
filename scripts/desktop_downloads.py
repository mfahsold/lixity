"""Record qualified public desktop releases and render reviewed download links."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop.scripts.qualify_desktop_release import (
    QUALIFICATION_FILE,
    load_candidate_artifacts,
    load_qualified_artifacts,
)
from desktop.scripts.verify_desktop_artifacts import (
    DESKTOP_CHECKSUMS,
    PUBLIC_INSTALLER_MANIFESTS,
    PUBLIC_RELEASE_TAG,
    public_installer_inventory,
)
from scripts.check_release import source_version

if TYPE_CHECKING:
    from desktop.scripts.verify_desktop_artifacts import DesktopArtifact

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/mfahsold/lixity"
RELEASES = f"{REPOSITORY}/releases"
TEST_BUILDS = f"{REPOSITORY}/blob/main/desktop/README.md#download-a-test-build"
TEST_WORKFLOW = f"{REPOSITORY}/actions/workflows/desktop-release.yml"
CATALOG = Path("docs/desktop-downloads.json")
TEST_BUILD = Path("docs/desktop-test-build.json")
GUIDE = Path("docs/guides/installation.html")
SCHEMA = "lixity-desktop-downloads/1"
TEST_BUILD_SCHEMA = "lixity-desktop-test-build/1"
CHECKSUMS = DESKTOP_CHECKSUMS
TAG = PUBLIC_RELEASE_TAG
PREVIEW_RELEASE_TAG = re.compile(r"desktop-preview-v[0-9]+\.[0-9]+\.[0-9]+(?:-[1-9][0-9]*)?")
SHA256 = re.compile(r"[0-9a-f]{64}")
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")
UTC_TIMESTAMP = "%Y-%m-%dT%H:%M:%SZ"
DOWNLOAD_BLOCK = re.compile(r"(<!-- desktop-downloads:start -->\n).*?(\n<!-- desktop-downloads:end -->)", re.S)

INSTALLER_LABELS = {
    ("aarch64-apple-darwin", "macos-dmg"): "Mac with Apple silicon",
    ("x86_64-apple-darwin", "macos-dmg"): "Mac with an Intel processor",
    ("x86_64-pc-windows-msvc", "windows-nsis"): "Windows Setup",
    ("x86_64-pc-windows-msvc", "windows-msi"): "Windows MSI",
    ("x86_64-unknown-linux-gnu", "linux-deb"): "Ubuntu and Debian",
    ("x86_64-unknown-linux-gnu", "linux-appimage"): "Linux AppImage",
}
GERMAN_INSTALLER_LABELS = {
    ("aarch64-apple-darwin", "macos-dmg"): "Mac mit Apple-Chip",
    ("x86_64-apple-darwin", "macos-dmg"): "Mac mit Intel-Prozessor",
    ("x86_64-pc-windows-msvc", "windows-nsis"): "Windows-Installationsprogramm",
    ("x86_64-pc-windows-msvc", "windows-msi"): "Windows MSI",
    ("x86_64-unknown-linux-gnu", "linux-deb"): "Ubuntu und Debian",
    ("x86_64-unknown-linux-gnu", "linux-appimage"): "Linux AppImage",
}
TEST_TARGETS = {
    "aarch64-apple-darwin": ("Mac with Apple silicon", "macos", "DMG disk image"),
    "x86_64-apple-darwin": ("Mac with an Intel processor", "macos", "DMG disk image"),
    "x86_64-pc-windows-msvc": ("Windows Installer", "windows", "Setup EXE"),
    "x86_64-unknown-linux-gnu": ("Linux Installer", "linux", "DEB or AppImage"),
}
TEST_ARTIFACT_NAMES = {
    "aarch64-apple-darwin": "Lixity-Desktop-Mac-Apple-Silicon",
    "x86_64-apple-darwin": "Lixity-Desktop-Mac-Intel",
    "x86_64-pc-windows-msvc": "Lixity-Desktop-Windows-64-bit",
    "x86_64-unknown-linux-gnu": "Lixity-Desktop-Linux-64-bit",
}
TEST_BUNDLE_ARTIFACT_NAME = "lixity-desktop-test-bundle"
PLATFORMS = {
    "macos": ("Mac", "macOS 12 or later"),
    "windows": ("Windows", "64-bit Intel or AMD PCs"),
    "linux": ("Linux", "64-bit Intel or AMD PCs"),
}


def validate_catalog(catalog: dict[str, Any]) -> None:
    if (not isinstance(catalog, dict) or set(catalog) != {"schema_version", "tag", "installers"}
            or catalog["schema_version"] != SCHEMA):
        raise ValueError("Invalid desktop download catalog")
    tag, installers = catalog["tag"], catalog["installers"]
    if not isinstance(installers, list):
        raise ValueError("Expected an installer list")
    if tag is None and not installers:
        return
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        raise ValueError("Expected a stable desktop release tag")
    expected = public_installer_inventory(tag)
    names: set[str] = set()
    for asset in installers:
        if (not isinstance(asset, dict) or set(asset) != {"target", "kind", "filename", "bytes", "sha256"}
                or any(not isinstance(asset[key], str) for key in ("target", "kind", "filename", "sha256"))):
            raise ValueError("Invalid desktop installer entry")
        pair = (asset["target"], asset["kind"])
        filename = asset["filename"]
        if (expected.get(filename) != pair or filename in names
                or type(asset["bytes"]) is not int or asset["bytes"] <= 0
                or not SHA256.fullmatch(asset["sha256"])):
            raise ValueError(f"Invalid or duplicate desktop installer: {filename}")
        names.add(filename)
    if names != expected.keys():
        raise ValueError("A public desktop catalog requires all qualified installer variants")


def _release_assets(release: dict[str, Any]) -> dict[str, dict[str, Any]]:
    entries = release.get("assets")
    if not isinstance(entries, list):
        raise ValueError("Expected a public release asset list")
    public: dict[str, dict[str, Any]] = {}
    for entry in entries:
        name = entry.get("name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or name in public:
            raise ValueError("Invalid or duplicate public release asset")
        public[name] = entry
    return public


def _verify_release_asset(
    assets: dict[str, dict[str, Any]], tag: str, name: str, size: int, digest: str,
    *, label: str = "Public release asset",
) -> None:
    asset = assets.get(name, {})
    if (asset.get("browser_download_url") != f"{RELEASES}/download/{tag}/{name}"
            or asset.get("state") != "uploaded" or asset.get("digest") != f"sha256:{digest}"
            or asset.get("size") != size):
        raise ValueError(f"{label} differs from verified file: {name}")


def record_catalog(
    release: dict[str, Any], artifacts: Iterable[DesktopArtifact], checksums: bytes, qualification: bytes,
) -> dict[str, Any]:
    """Approve exact installer bytes attached to the selected public GitHub release."""
    tag = release.get("tag_name")
    if (not isinstance(tag, str) or not TAG.fullmatch(tag)
            or release.get("html_url") != f"{RELEASES}/tag/{tag}"
            or release.get("draft") is not False or release.get("prerelease") is not False
            or release.get("immutable") is not True
            or not release.get("published_at")):
        raise ValueError("Expected a public stable Lixity GitHub release")
    public = _release_assets(release)

    def verify_asset(name: str, size: int, digest: str) -> None:
        _verify_release_asset(public, tag, name, size, digest)

    installers = []
    for artifact in artifacts:
        verify_asset(artifact.filename, artifact.size, artifact.sha256)
        installers.append({"target": artifact.target, "kind": artifact.kind, "filename": artifact.filename,
                           "bytes": artifact.size, "sha256": artifact.sha256})
    catalog = {"schema_version": SCHEMA, "tag": tag, "installers": installers}
    validate_catalog(catalog)
    expected_lines = {f'{asset["sha256"]}  {asset["filename"]}' for asset in installers}
    lines = checksums.decode("ascii").splitlines()
    if len(lines) != len(expected_lines) or set(lines) != expected_lines:
        raise ValueError("The published checksum list must describe the verified desktop installers")
    verify_asset(CHECKSUMS, len(checksums), hashlib.sha256(checksums).hexdigest())
    verify_asset(QUALIFICATION_FILE, len(qualification), hashlib.sha256(qualification).hexdigest())
    return catalog


def write_catalog(catalog: dict[str, Any], output: Path) -> None:
    validate_catalog(catalog)
    with tempfile.TemporaryDirectory(prefix=".lixity-desktop-catalog-", dir=output.parent) as scratch:
        staged = Path(scratch) / CATALOG.name
        staged.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        staged.replace(output)


def verify_preview_release(
    release: dict[str, Any], artifacts_dir: Path, source_sha: str, tag_commit: str, *, root: Path = ROOT,
) -> tuple[str, tuple[DesktopArtifact, ...]]:
    """Verify an immutable preview against the exact source tag and local asset bytes."""
    if not isinstance(release, dict):
        raise ValueError("Expected a GitHub preview release object")
    version = source_version(root)
    tag = release.get("tag_name")
    if (not isinstance(tag, str)
            or not re.fullmatch(rf"desktop-preview-v{re.escape(version)}-[1-9][0-9]*", tag)
            or release.get("html_url") != f"{RELEASES}/tag/{tag}"
            or release.get("target_commitish") != source_sha
            or release.get("draft") is not False or release.get("prerelease") is not True
            or release.get("immutable") is not True or not release.get("published_at")):
        raise ValueError("Expected an immutable numeric-suffix preview for the exact source commit")
    if (not isinstance(source_sha, str) or not COMMIT_SHA.fullmatch(source_sha)
            or tag_commit != source_sha):
        raise ValueError("Preview tag commit differs from the verified source commit")
    if artifacts_dir.is_symlink() or not artifacts_dir.is_dir():
        raise ValueError("Preview artifacts must be in a regular directory")
    artifacts = load_candidate_artifacts(artifacts_dir, tag=f"v{version}")
    names = {item.filename for item in artifacts} | {CHECKSUMS} | PUBLIC_INSTALLER_MANIFESTS
    public = _release_assets(release)
    if public.keys() != names:
        raise ValueError(
            "Preview release asset set differs from verified files: "
            f"missing={sorted(names - public.keys())}, extra={sorted(public.keys() - names)}"
        )
    for name in sorted(names):
        path = artifacts_dir / name
        _verify_release_asset(
            public, tag, name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest(),
            label="Preview release asset",
        )
    return tag, artifacts


def record_preview_build(
    release: dict[str, Any], run_artifacts: dict[str, Any], artifacts_dir: Path,
    source_sha: str, tag_commit: str, run_id: int, *, root: Path = ROOT,
) -> dict[str, Any]:
    """Generate the reviewed test-build record from one immutable preview and Actions run."""
    preview_tag, artifacts = verify_preview_release(
        release, artifacts_dir, source_sha, tag_commit, root=root,
    )
    if type(run_id) is not int or run_id <= 0:
        raise ValueError("Expected a positive Actions run ID")
    entries = run_artifacts.get("artifacts") if isinstance(run_artifacts, dict) else None
    expected_names = set(TEST_ARTIFACT_NAMES.values())
    required_run_names = expected_names | {TEST_BUNDLE_ARTIFACT_NAME}
    if (not isinstance(entries, list) or type(run_artifacts.get("total_count")) is not int
            or run_artifacts.get("total_count") != len(entries)
            or any(not isinstance(entry, dict) or not isinstance(entry.get("name"), str)
                   for entry in entries)):
        raise ValueError("Actions run returned an incomplete or invalid artifact listing")
    listed_names = [entry["name"] for entry in entries]
    if len(set(listed_names)) != len(listed_names):
        raise ValueError("Actions run contains duplicate desktop artifact names")
    if not required_run_names <= set(listed_names):
        raise ValueError("Actions run must contain the four desktop archives and combined test bundle")
    entries = [entry for entry in entries if entry["name"] in expected_names]
    by_name: dict[str, dict[str, Any]] = {}
    artifact_ids: set[int] = set()
    expirations: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid Actions artifact metadata")
        name = entry.get("name")
        if not isinstance(name, str) or name not in expected_names or name in by_name:
            raise ValueError("Actions run contains an unexpected or duplicate desktop archive")
        artifact_id = entry.get("id")
        if type(artifact_id) is not int or artifact_id <= 0 or artifact_id in artifact_ids:
            raise ValueError("Actions artifact IDs must be unique positive integers")
        if type(entry.get("expired")) is not bool:
            raise ValueError(f"Actions artifact has unknown expiration state: {name}")
        expires_at = entry.get("expires_at")
        try:
            expires = datetime.strptime(expires_at, UTC_TIMESTAMP)  # noqa: DTZ007 - UTC wire format
        except (TypeError, ValueError) as exc:
            raise ValueError("Expected a UTC Actions artifact expiration timestamp") from exc
        if expires.strftime(UTC_TIMESTAMP) != expires_at:
            raise ValueError("Expected a UTC Actions artifact expiration timestamp")
        workflow_run = entry.get("workflow_run")
        if workflow_run is not None and (
            not isinstance(workflow_run, dict)
            or type(workflow_run.get("id")) is not int
            or workflow_run.get("id") != run_id
            or workflow_run.get("head_sha") != source_sha
        ):
            raise ValueError("Actions artifact belongs to a different run or source commit")
        by_name[name] = entry
        artifact_ids.add(artifact_id)
        expirations.append(expires_at)
    if by_name.keys() != expected_names:
        raise ValueError("Actions run is missing a desktop installer archive")
    test_build = {
        "schema_version": TEST_BUILD_SCHEMA,
        "tag": f"v{source_version(root)}",
        "commit": source_sha,
        "run_id": run_id,
        "expires_at": min(expirations),
        "preview_release_tag": preview_tag,
        "artifacts": {target: by_name[TEST_ARTIFACT_NAMES[target]]["id"] for target in TEST_TARGETS},
        "installers": [
            {"target": item.target, "kind": item.kind, "filename": item.filename,
             "bytes": item.size, "sha256": item.sha256}
            for item in artifacts
        ],
    }
    validate_test_build(test_build)
    return test_build


def write_test_build(test_build: dict[str, Any], output: Path) -> None:
    validate_test_build(test_build)
    with tempfile.TemporaryDirectory(prefix=".lixity-desktop-test-build-", dir=output.parent) as scratch:
        staged = Path(scratch) / TEST_BUILD.name
        staged.write_text(json.dumps(test_build, indent=2) + "\n", encoding="utf-8")
        staged.replace(output)


def validate_test_build(test_build: dict[str, Any]) -> None:
    """Validate one reviewed Actions run separately from public installers."""
    required_keys = {"schema_version", "tag", "commit", "run_id", "expires_at", "artifacts", "installers"}
    optional_keys = {"preview_release_tag"}
    if (not isinstance(test_build, dict)
            or not required_keys <= test_build.keys()
            or not test_build.keys() <= (required_keys | optional_keys)
            or test_build["schema_version"] != TEST_BUILD_SCHEMA):
        raise ValueError("Invalid desktop test build record")
    tag, commit, run_id = test_build["tag"], test_build["commit"], test_build["run_id"]
    if (not isinstance(tag, str) or not TAG.fullmatch(tag)
            or not isinstance(commit, str) or not COMMIT_SHA.fullmatch(commit)
            or type(run_id) is not int or run_id <= 0):
        raise ValueError("Expected a reviewed test version, source commit and Actions run ID")
    preview_release_tag = test_build.get("preview_release_tag")
    if preview_release_tag is not None and (
        not isinstance(preview_release_tag, str)
        or not PREVIEW_RELEASE_TAG.fullmatch(preview_release_tag)
        or not (preview_release_tag == f"desktop-preview-{tag}"
                or preview_release_tag.startswith(f"desktop-preview-{tag}-"))
    ):
        raise ValueError("Expected a matching desktop-preview-vX.Y.Z prerelease tag")
    expires_at = test_build["expires_at"]
    try:
        expires = datetime.strptime(expires_at, UTC_TIMESTAMP)  # noqa: DTZ007 - compared as a UTC string
    except (TypeError, ValueError) as exc:
        raise ValueError("Expected a UTC test archive expiration timestamp") from exc
    if expires.strftime(UTC_TIMESTAMP) != expires_at:
        raise ValueError("Expected a UTC test archive expiration timestamp")
    artifacts = test_build["artifacts"]
    if (not isinstance(artifacts, dict) or artifacts.keys() != TEST_TARGETS.keys()
            or any(type(artifact) is not int or artifact <= 0 for artifact in artifacts.values())
            or len(set(artifacts.values())) != len(TEST_TARGETS)):
        raise ValueError("Expected a unique test archive ID for each supported target")
    validate_catalog({"schema_version": SCHEMA, "tag": tag, "installers": test_build["installers"]})


def render_platforms(links: Iterable[tuple[str, str]], *, german: bool = False) -> str:
    by_platform: dict[str, list[str]] = {platform: [] for platform in PLATFORMS}
    for target, link in links:
        by_platform[TEST_TARGETS[target][1]].append(link)
    sections = []
    for platform, (name, english_requirement) in PLATFORMS.items():
        choices = by_platform[platform]
        actions = '<div class="desktop-download-actions">' + '\n'.join(choices) + '</div>' if choices else ''
        requirement = english_requirement
        if german:
            requirement = "macOS 12 oder neuer" if platform == "macos" else "64-Bit-Rechner mit Intel- oder AMD-Prozessor"
        setup = f"Installation auf {name}" if german else f"{name} setup steps"
        sections.append(f'<section class="desktop-download-card" aria-labelledby="{platform}">\n'
                        f'<h3 id="{platform}">{name}</h3>\n'
                        f'<p class="desktop-platform-requirement">{requirement}</p>\n{actions}\n'
                        f'<p><a href="#{platform}-setup">{setup}</a></p>\n</section>')
    return '<div class="desktop-download-grid">\n' + '\n'.join(sections) + '\n</div>'


def render_verification(installers: list[dict[str, Any]], *, german: bool = False) -> str:
    ordered = sorted(installers, key=installer_order)
    digests = [{key: item[key] for key in ("filename", "bytes", "sha256")} for item in ordered]
    if german:
        heading = "Installationsdatei prüfen"
        description = ("Wähle die heruntergeladene Datei aus. Wenn du eine ZIP-Datei geladen hast, "
                       "entpacke sie zuerst. Die Prüfung findet in deinem Browser statt.")
        label = "Heruntergeladene Installationsdatei auswählen"
    else:
        heading = "Check the installer"
        description = ("Choose the downloaded installer. If it came in a ZIP, extract it first. "
                       "Your browser checks the file on this computer.")
        label = "Select the downloaded installer"
    return ('<section id="installer-check" class="notice-box" aria-labelledby="installer-check-heading" hidden>\n'
            f'<h3 id="installer-check-heading">{heading}</h3>\n'
            f'<p>{description}</p>\n'
            f'<label for="installer-check-file">{label}</label>\n'
            '<input id="installer-check-file" type="file" accept=".dmg,.exe,.msi,.deb,.appimage"/>\n'
            '<p id="installer-check-status" role="status"></p>\n'
            f'<script id="installer-check-digests" type="application/json">{json.dumps(digests)}</script>\n'
            '</section>')


def installer_order(item: dict[str, Any]) -> tuple[int, str]:
    return tuple(INSTALLER_LABELS).index((item["target"], item["kind"])), item["filename"]


def installer_links(installers: list[dict[str, Any]], tag: str, *, preview: bool, german: bool = False) -> list[tuple[str, str]]:
    labels = GERMAN_INSTALLER_LABELS if german else INSTALLER_LABELS
    links = []
    for asset in sorted(installers, key=installer_order):
        label = labels[(asset["target"], asset["kind"])]
        filename = asset["filename"]
        if asset["kind"] == "windows-msi":
            msi_languages = ("Deutsch", "Englisch") if german else ("German", "English")
            label += f" ({msi_languages[0 if filename.endswith('_de-DE.msi') else 1]})"
        size = f'{asset["bytes"] / (1024 * 1024):.1f}'
        if german:
            size = size.replace(".", ",")
        download = "Herunterladen" if german else "Download"
        badge = ("Vorschau · " if german else "Preview · ") if preview else ""
        classes = "ctl primary" if preview else "ctl"
        links.append((asset["target"], f'<a class="{classes}" href="{RELEASES}/download/{tag}/{filename}">'
                     f'<strong>{download} · {label}</strong><span>{badge}{filename} · {size} MiB</span></a>'))
    return links


def _preview_scope(build: dict[str, Any], *, german: bool = False) -> str:
    """Only make feature claims for the reviewed preview source."""
    version = build["tag"]
    if build["commit"] == "173d55527349abb8beccbd616d9003429939c8eb":
        text = (
            f'{version} ohne Satzprobe und Dialog für Textauszüge. '
            '<a href="../demo/de/report.html#workshop">Schreibwerkstatt nur online</a>'
            if german else
            f'No sentence preview or excerpt dialog in {version}. '
            '<a href="../demo/report.html#workshop">Workshop online only</a>'
        )
    else:
        text = (f"Die Desktop-Vorschau {version} kann sich vom Beispiel im Browser unterscheiden."
                if german else f"Desktop preview {version} may differ from the browser example.")
    return f'<p class="desktop-preview-scope">{text}</p>\n'


def render(catalog: dict[str, Any], test_build: dict[str, Any] | None = None) -> str:
    validate_catalog(catalog)
    tag = catalog["tag"]
    if tag is None:
        if test_build is not None:
            validate_test_build(test_build)
            run = f'{REPOSITORY}/actions/runs/{test_build["run_id"]}'
            preview_tag = test_build.get("preview_release_tag")
            if preview_tag:
                installers = test_build["installers"]
                links = installer_links(installers, preview_tag, preview=True)
                return (f'{_preview_scope(test_build)}{render_platforms(links)}\n'
                        f'<p id="desktop-test-downloads">These {test_build["tag"]} desktop preview builds are '
                        'available as direct downloads without a GitHub account. Choose a Download button for your system. '
                        'macOS builds use ad hoc signing, and Windows builds are unsigned. '
                        'For a PyPI installation, use the '
                        '<a href="#install">published local browser app and CLI</a>.</p>\n'
                        f'{render_verification(installers)}\n'
                        f'<p><a href="{RELEASES}/tag/{preview_tag}">Preview release {preview_tag}</a> · '
                        f'<a href="{RELEASES}/download/{preview_tag}/{CHECKSUMS}">Check SHA-256 sums</a> · '
                        f'<a href="{REPOSITORY}/commit/{test_build["commit"]}">Source commit</a> · '
                        '<a href="#install">Published browser app and CLI</a>.</p>')
            links = []
            for target, (label, _, format_label) in TEST_TARGETS.items():
                artifact = test_build["artifacts"][target]
                links.append((target, f'<a class="ctl primary desktop-test-archive" href="{run}/artifacts/{artifact}">'
                                      f'<strong>{label}</strong><span>GitHub sign-in · ZIP with {format_label}</span></a>'))
            expires = test_build["expires_at"]
            login = f'https://github.com/login?return_to=%2Fmfahsold%2Flixity%2Factions%2Fruns%2F{test_build["run_id"]}'
            return ('<p class="notice-box"><strong>Want to start right away without a GitHub account?</strong> '
                    'Use the <a href="#install">published local browser app and CLI</a> below — '
                    'no sign-in and no expiry. The desktop test archives here are unsigned builds hosted on GitHub Actions.</p>\n'
                    f'<p id="desktop-test-downloads">The {test_build["tag"]} downloads are desktop test builds. '
                    f'<a href="{login}">Sign in to GitHub</a> before downloading. Signed-out visitors may see a GitHub 404. '
                    'Extract the archive and follow the setup steps for your system.</p>\n'
                    '<p id="desktop-test-expired" hidden>These test archives have expired. '
                    f'<a href="{TEST_WORKFLOW}">Find another test build</a>.</p>\n'
                    f'{render_platforms(links)}\n'
                    f'{render_verification(test_build["installers"])}\n'
                    '<p>The archive includes the SHA-256 checksums and the setup guide.</p>\n'
                    f'<p>Download by <time id="desktop-test-expiry" datetime="{expires}">'
                    f'{expires[:10]}, {expires[11:16]} UTC</time>. '
                    f'<a href="{run}#artifacts">GitHub Actions run</a> · '
                    f'<a href="{REPOSITORY}/commit/{test_build["commit"]}">Source commit</a> · '
                    f'<a href="{TEST_WORKFLOW}">Find another test build</a> · '
                    '<a href="#install">Alternative installation</a>.</p>')
        return ('<p class="notice-box">Desktop installers are currently available as test builds. '
                'To start with the published release, <a href="#install">install the local browser app and CLI</a>. '
                f'To test the desktop app, <a href="{TEST_BUILDS}">sign in to GitHub and find a test build</a>.</p>\n'
                + render_platforms([]))
    installers = catalog["installers"]
    links = installer_links(installers, tag, preview=False)
    return (f'{render_platforms(links)}\n'
            '<p>Choose the installer for your computer to run Lixity as a desktop app. '
            f'<a href="{RELEASES}/tag/{tag}">Release {tag}</a> · '
            f'<a href="{RELEASES}/download/{tag}/{CHECKSUMS}">Check SHA-256 sums</a>.</p>\n'
            f'{render_verification(installers)}')


def render_german(catalog: dict[str, Any], test_build: dict[str, Any] | None) -> str:
    validate_catalog(catalog)
    if test_build is not None and catalog["tag"] is None:
        validate_test_build(test_build)
    tag = catalog["tag"]
    preview_tag = test_build.get("preview_release_tag") if tag is None and test_build else None
    release = tag or preview_tag
    if not release:
        return ('<p>Derzeit gibt es hier keine direkten Desktop-Downloads. '
                'Du kannst <a href="#install">Lixity lokal im Browser installieren</a> oder '
                '<a href="installation.html#desktop" hreflang="en">englische Hinweise zu Test-Downloads öffnen</a>.</p>\n'
                + render_platforms([], german=True))
    installers = test_build["installers"] if preview_tag and test_build else catalog["installers"]
    links = installer_links(installers, release, preview=bool(preview_tag), german=True)
    note = ('<p>Die Vorschau ist ohne GitHub-Konto verfügbar. Mac-Dateien sind ohne Apple-Zertifikat '
            'signiert, Windows-Dateien sind unsigniert. Prüfe die Datei vor dem Öffnen.</p>\n'
            if preview_tag else '')
    scope = _preview_scope(test_build, german=True) if preview_tag and test_build else ''
    return (f'{scope}{render_platforms(links, german=True)}\n{note}'
            f'{render_verification(installers, german=True)}\n'
            f'<p><a href="{RELEASES}/download/{release}/{CHECKSUMS}">Prüfsummen für alle Dateien</a> · '
            f'<a href="{RELEASES}/tag/{release}">Dateien auf GitHub ansehen</a></p>')


def build(*, check_only: bool, root: Path) -> list[str]:
    catalog = json.loads((root / CATALOG).read_text(encoding="utf-8"))
    test_path = root / TEST_BUILD
    test_build = None
    if isinstance(catalog, dict) and catalog.get("tag") is None and test_path.is_file():
        test_build = json.loads(test_path.read_text(encoding="utf-8"))
    renderers = {GUIDE: render}
    german_guide = GUIDE.with_name("installation-de.html")
    if (root / german_guide).is_file():
        renderers[german_guide] = render_german
    changed = []
    for relative, renderer in renderers.items():
        guide = root / relative
        content = guide.read_text(encoding="utf-8")
        replacement = renderer(catalog, test_build)
        updated, count = DOWNLOAD_BLOCK.subn(lambda match, block=replacement: match[1] + block + match[2], content)
        if count != 1:
            raise ValueError(f"{relative} must contain one desktop download block")
        if updated != content:
            changed.append(str(relative))
            if not check_only:
                guide.write_text(updated, encoding="utf-8")
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    release_info = parser.add_mutually_exclusive_group(required=True)
    release_info.add_argument("--release-info", type=Path, help="GitHub REST stable release JSON")
    release_info.add_argument("--preview-release-info", type=Path, help="GitHub REST immutable preview JSON")
    parser.add_argument("--artifacts-dir", type=Path, required=True, help="Verified flattened installer artifacts")
    parser.add_argument("--source-sha", required=True, help="Commit verified for the immutable release")
    parser.add_argument("--run-artifacts-info", type=Path, help="GitHub REST Actions artifact listing for a preview")
    parser.add_argument("--run-id", type=int, help="Actions run ID that produced the preview installers")
    parser.add_argument("--tag-commit", help="Resolved commit SHA of the preview tag")
    parser.add_argument("--output", type=Path, help="Reviewed desktop catalog or test-build record")
    args = parser.parse_args()
    try:
        if args.preview_release_info is not None:
            if args.run_artifacts_info is None or args.run_id is None or args.tag_commit is None:
                parser.error("preview recording requires --run-artifacts-info, --run-id and --tag-commit")
            release = json.loads(args.preview_release_info.read_text(encoding="utf-8"))
            run_artifacts = json.loads(args.run_artifacts_info.read_text(encoding="utf-8"))
            test_build = record_preview_build(
                release, run_artifacts, args.artifacts_dir, args.source_sha, args.tag_commit, args.run_id,
            )
            output = args.output or (ROOT / TEST_BUILD)
            write_test_build(test_build, output)
            print(json.dumps({"state": "preview-recorded", "tag": test_build["preview_release_tag"],
                              "output": str(output)}, sort_keys=True))
            return
        if args.run_artifacts_info is not None or args.run_id is not None or args.tag_commit is not None:
            parser.error("--run-artifacts-info, --run-id and --tag-commit apply only to preview recording")
        release = json.loads(args.release_info.read_text(encoding="utf-8"))
        qualification = args.artifacts_dir / QUALIFICATION_FILE
        artifacts = load_qualified_artifacts(args.artifacts_dir, qualification, tag=release["tag_name"],
                                             source_sha=args.source_sha)
        catalog = record_catalog(release, artifacts, (args.artifacts_dir / CHECKSUMS).read_bytes(),
                                 qualification.read_bytes())
        write_catalog(catalog, args.output or (ROOT / CATALOG))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
