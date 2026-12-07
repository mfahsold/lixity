"""Reviewed example projects published on lixity.de."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath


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
DEMO_REPORT_BUDGET = 7_500_000
DEMO_PUBLICATION_BUDGET = 1_750_000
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
    'fr': PublicDemo('fr', 'Français', 'fr_FR'),
    'es': PublicDemo('es', 'Español', 'es_ES'),
    'it': PublicDemo('it', 'Italiano', 'it_IT'),
    'pt': PublicDemo('pt', 'Português', 'pt_PT'),
    'nl': PublicDemo('nl', 'Nederlands', 'nl_NL'),
}
