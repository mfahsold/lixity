#!/usr/bin/env python3
"""Capture reviewed public screenshots and walkthroughs or package their existing assets.

Use the checkout development environment and ``make browser-tools`` for capture.
``docs/screenshots/manifest.json`` selects the reviewed stills. The default
source is the synthetic Warehouse 4 manuscript, and research captures always
use its shared project fixture. Raw recordings stay in ``.artifacts/screenshots/``.
See ``docs/screenshots/README.md`` for capture and package commands.
"""

import argparse
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote, unquote, urlencode, urlsplit

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "src"))
sys.path.insert(0, str(BASE_DIR))

from rich.console import Console  # noqa: E402

from lixity import ReportFormatter, __version__  # noqa: E402
from lixity.analysis_review import review_analysis  # noqa: E402
from lixity.characters import presence_report  # noqa: E402
from lixity.config import resolve_thresholds  # noqa: E402
from lixity.dialogue import dialogue_report  # noqa: E402
from lixity.markers import add_marker  # noqa: E402
from lixity.motifs import motif_report  # noqa: E402
from lixity.pacing import pacing_report  # noqa: E402
from lixity.pipeline import analyze_document, resolve_document_config  # noqa: E402
from lixity.project_identity import manuscript_identity_check  # noqa: E402
from lixity.server.constants import NATIVE_UI_ACTIONS  # noqa: E402
from lixity.server.pdf_context import manuscript_pdf_token  # noqa: E402
from lixity.showing import showing_report  # noqa: E402
from lixity.style_fingerprint import FingerprintThresholds  # noqa: E402
from lixity.ui import render_dashboard  # noqa: E402
from lixity.ui.dashboard import render_analysis  # noqa: E402
from lixity.ui.manuscript_document import reader_blocks  # noqa: E402
from lixity.ui.render_contracts import DashboardContent, DashboardOptions  # noqa: E402
from scripts.build_public_site import (  # noqa: E402
    BASE,
    HERO_RESPONSIVE_WIDTHS,
    PREVIEW_BYTE_LIMIT,
    PREVIEW_SOURCES,
    home_screenshot_paths,
    home_share_card_alt,
    home_share_card_path,
    image_dimensions,
    preview_path,
    tour_share_url,
)
from scripts.example_project import DEMO_MANUSCRIPT, manuscript_title  # noqa: E402
from scripts.make_videos import PORTRAIT_SOCIAL, SOCIAL_CLIPS  # noqa: E402
from scripts.public_demos import DEMO_ENTRY_CHAPTER, DEMOS  # noqa: E402
from scripts.public_documents import iter_public_documents  # noqa: E402
from scripts.stage_pages import localized_screenshot_jobs, screenshot_manifest  # noqa: E402

CAPTURES: list[dict[str, str | int]] = []
WORK_DIR = BASE_DIR / ".artifacts" / "screenshots"
OUT_DIR = BASE_DIR / "docs" / "screenshots"
RESEARCH_DEMO_CONTEXT = "synthetic-research-example"
RESEARCH_DEMO_MANUSCRIPT_CONTEXT = "synthetic-harbour-manuscript"
LITERARY_SCREENSHOT_PREFIX = "dashboard-literary-"



WINDOW_CHROME = """<!DOCTYPE html>
<html><head><meta charset="utf-8"/><style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 28px; background: #0b0d10; font-family: {font}; }}
  .win {{ max-width: 1240px; margin: 0 auto; border-radius: 10px; overflow: hidden;
          box-shadow: 0 18px 48px rgba(0,0,0,.55); background: #16181d; }}
  .bar {{ display: flex; align-items: center; gap: 8px; padding: 11px 16px; background: #21242b; }}
  .dot {{ width: 12px; height: 12px; border-radius: 50%; }}
  .red {{ background: #ff5f57; }} .yellow {{ background: #febc2e; }} .green {{ background: #28c840; }}
  .title {{ flex: 1; text-align: center; color: #b9bec7; font-size: 13px; letter-spacing: .01em; }}
  .body {{ padding: 18px 22px 24px; }}
  pre {{ margin: 0; font-family: "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
         font-size: 13.5px; line-height: 1.42; color: #e6e6e6; white-space: pre; }}
</style></head><body>
  <div class="win">
    <div class="bar"><span class="dot red"></span><span class="dot yellow"></span>
      <span class="dot green"></span><span class="title">{title}</span></div>
    <div class="body">{content}</div>
  </div>
</body></html>
"""


def _queue_capture(source: Path, target: Path, width: int, height: int,
                   max_height: int | None = None) -> None:
    # Full native widgets are the default. Explicit excerpts are bounded by
    # complete component selectors in the browser capture definitions.
    final_target = target
    if target.suffix == ".webp":
        target = WORK_DIR / "webp-captures" / target.with_suffix(".png").name
        target.parent.mkdir(parents=True, exist_ok=True)
    CAPTURES.append({
        "source": str(source), "target": str(target), "finalTarget": str(final_target), "width": width, "height": height,
        "maxHeight": max_height,
    })


def _reviewed_capture_name(capture: dict[str, str | int]) -> str:
    return Path(str(capture.get("finalTarget", capture["target"]))).name


def _write_html(name: str, document: str) -> Path:
    path = WORK_DIR / name
    path.write_text(document, encoding="utf-8")
    return path


def _terminal_shot(title: str, content_html: str, target: Path, width: int, height: int) -> None:
    document = WINDOW_CHROME.format(
        font="system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
        title=html.escape(title),
        content=content_html,
    )
    _queue_capture(_write_html(target.stem + ".html", document), target, width, height)


def build_analysis_review_fixture(project_dir: Path, text: str, *, manuscript_name: str,
                                  language: str, title: str, thresholds: FingerprintThresholds) -> dict:
    """Read genuine review state for the exact bytes in a disposable capture project."""
    if Path(manuscript_name).name != manuscript_name:
        raise ValueError("Capture manuscript names must be plain filenames")
    project_dir.mkdir(parents=True, exist_ok=True)
    manuscript = project_dir / manuscript_name
    manuscript.write_text(text, encoding="utf-8")
    response = {"ok": True, **review_analysis(
        project_dir, manuscript=manuscript, language=language, thresholds=thresholds,
    )}
    token = manuscript_pdf_token(str(manuscript), project_root=project_dir, language=language,
                                 title=title, thresholds=thresholds)
    return {"token": token, "response": response}


def render_research_workspace(research_fixture: dict, **options) -> str:
    """Render analysis and research over exactly the archive's manuscript bytes."""
    from lixity.scenes import scene_report_for_display

    text = DEMO_MANUSCRIPT.read_bytes().decode("utf-8")
    config, resolved = resolve_document_config(text, "en", project_config={})
    thresholds = resolve_thresholds(project_config={})
    analysis = analyze_document(text, config, thresholds, include_evidence=True)
    review = research_fixture["/api/research/manuscript-review?project_token=" + RESEARCH_DEMO_MANUSCRIPT_CONTEXT]
    if review["current_source_sha256"] != sha256(text.encode("utf-8")).hexdigest():
        raise ValueError("The public demo analysis and research manuscript differ")
    return render_analysis(
        analysis,
        resolved,
        title=options.pop("title", manuscript_title(text)),
        flag_min_severity=thresholds.flag_min_severity,
        content=DashboardContent(
            reader_document=reader_blocks(text, config, analysis.paragraphs),
            scenes=scene_report_for_display(
                text, config, None, premeasured_chapters=analysis.metrics.chapters
            ),
            dialogue=dialogue_report(text, config).to_dict(),
            characters=presence_report(text, ["Mara", "Ivo", "Hansen"], config, _reader_paragraphs=analysis.paragraphs),
            pacing=pacing_report(text, config).to_dict(),
            motifs=motif_report(text, None, config).to_dict(),
            showing=showing_report(text, config, metrics=analysis.metrics).to_dict(),
        ),
        options=DashboardOptions(
            manuscript_name=options.pop("manuscript_name", "harbour-manuscript.md"),
            current_language="en",
            controls=True,
            research_context_token=RESEARCH_DEMO_CONTEXT,
            manuscript_pdf_token=RESEARCH_DEMO_MANUSCRIPT_CONTEXT,
            manuscript_source_sha256=review["current_source_sha256"],
            **options,
        ),
    )


def build_research_fixture(work_dir: Path, *, language: str = "en",
                           nda_project_name: str = "") -> dict:
    """Adapt an ordinary disposable example project for screenshot HTTP reads."""
    work_dir.mkdir(parents=True, exist_ok=True)
    research_proj = work_dir / "research-demo"
    if research_proj.exists():
        shutil.rmtree(research_proj)
    from lixity.research import api as research_api
    from scripts.example_project import create_example_project

    created = create_example_project(research_proj)
    manuscript = research_proj / "harbour-manuscript.md"
    manuscript_bytes = manuscript.read_bytes()
    image_resources = created["image_resources"]
    claim_res = {"claim_id": created["primary_claim_id"]}
    sources_data = research_api.list_sources(research_proj)
    dossiers_data = research_api.list_dossiers(research_proj)
    claims_data = research_api.list_claims(research_proj)
    decisions_data = research_api.list_decisions(research_proj)
    workspace_search = research_api.search(
        research_proj, "warehouse customs", scope="sources", ensure_fresh=True,
    )
    from lixity.nda import draft_document

    nda_fields = {
        "name": "Example Reader", "address": "Example street 1",
        "project_name": nda_project_name or manuscript_title(manuscript_bytes.decode("utf-8")),
        "date": "2026-10-06", "place": "Example City",
    }
    research_fixture = {
        **image_resources,
        "/api/nda-draft": {
            "fields": nda_fields,
            "text": draft_document(research_proj, **nda_fields, language=language).text,
        },
        # Synthetic server-local paths demonstrate the chooser without exposing a user's home.
        "/api/project-paths": {
            "ok": True, "path": "/home/demo/warehouse-4", "parent": "/home/demo",
            "entries": [
                {"name": "research", "path": "/home/demo/warehouse-4/research", "kind": "directory"},
                {"name": "harbour-manuscript.md", "path": "/home/demo/warehouse-4/harbour-manuscript.md", "kind": "manuscript"},
            ],
            "truncated": False,
        },
        "/api/research/status?view=summary": {
            "ok": True,
            "initialized": True,
            "project_root": "./warehouse-4",
            **research_api.project_status(research_proj),
        },
        "/api/research/sources": {"ok": True, **sources_data},
        "/api/research/dossiers": {"ok": True, **dossiers_data},
        "/api/research/claims": {"ok": True, **claims_data},
        "/api/research/claims?claim_id=" + quote(claim_res["claim_id"], safe=""): {
            "ok": True,
            **research_api.list_evidence_links(research_proj, claim_id=claim_res["claim_id"]),
        },
        "/api/research/decisions": {"ok": True, **decisions_data},
        "/api/research/review": {"ok": True, **research_api.editorial_review(research_proj)},
        "/api/research/manuscript-links": {"ok": True, **research_api.list_manuscript_links(research_proj)},
        "/api/research/manuscript-review?project_token=" + RESEARCH_DEMO_MANUSCRIPT_CONTEXT: {
            "ok": True, **research_api.review_manuscript_links(research_proj, manuscript, include_context=True)},
        "/api/research/timeline": {"ok": True, **research_api.timeline(research_proj)},
        "/api/research/matrix?format=md": {
            "text": research_api.render_claim_matrix(research_api.claim_matrix_data(research_proj), format="md")},
        "/api/research/claim-relations?include_retracted=false": {
            "ok": True, **research_api.list_claim_relations(research_proj)},
        "/api/research/claim-relations?include_retracted=true": {
            "ok": True, **research_api.list_claim_relations(research_proj, include_retracted=True)},
        "/api/research-search": {"ok": True, **workspace_search},
        "/api/analysis-review?project_token=" + RESEARCH_DEMO_MANUSCRIPT_CONTEXT: {
            "ok": True, **review_analysis(research_proj, manuscript=manuscript, language="en")},
    }
    for source in sources_data["sources"]:
        research_fixture["/api/research/sources?id=" + quote(source["id"], safe="")] = {
            "ok": True, **research_api.get_source(research_proj, source["id"]),
        }
    for dossier in dossiers_data["dossiers"]:
        research_fixture["/api/research/dossiers?id=" + quote(dossier["id"], safe="")] = {
            "ok": True, **research_api.get_dossier(research_proj, dossier["id"]),
        }
        research_fixture["/api/research/claims?dossier_id=" + quote(dossier["id"], safe="")] = {
            "ok": True, **research_api.list_claims(research_proj, dossier_id=dossier["id"]),
        }
    evidence_data = research_api.list_evidence_links(research_proj)
    relations_data = research_api.list_claim_relations(research_proj)
    for kind, records in (("dossier", dossiers_data["dossiers"]), ("claim", claims_data["claims"]),
                          ("decision", decisions_data["decisions"]), ("evidence_link", evidence_data["evidence_links"]),
                          ("claim_relation", [{"id": relation["relation_id"]} for relation in relations_data["relations"]])):
        for item in records:
            identifier = quote(item["id"], safe="")
            endpoint = "?kind=" + kind + "&id=" + identifier
            research_fixture["/api/research/record" + endpoint] = {"ok": True, **research_api.get_record(research_proj, kind, item["id"])}
            if kind in ("claim", "dossier"):
                context_query = urlencode({"project_token": RESEARCH_DEMO_MANUSCRIPT_CONTEXT,
                                           "id": item["id"], "kind": kind})
                research_fixture["/api/research/record?" + context_query] = research_fixture["/api/research/record" + endpoint]
            history = research_api.record_history(research_proj, kind, item["id"])
            research_fixture["/api/research/history" + endpoint] = {"ok": True, **history}
            for version in history["revisions"]:
                retained = {
                    "ok": True, **research_api.get_record(research_proj, kind, item["id"], revision=version["revision"])}
                research_fixture["/api/research/record" + endpoint + "&revision=" + str(version["revision"])] = retained
                if kind in ("claim", "dossier"):
                    query = urlencode({"project_token": RESEARCH_DEMO_MANUSCRIPT_CONTEXT,
                                       "id": item["id"], "kind": kind, "revision": version["revision"]})
                    research_fixture["/api/research/record?" + query] = retained
            if kind == "claim":
                research_fixture["/api/research/claims?claim_id=" + identifier] = {
                    "ok": True, **research_api.list_evidence_links(research_proj, claim_id=item["id"])}
            if kind == "decision":
                research_fixture["/api/research/decision-impact?id=" + identifier] = {
                    "ok": True, **research_api.decision_impact(research_proj, item["id"])}
    operations = []
    revision_previews = {}
    for dossier in dossiers_data["dossiers"]:
        record = research_api.get_record(research_proj, "dossier", dossier["id"])
        research_fixture["/api/research/record?kind=dossier&id=" + quote(dossier["id"], safe="")] = {"ok": True, **record}
        operation = {
            "kind": "dossier", "id": dossier["id"], "expected_revision": record["record"]["revision"],
            "changes": {"title": record["record"]["title"] + " — reviewed notes"},
            "change_kind": "correction", "reason": "Align these notes with the harbour scene.",
        }
        operations.append(operation)
        revision_previews[dossier["id"]] = {"ok": True, **research_api.prepare_record_revision(
            research_proj, "dossier", dossier["id"], base_revision=operation["expected_revision"],
            changes=operation["changes"],
        )}
    research_fixture["/api/research-record-prepare"] = revision_previews
    research_fixture["/api/research-revision-batch-prepare"] = {"ok": True, **research_api.prepare_record_revisions(research_proj, operations)}
    # The native companion binds dossier reads to the selected manuscript.
    for url, value in list(research_fixture.items()):
        if url == "/api/research/dossiers" or url.startswith("/api/research/dossiers?id="):
            extra = "&" + url.partition("?")[2] if "?" in url else ""
            research_fixture["/api/research/dossiers?project_token=" + RESEARCH_DEMO_MANUSCRIPT_CONTEXT + extra] = value
    # Exact aliases preserve the native context-bound GET URLs without making
    # the public adapter strip arbitrary parameters or emulate a live server.
    research_fixture.update({
        url + ("&" if "?" in url else "?") + "research_token=" + RESEARCH_DEMO_CONTEXT: value
        for url, value in list(research_fixture.items())
        if url.startswith("/api/research/") and url not in image_resources
    })
    return research_fixture


def sync_embedded_image_sizes() -> int:
    """Update embedded and social/structured image sizes from local PNG and WebP files.

    The screenshots are regenerated independently of the pages that embed
    them; without this step a re-render silently leaves stale attributes
    behind. Returns the number of corrected image references.
    """
    from scripts.example_publications import SITE

    pattern = re.compile(r"<img\s+([^>]*?)/?>", re.DOTALL)
    meta_pattern = re.compile(r"<meta\s+([^>]*?)/?>", re.DOTALL)
    structured_pattern = re.compile(r'(<script\s+type="application/ld\+json"[^>]*>)(.*?)(</script>)', re.DOTALL)
    attributes = re.compile(r'(\w+)="([^"]*)"')
    docs = (BASE_DIR / "docs").resolve()
    sizes: dict[Path, tuple[int, int] | None] = {}

    def image_size(source: str, document: Path) -> tuple[int, int] | None:
        source = html.unescape(source)
        site_image = source.startswith(SITE + "/")
        if not source or (not site_image and source.startswith(("http:", "https:", "data:", "blob:"))):
            return None
        try:
            path = unquote(urlsplit(source).path)
        except ValueError:
            return None
        if not path:
            return None
        image = docs / path.removeprefix("/") if site_image else document.parent / path
        image = image.resolve()
        if not image.is_relative_to(docs):
            return None
        if image not in sizes:
            try:
                with image.open("rb") as content:
                    sizes[image] = image_dimensions(content.read(30), str(image))
            except (OSError, ValueError):
                sizes[image] = None
        return sizes[image]

    corrected = 0
    for document in iter_public_documents(docs, suffixes=(".html",)):
        if document.is_relative_to(docs / "demo"):
            # build_examples writes publication members with their checksums.
            continue
        markup = document.read_text(encoding="utf-8")
        changed = False
        for match in list(pattern.finditer(markup)):
            values = dict(attributes.findall(match.group(1)))
            source = values.get("src", "")
            dimensions = image_size(source, document)
            if dimensions is None:
                continue
            width, height = dimensions
            if values.get("width") == str(width) and values.get("height") == str(height):
                continue
            tag = match.group(0)
            new_tag = re.sub(r'width="[^"]*"', f'width="{width}"', tag, count=1)
            new_tag = re.sub(r'height="[^"]*"', f'height="{height}"', new_tag, count=1)
            if 'width="' not in tag:
                new_tag = new_tag.replace("<img", f'<img width="{width}"', 1)
            if 'height="' not in tag:
                new_tag = new_tag.replace("<img", f'<img height="{height}"', 1)
            markup = markup.replace(tag, new_tag, 1)
            changed = True
            corrected += 1

        head, boundary, body = markup.partition("</head>")
        metadata = [dict(attributes.findall(match[1])) for match in meta_pattern.finditer(head)]
        dimensions_by_key = {}
        for prefix in ("og", "twitter"):
            source = next((item.get("content", "") for item in metadata
                           if item.get("property", item.get("name")) == prefix + ":image"), "")
            dimensions = image_size(source, document)
            if dimensions:
                dimensions_by_key.update({prefix + ":image:width": dimensions[0], prefix + ":image:height": dimensions[1]})

        def update_meta(match, dimensions_by_key=dimensions_by_key):
            nonlocal corrected, changed
            values = dict(attributes.findall(match[1]))
            size = dimensions_by_key.get(values.get("property", values.get("name")))
            if size is None or values.get("content") == str(size):
                return match[0]
            corrected += 1
            changed = True
            return re.sub(r'content="[^"]*"', f'content="{size}"', match[0], count=1)

        def update_structured(match, document=document):
            nonlocal corrected, changed
            value = json.loads(match[2])
            count = 0

            def update_image(node):
                nonlocal count
                if isinstance(node, list):
                    for child in node:
                        update_image(child)
                elif isinstance(node, dict):
                    kind = node.get("@type")
                    if kind == "ImageObject" or (isinstance(kind, list) and "ImageObject" in kind):
                        dimensions = image_size(node.get("url", ""), document)
                        if dimensions and (node.get("width"), node.get("height")) != dimensions:
                            node.update(width=dimensions[0], height=dimensions[1])
                            count += 1
                    for child in node.values():
                        update_image(child)

            update_image(value)
            if not count:
                return match[0]
            corrected += count
            changed = True
            raw = match[2]
            leading = raw[:len(raw) - len(raw.lstrip())]
            trailing = raw[len(raw.rstrip()):]
            encoded = json.dumps(value, ensure_ascii=False, indent=2 if "\n" in raw.strip() else None)
            return match[1] + leading + encoded + trailing + match[3]

        head = meta_pattern.sub(update_meta, head)
        head = structured_pattern.sub(update_structured, head)
        markup = head + boundary + body
        if changed:
            document.write_text(markup, encoding="utf-8")
    return corrected


def sync_screenshot_catalog() -> None:
    """Render the public image table from the shared catalog, without a second list."""
    images = screenshot_manifest(BASE_DIR / "docs")
    path = OUT_DIR / "README.md"
    text = path.read_text(encoding="utf-8")
    start, end = "<!-- catalog:start -->", "<!-- catalog:end -->"
    before, rest = text.split(start, 1)
    _old, after = rest.split(end, 1)
    rows = ["| Task | View | Role and scope |", "| --- | --- | --- |"]
    rows.extend(f"| {item['question']} | [{item['file']}]({item['file']}) | {item['role']}: {item['caption']} |"
                for item in images)
    path.write_text(before + start + "\n\n" + "\n".join(rows) + "\n\n" + end + after, encoding="utf-8")


def build_link_previews(docs: Path) -> None:
    """Encode the reviewed originals as indexed PNGs, preserving their dimensions."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise SystemExit("FFmpeg is required to rebuild link previews.")
    docs = docs.absolute()
    destination = docs / "assets/previews"
    if destination.resolve() != destination:
        raise ValueError("The link preview directory must not use symlinks")
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".previews-", dir=destination) as temporary:
        rendered = []
        for relative in PREVIEW_SOURCES:
            original = docs / relative
            target = docs / preview_path(relative)
            if original.resolve() != original or not original.is_file():
                raise ValueError(f"Expected a regular preview source for {relative}")
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError(f"Invalid preview destination for {relative}")
            scratch = Path(temporary) / target.name
            subprocess.run(  # noqa: S603 -- fixed encoder and reviewed local PNGs
                [ffmpeg, "-nostdin", "-v", "error", "-i", str(original), "-filter_complex",
                 "split[art][copy];[copy]palettegen=max_colors=128:reserve_transparent=0[palette];"
                 "[art][palette]paletteuse=dither=none",
                 "-frames:v", "1", "-compression_level", "9", "-pix_fmt", "pal8", str(scratch)],
                check=True, timeout=60,
            )
            size = scratch.stat().st_size
            if size > PREVIEW_BYTE_LIMIT:
                raise ValueError(f"Link preview exceeds {PREVIEW_BYTE_LIMIT} bytes: {relative}")
            with original.open("rb") as source, scratch.open("rb") as encoded:
                if image_dimensions(source.read(24), relative) != image_dimensions(encoded.read(24), scratch.name):
                    raise ValueError(f"Link preview dimensions changed: {relative}")
            rendered.append((scratch, target))
        for scratch, target in rendered:
            scratch.replace(target)
            print(target.relative_to(docs), target.stat().st_size)


def build_share_cards(source: Path, languages: tuple[str, ...]) -> None:
    """Compose publication cards using the homepage copy and its real workspace still."""
    node = shutil.which("node")
    if node is None:
        raise SystemExit("Node.js is required to render share cards.")
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="share-cards-", dir=WORK_DIR) as temporary:
        rendered = []
        jobs = []
        for language in languages:
            fields = json.loads((source / "locales" / f"{language}.json").read_text(encoding="utf-8"))
            screenshot = home_screenshot_paths(language)["hero_light"]
            output = source / home_share_card_path(language)
            scratch = Path(temporary) / output.name
            jobs.append({"language": language, "headline": fields["headline"],
                         "screenshot": str(source / screenshot), "output": str(scratch)})
            rendered.append((scratch, output))
        subprocess.run(  # noqa: S603 -- fixed renderer and local reviewed sources
            [node, str(BASE_DIR / "scripts/render_share_cards.cjs")],
            input=json.dumps({"mark": str(source / "assets/mark.svg"), "jobs": jobs}),
            text=True, check=True, timeout=120,
        )
        for scratch, output in rendered:
            scratch.replace(output)
            print(output.relative_to(source))


def build_outreach_package(source: Path, output: Path, *, language: str = "en") -> None:
    """Prepare one unpublished asset handoff; never touch accounts or the send queue."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    fields = json.loads((source / "locales" / f"{language}.json").read_text(encoding="utf-8"))
    demo = DEMOS[language]
    share_url = tour_share_url(language)
    if language == "en":
        images = [item for item in screenshot_manifest(source) if item["role"] in {"lead", "support"}]
        clips = SOCIAL_CLIPS
    else:
        screenshots = home_screenshot_paths(language)
        measurement = Path(screenshots["measurement"]).name
        images = [{"file": measurement, "role": "lead", "question": fields["scene_title"],
                   "alt": fields["tour_share_image_alt"], "caption": fields["tour_localized_passage"],
                   "destination": demo.report_path}]
        _, width, height, limit = next(clip for clip in SOCIAL_CLIPS if clip[0] == PORTRAIT_SOCIAL)
        clips = ((demo.portrait_social_filename, width, height, limit),)
    share_path = home_share_card_path(language)
    share_image = {"file": Path(share_path).name, "role": "share-card", "question": fields["headline"],
                   "alt": home_share_card_alt(fields),
                   "caption": fields["headline"], "destination": share_url.removeprefix(BASE)}
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("Git is required to identify the package source revision")
    commit = subprocess.check_output([git, "rev-parse", "HEAD"], cwd=BASE_DIR, text=True).strip()  # noqa: S603 -- resolved Git, fixed arguments
    dirty = bool(subprocess.check_output([git, "status", "--porcelain", "--untracked-files=normal"],  # noqa: S603 -- fixed read-only arguments
                                         cwd=BASE_DIR, text=True).strip())
    manifest = {"schema_version": "lixity-outreach-assets/1", "state": "draft-unpublished",
                "source_commit": commit, "source_dirty": dirty, "source_version": __version__,
                "language": language, "tour_url": share_url, "demo_url": BASE + demo.report_path,
                "images": [], "clips": []}
    lines = ["# Lixity outreach package", "", "Prepared assets only. No account, queue or publication changes.",
             "Source commit: " + commit + (" (working tree has changes)." if dirty else "."), "",
             "Choose one reader question and one matching image per post. Do not send every alternative.", ""]
    with tempfile.TemporaryDirectory(prefix=".lixity-outreach-", dir=output.parent) as temporary:
        prepared = Path(temporary) / "package"
        (prepared / "images").mkdir(parents=True)
        (prepared / "videos").mkdir()
        image_paths = [(item, "screenshots/" + item["file"]) for item in images]
        if language != "en":
            sources = json.loads((source / "assets/research/sources.json").read_text(encoding="utf-8"))
            harbour = next(item for item in sources["sources"] if item["id"] == "hamburg-harbour-1890-1900")
            relative = "assets/research/" + harbour["filename"]
            if sha256((source / relative).read_bytes()).hexdigest() != harbour["sha256"]:
                raise ValueError(f"Unreviewed research image: {relative}")
            image_paths.append(({
                "file": harbour["filename"], "role": "support", "question": fields["research_title"],
                "alt": fields["research_harbour_alt"], "caption": fields["research_harbour_caption"],
                "destination": demo.report_path + "#research-manager", "credit": harbour["credit"],
                "rights": harbour["rights"], "source_url": harbour["source_url"],
            }, relative))
        for item, relative in [*image_paths, (share_image, share_path)]:
            content = (source / relative).read_bytes()
            (prepared / "images" / item["file"]).write_bytes(content)
            details = {key: value for key, value in item.items() if key != "locales"}
            manifest["images"].append({**details, "sha256": sha256(content).hexdigest(), "byte_length": len(content)})
            lines.extend(["## " + item["question"], "", "Image: images/" + item["file"],
                          "Alt: " + item["alt"], "Caption: " + item["caption"],
                          "Destination: " + BASE + item["destination"]])
            if "credit" in item:
                lines += ["Credit: " + item["credit"], "Rights: " + item["rights"],
                          "Source: " + item["source_url"]]
            lines.append("")
        lines.extend([
            f"## {fields['film_title']}", "", fields["film_context"], "",
            "Full tour with transcript: " + share_url,
            "Example workspace: " + BASE + demo.report_path, "",
        ])
        for name, width, height, limit in clips:
            content = (source / "videos" / name).read_bytes()
            if not content or len(content) > limit:
                raise ValueError(f"Invalid outreach clip size: {name}")
            (prepared / "videos" / name).write_bytes(content)
            manifest["clips"].append({"file": name, "width": width, "height": height,
                                      "sha256": sha256(content).hexdigest(), "byte_length": len(content)})
            lines.append(f"- [Tour, {width} x {height}](videos/{name})")
        (prepared / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (prepared / "README.md").write_text("\n".join(lines), encoding="utf-8")
        prepared.rename(output)


def _evidence_video_capture(video_dir: Path) -> dict:
    return {
        "source": str(BASE_DIR / "docs/demo/report.html"),
        "target": str(OUT_DIR / "dashboard-research-dossiers.png"),
        "width": 1280, "height": 800, "video": True, "publication": True,
        "videoTarget": str(video_dir / "warehouse-4-evidence.webm"),
    }


def _prepare_static_captures(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    """Build static HTML dashboards, analysis review fixtures, and capture entries."""
    manuscript = (BASE_DIR / args.manuscript).resolve()
    text = manuscript.read_text(encoding="utf-8")
    config, resolved = resolve_document_config(text, "auto", project_config={})
    is_en = resolved.key == "en"
    title = manuscript_title(text, manuscript.stem)

    thresholds = resolve_thresholds(project_config={})
    analysis = analyze_document(text, config, thresholds, include_evidence=True)
    metrics, fingerprint = analysis.metrics, analysis.fingerprint
    paragraphs, chapters = analysis.paragraphs, analysis.chapters

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Screenshots from {manuscript.relative_to(BASE_DIR)} ({resolved.key})")
    if manuscript != DEMO_MANUSCRIPT:
        print("Research workspace captures use the canonical Warehouse 4 manuscript independently of the analysis override.")

    # 1. CLI: rich corpus report -----------------------------------------
    console = Console(
        record=True,
        width=112,
        force_terminal=True,
        color_system="truecolor",
        file=io.StringIO(),
    )
    ReportFormatter.print_rich_report(metrics, console=console, texts=resolved.labels, language_key=resolved.key)
    _terminal_shot(
        f"lixity analyze {args.manuscript}",
        console.export_html(inline_styles=True),
        OUT_DIR / "cli-analyze.png",
        1320,
        840,
    )

    # Dashboard reading and analysis views.
    status = [
        {"key": "exports", "state": "ok", "detail": "none generated" if is_en else "keine erzeugt"},
        {"key": "markers", "state": "ok", "detail": "no open markers" if is_en else "keine offenen"},
    ]
    char_names = ["Mara", "Ivo", "Hansen"] if manuscript == DEMO_MANUSCRIPT else []
    from lixity.scenes import scene_report

    scenes = scene_report(text, config)
    scenes = scene_report(text, config, {
        "assignments": {item["id"]: "Sample register" for item in scenes["items"]},
        "groups": {"Sample register": {}},
    })
    dashboard_review = build_analysis_review_fixture(
        WORK_DIR / "review-projects" / "dashboard", text, manuscript_name=manuscript.name,
        language=resolved.key, title=title, thresholds=thresholds,
    )
    dashboard = render_dashboard(
        chapters,
        paragraphs,
        metrics=metrics,
        reader_document=reader_blocks(text, config, paragraphs),
        fingerprint=fingerprint,
        paragraph_evidence=analysis.evidence,
        status=status,
        dialogue=dialogue_report(text, config).to_dict(),
        characters=presence_report(text, char_names, config, _reader_paragraphs=analysis.paragraphs)
        if char_names else None,
        pacing=pacing_report(text, config).to_dict(),
        scenes=scenes,
        motifs=motif_report(text, None, config).to_dict(),
        showing=showing_report(text, config, metrics=metrics).to_dict(),
        title=title,
        labels=resolved.labels,
        language_name=resolved.name,
        language_key=resolved.key,
        current_language=resolved.key,
        manuscript_name=manuscript.name,
        controls=True,
        enabled_actions=NATIVE_UI_ACTIONS,
        nda_project_name=title,
        project_author="Example Author",
        author_setting_enabled=True,
        project_token="a" * 64,
        manuscript_pdf_token=dashboard_review["token"],
        manuscript_source_sha256=dashboard_review["response"]["source_sha256"],
        identity_check=manuscript_identity_check(text, title, "Example Author"),
    )
    dashboard_path = _write_html("dashboard.html", dashboard)
    _queue_capture(dashboard_path, OUT_DIR / "dashboard-light.webp", 1480, 945)
    for name in ("dashboard-reader-focus.png", "dashboard-measurement-focus.webp"):
        _queue_capture(dashboard_path, OUT_DIR / name, 760, 820)
    _queue_capture(dashboard_path, OUT_DIR / "dashboard-mobile.webp", 390, 1028)
    for view in ("project-settings", "project-import"):
        _queue_capture(dashboard_path, OUT_DIR / ("dashboard-project-settings.png" if view == "project-settings" else "dashboard-project-import.webp"), 1480, 1050)
    _queue_capture(dashboard_path, OUT_DIR / "dashboard-dark.webp", 1480, 945)
    _queue_capture(dashboard_path, OUT_DIR / "dashboard-heatmap.png", 1750, 1000)

    # Editorial still and walkthrough share one marked manuscript.
    marked = text
    marker_reviews = (
        (0, "pruefen", "Check the gate observation against the retained log"),
        (5, "sachcheck", "Keep the invented journey separate from historical imagery"),
        (11, "todo", "Review the quay conversation's attribution"),
        (18, "achtung", "Distinguish the inspection note from its interpretation"),
        (27, "pruefen", "Confirm the dawn handover sequence"),
    )
    markers_spec = tuple(
        (paragraphs[min(index, len(paragraphs) - 1)].start_line, kind, note)
        for index, kind, note in marker_reviews
    ) if paragraphs else ()
    for line, kind, note in markers_spec:
        marked, _ = add_marker(marked, kind=kind, note=note, target_line=line)
    marked_analysis = analyze_document(marked, config, thresholds, include_evidence=True)
    marked_metrics = marked_analysis.metrics
    marked_paragraphs, marked_chapters = marked_analysis.paragraphs, marked_analysis.chapters
    from lixity.markers import list_markers

    editorial_review = build_analysis_review_fixture(
        WORK_DIR / "review-projects" / "editorial", marked, manuscript_name=manuscript.name,
        language=resolved.key, title=title, thresholds=thresholds,
    )
    editorial_dashboard = render_dashboard(
        marked_chapters,
        marked_paragraphs,
        metrics=marked_metrics,
        reader_document=reader_blocks(marked, config, marked_paragraphs),
        fingerprint=marked_analysis.fingerprint,
        paragraph_evidence=marked_analysis.evidence,
        title=title,
        labels=resolved.labels,
        language_name=resolved.name,
        language_key=resolved.key,
        markers=list_markers(marked),
        controls=True,
        enabled_actions=NATIVE_UI_ACTIONS,
        manuscript_pdf_token=editorial_review["token"],
        manuscript_source_sha256=editorial_review["response"]["source_sha256"],
    )
    editorial_path = _write_html("dashboard-editorial.html", editorial_dashboard)
    _queue_capture(editorial_path, OUT_DIR / "dashboard-editorial.png", 1480, 760)

    research_fixture = build_research_fixture(WORK_DIR, language=resolved.key, nda_project_name=title)
    for review_fixture in (dashboard_review, editorial_review):
        research_fixture["/api/analysis-review?project_token=" + review_fixture["token"]] = review_fixture["response"]
    _write_html("research-workspace-fixture.json", json.dumps(research_fixture, ensure_ascii=False))
    research_workspace = _write_html(
        "dashboard-research-workspace.html",
        render_research_workspace(
            research_fixture, enabled_actions=NATIVE_UI_ACTIONS,
            project_author="Example Author", author_setting_enabled=True,
            identity_check=manuscript_identity_check(
                DEMO_MANUSCRIPT.read_text(encoding="utf-8"),
                manuscript_title(DEMO_MANUSCRIPT.read_text(encoding="utf-8")), "Example Author"),
        ),
    )
    for view in ("dossiers", "search", "claims", "timeline", "decisions", "review"):
        _queue_capture(research_workspace, OUT_DIR / f"dashboard-research-{view}.webp", 1480, 1000)
    for visual in ("image", "photo", "geography", "diagram", "image-zoom"):
        suffix = "png" if visual == "diagram" else "webp"
        _queue_capture(research_workspace, OUT_DIR / f"dashboard-dossier-{visual}.{suffix}", 1480, 1000)
    _queue_capture(research_workspace, OUT_DIR / "dashboard-dossier-image-mobile.webp", 390, 1000)
    _queue_capture(research_workspace, OUT_DIR / "dashboard-dossier-receipt.webp", 960, 1000)
    _queue_capture(research_workspace, OUT_DIR / "dashboard-dossier-receipt-mobile.webp", 390, 844)
    _queue_capture(research_workspace, OUT_DIR / "dashboard-dossier-ledger.webp", 960, 1000)

    if args.video:
        video_dir = WORK_DIR / "videos"
        video_dir.mkdir(parents=True, exist_ok=True)
        CAPTURES[:] = [
            {
                "source": str(research_workspace),
                "target": str(OUT_DIR / "dashboard-light.png"),
                "width": 1440, "height": 900, "video": True,
                "videoTarget": str(video_dir / "product-tour.webm"),
            },
            {
                "source": str(research_workspace),
                "target": str(OUT_DIR / "dashboard-research-timeline.webp"),
                "width": 1280, "height": 800, "video": True,
                "videoTarget": str(video_dir / "research-timeline.webm"),
            },
            {
                "source": str(dashboard_path),
                "target": str(OUT_DIR / "dashboard-light.png"),
                "width": 1280, "height": 800, "video": True,
                "videoTarget": str(video_dir / "analysis-review.webm"),
            },
            {
                "source": str(editorial_path),
                "target": str(OUT_DIR / "dashboard-editorial.png"),
                "width": 1280, "height": 800, "video": True,
                "videoTarget": str(video_dir / "editorial-loop.webm"),
            },
            _evidence_video_capture(video_dir),
        ]
        if args.only:
            CAPTURES[:] = [capture for capture in CAPTURES
                          if Path(str(capture["videoTarget"])).stem in args.only]
            if not CAPTURES:
                parser.error("No matching video capture")
    else:
        approved = {item["file"] for item in screenshot_manifest(BASE_DIR / "docs", allow_missing=True)
                    if not item["file"].startswith(LITERARY_SCREENSHOT_PREFIX)}
        available = {_reviewed_capture_name(capture) for capture in CAPTURES}
        if approved - available:
            parser.error("Reviewed images lack capture definitions: " + ", ".join(sorted(approved - available)))
        CAPTURES[:] = [capture for capture in CAPTURES if _reviewed_capture_name(capture) in approved]
    if args.only and not args.video:
        requested = set(args.only)
        available = {_reviewed_capture_name(capture) for capture in CAPTURES}
        missing = requested - available
        if missing:
            parser.error("Unknown screenshot filenames: " + ", ".join(sorted(missing)))
        CAPTURES[:] = [capture for capture in CAPTURES
                       if _reviewed_capture_name(capture) in requested]


def _capture_literary_screenshots(work: Path, selected: list[tuple[str, str, str]]) -> None:
    """Capture verified evidence in an editable fixture, then encode the reviewed stills."""
    node = shutil.which("node")
    if node is None:
        raise SystemExit("Node.js is required for Playwright screenshot capture.")
    jobs = {}
    for locale, base_name, name in selected:
        key = Path(base_name).stem.removeprefix(LITERARY_SCREENSHOT_PREFIX)
        jobs.setdefault(locale, {})[key] = str((work / name).with_suffix(".png"))
    manifest = work / "literary-captures.json"
    manifest.write_text(json.dumps(jobs), encoding="utf-8")
    subprocess.run(  # noqa: S603 - fixed capture program and generated jobs
        [node, str(BASE_DIR / "scripts/capture_literary_screenshots.cjs"), str(manifest)],
        check=True, timeout=180, env={**os.environ, "PYTHON_BIN": sys.executable},
    )
    for _, _, name in selected:
        if not _encode_webp((work / name).with_suffix(".png"), work / name):
            raise SystemExit("cwebp or FFmpeg is required to encode reviewed WebP screenshots.")


def _capture_localized_screenshots(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    docs = BASE_DIR / "docs"
    selected = [
        (locale, base_name, name)
        for locale, base_name, name in localized_screenshot_jobs(screenshot_manifest(docs))
        if args.locale in {locale, "all"} and (not args.only or base_name in args.only)
    ]
    if not selected or (args.only and set(args.only) - {base_name for _, base_name, _ in selected}):
        parser.error("--only requires base filenames listed for the selected locale in the screenshot manifest")
    node = shutil.which("node")
    if node is None:
        raise SystemExit("Node.js is required for Playwright screenshot capture.")
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="localized-", dir=WORK_DIR) as run_directory:
        work = Path(run_directory)
        captures = []
        ordinary = [job for job in selected if not job[1].startswith(LITERARY_SCREENSHOT_PREFIX)]
        for locale, base_name, name in ordinary:
            report = DEMOS[locale].report_path
            if not (docs / report).is_file():
                raise SystemExit(f"Build the reviewed public demo with make examples before capturing: {report}")
            captures.append({"locale": locale, "role": Path(base_name).stem, "chapter": DEMO_ENTRY_CHAPTER,
                             "report": report, "target": str((work / name).with_suffix(".png"))})
        manifest = work / "captures.json"
        manifest.write_text(json.dumps(captures), encoding="utf-8")
        if captures:
            subprocess.run(  # noqa: S603 - fixed capture program and generated jobs
                [node, str(BASE_DIR / "scripts/capture_localized_screenshots.cjs"), str(manifest)],
                check=True, timeout=420,
            )
        literary = [job for job in selected if job[1].startswith(LITERARY_SCREENSHOT_PREFIX)]
        if literary:
            _capture_literary_screenshots(work, literary)
        for _, base_name, name in selected:
            target = work / name
            raw = target.with_suffix(".png")
            if name.endswith(".webp") and not base_name.startswith(LITERARY_SCREENSHOT_PREFIX) and raw.is_file():
                outputs = _encode_capture_webp(raw, target)
            elif target.is_file():
                outputs = [target]
            else:
                print(f"Skipped (not captured): {name}")
                continue
            for source in outputs:
                source.replace(OUT_DIR / source.name)
    corrected = sync_embedded_image_sizes()
    print(f"Done – {len(selected)} localized screenshots in {OUT_DIR}")
    if corrected:
        print(f"Synced {corrected} embedded image sizes")
    return 0


def _encode_webp(source: Path, target: Path, *, width: int | None = None,
                 quality: int = 95, lossless: bool = False) -> bool:
    """Encode at the requested size and replace the target only on success."""
    cwebp = shutil.which("cwebp")
    ffmpeg = shutil.which("ffmpeg")
    if cwebp is None and ffmpeg is None:
        return False
    with tempfile.TemporaryDirectory(prefix=".still-", dir=target.parent) as stage:
        pending = Path(stage) / target.name
        if cwebp is not None:
            options = ["-lossless", "-z", "6"] if lossless else ["-q", str(quality), "-sharp_yuv"]
            command = [cwebp, "-quiet", *options]
            if width is not None:
                command += ["-resize", str(width), "0"]
            command += [str(source), "-o", str(pending)]
        else:
            command = [ffmpeg, "-v", "error", "-y", "-i", str(source)]
            if width is not None:
                command += ["-vf", f"scale={width}:-1:flags=lanczos"]
            options = ["-lossless", "1", "-pix_fmt", "bgra"] if lossless else ["-quality", str(quality)]
            command += ["-c:v", "libwebp", *options, str(pending)]
        subprocess.run(command, check=True)  # noqa: S603 -- fixed encoder and reviewed local source
        pending.replace(target)
    return True


def _encode_capture_webp(source: Path, target: Path) -> list[Path]:
    """Build the master and responsive hero sizes from the same raw PNG."""
    hero = target.stem.startswith(("dashboard-light", "dashboard-dark"))
    lossless = hero or target.stem.startswith("dashboard-measurement-focus")
    if not _encode_webp(source, target, lossless=lossless):
        raise SystemExit("cwebp or FFmpeg is required to encode reviewed WebP captures.")
    outputs = [target]
    if hero:
        for width in HERO_RESPONSIVE_WIDTHS:
            variant = target.with_name(f"{target.stem}-{width}.webp")
            if _encode_webp(source, variant, width=width, lossless=True):
                outputs.append(variant)
    return outputs


def check_homepage_hero_webp(docs: Path) -> None:
    """Check that the published heroes keep their double-density lossless master and crop."""
    def measure(path: Path) -> tuple[int, int]:
        with path.open("rb") as stream:
            header = stream.read(30)
        if header[12:16] != b"VP8L":
            raise ValueError(f"{path.name} must be a lossless WebP screenshot")
        return image_dimensions(header, path.name)

    for language in DEMOS:
        paths = home_screenshot_paths(language)
        for role in ("hero_light", "hero_dark"):
            master = docs / paths[role]
            master_width, master_height = measure(master)
            for width in HERO_RESPONSIVE_WIDTHS:
                variant = master.with_name(f"{master.stem}-{width}.webp")
                actual_width, actual_height = measure(variant)
                if (master_width < 2 * width or actual_width != width
                        or abs(actual_height - master_height * width / master_width) > 1):
                    raise ValueError(f"{variant.name} disagrees with the source resolution or aspect ratio")
    print("Verified lossless homepage hero sizes across seven languages.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture public product visuals or package reviewed outreach assets.")
    parser.add_argument("--manuscript", default="samples/first-look.md",
                        help="Analysis screenshot manuscript override; research captures keep the canonical Warehouse 4 project.")
    parser.add_argument("--only", nargs="+", help="Capture only these screenshot filenames.")
    parser.add_argument("--video", action="store_true", help="Record the short guided walkthroughs instead of stills.")
    parser.add_argument("--locale", choices=("all", *DEMOS),
                        help="Select a language for localized media or one outreach package.")
    parser.add_argument("--outreach-package", type=Path, help="Build one unpublished asset package in a new directory, without recapturing.")
    parser.add_argument("--check-hero-webp", action="store_true", help="Verify the published homepage hero sizes.")
    parser.add_argument("--share-cards", action="store_true", help="Render link preview cards from the current homepage copy and stills.")
    parser.add_argument("--link-previews", action="store_true", help="Compress reviewed covers and screenshots for link previews.")
    args = parser.parse_args()
    if args.link_previews:
        if (args.check_hero_webp or args.share_cards or args.outreach_package or args.only
                or args.video or args.locale or args.manuscript != "samples/first-look.md"):
            parser.error("--link-previews only processes the reviewed preview sources")
        build_link_previews(BASE_DIR / "docs")
        return 0
    if args.check_hero_webp:
        if args.outreach_package or args.only or args.video or args.locale or args.share_cards or args.manuscript != "samples/first-look.md":
            parser.error("--check-hero-webp checks existing homepage screenshots without recapturing")
        check_homepage_hero_webp(BASE_DIR / "docs")
        return 0
    if args.share_cards:
        if args.outreach_package or args.only or args.video or args.manuscript != "samples/first-look.md":
            parser.error("--share-cards accepts only an optional --locale")
        languages = tuple(DEMOS) if args.locale in {None, "all"} else (args.locale,)
        build_share_cards(BASE_DIR / "docs", languages)
        return 0
    if args.outreach_package:
        if args.only or args.video or args.locale == "all" or args.manuscript != "samples/first-look.md":
            parser.error("Package preparation accepts only one optional --locale")
        build_outreach_package(BASE_DIR / "docs", args.outreach_package, language=args.locale or "en")
        return 0
    if args.locale and args.locale != "en":
        if args.video or args.manuscript != "samples/first-look.md":
            parser.error("Localized screenshots use the generated public demo for each language")
        return _capture_localized_screenshots(args, parser)
    CAPTURES.clear()
    if not args.video:
        literary = [("en", item["file"], item["file"])
                    for item in screenshot_manifest(BASE_DIR / "docs", allow_missing=True)
                    if item["file"].startswith(LITERARY_SCREENSHOT_PREFIX)
                    and (not args.only or item["file"] in args.only)]
        if literary:
            WORK_DIR.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="literary-", dir=WORK_DIR) as run_directory:
                work = Path(run_directory)
                _capture_literary_screenshots(work, literary)
                for _, _, name in literary:
                    (work / name).replace(OUT_DIR / name)
            if args.only:
                completed = {item[1] for item in literary}
                args.only = [name for name in args.only if name not in completed]
                if not args.only:
                    sync_screenshot_catalog()
                    print(f"Done – {len(literary)} literary screenshots in {OUT_DIR}")
                    return 0

    if args.video and args.only and set(args.only) == {"product-tour"}:
        # Product tour boots its own live native server; skip static HTML/fixture generation.
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        video_dir = WORK_DIR / "videos"
        video_dir.mkdir(parents=True, exist_ok=True)
        CAPTURES[:] = [
            {
                "source": str(WORK_DIR / "product-tour-live"),
                "target": str(OUT_DIR / "dashboard-light.png"),
                "width": 1440, "height": 900, "video": True,
                "videoTarget": str(video_dir / "product-tour.webm"),
            },
        ]
    elif args.video and args.only and set(args.only) == {"warehouse-4-evidence"}:
        video_dir = WORK_DIR / "videos"
        video_dir.mkdir(parents=True, exist_ok=True)
        CAPTURES[:] = [_evidence_video_capture(video_dir)]
    else:
        _prepare_static_captures(args, parser)

    manifest = WORK_DIR / "captures.json"
    manifest.write_text(json.dumps(CAPTURES), encoding="utf-8")
    node = shutil.which("node")
    if node is None:
        raise SystemExit("Node.js is required for Playwright screenshot capture.")
    subprocess.run(  # noqa: S603
        [node, str(BASE_DIR / "scripts/capture_screenshots.cjs"), str(manifest)], check=True,
        timeout=420,
        env={**os.environ, "PYTHON_BIN": os.environ.get("PYTHON_BIN") or sys.executable},
    )
    if args.video:
        recorded = [Path(str(capture["videoTarget"])).name for capture in CAPTURES]
        print(f"Done – {len(recorded)} video(s) recorded in {WORK_DIR / 'videos'}: {', '.join(recorded)}")
        return 0

    webp_jobs = [
        (Path(str(capture["target"])), Path(str(capture.get("finalTarget", capture["target"]))))
        for capture in CAPTURES
        if Path(str(capture.get("finalTarget", capture["target"]))).suffix == ".webp"
    ]
    if webp_jobs:
        cwebp = shutil.which("cwebp")
        ffmpeg = shutil.which("ffmpeg")
        if cwebp is None and ffmpeg is None:
            raise SystemExit("cwebp or FFmpeg is required to encode reviewed WebP screenshots.")
        with ThreadPoolExecutor(max_workers=min(len(webp_jobs), max(1, os.cpu_count() or 2))) as pool:
            futures = [
                pool.submit(_encode_capture_webp, src, dst)
                for src, dst in webp_jobs
            ]
            for future in futures:
                future.result()

    sync_screenshot_catalog()
    corrected = sync_embedded_image_sizes()
    print(
        f"Done – {len(list(OUT_DIR.glob('*.png')))} screenshots in {OUT_DIR}"
        + (f"; {corrected} embedded image size(s) synced" if corrected else "")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
