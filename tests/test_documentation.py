"""Regression checks for public documentation rendering."""

import atexit
import html
import json
import re
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]

# scripts/ holds the documentation maintenance entrypoint. Set up once here
# rather than inside a single test: doing it in a test body made the import work
# only for whichever tests happened to run after it, so a test ordered earlier
# failed on ModuleNotFoundError.
sys.path.insert(0, str(ROOT / "scripts"))

_STAGED_SITE_CACHE: list[tuple[tempfile.TemporaryDirectory[str], Path]] = []


def _offloaded_video_manifest_names() -> set[str]:
    from media_assets import load_manifest

    manifest = load_manifest(ROOT, required=False)
    if manifest is None:
        return set()
    return set(manifest["assets"])


def _is_offloaded_video_target(output: Path, resolved: Path) -> bool:
    if not resolved.is_relative_to(output):
        return False
    relative = resolved.relative_to(output).as_posix()
    if not relative.startswith("videos/"):
        return False
    return relative.removeprefix("videos/") in _offloaded_video_manifest_names()


def _staged_docs_site() -> Path:
    """Stage docs/ once per worker process for read-only documentation checks."""
    if not _STAGED_SITE_CACHE:
        from stage_pages import stage

        temp_dir = tempfile.TemporaryDirectory(prefix="lixity-test-docs-")
        atexit.register(temp_dir.cleanup)
        output = Path(temp_dir.name).resolve() / "site"
        stage(ROOT / "docs", output)
        _STAGED_SITE_CACHE.append((temp_dir, output))
    return _STAGED_SITE_CACHE[0][1]


def _mermaid_blocks(path: Path) -> list[str]:
    return re.findall(r"```mermaid\n(.*?)\n```", path.read_text(encoding="utf-8"), re.DOTALL)


class _PublishedPage(HTMLParser):
    """Read actual HTML targets, ignoring apparent links in scripts and examples."""

    def __init__(self, path: Path):
        super().__init__()
        self.targets = []
        self.anchors = set()
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("href", "src"):
            if values.get(key):
                self.targets.append(values[key])
        if values.get("id"):
            self.anchors.add(values["id"])
        if tag == "a" and values.get("name"):
            self.anchors.add(values["name"])
        # The workshop router resolves fragments from this report's embedded catalog.
        if tag == "dialog" and values.get("data-workshop"):
            self.anchors.add("workshop")
            for exercise in json.loads(values["data-workshop"])["exercises"]:
                if re.fullmatch("[a-z]+", exercise["id"]):
                    self.anchors.add("workshop-" + exercise["id"])


def _document_anchors(path: Path) -> set[str]:
    """Return explicit IDs and GitHub-style heading anchors for a local document."""
    if path.suffix == ".html":
        return _PublishedPage(path).anchors
    text = path.read_text(encoding="utf-8")
    found = set(re.findall(r'''\b(?:id|name)\s*=\s*["']([^"']+)["']''', text))
    if path.suffix != ".md":
        return found

    counts: dict[str, int] = {}
    fenced: str | None = None
    lines = text.splitlines()
    for index, line in enumerate(lines):
        fence = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if fence:
            marker = fence[1][0]
            if fenced is None:
                fenced = marker
            elif fenced == marker:
                fenced = None
            continue
        if fenced is not None:
            continue
        heading = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if heading is None and index + 1 < len(lines) and line.strip():
            underline = lines[index + 1].strip()
            if re.fullmatch(r"=+", underline) or re.fullmatch(r"-+", underline):
                heading = re.match(r"^\s*(.+?)\s*$", line)
        if heading is None:
            continue
        label = html.unescape(heading[1])
        label = re.sub(r"<[^>]+>", "", label)
        label = re.sub(r"!?\[([^\]]+)\]\([^)]*\)", r"\1", label)
        label = re.sub(r"[`*~]", "", label)
        slug = re.sub(r"[^\w\s-]", "", label.lower(), flags=re.UNICODE)
        slug = re.sub(r"\s", "-", slug)
        occurrence = counts.get(slug, 0)
        counts[slug] = occurrence + 1
        found.add(slug if occurrence == 0 else f"{slug}-{occurrence}")
    return found


def test_document_anchors_handle_duplicate_headings_and_ignore_fenced_examples(tmp_path) -> None:
    page = tmp_path / "anchors.md"
    page.write_text(
        "# Repeated heading\n\n# Repeated heading\n\n"
        "```md\n# Not a real heading\n```\n\n"
        '<a id="authored-target"></a>\n',
        encoding="utf-8",
    )
    assert _document_anchors(page) == {
        "repeated-heading", "repeated-heading-1", "authored-target"
    }


class TestDocumentation(unittest.TestCase):
    def test_published_reports_bundle_the_current_packaged_interface(self):
        """Published reports share current assets; demos reference deduplicated bundles."""
        from public_demos import DEMOS

        from lixity.ui.asset_bundle import MAP_LIBRARY_FILE, TELEPROMPTER_SCRIPTS
        from lixity.ui.dashboard import (
            _CSS_FILES,
            _JS_FILES,
            _PASSAGE_NAVIGATION_SCRIPT,
            _PUBLICATION_CSS_FILES,
            _PUBLICATION_JS_FILES,
            _REPORT_CSS_FILES,
            _REPORT_JS_FILES,
            DIAGRAM_LIBRARY_FILE,
        )

        assets = ROOT / "src/lixity/ui/assets"
        demo_assets = ROOT / "docs/demo/assets"
        shared_bundles = {
            "report.css": _CSS_FILES,
            "report.js": _JS_FILES,
            "mermaid.js": (DIAGRAM_LIBRARY_FILE,),
            "leaflet.js": (MAP_LIBRARY_FILE,),
            "teleprompter.js": TELEPROMPTER_SCRIPTS,
            "publication.css": _PUBLICATION_CSS_FILES,
            "publication.js": _PUBLICATION_JS_FILES,
            "speech-player.css": ("speech-player.css",),
            "reader-audio.js": ("speech-player.js", "reader-audio.js"),
            "analysis.css": _REPORT_CSS_FILES,
        }
        for bundle_name, members in shared_bundles.items():
            content = (demo_assets / bundle_name).read_text(encoding="utf-8")
            for name in members:
                with self.subTest(bundle=bundle_name, asset=name):
                    self.assertEqual(content.count((assets / name).read_text(encoding="utf-8").strip()), 1,
                                     "Regenerate public demos with 'make examples' before publishing UI changes")

        for demo in DEMOS.values():
            prefix = "assets/" if demo.directory == "demo" else "../assets/"
            report = (ROOT / "docs" / demo.report_path).read_text(encoding="utf-8")
            with self.subTest(report=demo.report_path):
                self.assertIn(f'<link rel="stylesheet" href="{prefix}report.css"/>', report)
                self.assertIn(f'<script src="{prefix}report.js"></script>', report)
                self.assertIn(f'id="research-diagram-library" data-src="{prefix}mermaid.js"', report)
                self.assertIn(f'id="dossier-map-library" data-src="{prefix}leaflet.js"', report)
                self.assertIn(f'id="lixity-teleprompter-library" data-src="{prefix}teleprompter.js"', report)
            for mode in demo.publication_modes:
                pub_prefix = "../assets/" if demo.directory == "demo" else "../../assets/"
                for relative in demo.publication_paths(mode):
                    if relative.endswith("/analysis.html"):
                        page = (ROOT / "docs" / relative).read_text(encoding="utf-8")
                        with self.subTest(report=relative):
                            self.assertIn(f'<link rel="stylesheet" href="{pub_prefix}analysis.css"/>', page)
                    elif relative.endswith("/index.html"):
                        page = (ROOT / "docs" / relative).read_text(encoding="utf-8")
                        with self.subTest(report=relative):
                            self.assertIn(f'<link rel="stylesheet" href="{pub_prefix}publication.css"/>', page)
                            self.assertIn(f'<script src="{pub_prefix}publication.js"></script>', page)
                            if mode == "reader" and demo.reader_audio_chapters:
                                self.assertIn(f'<link rel="stylesheet" href="{pub_prefix}speech-player.css"/>', page)
                                self.assertIn(f'<script src="{pub_prefix}reader-audio.js"></script>', page)

        inline_reports = {
            "examples/effi-briest.html": (_REPORT_CSS_FILES, _REPORT_JS_FILES),
            "examples/pride-and-prejudice.html": (_REPORT_CSS_FILES, _REPORT_JS_FILES),
        }
        for relative, (styles, scripts) in inline_reports.items():
            report = (ROOT / "docs" / relative).read_text(encoding="utf-8")
            for name in (*styles, *scripts):
                with self.subTest(report=relative, asset=name):
                    self.assertEqual(report.count((assets / name).read_text(encoding="utf-8").strip()), 1,
                                     "Regenerate public reports with 'make examples' before publishing UI changes")
            self.assertNotIn((assets / "teleprompter.css").read_text(encoding="utf-8").strip(), report,
                             "Classic reports must not ship inactive recording/teleprompter styles")
            self.assertNotIn((assets / "manuscript-reader.js").read_text(encoding="utf-8").strip(), report,
                             "Classic reports must not ship the inactive workspace inspector")
            self.assertNotIn((assets / "manuscript-links.js").read_text(encoding="utf-8").strip(), report,
                             "Classic reports have no project to link passages or edit terms in")
            self.assertNotIn((assets / _PASSAGE_NAVIGATION_SCRIPT).read_text(encoding="utf-8").strip(), report,
                             "Classic reports without phrase or sentence locations omit their navigation")

    def test_demo_check_detects_stale_evidence_even_when_prose_and_values_match(self):
        from scripts.build_examples import DEMOS, check_demo_evidence

        demo = DEMOS["nl"]
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            sample = root / demo.manuscript
            sample.parent.mkdir(parents=True)
            sample.write_bytes((ROOT / demo.manuscript).read_bytes())
            report = root / "docs" / demo.report_path
            report.parent.mkdir(parents=True)
            document = (ROOT / "docs" / demo.report_path).read_text(encoding="utf-8")
            match = re.search(r'id="paragraph-content">(.*?)</script>', document, re.DOTALL)
            rows = json.loads(match[1])
            rows["p-0"][3]["layers"]["passive"]["count"] += 1
            report.write_text(document[:match.start(1)] + json.dumps(rows) + document[match.end(1):],
                              encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, r"demo/nl/report.html: .*p-0"):
                check_demo_evidence(root, demo)

    def test_public_demo_can_read_exact_passage_research_versions(self):
        """The read-only adapter must serve native context-bound pinned reads."""
        import json
        from urllib.parse import urlencode

        document = (ROOT / "docs/demo/report.html").read_text(encoding="utf-8")
        data = re.search(r'<script[^>]*id="lixity-site-data"[^>]*>(.*?)</script>', document, re.DOTALL)
        self.assertIsNotNone(data, "The public demo must use the production website transport")
        envelope = json.loads(data[1])
        fixture = envelope["responses"]
        aliases = envelope.get("response_aliases", {})
        project_token = re.search(r'data-manuscript-project-token="([^"]+)"', document)[1]
        research_token = re.search(r'data-research-token="([^"]+)"', document)[1]
        reports = [value for value in fixture.values()
                   if value.get("schema_version") == "research-manuscript-review-local/1"]
        self.assertTrue(reports)

        def record(kind, identifier, revision, snapshot):
            query = urlencode(sorted({"project_token": project_token,
                               "id": identifier, "kind": kind, "revision": revision,
                               "research_token": research_token}.items()))
            key = "/api/research/record?" + query
            response_key = aliases.get(key, key)
            self.assertIn(response_key, fixture, f"Native passage-context request has no prepared response: {key}")
            result = fixture[response_key]
            self.assertEqual(result["snapshot"], snapshot)
            self.assertEqual((result["record"]["id"], result["record"]["revision"]),
                             (identifier, revision))
            return result["record"]

        for report in reports:
            self.assertTrue(report["links"])
            for link in report["links"]:
                claim = record("claim", link["claim_id"], link["claim_revision"], report["snapshot"])
                if claim.get("dossier_ref"):
                    ref = claim["dossier_ref"]
                    record("dossier", ref["id"], ref["revision"], report["snapshot"])

    def test_packaged_readme_links_and_images_work_outside_the_repository(self):
        """PyPI renders the same README without a checkout-relative URL base."""
        from urllib.parse import urlsplit

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        targets = re.findall(r"\]\(([^)]+)\)", readme)
        targets += re.findall(r'''\b(?:href|src)=["']([^"']+)["']''', readme)
        relative = [target for target in targets if not target.startswith("#") and not urlsplit(target).scheme]
        self.assertEqual(relative, [], "README targets must work on PyPI as well as GitHub")
        output = _staged_docs_site()
        for target in targets:
            url = urlsplit(target)
            if url.netloc == "lixity.de":
                path = output / url.path.lstrip("/")
                self.assertTrue(path.exists(), f"README target is not published: {target}")
            elif url.netloc == "mfahsold.github.io" and url.path.startswith("/lixity/"):
                # Legacy deep links redirect path-preserving to the apex; verify the apex target.
                path = output / url.path.removeprefix("/lixity/")
                self.assertTrue(path.exists(), f"README legacy target is not published: {target}")
            elif target.startswith("https://github.com/mfahsold/lixity/blob/main/"):
                path = ROOT / url.path.removeprefix("/mfahsold/lixity/blob/main/")
                self.assertTrue(path.exists(), f"README repository target is missing: {target}")

    def test_absolute_readme_release_links_sync_and_report_target_drift(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift

        prefix = "https://mfahsold.github.io/lixity/releases/"
        text = (
            f"[v0.7.1 release notes]({prefix}v0.7.1.md)\n"
            f"[Release notes]({prefix}v0.7.1.md)\n"
            "[release notes](https://github.com/mfahsold/lixity/blob/main/docs/releases/v0.7.1.md)\n"
            f"Since v0.6.0: [historical note]({prefix}v0.6.0.md)\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "README.md"
            path.write_text(text, encoding="utf-8")
            with patch("sync_docs.ROOT", root):
                self.assertEqual(check_or_sync_files("0.7.2", check_only=True), ["README.md"])
                check_or_sync_files("0.7.2")
                actual = path.read_text(encoding="utf-8")
                self.assertEqual(actual, text.replace("v0.7.1", "v0.7.2"))
                self.assertEqual(find_version_drift("0.7.2"), [])
                path.write_text(actual.replace(f"{prefix}v0.7.2.md", f"{prefix}v0.7.1.md", 1))
                findings = find_version_drift("0.7.2")
                self.assertEqual(len(findings), 1)
                self.assertIn("current release-note target", findings[0])

    def test_source_documentation_pin_does_not_rewrite_dated_publication_observation(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            path = root / "docs" / "llms.txt"
            observation = "Published package observed on 22 October 2026: 0.7.4.\n"
            path.write_text("Documentation source version: 0.7.5 (development preview).\n" + observation)
            with patch("sync_docs.ROOT", root):
                self.assertEqual(check_or_sync_files("0.7.6", check_only=True), ["docs/llms.txt"])
                self.assertTrue(find_version_drift("0.7.6"))
                check_or_sync_files("0.7.6")
                self.assertEqual(path.read_text(), "Documentation source version: 0.7.6 (development preview).\n" + observation)
                self.assertEqual(find_version_drift("0.7.6"), [])

    def test_published_html_fragments_resolve(self):
        from stage_pages import CUSTOM_PAGES_BASE_URL

        output = _staged_docs_site()
        pages = {path.relative_to(output).as_posix(): _PublishedPage(path) for path in output.rglob("*.html")}
        origin = urlsplit(CUSTOM_PAGES_BASE_URL).netloc
        broken = []
        for source, page in pages.items():
            for href in page.targets:
                if "#" not in href:
                    continue
                target = urlsplit(urljoin(CUSTOM_PAGES_BASE_URL + source, href))
                if target.netloc != origin or not target.fragment:
                    continue
                path = unquote(target.path).lstrip("/")
                if not path or path.endswith("/"):
                    path += "index.html"
                if path.endswith(".html") and (path not in pages or unquote(target.fragment) not in pages[path].anchors):
                    broken.append(f"{source} -> {href}")
        self.assertFalse(broken, "Broken published fragments\n" + "\n".join(sorted(broken)))

    def test_first_look_journey_and_relative_assets_exist_in_published_output(self):
        """The guide/report journey must survive Pages' explicit staging boundary."""
        output = _staged_docs_site()
        pages = (output / "index.html", output / "guides" / "first-look.html", output / "demo" / "report.html")
        resolved = {}
        for page in pages:
            self.assertTrue(page.is_file(), f"Missing staged journey page: {page.relative_to(output)}")
            parser = _PublishedPage(page)
            local = set()
            for target in parser.targets:
                url = urlsplit(target)
                if url.scheme or url.netloc or not url.path:
                    continue
                path = (page.parent / url.path).resolve()
                self.assertTrue(path.is_relative_to(output), f"Public link escapes staged output: {target}")
                if not path.exists():
                    self.assertTrue(
                        _is_offloaded_video_target(output, path),
                        f"Broken staged journey link: {page.relative_to(output)} -> {target}",
                    )
                local.add(path)
            resolved[page] = local
        self.assertIn(pages[1], resolved[pages[0]])
        self.assertIn(pages[2], resolved[pages[1]])
        for layout in ("editor", "book", "sheet", "report", "document"):
            pdf = output / "demo" / f"warehouse-4-{layout}.pdf"
            self.assertIn(pdf, resolved[pages[2]], "All PDF examples belong to the same demo project")
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"), f"Invalid staged PDF: {pdf.name}")

    def test_synthetic_demo_distributes_complete_license_as_an_appendix(self):
        """A standalone generated report retains the unchanged distribution terms."""
        from html import unescape

        report = (ROOT / "docs" / "demo" / "report.html").read_text(encoding="utf-8")
        appendix = re.search(r'<pre\b[^>]*\bid="demo-license-text"[^>]*>(.*?)</pre>', report, re.DOTALL)
        self.assertIsNotNone(appendix)
        self.assertEqual(unescape(appendix[1]), (ROOT / "LICENSE").read_text(encoding="utf-8"))
        manuscript = re.search(r'<main\b[^>]*\bid="chapters"[^>]*>(.*?)</main>', report, re.DOTALL)
        self.assertIsNotNone(manuscript)
        self.assertNotIn("GNU AFFERO GENERAL PUBLIC LICENSE", manuscript[1])

    def test_math_avoids_macros_rejected_by_github(self):
        for path in (ROOT / "docs").glob("*.md"):
            with self.subTest(path=path.name):
                self.assertNotIn(r"\operatorname", path.read_text(encoding="utf-8"))

    def test_readme_has_no_markdown_escapes_in_raw_html(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for block in re.findall(r"<details>.*?</details>", readme, re.DOTALL):
            self.assertNotIn(r"\*", block)

    def test_llms_full_bundle_matches_its_sources(self):
        """The agent bundle is generated at Pages staging time from its maintained sources."""
        from build_llms_full import build_bundle

        staged = _staged_docs_site() / "llms-full.txt"
        self.assertTrue(staged.is_file(), "stage_pages.py must generate llms-full.txt")
        self.assertEqual(staged.read_text(encoding="utf-8"), build_bundle())

    def test_public_entrypoints_explain_book_sales(self):
        for name in ("README.md", "docs/index.html", "docs/llms.txt"):
            with self.subTest(path=name):
                content = " ".join((ROOT / name).read_text(encoding="utf-8").lower().split())
                self.assertIn("self-publishing", content)
                self.assertIn("commercial license", content)

    def test_documentation_version_consistency(self):
        from sync_docs import check_or_sync_files, get_version

        version = get_version()
        drift = check_or_sync_files(version, check_only=True)
        self.assertEqual(
            drift, [],
            f"Documentation version drift detected for v{version}. Run 'python scripts/sync_docs.py' to update."
        )

    def test_current_version_claims_match_single_source_of_truth(self):
        """Currency claims must name the current release.

        check_or_sync_files only reports whether its own pinned-string list has
        anything left to rewrite, so it is silent about any version claim in
        wording it does not enumerate. That blind spot is how the published
        site came to advertise v1.20.0 while both the CLI check and the test
        suite reported success. find_version_drift is the invariant that
        covers the rest.
        """
        from sync_docs import find_version_drift, get_version

        self.assertEqual(find_version_drift(get_version()), [])

    def test_version_drift_check_reports_findings_when_claims_are_stale(self):
        """Prove the invariant detects stale claims instead of always passing.

        Runs the same scan with a deliberately wrong Single-Source-of-Truth
        version. Every current-version claim in the tree then disagrees and
        must be reported, which is the condition the old check could not see.
        """
        from sync_docs import find_version_drift

        findings = find_version_drift("0.0.1-not-a-version")
        self.assertTrue(
            findings,
            "find_version_drift reported nothing against a wrong SSOT version, "
            "so it cannot be relied on to catch stale claims",
        )
        # Findings must be actionable: file, line, and the expected version.
        for finding in findings:
            self.assertRegex(finding, r"\S+:\d+: .*v0\.0\.1-not-a-version")

    def test_html_current_install_statement_is_checked_and_synced(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift

        statement = '<p>This installs the current release, <strong>v1.2.3</strong>, from PyPI.</p>'
        history = '<p>Since v1.2.3: historical behavior.</p>'
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            guide = root / "docs/guides/installation.html"
            guide.parent.mkdir(parents=True)
            guide.write_text(statement + history, encoding="utf-8")
            with patch("sync_docs.ROOT", root):
                findings = find_version_drift("2.3.4")
                self.assertEqual(len(findings), 1)
                self.assertIn("current HTML install statement", findings[0])
                self.assertEqual(check_or_sync_files("2.3.4", check_only=True),
                                 ["docs/guides/installation.html"])
                self.assertEqual(guide.read_text(encoding="utf-8"), statement + history)
                check_or_sync_files("2.3.4")
                self.assertEqual(guide.read_text(encoding="utf-8"),
                                 statement.replace("v1.2.3", "v2.3.4") + history)
                self.assertEqual(find_version_drift("2.3.4"), [])

    def test_html_version_line_notice_is_checked_and_synced(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift

        notice = '<p>The current release is <strong>v1.2.3</strong>; historical v3.0.1 predates it.</p>'
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            guide = root / "docs/guides/installation.html"
            guide.parent.mkdir(parents=True)
            guide.write_text(notice, encoding="utf-8")
            with patch("sync_docs.ROOT", root):
                self.assertTrue(find_version_drift("2.3.4"))
                self.assertEqual(check_or_sync_files("2.3.4", check_only=True),
                                 ["docs/guides/installation.html"])
                self.assertEqual(guide.read_text(encoding="utf-8"), notice)
                check_or_sync_files("2.3.4")
                self.assertEqual(guide.read_text(encoding="utf-8"), notice.replace("v1.2.3", "v2.3.4"))
                self.assertEqual(find_version_drift("2.3.4"), [])

    def test_html_source_version_line_is_checked_and_synced(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift

        notice = '<p>This source guide describes <strong>v1.2.3</strong>.</p>'
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            guide = root / "docs/guides/installation.html"
            guide.parent.mkdir(parents=True)
            guide.write_text(notice, encoding="utf-8")
            with patch("sync_docs.ROOT", root):
                self.assertTrue(find_version_drift("2.3.4"))
                check_or_sync_files("2.3.4")
                self.assertEqual(guide.read_text(encoding="utf-8"), notice.replace("v1.2.3", "v2.3.4"))
                self.assertEqual(find_version_drift("2.3.4"), [])

    def test_next_release_syncs_current_note_links_and_preserves_history(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift, get_version

        current = get_version()
        major, minor, _ = current.split(".")
        next_version = f"{major}.{int(minor) + 1}.0"
        originals = {
            "README.md": (ROOT / "README.md").read_text(encoding="utf-8"),
            "docs/index.html": (ROOT / "docs/index.html").read_text(encoding="utf-8"),
            "docs/INSTALLATION.md": (ROOT / "docs/INSTALLATION.md").read_text(encoding="utf-8"),
            "docs/llms.txt": (ROOT / "docs/llms.txt").read_text(encoding="utf-8"),
            "docs/guides/installation.html": (ROOT / "docs/guides/installation.html").read_text(encoding="utf-8"),
        }
        historical = {
            "README.md": "\nSince v1.16.0: [HD-D release](docs/releases/v1.16.0.md).\n",
            "docs/index.html": '\n<p>Since v1.16.0: <a href="releases/v1.16.0.md">HD-D release</a>.</p>\n',
            "docs/INSTALLATION.md": "\nSince v1.16.0: [HD-D release](releases/v1.16.0.md).\n",
            "docs/llms.txt": "\nSince v1.16.0: [HD-D release](https://mfahsold.github.io/lixity/releases/v1.16.0.md).\n",
            "docs/guides/installation.html": '\n<p>Since v1.16.0: <a href="../releases/v1.16.0.md">release history</a>.</p>\n',
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for name, text in originals.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text + historical[name], encoding="utf-8")
            with patch("sync_docs.ROOT", root):
                self.assertCountEqual(check_or_sync_files(next_version, check_only=True), originals)
                for name, text in originals.items():
                    self.assertEqual((root / name).read_text(encoding="utf-8"), text + historical[name])

                check_or_sync_files(next_version)
                self.assertEqual(find_version_drift(next_version), [])
                for name in originals:
                    content = (root / name).read_text(encoding="utf-8")
                    self.assertIn(f"releases/v{next_version}.md", content)
                    self.assertNotIn(f"releases/v{current}.md", content)
                    self.assertIn(historical[name], content)
                    # Keep the label current but make only its target stale.
                    (root / name).write_text(
                        content.replace(f"releases/v{next_version}.md", f"releases/v{current}.md", 1),
                        encoding="utf-8",
                    )
                findings = find_version_drift(next_version)
                self.assertEqual(len(findings), len(originals))
                self.assertTrue(all("current release-note target" in finding for finding in findings))

    def test_zenodo_metadata_matches_citation_and_license(self):
        """The Zenodo deposit describes the same work as CITATION.cff."""
        import json

        metadata = json.loads(
            (Path(__file__).resolve().parents[1] / ".zenodo.json").read_text(encoding="utf-8")
        )
        self.assertEqual(metadata["upload_type"], "software")
        self.assertEqual(metadata["license"], "AGPL-3.0-or-later")
        self.assertEqual(metadata["access_right"], "open")
        self.assertEqual([creator["name"] for creator in metadata["creators"]],
                         ["Fahsold, Matthias"])
        self.assertTrue(metadata["title"].startswith("Lixity"))
        self.assertTrue(any(item["scheme"] == "url" for item in metadata["related_identifiers"]))

    def test_citation_release_metadata_syncs_without_changing_paper_evidence(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift

        citation = 'cff-version: 1.2.0\nversion: "0.1.0"\ndate-released: "2000-01-01"\nauthors: []\n'
        paper = (
            "[the v0.1.0 archive][release-doi] identifies the software version.\n"
            "[samples]: https://github.com/mfahsold/lixity/tree/v0.1.0/samples\n"
            "[release-doi]: https://doi.org/10.5281/zenodo.123456\n"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "CITATION.cff"
            path.write_text(citation, encoding="utf-8")
            paper_path = root / "paper/paper.md"
            paper_path.parent.mkdir(parents=True)
            paper_path.write_text(paper, encoding="utf-8")
            (root / "CHANGELOG.md").write_text("## [2.3.4] - 2026-10-05\n", encoding="utf-8")
            with patch("sync_docs.ROOT", root):
                self.assertEqual(check_or_sync_files("2.3.4", check_only=True), ["CITATION.cff"])
                self.assertEqual(path.read_text(encoding="utf-8"), citation)
                self.assertEqual(paper_path.read_text(encoding="utf-8"), paper)
                findings = find_version_drift("2.3.4")
                self.assertTrue(any("CITATION.cff" in finding for finding in findings))
                self.assertFalse(any("paper/paper.md" in finding for finding in findings))
                check_or_sync_files("2.3.4")
                self.assertEqual(path.read_text(encoding="utf-8"), citation.replace(
                    'version: "0.1.0"', 'version: "2.3.4"').replace("2000-01-01", "2026-10-05"))
                self.assertEqual(paper_path.read_text(encoding="utf-8"), paper)
                self.assertEqual(check_or_sync_files("2.3.4", check_only=True), [])
                self.assertEqual(find_version_drift("2.3.4"), [])

    def test_audio_worker_package_pin_sync_preserves_historical_feature_versions(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift

        original = "Version 0.7.7 introduced audio. Install `lixity==0.8.1`.\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            installation = root / "docs/INSTALLATION.md"
            installation.parent.mkdir(parents=True)
            installation.write_text(original, encoding="utf-8")
            with patch("sync_docs.ROOT", root):
                self.assertTrue(find_version_drift("0.8.2"))
                self.assertEqual(check_or_sync_files("0.8.2", check_only=True), ["docs/INSTALLATION.md"])
                check_or_sync_files("0.8.2")
                self.assertEqual(installation.read_text(encoding="utf-8"),
                                 original.replace("lixity==0.8.1", "lixity==0.8.2"))
                self.assertEqual(find_version_drift("0.8.2"), [])

    def test_wheel_install_pin_checks_and_syncs_both_tag_and_artifact_version(self):
        import tempfile
        from unittest.mock import patch

        from sync_docs import check_or_sync_files, find_version_drift

        old = "https://github.com/mfahsold/lixity/releases/download/v1.2.3/lixity-9.8.7-py3-none-any.whl"
        new = "https://github.com/mfahsold/lixity/releases/download/v2.3.4/lixity-2.3.4-py3-none-any.whl"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            readme = root / "README.md"
            readme.write_text("Install with uv: " + old + "\n")
            with patch("sync_docs.ROOT", root):
                self.assertEqual(check_or_sync_files("2.3.4", check_only=True), ["README.md"])
                self.assertIn(old, readme.read_text())
                self.assertEqual(len(find_version_drift("2.3.4")), 2)
                check_or_sync_files("2.3.4")
                self.assertEqual(readme.read_text(), "Install with uv: " + new + "\n")
                self.assertEqual(find_version_drift("2.3.4"), [])

    def test_changelog_matches_current_version(self):
        from lixity import __version__
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"## [{__version__}]", changelog)
        self.assertIn(f"[{__version__}]: https://github.com/mfahsold/lixity/compare/", changelog)

    def test_release_notes_exist_for_current_version(self):
        from lixity import __version__
        release_notes = ROOT / "docs" / "releases" / f"v{__version__}.md"
        self.assertTrue(release_notes.is_file(), f"Missing release notes file: {release_notes}")

    def test_published_tree_has_no_broken_links(self):
        """Resolve documentation and CLI manual links against the staged site.

        Staging flattens ``docs/<name>`` to ``/<name>``, so a link that is
        correct when browsing the checkout can still break on the site. This
        validates the staged tree rather than the repository, which is what a
        reader actually receives.
        """
        from lixity.cli_help import COMMAND_HELP
        from lixity.site import DOCS_BASE, docs_url

        output = _staged_docs_site()
        anchor_cache: dict[Path, set[str]] = {}

        def anchors(target: Path) -> set[str]:
            cached = anchor_cache.get(target)
            if cached is not None:
                return cached
            found = _document_anchors(target)
            anchor_cache[target] = found
            return found

        broken: list[str] = []

        def check_link(directory: Path, source: str, target: str) -> None:
            path, _, anchor = target.partition("#")
            path = path.partition("?")[0]
            if path == DOCS_BASE or path.startswith(DOCS_BASE + "/"):
                resolved = (output / path.removeprefix(DOCS_BASE).lstrip("/")).resolve()
            elif path.startswith(("https://", "http://", "mailto:")):
                return
            else:
                resolved = (directory / path).resolve()
            if resolved.is_dir():
                resolved = resolved / "index.html"
            if not resolved.is_relative_to(output) or (
                not resolved.is_file() and not _is_offloaded_video_target(output, resolved)
            ) or (
                anchor and (not resolved.is_file() or anchor not in anchors(resolved))
            ):
                broken.append(f"{source} -> {target}")

        for md in output.rglob("*.md"):
            for m in re.finditer(r"\]\(([^)#]+(?:#[^)]*)?)\)", md.read_text(encoding="utf-8")):
                check_link(md.parent, md.relative_to(output).as_posix(), m.group(1))
        for command, (manual, _, _) in COMMAND_HELP.items():
            check_link(output, f"lixity {command} --help", docs_url(manual))
        wiki_dir = ROOT / "docs" / "wiki"
        wiki_base = "https://github.com/mfahsold/lixity/wiki"
        repo_docs = "https://github.com/mfahsold/lixity/blob/main/docs/"
        wiki_pages = {path.stem for path in wiki_dir.glob("*.md")}
        for page in wiki_dir.glob("*.md"):
            source = page.relative_to(ROOT).as_posix()
            for target in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                path, _, anchor = target.partition("#")
                if path == wiki_base or path.startswith(wiki_base + "/"):
                    slug = path.removeprefix(wiki_base).lstrip("/") or "Home"
                    if slug not in wiki_pages or (anchor and anchor not in anchors(wiki_dir / f"{slug}.md")):
                        broken.append(f"{source} -> {target}")
                elif target.startswith(repo_docs):
                    check_link(wiki_dir, source, docs_url(target.removeprefix(repo_docs)))
                else:
                    check_link(wiki_dir, source, target)
        self.assertEqual(broken, [], f"Broken links in the published site: {broken}")

        raw_md_hrefs: list[str] = []
        for html_file in sorted(
            [*output.glob("index*.html"), *(output / "guides").glob("*.html"), *(output / "blog").glob("*.html")]
        ):
            html_text = html_file.read_text(encoding="utf-8")
            raw_md_hrefs.extend(
                f"{html_file.relative_to(output)} -> {m.group(1)}"
                for m in re.finditer(
                    r'''<a\b[^>]*\bhref=["'](?!https?://|mailto:|#)([^"'#?]+\.md)(?:[#?][^"']*)?["']''',
                    html_text,
                    re.IGNORECASE,
                )
            )
        self.assertEqual(
            raw_md_hrefs,
            [],
            f"GitHub Pages HTML pages must not link to raw .md files: {raw_md_hrefs}",
        )

    def test_wiki_sync_previews_before_publishing_and_preserves_wiki_only_pages(self):
        import os
        import shutil
        import subprocess
        import tempfile
        from unittest.mock import patch

        import sync_wiki

        git = shutil.which("git")
        if not git:
            self.skipTest("Git is required for a disposable wiki clone")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            home = root / "checkout"
            home.mkdir()
            remote = root / "remote.git"
            source = root / "source"
            source.mkdir()
            git_env = {
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_AUTHOR_NAME": "Wiki Test",
                "GIT_AUTHOR_EMAIL": "wiki-test@example.test",
                "GIT_COMMITTER_NAME": "Wiki Test",
                "GIT_COMMITTER_EMAIL": "wiki-test@example.test",
            }

            def command(*args, cwd=home):
                return subprocess.check_output([git, *args], cwd=cwd, text=True)  # noqa: S603

            with patch.dict(os.environ, git_env), patch.multiple(sync_wiki, WIKI_DIR=source, WIKI_REMOTE=str(remote)):
                command("init", "--quiet", "--initial-branch=published")
                (home / "Home.md").write_text("Old overview\n", encoding="utf-8")
                (home / "Community.md").write_text("Wiki-only page\n", encoding="utf-8")
                command("add", "Home.md", "Community.md")
                command("commit", "--quiet", "-m", "Initialize published wiki")
                command("clone", "--quiet", "--bare", str(home), str(remote))
                previous = command("rev-parse", "HEAD", cwd=remote)
                (source / "Home.md").write_text("Updated overview\n", encoding="utf-8")
                (source / "Notes.txt").write_text("Scratch file\n", encoding="utf-8")

                self.assertEqual(sync_wiki.main([]), 0)
                self.assertEqual(command("rev-parse", "HEAD", cwd=remote), previous)
                self.assertEqual(sync_wiki.main(["--publish"]), 0)
                published = command("rev-parse", "HEAD", cwd=remote)
                self.assertNotEqual(published, previous)
                self.assertEqual(command("show", "HEAD:Home.md", cwd=remote), "Updated overview\n")
                self.assertEqual(command("show", "HEAD:Community.md", cwd=remote), "Wiki-only page\n")
                self.assertEqual(command("ls-tree", "--name-only", "HEAD", cwd=remote).splitlines(),
                                 ["Community.md", "Home.md"])
                self.assertEqual(sync_wiki.main(["--publish"]), 0)
                self.assertEqual(command("rev-parse", "HEAD", cwd=remote), published)

    def test_repository_root_documents_are_linked_by_absolute_url(self):
        """Nothing outside docs/ is published, so cross-references must be absolute."""
        root_docs = {"README.md", "CONTRIBUTING.md", "SECURITY.md", "LICENSE", "CHANGELOG.md"}
        offenders: list[str] = []
        for md in (ROOT / "docs").rglob("*.md"):
            for m in re.finditer(r"\]\((?!https?://|mailto:|#)([^)]+)\)", md.read_text(encoding="utf-8")):
                target = unquote(urlsplit(m.group(1)).path)
                if (md.parent / target).resolve() in {ROOT / name for name in root_docs}:
                    offenders.append(f"{md.relative_to(ROOT)} -> {target}")
        self.assertEqual(
            offenders, [],
            "These targets are not published; link them by absolute repository URL: "
            f"{offenders}",
        )

    def test_architecture_process_diagrams_retain_current_boundaries(self):
        architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        workspace = (ROOT / "docs" / "WORKSPACE_ARCHITECTURE.md").read_text(encoding="utf-8")
        audio = (ROOT / "docs" / "AUDIO_ARCHITECTURE.md").read_text(encoding="utf-8")
        data_model = (ROOT / "docs" / "research" / "DATA_MODEL.md").read_text(encoding="utf-8")
        blocks = _mermaid_blocks(ROOT / "docs" / "ARCHITECTURE.md")
        model_blocks = _mermaid_blocks(ROOT / "docs" / "research" / "DATA_MODEL.md")

        self.assertIn("Commit draft and original bytes to recovery SQLite", architecture)
        self.assertIn("lixity-desktop-ready/1 with ready, host, port and version", architecture)
        self.assertIn("Scoped route handlers and context guards", architecture)
        self.assertIn("Chapter cache hit", audio)
        self.assertIn("Context still current and not cancelled?", audio)
        self.assertIn("Explicit reindex or refresh-enabled search", data_model)
        self.assertIn("research/revisions/<kind>/<uuid>/<revision>.json", data_model)
        self.assertIn("Mermaid Tiny 12.4.1", architecture)
        self.assertIn("Read-only exports start with offline vectors", architecture)
        self.assertIn("Recheck source, config identity and bytes", data_model)
        self.assertIn("XDG data, cache and state overrides must be absolute", architecture)
        self.assertIn("renders `display_body` when supplied", workspace)
        self.assertIn("appear as `planned_items` without fabricated metrics", data_model)
        self.assertNotIn("Immutable source, settings and direction snapshot", architecture)
        self.assertNotIn("Stage --> Verify", architecture)
        self.assertNotIn("Chapter audio, available in 0.8.1", architecture)
        self.assertNotIn("Mermaid tiny 12.2.0", architecture)
        self.assertNotIn("single owner for reading `LIXITY_*`", architecture)
        self.assertNotIn("capabilities such as collections", architecture)

        model_site_flow = next(block for block in model_blocks if "Optional preflight invocation" in block)
        self.assertIn("Atomic no-replace directory publication", model_site_flow)
        self.assertIn("409; discard candidate", model_site_flow)
        pages_flow = next(block for block in blocks if "docs-generated-check" in block)
        self.assertLess(pages_flow.index("Generated --> Verify"), pages_flow.index("Verify --> Stage"))

    def test_markdown_relative_links_and_anchors_resolve(self):
        broken: list[tuple[str, str]] = []
        anchor_cache: dict[Path, set[str]] = {}

        def cached_anchors(target: Path) -> set[str]:
            cached = anchor_cache.get(target)
            if cached is None:
                cached = _document_anchors(target)
                anchor_cache[target] = cached
            return cached

        documents = [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md"), ROOT / "desktop" / "README.md"]
        for md_file in documents:
            text = md_file.read_text(encoding="utf-8")
            for m in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)", text):
                target = m.group(2).strip()
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                parsed = urlsplit(target)
                path_part = unquote(parsed.path)
                fragment = unquote(parsed.fragment)
                if not path_part and not fragment:
                    continue
                resolved = (md_file.parent / path_part).resolve() if path_part else md_file.resolve()
                if resolved.is_dir():
                    resolved = next((resolved / name for name in ("index.html", "README.md")
                                     if (resolved / name).is_file()), resolved)
                if (not resolved.exists() or (fragment and resolved.suffix in {".md", ".html"}
                                              and fragment not in cached_anchors(resolved))):
                    broken.append((str(md_file.relative_to(ROOT)), target))
        self.assertEqual(broken, [], f"Broken relative markdown links or anchors found: {broken}")

    def test_demo_artifacts_fit_their_size_budgets(self):
        import tempfile

        from build_examples import DEMO_PAGE_BUDGETS, MAX_PAGE_BYTES, check_demo_budgets
        from public_demos import DEMO_REPORT_BUDGET, DEMOS

        check_demo_budgets(ROOT)
        for demo in DEMOS.values():
            self.assertEqual(DEMO_PAGE_BUDGETS[f"docs/{demo.report_path}"], DEMO_REPORT_BUDGET)
        for slug in ("effi-briest", "pride-and-prejudice"):
            self.assertLessEqual((ROOT / f"docs/examples/{slug}.html").stat().st_size, MAX_PAGE_BYTES)

        with tempfile.TemporaryDirectory() as directory:
            temp_root = Path(directory)
            for relative in DEMO_PAGE_BUDGETS:
                target = temp_root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"ok")
            check_demo_budgets(temp_root)
            first_rel, first_budget = next(iter(DEMO_PAGE_BUDGETS.items()))
            (temp_root / first_rel).write_bytes(b"x" * (first_budget + 1))
            with self.assertRaises(SystemExit) as failure:
                check_demo_budgets(temp_root)
            self.assertIn("exceeds the published demo size budget", str(failure.exception))
