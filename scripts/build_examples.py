#!/usr/bin/env python3
"""Regenerate the published read-only example reports.

The documentation site publishes the following examples:

* ``demo/report.html`` and localized reports - the Warehouse 4 manuscripts with analysis and research;
* ``demo/reader/index.html`` - its curated manuscript/context reading website;
* ``demo/companion/index.html`` - a standalone companion capped at chapter three;
* ``examples/effi-briest.html`` - the opening chapters of a public-domain novel;
* ``examples/pride-and-prejudice.html`` - the opening chapters of a public-domain novel.

The project also includes five manuscript/analysis PDF layouts, a saved
character dossier PDF and a bounded static research fixture. Its former
research URL is a compatibility redirect.
The two classic works also ship as complete analysis reports
(``examples/<slug>-report.pdf``). The Effi Briest excerpt additionally demonstrates
the shared editorial, reading and submission PDF layouts. Every HTML page carries canonical and social
metadata plus an explicit provenance notice. The script uses approved sample
inputs and enforces the size limits for each HTML output.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from lixity.api import dashboard
from lixity.pdf_export import compose_pdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.check_release import source_version  # noqa: E402
from scripts.example_publications import (  # noqa: E402
    DEMO_DOSSIER_PDF,
    LICENSE_URL,
    SITE,
    _finalize,
    _head_metadata,
    _inject_head_after_title,
    _insert_notice,
    _notice,
    _replace_title,
    _require,
    _site_navigation,
    build_localized_research_demo,
    build_publication_examples,
    build_publication_examples_de,
    build_research_demo,
    build_research_demo_de,
)
from scripts.public_demos import (  # noqa: E402
    DEMO_PUBLICATION_BUDGET,
    DEMO_REPORT_BUDGET,
    DEMOS,
    PublicDemo,
)

# Each generated HTML page must fit its reviewed budget, including its inline
# application assets. The richer Warehouse 4 exports have their own limits.
MAX_PAGE_BYTES = 1_950_000
DEMO_PAGE_BUDGETS: dict[str, int] = {
    **{f"docs/{demo.report_path}": DEMO_REPORT_BUDGET for demo in DEMOS.values()},
    **{f"docs/{demo.publication_paths(mode)[0]}": DEMO_PUBLICATION_BUDGET
       for demo in DEMOS.values() for mode in demo.publication_modes},
}


def check_demo_budgets(root: Path) -> None:
    """Ensure the generated public demo artifacts stay within their size budgets."""
    for relative, budget in DEMO_PAGE_BUDGETS.items():
        page = root / relative
        size = page.stat().st_size
        if size > budget:
            raise SystemExit(
                f"{page} ({size:,} bytes) exceeds the published demo size budget ({budget:,} bytes)"
            )


@dataclass(frozen=True)
class ClassicExample:
    """One public-domain work that is published as an excerpt and a full report."""

    slug: str
    source: str
    language: str
    title: str
    author: str
    chapters: int
    gutenberg: str
    description: str
    page_title: str
    page_subtitle: str
    preview_image: tuple[str, str] | None = None


EXAMPLES = (
    ClassicExample(
        slug="effi-briest",
        source="samples/effi-briest.md",
        language="de",
        title="Effi Briest",
        author="Theodor Fontane",
        chapters=3,
        gutenberg="https://www.gutenberg.org/ebooks/5323",
        description=(
            "Vergleiche die Kapitel in Effi Briest, lies die Belege hinter den "
            "Satzlängen und gehe von der Zahl zur Frage, was der Rhythmus im Text bewirkt."
        ),
        page_title="Effi Briest: Wie verändert sich der Satzrhythmus?",
        page_subtitle="Kapitel vergleichen, Belege lesen und von der Zahl zur Frage gehen.",
        preview_image=(
            "screenshots/dashboard-heatmap.png",
            "Chapter comparison map showing differences from the manuscript's own style",
        ),
    ),
    ClassicExample(
        slug="pride-and-prejudice",
        source="samples/pride-and-prejudice.md",
        language="en",
        title="Pride and Prejudice",
        author="Jane Austen",
        chapters=3,
        gutenberg="https://www.gutenberg.org/ebooks/1342",
        description=(
            "Compare chapters in Pride and Prejudice through sentence lengths and "
            "recognized quotations, then read the passages behind the numbers."
        ),
        page_title="Pride and Prejudice: Compare sentence lengths and quotations",
        page_subtitle=(
            "Compare chapters through sentence lengths and recognized quotations, "
            "then read the passages behind the numbers."
        ),
        preview_image=(
            "screenshots/dashboard-dark.png",
            "Lixity continuous manuscript reader with chapter navigation and contextual tools",
        ),
    ),
)


def build_demo(root: Path) -> Path:
    """Build the one public project through the shared native workspace builder."""
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(prefix="lixity-public-demo-") as directory:
        from lixity.research.dossier_pdf import compose_dossier_pdf
        from lixity.research.models import Reference
        from scripts.example_project import (
            create_example_project,
            save_example_character_dossier,
            save_example_scene_dossier,
        )

        project = Path(directory).resolve() / "research-demo"
        example = create_example_project(project)
        identifier, revision = save_example_character_dossier(project, example["character_evidence_id"])
        result = compose_dossier_pdf(project, Reference(id=identifier, revision=revision))
        if result is None:
            raise ValueError("The public character dossier revision must be available")
        save_example_scene_dossier(project)
        demo = build_research_demo(root, project, dossier_pdf=result[1])
        build_publication_examples(root, project)
        return demo


def build_demo_de(root: Path) -> Path:
    """Build the public German WIP project through the shared native workspace builder."""
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(prefix="lixity-public-demo-de-") as directory:
        from scripts.example_project import (
            create_example_project,
            save_example_character_dossier,
            save_example_scene_dossier,
        )

        project = Path(directory).resolve() / "research-demo-de"
        example = create_example_project(project, language="de")
        save_example_character_dossier(project, example["character_evidence_id"], language="de")
        save_example_scene_dossier(project, language="de")
        demo = build_research_demo_de(root, project)
        build_publication_examples_de(root, project)
        return demo


def build_demo_edition(root: Path, demo: PublicDemo) -> Path:
    """Keep the reviewed rich publications and share one builder for other editions."""
    from tempfile import TemporaryDirectory

    from scripts.example_project import create_example_project

    legacy = {"en": build_demo, "de": build_demo_de}.get(demo.language)
    if legacy is not None:
        return legacy(root)
    with TemporaryDirectory(prefix="lixity-public-demo-") as directory:
        project = Path(directory).resolve() / "warehouse-4"
        create_example_project(project, language=demo.language)
        return build_localized_research_demo(root, project, demo)


def excerpt(text: str, chapters: int) -> str:
    """Keep the front matter and the first chapters of a public-domain work."""
    parts = re.split(r"(?m)^(?=## )", text)
    return "".join(parts[: chapters + 1]).rstrip() + "\n"


def build_classic(root: Path, example: ClassicExample) -> tuple[Path, Path]:
    text = (root / example.source).read_text(encoding="utf-8")
    canonical = f"{SITE}/examples/{example.slug}.html"
    report = dashboard(
        excerpt(text, example.chapters),
        language=example.language,
        project_config={},
        title=example.page_title,
    )
    report = _replace_title(report, example.page_title)
    report = re.sub(
        r'<p class="sub">.*?</p>',
        f'<p class="sub">{html.escape(example.page_subtitle)}</p>',
        report,
        count=1,
        flags=re.DOTALL,
    )
    _require(report.count("</head>") == 1, "the dashboard must carry exactly one head")
    head = _head_metadata(
        canonical=canonical,
        title=example.page_title,
        description=example.description,
        language=example.language,
        about=(example.title, example.author),
        preview_image=example.preview_image,
    )
    report = _inject_head_after_title(report, head)
    version = source_version(root)
    notice = _notice(
        f"Public-domain example: {example.title}",
        [
            (
                f"<strong>Development checkout, base version {version}.</strong> The dashboard shows "
                f"the first {example.chapters} chapters of {example.title} "
                f"({example.author}); the complete work is available as a "
                f'<a href="{example.slug}-report.pdf">PDF analysis report</a>.'
            ),
            (
                "The opening chapters are reproduced from a public-domain Project Gutenberg "
                "edition. The report uses the real chapter, paragraph and style interactions "
                "of the renderer, without server functions; it accepts no uploads and saves "
                "no edits."
            ),
            (
                "Short excerpts and language-dependent heuristics support human review. This "
                "example is not a benchmark, a calibration corpus or a literary quality "
                "verdict."
            ),
        ],
        [
            (example.gutenberg, "Source: Project Gutenberg"),
            (f"{example.slug}-report.pdf", "Complete PDF report"),
            ("../guides/first-look.html", "Three-minute walkthrough"),
            (LICENSE_URL, "AGPL-3.0-or-later"),
        ],
    )
    report = _insert_notice(report, notice)
    report = _site_navigation(report, example.title)
    page = root / f"docs/examples/{example.slug}.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(_finalize(report), encoding="utf-8")
    if page.stat().st_size > MAX_PAGE_BYTES:
        raise SystemExit(f"{page} exceeds the published example size budget")
    pdf = compose_pdf(
        text,
        manuscript=example.source,
        layout="report",
        language=example.language,
        title=example.title,
        author=example.author,
        project_config={},
    )
    target = root / f"docs/examples/{example.slug}-report.pdf"
    target.write_bytes(pdf)
    return page, target


def _task_build_demo_edition(root: Path, slug: str) -> list[tuple[Path, str]]:
    demo = DEMOS[slug]
    report = build_demo_edition(root, demo)
    pages = [root / "docs" / demo.publication_paths(mode)[0] for mode in demo.publication_modes]
    items: list[Path] = [report]
    if slug == "en":
        items.append(root / "docs" / demo.directory / DEMO_DOSSIER_PDF)
    items.extend(pages)
    return [(page, f"{page.stat().st_size:,} bytes") for page in items]


def _task_build_demo(root: Path) -> list[tuple[Path, str]]:
    reports = [build_demo_edition(root, demo) for demo in DEMOS.values()]
    check_demo_budgets(root)
    pages = [root / "docs" / demo.publication_paths(mode)[0]
             for demo in DEMOS.values() for mode in demo.publication_modes]
    dossier = root / "docs" / DEMOS["en"].directory / DEMO_DOSSIER_PDF
    return [(page, f"{page.stat().st_size:,} bytes") for page in (*reports, dossier, *pages)]


def _task_build_classic(root: Path, example: ClassicExample) -> list[tuple[Path, str]]:
    page, pdf = build_classic(root, example)
    return [
        (page, f"{page.stat().st_size:,} bytes"),
        (pdf, f"{pdf.stat().st_size:,} bytes"),
    ]


def _task_build_layout(
    root: Path, text: str, example: ClassicExample, layout: str
) -> list[tuple[Path, str]]:
    target = root / f"docs/examples/{example.slug}-{layout}.pdf"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(
        compose_pdf(
            text,
            manuscript=example.source,
            layout=layout,
            language=example.language,
            title=example.title,
            author=example.author,
            project_config={},
        )
    )
    return [(target, f"{target.stat().st_size:,} bytes")]


def check_demo_evidence(root: Path, demo: PublicDemo) -> int:
    """Compare the published paragraph rows with the current reader, ignoring export IDs."""
    from lixity.config import resolve_thresholds
    from lixity.pipeline import analyze_document, resolve_document_config
    from lixity.ui import render_analysis
    from lixity.ui.render_contracts import DashboardOptions

    def rows(document: str) -> dict:
        match = re.search(r'<script[^>]+id="paragraph-content">(.*?)</script>', document, re.DOTALL)
        if not match:
            raise SystemExit(f"{demo.report_path}: missing paragraph content")
        return json.loads(match[1])

    text = (root / demo.manuscript).read_text(encoding="utf-8")
    config, language = resolve_document_config(text, demo.language, project_config={})
    thresholds = resolve_thresholds(project_config={})
    analysis = analyze_document(text, config, thresholds, include_evidence=True)
    expected = rows(render_analysis(
        analysis, language, title="", flag_min_severity=thresholds.flag_min_severity,
        options=DashboardOptions(controls=True),
    ))
    published = rows((root / "docs" / demo.report_path).read_text(encoding="utf-8"))
    hint = f"{demo.report_path}: run make examples"
    _require(bool(expected) and published.keys() == expected.keys(), f"{hint} (paragraph set differs)")
    for key, row in expected.items():
        _require(published[key] == row, f"{hint} (stale text, values or evidence at {key})")
    return len(expected)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        nargs="+",
        choices=tuple(DEMOS),
        help="Rebuild only the selected demo locale slug(s) (skips classics/PDF layouts).",
    )
    parser.add_argument("--check-evidence", action="store_true",
                        help="Check demo passage text, displayed values and evidence without writing files.")
    args = parser.parse_args(argv)

    selected_demos = tuple(args.only) if args.only else tuple(DEMOS)
    if args.check_evidence:
        for slug in selected_demos:
            count = check_demo_evidence(ROOT, DEMOS[slug])
            print(f"{slug}: verified {count} demo paragraphs")
        return 0
    futures = []
    workers = min(
        len(selected_demos) + (0 if args.only else len(EXAMPLES) + 3),
        max(1, os.cpu_count() or 2),
    )
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures.extend(pool.submit(_task_build_demo_edition, ROOT, slug) for slug in selected_demos)
        if not args.only:
            example = EXAMPLES[0]
            text = excerpt((ROOT / example.source).read_text(encoding="utf-8"), example.chapters)
            first_chapter = re.search(r"(?m)^##\s+", text)
            _require(first_chapter is not None, "the manuscript PDF example needs a chapter opening")
            # This curated excerpt starts at chapter one; entered title/author supply its cover.
            text = text[first_chapter.start():] if first_chapter is not None else text
            futures.extend(pool.submit(_task_build_classic, ROOT, item) for item in EXAMPLES)
            futures.extend(
                pool.submit(_task_build_layout, ROOT, text, example, layout)
                for layout in ("editor", "book", "sheet")
            )
        outputs: list[tuple[Path, str]] = []
        for future in futures:
            outputs.extend(future.result())
    check_demo_budgets(ROOT)
    for path, size in outputs:
        if size:
            print(f"{path.relative_to(ROOT)}: {size}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
