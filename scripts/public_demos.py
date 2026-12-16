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
    if data["guides"].keys() != {entry["guide_language"] for entry in data["editions"].values()}:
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
    demo = data["demo"]
    for key in ("entryChapter", "reportBytes", "publicationBytes", "socialSeconds"):
        if type(demo.get(key)) is not int or demo[key] <= 0:
            raise ValueError(f"Invalid demo setting {key}")
    names = set()
    if not demo["layouts"]:
        raise ValueError("Missing demo layouts")
    for item in (*demo["layouts"].values(), demo["dossier"]):
        name = item["file"]
        if not re.fullmatch(r"[a-z0-9_-]+[.]pdf", name) or name in names or not item["label"].strip():
            raise ValueError(f"Invalid or duplicate demo download {name!r}")
        names.add(name)
    for source, target in demo["media"].items():
        if not re.fullmatch(r"assets/(audio|sources)/[a-f0-9]{64}[.][a-z0-9]+", source):
            raise ValueError(f"Invalid demo media source {source!r}")
        if not re.fullmatch(r"assets/(audio|research)/[a-z0-9_-]+[.][a-z0-9]+", target) or (
            PurePosixPath(source).suffix != PurePosixPath(target).suffix
        ):
            raise ValueError(f"Invalid demo media destination {target!r}")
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
DEMO_SETTINGS = WORKSHOP["demo"]
SHARED_DEMO_MEDIA = DEMO_SETTINGS["media"]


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
LOCALIZED_SOCIAL_DURATION = DEMO_SETTINGS["socialSeconds"]
DEMO_ENTRY_CHAPTER = DEMO_SETTINGS["entryChapter"]
DEMO_REPORT_BUDGET = DEMO_SETTINGS["reportBytes"]
DEMO_PUBLICATION_BUDGET = DEMO_SETTINGS["publicationBytes"]
DOSSIER_PDF = DEMO_SETTINGS["dossier"]["file"]
DEMO_LAYOUT_PDFS = tuple(item["file"] for item in DEMO_SETTINGS["layouts"].values())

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
