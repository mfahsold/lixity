"""Public Pages staging excludes local planning and private working material."""

import atexit
import hashlib
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin

from desktop.scripts.verify_desktop_artifacts import DesktopArtifact, public_installer_inventory
from scripts import desktop_downloads
from scripts.stage_pages import CUSTOM_PAGES_BASE_URL, stage

SITE = CUSTOM_PAGES_BASE_URL
BASH = shutil.which("bash")
GIT = shutil.which("git")
_STAGED_SITE_CACHE: list[tuple[tempfile.TemporaryDirectory[str], Path]] = []


def _staged_docs_site() -> Path:
    """Stage docs/ once per worker process for read-only staging assertions."""
    if not _STAGED_SITE_CACHE:
        temp_dir = tempfile.TemporaryDirectory(prefix="lixity-test-pages-")
        atexit.register(temp_dir.cleanup)
        output = Path(temp_dir.name) / "site"
        stage(Path(__file__).resolve().parents[1] / "docs", output)
        _STAGED_SITE_CACHE.append((temp_dir, output))
    return _STAGED_SITE_CACHE[0][1]
PREVIEW_BUILD = {
    "schema_version": "lixity-desktop-test-build/1",
    "tag": "v0.9.3",
    "commit": "a" * 40,
    "run_id": 12345,
    "expires_at": "2026-12-25T16:45:28Z",
    "artifacts": {
        "aarch64-apple-darwin": 101,
        "x86_64-apple-darwin": 102,
        "x86_64-pc-windows-msvc": 103,
        "x86_64-unknown-linux-gnu": 104,
    },
    "installers": [
        {"target": target, "kind": kind, "filename": filename, "bytes": 2048, "sha256": "a" * 64}
        for filename, (target, kind) in public_installer_inventory("v0.9.3").items()
    ],
}


class TestDesktopDownloads(unittest.TestCase):
    def test_catalog_uses_only_verified_public_asset_bytes(self):
        tag = "v0.10.0"
        base = desktop_downloads.RELEASES
        artifacts = []
        for name, (target, kind) in public_installer_inventory(tag).items():
            artifacts.append(DesktopArtifact(target, kind, name, 2048, hashlib.sha256(name.encode()).hexdigest()))
        checksums = "".join(f"{asset.sha256}  {asset.filename}\n" for asset in artifacts).encode("ascii")

        def published_asset(name, size, digest):
            return {"name": name, "size": size, "digest": f"sha256:{digest}", "state": "uploaded",
                    "browser_download_url": f"{base}/download/{tag}/{name}"}

        checksum_asset = published_asset(desktop_downloads.CHECKSUMS, len(checksums),
                                         hashlib.sha256(checksums).hexdigest())
        qualification = b"qualification receipt fixture"
        receipt_asset = published_asset(desktop_downloads.QUALIFICATION_FILE, len(qualification),
                                        hashlib.sha256(qualification).hexdigest())
        release = {"tag_name": tag, "html_url": f"{base}/tag/{tag}", "draft": False, "prerelease": False,
                   "immutable": True,
                   "published_at": "2026-01-01T00:00:00Z", "assets": [
                       *(published_asset(asset.filename, asset.size, asset.sha256) for asset in artifacts),
                       checksum_asset, receipt_asset,
                   ]}
        catalog = desktop_downloads.record_catalog(release, artifacts, checksums, qualification)
        rendered = desktop_downloads.render(catalog, PREVIEW_BUILD)
        for asset in artifacts:
            self.assertIn(f'href="{base}/download/{tag}/{asset.filename}"', rendered)
        self.assertIn(f'href="{base}/download/{tag}/{desktop_downloads.CHECKSUMS}"', rendered)
        self.assertNotIn(desktop_downloads.TEST_BUILDS, rendered)
        self.assertNotIn("/actions/runs/", rendered)
        catalog_with_old_installer = {**catalog, "installers": [
            {**entry, "filename": entry["filename"].replace("0.10.0", "0.9.1")}
            for entry in catalog["installers"]
        ]}
        with self.assertRaisesRegex(ValueError, "Invalid or duplicate desktop installer"):
            desktop_downloads.validate_catalog(catalog_with_old_installer)
        without_one_msi = [asset for asset in artifacts if not asset.filename.endswith("de-DE.msi")]
        self.assertEqual(len(without_one_msi), len(artifacts) - 1)
        with self.assertRaisesRegex(ValueError, "qualified installer variants"):
            desktop_downloads.record_catalog(release, without_one_msi, checksums, qualification)
        swapped_architecture = {**catalog, "installers": [
            {**entry, "target": "x86_64-apple-darwin"}
            if entry["target"] == "aarch64-apple-darwin" else entry for entry in catalog["installers"]
        ]}
        with self.assertRaisesRegex(ValueError, "Invalid or duplicate desktop installer"):
            desktop_downloads.validate_catalog(swapped_architecture)
        with self.assertRaisesRegex(ValueError, "duplicate public release asset"):
            duplicate = {**release, "assets": [*release["assets"], checksum_asset]}
            desktop_downloads.record_catalog(duplicate, artifacts, checksums, qualification)
        with self.assertRaisesRegex(ValueError, "public stable"):
            desktop_downloads.record_catalog({**release, "prerelease": True}, artifacts, checksums, qualification)
        with self.assertRaisesRegex(ValueError, "published checksum list"):
            desktop_downloads.record_catalog(release, artifacts, checksums + checksums, qualification)
        with self.assertRaisesRegex(ValueError, "Public release asset differs .*desktop-qualification"):
            desktop_downloads.record_catalog(release, artifacts, checksums, b"replaced qualification")
        checksum_asset["digest"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(ValueError, "Public release asset differs"):
            desktop_downloads.record_catalog(release, artifacts, checksums, qualification)

    def test_empty_catalog_and_platform_anchors_are_rendered_without_native_downloads(self):
        catalog = {"schema_version": desktop_downloads.SCHEMA, "tag": None, "installers": []}
        rendered = desktop_downloads.render(catalog)
        self.assertIn('href="#install"', rendered)
        self.assertIn(f'href="{desktop_downloads.TEST_BUILDS}"', rendered)
        self.assertNotIn("/download/", rendered)
        self.assertNotIn("/artifacts/", rendered)
        guide = (desktop_downloads.ROOT / desktop_downloads.GUIDE).read_text(encoding="utf-8")
        for anchor in ("macos", "windows", "linux"):
            self.assertIn(f'href="#{anchor}"', guide)
            self.assertIn(f'id="{anchor}"', guide)

    def test_test_builds_offer_target_archives_and_published_fallback(self):
        catalog = {"schema_version": desktop_downloads.SCHEMA, "tag": None, "installers": []}
        desktop_downloads.validate_test_build(PREVIEW_BUILD)
        rendered = desktop_downloads.render(catalog, PREVIEW_BUILD)
        run = "https://github.com/mfahsold/lixity/actions/runs/12345"
        archive_links = re.findall(r'href="([^" ]+/artifacts/\d+)"', rendered)
        self.assertCountEqual(archive_links, [f"{run}/artifacts/{asset}" for asset in (101, 102, 103, 104)])
        for label in ("Mac with Apple silicon", "Mac with an Intel processor", "Windows Installer",
                      "Linux Installer", "Setup EXE", "DEB or AppImage", "v0.9.3", "SHA-256"):
            self.assertIn(label, rendered)
        self.assertIn("aaaaaaa", rendered)
        self.assertIn("test build", rendered.lower())
        self.assertRegex(rendered, r"(?i)sign in to GitHub|GitHub sign-in")
        self.assertRegex(rendered, r"2026-12-25|25 December 2026|December 25, 2026")
        self.assertIn('href="#install"', rendered)
        self.assertNotIn("/releases/download/", rendered)
        self.assertIn('id="installer-check-file"', rendered)
        self.assertIn("Lixity_0.9.3_aarch64.dmg", rendered)

    def test_preview_release_tag_renders_direct_login_free_downloads(self):
        catalog = {"schema_version": desktop_downloads.SCHEMA, "tag": None, "installers": []}
        preview_release = {**PREVIEW_BUILD, "preview_release_tag": "desktop-preview-v0.9.3"}
        desktop_downloads.validate_test_build(preview_release)
        rendered = desktop_downloads.render(catalog, preview_release)
        base = desktop_downloads.RELEASES
        self.assertIn(f'href="{base}/download/desktop-preview-v0.9.3/Lixity_0.9.3_aarch64.dmg"', rendered)
        self.assertIn(f'href="{base}/download/desktop-preview-v0.9.3/{desktop_downloads.CHECKSUMS}"', rendered)
        self.assertIn(f'href="{base}/tag/desktop-preview-v0.9.3"', rendered)
        self.assertIn("without a GitHub account", rendered)
        self.assertNotIn("/actions/runs/", rendered)
        self.assertNotIn("github.com/login", rendered)
        self.assertIn('href="#install"', rendered)
        self.assertIn('id="installer-check-file"', rendered)
        for bad_tag in ("v0.9.3", "desktop-preview-v0.9.4", "preview", 123):
            with self.subTest(bad_tag=bad_tag), self.assertRaises(ValueError):
                desktop_downloads.validate_test_build({**PREVIEW_BUILD, "preview_release_tag": bad_tag})

    def test_preview_scope_follows_reviewed_source(self):
        catalog = {"schema_version": desktop_downloads.SCHEMA, "tag": None, "installers": []}
        preview = {**PREVIEW_BUILD, "preview_release_tag": "desktop-preview-v0.9.3"}
        reviewed = {**preview, "commit": "173d55527349abb8beccbd616d9003429939c8eb"}
        for renderer, route, feature in (
            (desktop_downloads.render, "../demo/report.html#workshop", "sentence preview"),
            (desktop_downloads.render_german, "../demo/de/report.html#workshop", "Satzprobe"),
        ):
            html = renderer(catalog, reviewed)
            self.assertLess(html.index(feature), html.index("desktop-download-grid"))
            self.assertIn(f'href="{route}"', html)
            self.assertNotIn(feature, renderer(catalog, preview))
            excerpt = "excerpt dialog" if renderer is desktop_downloads.render else "Dialog für Textauszüge"
            self.assertLess(html.index(excerpt), html.index("desktop-download-grid"))
            self.assertNotIn(excerpt, renderer(catalog, preview))

    def test_test_build_requires_exact_targets_and_reviewed_metadata(self):
        artifacts = PREVIEW_BUILD["artifacts"]
        missing = {key: value for key, value in artifacts.items() if value != 104}
        invalid_changes = (
            {"schema_version": "lixity-desktop-test-build/99"},
            {"commit": "a" * 39},
            {"run_id": 0},
            {"run_id": True},
            {"run_id": "12345"},
            {"expires_at": "2026-02-30T16:45:28Z"},
            {"artifacts": missing},
            {"artifacts": {**missing, "aarch64-unknown-linux-gnu": 104}},
            {"artifacts": {**artifacts, "aarch64-apple-darwin": 104}},
            {"artifacts": {**artifacts, "aarch64-apple-darwin": -1}},
            {"artifacts": {**artifacts, "aarch64-apple-darwin": True}},
        )
        for change in invalid_changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                desktop_downloads.validate_test_build({**PREVIEW_BUILD, **change})

    def test_only_the_validated_desktop_catalog_is_published(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "docs"
            source.mkdir()
            path = source / desktop_downloads.CATALOG.name
            expected = (desktop_downloads.ROOT / desktop_downloads.CATALOG).read_bytes()
            path.write_bytes(expected)
            (source / "desktop-downloads-local.json").write_bytes(expected)
            output = Path(directory) / "public"
            stage(source, output)
            self.assertEqual((output / path.name).read_bytes(), expected)
            self.assertFalse((output / "desktop-downloads-local.json").exists())

            path.write_text('{"schema_version": "unknown"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalid desktop download catalog"):
                stage(source, Path(directory) / "invalid")


def pages_workflow_script(name):
    """Extract one reviewed literal shell step for a local workflow boundary test."""
    source = (Path(__file__).resolve().parents[1] / ".github/workflows/pages.yml").read_text()
    step = source.split(f"      - name: {name}\n", 1)[1].split("      - ", 1)[0]
    script = step.split("        run: ", 1)[1]
    return textwrap.dedent(script[2:]) if script.startswith("|\n") else script.splitlines()[0]


@unittest.skipUnless(BASH and GIT, "Workflow boundary requires the Pages runner's bash and git")
class TestPagesWorkflow(unittest.TestCase):
    @unittest.skipUnless(shutil.which("make"), "Pages documentation gate requires make")
    def test_stale_metric_reference_fails_the_standalone_generated_documentation_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkout = Path(__file__).resolve().parents[1]
            for relative in (
                "Makefile", "scripts/sync_docs.py", "scripts/check_release.py",
                "scripts/public_documents.py", "src/lixity/_version.py",
            ):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(checkout / relative, target)
            builders = ("build_blog_feed", "build_public_site", "build_metric_reference")
            for name in builders:
                stale = ["docs/guides/metrics/de.html"] if name == "build_metric_reference" else []
                (root / "scripts" / f"{name}.py").write_text(
                    "def build(*, check_only, root):\n"
                    "    assert check_only\n"
                    f"    (root / '{name}.checked').touch()\n"
                    f"    return {stale!r}\n",
                    encoding="utf-8",
                )
            result = subprocess.run(  # noqa: S603 - reviewed workflow step, disposable generators
                [BASH, "-e", "-c", pages_workflow_script("Verify generated documentation")],
                cwd=root, capture_output=True, text=True, check=False, timeout=10,
                env={**os.environ, "PATH": os.pathsep.join((str(Path(sys.executable).parent), os.environ.get("PATH", "")))},
            )
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("docs/guides/metrics/de.html", result.stderr)
            for name in builders:
                self.assertTrue((root / f"{name}.checked").exists(), name)

    def test_public_deployment_metadata_records_actual_checkout_head(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for command in ([GIT, "init", "-q"],
                            [GIT, "-c", "user.name=Synthetic CI", "-c", "user.email=ci@example.test",
                             "commit", "--allow-empty", "-qm", "Synthetic Pages source"]):
                subprocess.run(command, cwd=root, check=True, capture_output=True)  # noqa: S603
            expected = subprocess.check_output([GIT, "rev-parse", "HEAD"],  # noqa: S603
                                               cwd=root, text=True).strip()
            (root / "lixity-pages").mkdir()
            summary = root / "summary.md"
            outputs = root / "outputs"
            run_url = "https://github.com/example/synthetic/actions/runs/123"
            result = subprocess.run(  # noqa: S603 - reviewed workflow step, synthetic repository
                [BASH, "-e", "-c", pages_workflow_script("Record exact public deployment source")],
                cwd=root, capture_output=True, text=True, check=False, timeout=10,
                env={**os.environ, "RUNNER_TEMP": directory, "GITHUB_STEP_SUMMARY": str(summary),
                     "SOURCE_RUN_URL": run_url, "GITHUB_SHA": "0" * 40,
                     "GITHUB_OUTPUT": str(outputs), "GITHUB_RUN_ATTEMPT": "2"},
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            metadata = json.loads((root / "lixity-pages/deployment.json").read_text())
            self.assertEqual(metadata, {"schema_version": 1, "source_sha": expected,
                                        "workflow_run_url": run_url})
            self.assertIn(expected, summary.read_text())
            self.assertNotIn(directory, json.dumps(metadata))
            self.assertEqual(outputs.read_text(), "artifact_name=github-pages-2\n")

    def test_production_deployment_preserves_an_active_run_and_uses_an_immutable_default(self):
        source = (Path(__file__).resolve().parents[1] / ".github/workflows/pages.yml").read_text()
        concurrency = re.search(r"(?ms)^concurrency:\n(.*?)(?=^jobs:)", source)
        self.assertIsNotNone(concurrency)
        self.assertIn("cancel-in-progress: false", concurrency.group(1))
        self.assertIn("ref: ${{ inputs.source_ref || github.sha }}", source)
        self.assertIn("if: inputs.release_tag != ''", source)
        self.assertIn("if: inputs.release_tag == '' || steps.guard.outputs.allow == 'true'", source)

    def test_deployment_build_checks_reviewed_sha_before_configuring_pages(self):
        source = (Path(__file__).resolve().parents[1] / ".github/workflows/pages.yml").read_text()
        manual = source.split("  workflow_dispatch:\n", 1)[1].split("  workflow_call:\n", 1)[0]
        self.assertRegex(manual, r"(?s)expected_sha:\n.*?required: true\n +type: string")
        preflight = "Confirm the dispatch resolved to the reviewed Pages commit"
        checkout = "Confirm the checked-out Pages source"
        self.assertLess(source.index(preflight), source.index("actions/checkout@"))
        self.assertLess(source.index("actions/checkout@"), source.index(checkout))
        self.assertLess(source.index(checkout), source.index("actions/configure-pages@"))
        self.assertIn("EXPECTED_SHA: ${{ inputs.source_ref || inputs.expected_sha }}", source)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for command in ([GIT, "init", "-q"],
                            [GIT, "-c", "user.name=Synthetic CI", "-c", "user.email=ci@example.test",
                             "commit", "--allow-empty", "-qm", "Reviewed Pages source"]):
                subprocess.run(command, cwd=root, check=True, capture_output=True)  # noqa: S603
            reviewed = subprocess.check_output([GIT, "rev-parse", "HEAD"],  # noqa: S603
                                               cwd=root, text=True).strip()
            other = "0" * 40
            for step, expected, dispatch, error in (
                (preflight, reviewed, reviewed, ""),
                (preflight, "", reviewed, "Provide the full reviewed Pages commit SHA"),
                (preflight, reviewed[:7], reviewed, "Provide the full reviewed Pages commit SHA"),
                (preflight, reviewed, other, "no longer points to the reviewed commit"),
                (checkout, reviewed, other, ""),
                (checkout, other, reviewed, "checked-out Pages source differs"),
            ):
                with self.subTest(step=step, expected=expected, dispatch=dispatch):
                    result = subprocess.run(  # noqa: S603 - reviewed step, synthetic repository
                        [BASH, "-e", "-c", pages_workflow_script(step)], cwd=root, timeout=10,
                        env={**os.environ, "EXPECTED_SHA": expected, "GITHUB_SHA": dispatch},
                        text=True, capture_output=True, check=False,
                    )
                    self.assertEqual(result.returncode, int(bool(error)), result.stdout + result.stderr)
                    if error:
                        self.assertIn(error, result.stdout)

    @unittest.skipUnless(shutil.which("jq"), "Workflow boundary requires the Pages runner's jq")
    def test_release_deployment_guard_keeps_newer_pages_and_allows_pending_release(self):
        live, proposed = "a" * 40, "b" * 40
        metadata = json.dumps({"schema_version": 1, "source_sha": live})
        cases = (
            ("superseded tag", {"TEST_LATEST": "v0.9.3"}, 0, False, ["latest"]),
            ("deployed release ancestor", {}, 0, True, ["latest", "metadata", "compare"]),
            ("same-source retry", {"TEST_METADATA": metadata.replace(live, proposed)},
             0, True, ["latest", "metadata"]),
            ("same latest tag behind deployed main", {"TEST_RELATIONSHIP": "behind"},
             0, False, ["latest", "metadata", "compare"]),
            ("divergent deployed source", {"TEST_RELATIONSHIP": "diverged"},
             0, False, ["latest", "metadata", "compare"]),
            ("first deployment", {"TEST_META_STATUS": "404", "TEST_ROOT_STATUS": "404"},
             0, True, ["latest", "metadata", "root"]),
            ("existing site missing metadata", {"TEST_META_STATUS": "404"},
             1, False, ["latest", "metadata", "root"]),
            ("invalid metadata", {"TEST_METADATA": "{}"}, 1, False, ["latest", "metadata"]),
            ("unavailable metadata", {"TEST_META_STATUS": "503"}, 1, False, ["latest", "metadata"]),
            ("unverified ancestry", {"TEST_MERGE_BASE": proposed}, 1, False, ["latest", "metadata", "compare"]),
        )
        script = pages_workflow_script("Protect newer Pages deployments from release retries")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gh = root / "gh"
            gh.write_text(textwrap.dedent("""\
                #!/usr/bin/env bash
                case "$2" in
                  repos/example/synthetic/releases/latest)
                    echo latest >> "$TEST_REQUESTS"
                    printf '{"tag_name":"%s"}\\n' "$TEST_LATEST" ;;
                  "repos/example/synthetic/compare/$TEST_LIVE...$RELEASE_SHA?per_page=1")
                    echo compare >> "$TEST_REQUESTS"
                    printf '{"status":"%s","merge_base_commit":{"sha":"%s"}}\\n' \\
                      "$TEST_RELATIONSHIP" "$TEST_MERGE_BASE" ;;
                  *) exit 9 ;;
                esac
                """), encoding="utf-8", newline="\n")
            curl = root / "curl"
            curl.write_text(textwrap.dedent("""\
                #!/usr/bin/env bash
                [[ -z "${GH_TOKEN:-}${GITHUB_TOKEN:-}" ]] || exit 8
                while (($#)); do
                  case "$1" in
                    --output) destination="$2"; shift ;;
                    https://*) url="$1" ;;
                  esac
                  shift
                done
                case "$url" in
                  https://example.test/site/deployment.json\\?run=100-2)
                    echo metadata >> "$TEST_REQUESTS"
                    printf '%s' "$TEST_METADATA" > "$destination"
                    printf '%s' "$TEST_META_STATUS" ;;
                  https://example.test/site/\\?run=100-2)
                    echo root >> "$TEST_REQUESTS"
                    printf '%s' "$TEST_ROOT_STATUS" ;;
                  *) exit 9 ;;
                esac
                """), encoding="utf-8", newline="\n")
            gh.chmod(0o700)
            curl.chmod(0o700)
            outputs, summary, requests = (root / name for name in ("outputs", "summary", "requests"))
            env = {**os.environ, "PATH": os.pathsep.join((directory, os.environ.get("PATH", ""))),
                   "RUNNER_TEMP": directory, "GITHUB_OUTPUT": str(outputs), "GITHUB_STEP_SUMMARY": str(summary),
                   "GITHUB_REPOSITORY": "example/synthetic", "GITHUB_RUN_ID": "100", "GITHUB_RUN_ATTEMPT": "2",
                   "GH_TOKEN": "synthetic-gh-token", "GITHUB_TOKEN": "synthetic-github-token",
                   "RELEASE_TAG": "v0.9.2", "RELEASE_SHA": proposed,
                   "PAGES_BASE_URL": "https://example.test/site/", "TEST_REQUESTS": str(requests),
                   "TEST_LATEST": "v0.9.2", "TEST_LIVE": live, "TEST_METADATA": metadata,
                   "TEST_META_STATUS": "200", "TEST_ROOT_STATUS": "200", "TEST_RELATIONSHIP": "ahead",
                   "TEST_MERGE_BASE": live}
            for name, overrides, code, allow, expected_requests in cases:
                with self.subTest(name=name):
                    outputs.unlink(missing_ok=True)
                    summary.unlink(missing_ok=True)
                    requests.unlink(missing_ok=True)
                    result = subprocess.run(  # noqa: S603 - reviewed workflow step, synthetic API responses
                        [BASH, "-e", "-o", "pipefail", "-c", script], cwd=root, timeout=10,
                        env={**env, **overrides}, text=True, capture_output=True, check=False,
                    )
                    self.assertEqual(result.returncode == 0, code == 0, result.stdout + result.stderr)
                    self.assertEqual(requests.read_text().splitlines(), expected_requests)
                    if allow:
                        self.assertEqual(outputs.read_text(), "allow=true\n")
                    else:
                        self.assertFalse(outputs.exists())
                        if code == 0:
                            self.assertIn("Pages deployment skipped", summary.read_text())


class PageHead(HTMLParser):
    """Collect head declarations and static navigation links separately."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_head = False
        self.in_json = False
        self.links = []
        self.anchors = set()
        self.meta = {}
        self.structured = []
        self.json_parts = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "head":
            self.in_head = True
        if not self.in_head:
            if tag == "a" and values.get("href") and "nofollow" not in values.get("rel", "").lower().split():
                self.anchors.add(values["href"])
            return
        if tag == "link":
            self.links.append(values)
        elif tag == "meta":
            key = values.get("property") or values.get("name") or values.get("http-equiv")
            if key:
                self.meta.setdefault(key, []).append(values.get("content", ""))
        elif tag == "script" and values.get("type") == "application/ld+json":
            self.in_json = True
            self.json_parts = []

    def handle_data(self, data):
        if self.in_json:
            self.json_parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.in_json:
            self.structured.append(json.loads("".join(self.json_parts)))
            self.in_json = False
        elif tag == "head":
            self.in_head = False


class _EditingArticle(HTMLParser):
    """Keep film sources, gallery links and reading choices attached to their controls."""

    def __init__(self):
        super().__init__()
        self.videos = []
        self.sources = []
        self.tracks = []
        self.images = []
        self.enlarge = []
        self.versions = []
        self._video = False
        self._link = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "video":
            self._video = True
            self.videos.append(values)
            if "src" in values:
                self.sources.append(values["src"])
        elif tag == "source" and self._video:
            self.sources.append(values["src"])
        elif tag == "track" and self._video:
            self.tracks.append(values)
        elif tag == "a" and "data-id" in values:
            self._link = values
        elif tag == "img" and self._link:
            self.images.append((self._link, values))
            self._link = None
        elif tag == "button" and "data-quote" in values:
            self.versions.append(values)

    def handle_endtag(self, tag):
        if tag == "video":
            self._video = False
        elif tag == "a" and self._link:
            self.enlarge.append(self._link)
            self._link = None


class TestPagesStaging(unittest.TestCase):
    def test_research_video_has_a_timezone_qualified_upload_timestamp(self):
        guide = Path(__file__).resolve().parents[1] / "docs/guides/research-pdf.html"
        head = PageHead()
        head.feed(guide.read_text(encoding="utf-8"))
        video, = (item for item in head.structured if item.get("@type") == "VideoObject")
        timestamp = video["uploadDate"]
        self.assertIn("T", timestamp)
        self.assertIsNotNone(datetime.fromisoformat(timestamp.replace("Z", "+00:00")).utcoffset())

    def test_blog_topics_link_each_article_to_a_reading_exercise(self):
        blog = _staged_docs_site() / "blog"
        index = PageHead()
        index.feed((blog / "index.html").read_text(encoding="utf-8"))
        workflow_steps = {
            "start-a-manuscript.html": ("project", "scene", "reopen"),
            "manuskript-beginnen-de.html": ("projekt", "szene", "weiter"),
            "lixity-095-corrected-customs-record.html": ("evidence", "try-two-drafts"),
            "lixity-095-corrected-customs-record-de.html": ("evidence", "try-two-drafts"),
            "manuscript-to-reader.html": ("polish", "reading-copy"),
            "lesefassung-teilen-de.html": ("feinschliff", "lesekopie"),
        }
        for page in blog.glob("*.html"):
            name = page.name
            article = page.read_text(encoding="utf-8")
            if name == "index.html" or 'http-equiv="refresh"' in article:
                continue
            with self.subTest(article=name):
                self.assertIn(name, index.anchors)
                self.assertRegex(article, r"<h1>[^<]+</h1>")
                self.assertRegex(article, r'<p class="article-deck">[^<]*Lixity')
                if name.startswith("sentence-rhythm"):
                    self.assertNotIn("<textarea ", article)
                    language = "de" if name.endswith("-de.html") else "en"
                    for side in ("a", "b"):
                        self.assertIn(f'preset={language}-rhythm-{side}&amp;from=article"', article)
                elif name in workflow_steps:
                    for anchor in workflow_steps[name]:
                        self.assertIn(f'<h2 id="{anchor}">', article)
                else:
                    exercise = article.split('<details class="reading-test">')[1].split("</details>")[0]
                    self.assertIn("<summary>", exercise)
                    self.assertIn("<a href=", exercise)

    def test_live_editing_articles_keep_the_localized_exercise_film_and_gallery(self):
        from scripts.build_public_site import image_dimensions

        output = _staged_docs_site()
        versions = {
            "en": ("edit-with-your-editor.html", [
                "A board moved. Mara turned.", "When a board moved, Mara turned.", "A board creaked. Mara turned.",
            ]),
            "de": ("gemeinsam-lektorieren-de.html", [
                "Ein Brett gab nach. Mara fuhr herum.", "Als ein Brett nachgab, fuhr Mara herum.",
                "Ein Brett knarrte. Mara fuhr herum.",
            ]),
        }
        for language, (article, quotes) in versions.items():
            with self.subTest(article=article):
                page = _EditingArticle()
                markup = (output / "blog" / article).read_text(encoding="utf-8")
                page.feed(markup)
                page.close()
                for asset in ("story.js", "story.css"):
                    self.assertIn(f'"../assets/live-editing/{asset}"', markup)
                    self.assertTrue((output / "assets" / "live-editing" / asset).is_file())
                self.assertEqual([button["data-quote"] for button in page.versions], quotes)
                self.assertEqual([button["aria-pressed"] for button in page.versions], ["true", "false", "false"])
                self.assertTrue(all(button["data-question"].strip() for button in page.versions))
                self.assertIn(f'<mark>{quotes[0]}</mark>', markup)
                self.assertIn(f'>{page.versions[0]["data-question"]}</p>', markup)

                stem = f"live-editing-{language}"
                video, = page.videos
                self.assertIn("controls", video)
                self.assertIn("playsinline", video)
                self.assertNotIn("autoplay", video)
                self.assertEqual(page.sources, [f"../videos/{stem}.mp4"])
                self.assertEqual(video["poster"], f"../videos/{stem}.webp")
                poster = output / "videos" / f"{stem}.webp"
                self.assertEqual(image_dimensions(poster.read_bytes()[:30], poster.name), (1920, 1080))
                self.assertEqual((video["width"], video["height"]), ("1920", "1080"))
                track, = page.tracks
                self.assertIn("default", track)
                self.assertEqual((track["kind"], track["srclang"], track["src"]),
                                 ("captions", language, f"../videos/{stem}.vtt"))
                captions = (output / "videos" / f"{stem}.vtt").read_text(encoding="utf-8")
                self.assertTrue(captions.startswith("WEBVTT\n\n"))
                self.assertIn(quotes[1], captions)
                self.assertIn("--> 00:00:44.000", captions)

                gallery = []
                figures = []
                for anchor, image in page.images:
                    name = anchor["data-id"]
                    with self.subTest(image=name):
                        filename = f"{name}-{language}.webp"
                        self.assertEqual(anchor["href"], f"../assets/live-editing/{filename}")
                        self.assertEqual(image["src"], anchor["href"])
                        self.assertTrue(image["alt"].strip())
                        if "thumbnail" in anchor.get("class", "").split():
                            gallery.append(name)
                            self.assertEqual(anchor["data-file"], filename)
                        else:
                            figures.append(name)
                        path = output / "assets" / "live-editing" / filename
                        with path.open("rb") as source:
                            size = image_dimensions(source.read(30), filename)
                        self.assertEqual((int(image["width"]), int(image["height"])), size)
                self.assertEqual(gallery, [
                    "share", "confirm", "invite", "access", "original", "edit", "author",
                    "conflict", "analysis", "mobile", "compare", "draft", "saved",
                ])
                self.assertEqual(figures, ["share", "access", "edit", "conflict", "compare", "saved"])
                self.assertEqual([link["data-id"] for link in page.enlarge], figures)
                self.assertEqual([link["href"] for link in page.enlarge],
                                 [f"../assets/live-editing/{name}-{language}.webp" for name in figures])

    def test_overview_films_match_the_example_passage_and_language(self):
        from scripts.build_public_site import image_dimensions
        from scripts.media_assets import video_asset_sha256

        root = Path(__file__).resolve().parents[1]
        output = _staged_docs_site()
        for language, article, demo, reply in (
            ("en", "what-is-lixity", "demo/report.html#p-21", "it can wait"),
            ("de", "was-ist-lixity-de", "demo/de/report.html#p-24", "der Karren warten kann"),
        ):
            with self.subTest(language=language):
                markup = (output / "blog" / f"{article}.html").read_text(encoding="utf-8")
                self.assertIn(f'href="../{demo}"', markup)
                report, paragraph = demo.split("#")
                text = (output / report).read_text(encoding="utf-8").split(f'id="{paragraph}"', 1)[1]
                self.assertIn(reply, text.split("</p>", 1)[0])
                self.assertIn(reply, markup)
                page = _EditingArticle()
                page.feed(markup)
                page.close()
                video, = page.videos
                track, = page.tracks
                self.assertIn("controls", video)
                self.assertNotIn("autoplay", video)
                self.assertIn("default", track)
                self.assertEqual((track["kind"], track["srclang"]), ("captions", language))
                stem = f"videos/overview-repetition-{language}"
                for suffix, link in (("mp4", page.sources[0]), ("webp", video["poster"]), ("vtt", track["src"])):
                    media = f"{stem}.{suffix}"
                    self.assertEqual(link, f"../{media}?v={video_asset_sha256(root, media)[:12]}")
                poster = output / f"{stem}.webp"
                self.assertEqual(image_dimensions(poster.read_bytes()[:30], poster.name), (1600, 900))
                captions = (output / f"{stem}.vtt").read_text(encoding="utf-8")
                self.assertIn("--> 00:00:40.000", captions)
                self.assertIn('id="walkthrough"', markup)

    def test_blog_articles_meet_editorial_media_chrome_and_substance_guards(self):
        root = Path(__file__).resolve().parents[1]
        blog = root / "docs" / "blog"
        index_html = (blog / "index.html").read_text(encoding="utf-8")
        self.assertGreaterEqual(
            index_html.count('class="blog-card-media"') + index_html.count('class="blog-featured-media"'),
            10,
            "docs/blog/index.html must present visual cards rather than a text-only wall",
        )
        for page in sorted(blog.glob("*.html")):
            name = page.name
            article = page.read_text(encoding="utf-8")
            if name == "index.html" or 'http-equiv="refresh"' in article:
                continue
            with self.subTest(article=name):
                for marker in ("<!-- site-header -->", "<!-- site-footer -->", "<!-- site-back-top -->"):
                    self.assertIn(marker, article, f"{name} must keep {marker} for site sync")
                main_match = re.search(r"<main[^>]*>(.*?)</main>", article, re.DOTALL)
                self.assertIsNotNone(main_match, f"{name} must have a <main> container")
                body = re.sub(r"<footer.*?</footer>", "", main_match.group(1), flags=re.DOTALL)
                self.assertTrue(
                    "<img " in body or "<video " in body,
                    f"{name} must embed at least one verified screenshot, illustration or video",
                )
                plain = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body, flags=re.DOTALL))
                self.assertGreaterEqual(
                    len(plain.split()),
                    250,
                    f"{name} is too short to be a worked blog article (keep short release notes in docs/releases/)",
                )
                for target in re.findall(
                    r'rel="alternate"\s+hreflang="(?:en|de)"\s+href="https://lixity\.de/blog/([^"]+)"',
                    article,
                ):
                    if target == name:
                        continue
                    sibling = blog / target
                    self.assertTrue(sibling.is_file(), f"{name} links to missing hreflang sibling {target}")
                    self.assertIn(
                        f'href="https://lixity.de/blog/{name}"',
                        sibling.read_text(encoding="utf-8"),
                        f"hreflang link between {name} and {target} must be reciprocal",
                    )

    def test_revision_guides_offer_two_readings_and_a_localized_exercise(self):
        from scripts.build_public_site import LANGUAGES, REVISION_GUIDES, ROOT, page_path
        from scripts.public_demos import DEMOS

        catalog = json.loads((ROOT / "src/lixity/ui/assets/workshop.json").read_text(encoding="utf-8"))
        output = _staged_docs_site()
        sitemap = (output / "sitemap.xml").read_text(encoding="utf-8")
        for language in LANGUAGES:
            home = (output / page_path(language)).read_text(encoding="utf-8")
            self.assertEqual(len(REVISION_GUIDES[language]), 4)
            for index, (slug, title) in enumerate(REVISION_GUIDES[language]):
                with self.subTest(language=language, slug=slug):
                    path = f"guides/{slug}.html"
                    self.assertIn(f'href="{path}" lang="{language}" hreflang="{language}"', home)
                    self.assertIn(f"<loc>{SITE}{path}</loc>", sitemap)
                    guide = (output / path).read_text(encoding="utf-8")
                    self.assertIn(f"<h1>{title}</h1>", guide)
                    self.assertEqual(guide.count("<details><summary>"), 2)
                    key = ("plates", "ticket", "stairs", "key")[index]
                    self.assertIn(f'href="../{DEMOS[language].report_path}#workshop-{key}"', guide)
                    lesson = next(item for item in catalog[language]["exercises"] if item["id"] == key)
                    opening = guide.split(f'<blockquote id="{key}"')[1].split("</blockquote>")[0]
                    first, second = [html.unescape(line) for line in re.findall(r"<p>(.*?)</p>", opening)]
                    full = first + "\n\n" + second
                    expected = {
                        "plates": (full, first),
                        "ticket": (first.removeprefix("A · "), second.removeprefix("B · ")),
                        "stairs": (first.removeprefix("A · "), second.removeprefix("B · ")),
                        "key": (full, second + "\n\n" + first),
                    }
                    self.assertEqual((lesson["a"], lesson["b"]), expected[key])
                    for code, guides in REVISION_GUIDES.items():
                        url = f"{SITE}guides/{guides[index][0]}.html"
                        if code != language:
                            self.assertIn(f'hreflang="{code}" href="{guides[index][0]}.html"', guide)
                        self.assertIn(f'hreflang="{code}" href="{url}"', guide)

    def test_chapter_review_is_reachable_from_every_homepage_and_exercise(self):
        from scripts.build_public_site import LANGUAGES, page_path

        output = _staged_docs_site()
        for language in LANGUAGES:
            with self.subTest(language=language):
                target = "de" if language == "de" else "en"
                article = "romankapitel-pruefen-de" if target == "de" else "review-a-chapter"
                home = (output / page_path(language)).read_text(encoding="utf-8")
                self.assertIn(f'href="blog/{article}.html" hreflang="{target}"', home)
                guide = "first-look-de" if target == "de" else "first-look"
                exercise = (output / f"guides/{guide}.html").read_text(encoding="utf-8")
                self.assertIn(f'href="../blog/{article}.html"', exercise)
                self.assertTrue((output / f"blog/{article}.html").is_file())

    def test_german_entry_is_published_linked_and_honest_about_demo_language(self):
        output = _staged_docs_site()
        german = (output / "guides/first-look-de.html").read_text(encoding="utf-8")
        english = (output / "guides/first-look.html").read_text(encoding="utf-8")
        home = (output / "index.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="de"', german)
        self.assertIn('href="guides/first-look.html" hreflang="en"', home)
        self.assertIn('hreflang="de" href="' + SITE + 'guides/first-look-de.html"', english)
        self.assertIn('hreflang="en" href="' + SITE + 'guides/first-look.html"', german)
        self.assertIn('href="../demo/de/report.html"', german)
        self.assertIn('href="../demo/report.html" hreflang="en"', german)
        self.assertIn('src="../screenshots/dashboard-dossier-receipt.webp"', german)
        self.assertIn('href="installation-de.html#desktop"', german)
        self.assertIn('href="installation-de.html#install"', german)
        self.assertTrue((output / "guides/first-look-de.html.md").is_file())

    def test_research_preview_pairs_the_harbour_print_with_each_localized_demo(self):
        from scripts.build_public_site import page_path, render_pages
        from scripts.public_demos import DEMOS

        pages = render_pages()
        for language, demo in DEMOS.items():
            with self.subTest(language=language):
                page = pages[page_path(language)]
                self.assertIn(f'href="{demo.report_path}#research-manager"', page)
                self.assertIn('src="assets/research/hamburg-harbour-1890-1900.jpg"', page)
                self.assertIn('href="https://www.loc.gov/item/2002713695/"', page)

    def test_sandbox_settings_update_labels_and_reject_invalid_limits(self):
        from scripts.build_public_site import ROOT, _render_sandbox, _sandbox_config

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "scripts").mkdir()
            path = root / "scripts/sandbox.json"
            settings = json.loads((ROOT / "scripts/sandbox.json").read_text(encoding="utf-8"))
            settings["limits"].update(shortMax=5, longMin=21, echoCount=6)
            path.write_text(json.dumps(settings), encoding="utf-8")
            config = _sandbox_config(root)
            for labels in config["translations"].values():
                self.assertIn("6–20", labels["m"])
                self.assertIn("6", labels["echoGuide"])
            source = (ROOT / "docs/sandbox/index.html").read_text(encoding="utf-8")
            drafts = {"sample": "</script><sample>"}
            rendered = _render_sandbox(source, config, drafts)
            self.assertNotIn("</script><sample>", rendered)
            self.assertEqual(_render_sandbox(rendered, config, drafts), rendered)
            settings["limits"]["longMin"] = 5
            path.write_text(json.dumps(settings), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "sentence thresholds"):
                _sandbox_config(root)

    def test_workshop_catalog_reorders_both_surfaces_and_validates_references(self):
        from copy import deepcopy
        from unittest.mock import patch

        from scripts import build_public_site as site

        catalog = deepcopy(site.WORKSHOP)
        locales = site._read_locales(site.ROOT)
        pair = next(item for item in catalog["exercises"] if item["kind"] == "pair")
        catalog["exercises"].reverse()
        catalog["featured"] = pair["id"]
        with patch.object(site, "WORKSHOP", catalog):
            pages = site._echo_pages(site.ROOT, locales)
            self.assertEqual(pages, site._echo_pages(site.ROOT, locales))
            for demo in site.DEMOS.values():
                doc = pages[demo.echo_path]
                ids = [item["id"] for item in catalog["exercises"]]
                self.assertEqual(re.findall(r'<li><a href="#([^"]+)">', doc.split('class="workshop-index">')[1]
                                            .split("</ol>")[0]), ids)
                self.assertEqual([x for x in re.findall(r'<h2 id="([^"]+)">', doc) if x in ids], ids)
                self.assertIn(f'href="#{pair["id"]}">', doc.split('class="workshop-index">')[0])
                self.assertEqual(doc.count("<details open>"), 1)
            for field, value, message in (
                ("id", catalog["exercises"][0]["id"], "duplicate"),
                ("id", '"><script>', "anchor"),
                ("first", [0], "paragraphs"),
                ("second", [999], "paragraphs"),
                ("title", "missing_key", "Missing workshop text"),
                ("kind", "invalid", "Unsupported"),
            ):
                with self.subTest(field=field, value=value), patch.dict(pair, {field: value}), self.assertRaisesRegex(
                    ValueError, message
                ):
                    site._echo_pages(site.ROOT, locales)

    def test_homepage_uses_the_selected_editable_pair(self):
        from unittest.mock import patch

        from scripts import build_public_site as site

        locales = site._read_locales(site.ROOT)
        for exercise in site.WORKSHOP["exercises"]:
            with self.subTest(exercise=exercise["id"]), patch.dict(site.WORKSHOP, homePractice=exercise["id"]):
                if not exercise.get("practice"):
                    with self.assertRaisesRegex(ValueError, "editable workshop pair"):
                        site._render_homepages(site.ROOT, locales)
                    continue
                pages = site._render_homepages(site.ROOT, locales)
                for language in locales:
                    home = pages[site.page_path(language)]
                    self.assertIn(f'practice={language}-{exercise["id"]}"', home)
                    self.assertIn(html.escape(locales[language][exercise["title"]]), home)

    def test_workshop_catalog_rejects_duplicate_presets_and_external_routes(self):
        from copy import deepcopy

        from scripts.public_demos import WORKSHOP, load_workshop

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "workshop.json"
            for field in ("preset", "tour", "install"):
                catalog = deepcopy(WORKSHOP)
                catalog["editions"]["en"][field] = (catalog["editions"]["de"]["preset"] if field == "preset"
                                                     else "https://example.invalid/")
                path.write_text(json.dumps(catalog), encoding="utf-8")
                with self.subTest(field=field), self.assertRaises(ValueError):
                    load_workshop(path)

    def test_echo_generation_escapes_embedded_copy_and_rejects_missing_cuts(self):
        from scripts.build_public_site import ROOT, _echo_pages, _read_locales

        locales = _read_locales(ROOT)
        for key in ("echo_link", "echo_draft"):
            locales["de"][key] += "</script><sample>"
        pages = _echo_pages(ROOT, locales)
        for page in ("guides/word-echo-de.html", "sandbox/index.html"):
            self.assertNotIn("</script><sample>", pages[page])
        locales["de"]["echo_sentence"] = "Missing sentence."
        with self.assertRaisesRegex(ValueError, "single cut in de"):
            _echo_pages(ROOT, locales)

    def test_first_look_faq_opens_the_matching_language_and_word(self):
        from scripts.build_public_site import DEMOS, ROOT

        site = _staged_docs_site()
        for code, suffix in (("de", "-de"), ("en", "")):
            with self.subTest(language=code):
                tour = (site / f"guides/first-look{suffix}.html").read_text(encoding="utf-8")
                faq = tour.split('id="faq"', 1)[1]
                word = json.loads((ROOT / f"docs/locales/{code}.json").read_text(encoding="utf-8"))["echo_word"]
                self.assertIn(f"lang={code}&amp;preset={DEMOS[code].draft_preset}", faq)
                self.assertIn(word.lower(), faq.lower())

    def test_echo_exercise_connects_localized_demo_homepage_and_original(self):
        from scripts.build_public_site import DEMOS, page_path

        output = _staged_docs_site()
        sandbox = (output / "sandbox/index.html").read_text(encoding="utf-8")
        for code, demo in DEMOS.items():
            with self.subTest(language=code):
                guide = (output / demo.echo_path).read_text(encoding="utf-8")
                home = (output / page_path(code)).read_text(encoding="utf-8")
                report = (output / demo.report_path).read_text(encoding="utf-8")
                self.assertIn(f'href="{demo.echo_path}"', home)
                self.assertIn('href="#workshop"', report)
                self.assertIn('id="writing-workshop"', report)
                self.assertIn(f'href="../{demo.report_path}"', guide)
                self.assertIn(f'preset={demo.draft_preset}"', guide)
                self.assertIn(f'"{demo.draft_preset}":', sandbox)
                self.assertIn("data-no-analytics", sandbox)
                self.assertEqual(guide.count('class="echo-word"'), 5)
                for other in DEMOS.values():
                    self.assertIn(f'hreflang="{other.language}" href="{SITE}{other.echo_path}"', guide)

    def test_demo_uses_the_native_rail_for_guidance(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        document = (docs / "demo/report.html").read_text(encoding="utf-8")
        rail = document.split('<div class="workspace-shell">', 1)[1].split('<!--dashboard-freshness-->', 1)[0]
        self.assertIn('id="demo-quick-start"><summary>Try the draft examples</summary>', rail)
        tense = re.search(
            r'<a href="#(p-\d+)" data-review-passage="1" data-review-tense="1" '
            r'data-line="(\d+)" data-target="\1">Find the tense slip</a>', rail,
        )
        self.assertIsNotNone(tense)
        self.assertIn(f'id="{tense[1]}" data-start="{tense[2]}"', document)
        self.assertIn('class="site-read-only-notice"', rail)
        self.assertIn('<a href="../">About Lixity</a>', document)
        self.assertNotIn('<nav class="site-return"', document)
        self.assertNotIn('<a class="site-back-top"', document)

    def test_public_navigation_preserves_workspace_and_report_classes(self):
        from scripts.example_publications import _insert_notice, _site_navigation

        for mode in ("lixity-workspace", "lixity-report"):
            with self.subTest(mode=mode):
                content = (
                    '<div class="workspace-shell"><header>Example</header>'
                    '<div id="workspace-navigation-content">'
                    '<nav class="view-navigation"></nav>'
                    '<details id="project-actions"><summary>Project actions</summary>'
                    '<nav id="project-controls"><div><button>Open</button></div></nav>'
                    '</details></div></div><!--dashboard-freshness-->'
                ) if mode == "lixity-workspace" else '<header>Example</header>'
                page = _site_navigation(
                    f'<html><head></head><body id="top" class="{mode}">'
                    '<div class="page">' + content + '<main>Manuscript</main></div></body></html>',
                    "Example",
                )
                body = page.split("<body", 1)[1].split(">", 1)[0]
                self.assertEqual(body.count('class="'), 1)
                self.assertIn(f'class="{mode} site-page"', body)
                self.assertIn('tabindex="-1"', body)
                page = _insert_notice(page, '<section id="demo-notice">About</section>')
                if mode == "lixity-workspace":
                    self.assertLess(page.index('class="site-return"'), page.index('class="workspace-shell"'))
                    self.assertIn('</details></div></div><section id="demo-notice">', page)
                    self.assertIn('</section><!--dashboard-freshness--><main>', page)
                else:
                    self.assertIn('</header><section id="demo-notice">About</section><main>', page)

    def test_report_title_replacement_ignores_embedded_svg_script_literals(self):
        from scripts.example_publications import _replace_title

        report = '<html><head><title>Original</title></head><body><script>var svg = "<title>Feature</title>";</script></body></html>'
        self.assertEqual(_replace_title(report, "Research & maps"), report.replace(
            "<title>Original</title>", "<title>Research &amp; maps</title>",
        ))

    def test_legacy_research_page_redirects_to_the_single_workspace(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        document = (docs / "demo/research.html").read_text(encoding="utf-8")
        head = PageHead()
        head.feed(document)
        self.assertEqual([link["href"] for link in head.links if link.get("rel") == "canonical"],
                         [SITE + "demo/report.html"])
        self.assertRegex(head.meta.get("refresh", [""])[0], r"(?i)^0;\s*url=report\.html#research-manager$")
        self.assertIn('href="report.html#research-manager"', document)
        self.assertNotIn('id="research-manager"', document)
        self.assertLess(len(document.encode("utf-8")), 8_000, "The old URL is a compatibility page, not a second workspace")

    def test_german_short_path_redirects_to_the_canonical_homepage(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        document = (docs / "de/index.html").read_text(encoding="utf-8")
        head = PageHead()
        head.feed(document)
        self.assertEqual([link["href"] for link in head.links if link.get("rel") == "canonical"],
                         [SITE + "index-de.html"])
        self.assertRegex(head.meta.get("refresh", [""])[0], r"(?i)^0;\s*url=\.\./index-de\.html$")
        self.assertIn('href="../index-de.html"', document)
        self.assertLess(len(document.encode("utf-8")), 8_000, "The short path is a redirect, not a second homepage")

    def test_retired_articles_point_to_live_pages_outside_the_blog_feed(self):
        output = _staged_docs_site()
        feed = ET.parse(output / "blog/feed.xml")  # noqa: S314
        index = PageHead()
        index.feed((output / "blog/index.html").read_text(encoding="utf-8"))
        retired = []
        active = []
        for page in (output / "blog").glob("*.html"):
            head = PageHead()
            head.feed(page.read_text(encoding="utf-8"))
            url = SITE + "blog/" + page.name
            if not head.meta.get("refresh"):
                if page.name != "index.html":
                    active.append(url)
                continue
            retired.append(page.name)
            refresh, = head.meta["refresh"]
            self.assertTrue(refresh.startswith("0; url="), page)
            target = refresh.removeprefix("0; url=")
            destination = urldefrag(urljoin(url, target)).url
            self.assertIn(target, head.anchors, page)
            self.assertIn("noindex,follow", head.meta.get("robots", []), page)
            self.assertEqual([link["href"] for link in head.links if link.get("rel") == "canonical"], [destination])
            target_path = output / destination.removeprefix(SITE)
            self.assertTrue(destination.startswith(SITE) and target_path.is_file(), page)
        self.assertTrue(retired)
        self.assertTrue(set(retired).isdisjoint(index.anchors))
        self.assertCountEqual([node.text for node in feed.findall("{*}entry/{*}id")], active)

    def test_public_demos_do_not_advertise_workspace_routes(self):
        # Search Console attributed these apparent document paths to the reader.
        assets = _staged_docs_site() / "demo/assets"
        route = re.compile(
            r"""["']/((?:research-record-prepare|paragraph-evidence|marker-|manuscript-import-preview|"""
            r"""project-paths|site-preflight|api/|api/site-resource|api/research/media)(?=["'?]))"""
        )
        for bundle in ("publication.js", "report.js"):
            self.assertEqual(route.findall((assets / bundle).read_text(encoding="utf-8")), [], bundle)

        for page in assets.parent.rglob("*.html"):
            markup = page.read_text(encoding="utf-8")
            self.assertIsNone(route.search(markup), page)
            self.assertNotIn('"/api/', markup, page)

    def test_sitemap_covers_published_html_canonicals(self):
        output = _staged_docs_site()
        navigation = {}
        for page in output.rglob("*.html"):
            if page.relative_to(output).as_posix() in ("demo/research.html", "de/index.html"):
                continue  # Tested compatibility redirects share their destination's canonical.
            head = PageHead()
            head.feed(page.read_text(encoding="utf-8"))
            directives = {rule.strip().lower() for policy in head.meta.get("robots", []) for rule in policy.split(",")}
            if "noindex" not in directives:
                canonical, = [link["href"] for link in head.links if link.get("rel") == "canonical"]
                self.assertNotIn(canonical, navigation)
                navigation[canonical] = {urldefrag(urljoin(canonical, href)).url for href in head.anchors}
        # This XML is maintained repository content, never an imported document.
        listed = [node.text for node in ET.parse(output / "sitemap.xml")  # noqa: S314
                  .findall("{*}url/{*}loc")]
        self.assertEqual(len(listed), len(set(listed)))
        self.assertCountEqual(listed, navigation.keys())

        # A disconnected group can have inbound links on every page.
        reachable = set()
        pending = {SITE}
        while pending:
            current = pending.pop()
            reachable.add(current)
            pending.update((navigation[current] & navigation.keys()) - reachable)
        self.assertFalse(set(listed) - reachable, f"Unreachable from home: {sorted(set(listed) - reachable)}")

        tree = ET.parse(output / "sitemap.xml")  # noqa: S314
        sitemap_text = (output / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("sitemap-image/1.1", sitemap_text)
        self.assertIn("sitemap-video/1.1", sitemap_text)
        image_ns = "{http://www.google.com/schemas/sitemap-image/1.1}"
        video_ns = "{http://www.google.com/schemas/sitemap-video/1.1}"
        prefix = "https://lixity.de/"
        media = [node.text for node in tree.getroot().findall(f".//{image_ns}image/{image_ns}loc")]
        media += [node.text for node in tree.getroot().findall(f".//{video_ns}video/{video_ns}content_loc")]
        media += [node.text for node in tree.getroot().findall(f".//{video_ns}video/{video_ns}thumbnail_loc")]
        self.assertTrue(media, "sitemap media entries")
        for url in media:
            self.assertTrue(url.startswith(prefix), url)
            self.assertTrue((output / url[len(prefix):]).is_file(), url)
        self.assertEqual(
            (output / "sitemap.xml").read_bytes(), (output / "sitemap-alt.xml").read_bytes(),
            "The fallback sitemap must stay identical to the submitted one",
        )

    def test_custom_domain_uses_published_urls_and_preserves_reviewed_demo_content(self):
        from scripts.public_demos import DEMOS, SHARED_DEMO_ASSETS, SHARED_DEMO_MEDIA

        root = Path(__file__).resolve().parents[1]
        docs = root / "docs"
        apex_site = _staged_docs_site()
        for name in ("index.html", "blog/feed.xml", "sitemap.xml", "demo/manifest.json"):
            self.assertEqual((apex_site / name).read_bytes(), (docs / name).read_bytes(), name)
        self.assertNotIn(b"Deployment note", (apex_site / "robots.txt").read_bytes())

        new_base = CUSTOM_PAGES_BASE_URL
        sitemap = (apex_site / "sitemap.xml").read_bytes()
        self.assertEqual(sitemap, (apex_site / "sitemap-alt.xml").read_bytes())
        apex_urls = [(node.text or "") for node in ET.parse(apex_site / "sitemap.xml").findall("{*}url/{*}loc")]  # noqa: S314
        demo_urls = {language: new_base + demo.report_path for language, demo in DEMOS.items()}
        self.assertLessEqual(set(demo_urls.values()), set(apex_urls))
        self.assertEqual((apex_site / "robots.txt").read_text(encoding="utf-8").splitlines()[-1],
                         f"Sitemap: {new_base}sitemap.xml")
        self.assertNotIn("policy template", (apex_site / "robots.txt").read_text(encoding="utf-8"))

        for relative, canonical in (
            ("index.html", new_base),
            ("index-de.html", new_base + "index-de.html"),
            ("guides/support.html", new_base + "guides/support.html"),
            ("sandbox/index.html", new_base + "sandbox/index.html"),
            *((demo.report_path, demo_urls[language]) for language, demo in DEMOS.items()),
            ("demo/research.html", new_base + "demo/report.html"),
        ):
            head = PageHead()
            head.feed((apex_site / relative).read_text(encoding="utf-8").split("</head>", 1)[0])
            self.assertEqual([link["href"] for link in head.links if link.get("rel") == "canonical"],
                             [canonical], relative)
            self.assertTrue(all(link["href"].startswith(new_base) for link in head.links
                                if link.get("rel") == "alternate" and "hreflang" in link), relative)
            if "og:url" in head.meta:
                self.assertEqual(head.meta["og:url"], [canonical], relative)

        for language, demo in DEMOS.items():
            with self.subTest(demo=language):
                document = (apex_site / demo.report_path).read_text(encoding="utf-8")
                head = PageHead()
                head.feed(document.split("</head>", 1)[0])
                self.assertIn(f'<html lang="{language}"', document)
                self.assertEqual({link["hreflang"]: link["href"] for link in head.links
                                  if link.get("rel") == "alternate" and "hreflang" in link},
                                 {**demo_urls, "x-default": demo_urls["en"]})
                manifest = json.loads((apex_site / demo.manifest_path).read_bytes())
                self.assertEqual(manifest["analysis"]["language"], language)
                self.assertEqual(manifest["project"]["language"], language)
                self.assertEqual(manifest["manuscript"]["source_sha256"],
                                 hashlib.sha256((root / demo.manuscript).read_bytes()).hexdigest())
                for capability in ("analysis", "research", "read_only"):
                    self.assertTrue(manifest["capabilities"][capability], capability)

        bundles = {demo.directory for demo in DEMOS.values()}
        bundles.update(f"{demo.directory}/{mode}" for demo in DEMOS.values() for mode in demo.publication_modes)
        for bundle in sorted(bundles):
            staged_bundle = apex_site / bundle
            manifest = json.loads((staged_bundle / "manifest.json").read_bytes())
            for name, record in manifest["files"].items():
                staged_path = (apex_site / "demo" / name) if name in SHARED_DEMO_ASSETS else (staged_bundle / name)
                staged = staged_path.read_bytes()
                source_bundle = "demo" if (name.startswith("licenses/") or name in SHARED_DEMO_ASSETS) else bundle
                source_path = docs / SHARED_DEMO_MEDIA.get(name, f"{source_bundle}/{name}")
                if name in SHARED_DEMO_MEDIA or (name in SHARED_DEMO_ASSETS and bundle != "demo"):
                    self.assertFalse((docs / bundle / name).exists(), name)
                if name in SHARED_DEMO_ASSETS and bundle != "demo":
                    self.assertFalse((staged_bundle / name).exists(), name)
                self.assertEqual(staged, source_path.read_bytes(), name)
                self.assertEqual(record, {"sha256": hashlib.sha256(staged).hexdigest(),
                                          "byte_length": len(staged)}, name)

    def test_pages_preview_serves_and_removes_its_staged_tree(self):
        from unittest.mock import patch

        from scripts import stage_pages

        root = Path(__file__).resolve().parents[1]
        with patch.object(stage_pages, "ThreadingHTTPServer") as bind:
            server = bind.return_value.__enter__.return_value
            server.server_port = 8000

            def stop_preview():
                address, handler = bind.call_args.args
                self.assertEqual(address, ("127.0.0.1", 0))
                output = Path(handler.keywords["directory"])
                self.assertTrue((output / "index-de.html").is_file())
                self.assertTrue((output / "videos/product-tour-de.vtt").is_file())
                self.assertFalse((output / ".planning").exists())
                raise KeyboardInterrupt

            server.serve_forever.side_effect = stop_preview
            stage_pages._serve_preview(root, SITE, 0)
            output = Path(bind.call_args.args[1].keywords["directory"])
            self.assertFalse(output.parent.exists())

    def test_pages_staging_rejects_other_base_urls(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            for base in ("http://lixity.de/", "https://www.lixity.de/", "https://lixity.de/other/",
                         "https://lixity.de/?other", "https://mfahsold.github.io/lixity/", "https://lixity.de//"):
                with self.subTest(base=base), self.assertRaisesRegex(ValueError, "supported public site"):
                    stage(docs, output, base_url=base)
                self.assertFalse(output.exists())

    def test_social_sharing_uses_distinct_landscape_previews(self):
        from scripts.build_public_site import (
            PREVIEW_BYTE_LIMIT,
            PREVIEW_SOURCES,
            home_share_card_alt,
            home_share_card_path,
            preview_path,
        )
        from scripts.public_demos import DEMOS

        output = _staged_docs_site()
        localized_reports = {demo.report_path: language for language, demo in DEMOS.items()
                             if language not in {"en", "de"}}
        checked = 0
        images: dict[str, list[str]] = {}
        for page in sorted(output.rglob("*.html")):
            relative = page.relative_to(output).as_posix()
            if relative in ("demo/research.html", "de/index.html"):
                continue  # Compatibility redirect; canonical points to the destination page.
            if relative.startswith("guides/metrics/"):
                continue  # noindex utility reference; not a sharing target.
            text = page.read_text(encoding="utf-8")
            head = text.split("</head>", 1)[0]
            if relative.startswith("blog/") and 'http-equiv="refresh"' in head:
                continue  # Retired article signposts are tested separately.
            # A crawler may read only the opening bytes and never run JavaScript.
            prefix = (head.encode("utf-8")[:8192].rpartition(b">")[0] + b">").decode("utf-8")
            page_head = PageHead()
            page_head.feed(prefix)
            meta = page_head.meta
            for key in meta:
                if key.startswith(("og:", "twitter:")):
                    attribute = "property" if key.startswith("og:") else "name"
                    self.assertIn(f'<meta {attribute}="{key}"', prefix, relative)
            links = [link["href"] for link in page_head.links if link.get("rel") == "canonical"]
            self.assertEqual(len(links), 1, f"{relative}: exactly one canonical")
            self.assertEqual(meta.get("og:url"), links, relative)
            self.assertEqual(meta.get("twitter:card"), ["summary_large_image"], relative)
            for key in ("title", "description", "image", "image:alt"):
                values = meta.get("og:" + key, [])
                self.assertEqual(len(values), 1, f"{relative}: expected one early og:{key}")
                self.assertTrue(values[0].strip(), f"{relative}: empty og:{key}")
                self.assertEqual(meta.get("twitter:" + key), values, f"{relative}: Twitter {key}")
            og_image = meta["og:image"][0]
            self.assertTrue(og_image.startswith(SITE), f"{relative}: og:image must be apex")
            self.assertEqual(meta.get("og:image:secure_url"), [og_image], relative)
            self.assertEqual(meta.get("og:image:type"), ["image/png"], relative)
            image_path = output / og_image.removeprefix(SITE)
            self.assertTrue(image_path.is_file(), f"{relative}: preview file missing")
            self.assertLessEqual(image_path.stat().st_size, PREVIEW_BYTE_LIMIT,
                                 f"{relative}: oversized preview {og_image}")
            with image_path.open("rb") as stream:
                header = stream.read(24)
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n", relative)
            width, height = struct.unpack(">II", header[16:24])
            self.assertEqual(meta.get("og:image:width"), [str(width)], relative)
            self.assertEqual(meta.get("og:image:height"), [str(height)], relative)
            self.assertGreaterEqual(width, 1000, f"{relative}: preview too narrow")
            self.assertGreaterEqual(height, 500, f"{relative}: preview too short")
            self.assertGreaterEqual(width, height, f"{relative}: preview must be landscape")
            self.assertLessEqual(width, 4 * height, f"{relative}: preview too wide")
            if language := localized_reports.get(relative):
                copy = json.loads((Path(__file__).resolve().parents[1] / "docs" / "locales"
                                   / f"{language}.json").read_text(encoding="utf-8"))
                self.assertEqual(og_image, SITE + home_share_card_path(language))
                self.assertEqual(meta["og:image:alt"], [home_share_card_alt(copy)])
            if relative.startswith("blog/") and relative != "blog/index.html":
                for prop in ("article:published_time", "article:modified_time",
                             "article:author", "article:section"):
                    self.assertIn(f'property="{prop}"', head, f"{relative}: missing {prop}")
            images.setdefault(og_image, []).append(relative)
            checked += 1
        self.assertGreater(checked, 30, "social check must cover published pages")
        # Distinct sections must not all share one fallback image.
        self.assertGreater(len(images), 5, "share previews must vary by page")

        previews = {preview_path(source) for source in PREVIEW_SOURCES}
        self.assertEqual(len(previews), len(PREVIEW_SOURCES), "preview paths must be unique")
        self.assertEqual(previews, {path.relative_to(output).as_posix()
                                    for path in (output / "assets/previews").glob("*.png")})
        for source in PREVIEW_SOURCES:
            preview = preview_path(source)
            self.assertIn(SITE + preview, images, f"unused preview: {preview}")
            self.assertNotIn(SITE + source, images, f"uncompressed preview: {source}")
            with (output / source).open("rb") as original, (output / preview).open("rb") as compact:
                self.assertEqual(original.read(24), compact.read(24), f"PNG dimensions: {preview}")

    def test_preview_encoder_failure_preserves_existing_cards(self):
        from unittest.mock import patch

        from scripts import make_screenshots
        from scripts.build_public_site import PREVIEW_BYTE_LIMIT, PREVIEW_SOURCES, preview_path

        with tempfile.TemporaryDirectory() as directory:
            docs = Path(directory).resolve()
            sources = PREVIEW_SOURCES[:2]
            targets = [docs / preview_path(item) for item in sources]
            png = (_staged_docs_site() / preview_path(sources[0])).read_bytes()
            for relative, target in zip(sources, targets, strict=True):
                source = docs / relative
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(png)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"previous")

            encoded = {target.name: png for target in targets}

            def encode(command, **_kwargs):
                output = Path(command[-1])
                output.write_bytes(encoded[output.name])

            with (patch.object(make_screenshots, "PREVIEW_SOURCES", sources),
                  patch.object(shutil, "which", return_value="ffmpeg"),
                  patch.object(subprocess, "run", side_effect=encode)):
                for second, message in ((png + bytes(PREVIEW_BYTE_LIMIT), "exceeds"),
                                        (png[:16] + struct.pack(">II", 20, 10), "dimensions changed")):
                    encoded[targets[1].name] = second
                    with self.assertRaisesRegex(ValueError, message):
                        make_screenshots.build_link_previews(docs)
                    self.assertEqual([path.read_bytes() for path in targets], [b"previous"] * 2)
                encoded[targets[1].name] = png
                make_screenshots.build_link_previews(docs)
            self.assertEqual([path.read_bytes() for path in targets], [png] * 2)
            self.assertCountEqual(targets[0].parent.iterdir(), targets)

    def test_only_product_paths_are_published(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "docs"
            public = ("index.html", "index-de.html", "USAGE.md", "guides/install.html", "assets/site.css",
                      "blog/article.html",
                      "assets/research/hamburg-free-port-1900.jpg",
                      "assets/research/hamburg-harbour-1890-1900.jpg", "assets/research/sources.json",
                      "demo/report.html", "demo/research.html",
                      "demo/warehouse-4-editor.pdf", "demo/warehouse-4-book.pdf",
                      "demo/warehouse-4-sheet.pdf", "demo/warehouse-4-report.pdf",
                      "demo/warehouse-4-document.pdf", "demo/warehouse-4-dossier.pdf",
                      "research/USAGE.md", "research/examples/synthetic-source.txt",
                      "screenshots/public.png", "sitemap.xml", ".nojekyll",
                      "examples/novel.html", "examples/novel-report.pdf")
            private = ("index-draft.html", "superpowers/plans/task.md", "archive/wave2-plan.md", "notes.md",
                       "GROWTH_REVIEW.md", "SECURITY_REVIEW.md",
                       ".planning/secret.md", "research/.scratch/session.md",
                       "screenshots/local.log", "private/source.txt")
            private += ("blog/session-notes.md",)
            private += ("assets/research/unreviewed.jpg", "demo/local-source.json", "demo/research-data.json")
            private += ("demo/unapproved.html", "demo/source.md", "demo/output.json",
                        "demo/archive.zip", "demo/helpers/input.html", "demo/private.pdf",
                        "demo/warehouse-4-draft.pdf", "demo/zz/report.html", "demo/zz/manifest.json")
            for name in public + private:
                path = docs / name
                path.parent.mkdir(parents=True, exist_ok=True)
                if name in {"guides/install.html", "blog/article.html"}:
                    path.write_text("<main><h1>Synthetic</h1></main>", encoding="utf-8")
                else:
                    path.write_bytes(b"synthetic fixture")
            (docs / "screenshots/manifest.json").write_text(json.dumps({
                "schema_version": "lixity-screenshot-catalog/1",
                "images": [{"file": "public.png", "role": "reference", "question": "How?",
                            "alt": "Synthetic", "caption": "Synthetic example.",
                            "destination": "guides/install.html"}],
            }))
            public += ("screenshots/manifest.json",)
            demo_members = {
                name.removeprefix("demo/"): (docs / name).read_bytes()
                for name in public if name.startswith("demo/") and name != "demo/research.html"
            }
            (docs / "demo/manifest.json").write_text(json.dumps({
                "schema_version": "lixity-read-only-site/1",
                "entrypoint": "report.html",
                "files": {name: {"sha256": hashlib.sha256(content).hexdigest(), "byte_length": len(content)}
                          for name, content in demo_members.items()},
            }))
            public += ("demo/manifest.json",)
            output = root / "site"
            count = stage(docs, output)
            published = {str(path.relative_to(output)).replace("\\", "/")
                         for path in output.rglob("*") if path.is_file()}
            self.assertEqual(
                published,
                set(public) | {
                    "assets/design-tokens.css",
                    "assets/components.css",
                    "sitemap-alt.xml",
                    "guides/install.html.md",
                    "blog/article.html.md",
                },
            )
            self.assertEqual(count, len(published))
            with self.assertRaises(FileExistsError):
                stage(docs, output)

    def test_bing_ownership_proof_is_published_verbatim_at_the_apex(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "docs"
            docs.mkdir()
            proof = b'<?xml version="1.0"?>\r\n<users><user>synthetic</user></users>\r\n'
            (docs / "BingSiteAuth.xml").write_bytes(proof)
            (docs / "local-verification.xml").write_bytes(b"unpublished fixture")
            output = root / "site"
            stage(docs, output, base_url="https://lixity.de/")
            self.assertEqual((output / "BingSiteAuth.xml").read_bytes(), proof)
            self.assertFalse((output / "local-verification.xml").exists())

    def test_screenshot_manifest_excludes_unreviewed_images(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "docs"
            shots = docs / "screenshots"
            shots.mkdir(parents=True)
            (shots / "selected.png").write_bytes(b"reviewed synthetic image")
            (shots / "selected-de.png").write_bytes(b"reviewed German variant")
            (shots / "selected-fr.png").write_bytes(b"unreviewed French variant")
            (shots / "unused.png").write_bytes(b"unreviewed synthetic image")
            (shots / "selected.webp").write_bytes(b"derived hero WebP")
            (shots / "selected-de.webp").write_bytes(b"derived German WebP")
            (shots / "unused.webp").write_bytes(b"unreviewed derivative")
            (shots / "manifest.json").write_text(json.dumps({
                "schema_version": "lixity-screenshot-catalog/1",
                "images": [{"file": "selected.png", "locales": "de", "role": "lead", "question": "What was counted?",
                            "alt": "Synthetic count", "caption": "Inspect the count.",
                            "destination": "guides/first-look.html"}],
            }))
            stage(docs, root / "site")
            self.assertTrue((root / "site/screenshots/selected.png").exists())
            self.assertTrue((root / "site/screenshots/selected-de.png").exists())
            self.assertTrue((root / "site/screenshots/selected.webp").exists())
            self.assertTrue((root / "site/screenshots/selected-de.webp").exists())
            self.assertFalse((root / "site/screenshots/selected-fr.png").exists())
            self.assertFalse((root / "site/screenshots/unused.png").exists())
            self.assertFalse((root / "site/screenshots/unused.webp").exists())
            self.assertTrue((root / "site/screenshots/manifest.json").exists())
            (shots / "selected-de.png").unlink()
            with self.assertRaisesRegex(ValueError, "reviewed localized screenshot"):
                stage(docs, root / "incomplete")

    def test_outreach_package_contains_reviewed_media_and_integrity_metadata(self):
        from scripts.build_public_site import home_share_card_path, tour_share_url
        from scripts.make_screenshots import build_outreach_package
        from scripts.make_videos import SOCIAL_CLIPS
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shots = root / "docs/screenshots"
            shots.mkdir(parents=True)
            videos = root / "docs/videos"
            videos.mkdir()
            for name, _, _, _ in SOCIAL_CLIPS:
                (videos / name).write_bytes(name.encode())
            (videos / "unreviewed.mp4").write_bytes(b"not a social clip")
            entries = []
            for name, role in (("lead.png", "lead"), ("reference.png", "reference")):
                (shots / name).write_bytes(name.encode())
                entries.append({"file": name, "role": role, "question": "What was counted?",
                                "alt": "Synthetic count", "caption": "Inspect the count.",
                                "destination": "guides/first-look.html"})
            (shots / "manifest.json").write_text(json.dumps({
                "schema_version": "lixity-screenshot-catalog/1", "images": entries,
            }))
            (shots / "private-note.txt").write_text("Not a publication input")
            stage(root / "docs", root / "site")
            self.assertTrue((root / "site/videos" / SOCIAL_CLIPS[0][0]).is_file())
            self.assertFalse((root / "site/videos/unreviewed.mp4").exists())
            locales = root / "docs/locales"
            locales.mkdir()
            (locales / "en.json").write_text(json.dumps({
                "headline": "Revise a novel", "preview": "The Lixity workspace.",
                "film_title": "A manuscript tour", "film_context": "Open one marked passage.",
            }))
            card = root / "docs" / home_share_card_path("en")
            card.parent.mkdir(parents=True)
            card.write_bytes(b"reviewed social card")
            output = root / "package"
            build_outreach_package(root / "docs", output)
            self.assertTrue((output / "images/lead.png").is_file())
            self.assertFalse((output / "images/reference.png").exists())
            self.assertFalse((output / "private-note.txt").exists())
            data = json.loads((output / "manifest.json").read_text())
            self.assertEqual(data["state"], "draft-unpublished")
            self.assertEqual(data["tour_url"], tour_share_url("en"))
            self.assertEqual(data["images"][0]["sha256"], hashlib.sha256(b"lead.png").hexdigest())
            self.assertEqual((output / "images" / card.name).read_bytes(), card.read_bytes())
            self.assertEqual({item["file"] for item in data["clips"]}, {name for name, _, _, _ in SOCIAL_CLIPS})
            for item in data["clips"]:
                clip = output / "videos" / item["file"]
                self.assertEqual(item["sha256"], hashlib.sha256(clip.read_bytes()).hexdigest())
            self.assertFalse((output / "videos/unreviewed.mp4").exists())
            self.assertIn("What was counted?", (output / "README.md").read_text())
            with self.assertRaises(FileExistsError):
                build_outreach_package(root / "docs", output)

    def test_demo_publishes_only_verified_production_bundle_members(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "docs"
            members = {"report.html": b"<html>Reviewed demo</html>",
                       "assets/sources/" + "a" * 64 + ".jpg": b"reviewed source image",
                       "licenses/Lixity-LICENSE": b"reviewed license"}
            for name, content in members.items():
                target = docs / "demo" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            from scripts.public_demos import SHARED_DEMO_MEDIA

            alias, canonical = next(
                (name, path) for name, path in SHARED_DEMO_MEDIA.items() if name.endswith(".jpg")
            )
            shared_image = docs / canonical
            shared_image.parent.mkdir(parents=True, exist_ok=True)
            shared_image.write_bytes(b"shared reviewed image")
            members[alias] = shared_image.read_bytes()
            excluded = docs / "demo/assets/sources" / ("b" * 64 + ".jpg")
            excluded.write_bytes(b"unlisted local image")
            (docs / "demo/warehouse-4-book.pdf").write_bytes(b"stale unlisted PDF")
            manifest = {"schema_version": "lixity-read-only-site/1", "entrypoint": "report.html", "files": {
                name: {"sha256": hashlib.sha256(content).hexdigest(), "byte_length": len(content)}
                for name, content in members.items()}}
            (docs / "demo/manifest.json").write_text(json.dumps(manifest))
            localized = docs / "demo/de"
            localized.mkdir()
            (localized / "report.html").write_bytes(members["report.html"])
            localized_manifest = {**manifest, "files": {
                name: manifest["files"][name] for name in ("report.html", "licenses/Lixity-LICENSE")}}
            localized_manifest_path = localized / "manifest.json"
            reviewed_manifest = json.dumps(localized_manifest)
            localized_manifest_path.write_text(reviewed_manifest)
            output = root / "published"
            stage(docs, output)
            published = {path.relative_to(output / "demo").as_posix()
                         for path in (output / "demo").rglob("*") if path.is_file()}
            self.assertEqual(published, {
                *members, "manifest.json", "de/report.html", "de/manifest.json", "de/licenses/Lixity-LICENSE"})
            self.assertEqual(
                (output / "demo/de/licenses/Lixity-LICENSE").read_bytes(), members["licenses/Lixity-LICENSE"])
            localized_manifest["files"]["licenses/Lixity-LICENSE"] = {"byte_length": 0, "sha256": "0" * 64}
            localized_manifest_path.write_text(json.dumps(localized_manifest))
            with self.assertRaisesRegex(ValueError, "checksum"):
                stage(docs, root / "invalid-license")
            localized_manifest_path.write_text(reviewed_manifest)
            self.assertEqual((output / "demo" / alias).read_bytes(), members[alias])
            shared_image.write_bytes(b"changed canonical image")
            with self.assertRaisesRegex(ValueError, "checksum"):
                stage(docs, root / "changed-canonical")
            shared_image.write_bytes(members[alias])
            excluded.rename(excluded.with_suffix(".png"))
            (docs / "demo" / next(name for name in members if name.endswith(".jpg"))).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "checksum|changed"):
                stage(docs, root / "changed")

    def test_local_documents_are_excluded_inside_public_subtrees(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "docs"
            private = (
                "guides/private/notes.html", "examples/Confidential/agreement.pdf",
                "research/secrets/settings.json", "research/client_secret.json",
                "research/client_secret_DEMO.json", "research/credentials.json",
                "research/credentials-local/settings.json",
            )
            public = ("guides/private-writing.html", "research/USAGE.md", "examples/report.pdf")
            for name in (*private, *public):
                path = docs / name
                path.parent.mkdir(parents=True, exist_ok=True)
                content = b"<main><h1>Synthetic</h1></main>" if name.endswith(".html") else b"synthetic fixture"
                path.write_bytes(content)
            output = root / "site"
            stage(docs, output)
            for name in private:
                self.assertFalse((output / name).exists(), name)
            self.assertFalse((output / "guides/private/notes.html.md").exists())
            for name in public:
                expected = b"<main><h1>Synthetic</h1></main>" if name.endswith(".html") else b"synthetic fixture"
                self.assertEqual((output / name).read_bytes(), expected)
            self.assertEqual(
                (output / "guides/private-writing.html.md").read_text(encoding="utf-8"),
                "# Synthetic\n",
            )

    def test_symlink_cannot_publish_external_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "docs"
            docs.mkdir()
            source = root / "private.txt"
            source.write_text("synthetic private content", encoding="utf-8")
            try:
                (docs / "index.html").symlink_to(source)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable on this platform")
            with self.assertRaisesRegex(ValueError, "Symlink"):
                stage(docs, root / "site")

    def test_symlinked_docs_root_is_rejected_with_and_without_checkout_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            actual_docs = root / "external-docs"
            actual_docs.mkdir()
            (actual_docs / "index.html").write_text("<html>external fixture</html>", encoding="utf-8")
            docs = root / "docs"
            try:
                docs.symlink_to(actual_docs, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable on this platform")
            for checkout_root in (None, root):
                with self.subTest(checkout_root=checkout_root):
                    output = root / ("site-default" if checkout_root is None else "site-explicit")
                    with self.assertRaisesRegex(ValueError, "Symlink in documentation source root"):
                        stage(docs, output, checkout_root=checkout_root)
                    self.assertFalse(output.exists())

    def test_explicit_checkout_requires_its_canonical_docs_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkout = root / "checkout"
            (checkout / "docs").mkdir(parents=True)
            (checkout / "docs/index.html").write_text("<html>checkout fixture</html>", encoding="utf-8")
            unrelated = root / "unrelated-docs"
            unrelated.mkdir()
            (unrelated / "index.html").write_text("<html>unrelated fixture</html>", encoding="utf-8")
            output = root / "site"
            with self.assertRaisesRegex(ValueError, "canonical docs directory"):
                stage(unrelated, output, checkout_root=checkout)
            self.assertFalse(output.exists())

    def test_staging_uses_canonical_css_from_target_checkout_root(self):
        repo_root = Path(__file__).resolve().parents[1]
        repo_tokens = (repo_root / "src/lixity/ui/assets/design-tokens.css").read_bytes()
        repo_components = (repo_root / "src/lixity/ui/assets/components.css").read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            checkouts = {
                "a": (
                    b"<html><body>checkout-a</body></html>\n",
                    b":root { --synthetic-checkout: a; }\n",
                    b".synthetic-a { display: block; }\n",
                ),
                "b": (
                    b"<html><body>checkout-b</body></html>\n",
                    b":root { --synthetic-checkout: b; }\n",
                    b".synthetic-b { display: flex; }\n",
                ),
            }
            for label, (html_bytes, tokens_bytes, components_bytes) in checkouts.items():
                checkout = base / f"checkout-{label}"
                (checkout / "docs").mkdir(parents=True)
                (checkout / "docs/index.html").write_bytes(html_bytes)
                assets_dir = checkout / "src/lixity/ui/assets"
                assets_dir.mkdir(parents=True)
                (assets_dir / "design-tokens.css").write_bytes(tokens_bytes)
                (assets_dir / "components.css").write_bytes(components_bytes)

                staged = base / f"staged-{label}"
                stage(checkout / "docs", staged)
                self.assertEqual((staged / "index.html").read_bytes(), html_bytes)
                self.assertEqual((staged / "assets/design-tokens.css").read_bytes(), tokens_bytes)
                self.assertEqual((staged / "assets/components.css").read_bytes(), components_bytes)
                self.assertNotEqual((staged / "assets/design-tokens.css").read_bytes(), repo_tokens)
                self.assertNotEqual((staged / "assets/components.css").read_bytes(), repo_components)

            cli_output = base / "staged-cli-b"
            result = subprocess.run(  # noqa: S603 - local staging script, synthetic checkout
                [sys.executable, str(repo_root / "scripts/stage_pages.py"),
                 "--root", str(base / "checkout-b"), "--output", str(cli_output)],
                cwd=repo_root, capture_output=True, text=True, check=False, timeout=15,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((cli_output / "index.html").read_bytes(), checkouts["b"][0])
            self.assertEqual((cli_output / "assets/design-tokens.css").read_bytes(), checkouts["b"][1])
            self.assertEqual((cli_output / "assets/components.css").read_bytes(), checkouts["b"][2])

            incomplete = base / "checkout-incomplete"
            (incomplete / "docs").mkdir(parents=True)
            (incomplete / "docs/index.html").write_bytes(b"<html>incomplete</html>")
            (incomplete / "src/lixity/ui/assets").mkdir(parents=True)
            (incomplete / "src/lixity/ui/assets/design-tokens.css").write_bytes(b":root {}\n")
            with self.assertRaisesRegex(ValueError, "Canonical design assets"):
                stage(incomplete / "docs", base / "staged-incomplete")
            with self.assertRaisesRegex(ValueError, "Canonical design assets"):
                stage(incomplete / "docs", base / "staged-incomplete-explicit", checkout_root=incomplete)

    def test_published_html_head_contract(self):
        from lixity.site import FUNDING_DETAILS_PATH
        from lixity.status import LANGUAGE_CODES
        from lixity.ui.metric_reference import (
            METRIC_REFERENCE_ENTRIES,
            METRIC_REFERENCE_SECTIONS,
            metric_reference_document,
        )

        output = _staged_docs_site()
        pages = sorted(output.rglob("*.html"))
        self.assertTrue(pages, "Staged pages expected")
        funding = (output / FUNDING_DETAILS_PATH).read_text(encoding="utf-8")
        self.assertIn('href="mailto:info@rost-services.de"', funding)
        references = {f"guides/metrics/{code}.html": code for code in LANGUAGE_CODES if code != "generic"}
        self.assertLessEqual(references.keys(), {page.relative_to(output).as_posix() for page in pages})
        for reference, language in references.items():
            homepage = "index.html" if language == "en" else f"index-{language}.html"
            rendered_home = (output / homepage).read_text(encoding="utf-8")
            self.assertIn(f'href="{reference}"', rendered_home)
            self.assertIn('class="home-footer"', rendered_home)
            self.assertNotIn(f'href="{FUNDING_DETAILS_PATH}"', rendered_home)
            self.assertNotIn('id="support-cta"', rendered_home)
            self.assertNotIn("github.com/sponsors/mfahsold", rendered_home)
        sitemap = {node.find("{*}loc").text: node.find("{*}lastmod").text
                   for node in ET.parse(output / "sitemap.xml").getroot()}  # noqa: S314
        for page in pages:
            relative = page.relative_to(output).as_posix()
            if relative in ("demo/research.html", "de/index.html"):
                self.assertNotIn(SITE + relative, sitemap)
                continue  # Their canonical/refresh/fallback links have dedicated contracts above.
            head = PageHead()
            markup = page.read_text(encoding="utf-8")
            self.assertNotRegex(markup.split("</head>", 1)[0], r"<meta\b[^>\n]*?/>\s*/>", relative)
            head.feed(markup)
            if relative.startswith("blog/") and head.meta.get("refresh"):
                self.assertNotIn(SITE + relative, sitemap)
                continue
            if relative in references:
                canonical = CUSTOM_PAGES_BASE_URL + relative
            else:
                canonical = SITE + ("" if relative == "index.html" else relative)
            self.assertEqual([item["href"] for item in head.links if item.get("rel") == "canonical"], [canonical])
            if relative in references:
                language = references[relative]
                rendered = metric_reference_document(language)
                self.assertEqual(page.read_bytes(), rendered.encode("utf-8"))
                self.assertIn(f'<html lang="{language}">', rendered)
                self.assertNotIn(canonical, sitemap)
                self.assertEqual(head.meta["robots"], ["noindex,follow"])
                self.assertNotRegex(rendered, r"\{\w+\}|<script\b")
                ids = re.findall(r'\bid="([^"]+)"', rendered)
                self.assertEqual(len(ids), len(set(ids)))
                self.assertLessEqual(METRIC_REFERENCE_ENTRIES | METRIC_REFERENCE_SECTIONS, set(ids))
                self.assertIn("topics", ids)
                self.assertEqual(set(re.findall(r'\bhref="#([^"]+)"', rendered)), METRIC_REFERENCE_SECTIONS | {"topics"})
                continue  # The app's linked reference is a utility document, shared with Pages.
            for key in ("description", "og:title", "og:description", "og:url", "twitter:title",
                        "twitter:description", "twitter:card"):
                self.assertEqual(len(head.meta.get(key, [])), 1, f"{relative}: one {key}")
                self.assertTrue(head.meta[key][0].strip(), f"{relative}: nonempty {key}")
            self.assertEqual(head.meta["og:url"], [canonical])
            image_keys = ("og:image", "og:image:width", "og:image:height", "og:image:alt",
                          "twitter:image", "twitter:image:alt")
            image = None
            if "og:image" in head.meta:
                for key in image_keys:
                    self.assertEqual(len(head.meta.get(key, [])), 1, f"{relative}: one {key}")
                    self.assertTrue(head.meta[key][0].strip(), f"{relative}: nonempty {key}")
                self.assertEqual(head.meta["twitter:card"], ["summary_large_image"])
                image = head.meta["og:image"][0]
                self.assertTrue(image.startswith((SITE, CUSTOM_PAGES_BASE_URL)), f"{relative}: hosted preview image")
                self.assertEqual(head.meta["twitter:image"], [image])
                base = SITE if image.startswith(SITE) else CUSTOM_PAGES_BASE_URL
                image_bytes = (output / image.removeprefix(base)).read_bytes()
                self.assertEqual(image_bytes[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(
                    (int(head.meta["og:image:width"][0]), int(head.meta["og:image:height"][0])),
                    struct.unpack(">II", image_bytes[16:24]), f"{relative}: preview dimensions",
                )
            else:
                self.assertEqual(head.meta["twitter:card"], ["summary"])
                for key in image_keys:
                    self.assertNotIn(key, head.meta, f"{relative}: no orphaned image metadata")
            expected = {
                "index.html": "SoftwareApplication",
                "blog/index.html": "Blog",
            }.get(relative, "TechArticle")
            if relative.startswith("index-") and relative.endswith(".html"):
                expected = "SoftwareApplication"
            entities = [item for item in head.structured
                        if expected in ([item.get("@type")] if isinstance(item.get("@type"), str) else item.get("@type", []))]
            self.assertEqual(len(entities), 1, f"{relative}: one primary {expected}")
            entity = entities[0]
            self.assertEqual(entity["@context"], "https://schema.org")
            self.assertEqual(entity["url"], canonical)
            self.assertTrue(entity.get("headline") or entity.get("name"))
            if expected == "TechArticle":
                self.assertEqual(entity["mainEntityOfPage"], canonical)
                if image:
                    self.assertEqual(entity["image"]["url"], image)
                    self.assertEqual((entity["image"]["width"], entity["image"]["height"]),
                                     struct.unpack(">II", image_bytes[16:24]))
                else:
                    self.assertNotIn("image", entity)
            modified = entity.get("dateModified")
            if modified:
                self.assertEqual(sitemap[canonical], modified)
                self.assertLessEqual(date.fromisoformat(modified), datetime.now(timezone.utc).date())
            if entity.get("datePublished"):
                self.assertLessEqual(date.fromisoformat(entity["datePublished"]), date.fromisoformat(modified))
            self.assertLessEqual(date.fromisoformat(sitemap[canonical]), datetime.now(timezone.utc).date())
            if relative.startswith(("guides/", "blog/")):
                alternates = [link["href"] for link in head.links
                              if link.get("rel") == "alternate" and link.get("type") == "text/markdown"]
                self.assertEqual(alternates, [page.name + ".md"])
                self.assertTrue((page.parent / alternates[0]).is_file())
                self.assertEqual(urljoin(canonical, alternates[0]), canonical + ".md")


class TestPublicAnalyticsBoundary(unittest.TestCase):
    def test_pages_publishes_reviewed_config_without_other_json_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "docs"
            assets = source / "assets"
            assets.mkdir(parents=True)
            content = '{"site_code": "synthetic-site"}\n'
            (assets / "analytics.json").write_text(content, encoding="utf-8")
            (assets / "unreviewed.json").write_text('{"synthetic": true}', encoding="utf-8")
            output = Path(directory) / "public"
            stage(source, output)
            self.assertEqual((output / "assets" / "analytics.json").read_text(encoding="utf-8"), content)
            self.assertFalse((output / "assets" / "unreviewed.json").exists())

    def test_public_example_head_loads_analytics_without_instrumenting_exports(self):
        from lixity import api
        from scripts.example_publications import _head_metadata

        head = _head_metadata(canonical=SITE + "demo/report.html", title="Synthetic demo",
                              description="Synthetic public example", language="en")
        self.assertIn('<script defer src="../assets/analytics.js"></script>', head)
        local = api.dashboard("## Sample\n\nA synthetic reader opens a door.")
        self.assertNotIn("analytics.js", local)
        self.assertNotIn("goatcounter", local)

    def test_demo_counter_policy_uses_validated_public_configuration(self):
        from scripts.example_publications import _analytics_endpoint

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            assets = root / "docs" / "assets"
            assets.mkdir(parents=True)
            config = assets / "analytics.json"
            self.assertIsNone(_analytics_endpoint(root))
            config.write_text('{"site_code": "mfahsold"}', encoding="utf-8")
            self.assertEqual(_analytics_endpoint(root), "https://mfahsold.goatcounter.com/count")
            config.write_text('{"site_code": null}', encoding="utf-8")
            self.assertIsNone(_analytics_endpoint(root))
            for value in (False, 42, "../other", "x;script-src *", "UPPER", "", "-start", "end-"):
                with self.subTest(value=value):
                    config.write_text(json.dumps({"site_code": value}), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        _analytics_endpoint(root)


class TestPublicLanguages(unittest.TestCase):
    def test_public_report_home_links_reach_the_matching_edition(self):
        from lixity.ui.components import FAVICON_DATA_URI
        from scripts.example_publications import _demo_home
        from scripts.public_demos import DEMOS

        exported = (
            '<div><span class="product-name" role="img" aria-label="Lixity">'
            f'<img src="{FAVICON_DATA_URI}" width="20" height="20" alt=""/>'
            '<span aria-hidden="true">Lixity</span></span>'
            '<div class="manuscript-reader-controls" id="manuscript-reader-controls" hidden></div></div>'
        )
        for language, demo in DEMOS.items():
            with self.subTest(language=language):
                document = _demo_home(exported, demo)
                links = re.findall(r'data-demo-home href="([^"]+)" aria-label="Lixity · ([^"]+)"', document)
                self.assertEqual(len(links), 2)
                self.assertEqual(links[0], links[1])
                target = "" if language == "en" else f"index-{language}.html"
                self.assertEqual(urljoin(f"/project/{demo.report_path}", links[0][0]), f"/project/{target}")
                self.assertNotIn('role="img"', document)

    def test_home_social_metadata_reads_the_card_and_keeps_the_hero_screenshot(self):
        from unittest.mock import patch

        from scripts.build_public_site import (
            LANGUAGES,
            REVISION_GUIDES,
            ROOT,
            TOUR_MEDIA,
            home_screenshot_paths,
            home_share_card_path,
            page_path,
            render_pages,
            tour_timing_path,
        )
        from scripts.public_demos import DEMOS

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in ("docs/templates/home.html.template", "docs/templates/home-footer.html.template",
                             "docs/templates/home-footer-de.html.template", "docs/templates/home-operator.html.template",
                             "docs/templates/site-header.html.template", "docs/templates/site-back-top.html.template",
                             "docs/assets/research/sources.json",
                             "docs/screenshots/dashboard-dossier-receipt.webp",
                             "docs/screenshots/dashboard-dossier-receipt-mobile.webp",
                             *(f"docs/guides/{slug}.html" for guides in REVISION_GUIDES.values() for slug, _ in guides),
                             *(f"docs/{item}" for item in dict.fromkeys(map(tour_timing_path, LANGUAGES))),
                             *(f"docs/locales/{language}.json" for language in LANGUAGES)):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / relative).read_bytes())
            localized = [f"videos/product-tour-{lang}.{suffix}" for lang in LANGUAGES if lang != "en"
                         for suffix in ("mp4", "webp")]
            portrait = [f"videos/{demo.portrait_social_filename}" for demo in DEMOS.values()]
            for relative in (*TOUR_MEDIA.values(), *localized, *portrait):
                # The generator only fingerprints these files.
                (root / "docs" / relative).write_bytes(relative.encode())
            version = root / "src/lixity/_version.py"
            version.parent.mkdir(parents=True)
            version.write_text('__version__ = "0.0.0"\n', encoding="utf-8")
            shots = root / "docs/screenshots"
            shots.mkdir(exist_ok=True)
            # This generator reads PNG headers; decoding is covered by browser checks.
            for index, lang in enumerate(LANGUAGES):
                share_card = root / "docs" / home_share_card_path(lang)
                share_card.parent.mkdir(parents=True, exist_ok=True)
                share_card.write_bytes(
                    b"\x89PNG\r\n\x1a\n" + bytes(8) + struct.pack(">II", 1100 + index, 530)
                )
                for relative in home_screenshot_paths(lang).values():
                    (root / "docs" / relative).write_bytes(
                        b"\x89PNG\r\n\x1a\n" + bytes(8) + struct.pack(">II", 311 + index, 127)
                    )
            with patch("scripts.build_public_site.ROOT", root):
                pages = render_pages()
        self.assertEqual(len(pages), 7)
        for index, lang in enumerate(LANGUAGES):
            with self.subTest(language=lang):
                head = PageHead()
                rendered = pages[page_path(lang)]
                head.feed(rendered)
                self.assertEqual(head.meta["og:image:width"], [str(1100 + index)])
                self.assertEqual(head.meta["og:image:height"], ["530"])
                self.assertEqual(head.meta["og:image"], [SITE + home_share_card_path(lang)])
                hero = home_screenshot_paths(lang)["hero_light"]
                self.assertIn(f'<img class="site-media" src="{hero}"', rendered)
                self.assertIn(f'width="{311 + index}" height="127" fetchpriority="high"', rendered)
                structured = rendered.split('<script type="application/ld+json">', 1)[1].split('</script>', 1)[0]
                self.assertEqual(json.loads(structured)['image'], SITE + hero)

    def test_home_tour_has_localized_transcript_and_explicit_playback(self):
        from scripts.build_public_site import (
            LANGUAGES,
            ROOT,
            home_screenshot_paths,
            home_share_card_path,
            page_path,
            render_pages,
            tour_timing_path,
        )
        from scripts.public_demos import DEMOS

        timing = json.loads((ROOT / "docs/videos/product-tour-timing.json").read_text())
        sitemap = ET.parse(ROOT / "docs/sitemap.xml")  # noqa: S314
        video_namespace = {"video": "http://www.google.com/schemas/sitemap-video/1.1"}
        self.assertEqual(sitemap.findtext(".//video:duration", namespaces=video_namespace), str(timing["duration"]))
        pages = render_pages()
        for language in LANGUAGES:
            with self.subTest(language=language):
                content = json.loads((ROOT / f"docs/locales/{language}.json").read_text())
                text = pages[page_path(language)]
                video_name = 'product-tour' if language == 'en' else f'product-tour-{language}'
                media = [
                    ('src', f'{video_name}.mp4'), ('poster', f'{video_name}.webp'),
                    ('href', f'{video_name}.webp'),
                    ('href', DEMOS[language].portrait_social_filename),
                ]
                if language == 'en':
                    media.extend([
                        ('src', 'product-tour.webm'), ('src', 'product-tour-portrait.mp4'),
                        ('data-portrait-poster', 'product-tour-portrait.png'),
                        ('href', 'social-hook-16x9.mp4'),
                    ])
                    self.assertIn('media="(orientation: portrait)"', text)
                    self.assertIn('data-portrait-poster="videos/product-tour-portrait.png?v=', text)
                    self.assertNotIn('rel="preload" as="image" href="videos/product-tour-portrait.png', text)
                    self.assertLess(text.index('videos/product-tour.mp4?v='), text.index('videos/product-tour.webm?v='))
                else:
                    media.append(('href', f'{video_name}.mp4'))
                    self.assertNotIn('data-portrait-poster=', text)
                    self.assertNotIn('src="videos/product-tour.mp4', text)
                    self.assertNotIn('href="videos/social-hook-16x9.mp4', text)
                from scripts.media_assets import video_asset_sha256

                for attribute, filename in media:
                    relative = f'videos/{filename}'
                    digest = video_asset_sha256(ROOT, relative)[:12]
                    self.assertIn(f'{attribute}="{relative}?v={digest}"', text)
                self.assertIn(f'<track kind="captions" src="videos/product-tour-{language}.vtt" srclang="{language}"', text)
                self.assertIn('aria-describedby="tour-note tour-transcript"', text)
                self.assertNotIn('<figure id="product-tour-preview" tabindex="-1" class="product-preview product-tour" aria-label=', text)
                self.assertIn(f'property="og:video" content="{SITE}videos/{video_name}.mp4"', text)
                self.assertIn('preload="none"', text)
                self.assertIn('muted playsinline controls', text)
                self.assertNotIn(' autoplay', text)
                self.assertIn('id="tour-transcript"', text)
                screenshots = home_screenshot_paths(language)
                scene_still = "screenshots/dashboard-dossier-receipt.webp" if language in {"en", "de"} else screenshots["measurement"]
                self.assertIn(f'src="{scene_still}"', text)
                self.assertIn(f'srcset="{screenshots["hero_dark"]}"', text)
                digest = hashlib.sha256((ROOT / 'docs' / screenshots["measurement"]).read_bytes()).hexdigest()[:12]
                self.assertIn(f'href="{screenshots["measurement"]}?v={digest}" hreflang="{language}" download', text)
                card = home_share_card_path(language)
                digest = hashlib.sha256((ROOT / 'docs' / card).read_bytes()).hexdigest()[:12]
                self.assertIn(f'href="{card}?v={digest}" hreflang="{language}" download', text)
                timeline = json.loads((ROOT / 'docs' / tour_timing_path(language)).read_text())
                for scene in timeline["scenes"]:
                    self.assertIn(f'<time class="tour-cue-time">{scene["start"] // 60}:{scene["start"] % 60:02d}</time>', text)
                    self.assertIn(html.escape(content['tour_' + scene['id']], quote=True), text)
                self.assertIn('href="demo/warehouse-4-dossier.pdf"', text)
                self.assertIn('href="demo/reader/index.html#publication-audio-player" hreflang="en"', text)

    def test_product_tour_duration_beats_and_vtt_tracks_stay_in_sync(self):
        from scripts.build_public_site import LANGUAGES, ROOT, tour_timing_path

        timing = json.loads((ROOT / "docs/videos/product-tour-timing.json").read_text(encoding="utf-8"))
        duration = timing["duration"]
        duration_label = f"{duration}-second"
        for relative in (
            "docs/sitemap.xml",
            "docs/llms.txt",
            "docs/blog/lixity-093-manuscript-revision.html",
            "docs/videos/README.md",
        ):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertNotIn("65-second", text, relative)

        sitemap = ET.parse(ROOT / "docs/sitemap.xml")  # noqa: S314
        video_ns = {"video": "http://www.google.com/schemas/sitemap-video/1.1"}
        self.assertIn(duration_label, sitemap.findtext(".//video:title", namespaces=video_ns) or "")

        article = (ROOT / "docs/blog/lixity-093-manuscript-revision.html").read_text(encoding="utf-8")
        self.assertIn(duration_label, article)
        self.assertIn('codecs="av01.0.08M.08"', article)

        readme = (ROOT / "docs/videos/README.md").read_text(encoding="utf-8")
        for scene in timing["scenes"]:
            self.assertIn(f"{scene['start']}–{scene['end']} s", readme)
        last = timing["scenes"][-1]
        self.assertIn(f"{last['start']} to {last['end']} s", readme)

        output = _staged_docs_site()
        for staged_rel in ("llms-full.txt", "blog/lixity-093-manuscript-revision.html.md"):
            staged_text = (output / staged_rel).read_text(encoding="utf-8")
            self.assertNotIn("65-second", staged_text, staged_rel)
        for language in LANGUAGES:
            vtt_path = output / f"videos/product-tour-{language}.vtt"
            self.assertTrue(vtt_path.is_file(), vtt_path.name)
            vtt = vtt_path.read_text(encoding="utf-8")
            self.assertTrue(vtt.startswith("WEBVTT\n\n"), language)
            locale = json.loads((ROOT / f"docs/locales/{language}.json").read_text(encoding="utf-8"))
            timeline = json.loads((ROOT / "docs" / tour_timing_path(language)).read_text(encoding="utf-8"))
            for scene in timeline["scenes"]:
                self.assertIn(locale["tour_" + scene["id"]], vtt)
            end = timeline["duration"]
            self.assertIn(f"00:{end // 60:02d}:{end % 60:02d}.000", vtt)

    def test_release_article_player_follows_shared_tour_bytes(self):
        from scripts.build_public_site import ROOT, _read_locales, _sync_site_components

        relative = "blog/lixity-093-manuscript-revision.html"
        locales = _read_locales(ROOT)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            templates = root / "docs/templates"
            templates.mkdir(parents=True)
            for name in ("site-header", "site-footer", "site-back-top"):
                template = ROOT / "docs/templates" / f"{name}.html.template"
                shutil.copyfile(template, templates / template.name)
            article = root / "docs" / relative
            article.parent.mkdir(parents=True)
            original = (ROOT / "docs" / relative).read_text(encoding="utf-8")
            article.write_text(original, encoding="utf-8")
            videos = root / "docs/videos"
            videos.mkdir()
            references = {"product-tour-portrait.mp4": "src", "product-tour.mp4": "src",
                          "product-tour.webm": "src", "product-tour.webp": "poster"}
            for name in references:
                (videos / name).write_bytes(name.encode())

            self.assertEqual(_sync_site_components(root, locales, check_only=True), [relative])
            self.assertEqual(article.read_text(encoding="utf-8"), original)
            self.assertEqual(_sync_site_components(root, locales, check_only=False), [relative])
            self.assertEqual(_sync_site_components(root, locales, check_only=True), [])

            updated = article.read_text(encoding="utf-8")
            for name, attribute in references.items():
                digest = hashlib.sha256(name.encode()).hexdigest()[:12]
                self.assertIn(f'{attribute}="../videos/{name}?v={digest}"', updated)
            self.assertIn('href="../#product-tour-preview"', updated)
            self.assertIn('href="../#tour-transcript"', updated)
            self.assertIn('media="(orientation: portrait)"', updated)
            self.assertIn('kind="captions" src="../videos/product-tour-en.vtt"', updated)
            self.assertIn('<nav aria-label="Project resources">', updated)
            self.assertIn('<a href="index.html">Articles</a>', updated)
            self.assertIn('<a class="site-back-top" href="#top">Back to top ↑</a>', updated)

    def test_site_component_sync_keeps_the_authored_sandbox_footer_and_return_hook(self):
        from scripts.build_public_site import ROOT, _read_locales, _sync_site_components

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            templates = root / "docs/templates"
            templates.mkdir(parents=True)
            for name in ("site-header", "site-footer", "site-back-top"):
                template = ROOT / "docs/templates" / f"{name}.html.template"
                shutil.copyfile(template, templates / template.name)
            sandbox = root / "docs/sandbox/index.html"
            sandbox.parent.mkdir()
            custom_footer = '<footer class="site-footer"><p id="footer-note">Sandbox note</p></footer>'
            initial = (
                f'<html lang="de"><main>{custom_footer}</main>'
                '<!-- site-back-top --><!-- /site-back-top --></html>'
            )
            sandbox.write_text(initial, encoding="utf-8")
            locales = _read_locales(ROOT)

            self.assertEqual(_sync_site_components(root, locales, check_only=False), ["sandbox/index.html"])
            updated = sandbox.read_text(encoding="utf-8")
            self.assertIn(custom_footer, updated)
            self.assertIn('<a class="site-back-top" href="#top" id="back-top">Nach oben ↑</a>', updated)
            sandbox.write_text(updated.replace("<!-- /site-back-top -->", ""), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalid shared site-back-top block in sandbox/index.html"):
                _sync_site_components(root, locales, check_only=True)

    def test_demo_sitemap_tracks_new_publication_modes(self):
        from dataclasses import replace
        from unittest.mock import patch

        from scripts.build_public_site import DEMOS, ROOT, _sync_public_discovery

        french = replace(DEMOS["fr"], publication_modes=("reader", "companion"),
                         publication_last_reviewed="2026-12-01")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sitemap = root / "docs/sitemap.xml"
            sitemap.parent.mkdir()
            shutil.copyfile(ROOT / "docs/sitemap.xml", sitemap)
            with patch.dict(DEMOS, fr=french):
                self.assertEqual(_sync_public_discovery(root, check_only=False), ["sitemap.xml"])
            tree = ET.parse(sitemap)  # noqa: S314 - repository-generated XML
            french_pages = {
                url.findtext("{*}loc"): url.findtext("{*}lastmod")
                for url in tree.findall("{*}url")
                if (url.findtext("{*}loc") or "").startswith(SITE + "demo/fr/")
            }
            self.assertEqual(french_pages, {
                SITE + "demo/fr/report.html": french.last_reviewed,
                SITE + "demo/fr/reader/index.html": "2026-12-01",
                SITE + "demo/fr/reader/analysis.html": "2026-12-01",
                SITE + "demo/fr/companion/index.html": "2026-12-01",
            })

    def test_analysis_links_open_the_guides_and_localized_methods(self):
        from scripts.build_public_site import LANGUAGES, ROOT, page_path, render_pages
        from scripts.public_demos import DEMOS

        pages = render_pages()
        for language in LANGUAGES:
            with self.subTest(language=language):
                guide_path, passage, comparison = (
                    ("guides/first-look-de.html", "beleg", "vergleichen") if language == "de"
                    else ("guides/first-look.html", "passage", "contrast")
                )
                content = json.loads((ROOT / f"docs/locales/{language}.json").read_text(encoding="utf-8"))
                rendered = pages[page_path(language)]
                guide = (ROOT / "docs" / guide_path).read_text(encoding="utf-8")
                entry = {"de": "guides/first-look-de.html#quittung", "en": "guides/first-look.html#receipt"}.get(language)
                scene = entry or DEMOS[language].report_path + '#heatmap'
                self.assertIn(
                    f'href="{scene}" hreflang="{language}" id="scene-cta">'
                    f'{html.escape(content["scene_cta"], quote=True)}</a>', rendered,
                )
                self.assertIn(f'id="{comparison}"', guide)
                self.assertIn(f'href="guides/metrics/{language}.html" hreflang="{language}"', rendered)
                tour_example = entry or DEMOS[language].report_path
                self.assertIn(
                    f'class="ctl tour-explore" href="{tour_example}" hreflang="{language}">'
                    f'{html.escape(content["demo_start_label"], quote=True)} '
                    '<span aria-hidden="true">→</span></a>', rendered,
                )
                self.assertIn(f'id="{passage}"', guide)

    def test_origin_article_uses_editorial_media(self):
        root = Path(__file__).resolve().parents[1]
        for slug, track, transcript, screenshot in (
            ("from-counting-to-finding-again.html", "product-tour-en.vtt", "../#tour-transcript", "dashboard-measurement-focus.webp"),
            ("vom-zaehlen-zum-wiederfinden-de.html", "product-tour-de.vtt", "../index-de.html#tour-transcript", "dashboard-measurement-focus-de.webp"),
        ):
            with self.subTest(slug=slug):
                article = (root / "docs" / "blog" / slug).read_text(encoding="utf-8")
                self.assertIn('class="site-page blog-article"', article)
                self.assertIn('../screenshots/' + screenshot, article)
                self.assertIn('class="article-evidence-card"', article)
                self.assertIn('<video width="1440" height="900" controls playsinline preload="none"', article)
                self.assertIn(f'<track kind="captions" src="../videos/{track}"', article)
                self.assertIn(f'href="{transcript}"', article)

    def test_generated_languages_are_complete_and_reciprocal(self):
        from scripts.build_public_site import (
            LANGUAGES,
            OG_LOCALES,
            ROOT,
            page_path,
            page_url,
            render_pages,
            tour_share_url,
        )
        from scripts.public_demos import DEMOS, WORKSHOP

        pages = render_pages()
        self.assertEqual(set(DEMOS), set(LANGUAGES))
        for language in LANGUAGES:
            with self.subTest(language=language):
                text = pages[page_path(language)]
                self.assertEqual((ROOT / 'docs' / page_path(language)).read_text(encoding='utf-8'), text)
                self.assertIn(f'<html lang="{language}"', text)
                answers = re.search(r'<div class="home-answers">(.*?)</div>', text, re.DOTALL)
                self.assertIsNotNone(answers, language)
                self.assertEqual(answers.group(1).count('<details>'), 4, language)
                head = PageHead()
                head.feed(text)
                alternates = {item['hreflang']: item['href'] for item in head.links
                              if 'hreflang' in item}
                self.assertEqual(alternates, {**{code: page_url(code) for code in LANGUAGES},
                                              'x-default': SITE})
                self.assertEqual(head.meta["og:locale"], [OG_LOCALES[language]])
                self.assertCountEqual(head.meta["og:locale:alternate"],
                                      [locale for code, locale in OG_LOCALES.items() if code != language])
                self.assertEqual(head.meta["robots"], ["max-image-preview:large"])
                self.assertIn(f'href="{page_url(language)}"', text)
                self.assertIn(f'href="{tour_share_url(language)}" hreflang="{language}" data-share-link', text)
                demo_path = DEMOS[language].report_path
                self.assertIn(f'href="{demo_path}" hreflang="{language}" id="example-cta"', text)
                entry = {"de": "guides/first-look-de.html#quittung",
                         "en": "guides/first-look.html#receipt"}.get(language, "#scene")
                self.assertIn(f'href="{entry}" hreflang="{language}" id="nav-demo"', text)
                self.assertIn('href="#recover" id="exercise-cta"', text)
                self.assertIn(f'href="{DEMOS[language].echo_path}" hreflang="{language}" id="echo-cta"', text)
                recovery = text.split('id="recover"', 1)[1].split('</section>', 1)[0]
                guide = re.search(r'href="(guides/[^"]+\.html)#plates"', recovery)
                self.assertIsNotNone(guide)
                source = (ROOT / 'docs' / guide[1]).read_text(encoding="utf-8")
                passage = re.search(r'<blockquote id="plates" data-drafts="cut"><p>([^<]+)</p><p>([^<]+)</p>', source)
                self.assertIsNotNone(passage)
                self.assertEqual(recovery.count(f'<p>{passage[1]}</p>'), 2)
                self.assertIn(f'<mark>{passage[2]}</mark>', recovery)
                self.assertIn(f'<ins>{passage[2]}</ins>', recovery)
                self.assertIn('data-workshop-link="#workshop-plates"', recovery)
                sandbox_language = WORKSHOP["editions"][language]["interface"]
                url = f'sandbox/index.html?lang={sandbox_language}&amp;practice={language}-{WORKSHOP["homePractice"]}'
                self.assertIn(f'href="{url}" hreflang="{sandbox_language}"', text)
                content = json.loads((ROOT / f"docs/locales/{language}.json").read_text(encoding="utf-8"))
                self.assertEqual(head.meta["og:image:alt"], head.meta["twitter:image:alt"])
                self.assertIn(" ".join(content["headline"].splitlines()), head.meta["og:image:alt"][0])
                self.assertIn(content["preview"], head.meta["og:image:alt"][0])
                install = "installation-de.html" if language == "de" else "installation.html"
                self.assertIn(f'href="guides/{install}#desktop"', text)
                self.assertIn(
                    f'href="blog/index.html" hreflang="en" id="nav-articles">'
                    f'{html.escape(content["articles_link"], quote=True)}</a>', text,
                )

    def test_public_locale_keys_match(self):
        from scripts.build_public_site import LANGUAGES, ROOT, tour_copy_keys, tour_timing_path

        expected = None
        for language in LANGUAGES:
            content = json.loads((ROOT / f"docs/locales/{language}.json").read_text(encoding="utf-8"))
            timing = json.loads((ROOT / "docs" / tour_timing_path(language)).read_text(encoding="utf-8"))
            media_copy = tour_copy_keys(language, timing)
            self.assertTrue(media_copy <= content.keys(), language)
            keys = set(content) - media_copy
            if expected is None:
                expected = keys
            else:
                self.assertEqual(keys, expected, language)
        self.assertIsNotNone(expected)

    def test_missing_translation_fails_instead_of_falling_back(self):
        from unittest.mock import patch

        from scripts.build_public_site import render_pages

        original = json.loads

        def missing_key(value):
            content = original(value)
            if content.get('language') == 'Sprache':
                del content['intro']
            return content

        with (patch('scripts.build_public_site.json.loads', side_effect=missing_key),
              self.assertRaisesRegex(ValueError, 'Incomplete public translation: de')):
            render_pages()
