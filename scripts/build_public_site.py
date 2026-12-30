#!/usr/bin/env python3
"""Build localized homepages and assemble shared public page components."""
from __future__ import annotations

import argparse
import html
import json
import re
import struct
from pathlib import Path
from string import Template

try:
    from media_assets import video_asset_sha256
    from public_demos import (
        DEMO_LAYOUT_PDFS,
        DEMOS,
        DOSSIER_PDF,
        LOCALIZED_SOCIAL_DURATION,
        LOCALIZED_TOUR_TIMING_PATH,
        WORKSHOP,
    )
    from public_documents import iter_public_documents
except ModuleNotFoundError:
    from scripts.media_assets import video_asset_sha256
    from scripts.public_demos import (
        DEMO_LAYOUT_PDFS,
        DEMOS,
        DOSSIER_PDF,
        LOCALIZED_SOCIAL_DURATION,
        LOCALIZED_TOUR_TIMING_PATH,
        WORKSHOP,
    )
    from scripts.public_documents import iter_public_documents

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {code: demo.language_name for code, demo in DEMOS.items()}
OG_LOCALES = {code: demo.open_graph_locale for code, demo in DEMOS.items()}
BASE = 'https://lixity.de/'
# Keep lightweight social images separate from the full-size artwork in the page.
PREVIEW_BYTE_LIMIT = 300_000
PREVIEW_SOURCES = (
    'assets/brand/social-preview-1280x640.png',
    *(f'assets/writing/{subject}-cover-{language}.png'
      for subject in ('lixity-overview', 'warehouse-4-start', 'warehouse-4-revise',
                      'warehouse-4-finish', 'warehouse-4-098')
      for language in ('en', 'de')),
    *(f'screenshots/dashboard-{view}.png'
      for view in ('light', 'dark', 'heatmap-de', 'reader-focus-de')),
)
TOUR_ANCHOR = 'product-tour-preview'
TOUR_MEDIA = {
    'tour_landscape_mp4': 'videos/product-tour.mp4',
    'tour_landscape_webm': 'videos/product-tour.webm',
    'tour_landscape_poster': 'videos/product-tour.webp',
    'tour_portrait_mp4': 'videos/product-tour-portrait.mp4',
    'tour_portrait_poster': 'videos/product-tour-portrait.png',
    'tour_social_horizontal': 'videos/social-hook-16x9.mp4',
}
HOME_SCREENSHOTS = {
    'hero_light': 'dashboard-light',
    'hero_dark': 'dashboard-dark',
    'measurement': 'dashboard-measurement-focus',
    'research': 'dashboard-research-dossiers',
}
# English-only supporting stills; their localized UI variants do not exist yet.
HOME_SUPPORTING_SCREENSHOTS = ('dashboard-research-claims',)
HERO_RESPONSIVE_WIDTHS = (1440,)
SANDBOX_PAGE = Path('sandbox/index.html')
ECHO_REVIEWED = WORKSHOP['reviewed']
BLOG_INDEX = Path('blog/index.html')


REVISION_GUIDES = {
    'de': (
        ('manuskript-ueberarbeiten', 'Manuskript überarbeiten'),
        ('romanfassungen-vergleichen', 'Romanfassungen vergleichen'),
        ('schreibstil-analysieren', 'Schreibstil analysieren'),
        ('dramaturgie-ueberpruefen', 'Dramaturgie überprüfen'),
    ),
    'en': (
        ('revise-a-manuscript', 'Revise a manuscript'),
        ('compare-novel-drafts', 'Compare novel drafts'),
        ('analyse-writing-style', 'Analyse your writing style'),
        ('review-story-structure', 'Review story structure'),
    ),
    'fr': (
        ('retravailler-un-manuscrit', 'Retravailler un manuscrit'),
        ('comparer-deux-versions-de-roman', 'Comparer deux versions d’un roman'),
        ('analyser-son-style-ecriture', 'Analyser son style d’écriture'),
        ('verifier-la-tension-dramatique', 'Vérifier la tension dramatique'),
    ),
    'es': (
        ('revisar-un-manuscrito', 'Revisar un manuscrito'),
        ('comparar-versiones-de-una-novela', 'Comparar versiones de una novela'),
        ('analizar-el-estilo-de-escritura', 'Analizar el estilo de escritura'),
        ('revisar-la-tension-narrativa', 'Revisar la tensión narrativa'),
    ),
    'it': (
        ('rivedere-un-manoscritto', 'Rivedere un manoscritto'),
        ('confrontare-versioni-di-un-romanzo', 'Confrontare versioni di un romanzo'),
        ('analizzare-lo-stile-di-scrittura', 'Analizzare lo stile di scrittura'),
        ('verificare-la-tensione-narrativa', 'Verificare la tensione narrativa'),
    ),
    'pt': (
        ('rever-um-manuscrito', 'Rever um manuscrito'),
        ('comparar-versoes-de-um-romance', 'Comparar versões de um romance'),
        ('analisar-o-estilo-de-escrita', 'Analisar o estilo de escrita'),
        ('avaliar-a-tensao-narrativa', 'Avaliar a tensão narrativa'),
    ),
    'nl': (
        ('manuscript-herschrijven', 'Je manuscript herschrijven'),
        ('romanversies-vergelijken', 'Romanversies vergelijken'),
        ('schrijfstijl-analyseren', 'Je schrijfstijl analyseren'),
        ('spanningsopbouw-controleren', 'De spanningsopbouw controleren'),
    ),
}


def page_path(language: str) -> str:
    return 'index.html' if language == 'en' else f'index-{language}.html'


def page_url(language: str) -> str:
    return BASE if language == 'en' else BASE + page_path(language)


def tour_share_url(language: str) -> str:
    return f'{page_url(language)}#{TOUR_ANCHOR}'


def _read_locales(base: Path) -> dict[str, dict[str, str]]:
    return {lang: json.loads((base / f'docs/locales/{lang}.json').read_text(encoding='utf-8'))
            for lang in LANGUAGES}


def home_path(lang: str, prefix: str = '') -> str:
    return (prefix or './') if lang == 'en' else prefix + page_path(lang)


def _demo_entry_path(lang: str) -> str:
    return WORKSHOP['editions'][lang]['demo_entry']


def _navigation(lang: str, content: dict[str, str], prefix: str) -> dict[str, tuple[str, str, str]]:
    home = home_path(lang, prefix) if prefix else ''
    demo = DEMOS[lang]
    return {
        'nav-demo': (prefix + demo.report_path, demo.language, content['product']),
        'nav-install': (f'{home}#installation', lang, content['install']),
        'nav-articles': (f'{prefix}blog/index.html', 'en', content['articles_link']),
        'nav-guides': (f'{home}#guides', lang, content['nav_docs']),
    }


def _render_header(
    template: Template, locales: dict[str, dict[str, str]], lang: str, path: Path | None = None,
) -> str:
    """Use static navigation even when script execution is unavailable."""
    prefix = '../' * (len(path.parts) - 1) if path else ''
    links = []
    for key, (href, target_lang, label) in _navigation(lang, locales[lang], prefix).items():
        target = _demo_entry_path(lang) if path is None and key == 'nav-demo' else href
        current = ' aria-current="page"' if key == 'nav-articles' and path == BLOG_INDEX else ''
        links.append(f'<a href="{target}" hreflang="{target_lang}" id="{key}"{current}>{html.escape(label)}</a>')

    language_control = ''
    brand_attributes = ''
    sandbox_navigation = ''
    if path is None:
        brand_attributes = ' aria-current="page"'
        choices = '\n'.join(
            f'<a href="{home_path(code)}" lang="{code}" hreflang="{code}"'
            + (' aria-current="page"' if code == lang else '') + f'>{name}</a>'
            for code, name in LANGUAGES.items()
        )
        language_control = (
            f'<details class="language-picker"><summary>{LANGUAGES[lang]}</summary>'
            f'<nav aria-label="{html.escape(locales[lang]["language"])}">{choices}</nav></details>\n'
        )
    elif path == SANDBOX_PAGE:
        brand_attributes = ' id="home-link"'
        options = ''.join(f'<option value="{code}" lang="{code}">{name}</option>'
                          for code, name in LANGUAGES.items())
        language_control = f'<select class="ctl" id="lang-toggle" hidden>{options}</select>'
        translations = {code: _navigation(code, locales[code], prefix) for code in LANGUAGES}
        data = json.dumps(translations, ensure_ascii=False).replace('<', '\\u003c')
        sandbox_navigation = f'\n<script type="application/json" id="sandbox-navigation">{data}</script>'
    return template.substitute(
        prefix=prefix, home=home_path(lang, prefix), brand_attributes=brand_attributes,
        links='\n'.join(links), language_control=language_control,
    ).strip() + sandbox_navigation


def _render_footer(template: Template, locales: dict[str, dict[str, str]], lang: str, path: Path) -> str:
    content = locales[lang]
    prefix = '../' * (len(path.parts) - 1)
    home = home_path(lang, prefix)
    articles = 'index.html' if path.parent == BLOG_INDEX.parent else f'{prefix}blog/index.html'
    links = [
        (f'{home}#guides', content['all_docs_link']),
        (articles, content['articles_link']),
        ('https://github.com/mfahsold/lixity', content['source']),
        ('https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md', content['license_link']),
    ]
    navigation = [f'<a href="{url}">{html.escape(label)}</a>' for url, label in links]
    if path == BLOG_INDEX:
        navigation.extend((
            '<a rel="me" href="https://mastodon.social/@lixity">Mastodon</a>',
            '<a rel="me" href="https://bsky.app/profile/lixity.bsky.social">Bluesky</a>',
        ))
    navigation.extend((
        f'<a href="{home}#website-measurement">{html.escape(content["privacy"])}</a>',
        f'<a href="{home}#impressum">{html.escape(content["legal"])}</a>',
    ))
    return template.substitute(
        label=html.escape(content['footer_resources']),
        links='\n'.join(navigation),
    ).strip()


def _render_back_top(
    template: Template, locales: dict[str, dict[str, str]], lang: str, path: Path | None = None,
) -> str:
    attributes = ' id="back-top"' if path == SANDBOX_PAGE else ''
    return template.substitute(label=html.escape(locales[lang]['top']), attributes=attributes).strip()


def _replace_site_block(text: str, name: str, component: str, relative: Path) -> str:
    start, end = f'<!-- {name} -->', f'<!-- /{name} -->'
    before, _, suffix = text.partition(start)
    _, close, after = suffix.partition(end)
    if not close or text.count(start) != 1 or text.count(end) != 1:
        raise ValueError(f'Invalid shared {name} block in {relative}')
    return f'{before}{start}\n{component}\n{end}{after}'


def _sync_site_components(
    base: Path, locales: dict[str, dict[str, str]], *, check_only: bool,
) -> list[str]:
    """Assemble opted-in chrome and refresh the reviewed film URLs in one pass."""
    source = base / 'docs'
    renderers = {
        'site-header': _render_header,
        'site-footer': _render_footer,
        'site-back-top': _render_back_top,
    }
    templates = {
        name: Template((source / 'templates' / f'{name}.html.template').read_text(encoding='utf-8'))
        for name in renderers
    }
    changes = {}
    for path in iter_public_documents(source, suffixes={'.html'}):
        relative = path.relative_to(source)
        if relative.parts[0] not in {'guides', 'blog', 'sandbox'}:
            continue
        original = path.read_text(encoding='utf-8')
        blocks = [name for name in renderers if f'<!-- {name} -->' in original or f'<!-- /{name} -->' in original]
        updated = _refresh_article_tour(base, relative, original)
        if blocks:
            lang = re.search(r'<html\b[^>]*\blang="([a-z]+)"', original)
            if not (lang and lang[1] in locales):
                raise ValueError(f'Missing supported language for shared components in {relative}')
            for name in blocks:
                component = renderers[name](templates[name], locales, lang[1], relative)
                updated = _replace_site_block(updated, name, component, relative)
        if updated != original:
            changes[relative] = updated
    if not check_only:
        for relative, updated in changes.items():
            (source / relative).write_text(updated, encoding='utf-8')
    return [relative.as_posix() for relative in changes]


def _tour_media_url(base: Path, path: str) -> str:
    fingerprint = video_asset_sha256(base, path)[:12]
    return f'{path}?v={fingerprint}'


def home_screenshot_paths(language: str) -> dict[str, str]:
    demo = DEMOS[language]
    return {role: 'screenshots/' + demo.screenshot_filename(f'{name}.webp')
            for role, name in HOME_SCREENSHOTS.items()}


def tour_timing_path(language: str) -> str:
    return 'videos/product-tour-timing.json' if language == 'en' else LOCALIZED_TOUR_TIMING_PATH


def tour_copy_keys(language: str, timing: dict) -> set[str]:
    downloads = {'tour_share_horizontal'} if language == 'en' else {'tour_share_video'}
    return downloads | {'tour_' + scene['id'] for scene in timing['scenes']}


def image_dimensions(header: bytes, path: str) -> tuple[int, int]:
    if header.startswith(b'\x89PNG\r\n\x1a\n') and len(header) >= 24:
        return struct.unpack('>II', header[16:24])
    if len(header) >= 30 and header[:4] == b'RIFF' and header[8:12] == b'WEBP':
        chunk = header[12:16]
        if chunk == b'VP8X':
            return (
                1 + int.from_bytes(header[24:27], 'little'),
                1 + int.from_bytes(header[27:30], 'little'),
            )
        if chunk == b'VP8 ' and header[23:26] == b'\x9d\x01\x2a':
            return (
                int.from_bytes(header[26:28], 'little') & 0x3FFF,
                int.from_bytes(header[28:30], 'little') & 0x3FFF,
            )
        if chunk == b'VP8L' and header[20] == 0x2F:
            bits = int.from_bytes(header[21:25], 'little')
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    raise ValueError(f'Invalid public-site image: {path}')


def _png_fields(base: Path, role: str, path: str) -> dict[str, str]:
    with (base / 'docs' / path).open('rb') as image:
        header = image.read(30)
    width, height = image_dimensions(header, path)
    return {role + '_image': path, role + '_width': str(width), role + '_height': str(height)}


def home_share_card_path(language: str) -> str:
    return f'assets/brand/share-card-{language}.png'


def preview_path(source: str) -> str:
    """Use a compact copy only for reviewed originals that need one."""
    if source in PREVIEW_SOURCES:
        return f'assets/previews/{Path(source).name}'
    return source


def home_share_card_alt(locale_fields: dict[str, str]) -> str:
    headline = ' '.join(locale_fields['headline'].splitlines()).rstrip('.')
    return f'{headline}. {locale_fields["preview"]}'


def _home_screenshots(base: Path, language: str) -> dict[str, str]:
    fields = {}
    for role, path in home_screenshot_paths(language).items():
        fields.update(_png_fields(base, role, path))
        webp = Path(path).with_suffix('.webp').as_posix()
        if Path(path).suffix != '.webp' and (base / 'docs' / webp).is_file():
            fields[role + '_source'] = f'<source srcset="{webp}" type="image/webp"/>'
        else:
            fields[role + '_source'] = ''
        if role not in ('hero_light', 'hero_dark'):
            continue
        candidates = []
        for width in HERO_RESPONSIVE_WIDTHS:
            variant = Path(path).with_name(f'{Path(path).stem}-{width}.webp').as_posix()
            if (base / 'docs' / variant).is_file():
                candidates.append(f'{variant} {width}w')
        if (base / 'docs' / webp).is_file():
            candidates.append(f'{webp} {fields[role + "_width"]}w')
        fields[role + '_srcset'] = ', '.join(candidates)
    sizes = '(max-width: 58rem) 100vw, 44rem'
    fields['hero_sizes'] = sizes
    sources = []
    for role, media in (('hero_dark', '(prefers-color-scheme: dark)'), ('hero_light', None)):
        srcset = fields.get(role + '_srcset')
        if not srcset:
            continue
        media_attribute = f' media="{media}"' if media else ''
        width, height = fields[role + '_width'], fields[role + '_height']
        sources.append(
            f'<source srcset="{srcset}" type="image/webp"{media_attribute} sizes="{sizes}" '
            f'width="{width}" height="{height}"/>'
        )
    fields['hero_sources'] = '\n'.join(sources)
    return fields


def _localized_tour_media(language: str) -> dict[str, str]:
    name = DEMOS[language].tour_asset_stem
    return {
        'tour_landscape_mp4': f'videos/{name}.mp4',
        'tour_landscape_poster': f'videos/{name}.webp',
    }


def _home_tour(base: Path, language: str, fields: dict[str, str]) -> dict[str, str]:
    media = TOUR_MEDIA if language == 'en' else _localized_tour_media(language)
    urls = {key: _tour_media_url(base, path) for key, path in media.items()}
    landscape = urls['tour_landscape_mp4']
    poster = urls['tour_landscape_poster']
    sources = [f'<source src="{landscape}" type="video/mp4"/>']
    preload = f'<link rel="preload" as="image" href="{poster}"'
    portrait_attribute = ''
    portrait_share = f'videos/{DEMOS[language].portrait_social_filename}'
    downloads = [(_tour_media_url(base, portrait_share), fields['tour_share_vertical'])]
    if language == 'en':
        portrait = '(orientation: portrait)'
        portrait_poster = urls['tour_portrait_poster']
        sources.insert(0, f'<source src="{urls["tour_portrait_mp4"]}" type="video/mp4" media="{portrait}"/>')
        sources.append(f'<source src="{urls["tour_landscape_webm"]}" type=\'video/webm; codecs="av01.0.08M.08"\'/>')
        preloads = f'{preload} media="(orientation: landscape)"/>'
        portrait_attribute = f' data-portrait-poster="{portrait_poster}"'
        downloads.append((urls['tour_social_horizontal'], fields['tour_share_horizontal']))
    else:
        preloads = f'{preload}/>'
        downloads.append((landscape, fields['tour_share_video']))
    downloads.append((_tour_media_url(base, fields['measurement_image']), fields['tour_share_image']))
    downloads.append((_tour_media_url(base, home_share_card_path(language)), fields['tour_share_card']))
    return {
        'tour_video_url': BASE + media['tour_landscape_mp4'],
        'tour_landscape_poster': poster,
        'tour_preloads': preloads,
        'tour_portrait_attribute': portrait_attribute,
        'tour_sources': '\n'.join(sources),
        'tour_downloads': '\n'.join(f'<a href="{url}" hreflang="{language}" download>{label}</a>'
                                    for url, label in downloads),
    }


def _refresh_article_tour(base: Path, relative: Path, text: str) -> str:
    """Keep article players pinned to reviewed video and poster bytes."""
    if relative in {Path('blog/what-is-lixity.html'), Path('blog/was-ist-lixity-de.html')}:
        language = 'de' if relative.stem.endswith('-de') else 'en'
        media = (f'videos/overview-repetition-{language}.{suffix}' for suffix in ('mp4', 'webp', 'vtt'))
    elif relative in {Path('blog/lixity-093-manuscript-revision.html'),
                      Path('blog/from-counting-to-finding-again.html')}:
        media = (TOUR_MEDIA[field] for field in ('tour_portrait_mp4', 'tour_landscape_mp4',
                                                'tour_landscape_webm', 'tour_landscape_poster'))
    elif relative == Path('blog/vom-zaehlen-zum-wiederfinden-de.html'):
        media = iter(_localized_tour_media('de').values())
    else:
        return text

    for path in media:
        pattern = rf'"\.\./{re.escape(path)}(?:\?v=[a-fA-F0-9]+)?"'
        if re.search(pattern, text):
            text = re.sub(pattern, f'"../{_tour_media_url(base, path)}"', text)
    return text


def _demo_sitemap_entry(path: str, last_reviewed: str, images: tuple[tuple[str, str], ...] = ()) -> str:
    lines = ['  <url>', f'    <loc>{html.escape(BASE + path)}</loc>', f'    <lastmod>{last_reviewed}</lastmod>']
    for image_path, title in images:
        lines.extend((
            '    <image:image>',
            f'      <image:loc>{html.escape(BASE + image_path)}</image:loc>',
            f'      <image:title>{html.escape(title)}</image:title>',
            '    </image:image>',
        ))
    return '\n'.join([*lines, '  </url>'])


def _sync_public_discovery(base: Path, *, check_only: bool) -> list[str]:
    """Keep the analytics allowlists and demo sitemap entries in sync."""
    report_paths = ', '.join(f"'/{demo.report_path}'" for demo in DEMOS.values())
    echo_paths = ', '.join(f"'/{demo.echo_path}'" for demo in DEMOS.values())
    english_demo = DEMOS['en']
    pdf_paths = ', '.join(f"'/{english_demo.directory}/{name}'" for name in DEMO_LAYOUT_PDFS)
    social_paths = ', '.join([f"'/{TOUR_MEDIA['tour_social_horizontal']}'"] +
                             [f"'/videos/{demo.portrait_social_filename}'" for demo in DEMOS.values()])
    sitemap_entries = []
    for demo in DEMOS.values():
        sitemap_entries.append(_demo_sitemap_entry(demo.echo_path, ECHO_REVIEWED))
        sitemap_entries.append(_demo_sitemap_entry(demo.report_path, demo.last_reviewed, demo.sitemap_images))
        publication_date = demo.publication_last_reviewed or demo.last_reviewed
        sitemap_entries.extend(
            _demo_sitemap_entry(path, publication_date)
            for mode in demo.publication_modes for path in demo.publication_paths(mode) if path.endswith('.html')
        )
    sections = (
        ('assets/analytics.js',
         '  // Public media and demo paths (generated)', '  // End public media and demo paths',
         f'  const socialClipPaths = new Set([{social_paths}]);\n'
         f'  const echoPaths = new Set([{echo_paths}]);\n'
         f'  const demoPaths = new Set([{report_paths}]);\n'
         f"  const demoPdfOrigin = '/{english_demo.report_path}';\n"
         f'  const demoPdfPaths = new Set([{pdf_paths}]);'),
        ('sitemap.xml', '  <!-- Public demo pages (generated) -->', '  <!-- End public demo pages -->',
         '\n'.join(sitemap_entries)),
    )
    stale = []
    for relative, start, end, content in sections:
        path = base / 'docs' / relative
        if not path.is_file():
            continue
        original = path.read_text(encoding='utf-8')
        before, _, suffix = original.partition(start)
        _, _, after = suffix.partition(end)
        if original.count(start) != 1 or original.count(end) != 1 or end not in suffix:
            raise ValueError(f'Invalid public demo route section in {relative}')
        updated = f'{before}{start}\n{content}\n{end}{after}'
        if updated != original:
            stale.append(relative)
            if not check_only:
                path.write_text(updated, encoding='utf-8')
    return stale


def render_pages(root: Path | None = None) -> dict[str, str]:
    """Require complete translations rather than silently shipping English fallback."""
    base = ROOT if root is None else root
    return _render_homepages(base, _read_locales(base))


def _practice_lines(source: str | list[int], fields: dict, paragraphs: list[str], lang: str) -> list[str]:
    """Resolve an escaped locale field or one-based plain-text paragraphs."""
    if isinstance(source, str):
        if not fields.get(source, '').strip():
            raise ValueError(f'Missing workshop text {source!r} in {lang}')
        return [fields[source]]
    if isinstance(source, list) and source and all(
        type(n) is int and 1 <= n <= len(paragraphs) for n in source
    ):
        return [html.escape(paragraphs[n - 1]) for n in source]
    raise ValueError(f'Invalid workshop paragraphs {source!r} in {lang}')


def _practice_url(lang: str, anchor: str) -> str:
    interface = WORKSHOP['editions'][lang]['interface']
    return f'{SANDBOX_PAGE}?lang={interface}&amp;practice={lang}-{anchor}'


def _render_homepages(base: Path, dictionaries: dict[str, dict[str, str]]) -> dict[str, str]:
    try:
        from check_release import source_version
    except ModuleNotFoundError:
        from scripts.check_release import source_version

    template = Template((base / 'docs/templates/home.html.template').read_text(encoding="utf-8"))
    header = Template((base / 'docs/templates/site-header.html.template').read_text(encoding='utf-8'))
    back_top = Template((base / 'docs/templates/site-back-top.html.template').read_text(encoding='utf-8'))
    footer = Template((base / 'docs/templates/home-footer.html.template').read_text(encoding="utf-8"))
    german_footer = Template((base / 'docs/templates/home-footer-de.html.template').read_text(encoding="utf-8"))
    operator = Template((base / 'docs/templates/home-operator.html.template').read_text(encoding="utf-8").strip())
    version = source_version(base)
    timelines = {relative: json.loads((base / 'docs' / relative).read_text(encoding='utf-8'))
                 for relative in dict.fromkeys(map(tour_timing_path, LANGUAGES))}
    english_tour = timelines[tour_timing_path('en')]
    english_social_duration = sum(end - start for start, end in english_tour['social_ranges'])
    shared_keys = set(dictionaries['en']) - tour_copy_keys('en', english_tour)
    source_catalog = json.loads((base / 'docs/assets/research/sources.json').read_text(encoding="utf-8"))
    harbour = next(source for source in source_catalog['sources'] if source['id'] == 'hamburg-harbour-1890-1900')
    practice = next((item for item in WORKSHOP['exercises'] if item['id'] == WORKSHOP['homePractice']), None)
    if not practice or practice.get('practice') is not True or practice['kind'] != 'pair':
        raise ValueError('Homepage exercise must be an editable workshop pair')
    results = {}
    for lang, content in dictionaries.items():
        tour = timelines[tour_timing_path(lang)]
        social_duration = english_social_duration if lang == 'en' else LOCALIZED_SOCIAL_DURATION
        if set(content) != shared_keys | tour_copy_keys(lang, tour):
            raise ValueError(f'Incomplete public translation: {lang}')
        if any(not isinstance(value, str) or not value.strip() for value in content.values()):
            raise ValueError(f'Empty public translation: {lang}')
        fields = {
            key: html.escape(value.replace('{version}', version)
                             .replace('{tour_duration}', str(tour['duration']))
                             .replace('{social_duration}', str(social_duration)), quote=True)
            for key, value in content.items()
        }
        fields.update(_home_screenshots(base, lang))
        fields.update(_png_fields(base, 'share', home_share_card_path(lang)))
        fields.update(_home_tour(base, lang, fields))
        fields['tour_cues'] = ''.join(
            f'<li data-start="{scene["start"]}"><time class="tour-cue-time">'
            f'{scene["start"] // 60}:{scene["start"] % 60:02d}</time> '
            f'{fields["tour_" + scene["id"]]}</li>'
            for scene in tour['scenes']
        )
        fields['tour_first_cue'] = fields['tour_' + tour['scenes'][0]['id']]
        headline = ' '.join(content['headline'].splitlines())
        fields['headline'] = html.escape(headline)
        fields['lang'] = lang
        fields['language_name'] = LANGUAGES[lang]
        fields['version'] = version
        fields['canonical'] = page_url(lang)
        fields['share_image_url'] = BASE + fields['share_image']
        fields['share_image_alt'] = html.escape(home_share_card_alt(content), quote=True)
        fields['tour_anchor'] = TOUR_ANCHOR
        fields['tour_share_url'] = tour_share_url(lang)
        fields['home_path'] = home_path(lang)
        fields['site_header'] = _render_header(header, dictionaries, lang)
        fields['back_top'] = _render_back_top(back_top, dictionaries, lang)
        edition = WORKSHOP['editions'][lang]
        interface = edition['interface']
        fields['revision_links'] = '\n'.join(
            f'<a href="guides/{slug}.html" lang="{lang}" hreflang="{lang}">{title}</a>'
            for slug, title in REVISION_GUIDES[lang]
        )
        fields['install_path'] = 'guides/' + edition['install']
        fields['install_language'] = edition['guide_language']
        fields['sandbox_language'] = interface
        demo = DEMOS[lang]
        default_reader = DEMOS[WORKSHOP['readingEdition']]
        reading_copy = demo if 'reader' in demo.publication_modes else default_reader
        fields['research_harbour_path'] = 'assets/research/' + harbour['filename']
        fields['research_harbour_width'] = str(harbour['width'])
        fields['research_harbour_height'] = str(harbour['height'])
        fields['research_harbour_source'] = html.escape(harbour['source_url'], quote=True)
        fields['echo_path'] = demo.echo_path
        # Reuse the workshop's two drafts, including the precise location of the cut.
        recovery = next(((slug, lesson) for slug, lesson in _guide_exercises(base, lang)
                         if lesson['id'] == 'plates'), None)
        if not recovery:
            raise ValueError(f'Missing plates exercise for {lang}')
        slug, lesson = recovery
        if not lesson['a'].startswith(lesson['b'] + '\n\n'):
            raise ValueError(f'Missing final paragraph in the plates exercise for {lang}')
        fields['recover_guide'] = f'guides/{slug}.html#plates'
        fields['recover_title'] = html.escape(lesson['prompt'])
        fields['recover_passage'] = html.escape(lesson['b'])
        fields['recover_sentence'] = html.escape(lesson['a'].removeprefix(lesson['b'] + '\n\n'))
        fields['sandbox_title'] = fields[practice['title']]
        paragraphs = content['echo_draft'].split('\n\n')
        for side in ('first', 'second'):
            fields['practice_' + side] = '<br>'.join(_practice_lines(practice[side], fields, paragraphs, lang))
        fields['sandbox_text'] = fields[practice['prompt']]
        fields['practice_url'] = _practice_url(lang, practice['id'])
        fields['demo_path'] = demo.report_path
        fields['demo_language'] = demo.language
        fields['reading_copy_path'] = reading_copy.publication_paths('reader')[0]
        fields['reading_copy_language'] = reading_copy.language
        fields['audio_example_path'] = default_reader.publication_paths('reader')[0] + '#publication-audio-player'
        fields['dossier_example_path'] = f'{default_reader.directory}/{DOSSIER_PDF}'
        guides = WORKSHOP['guides'][edition['guide_language']]
        for key in ('chapter_review_path', 'comparison_path', 'passage_guide_path', 'evidence_clip_path',
                    'chapter_revision_path'):
            fields[key] = guides[key]
        fields['passage_guide_language'] = fields['evidence_clip_lang'] = fields['chapter_revision_lang'] = edition['guide_language']
        fields['tour_example_path'] = edition['tour'].replace('{report}', demo.report_path)
        fields['first_look_path'] = fields['passage_guide_path'].partition('#')[0]
        fields['scene_path'] = edition['scene'].replace('{report}', demo.report_path)
        if edition['scene_art'] == 'receipt':
            receipt = 'screenshots/dashboard-dossier-receipt.webp'
            fields.update(_png_fields(base, 'scene', receipt))
            mobile = _png_fields(base, 'receipt_mobile', 'screenshots/dashboard-dossier-receipt-mobile.webp')
            fields['scene_source'] = (
                f'<source media="(max-width: 40rem)" srcset="{mobile["receipt_mobile_image"]}" '
                f'width="{mobile["receipt_mobile_width"]}" height="{mobile["receipt_mobile_height"]}"/>'
            )
        else:
            for field in ('image', 'source', 'width', 'height'):
                fields[f'scene_{field}'] = fields[f'measurement_{field}']
        fields['alternates'] = '\n'.join(
            f'<link rel="alternate" hreflang="{code}" href="{page_url(code)}"/>'
            for code in LANGUAGES) + f'\n<link rel="alternate" hreflang="x-default" href="{BASE}"/>'
        fields['og_locales'] = '\n'.join(
            [f'<meta property="og:locale" content="{OG_LOCALES[lang]}"/>']
            + [f'<meta property="og:locale:alternate" content="{locale}"/>'
               for code, locale in OG_LOCALES.items() if code != lang]
        )
        fields['structured'] = json.dumps({
            '@context': 'https://schema.org', '@type': 'SoftwareApplication',
            'name': 'Lixity', 'applicationCategory': 'WritingApplication',
            'operatingSystem': 'Windows, macOS, Linux', 'url': page_url(lang),
            'image': BASE + fields['hero_light_image'],
            'description': content['description'], 'inLanguage': list(LANGUAGES),
            'license': 'https://github.com/mfahsold/lixity/blob/main/LICENSE',
            'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'EUR'},
            'sameAs': [
                'https://github.com/mfahsold/lixity',
                'https://doi.org/10.5281/zenodo.23390297',
                'https://mastodon.social/@lixity',
                'https://bsky.app/profile/lixity.bsky.social',
            ],
            'author': {
                '@type': 'Person',
                'name': 'Matthias Fahsold',
                'url': 'https://github.com/mfahsold',
            },
        }, ensure_ascii=False).replace('<', '\\u003c')
        fields['operator_address'] = operator.substitute(
            country='Deutschland' if lang == 'de' else 'Germany',
            phone_label='Telefon:' if lang == 'de' else 'Phone:',
            email_label='E-Mail:' if lang == 'de' else 'Email:',
        )
        fields['footer'] = (german_footer if lang == 'de' else footer).substitute(fields)
        results[page_path(lang)] = template.substitute(fields)
    return results


def _workshop_sections(
    catalog: dict, lang: str, fields: dict[str, str], paragraphs: list[str], templates: dict[str, Template],
    practices: dict, presets: dict,
) -> dict[str, str]:
    """Resolve localized text keys and one-based source paragraph selections."""
    links, sections = [], []
    preview = {}
    seen: set[str] = set()

    def localized(key: str) -> str:
        if not isinstance(key, str) or not fields.get(key, '').strip():
            raise ValueError(f'Missing workshop text {key!r} in {lang}')
        return fields[key]

    def lines(source: str | list[int]) -> list[str]:
        return _practice_lines(source, fields, paragraphs, lang)

    def render(values: list[str]) -> str:
        return '\n'.join(f'<p class="echo-prose">{value}</p>' for value in values)

    for exercise in catalog['exercises']:
        anchor, kind = exercise['id'], exercise['kind']
        if (not re.fullmatch('[a-z][a-z0-9-]*', anchor) or anchor in seen
                or anchor in {'exercises', 'top', 'content'} or anchor.startswith('echo-')):
            raise ValueError(f'Invalid or duplicate workshop anchor {anchor!r}')
        seen.add(anchor)
        if kind not in templates:
            raise ValueError(f'Unsupported workshop exercise {kind!r}')
        title = localized(exercise['title'])
        navigation = localized(exercise['navigation']) if 'navigation' in exercise else title
        links.append(f'<li><a href="#{anchor}">{navigation}</a></li>')
        values = dict(fields, anchor=anchor, title=title)
        practice = exercise.get('practice', False)
        if type(practice) is not bool or (practice and kind != 'pair'):
            raise ValueError(f'Invalid workshop practice setting for {anchor}')
        if kind == 'pair':
            first, second = lines(exercise['first']), lines(exercise['second'])
            values['practice'] = ''
            if practice:
                key = f'{lang}-{anchor}'
                entry = {'language': lang, 'title': html.unescape(title),
                         'note': html.unescape(localized(exercise['prompt'])),
                         'hint': html.unescape(localized('workshop_hint')),
                         'back': html.unescape(localized('workshop_back')),
                         'href': f'../{DEMOS[lang].echo_path}#exercises'}
                for side, parts in (('a', first), ('b', second)):
                    preset = f'{key}-{side}'
                    if preset in presets or preset in {demo.draft_preset for demo in DEMOS.values()}:
                        raise ValueError(f'Duplicate practice preset {preset}')
                    presets[preset] = html.unescape('\n\n'.join(parts))
                    entry[side] = preset
                    entry[side + 'Label'] = html.unescape(localized('workshop_' + side))
                for metric in ('words', 'sentences'):
                    pattern = html.unescape(localized('workshop_' + metric))
                    if pattern.count('{a}') != 1 or pattern.count('{b}') != 1:
                        raise ValueError(f'Invalid workshop comparison for {metric} in {lang}')
                    entry[metric] = pattern
                if article := exercise.get('articles', {}).get(lang):
                    entry['articleHref'] = '../blog/' + article['path'] + '#compare'
                    entry['articleLabel'] = article['label']
                practices[key] = entry
                url = '../' + _practice_url(lang, anchor)
                values['practice'] = f'<p><a href="{url}">{localized("workshop_edit")}</a></p>'
            values.update(expanded=' open' if anchor == catalog['featured'] else '',
                          first=render(first), second=render(second),
                          reveal=localized(exercise['reveal']), prompt=localized(exercise['prompt']))
            if anchor == catalog['featured']:
                preview = {'featured_anchor': anchor, 'featured_action': values['reveal']}
        sections.append(templates[kind].substitute(values))
    if not preview:
        raise ValueError('Featured workshop exercise must reference a comparison pair')
    if sum(item['kind'] == 'cut' for item in catalog['exercises']) != 1:
        raise ValueError('Expected one interactive cut exercise')
    return {**preview, 'exercise_links': '\n'.join(links), 'exercises': '\n'.join(sections)}


def _sandbox_config(base: Path) -> dict:
    settings = json.loads((base / 'scripts/sandbox.json').read_text(encoding='utf-8'))
    limits = settings['limits']
    for value in (settings['fileLimit'], settings['statusDurationMs'], settings['analysisDelayMs'],
                  *settings['spark'].values()):
        if not isinstance(value, (float, int)) or isinstance(value, bool) or value <= 0:
            raise ValueError('Invalid sandbox display or input limit')
    for key in ('shortMax', 'longMin', 'echoLength', 'echoCount', 'echoLimit', 'stickyPercent', 'stickyWords'):
        if type(limits.get(key)) is not int or limits[key] <= 0:
            raise ValueError(f'Invalid sandbox limit {key}')
    if limits['shortMax'] + 1 >= limits['longMin'] or limits['stickyPercent'] > 100:
        raise ValueError('Invalid sandbox sentence thresholds')
    values = dict(limits, mediumMin=limits['shortMax'] + 1, mediumMax=limits['longMin'] - 1)
    interfaces = settings['translations']
    if interfaces.keys() != {ed['interface'] for ed in WORKSHOP['editions'].values()}:
        raise ValueError('Workshop and sandbox interfaces differ')
    if settings['defaultLanguage'] not in interfaces:
        raise ValueError('Unknown default sandbox language')
    if settings['draftButtons'].keys() != DEMOS.keys() - {'de', 'en'}:
        raise ValueError('Missing or extra sandbox draft button')
    settings['drafts'] = {code: demo.draft_preset for code, demo in DEMOS.items()}
    required_labels = set(interfaces['en'])
    for lang, labels in interfaces.items():
        edition = WORKSHOP['editions'][lang]
        if labels.keys() != required_labels or labels['metricReferences'].keys() != interfaces['en']['metricReferences'].keys():
            raise ValueError(f'Incomplete sandbox labels in {lang}')
        for preset in (labels['receiptOriginal'], labels['receiptRevision']):
            if preset not in settings['presets']:
                raise ValueError(f'Unknown sandbox preset {preset!r}')
            settings['presetLanguages'][preset] = lang
        settings['presetLanguages'][settings['drafts'][lang]] = lang
        labels['receiptGuide'] = home_path(lang, '../') + '#scene' if edition['demo_entry'] == '#scene' else '../' + edition['demo_entry']
        labels['installLanguage'] = edition['guide_language']
        labels['installGuide'] = '../guides/' + edition['install'] + '#desktop'
        for key in ('s', 'm', 'c', 'stickyGuide', 'echoGuide'):
            labels[key] = labels[key].format_map(values)
    return settings


def _render_sandbox(document: str, settings: dict, presets: dict[str, str]) -> str:
    def replace_block(source: str, start: str, end: str, content: str) -> str:
        if source.count(start) != 1 or source.count(end) != 1 or source.index(start) >= source.index(end):
            raise ValueError(f'Invalid sandbox markers for {start}')
        return source.partition(start)[0] + start + '\n' + content + '\n' + end + source.partition(end)[2]

    if settings['presets'].keys() & presets.keys():
        raise ValueError('Workshop draft conflicts with a sandbox preset')
    payload = dict(settings, presets={**settings['presets'], **presets})
    encoded = json.dumps(payload, ensure_ascii=False, indent=2).replace('<', r'\u003c')
    document = replace_block(document, '  // Sandbox catalog (generated)', '  // End sandbox catalog',
                             '  const sandbox = ' + encoded + ';')
    buttons = '\n'.join(
        f'        <button type="button" class="ctl ctl-sm" id="preset-draft-{code}"'
        f' data-preset="{settings["drafts"][code]}" lang="{code}" aria-label="{html.escape(label)}">'
        f'{code.upper()}</button>' for code, label in settings['draftButtons'].items()
    )
    document = replace_block(document, '        <!-- Workshop buttons (generated) -->',
                             '        <!-- End workshop buttons -->', buttons)
    language = re.search(r'<html lang="([^"]+)"', document)
    if not language:
        raise ValueError('Missing sandbox document language')
    labels = settings['translations'][language[1]]
    for element, key in [('leg-s', 's'), ('leg-m', 'm'), ('leg-c', 'c'),
                         ('echo-guide', 'echoGuide'), ('sticky-guide', 'stickyGuide')]:
        value = html.escape(labels[key]) + (' · 0' if element.startswith('leg-') else '')
        document, count = re.subn(f'(?<=id="{element}">)[^<]*', lambda _, text=value: text, document)
        if count != 1:
            raise ValueError(f'Missing sandbox legend {element}')
    return document


def _guide_exercises(base: Path, lang: str):
    """Use the marked opening passage as the source for both workspace drafts."""
    for slug, title in REVISION_GUIDES[lang]:
        page = (base / 'docs/guides' / f'{slug}.html').read_text(encoding='utf-8')
        match = re.search(
            r'<h2>([^<]+)</h2>\s*<blockquote id="([a-z]+)" data-drafts="(cut|pair|reverse)">'
            r'<p>([^<]+)</p><p>([^<]+)</p></blockquote>', page,
        )
        if not match:
            raise ValueError(f'Invalid workshop passage in {slug}')
        prompt, key, mode, first, second = map(html.unescape, match.groups())
        if mode == 'pair':
            if not first.startswith('A · ') or not second.startswith('B · '):
                raise ValueError(f'Missing draft labels in {slug}')
            a, b = first[4:], second[4:]
        else:
            a = first + '\n\n' + second
            b = first if mode == 'cut' else second + '\n\n' + first
        yield slug, {'id': key, 'title': title, 'a': a, 'b': b, 'prompt': prompt}


def _echo_pages(base: Path, locales: dict[str, dict[str, str]], *,
                workspace: dict | None = None) -> dict[str, str]:
    """Build the reading exercise and the sandbox presets from one reviewed draft."""
    def template(name: str) -> Template:
        return Template((base / 'docs/templates' / f'{name}.html.template').read_text(encoding='utf-8'))

    page = template('word-echo')
    templates = {kind: template('workshop-' + kind) for kind in ('cut', 'pair')}
    if WORKSHOP['editions'].keys() != DEMOS.keys():
        raise ValueError('Workshop editions must match the published demos')
    settings = _sandbox_config(base)
    rules = WORKSHOP['excerpt']
    header, footer, back = (template(name) for name in ('site-header', 'site-footer', 'site-back-top'))
    pages = {}
    alternates = '\n'.join(
        f'<link rel="alternate" hreflang="{code}" href="{BASE}{demo.echo_path}"/>'
        for code, demo in DEMOS.items()
    )
    presets = {}
    settings['practices'] = {}
    for lang, demo in DEMOS.items():
        path = Path(demo.echo_path)
        content = locales[lang]
        fields = {key: html.escape(value) for key, value in content.items()}
        fields['echo_rule'] = fields['echo_rule'].format_map(settings['limits'])
        presets[demo.draft_preset] = content['echo_draft']
        paragraphs = content['echo_draft'].split('\n\n')
        if not 0 < rules['paragraphs'] <= len(paragraphs):
            raise ValueError(f'Invalid workshop excerpt length in {lang}')
        excerpt = '\n\n'.join(paragraphs[:rules['paragraphs']])
        sentence = content['echo_sentence']
        pattern = re.compile(r'\b' + re.escape(content['echo_word']) + r'\b')
        shorter = excerpt.replace(sentence, content['echo_cut'])
        if (excerpt.count(sentence) != 1 or len(pattern.findall(excerpt)) != rules['original']
                or len(pattern.findall(shorter)) != rules['shorter']):
            raise ValueError(f'Check the configured echo occurrences and the single cut in {lang}')

        def prose(text: str, word: re.Pattern[str] = pattern) -> str:
            return '\n'.join(
                '<p class="echo-prose">' + word.sub(r'<span class="echo-word">\g<0></span>', html.escape(part)) + '</p>'
                for part in text.split('\n\n')
            )

        edition = WORKSHOP['editions'][lang]
        interface = edition['interface']
        fields.update(_png_fields(base, 'share', home_share_card_path(lang)))
        fields.update(
            lang=lang, home=home_path(lang, "../"), canonical=BASE + demo.echo_path, alternates=alternates,
            share_image_url=BASE + fields['share_image'], share_image_alt=html.escape(home_share_card_alt(content)),
            header=_render_header(header, locales, lang, path),
            footer=_render_footer(footer, locales, lang, path),
            back_top=_render_back_top(back, locales, lang, path),
            languages='\n'.join(
                f'<a lang="{code}" hreflang="{code}" href="{Path(other.echo_path).name}">{LANGUAGES[code]}</a>'
                for code, other in DEMOS.items() if code != lang
            ),
            original=prose(excerpt), shorter=prose(shorter), preset=demo.draft_preset,
            interface=interface, demo_path=demo.report_path,
            install_path=edition['install'], install_language=edition['guide_language'],
        )
        fields['markdown'] = path.name + '.md'
        fields['structured'] = json.dumps({
            '@context': 'https://schema.org', '@type': 'TechArticle', 'inLanguage': lang,
            'headline': content['echo_link'], 'dateModified': ECHO_REVIEWED,
            'mainEntityOfPage': fields['canonical'], 'url': fields['canonical'],
            'image': {'@type': 'ImageObject', 'url': fields['share_image_url'],
                      'width': int(fields['share_width']), 'height': int(fields['share_height'])},
        }, ensure_ascii=False).replace('<', r'\u003c')
        fields.update(_workshop_sections(WORKSHOP, lang, fields, paragraphs, templates, settings['practices'], presets))
        pages[demo.echo_path] = page.substitute(fields)
        if workspace is not None:
            exercises = []
            for item in WORKSHOP["exercises"]:
                if item["kind"] == "cut":
                    a, b = excerpt, shorter
                    prompt = f'{content["echo_lead"]} {content["echo_reading"]}'
                else:
                    a, b = (
                        html.unescape("\n\n".join(_practice_lines(item[side], fields, paragraphs, lang)))
                        for side in ("first", "second")
                    )
                    prompt = content[item["prompt"]]
                lesson = {"id": item["id"], "title": content[item["title"]], "a": a, "b": b, "prompt": prompt}
                if "navigation" in item:
                    lesson["navigation"] = content[item["navigation"]]
                exercises.append(lesson)
            exercises.insert(1, {"id": "own", "title": content["workshop_own"], "a": "", "b": "",
                                 "prompt": content["workshop_paste"]})
            exercises.extend(lesson for _, lesson in _guide_exercises(base, lang))
            if len({item['id'] for item in exercises}) != len(exercises):
                raise ValueError(f'Duplicate workshop exercise in {lang}')
            workspace[lang] = {
                "exercises": exercises,
                **{key: content[key] for key in (
                    "echo_link", "echo_choose", "echo_saved", "echo_marks", "echo_word", "workshop_picker",
                    "workshop_hint", "workshop_words", "workshop_sentences", "workshop_independent",
                )},
            }

    sandbox = (base / 'docs' / SANDBOX_PAGE).read_text(encoding='utf-8')
    pages[str(SANDBOX_PAGE)] = _render_sandbox(sandbox, settings, presets)
    return pages


def build(*, check_only: bool = False, root: Path | None = None) -> list[str]:
    """Render localized homepages, shared navigation, film and download links."""
    try:
        from desktop_downloads import build as build_downloads
    except ModuleNotFoundError:
        from scripts.desktop_downloads import build as build_downloads

    base = ROOT if root is None else root
    locales = _read_locales(base)
    stale: list[str] = []
    pages = _render_homepages(base, locales)
    workspace: dict = {}
    pages.update(_echo_pages(base, locales, workspace=workspace))
    catalog = base / "src/lixity/ui/assets/workshop.json"
    if catalog.parent.is_dir():
        payload = json.dumps(workspace, ensure_ascii=False, indent=2) + "\n"
        if not catalog.exists() or catalog.read_text(encoding="utf-8") != payload:
            stale.append(str(catalog.relative_to(base)))
            if not check_only:
                catalog.write_text(payload, encoding="utf-8")
    for name, text in pages.items():
        target = base / 'docs' / name
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if current != text:
            stale.append(name)
            if not check_only:
                target.write_text(text, encoding="utf-8")
    stale.extend(_sync_site_components(base, locales, check_only=check_only))
    stale.extend(_sync_public_discovery(base, check_only=check_only))
    stale.extend(build_downloads(check_only=check_only, root=base))
    return stale


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    stale = build(check_only=args.check)
    if args.check and stale:
        print('Stale public pages; run make docs-sync: ' + ', '.join(stale))
        return 1
    print('Public introductions: seven complete languages.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
