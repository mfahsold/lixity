"""Tests for lixity.server – loopback development server and interactive dashboard."""

import errno
import io
import json
import os
import shutil
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

import pytest

from lixity import log
from lixity.io import FileUtils
from lixity.server import (
    LixityServerHandler,
    build_server_dashboard,
    collect_artifacts,
    run_server,
    sanitize_filename,
)
from tests.support import LoopbackServer, restore_handler_state, snapshot_handler_state


def _free_port() -> int:
    """Reserve and release a port so the server's pre-bind probe finds it free."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class TestLixityServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_state = snapshot_handler_state()
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.exports_dir = os.path.join(cls.temp_dir.name, "exports")
        os.makedirs(cls.exports_dir, exist_ok=True)
        LixityServerHandler.source_input = None
        LixityServerHandler.workspace_root = cls.temp_dir.name
        LixityServerHandler.exports_dir = cls.exports_dir
        LixityServerHandler.language = "en"
        LixityServerHandler.title = "Test Dashboard"
        LixityServerHandler.title_custom = False
        LixityServerHandler.refresh()

        cls.loop = LoopbackServer(LixityServerHandler).start()
        cls.port = cls.loop.port

    @classmethod
    def tearDownClass(cls):
        cls.loop.close()
        restore_handler_state(cls.base_state)
        cls.temp_dir.cleanup()

    def make_request(
        self,
        path: str = "/",
        method: str = "GET",
        body: str | bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, bytes, dict[str, str]]:
        response = self.loop.request(
            path,
            method=method,
            body=body,
            headers={"Host": f"127.0.0.1:{self.port}", **(headers or {})},
        )
        return response.status, response.body, response.headers

    def test_sanitize_filename(self):
        self.assertEqual(sanitize_filename("normal.md"), "normal.md")
        self.assertEqual(sanitize_filename("../../../etc/passwd.md"), "passwd.md")
        self.assertEqual(sanitize_filename("bad;file|name.md"), "manuscript.md")
        self.assertEqual(sanitize_filename(""), "manuscript.md")
        self.assertEqual(sanitize_filename(None), "manuscript.md")

    def test_build_server_dashboard_empty(self):
        html, info = build_server_dashboard(None, language="en", title="Empty Project")
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("Empty Project", html)
        self.assertIn('id="btn-modal-open-project"', html)
        self.assertIn('id="settings-form"', html)
        self.assertIn('id="research-manager"', html)
        self.assertIn('data-action="analyze"', html)
        self.assertNotIn('data-action="rebuild"', html)
        self.assertIn("Update analysis", html)
        for absent in (
            'id="ms-file"',
            'id="nda-manager"',
            'data-action="export"',
            'data-action="sync"',
            'data-action="audit"',
            'data-action="prune"',
            'data-action="gdrive"',
        ):
            self.assertNotIn(absent, html)
        self.assertEqual(info["chapters"], 0)
        self.assertEqual(info["paragraphs"], 0)
        self.assertTrue(info["is_empty"])

    def test_build_server_dashboard_with_file(self):
        with tempfile.TemporaryDirectory() as td:
            ms = Path(td) / "book.md"
            ms.write_text("## Chapter 1\n\nIt was a dark and stormy night.\n", encoding="utf-8")
            html, info = build_server_dashboard(str(ms), language="en")
            self.assertIn("<!DOCTYPE html>", html)
            self.assertEqual(info["chapters"], 1)
            self.assertEqual(info["paragraphs"], 1)
            self.assertFalse(info["is_empty"])

    def test_get_dashboard_ok(self):
        status, body, headers = self.make_request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"<!DOCTYPE html>", body)
        self.assertIn(b'id="research-manager"', body)
        self.assertTrue(headers.get("content-type", "").startswith("text/html"))
        self.assertEqual(headers.get("x-frame-options"), "DENY")
        self.assertEqual(headers.get("x-content-type-options"), "nosniff")

    def test_dashboard_shell_sets_a_nonce_content_security_policy(self):
        import re

        status, body, headers = self.make_request("/")
        self.assertEqual(status, 200)
        csp = headers.get("content-security-policy", "")
        self.assertIn("default-src 'none'", csp)
        self.assertIn("form-action 'none'", csp)
        directives = dict(part.strip().split(" ", 1) for part in csp.split(";"))
        self.assertEqual(directives["img-src"].split(),
                         ["'self'", "data:", "blob:", "https://tile.openstreetmap.org"])
        self.assertEqual(directives["connect-src"], "'self'")
        match = re.search(r"script-src 'nonce-([A-Za-z0-9_-]+)'", csp)
        self.assertIsNotNone(match, csp)
        nonce = match.group(1)
        self.assertIn(f'<script nonce="{nonce}">', body.decode("utf-8"))
        self.assertEqual(headers.get("cross-origin-opener-policy"), "same-origin")
        self.assertTrue(headers.get("permissions-policy", "").startswith("camera=()"))
        # Every response carries its own nonce, so a cached page cannot stamp scripts.
        _status, second_body, second_headers = self.make_request("/")
        second = re.search(
            r"script-src 'nonce-([A-Za-z0-9_-]+)'",
            second_headers.get("content-security-policy", ""),
        )
        self.assertIsNotNone(second)
        self.assertNotEqual(nonce, second.group(1))
        self.assertIn(f'<script nonce="{second.group(1)}">', second_body.decode("utf-8"))

    def test_native_manuscript_allows_same_origin_microphone_only(self):
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as directory:
                source = Path(directory) / "voice.md"
                source.write_text("## One\n\nA synthetic recording passage.\n", encoding="utf-8")
                LixityServerHandler.workspace_root = directory
                LixityServerHandler.source_input = str(source)
                LixityServerHandler.refresh()
                status, body, headers = self.make_request("/")
                self.assertEqual(status, 200)
                self.assertIn(b'data-speech-capable="true"', body)
                self.assertEqual(headers.get("permissions-policy"),
                                 "camera=(), microphone=(self), geolocation=(), usb=(), serial=()")
                self.assertEqual(headers.get("x-frame-options"), "DENY")

                source.unlink()
                status, _, headers = self.make_request("/")
                self.assertEqual(status, 200)
                self.assertIn("microphone=()", headers.get("permissions-policy", ""))
                self.assertNotIn("/api/audio-capture.js", headers["content-security-policy"])
        finally:
            restore_handler_state(original_state)

    def test_empty_native_dashboard_does_not_enable_microphone(self):
        status, _, headers = self.make_request("/")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("permissions-policy"),
                         "camera=(), microphone=(), geolocation=(), usb=(), serial=()")
        self.assertNotIn("/api/audio-capture.js", headers["content-security-policy"])

    def test_project_paths_lists_one_level_and_preserves_project_state(self):
        original_state = snapshot_handler_state()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            (root / "Zulu").mkdir()
            (root / "alpha.md").mkdir()
            (root / ".hidden").mkdir()
            (root / "Notes.TXT").write_text("Synthetic note.\n", encoding="utf-8")
            (root / "a & 'note'.md").write_text("Synthetic note.\n", encoding="utf-8")
            (root / "other.pdf").write_bytes(b"%PDF synthetic")
            (root / ".private.md").write_text("Hidden.\n", encoding="utf-8")
            (root / "Zulu" / "nested.md").write_text("Nested.\n", encoding="utf-8")
            if os.name == "posix":
                try:
                    os.mkdir(os.fsencode(root) + b"/bad-\xff.md")
                except OSError as exc:
                    # macOS APFS rejects non-UTF-8 filenames at the kernel level.
                    if exc.errno != errno.EILSEQ:
                        raise
            with patch("lixity.server.routes_project.Path.home", return_value=root):
                status, body, _ = self.make_request("/api/project-paths")
            self.assertEqual(status, 200, body)
            result = json.loads(body)
            self.assertEqual(result["path"], str(root))
            self.assertEqual(result["parent"], str(root.parent))
            self.assertEqual(
                result["entries"],
                [
                    {
                        "name": "alpha.md",
                        "path": str(root / "alpha.md"),
                        "kind": "directory",
                        "project": False,
                    },
                    {
                        "name": "Zulu",
                        "path": str(root / "Zulu"),
                        "kind": "directory",
                        "project": False,
                    },
                    {
                        "name": "a & 'note'.md",
                        "path": str(root / "a & 'note'.md"),
                        "kind": "manuscript",
                    },
                    {"name": "Notes.TXT", "path": str(root / "Notes.TXT"), "kind": "manuscript"},
                ],
            )
            self.assertFalse(result["truncated"])
            status, body, _ = self.make_request(
                f"/api/project-paths?path={quote(str(root / 'Notes.TXT'), safe='')}"
            )
            self.assertEqual(status, 200, body)
            self.assertEqual(json.loads(body)["path"], str(root))
            empty = root / "Zulu"
            status, body, _ = self.make_request(
                f"/api/project-paths?path={quote(str(empty), safe='')}"
            )
            self.assertEqual(status, 200, body)
            self.assertEqual(
                json.loads(body)["entries"],
                [
                    {
                        "name": "nested.md",
                        "path": str(empty / "nested.md"),
                        "kind": "manuscript",
                    }
                ],
            )
            self.assertEqual(
                {name: getattr(LixityServerHandler, name) for name in original_state},
                original_state,
            )

    def test_project_paths_detects_lixity_projects_and_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            project = root / "harbour"
            (project / "research").mkdir(parents=True)
            (project / "lixity.toml").write_text(
                'title = "Harbour Story"\nlanguage = "de"\n', encoding="utf-8"
            )
            (project / "research" / "HEAD.json").write_text("{}", encoding="utf-8")
            (project / "novel.md").write_text("## One\n\nText.\n", encoding="utf-8")
            (root / "plain").mkdir()

            path = f"/api/project-paths?path={quote(str(project), safe='')}"
            status, body, _ = self.make_request(path)
            self.assertEqual(status, 200, body)
            probe = json.loads(body)["project"]
            self.assertTrue(probe["detected"])
            self.assertTrue(probe["config"])
            self.assertTrue(probe["research"])
            self.assertEqual(probe["title"], "Harbour Story")
            self.assertEqual(probe["language"], "de")
            self.assertEqual(probe["manuscript"], "novel.md")
            self.assertEqual(probe["manuscripts"], 1)
            project_entries = {entry["name"]: entry for entry in json.loads(body)["entries"]}
            self.assertNotIn("project", project_entries["novel.md"])

            status, body, _ = self.make_request(
                f"/api/project-paths?path={quote(str(root), safe='')}"
            )
            self.assertEqual(status, 200, body)
            entries = {entry["name"]: entry for entry in json.loads(body)["entries"]}
            self.assertTrue(entries["harbour"]["project"])
            self.assertFalse(entries["plain"]["project"])

            status, body, _ = self.make_request(
                f"/api/project-paths?path={quote(str(root / 'plain'), safe='')}"
            )
            self.assertEqual(status, 200, body)
            self.assertFalse(json.loads(body)["project"]["detected"])

    def test_project_paths_errors_origin_and_bounded_listing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "item.pdf").write_text("Not a manuscript.\n", encoding="utf-8")
            for i in range(201):
                (root / f"folder-{i:03d}").mkdir()
            path = f"/api/project-paths?path={quote(str(root), safe='')}"
            status, body, _ = self.make_request(path)
            self.assertEqual(status, 200, body)
            result = json.loads(body)
            self.assertEqual(len(result["entries"]), 200)
            self.assertTrue(result["truncated"])
            self.assertEqual(result["entries"][0]["name"], "folder-000")
            self.assertEqual(result["entries"][-1]["name"], "folder-199")
            (root / "empty").mkdir()
            status, body, _ = self.make_request(
                f"/api/project-paths?path={quote(str(root / 'empty'), safe='')}"
            )
            self.assertEqual(status, 200, body)
            self.assertEqual(json.loads(body)["entries"], [])
            for target, expected, code in ((root / "missing", 404, "path-missing"),
                                           (root / "item.pdf", 400, "unsupported-manuscript-type")):
                status, body, _ = self.make_request(
                    f"/api/project-paths?path={quote(str(target), safe='')}"
                )
                self.assertEqual(status, expected, body)
                self.assertFalse(json.loads(body)["ok"])
                self.assertEqual(json.loads(body)["code"], code)
            with patch(
                "lixity.server.routes_project.os.scandir", side_effect=PermissionError("denied")
            ):
                status, body, _ = self.make_request(path)
            self.assertEqual(status, 403, body)
            self.assertFalse(json.loads(body)["ok"])
            self.assertEqual(json.loads(body)["code"], "path-unreadable")
            for headers in ({"Origin": "http://evil.example"}, {"Host": "evil.example"}):
                status, body, _ = self.make_request(path, headers=headers)
                self.assertEqual(status, 403, body)
                self.assertFalse(json.loads(body)["ok"])

    def test_untrusted_host_forbidden(self):
        status, body, _ = self.make_request("/", headers={"Host": "evil.example.com"})
        self.assertEqual(status, 403)
        self.assertIn(b"Untrusted Host forbidden", body)

    def test_loopback_ipv6_host_allowed(self):
        for host in (f"[::1]:{self.port}", "[::1]"):
            with self.subTest(host=host):
                status, body, _ = self.make_request("/", headers={"Host": host})
                self.assertEqual(status, 200, body)

    def test_cross_origin_post_forbidden(self):
        status, body, _ = self.make_request(
            "/api/rebuild",
            method="POST",
            body="{}",
            headers={
                "Origin": "http://evil.example.com",
                "Content-Type": "application/json",
            },
        )
        self.assertEqual(status, 403)
        self.assertIn(b"Cross-origin request forbidden", body)

    def test_post_invalid_content_type(self):
        status, _, _ = self.make_request(
            "/api/rebuild",
            method="POST",
            body="{}",
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(status, 415)

    def test_post_payload_too_large(self):
        status, _, _ = self.make_request(
            "/api/rebuild",
            method="POST",
            body="{}",
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(10 * 1024 * 1024),
            },
        )
        self.assertEqual(status, 413)

    def test_manuscript_docx_import_routes(self):
        from tests.test_manuscript_import import _create_synthetic_docx_bytes

        docx_bytes = _create_synthetic_docx_bytes()
        docx_path = Path(self.temp_dir.name) / "test_book.docx"
        docx_path.write_bytes(docx_bytes)
        md_target = Path(self.temp_dir.name) / "converted_book.md"

        status, body, _ = self.make_request(
            "/api/manuscript-import-preview",
            method="POST",
            body=json.dumps({"path": str(docx_path)}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertTrue(data["ok"])
        self.assertEqual(data["schema_version"], "manuscript-import-preview-local/1")
        self.assertIn("# The Mariner's Gate", data["markdown"])
        self.assertGreater(len(data["headings"]), 0)
        self.assertGreater(len(data["loss_report"]), 0)

        import base64
        status, body, _ = self.make_request(
            "/api/manuscript-import-preview",
            method="POST",
            body=json.dumps({
                "content_base64": base64.b64encode(docx_bytes).decode("ascii"),
                "filename": "uploaded.docx",
            }),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        data_b64 = json.loads(body)
        self.assertTrue(data_b64["ok"])
        self.assertEqual(data_b64["source_filename"], "uploaded.docx")
        self.assertIn("# The Mariner's Gate", data_b64["markdown"])

        status, body, _ = self.make_request(
            "/api/manuscript-import-convert",
            method="POST",
            body=json.dumps({"path": str(docx_path), "output_path": str(md_target)}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        conv_data = json.loads(body)
        self.assertTrue(conv_data["ok"])
        self.assertTrue(md_target.is_file())
        self.assertEqual(md_target.read_text(encoding="utf-8"), conv_data["markdown"])

        original_markdown = "An existing synthetic draft.\n"
        md_target.write_text(original_markdown, encoding="utf-8")
        for overwrite, expected_status in ((False, 400), (True, 200)):
            with self.subTest(overwrite=overwrite):
                status, _, _ = self.make_request(
                    "/api/manuscript-import-convert",
                    method="POST",
                    body=json.dumps({"path": str(docx_path), "output_path": str(md_target), "overwrite": overwrite}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, expected_status)
                expected_markdown = conv_data["markdown"] if overwrite else original_markdown
                self.assertEqual(md_target.read_text(encoding="utf-8"), expected_markdown)
                self.assertEqual(docx_path.read_bytes(), docx_bytes)

    def test_word_view_is_explicit_and_conversion_can_pin_previewed_bytes(self):
        from tests.test_manuscript_import import _word_body

        src = Path(self.temp_dir.name) / "edited.docx"
        out = src.with_suffix(".md")
        src.write_bytes(_word_body(
            "<w:p><w:r><w:t>Ich komme</w:t></w:r><w:ins><w:r><w:t> nicht</w:t></w:r></w:ins>"
            "<w:r><w:t>.</w:t></w:r></w:p>"
        ))

        def request(action, status, **fields):
            actual, body, _ = self.make_request(
                "/api/manuscript-import-" + action, method="POST",
                body=json.dumps({"path": str(src), **fields}), headers={"Content-Type": "application/json"},
            )
            self.assertEqual(actual, status)
            return json.loads(body)

        for action in ("preview", "convert"):
            self.assertEqual(request(action, 409)["code"], "docx-choice-required")
            for value in (True, "both", ["final"]):
                request(action, 400, tracked_changes=value)
        self.assertFalse(out.exists())
        self.assertEqual(request("preview", 200, tracked_changes="original")["markdown"], "Ich komme.\n")
        preview = request("preview", 200, tracked_changes="final")
        self.assertEqual(preview["markdown"], "Ich komme nicht.\n")
        selected = {"tracked_changes": "final", "expected_source_sha256": preview["source_sha256"]}
        self.assertEqual(request("convert", 200, **selected)["markdown"], preview["markdown"])
        src.write_bytes(_word_body("<w:p><w:r><w:t>Andere Fassung</w:t></w:r></w:p>"))
        self.assertEqual(request("convert", 409, overwrite=True, **selected)["code"], "docx-source-changed")
        src.write_bytes(_word_body("<w:altChunk/>"))
        self.assertEqual(request("convert", 422, overwrite=True)["code"], "docx-unsupported")
        self.assertEqual(out.read_text(encoding="utf-8"), preview["markdown"])

    def test_manuscript_docx_conversion_validates_intent_before_invoking_converter(self):
        for options, message in (
            ({"overwrite": "false"}, "Overwrite must be a boolean"),
            ({"overwrite": 1}, "Overwrite must be a boolean"),
            ({"output_path": ["draft.md"]}, "Output path must be a nonblank string or omitted"),
            ({"output_path": " "}, "Output path must be a nonblank string or omitted"),
        ):
            with self.subTest(options=options), patch("lixity.server.routes_project.convert_docx") as convert:
                status, body, _ = self.make_request(
                    "/api/manuscript-import-convert",
                    method="POST",
                    body=json.dumps({"path": "synthetic.docx", **options}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 400)
                self.assertEqual(json.loads(body), {"ok": False, "message": message})
                convert.assert_not_called()

    def test_post_rebuild_success(self):
        status, body, _ = self.make_request(
            "/api/rebuild",
            method="POST",
            body="{}",
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertIn(b'"ok": true', body)

    def test_post_settings_validation(self):
        # Invalid: z_strong < z_mild
        status, _, _ = self.make_request(
            "/api/settings",
            method="POST",
            body='{"z_mild": 4.0, "z_strong": 2.0}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)

        # Valid settings
        status, body, _ = self.make_request(
            "/api/settings",
            method="POST",
            body='{"z_mild": 2.0, "z_strong": 3.0, "fdr_q": 0.1, "language": "en"}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertIn(b'"ok": true', body)

    def test_settings_preserve_threshold_fields_not_exposed_in_ui(self):
        from lixity.style_fingerprint import FingerprintThresholds

        original_state = snapshot_handler_state()
        try:
            LixityServerHandler.thresholds = FingerprintThresholds(fdr_method="by", min_chapters=5)
            status, body, _ = self.make_request(
                "/api/settings",
                method="POST",
                body=json.dumps({"language": "fr"}),
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(status, 200, body)
            self.assertEqual(LixityServerHandler.thresholds.fdr_method, "by")
            self.assertEqual(LixityServerHandler.thresholds.min_chapters, 5)
        finally:
            restore_handler_state(original_state)

    def test_research_compare_uses_current_analysis_language(self):
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as td:
                project = Path(td)
                (project / "research").mkdir()
                manuscript = project / "manuscript.md"
                manuscript.write_text("## Kapitel\n\nEin synthetischer Absatz.\n", encoding="utf-8")
                LixityServerHandler.research_dir = str(project)
                LixityServerHandler.source_input = str(manuscript)
                LixityServerHandler.language = "de"
                with patch(
                    "lixity.server.routes_research.research_api.compare_source",
                    return_value={"summary": {}},
                ) as compare:
                    status, body, _ = self.make_request(
                        "/api/research-compare",
                        method="POST",
                        body=json.dumps({"source_id": "synthetic-source"}),
                        headers={"Content-Type": "application/json"},
                    )
                self.assertEqual(status, 200, body)
                compare.assert_called_once_with(
                    project,
                    "synthetic-source",
                    str(manuscript),
                    language="de",
                )
        finally:
            restore_handler_state(original_state)

    def test_post_load_and_markers(self):
        sample_text = "## Act 1\n\nFirst line of the story.\nSecond line.\n"
        payload = json.dumps({"name": "loaded_novel.md", "content": sample_text})

        # Load manuscript
        status, body, _ = self.make_request(
            "/api/load",
            method="POST",
            body=payload,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertIn(b'"ok": true', body)
        self.assertEqual(LixityServerHandler.dashboard_info["chapters"], 1)

        # Add marker
        marker_payload = json.dumps({"kind": "pruefen", "line": 2, "note": "Check fact"})
        status, body, _ = self.make_request(
            "/api/marker-add",
            method="POST",
            body=marker_payload,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertIn(b'"ok": true', body)

        with open(LixityServerHandler.source_input, encoding="utf-8") as f:
            marked_text = f.read()
        self.assertIn("<!-- LIXITY-MARKER", marked_text)
        self.assertIn('kind="pruefen"', marked_text)

        # Resolve marker
        resolve_payload = json.dumps({"id": "39937c60"})
        status, body, _ = self.make_request(
            "/api/marker-resolve",
            method="POST",
            body=resolve_payload,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertIn(b'"ok": true', body)

    def test_load_rejects_existing_saved_copy_without_switching_project(self):
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as td:
                exports = Path(td) / "exports"
                saved = exports / "manuscripts" / "draft.md"
                saved.parent.mkdir(parents=True)
                original_bytes = b"## Original\n\nKeep these words.\n"
                saved.write_bytes(original_bytes)
                LixityServerHandler.workspace_root = td
                LixityServerHandler.exports_dir = str(exports)
                before_source = LixityServerHandler.source_input
                before_html = LixityServerHandler.dashboard_html
                status, body, _ = self.make_request(
                    "/api/load",
                    method="POST",
                    body=json.dumps(
                        {"name": "draft.md", "content": "## Replacement\n\nNew words."}
                    ),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 409, body)
                self.assertFalse(json.loads(body)["ok"])
                self.assertEqual(saved.read_bytes(), original_bytes)
                self.assertEqual(LixityServerHandler.source_input, before_source)
                self.assertEqual(LixityServerHandler.dashboard_html, before_html)
        finally:
            restore_handler_state(original_state)

    def test_artifact_links_use_the_served_route_and_limit(self):
        target = Path(self.exports_dir) / "linked.html"
        target.write_text("<p>Synthetic artifact.</p>", encoding="utf-8")
        self.addCleanup(target.unlink, missing_ok=True)
        linked = [
            item for item in collect_artifacts(self.exports_dir) if item["name"] == "linked.html"
        ]
        self.assertEqual(linked[0]["href"], "/artifact/linked.html")
        status, body, headers = self.make_request(linked[0]["href"])
        self.assertEqual(status, 200)
        self.assertEqual(body, target.read_bytes())
        self.assertTrue(headers.get("content-type", "").startswith("text/html"))
        self.assertEqual(headers.get("permissions-policy"),
                         "camera=(), microphone=(), geolocation=(), usb=(), serial=()")
        with patch("lixity.server.handler.MAX_ARTIFACT_BYTES", 4):
            status, _, _ = self.make_request("/artifact/linked.html")
        self.assertEqual(status, 413)

    def test_standalone_unsupported_actions_fail_without_refresh_or_artifacts(self):
        original_html = LixityServerHandler.dashboard_html
        original_source = LixityServerHandler.source_input
        before_artifacts = sorted(Path(self.exports_dir).glob("*"))
        with patch.object(
            LixityServerHandler, "refresh", side_effect=AssertionError("unexpected refresh")
        ):
            for action in ("export", "sync", "audit", "prune", "gdrive"):
                with self.subTest(action=action):
                    status, body, _ = self.make_request(
                        f"/api/{action}",
                        method="POST",
                        body="{}",
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 501, body)
                    self.assertFalse(json.loads(body)["ok"])
        self.assertEqual(LixityServerHandler.dashboard_html, original_html)
        self.assertEqual(LixityServerHandler.source_input, original_source)
        self.assertEqual(sorted(Path(self.exports_dir).glob("*")), before_artifacts)

    def test_analysis_and_rebuild_actions_refresh_successfully(self):
        for action in ("analyze", "rebuild"):
            with self.subTest(action=action):
                status, body, _ = self.make_request(
                    f"/api/{action}",
                    method="POST",
                    body="{}",
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                data = json.loads(body)
                self.assertTrue(data["ok"])
                self.assertTrue(data["reload"])

    def test_artifact_serving_and_traversal_protection(self):
        test_pdf = Path(self.exports_dir) / "novel.pdf"
        test_pdf.write_bytes(b"%PDF-1.4 sample content")

        # Valid artifact fetch
        status, body, headers = self.make_request("/artifact/novel.pdf")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"%PDF-1.4 sample content")
        self.assertEqual(headers.get("content-type"), "application/pdf")

        # Directory traversal attempt
        status, _, _ = self.make_request("/artifact/../../etc/passwd")
        self.assertEqual(status, 404)

    def test_run_server_validation(self):
        with self.assertRaises(ValueError):
            run_server(host="192.168.1.100")

    def test_run_server_reports_occupied_port_before_setup(self):
        """A busy port must abort with guidance instead of a bare OSError."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as blocker:
            blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            blocker.bind(("127.0.0.1", 0))
            blocker.listen(1)
            busy_port = blocker.getsockname()[1]

            # Prove the probe is what aborts: setup must not have run yet.
            with (
                patch("lixity.server.runtime.resolve_project_target") as resolve,
                patch("lixity.server.runtime.os.makedirs") as makedirs,
                self.assertRaises(RuntimeError) as raised,
            ):
                run_server(host="127.0.0.1", port=busy_port, no_project=True)

            message = str(raised.exception)
            self.assertIn(f"Port {busy_port} is already in use", message)
            self.assertIn("--port", message)
            resolve.assert_not_called()
            makedirs.assert_not_called()

    def test_research_record_and_history_routes_forward_pinned_revision(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "research").mkdir()
            with (
                patch.object(LixityServerHandler, "get_research_root", return_value=root),
                patch(
                    "lixity.server.routes_research.research_api.get_record",
                    return_value={"record": {"revision": 1}},
                ) as get_record,
                patch(
                    "lixity.server.routes_research.research_api.record_history",
                    return_value={"revisions": []},
                ) as history,
            ):
                status, body, _ = self.make_request(
                    "/api/research/record?kind=dossier&id=urn%3Auuid%3Adossier&revision=1"
                )
                self.assertEqual(status, 200, body)
                self.assertTrue(json.loads(body)["ok"])
                get_record.assert_called_once_with(
                    root, "dossier", "urn:uuid:dossier", revision=1, include_character_binding=False,
                    metrics_source=None,
                )
                status, body, _ = self.make_request(
                    "/api/research/history?kind=dossier&id=urn%3Auuid%3Adossier"
                )
                self.assertEqual(status, 200, body)
                self.assertTrue(json.loads(body)["ok"])
                history.assert_called_once_with(root, "dossier", "urn:uuid:dossier")

    def test_research_revision_prepare_is_read_only_and_validates_input(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "research").mkdir()
            valid = {
                "kind": "dossier",
                "id": "urn:uuid:dossier",
                "base_revision": 1,
                "changes": {"body": "My draft"},
                "resolutions": {"title": "mine"},
            }
            with (
                patch.object(LixityServerHandler, "get_research_root", return_value=root),
                patch(
                    "lixity.server.routes_research.research_api.prepare_record_revision",
                    return_value={"ready": True},
                ) as prepare,
                patch("lixity.server.routes_research.research_api.revise_record") as revise,
            ):
                status, body, _ = self.make_request(
                    "/api/research-record-prepare",
                    method="POST",
                    body=json.dumps(valid),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                self.assertTrue(json.loads(body)["ready"])
                prepare.assert_called_once_with(
                    root,
                    "dossier",
                    "urn:uuid:dossier",
                    base_revision=1,
                    changes={"body": "My draft"},
                    resolutions={"title": "mine"},
                )
                prepare.reset_mock()
                for payload in (
                    {**valid, "base_revision": True},
                    {**valid, "changes": {}},
                    {**valid, "kind": "source"},
                    {**valid, "resolutions": []},
                ):
                    status, body, _ = self.make_request(
                        "/api/research-record-prepare",
                        method="POST",
                        body=json.dumps(payload),
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 400, body)
                prepare.assert_not_called()
                revise.assert_not_called()

    def test_research_revision_batch_routes_require_valid_explicit_actions(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "research").mkdir()
            operations = [
                {
                    "kind": "dossier",
                    "id": "urn:uuid:dossier",
                    "expected_revision": 1,
                    "changes": {"body": "Reviewed draft"},
                    "change_kind": "correction",
                    "reason": "Reviewed together",
                }
            ]
            with (
                patch.object(LixityServerHandler, "get_research_root", return_value=root),
                patch(
                    "lixity.server.routes_research.research_api.prepare_record_revisions",
                    return_value={"ready": True},
                ) as prepare,
                patch(
                    "lixity.server.routes_research.research_api.apply_record_revisions",
                    return_value={"records": []},
                ) as apply,
            ):
                status, body, _ = self.make_request(
                    "/api/research-revision-batch-prepare",
                    method="POST",
                    body=json.dumps({"operations": operations}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                prepare.assert_called_once_with(root, operations, actor="local-author")
                apply.assert_not_called()
                status, body, _ = self.make_request(
                    "/api/research-revision-batch-apply",
                    method="POST",
                    body=json.dumps({"operations": operations, "expected_snapshot": "a" * 64}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                apply.assert_called_once_with(
                    root, operations, expected_snapshot="a" * 64, actor="local-author"
                )
                prepare.reset_mock()
                apply.reset_mock()
                for action in ("prepare", "apply"):
                    for payload in (
                        {"operations": []},
                        {"operations": "instructions"},
                        {"operations": [None]},
                        {"operations": operations, "actor": False},
                    ):
                        status, body, _ = self.make_request(
                            f"/api/research-revision-batch-{action}",
                            method="POST",
                            body=json.dumps(payload),
                            headers={"Content-Type": "application/json"},
                        )
                        self.assertEqual(status, 400, body)
                status, body, _ = self.make_request(
                    "/api/research-revision-batch-apply",
                    method="POST",
                    body=json.dumps({"operations": operations}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 400, body)
                for digest in (None, False, {}, ""):
                    status, body, _ = self.make_request(
                        "/api/research-revision-batch-apply",
                        method="POST",
                        body=json.dumps({"operations": operations, "expected_snapshot": digest}),
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 400, body)
                prepare.assert_not_called()
                apply.assert_not_called()

    def test_research_revision_batch_routes_report_conflicts_without_retrying(self):
        from lixity.research.repository import ResearchConflictError

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "research").mkdir()
            with patch.object(LixityServerHandler, "get_research_root", return_value=root):
                for action, method in (
                    ("prepare", "prepare_record_revisions"),
                    ("apply", "apply_record_revisions"),
                ):
                    with patch(
                        f"lixity.server.routes_research.research_api.{method}",
                        side_effect=ResearchConflictError("Synthetic concurrent change"),
                    ) as operation:
                        status, body, _ = self.make_request(
                            f"/api/research-revision-batch-{action}",
                            method="POST",
                            body=json.dumps({"operations": [{}], "expected_snapshot": "a" * 64}),
                            headers={"Content-Type": "application/json"},
                        )
                        self.assertEqual(status, 409, body)
                        self.assertIn("Synthetic concurrent change", json.loads(body)["message"])
                        operation.assert_called_once()

    def test_research_revision_route_rejects_invalid_inputs_without_api_call(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "research").mkdir()
            valid = {
                "kind": "decision",
                "id": "urn:uuid:decision",
                "changes": {"title": "Revised"},
                "expected_snapshot": "a" * 64,
                "expected_revision": 1,
                "change_kind": "correction",
                "reason": "Correct the heading",
            }
            invalid = (
                {**valid, "changes": "not an object"},
                {**valid, "changes": {}},
                {**valid, "expected_revision": True},
                {**valid, "expected_revision": 0},
                {**valid, "expected_snapshot": None},
                {**valid, "reason": None},
                {**valid, "kind": "source"},
                {**valid, "kind": ["claim"]},
            )
            with (
                patch.object(LixityServerHandler, "get_research_root", return_value=root),
                patch("lixity.server.routes_research.research_api.revise_record") as revise,
            ):
                for payload in invalid:
                    with self.subTest(payload=payload):
                        status, body, _ = self.make_request(
                            "/api/research-record-revise",
                            method="POST",
                            body=json.dumps(payload),
                            headers={"Content-Type": "application/json"},
                        )
                        self.assertEqual(status, 400, body)
                        self.assertFalse(json.loads(body)["ok"])
                for path in (
                    "/api/research/record?kind=decision&id=urn%3Auuid%3Adecision&revision=oops",
                    "/api/research/record?kind=decision&id=urn%3Auuid%3Adecision&revision="
                    + "9" * 5000,
                    "/api/research/history?kind=decision",
                ):
                    status, body, _ = self.make_request(path)
                    self.assertEqual(status, 400, body)
                revise.assert_not_called()

    def test_research_revision_route_success_conflict_and_project_isolation(self):
        from lixity.research.repository import ResearchConflictError

        original_source = LixityServerHandler.source_input
        original_html = LixityServerHandler.dashboard_html
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "research").mkdir()
            payload = {
                "kind": "claim",
                "id": "urn:uuid:claim",
                "changes": {"place": None},
                "expected_snapshot": "b" * 64,
                "expected_revision": 2,
                "change_kind": "supersession",
                "reason": "Interpretation changed",
            }
            with (
                patch.object(LixityServerHandler, "get_research_root", return_value=root),
                patch(
                    "lixity.server.routes_research.research_api.revise_record",
                    return_value={"record": {"revision": 3}},
                ) as revise,
            ):
                status, body, _ = self.make_request(
                    "/api/research-record-revise",
                    method="POST",
                    body=json.dumps(payload),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                self.assertTrue(json.loads(body)["ok"])
                revise.assert_called_once_with(
                    root,
                    "claim",
                    "urn:uuid:claim",
                    changes={"place": None},
                    expected_snapshot="b" * 64,
                    expected_revision=2,
                    change_kind="supersession",
                    reason="Interpretation changed",
                    actor="local-author",
                )
            with (
                patch.object(LixityServerHandler, "get_research_root", return_value=root),
                patch(
                    "lixity.server.routes_research.research_api.revise_record",
                    side_effect=ResearchConflictError("stale"),
                ),
            ):
                status, body, _ = self.make_request(
                    "/api/research-record-revise",
                    method="POST",
                    body=json.dumps(payload),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 409, body)
                self.assertFalse(json.loads(body)["ok"])
        self.assertEqual(LixityServerHandler.source_input, original_source)
        self.assertEqual(LixityServerHandler.dashboard_html, original_html)

    def test_research_endpoints_workflow(self):
        with tempfile.TemporaryDirectory() as rdir:
            orig_rdir = LixityServerHandler.research_dir
            orig_ms = LixityServerHandler.source_input
            try:
                LixityServerHandler.research_dir = rdir
                ms_path = Path(rdir) / "ms.md"
                ms_path.write_text(
                    "## Chapter 1\n\nThe archives in Prague were quiet.", encoding="utf-8"
                )
                LixityServerHandler.source_input = str(ms_path)

                # 1. Status before init
                status, body, _ = self.make_request("/api/research/status")
                self.assertEqual(status, 200)
                data = json.loads(body)
                self.assertFalse(data["initialized"])
                self.assertIn("ocr", data)
                self.assertIn("status", data["ocr"])

                # 1b. Dedicated OCR status endpoint
                ocr_status_code, ocr_body, _ = self.make_request("/api/research/ocr-status")
                self.assertEqual(ocr_status_code, 200)
                ocr_json = json.loads(ocr_body)
                self.assertTrue(ocr_json["ok"])
                self.assertIn("model_snapshot", ocr_json)

                # 1c. Dedicated OCR status endpoint with probe
                ocr_probe_code, ocr_probe_body, _ = self.make_request(
                    "/api/research/ocr-status?probe=1"
                )
                self.assertEqual(ocr_probe_code, 200)
                ocr_probe_json = json.loads(ocr_probe_body)
                self.assertTrue(ocr_probe_json["ok"])
                self.assertIn("probe", ocr_probe_json)

                # 2. Init
                init_payload = json.dumps({"title": "Test Archive", "language": "en"})
                status, body, _ = self.make_request(
                    "/api/research-init",
                    method="POST",
                    body=init_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                data = json.loads(body)
                self.assertTrue(data["ok"])

                # 3. Ingest without retention fails
                bad_ingest = json.dumps(
                    {"content": "A historic letter from 1924.", "title": "Letter"}
                )
                status, body, _ = self.make_request(
                    "/api/research-ingest",
                    method="POST",
                    body=bad_ingest,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 400)

                # 4. Ingest with retention succeeds
                for invalid_url in (0, False, [], {}, "javascript:alert(1)"):
                    status, body, _ = self.make_request(
                        "/api/research-ingest",
                        method="POST",
                        body=json.dumps(
                            {
                                "content": "Synthetic invalid source.",
                                "allow_retention": True,
                                "origin_url": invalid_url,
                            }
                        ),
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 400, body)
                ok_ingest = json.dumps(
                    {
                        "content": "The archives in Prague were established in 1924.\n\nThey contain letters.",
                        "title": "Prague Records",
                        "allow_retention": True,
                        "tags": ["history", "prague"],
                        "origin_url": "https://example.org/prague",
                    }
                )
                status, body, _ = self.make_request(
                    "/api/research-ingest",
                    method="POST",
                    body=ok_ingest,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                src_res = json.loads(body)
                self.assertTrue(src_res["ok"])
                source_id = src_res["source_id"]

                # 5. List sources
                status, body, _ = self.make_request("/api/research/sources")
                self.assertEqual(status, 200)
                sources_data = json.loads(body)
                self.assertEqual(len(sources_data["sources"]), 1)
                self.assertEqual(sources_data["sources"][0]["tags"], ["history", "prague"])
                self.assertEqual(
                    sources_data["sources"][0]["context"]["origin_url"],
                    "https://example.org/prague",
                )

                # 6. Search
                search_payload = json.dumps({"query": "Prague"})
                status, body, _ = self.make_request(
                    "/api/research-search",
                    method="POST",
                    body=search_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                search_res = json.loads(body)
                self.assertTrue(len(search_res["hits"]) >= 1)
                passage_id = search_res["hits"][0]["passage_id"]

                # 7. Create Dossier
                dossier_payload = json.dumps(
                    {
                        "title": "Prague Investigation",
                        "body": "Evidence confirms the establishment in 1924.",
                        "tags": ["summary"],
                        "evidence_ids": [passage_id],
                    }
                )
                status, body, _ = self.make_request(
                    "/api/research-dossier",
                    method="POST",
                    body=dossier_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                dos_res = json.loads(body)
                self.assertTrue(dos_res["ok"])

                # An authored write invalidates the cache; scoped HTTP search rebuilds it.
                status, body, _ = self.make_request(
                    "/api/research-search",
                    method="POST",
                    body=json.dumps({"query": "confirms", "scope": "dossiers"}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                scoped = json.loads(body)
                self.assertEqual(scoped["schema_version"], "research-search-local/2")
                self.assertEqual(scoped["hits"][0]["kind"], "dossier")
                self.assertEqual(scoped["hits"][0]["record_id"], dos_res["dossier_id"])
                for invalid in (
                    {"scope": "unknown"},
                    {"scope": []},
                    {"limit": "bad"},
                    {"limit": 0},
                ):
                    status, body, _ = self.make_request(
                        "/api/research-search",
                        method="POST",
                        body=json.dumps({"query": "confirms", **invalid}),
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 400, body)

                # 8. List Dossiers & Images
                status, body, _ = self.make_request("/api/research/dossiers")
                self.assertEqual(status, 200)
                dos_data = json.loads(body)
                self.assertEqual(len(dos_data["dossiers"]), 1)
                self.assertEqual(dos_data["dossiers"][0]["evidence_count"], 1)

                status, body, _ = self.make_request("/api/research/images")
                self.assertEqual(status, 200)
                img_data = json.loads(body)
                self.assertTrue(img_data["ok"])
                self.assertEqual(img_data["schema_version"], "research-dossier-images-local/1")

                # 9. Compare source against manuscript
                cmp_payload = json.dumps({"source_id": source_id})
                status, body, _ = self.make_request(
                    "/api/research-compare",
                    method="POST",
                    body=cmp_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                cmp_res = json.loads(body)
                self.assertTrue(cmp_res["ok"])
                self.assertEqual(cmp_res["schema_version"], "research-comparison-local/2")
                self.assertIn("jaccard_similarity", cmp_res["summary"])

                # 10. Create Claim
                claim_payload = json.dumps(
                    {
                        "title": "Establishment in 1924",
                        "statement": "The archives in Prague were established in 1924.",
                        "confidence": "evidenced",
                        "time_period": "1924",
                        "place": "Prague",
                        "actors": ["Archivist"],
                        "tags": ["founding"],
                    }
                )
                status, body, _ = self.make_request(
                    "/api/research-claim-add",
                    method="POST",
                    body=claim_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                cl_res = json.loads(body)
                self.assertTrue(cl_res["ok"])
                claim_id = cl_res["claim_id"]

                # 11. Link Evidence
                link_payload = json.dumps(
                    {
                        "claim_id": claim_id,
                        "passage_id": passage_id,
                        "relation": "supports",
                        "rationale": "Directly corroborates the year.",
                    }
                )
                status, body, _ = self.make_request(
                    "/api/research-evidence-link",
                    method="POST",
                    body=link_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                lk_res = json.loads(body)
                self.assertTrue(lk_res["ok"])

                # 12. List Claims & Evidence Links
                status, body, _ = self.make_request("/api/research/claims")
                self.assertEqual(status, 200)
                claims_data = json.loads(body)
                self.assertEqual(len(claims_data["claims"]), 1)

                status, body, _ = self.make_request(f"/api/research/claims?claim_id={claim_id}")
                self.assertEqual(status, 200)
                links_data = json.loads(body)
                self.assertEqual(len(links_data["evidence_links"]), 1)
                self.assertEqual(links_data["evidence_links"][0]["relation"], "supports")

                # 13. Record Decision
                dec_payload = json.dumps(
                    {
                        "title": "Set archive founding in 1910 for plot tension",
                        "rationale": "Allows characters to explore older secret records.",
                        "claim_id": claim_id,
                        "deviation_from_fact": True,
                        "impact_on_plot": "Adds pre-war tension to chapter 2.",
                    }
                )
                status, body, _ = self.make_request(
                    "/api/research-decision-add",
                    method="POST",
                    body=dec_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                dec_res = json.loads(body)
                self.assertTrue(dec_res["ok"])

                # 14. List Decisions
                status, body, _ = self.make_request("/api/research/decisions")
                self.assertEqual(status, 200)
                dec_data = json.loads(body)
                self.assertEqual(len(dec_data["decisions"]), 1)
                self.assertTrue(dec_data["decisions"][0]["deviation_from_fact"])

                # 14b. Claim-Evidence Matrix endpoint (json, md, csv)
                status, body, _ = self.make_request("/api/research/matrix?format=json")
                self.assertEqual(status, 200)
                matrix_json = json.loads(body)
                self.assertTrue(matrix_json["ok"])
                self.assertEqual(matrix_json["summary"]["total_claims"], 1)

                status, body, headers = self.make_request("/api/research/matrix?format=md")
                self.assertEqual(status, 200)
                self.assertIn("text/markdown", headers.get("content-type", ""))
                self.assertIn("# Research Claim-Evidence Matrix", body.decode("utf-8"))

                status, body, headers = self.make_request("/api/research/matrix?format=csv")
                self.assertEqual(status, 200)
                self.assertIn("text/csv", headers.get("content-type", ""))
                self.assertIn("claim_id,title", body.decode("utf-8"))

                # 15. Status after init & ingests & claims & decisions
                status, body, _ = self.make_request("/api/research/status")
                self.assertEqual(status, 200)
                st_data = json.loads(body)
                self.assertTrue(st_data["initialized"])
                self.assertEqual(st_data["sources_count"], 1)
                self.assertEqual(st_data["dossiers_count"], 1)
                self.assertEqual(st_data["claims_count"], 1)
                self.assertEqual(st_data["decisions_count"], 1)
            finally:
                LixityServerHandler.research_dir = orig_rdir
                LixityServerHandler.source_input = orig_ms

    def test_project_create_opens_installed_example_and_preserves_existing_copy(self):
        for language, folder, filename in (
            ("en", "warehouse-4", "harbour-manuscript.md"),
            ("de", "warehouse-4-de", "schuppen-4-manuskript.md"),
        ):
            with self.subTest(language=language):
                self._check_example_copy(language, folder, filename)

    def _check_example_copy(self, language, folder, filename):
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as directory:
                base = Path(directory).resolve()
                LixityServerHandler.project_create_base = str(base)
                LixityServerHandler.language = language
                payload = json.dumps({"template": "warehouse-4"})
                headers = {"Content-Type": "application/json"}
                status, body, _ = self.make_request("/api/project-create", "POST", payload, headers)
                self.assertEqual(status, 200, body)
                result = json.loads(body)
                manuscript = Path(result["manuscript"])
                self.assertEqual(manuscript, base / folder / filename)
                self.assertTrue((manuscript.parent / "research" / "HEAD.json").is_file())
                self.assertEqual(result["language"], language)
                manuscript.write_text("# Local edit", encoding="utf-8")

                status, body, _ = self.make_request("/api/project-create", "POST", payload, headers)
                self.assertEqual(status, 409, body)
                self.assertEqual(json.loads(body)["code"], "example-folder-exists")
                self.assertEqual(manuscript.read_text(encoding="utf-8"), "# Local edit")
        finally:
            restore_handler_state(original_state)

    def test_project_create_and_open_workflow(self):
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as td:
                # 1. Create minimal project
                proj_dir = Path(td).resolve() / "my-novel"
                create_payload = json.dumps(
                    {
                        "title": "Die Chroniken von Nebelwald",
                        "language": "de",
                        "author_name": "Synthetic Autor",
                        "path": str(proj_dir),
                        "template": "three_act",
                        "init_research": True,
                    }
                )
                status, body, _ = self.make_request(
                    "/api/project-create",
                    method="POST",
                    body=create_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                res = json.loads(body)
                self.assertTrue(res["ok"])
                self.assertTrue(proj_dir.is_dir())
                self.assertTrue((proj_dir / "manuscript.md").is_file())
                self.assertTrue((proj_dir / "lixity.toml").is_file())
                self.assertTrue((proj_dir / "research").is_dir())
                self.assertIn(
                    'author_name = "Synthetic Autor"',
                    (proj_dir / "lixity.toml").read_text(encoding="utf-8"),
                )

                # An invalid author name is rejected before anything is written.
                rejected_dir = Path(td) / "rejected-project"
                invalid_payload = json.dumps(
                    {
                        "title": "Synthetic rejection",
                        "language": "de",
                        "author_name": "Two\nlines",
                        "path": str(rejected_dir),
                    }
                )
                status, body, _ = self.make_request(
                    "/api/project-create",
                    method="POST",
                    body=invalid_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 400)
                self.assertFalse(json.loads(body)["ok"])
                self.assertFalse(rejected_dir.exists())

                ms_text = (proj_dir / "manuscript.md").read_text(encoding="utf-8")
                self.assertIn("Erster Akt: Aufbruch", ms_text)
                self.assertIn("Zweiter Akt: Konfrontation", ms_text)
                self.assertIn("Dritter Akt: Rückkehr", ms_text)

                self.assertEqual(LixityServerHandler.workspace_root, str(proj_dir))
                self.assertEqual(LixityServerHandler.source_input, str(proj_dir / "manuscript.md"))

                # 2. Open project by path
                open_payload = json.dumps({"path": str(proj_dir)})
                status, body, _ = self.make_request(
                    "/api/project-open",
                    method="POST",
                    body=open_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                open_res = json.loads(body)
                self.assertTrue(open_res["ok"])
                self.assertEqual(open_res["workspace_root"], str(proj_dir))

                # 3. Open manuscript file explicitly
                open_file_payload = json.dumps({"path": str(proj_dir / "manuscript.md")})
                status, body, _ = self.make_request(
                    "/api/project-open",
                    method="POST",
                    body=open_file_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                open_file_res = json.loads(body)
                self.assertTrue(open_file_res["ok"])

                # 4. Error on non-existent path
                err_payload = json.dumps({"path": str(proj_dir / "non-existent")})
                status, body, _ = self.make_request(
                    "/api/project-open",
                    method="POST",
                    body=err_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 404)

                # 5. Create project with custom imported manuscript content
                proj_upload_dir = Path(td) / "uploaded-novel"
                imported_text = "    An indented opening.\r\n\r\n## Erstes Kapitel\r\n\r\nDer Wind pfiff durch die alten Gassen der Stadt.  "
                upload_payload = json.dumps(
                    {
                        "title": "Das verlorene Artefakt",
                        "language": "de",
                        "path": str(proj_upload_dir),
                        "content": imported_text,
                        "init_research": False,
                    }
                )
                status, body, _ = self.make_request(
                    "/api/project-create",
                    method="POST",
                    body=upload_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                upload_res = json.loads(body)
                self.assertTrue(upload_res["ok"])
                self.assertTrue((proj_upload_dir / "manuscript.md").is_file())
                self.assertEqual(
                    (proj_upload_dir / "manuscript.md").read_bytes(), imported_text.encode("utf-8")
                )
        finally:
            restore_handler_state(original_state)

    def test_project_meta_uses_singular_units_and_strip_avoids_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            manuscript = Path(td) / "manuscript.md"
            manuscript.write_text(
                "# Buch\n\n## Erstes Kapitel\n\nEin einzelner Satz.\n", encoding="utf-8"
            )
            html, info = build_server_dashboard(str(manuscript), language="de")
        self.assertEqual(info["chapters"], 1)
        # The header carries the project's scale once, with singular units.
        self.assertRegex(html, r'<p class="project-meta" title="[^"]*an Leerraum getrennt\.">1 Kapitel · ')
        self.assertIn(" Analysierte Wörter · manuscript.md</p>", html)
        # The strip no longer repeats manuscript/analysis metadata; it keeps
        # the operational entries.
        strip = html.split('<div class="status-strip">', 1)[1].split("</div>", 1)[0]
        self.assertNotIn("Absatz", strip)
        self.assertNotIn("Kapitel", strip)
        self.assertIn("Exporte", strip)

    def test_dashboard_welcome_hero_and_modals(self):
        # When no manuscript/chapters loaded, welcome hero and modals must be rendered
        html, info = build_server_dashboard(None, language="de", title="Lixity Empty")
        self.assertEqual(info["chapters"], 0)
        self.assertIn('id="welcome-hero"', html)
        self.assertIn('id="modal-project-create"', html)
        self.assertIn('id="modal-project-open"', html)
        self.assertIn('id="hero-btn-new-project"', html)
        self.assertIn('id="hero-btn-open-project"', html)
        self.assertIn('class="welcome-steps"', html)
        self.assertIn("Beginne mit dem Beispiel", html)
        self.assertIn("Bestätige die Sprache des Manuskripts", html)
        self.assertIn("Öffne eine markierte Stelle", html)
        self.assertIn('id="hero-btn-example" data-open-example', html)
        self.assertIn('id="open-proj-path"', html)
        self.assertIn('id="link-switch-to-import"', html)
        self.assertIn('id="tab-btn-import"', html)
        self.assertIn("template-card", html)

        # Research tabs and controls
        self.assertIn('data-rtab="claims"', html)
        self.assertIn('data-rtab="decisions"', html)
        self.assertIn('id="r-claim-create-btn"', html)
        self.assertIn('id="r-decision-create-btn"', html)
        self.assertIn('id="r-link-evidence-btn"', html)

    def test_project_templates_use_the_selected_language_and_reloadable_settings(self):
        from lixity.config import load_project_config

        chapter_titles = {
            "en": "Chapter 1",
            "de": "Kapitel 1",
            "fr": "Chapitre 1",
            "es": "Capítulo 1",
            "it": "Capitolo 1",
            "pt": "Capítulo 1",
            "nl": "Hoofdstuk 1",
        }
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as directory:
                for language, heading in chapter_titles.items():
                    with self.subTest(language=language):
                        project = Path(directory) / language
                        title = 'A "quoted" title \\ with a newline\nSecond line'
                        status, body, _ = self.make_request(
                            "/api/project-create",
                            method="POST",
                            body=json.dumps(
                                {"title": title, "path": str(project), "language": language}
                            ),
                            headers={"Content-Type": "application/json"},
                        )
                        self.assertEqual(status, 200, body)
                        manuscript = project / "manuscript.md"
                        self.assertIn(f"## {heading}\n", manuscript.read_text(encoding="utf-8"))
                        settings = load_project_config(manuscript)
                        self.assertEqual(settings.get("language"), language)
                        self.assertEqual(settings.get("title"), title)

                existing = Path(directory) / "en"
                original_bytes = (existing / "manuscript.md").read_bytes()
                status, _, _ = self.make_request(
                    "/api/project-create",
                    method="POST",
                    body=json.dumps(
                        {"title": "Import", "path": str(existing), "content": "Replacement"}
                    ),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 409)
                self.assertEqual((existing / "manuscript.md").read_bytes(), original_bytes)
        finally:
            restore_handler_state(original_state)

    def test_project_open_attaches_existing_research(self):
        from lixity.research import api as research_api

        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as td:
                proj_dir = Path(td) / "existing-novel"
                proj_dir.mkdir()
                ms_path = proj_dir / "manuscript.md"
                ms_path.write_bytes(b"")
                source_path = Path(td) / "archive-note.txt"
                source_bytes = (
                    b"The reading room opened in 1924.\n\nThe inventory stayed on site.\n"
                )
                source_path.write_bytes(source_bytes)
                research_api.init(proj_dir, title="Historical Research")
                source = research_api.ingest(
                    proj_dir,
                    source_path,
                    title="Archive Note",
                    allow_retention=True,
                )
                passage_id = research_api.get_source(proj_dir, source["source_id"])["passages"][0][
                    "id"
                ]
                dossier = research_api.create_dossier(
                    proj_dir,
                    "Reading Room File",
                    "The opening date is recorded.",
                    evidence_ids=[passage_id],
                )
                claim = research_api.create_claim(
                    proj_dir,
                    title="Opening date",
                    statement="The room opened in 1924.",
                    confidence="evidenced",
                    dossier_id=dossier["dossier_id"],
                )
                research_api.link_evidence(
                    proj_dir,
                    claim_id=claim["claim_id"],
                    passage_id=passage_id,
                )
                decision = research_api.record_decision(
                    proj_dir,
                    title="Move opening date",
                    rationale="Plot timing",
                    claim_id=claim["claim_id"],
                    deviation_from_fact=True,
                )
                research_files = {
                    path.relative_to(proj_dir / "research"): path.read_bytes()
                    for path in (proj_dir / "research").rglob("*")
                    if path.is_file()
                }

                for open_path in (proj_dir, ms_path):
                    with self.subTest(open_path=open_path):
                        status, body, _ = self.make_request(
                            "/api/project-open",
                            method="POST",
                            body=json.dumps({"path": str(open_path)}),
                            headers={"Content-Type": "application/json"},
                        )
                        self.assertEqual(status, 200)
                        opened = json.loads(body)
                        self.assertTrue(opened["ok"])
                        self.assertEqual(
                            Path(opened["workspace_root"]).resolve(), proj_dir.resolve()
                        )
                        self.assertEqual(Path(opened["manuscript"]).resolve(), ms_path.resolve())
                        self.assertEqual(
                            Path(LixityServerHandler.research_dir).resolve(), proj_dir.resolve()
                        )
                        self.assertTrue(LixityServerHandler.dashboard_info["is_empty"])

                        status, body, _ = self.make_request("/api/research/status")
                        self.assertEqual(status, 200)
                        research_status = json.loads(body)
                        self.assertTrue(research_status["initialized"])
                        self.assertEqual(research_status["project_title"], "Historical Research")
                        self.assertEqual(
                            tuple(
                                research_status[key]
                                for key in (
                                    "sources_count",
                                    "dossiers_count",
                                    "claims_count",
                                    "decisions_count",
                                )
                            ),
                            (1, 1, 1, 1),
                        )

                        status, body, _ = self.make_request(
                            f"/api/research/sources?id={quote(source['source_id'], safe='')}"
                        )
                        self.assertEqual(status, 200)
                        source_data = json.loads(body)
                        self.assertEqual(source_data["id"], source["source_id"])
                        self.assertEqual(
                            source_data["passages"][0]["verbatim"],
                            "The reading room opened in 1924.",
                        )

                        status, body, _ = self.make_request(
                            f"/api/research/dossiers?id={quote(dossier['dossier_id'], safe='')}"
                        )
                        self.assertEqual(status, 200)
                        dossier_data = json.loads(body)
                        self.assertEqual(dossier_data["body"], "The opening date is recorded.")
                        self.assertEqual(dossier_data["citations"][0]["passage_id"], passage_id)

                        status, body, _ = self.make_request("/api/research/claims")
                        self.assertEqual(status, 200)
                        claim_data = json.loads(body)["claims"][0]
                        self.assertEqual(claim_data["id"], claim["claim_id"])
                        self.assertEqual(claim_data["statement"], "The room opened in 1924.")
                        self.assertEqual(claim_data["dossier_id"], dossier["dossier_id"])

                        status, body, _ = self.make_request(
                            f"/api/research/claims?claim_id={claim['claim_id']}"
                        )
                        self.assertEqual(status, 200)
                        evidence_link = json.loads(body)["evidence_links"][0]
                        self.assertEqual(evidence_link["passage_id"], passage_id)
                        self.assertEqual(
                            evidence_link["citation"]["verbatim"],
                            "The reading room opened in 1924.",
                        )

                        status, body, _ = self.make_request("/api/research/decisions")
                        self.assertEqual(status, 200)
                        decision_data = json.loads(body)["decisions"][0]
                        self.assertEqual(decision_data["id"], decision["decision_id"])
                        self.assertEqual(decision_data["claim_id"], claim["claim_id"])
                        self.assertTrue(decision_data["deviation_from_fact"])

                        self.assertEqual(ms_path.read_bytes(), b"")
                        self.assertEqual(source_path.read_bytes(), source_bytes)
                        self.assertEqual(
                            {
                                path.relative_to(proj_dir / "research"): path.read_bytes()
                                for path in (proj_dir / "research").rglob("*")
                                if path.is_file()
                            },
                            research_files,
                        )
        finally:
            restore_handler_state(original_state)

    def test_project_open_loads_target_settings_after_project_create(self):
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as td:
                first = Path(td) / "first"
                status, body, _ = self.make_request(
                    "/api/project-create",
                    method="POST",
                    body=json.dumps({"path": str(first), "title": "First title", "language": "de"}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                status, body, _ = self.make_request(
                    "/api/settings",
                    method="POST",
                    body=json.dumps({"title": "Edited first title"}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                self.assertTrue(LixityServerHandler.title_custom)
                status, body, _ = self.make_request(
                    "/api/project-open",
                    method="POST",
                    body=json.dumps({"path": str(first)}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                self.assertEqual(LixityServerHandler.title, "Edited first title")
                second = Path(td) / "second"
                second.mkdir()
                manuscript = second / "manuscript.md"
                manuscript.write_text(
                    "## Chapter One\n\nA synthetic paragraph.\n", encoding="utf-8"
                )
                (second / "lixity.toml").write_text(
                    'title = "Second title"\nlanguage = "fr"\nfdr_q = 0.12\n',
                    encoding="utf-8",
                )
                for path in (second, manuscript):
                    with self.subTest(path=path):
                        status, body, _ = self.make_request(
                            "/api/project-open",
                            method="POST",
                            body=json.dumps({"path": str(path)}),
                            headers={"Content-Type": "application/json"},
                        )
                        self.assertEqual(status, 200, body)
                        self.assertEqual(LixityServerHandler.language, "fr")
                        self.assertEqual(LixityServerHandler.title, "Second title")
                        self.assertEqual(LixityServerHandler.thresholds.fdr_q, 0.12)
                        self.assertEqual(LixityServerHandler.dashboard_info["language_key"], "fr")
                        self.assertIn("Second title", LixityServerHandler.dashboard_html.body.decode())

                LixityServerHandler.project_open_overrides = {
                    "language": "en",
                    "title": "Session title",
                    "fdr_q": 0.03,
                }
                status, body, _ = self.make_request(
                    "/api/project-open",
                    method="POST",
                    body=json.dumps({"path": str(second)}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                self.assertEqual(LixityServerHandler.language, "en")
                self.assertEqual(LixityServerHandler.title, "Second title")
                self.assertEqual(LixityServerHandler.thresholds.fdr_q, 0.03)
                self.assertIn("Second title", LixityServerHandler.dashboard_html.body.decode())
        finally:
            restore_handler_state(original_state)

    def test_project_open_invalid_targets_keep_current_project(self):
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as td:
                project = Path(td) / "current"
                status, body, _ = self.make_request(
                    "/api/project-create",
                    method="POST",
                    body=json.dumps(
                        {"path": str(project), "title": "Current title", "language": "en"}
                    ),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                before = {name: getattr(LixityServerHandler, name) for name in original_state}
                unsupported = Path(td) / "image.pdf"
                unsupported.write_bytes(b"%PDF synthetic")
                invalid = Path(td) / "invalid.md"
                invalid.write_bytes(b"\xff\xfe")
                folder = Path(td) / "invalid-folder"
                folder.mkdir()
                (folder / "manuscript.md").write_bytes(b"\xff\xfe")
                for path in (unsupported, invalid, folder):
                    with self.subTest(path=path):
                        status, body, _ = self.make_request(
                            "/api/project-open",
                            method="POST",
                            body=json.dumps({"path": str(path)}),
                            headers={"Content-Type": "application/json"},
                        )
                        self.assertEqual(status, 400, body)
                        self.assertFalse(json.loads(body)["ok"])
                        self.assertEqual(
                            {name: getattr(LixityServerHandler, name) for name in before},
                            before,
                        )
                unreadable = Path(td).resolve() / "unreadable.md"
                unreadable.write_text("Synthetic manuscript.\n", encoding="utf-8")
                snapshot_read = FileUtils.read_source_snapshot

                def fail_target_read(path, *args, **kwargs):
                    if Path(path).resolve() == unreadable:
                        raise PermissionError("Synthetic unreadable manuscript")
                    return snapshot_read(path, *args, **kwargs)

                with patch(
                    "lixity.server.views.FileUtils.read_source_snapshot",
                    side_effect=fail_target_read,
                ):
                    status, body, _ = self.make_request(
                        "/api/project-open",
                        method="POST",
                        body=json.dumps({"path": str(unreadable)}),
                        headers={"Content-Type": "application/json"},
                    )
                self.assertEqual(status, 400, body)
                self.assertIn("Synthetic unreadable manuscript", json.loads(body)["message"])
                self.assertEqual(
                    {name: getattr(LixityServerHandler, name) for name in before},
                    before,
                )
                status, body, _ = self.make_request("/")
                self.assertEqual(status, 200)
                self.assertIn(b"Current title", body)
        finally:
            restore_handler_state(original_state)

    def test_startup_title_is_scoped_to_its_project_and_nda_uses_new_identity(self):
        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as td:
                first = Path(td) / "first"
                second = Path(td) / "second"
                for project, title in ((first, "First title"), (second, "Second title")):
                    project.mkdir()
                    (project / "manuscript.md").write_text(
                        "## Chapter\n\nSynthetic text.\n", encoding="utf-8"
                    )
                    (project / "lixity.toml").write_text(f'title = "{title}"\n', encoding="utf-8")
                with (
                    patch(
                        "lixity.server.runtime._LoopbackHTTPServer",
                        side_effect=RuntimeError("stop before bind"),
                    ),
                    self.assertRaisesRegex(RuntimeError, "stop before bind"),
                ):
                    # An explicit free port: run_server now probes the port before
                    # setup, so relying on the default 8765 being unused makes the
                    # test depend on whatever else is listening on this machine.
                    run_server(target_path=str(first), title="Direct override", port=_free_port())
                self.assertEqual(
                    LixityServerHandler.project_open_overrides, {"title": "Direct override"}
                )
                status, body, _ = self.make_request(
                    "/api/project-open",
                    method="POST",
                    body=json.dumps({"path": str(first)}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                self.assertEqual(LixityServerHandler.title, "Direct override")
                status, body, _ = self.make_request(
                    "/api/project-open",
                    method="POST",
                    body=json.dumps({"path": str(second)}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200, body)
                self.assertEqual(LixityServerHandler.title, "Second title")
                self.assertFalse(LixityServerHandler.title_custom)
                self.assertIn('id="nda-project-name"', LixityServerHandler.dashboard_html.body.decode())
                self.assertIn('value="Second title"', LixityServerHandler.dashboard_html.body.decode())
                self.assertNotIn('value="Direct override"', LixityServerHandler.dashboard_html.body.decode())
        finally:
            restore_handler_state(original_state)

    def test_project_open_research_only_folder_without_manuscript(self):
        from lixity.research import api as research_api

        original_state = snapshot_handler_state()
        try:
            with tempfile.TemporaryDirectory() as td:
                project = Path(td).resolve() / "research-only"
                project.mkdir()
                config = project / "lixity.toml"
                config.write_text('language = "en"\n', encoding="utf-8")
                source_path = Path(td) / "public-note.txt"
                source_bytes = b"The reading room opened in 1924.\n"
                source_path.write_bytes(source_bytes)
                research_api.init(project, title="Reading Room Archive")
                source = research_api.ingest(
                    project,
                    source_path,
                    title="Opening Note",
                    allow_retention=True,
                )
                passage_id = research_api.get_source(project, source["source_id"])["passages"][0][
                    "id"
                ]
                dossier = research_api.create_dossier(
                    project,
                    "Opening File",
                    "The opening year is recorded.",
                    evidence_ids=[passage_id],
                )
                before_files = {
                    path.relative_to(project): path.read_bytes()
                    for path in project.rglob("*")
                    if path.is_file()
                }

                for selector in (project, config):
                    status, body, _ = self.make_request(
                        "/api/project-open",
                        method="POST",
                        body=json.dumps({"path": str(selector)}),
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 200, body)
                    opened = json.loads(body)
                    self.assertTrue(opened["ok"])
                    self.assertEqual(opened["workspace_root"], str(project))
                    self.assertIsNone(opened["manuscript"])
                self.assertIsNone(LixityServerHandler.source_input)
                self.assertEqual(LixityServerHandler.research_dir, str(project))
                self.assertTrue(LixityServerHandler.dashboard_info["is_empty"])

                status, body, _ = self.make_request("/api/research/status")
                self.assertEqual(status, 200)
                archive = json.loads(body)
                self.assertTrue(archive["initialized"])
                self.assertEqual(archive["project_title"], "Reading Room Archive")
                self.assertEqual(archive["sources_count"], 1)
                self.assertEqual(archive["dossiers_count"], 1)

                status, body, _ = self.make_request(
                    f"/api/research/sources?id={source['source_id']}"
                )
                self.assertEqual(status, 200)
                self.assertEqual(
                    json.loads(body)["passages"][0]["verbatim"], "The reading room opened in 1924."
                )
                status, body, _ = self.make_request(
                    f"/api/research/dossiers?id={dossier['dossier_id']}"
                )
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body)["citations"][0]["passage_id"], passage_id)

                self.assertEqual(source_path.read_bytes(), source_bytes)
                self.assertFalse((project / "manuscript.md").exists())
                self.assertEqual(
                    {
                        path.relative_to(project): path.read_bytes()
                        for path in project.rglob("*")
                        if path.is_file()
                    },
                    before_files,
                )
        finally:
            restore_handler_state(original_state)

    def test_project_open_research_fallback_preserves_discovery_errors(self):
        from lixity.research import api as research_api

        with tempfile.TemporaryDirectory() as td:
            ambiguous_folder = Path(td) / "ambiguous"
            ambiguous_folder.mkdir()
            research_api.init(ambiguous_folder, title="Archive")
            (ambiguous_folder / "one.md").write_text("# One\n", encoding="utf-8")
            (ambiguous_folder / "two.md").write_text("# Two\n", encoding="utf-8")

            ordinary_folder = Path(td) / "ordinary"
            ordinary_folder.mkdir()
            incomplete_folder = Path(td) / "incomplete"
            (incomplete_folder / "research").mkdir(parents=True)
            for path, message in (
                (ordinary_folder, "No manuscript found"),
                (ambiguous_folder, "Multiple manuscripts"),
                (incomplete_folder, "Research store is missing or incomplete"),
            ):
                with self.subTest(path=path):
                    status, body, _ = self.make_request(
                        "/api/project-open",
                        method="POST",
                        body=json.dumps({"path": str(path)}),
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 400)
                    self.assertIn(message, json.loads(body)["message"])

    def test_server_status_detects_stale_manuscript_path(self):
        stale_path = str(Path(tempfile.gettempdir()) / "nonexistent_manuscript_stale_reference.md")
        html, info = build_server_dashboard(stale_path, language="en")
        self.assertTrue(info["is_missing"])
        self.assertIn("file missing", html)

        original_source = LixityServerHandler.source_input
        try:
            LixityServerHandler.source_input = stale_path
            LixityServerHandler.refresh()
            status, body, _ = self.make_request("/")
            self.assertEqual(status, 200)
            self.assertIn(b"file missing", body)
            self.assertTrue(LixityServerHandler.dashboard_info.get("is_missing"))
        finally:
            LixityServerHandler.source_input = original_source
            LixityServerHandler.refresh()

    @pytest.mark.native_pdf
    @unittest.skipUnless(shutil.which("pdftotext"), "requires Poppler pdftotext")
    def test_research_ingest_content_base64_pdf(self):
        import base64

        from lixity.research import api as research_api
        from tests.media_fixtures import make_synthetic_pdf

        with tempfile.TemporaryDirectory() as td:
            orig_rdir = LixityServerHandler.research_dir
            try:
                LixityServerHandler.research_dir = td
                init_payload = json.dumps({"title": "Base64 PDF Archive", "language": "de"})
                status, _, _ = self.make_request(
                    "/api/research-init",
                    method="POST",
                    body=init_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)

                pdf_bytes = make_synthetic_pdf("Native Base64 PDF Ingest Test Passage.")
                b64_str = base64.b64encode(pdf_bytes).decode("ascii")

                ingest_payload = json.dumps(
                    {
                        "content_base64": b64_str,
                        "filename": "document.pdf",
                        "title": "Document Title",
                        "allow_retention": True,
                        "tags": ["primary", "pdf"],
                        "origin_url": "https://example.org/synthetic.pdf",
                    }
                )
                status, body, _ = self.make_request(
                    "/api/research-ingest",
                    method="POST",
                    body=ingest_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status, 200)
                res = json.loads(body)
                self.assertTrue(res["ok"])
                self.assertIn("source_id", res)
                self.assertGreaterEqual(res.get("passages", 0), 1)
                detail = research_api.get_source(td, res["source_id"])
                self.assertEqual(
                    detail["context"]["origin_url"], "https://example.org/synthetic.pdf"
                )
            finally:
                LixityServerHandler.research_dir = orig_rdir

    def test_server_debug_mode_logging(self):
        orig_debug = LixityServerHandler.debug
        try:
            log.configure(level="DEBUG", force=True)
            LixityServerHandler.debug = True
            LixityServerHandler.refresh()
            with patch("sys.stderr", new_callable=io.StringIO) as fake_stderr:
                status, body, _ = self.make_request("/")
                self.assertEqual(status, 200)
                html_text = body.decode("utf-8")
                self.assertIn('<meta name="lixity-debug" content="true"/>', html_text)
                self.assertIn("lixity.server", fake_stderr.getvalue())

                # Test 400 bad request logging
                fake_stderr.seek(0)
                fake_stderr.truncate()
                status_bad, _, _ = self.make_request(
                    "/api/marker-add",
                    method="POST",
                    body=json.dumps({"kind": "note"}),  # missing chapter & paragraph
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status_bad, 400)
                self.assertIn("HTTP 400", fake_stderr.getvalue())
        finally:
            log.configure(level="INFO", force=True)
            LixityServerHandler.debug = orig_debug
            LixityServerHandler.refresh()

    def test_server_debug_mode_quiet_when_disabled(self):
        orig_debug = LixityServerHandler.debug
        try:
            LixityServerHandler.debug = False
            LixityServerHandler.refresh()
            with patch("sys.stderr", new_callable=io.StringIO) as fake_stderr:
                status, body, _ = self.make_request("/")
                self.assertEqual(status, 200)
                html_text = body.decode("utf-8")
                self.assertNotIn('<meta name="lixity-debug"', html_text)
                self.assertEqual(fake_stderr.getvalue(), "")
        finally:
            LixityServerHandler.debug = orig_debug
            LixityServerHandler.refresh()

    def test_zotero_routes_bind_current_project_and_require_retention(self):
        from lixity.research import api
        from lixity.research.repository import Repository

        with tempfile.TemporaryDirectory() as directory:
            api.init(directory, title="Synthetic Zotero UI")
            project_id = Repository(directory).snapshot().project.id
            with patch.object(
                LixityServerHandler, "get_research_root", return_value=Path(directory)
            ):
                with patch("lixity.research.zotero.browse", return_value={"items": []}) as browse:
                    status, body, _ = self.make_request(
                        "/api/research-zotero",
                        "POST",
                        json.dumps({"project_id": project_id, "library": "users/0"}),
                        {"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 200)
                    self.assertTrue(json.loads(body)["ok"])
                    self.assertEqual(browse.call_args.args[0], Path(directory))
                with patch("lixity.research.zotero.ingest") as ingest:
                    for payload in (
                        {"project_id": "wrong", "library": "users/0", "allow_retention": True},
                        {"project_id": project_id, "library": "users/0", "allow_retention": False},
                    ):
                        status, _, _ = self.make_request(
                            "/api/research-zotero-ingest",
                            "POST",
                            json.dumps(payload),
                            {"Content-Type": "application/json"},
                        )
                        self.assertEqual(status, 400)
                    ingest.assert_not_called()
                with patch(
                    "lixity.research.zotero.ingest_item",
                    return_value={"schema_version": "research-zotero-batch-ingest-local/1"},
                ) as ingest_item:
                    status, body, _ = self.make_request(
                        "/api/research-zotero-ingest",
                        "POST",
                        json.dumps(
                            {
                                "project_id": project_id,
                                "library": "users/0",
                                "item_key": "ABCDEFGH",
                                "allow_retention": True,
                                "expected_server_id": "srv-1",
                            }
                        ),
                        {"Content-Type": "application/json"},
                    )
                    self.assertEqual(status, 200)
                    ingest_item.assert_called_once()
                    self.assertEqual(ingest_item.call_args.kwargs["item_key"], "ABCDEFGH")

    def test_security_hardening_html_artifact_csp_sec_fetch_site_and_ingest_containment(self):
        from lixity.research import api as research_api
        from lixity.server.runtime import _LoopbackHTTPServer
        from tests.support import make_handler

        self.assertTrue(_LoopbackHTTPServer.daemon_threads)

        with tempfile.TemporaryDirectory() as artifact_dir:
            root = Path(artifact_dir).resolve()
            manuscript = root / "draft.md"
            manuscript.write_text("# Draft\n\nSynthetic text.\n", encoding="utf-8")
            exports_root = root / "exports"
            exports_root.mkdir()
            (exports_root / "sample-report.html").write_text(
                "<html><script>alert(1)</script></html>", encoding="utf-8"
            )
            with LoopbackServer(make_handler(root, source_input=manuscript)) as artifact_server:
                res = artifact_server.request("/artifact/sample-report.html")
                self.assertEqual(res.status, 200)
                self.assertEqual(
                    res.headers.get("content-security-policy"), "sandbox; default-src 'none'"
                )
                cross = artifact_server.request(
                    "/artifact/sample-report.html", headers={"Sec-Fetch-Site": "cross-site"}
                )
                self.assertEqual(cross.status, 403)
                # Verify accept-time socket timeout is configured on _LoopbackHTTPServer
                with socket.create_connection(("127.0.0.1", artifact_server.port), timeout=5) as probe:
                    probe.sendall(b"GET /api HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
                    self.assertIn(b"200", probe.recv(128))

        for method, path in (("GET", "/api"), ("GET", "/api/runtime"), ("POST", "/api/analyze")):
            status, _, _ = self.make_request(
                path,
                method=method,
                body="{}" if method == "POST" else None,
                headers={
                    "Sec-Fetch-Site": "cross-site",
                    **({"Content-Type": "application/json"} if method == "POST" else {}),
                },
            )
            self.assertEqual(status, 403)

        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as outside:
            outside_file = Path(outside) / "secret.txt"
            outside_file.write_text("Outside secret text.", encoding="utf-8")
            inside_file = Path(td) / "inside.txt"
            inside_file.write_text("Inside synthetic text.", encoding="utf-8")
            linked_file = Path(td) / "linked.txt"
            linked_file.symlink_to(outside_file)
            orig_rdir = LixityServerHandler.research_dir
            try:
                LixityServerHandler.research_dir = td
                research_api.init(td, title="Containment Test", language="en")

                # Invalid base64 padding/chars must be rejected with validate=True
                status_b64, _, _ = self.make_request(
                    "/api/research-ingest",
                    method="POST",
                    body=json.dumps({
                        "content_base64": "not!valid!base64",
                        "filename": "bad.pdf",
                        "allow_retention": True,
                    }),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status_b64, 400)

                # Outside-project file path and symlink must be rejected
                for bad_path in (str(outside_file), str(linked_file), "../outside.txt"):
                    status_bad, _, _ = self.make_request(
                        "/api/research-ingest",
                        method="POST",
                        body=json.dumps({"file": bad_path, "allow_retention": True}),
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(status_bad, 400)

                # Contained regular file inside project succeeds
                status_ok, body_ok, _ = self.make_request(
                    "/api/research-ingest",
                    method="POST",
                    body=json.dumps({"file": "inside.txt", "allow_retention": True}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(status_ok, 200, body_ok)
            finally:
                LixityServerHandler.research_dir = orig_rdir
