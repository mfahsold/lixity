"""Reviewed example projects published on lixity.de."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath


def load_workshop(path: Path) -> dict:
    """Validate shared public destinations before producing any links."""
    data = json.loads(path.read_text(encoding="utf-8"))
    date.fromisoformat(data["reviewed"])
    presets: set[str] = set()
    for lang, entry in data["editions"].items():
        if not re.fullmatch(r"[a-z]+", lang) or not re.fullmatch(r"[a-z]+", entry["interface"]):
            raise ValueError(f"Invalid workshop language for {lang}")
        if not re.fullmatch(r"[a-z0-9-]+", entry["preset"]) or entry["preset"] in presets:
            raise ValueError(f"Invalid or duplicate workshop preset for {lang}")
        presets.add(entry["preset"])
        if entry["scene_art"] not in {"receipt", "measurement"}:
            raise ValueError(f"Unknown scene artwork for {lang}")
        for key in ("demo_entry", "scene", "tour"):
            dest = entry[key].replace("{report}", "report.html")
            if not re.fullmatch(r"[a-z#][a-z0-9./#_-]*", dest) or ".." in dest:
                raise ValueError(f"Invalid {key} path for {lang}")
        if not re.fullmatch(r"[a-z0-9-]+[.]html", entry["install"]):
            raise ValueError(f"Invalid installation guide for {lang}")
        if data["page"].count("{language}") != 1 or not re.fullmatch(
            r"guides/[a-z0-9-]+[.]html", data["page"].replace("{language}", lang)
        ):
            raise ValueError("Invalid workshop guide path")
    if data["guides"].keys() != {entry["interface"] for entry in data["editions"].values()}:
        raise ValueError("Missing or extra workshop guide language")
    for links in data["guides"].values():
        for dest in links.values():
            if not re.fullmatch(r"[a-z][a-z0-9./#_-]*", dest) or ".." in dest:
                raise ValueError(f"Invalid workshop destination {dest!r}")
    for route in data["routes"]:
        target = route["target"]
        if target in {"site", "publication", "fragment"}:
            url = route["path"].replace("{language}", "language")
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9./?=&_-]*", url) or ".." in url:
                raise ValueError(f"Invalid demo route {url!r}")
        elif target not in {"workshop", "passages"}:
            raise ValueError(f"Unknown demo route {target!r}")
    if sum(route["target"] == "workshop" for route in data["routes"]) != 1:
        raise ValueError("Expected one workshop route")
    return data


WORKSHOP = load_workshop(Path(__file__).with_name("workshop.json"))

# Shared CSS/JS/diagram bundles materialized once under docs/demo/assets/ and
# referenced relatively by all seven localized reports and reading publications.
SHARED_DEMO_ASSETS = frozenset({
    "assets/report.css",
    "assets/report.js",
    "assets/mermaid.js",
    "assets/leaflet.js",
    "assets/teleprompter.js",
    "assets/publication.css",
    "assets/publication.js",
    "assets/speech-player.css",
    "assets/reader-audio.js",
    "assets/analysis.css",
})

# Reviewed bundle paths are served from these canonical files by Pages staging.
SHARED_DEMO_MEDIA = {
    "assets/audio/145ea6333088b60580537253f4257ca143825ab2de60d6ce8a37fbefce6788d5.m4a":
        "assets/audio/warehouse-4-chapter-2.m4a",
    "assets/audio/3077ae4ddabbd73406dc56ee9ce16371d2beb05c4d98d64989b3233dc9d3d468.m4a":
        "assets/audio/warehouse-4-chapter-1.m4a",
    "assets/sources/2023397feff8b678e0bdf976a85e5a5b156e3a14bfa182421a9e85a23d8fa55d.jpg":
        "assets/research/hamburg-harbour-1890-1900.jpg",
    "assets/sources/993e87b9b6552044cba4895ada00ac333d072bbc71ccc75297f54722a36b8b64.jpg":
        "assets/research/hamburg-free-port-1900.jpg",
    "assets/sources/290bff73d4844591b1f63f53a2857cd20eddc9f0cb0f62d4fce12a0f2ed1cbd4.mp4":
        "assets/research/warehouse-4-watchman.mp4",
    "assets/sources/ad16a26f1f48b613137d306ff093ded2db8514ad382bb80b84623ca3729d77c7.png":
        "assets/research/warehouse-4-receipt.png",
    "assets/sources/cad6f1f0f01c4049c533258d9365e71f06e8705c3490e629c555d6ebdb009ff8.png":
        "assets/research/warehouse-4-ledger.png",
}


@dataclass(frozen=True)
class PublicDemo:
    language: str
    language_name: str
    open_graph_locale: str
    publication_modes: tuple[str, ...] = ()
    reader_audio_chapters: tuple[int, ...] = ()
    report_downloads: tuple[str, ...] = ()
    research: bool = True
    installed_manuscript_name: str | None = None
    publish_sources: bool = False
    last_reviewed: str = "2026-12-07"
    publication_last_reviewed: str | None = None
    sitemap_images: tuple[tuple[str, str], ...] = ()

    @property
    def manuscript(self) -> str:
        suffix = '' if self.language == 'en' else f'-{self.language}'
        return f'samples/first-look{suffix}.md'

    @property
    def project_manuscript(self) -> str:
        return self.installed_manuscript_name or PurePosixPath(self.manuscript).name

    @property
    def directory(self) -> str:
        return 'demo' if self.language == 'en' else f'demo/{self.language}'

    @property
    def report_path(self) -> str:
        return f'{self.directory}/report.html'

    @property
    def echo_path(self) -> str:
        return WORKSHOP["page"].replace("{language}", self.language)

    @property
    def draft_preset(self) -> str:
        return WORKSHOP["editions"][self.language]["preset"]

    @property
    def tour_asset_stem(self) -> str:
        return 'product-tour' if self.language == 'en' else f'product-tour-{self.language}'

    @property
    def portrait_social_filename(self) -> str:
        suffix = '' if self.language == 'en' else f'-{self.language}'
        return f'social-hook-9x16{suffix}.mp4'

    def screenshot_filename(self, filename: str) -> str:
        if self.language == 'en':
            return filename
        image = PurePosixPath(filename)
        return f'{image.stem}-{self.language}{image.suffix}'

    @property
    def manifest_path(self) -> str:
        return f'{self.directory}/manifest.json'

    def publication_paths(self, mode: str) -> tuple[str, ...]:
        directory = f'{self.directory}/{mode}'
        pages = (f'{directory}/index.html', f'{directory}/manifest.json')
        return (*pages, f'{directory}/analysis.html') if mode == 'reader' else pages


LEGACY_RESEARCH_PATH = 'demo/research.html'
LOCALIZED_TOUR_TIMING_PATH = 'videos/product-tour-localized-timing.json'
LOCALIZED_SOCIAL_DURATION = 26
DEMO_ENTRY_CHAPTER = 2
DEMO_REPORT_BUDGET = 2_500_000
DEMO_PUBLICATION_BUDGET = 500_000
DOSSIER_PDF = 'warehouse-4-dossier.pdf'
DEMO_LAYOUT_PDFS = tuple(f'warehouse-4-{layout}.pdf' for layout in (
    'editor', 'book', 'sheet', 'report', 'document',
))

DEMOS = {
    'en': PublicDemo(
        'en', 'English', 'en_US', ('reader', 'companion'), (1, 2), (*DEMO_LAYOUT_PDFS, DOSSIER_PDF),
        installed_manuscript_name='harbour-manuscript.md', publish_sources=True,
        publication_last_reviewed='2026-11-29',
        sitemap_images=(
            ('assets/research/hamburg-free-port-1900.jpg',
             'Historical Hamburg free-port plan by Richard Krause, circa 1900'),
            ('assets/research/hamburg-harbour-1890-1900.jpg',
             'Hamburg harbour photochrom print, 1890-1900, Library of Congress'),
        ),
    ),
    'de': PublicDemo('de', 'Deutsch', 'de_DE', ('reader', 'companion'),
                     installed_manuscript_name='schuppen-4-manuskript.md', publish_sources=True),
    'fr': PublicDemo('fr', 'Français', 'fr_FR', publish_sources=True),
    'es': PublicDemo('es', 'Español', 'es_ES', publish_sources=True),
    'it': PublicDemo('it', 'Italiano', 'it_IT', publish_sources=True),
    'pt': PublicDemo('pt', 'Português', 'pt_PT', publish_sources=True),
    'nl': PublicDemo('nl', 'Nederlands', 'nl_NL', publish_sources=True),
}
