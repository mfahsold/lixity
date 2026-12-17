"""Native manuscript PDF downloads bind to the selected workspace without writes."""

import hashlib
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from lixity.project_structure import inspect_project
from lixity.server.pdf_context import manuscript_pdf_token
from tests.support import LoopbackServer, make_handler, send
from tests.test_pdf_export import HAVE_FONTS

pytestmark = pytest.mark.skipif(not HAVE_FONTS, reason="requires the DejaVu font family")


@pytest.fixture
def pdf_server(tmp_path):
    manuscript = tmp_path / "synthetic.md"
    manuscript.write_text(
        "# Manuscript heading\n\n## Über den Fluss\n\n"
        + "ÄÖÜ äöü ß und Grüße begleiten die Erzählung. " * 100 + "\n",
        encoding="utf-8",
    )
    (tmp_path / "lixity.toml").write_text(
        'title = "Configured synthetic title"\nlanguage = "de"\nauthor_name = "Synthetic Author"\n',
        encoding="utf-8",
    )

    handler = make_handler(
        tmp_path, source_input=manuscript, language="de", title="Configured synthetic title",
    )
    handler.refresh()
    server = LoopbackServer(handler).start()
    token = manuscript_pdf_token(
        handler.source_input, project_root=handler.workspace_root, language=handler.language,
        title=handler.title, thresholds=handler.thresholds,
    )
    try:
        yield server.port, tmp_path, handler, token
    finally:
        server.close()


def request(port, payload, *, origin=None, action="manuscript-pdf"):
    headers = {"Origin": origin} if origin else None
    response = send(port, "/api/" + action, payload=payload, headers=headers)
    return response.status, response.headers, response.body


def file_bytes(project):
    return {str(path.relative_to(project)): path.read_bytes()
            for path in project.rglob("*") if path.is_file()}


@pytest.mark.parametrize("layout,page_size", [
    ("editor", b"595.276 841.890"),
    ("book", b"419.528 595.276"), ("sheet", b"595.276 841.890"),
    ("report", b"595.276 841.890"), ("document", b"595.276 841.890"),
])
def test_each_layout_downloads_a_pdf_without_creating_or_changing_files(pdf_server, layout, page_size):
    port, project, _handler, token = pdf_server
    before = file_bytes(project)
    status, headers, body = request(port, {"layout": layout, "project_token": token})
    assert status == 200, body.decode("utf-8", errors="replace")
    assert body.startswith(b"%PDF-1.4") and body.rstrip().endswith(b"%%EOF")
    assert b"/MediaBox [0 0 " + page_size + b"]" in body
    assert headers["content-type"] == "application/pdf"
    assert headers["content-disposition"] == f'attachment; filename="synthetic-{layout}.pdf"'
    assert headers["content-length"] == str(len(body))
    assert headers["cache-control"] == "no-store"
    assert file_bytes(project) == before
    assert not (project / "exports").exists()


def test_opening_sample_is_explicit_and_never_falls_back_to_the_full_manuscript(pdf_server):
    port, project, _, token = pdf_server
    before = file_bytes(project)
    digest = hashlib.sha256((project / "synthetic.md").read_bytes()).hexdigest()
    payload = {"layout": "sheet", "project_token": token, "sample_pages": 1, "source_sha256": digest}
    status, headers, body = request(port, payload)
    assert status == 200 and body.count(b"/Type /Page ") == 1
    assert headers["content-disposition"] == 'attachment; filename="manuscript-sample-1.pdf"'
    _, _, full = request(port, {"layout": "sheet", "project_token": token})
    total = full.count(b"/Type /Page ")
    assert total > 1
    for value in (None, True, 0, -1, 1.5, "1", total, total + 1):
        status, _, error = request(port, {**payload, "sample_pages": value})
        assert status == 400 and not error.startswith(b"%PDF")
    assert b"sample_too_long" in error
    assert request(port, {**payload, "layout": "book"})[0] == 400
    assert request(port, {**payload, "project_token": "0" * 64})[0] == 409
    assert request(port, {**payload, "source_sha256": "0" * 64})[0] == 409
    assert request(port, {**payload, "source_sha256": None})[0] == 400
    assert file_bytes(project) == before


@pytest.mark.parametrize("changes", [
    {"layout": "other"}, {"layout": []}, {"project_token": None}, {"path": "/other.md"},
    {"text": "Client text must not be rendered"}, {"author": "Client author"},
])
def test_invalid_or_client_supplied_manuscript_inputs_are_rejected(pdf_server, changes):
    port, project, _handler, token = pdf_server
    before = file_bytes(project)
    status, headers, body = request(port, {"layout": "book", "project_token": token, **changes})
    assert status == 400
    assert headers["content-type"] == "application/json; charset=utf-8"
    assert json.loads(body)["ok"] is False
    assert file_bytes(project) == before


def test_old_project_token_and_cross_origin_downloads_are_rejected(pdf_server):
    port, project, handler, token = pdf_server
    before = file_bytes(project)
    handler.title = "Another selected title"
    status, _headers, body = request(port, {"layout": "book", "project_token": token})
    assert status == 409 and json.loads(body)["ok"] is False
    status, _headers, body = request(
        port, {"layout": "book", "project_token": token}, origin="https://untrusted.example",
    )
    assert status == 403 and json.loads(body)["ok"] is False
    assert file_bytes(project) == before


def test_download_resolves_shared_project_configuration_once(pdf_server, monkeypatch):
    from lixity.server import middleware

    port, project, _handler, token = pdf_server
    calls: list[str | None] = []
    original = middleware.read_explicit_project_config

    def counting(start=None):
        calls.append(str(start) if start is not None else None)
        return original(start)

    monkeypatch.setattr(middleware, "read_explicit_project_config", counting)
    status, _headers, body = request(port, {"layout": "book", "project_token": token})
    assert status == 200, body.decode("utf-8", errors="replace")
    assert calls == [str(project)]


@pytest.mark.parametrize("source_state", ["unselected", "missing", "empty", "headings"])
def test_no_readable_nonempty_selected_manuscript_is_not_exported(pdf_server, source_state):
    port, project, handler, token = pdf_server
    if source_state == "unselected":
        handler.source_input = None
    elif source_state == "missing":
        Path(handler.source_input).unlink()
    elif source_state == "empty":
        Path(handler.source_input).write_text("\n", encoding="utf-8")
    else:
        Path(handler.source_input).write_text("# A title\n\n## A chapter\n", encoding="utf-8")
    before = file_bytes(project)
    status, headers, body = request(port, {"layout": "book", "project_token": token})
    assert status == 400 and json.loads(body)["ok"] is False
    assert headers["content-type"] == "application/json; charset=utf-8"
    assert file_bytes(project) == before
    if source_state == "headings":
        assert "prose" in json.loads(body)["message"]


@pytest.mark.native_pdf
@pytest.mark.skipif(not shutil.which("pdftotext"), reason="requires Poppler pdftotext")
def test_changed_publication_author_reject_old_token_and_fresh_download_uses_new_metadata(
    pdf_server, tmp_path,
):
    port, project, handler, old_token = pdf_server
    config = project / "lixity.toml"
    original = config.read_text(encoding="utf-8")
    for changed, expected in (
        (original.replace('author_name = "Synthetic Author"',
                          'author_name = "Updated Grüße"'), "Updated Grüße"),
        (original + '\n[publication]\nenabled = true\npublisher_name = "Updated Synthetic Publisher"\n',
         "Updated Synthetic Publisher"),
    ):
        config.write_text(changed, encoding="utf-8")
        before = file_bytes(project)
        status, _headers, body = request(port, {"layout": "book", "project_token": old_token})
        assert status == 409 and json.loads(body)["ok"] is False
        fresh = manuscript_pdf_token(
            handler.source_input, project_root=handler.workspace_root, language=handler.language,
            title=handler.title, thresholds=handler.thresholds,
        )
        assert fresh != old_token
        status, headers, body = request(port, {"layout": "book", "project_token": fresh})
        assert status == 200 and headers["content-type"] == "application/pdf"
        assert file_bytes(project) == before
        path = tmp_path / "download-check.pdf"
        path.write_bytes(body)
        executable = shutil.which("pdftotext")
        assert executable
        result = subprocess.run(  # noqa: S603 - resolved Poppler, synthetic PDF
            [executable, str(path), "-"], check=True, capture_output=True, text=True,
        )
        assert not result.stderr
        assert expected in result.stdout
        path.unlink()


@pytest.mark.parametrize("malformed", ["source", "config"])
def test_changed_unreadable_source_or_malformed_config_returns_json(pdf_server, malformed):
    port, project, handler, token = pdf_server
    if malformed == "source":
        Path(handler.source_input).write_bytes(b"\xff\xfe\x00\x80")
    else:
        (project / "lixity.toml").write_text('title = "unclosed\n', encoding="utf-8")
    before = file_bytes(project)
    status, headers, body = request(port, {"layout": "book", "project_token": token})
    assert status == (409 if malformed == "config" else 400)
    assert json.loads(body)["ok"] is False
    assert headers["content-type"] == "application/json; charset=utf-8"
    assert file_bytes(project) == before


def test_font_failure_returns_json_without_creating_artifacts(pdf_server, monkeypatch):
    port, project, _handler, token = pdf_server
    before = file_bytes(project)
    missing_font = project / "absent.ttf"
    monkeypatch.setenv("LIXITY_PDF_FONT_TEXT", str(missing_font))
    status, headers, body = request(port, {"layout": "book", "project_token": token})
    assert status == 400
    assert headers["content-type"] == "application/json; charset=utf-8"
    assert "Configured font for text does not exist" in json.loads(body)["message"]
    assert str(missing_font) in json.loads(body)["message"]
    assert file_bytes(project) == before


@pytest.mark.parametrize("change", ["settings", "project-open"])
def test_project_change_during_composition_cancels_the_download(pdf_server, monkeypatch, change):
    from lixity import pdf_export

    port, project, _handler, token = pdf_server
    before = file_bytes(project)
    started, continue_composition = threading.Event(), threading.Event()
    compose = pdf_export.compose_pdf

    def delayed(*args, **kwargs):
        started.set()
        assert continue_composition.wait(timeout=10)
        return compose(*args, **kwargs)

    monkeypatch.setattr(pdf_export, "compose_pdf", delayed)
    results = []
    pending = threading.Thread(target=lambda: results.append(request(
        port, {"layout": "book", "project_token": token},
    )))
    pending.start()
    after_change = before
    try:
        assert started.wait(timeout=5)
        # Real state-changing routes must complete while composition is paused.
        if change == "settings":
            payload = {"title": "Another selected title"}
        else:
            other = project.parent / f"{project.name}-other"
            other.mkdir()
            (other / "manuscript.md").write_text("# Other project\n\nA separate synthetic manuscript.\n")
            payload = {"path": str(other)}
        status, _headers, body = request(port, payload, action=change)
        assert status == 200, body
        after_change = file_bytes(project)
        assert after_change["synthetic.md"] == before["synthetic.md"]
    finally:
        continue_composition.set()
        pending.join(timeout=10)
    assert not pending.is_alive()
    status, headers, body = results[0]
    assert status == 409 and json.loads(body)["ok"] is False
    assert headers["content-type"] == "application/json; charset=utf-8"
    # Settings now deliberately persists the title. PDF cancellation must not
    # write anything beyond that authorized state transition.
    assert file_bytes(project) == after_change


def test_rendered_selection_token_is_accepted_with_implicit_title(pdf_server):
    port, _project, handler, _token = pdf_server
    handler.title = None
    handler.refresh()
    token = re.search(
        r'<form\b[^>]*id="manuscript-pdf-form"[^>]*data-project-token="([0-9a-f]{64})"',
        handler.dashboard_html.body.decode(),
    ).group(1)
    status, _headers, body = request(port, {"layout": "book", "project_token": token})
    assert status == 200 and body.startswith(b"%PDF-1.4")


@pytest.mark.native_pdf
@pytest.mark.skipif(not shutil.which("pdftotext"), reason="requires Poppler pdftotext")
def test_download_uses_selected_manuscript_and_project_author(pdf_server, tmp_path):
    port, _project, _handler, token = pdf_server
    status, _headers, body = request(port, {"layout": "book", "project_token": token})
    assert status == 200
    path = tmp_path / "download.pdf"
    path.write_bytes(body)
    result = subprocess.run(  # noqa: S603 - resolved Poppler, synthetic local PDF
        [shutil.which("pdftotext"), "-layout", str(path), "-"],
        check=True, capture_output=True, text=True,
    )
    assert not result.stderr
    assert "Configured synthetic title" in result.stdout
    assert "Synthetic Author" in result.stdout
    assert result.stdout.count("Grüße") == 100


def test_private_submission_history_binds_recipient_and_exact_documents(pdf_server):
    port, root, handler, token = pdf_server
    source = Path(handler.source_input)
    revision = hashlib.sha256(source.read_bytes()).hexdigest()

    def post(action, **fields):
        return request(port, {"project_token": token, "action": action, **fields}, action="submission")

    plan = {"recipient": "First", "pages": 1, "instructions": "PDF only", "synopsis_required": True}
    inputs = {"source_sha256": revision, "requirements": plan, "synopsis": None}
    assert json.loads(post("history")[2])["entries"] == []
    assert post("prepare", **inputs)[0] == 400
    inputs["synopsis"] = "One quiet day."
    assert post("prepare", **inputs, path="other.md")[0] == 400
    assert post("prepare", **{**inputs, "source_sha256": "0" * 64})[0] == 409
    assert not (root / ".lixity" / "submissions").exists()
    status, _, receipt = post("prepare", **inputs)
    assert status == 200, receipt
    key = json.loads(receipt)["id"]
    roles = {role["role"]: role for role in inspect_project(root)["roles"]}
    assert roles["submissions"]["state"] == "available"
    assert json.loads(post("prepare", **inputs)[2])["id"] == key
    assert len(json.loads(post("history")[2])["entries"]) == 1
    original = post("download", id=key, part="sample")[2]
    assert original.count(b"/Type /Page ") == 1
    assert post("download", id=key, part="synopsis")[2].startswith(b"%PDF-")
    assert post("download", id=key, part="receipt")[0] == 400
    assert post("download", id="../" + key, part="sample")[0] == 400
    source.write_bytes(b"# Changed opening\n\nNew scene.\n\n" + source.read_bytes())
    assert post("prepare", **inputs)[0] == 409
    inputs.update(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), synopsis=None,
                  requirements={**plan, "recipient": "Second", "pages": 2, "synopsis_required": False})
    second = json.loads(post("prepare", **inputs)[2])["id"]
    assert second != key
    # A previously saved receipt has neither length guidelines nor a bio.
    legacy_path = next((root / ".lixity" / "submissions").glob(f"*/{second}/receipt.json"))
    legacy = json.loads(legacy_path.read_bytes())
    legacy.pop("bio_sha256")
    legacy["requirements"].pop("requested_pages")
    legacy["requirements"].pop("exact_pages")
    legacy_path.write_text(json.dumps(legacy), encoding="utf-8")
    assert post("download", id=second, part="synopsis")[0] == 400
    assert post("download", id=second, part="sample")[2].count(b"/Type /Page ") == 2
    assert post("download", id=key, part="sample")[2] == original
    entries = json.loads(post("history")[2])["entries"]
    assert {row["requirements"]["recipient"] for row in entries} == {"First", "Second"}
    assert all("sent" not in row for row in entries)
    retained = next((root / ".lixity" / "submissions").glob(f"*/{key}/sample.pdf"))
    retained.write_bytes(b"%PDF-tampered")
    assert post("download", id=key, part="sample")[0] == 400
    (retained.parent / "receipt.json").write_text("{}", encoding="utf-8")
    entries = json.loads(post("history")[2])["entries"]
    assert {"id": key, "unavailable": True} in entries
    assert post("download", id=second, part="sample")[0] == 200


def test_submission_storage_refuses_directory_links(pdf_server, tmp_path):
    port, root, _, token = pdf_server
    (root / ".lixity").mkdir(exist_ok=True)
    (root / ".lixity" / "submissions").symlink_to(tmp_path, target_is_directory=True)
    payload = {"project_token": token, "action": "history"}
    assert request(port, payload, action="submission")[0] == 400


def test_submission_guidelines_and_optional_biography(pdf_server):
    port, root, handler, token = pdf_server
    revision = hashlib.sha256(Path(handler.source_input).read_bytes()).hexdigest()
    plan = {"recipient": "First", "pages": 1, "instructions": "", "synopsis_required": False}

    def prepare(bio=None, **changes):
        payload = {"project_token": token, "action": "prepare", "source_sha256": revision,
                   "requirements": {**plan, **changes}, "synopsis": None, "bio": bio}
        return request(port, payload, action="submission")

    assert prepare(exact_pages=True)[0] == 400
    assert prepare(exact_pages=True, requested_pages=2)[0] == 400
    assert prepare(requested_pages=0)[0] == 400
    for invalid in (" ", "x" * 5001, 123):
        assert prepare(invalid)[0] == 400
    assert not (root / ".lixity" / "submissions").exists()
    exact = json.loads(prepare(exact_pages=True, requested_pages=1)[2])["id"]
    preferred = json.loads(prepare(requested_pages=2)[2])["id"]
    bio = "Taylor writes about islands."
    included = json.loads(prepare(bio, requested_pages=2)[2])["id"]
    assert len({exact, preferred, included}) == 3
    assert json.loads(prepare(bio, requested_pages=2)[2])["id"] == included
    url = f"/api/submission-preview?project_token={token}&part=bio&id="
    assert send(port, url + preferred).status == 400
    assert send(port, url + included).body.startswith(b"%PDF-")
    retained = next((root / ".lixity" / "submissions").glob(f"*/{included}/bio.pdf"))
    retained.write_bytes(b"%PDF-damaged")
    assert send(port, url + included).status == 400
    assert prepare(bio, requested_pages=2)[0] == 400


def test_preview_is_bound_to_retained_pdf_and_current_project(pdf_server):
    port, root, handler, token = pdf_server
    source = Path(handler.source_input)
    plan = {"recipient": "First", "pages": 1, "instructions": "Private", "synopsis_required": True}
    payload = {"project_token": token, "action": "prepare", "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
               "requirements": plan, "synopsis": "First synopsis."}
    key = json.loads(request(port, payload, action="submission")[2])["id"]
    source.write_text("Later revision", encoding="utf-8")
    before = file_bytes(root)
    base = f"/api/submission-preview?id={key}&project_token={token}&part="
    for part in ("sample", "synopsis"):
        download = {"action": "download", "project_token": token, "id": key, "part": part}
        status, headers, body = request(port, download, action="submission")
        assert status == 200 and headers["content-disposition"].startswith("attachment")
        assert headers["x-frame-options"] == "DENY"
        preview = send(port, base + part)
        assert preview.status == 200 and preview.body == body
        assert preview.headers["content-disposition"].startswith("inline")
        assert preview.headers["content-type"] == "application/pdf"
        assert preview.headers["cache-control"] == "no-store"
        assert preview.headers["x-frame-options"] == "SAMEORIGIN"
        assert preview.headers["content-security-policy"] == "frame-ancestors 'self'"
    assert send(port, base + "receipt").status == 400
    assert send(port, base + "sample&part=synopsis").status == 400
    assert send(port, base.replace(token, "0" * 64) + "sample").status == 409
    assert send(port, base + "sample", headers={"Sec-Fetch-Site": "cross-site"}).status == 403
    assert file_bytes(root) == before
    next((root / ".lixity" / "submissions").glob(f"*/{key}/sample.pdf")).write_bytes(b"%PDF-damaged")
    assert send(port, base + "sample").status == 400


def test_manual_submission_activity_preserves_documents(pdf_server):
    port, root, handler, token = pdf_server
    revision = hashlib.sha256(Path(handler.source_input).read_bytes()).hexdigest()

    def post(action, **fields):
        return request(port, {"project_token": token, "action": action, **fields}, action="submission")

    plan = {"recipient": "First", "pages": 1, "instructions": "", "synopsis_required": False,
            "source": "https://example.invalid", "checked_on": "2025-01-01"}
    inputs = {"source_sha256": revision, "requirements": plan, "synopsis": None}
    key = json.loads(post("prepare", **inputs)[2])["id"]
    assert json.loads(post("history")[2])["entries"][0]["requirements"] == plan
    folder = next((root / ".lixity" / "submissions").glob(f"*/{key}"))
    originals = {item: item.read_bytes() for item in folder.iterdir()}
    assert post("download", id=key, part="sample")[0] == 200
    assert json.loads(post("activity", id=key)[2])["events"] == []
    for kind, day in [("reply", "9999-12-31"), ("sent", "2025-02-30"), ("send", "2025-01-01")]:
        assert post("activity", id=key, event={"kind": kind, "day": day, "note": ""})[0] == 400
    for kind in ("sent", "reply", "follow_up"):
        event = {"kind": kind, "day": "2099-01-01" if kind == "follow_up" else "2025-01-02", "note": kind}
        for _ in range(2):
            assert post("activity", id=key, event=event)[0] == 200
    events = json.loads(post("activity", id=key)[2])["events"]
    assert len(events) == 3
    assert post("activity", id=key, remove="../receipt.json")[0] == 400
    for entry in events:
        assert post("activity", id=key, remove=entry["id"])[0] == 200
    assert {item: item.read_bytes() for item in folder.iterdir()} == originals


def test_changed_source_during_submission_never_commits_partial_documents(pdf_server, monkeypatch):
    from lixity import pdf_export

    port, root, handler, token = pdf_server
    source = Path(handler.source_input)
    revision = hashlib.sha256(source.read_bytes()).hexdigest()
    compose = pdf_export.compose_pdf

    def edit_after_composing(*args, **kwargs):
        data = compose(*args, **kwargs)
        source.write_bytes(source.read_bytes() + b"\nAnother ending.\n")
        return data

    monkeypatch.setattr(pdf_export, "compose_pdf", edit_after_composing)
    plan = {"recipient": "First", "pages": 1, "instructions": "", "synopsis_required": False}
    payload = {"action": "prepare", "project_token": token, "source_sha256": revision,
               "requirements": plan, "synopsis": None}
    assert request(port, payload, action="submission")[0] == 409
    assert not (root / ".lixity" / "submissions").exists()


def test_edition_proofs_require_exact_project_revision_and_ordered_files(pdf_server, tmp_path):
    port, root, handler, token = pdf_server
    source = Path(handler.source_input)
    proof = {"kind": "print", "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                 "book_sha256": "b" * 64, "cover_sha256": "c" * 64}

    def post(action="proof_lookup", **changes):
        payload = {"action": action, "proof": {**proof, **changes}, "project_token": token}
        return request(port, payload, action="submission")

    folder = root / ".lixity" / "edition-proofs"
    assert not json.loads(post()[2])["found"]
    assert post("proof_save", path="private.pdf")[0] == 400
    assert post("proof_save", book_sha256="c" * 64)[0] == 400
    assert post("proof_save", source_sha256="d" * 64)[0] == 409
    assert not folder.exists()
    folder.parent.mkdir(exist_ok=True)
    folder.symlink_to(tmp_path, target_is_directory=True)
    assert post("proof_save")[0] == 400
    folder.unlink()
    for action in ("proof_save", "proof_save", "proof_lookup"):
        assert json.loads(post(action)[2])["found"]
    assert not json.loads(post(kind="digital")[2])["found"]
    assert not json.loads(post(book_sha256="c" * 64, cover_sha256="b" * 64)[2])["found"]
    assert not json.loads(post(cover_sha256="e" * 64)[2])["found"]
    receipt, = folder.glob("*/*.json")
    receipt.write_bytes(b"{}")
    assert post()[0] == post("proof_save")[0] == 400


def test_proof_summary_and_comparison_keep_pairs_and_revisions_together(pdf_server):
    port, root, handler, token = pdf_server
    source = Path(handler.source_input)
    revision = hashlib.sha256(source.read_bytes()).hexdigest()

    def post(action, book="a", cover="b", kind="print", expected=200):
        payload = {"project_token": token, "action": action}
        if action == "proof_summary":
            payload["source_sha256"] = revision
        else:
            payload["proof"] = {"kind": kind, "source_sha256": revision,
                                "book_sha256": book * 64, "cover_sha256": cover * 64}
        status, _, body = request(port, payload, action="submission")
        assert status == expected
        return json.loads(body)

    empty = {"pairs": 0, "other_context": False}
    assert post("proof_summary") == {"ok": True, "print": empty, "digital": empty}
    assert post("proof_compare")["match"] == "none"
    assert not (root / ".lixity/edition-proofs").exists()
    post("proof_save")
    post("proof_save", "c", "d")
    post("proof_save", "c", "d")
    assert post("proof_summary") == {"ok": True, "print": {"pairs": 2, "other_context": False}, "digital": empty}
    assert post("proof_compare")["match"] == "exact"
    assert post("proof_compare", "a", "d")["match"] == "mixed"
    assert post("proof_compare", "a", "e")["match"] == "book_only"
    assert post("proof_compare", "d", "b")["match"] == "cover_only"
    assert post("proof_compare", kind="digital")["match"] == "none"
    source.write_text("Another saved revision.")
    post("proof_summary", expected=409)
    revision = hashlib.sha256(source.read_bytes()).hexdigest()
    assert post("proof_summary")["print"] == {"pairs": 0, "other_context": True}
    assert post("proof_compare")["match"] == "other_context"
    next((root / ".lixity/edition-proofs").glob("*/*.json")).write_bytes(b"{}")
    post("proof_summary", expected=400)
    post("proof_compare", expected=400)


def test_publication_tasks_belong_to_one_verified_pair(pdf_server):
    port, root, handler, token = pdf_server
    source = Path(handler.source_input)
    revision = hashlib.sha256(source.read_bytes()).hexdigest()
    proof = {"kind": "print", "source_sha256": revision, "book_sha256": "a" * 64, "cover_sha256": "b" * 64}

    def post(action, expected=200, **fields):
        payload = {"project_token": token, "action": action, **fields}
        status, _, body = request(port, payload, action="submission")
        assert status == expected
        return json.loads(body)

    review = {"kind": "print", "source_sha256": revision}
    post("proof_tasks", 400, review=review)
    post("proof_save", proof=proof)
    folder = root / ".lixity/edition-proofs"
    receipt, = folder.glob("*/*.json")
    original = receipt.read_bytes()
    empty = post("proof_tasks", review=review)
    assert empty["tasks"] == {"listing": False, "availability": False, "promotion": False}
    assert not list(folder.glob("*/tasks-*.json"))
    change = {"receipt_id": empty["receipt_id"], "task": "listing", "done": True}
    for invalid in ({"task": "sample"}, {"done": 1}, {"receipt_id": "c" * 64}):
        post("proof_tasks", 400, review={**review, "change": {**change, **invalid}})
    for task in ("listing", "promotion", "promotion"):
        post("proof_tasks", review={**review, "change": {**change, "task": task}})
    assert receipt.read_bytes() == original
    assert post("proof_tasks", review=review)["tasks"] == {"listing": True, "availability": False, "promotion": True}
    second = {**proof, "cover_sha256": "c" * 64}
    post("proof_save", proof=second)
    post("proof_tasks", 400, review=review)
    post("proof_tasks", 400, review={**review, "proof": second, "change": change})
    assert post("proof_tasks", review={**review, "proof": second})["tasks"] == empty["tasks"]
    first = {**review, "proof": proof}
    updated = post("proof_tasks", review={**first, "change": {**change, "done": False}})
    assert updated["tasks"] == {"listing": False, "availability": False, "promotion": True}
    post("proof_save", proof={**proof, "kind": "digital"})
    assert post("proof_tasks", review={**review, "kind": "digital"})["tasks"] == {
        "listing": False, "sample": False, "promotion": False,
    }
    source.write_text("Another revision.")
    post("proof_tasks", 409, review={**first, "change": change})
