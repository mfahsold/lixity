#!/usr/bin/env python3
"""Build localized homepages and synchronize the public site header."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import struct
from pathlib import Path
from string import Template

try:
    from public_demos import DEMO_LAYOUT_PDFS, DEMOS, DOSSIER_PDF
    from public_documents import iter_public_documents
except ModuleNotFoundError:
    from scripts.public_demos import DEMO_LAYOUT_PDFS, DEMOS, DOSSIER_PDF
    from scripts.public_documents import iter_public_documents

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {code: demo.language_name for code, demo in DEMOS.items()}
OG_LOCALES = {code: demo.open_graph_locale for code, demo in DEMOS.items()}
BASE = 'https://lixity.de/'
TOUR_MEDIA = {
    'tour_landscape_mp4': 'videos/product-tour.mp4',
    'tour_landscape_webm': 'videos/product-tour.webm',
    'tour_landscape_poster': 'videos/product-tour.webp',
    'tour_portrait_mp4': 'videos/product-tour-portrait.mp4',
    'tour_portrait_poster': 'videos/product-tour-portrait.png',
    'tour_social_horizontal': 'videos/social-hook-16x9.mp4',
    'tour_social_vertical': 'videos/social-hook-9x16.mp4',
}
HEADER_START = '<!-- site-header -->'
HEADER_END = '<!-- /site-header -->'
SANDBOX_PAGE = Path('sandbox/index.html')


def page_path(language: str) -> str:
    return 'index.html' if language == 'en' else f'index-{language}.html'


def page_url(language: str) -> str:
    return BASE if language == 'en' else BASE + page_path(language)


def _read_locales(base: Path) -> dict[str, dict[str, str]]:
    return {lang: json.loads((base / f'docs/locales/{lang}.json').read_text(encoding='utf-8'))
            for lang in LANGUAGES}


def _home_path(lang: str, prefix: str = '') -> str:
    return (prefix or './') if lang == 'en' else prefix + page_path(lang)


def _navigation(lang: str, content: dict[str, str], prefix: str) -> dict[str, tuple[str, str, str]]:
    home = _home_path(lang, prefix) if prefix else ''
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
        current = ' aria-current="page"' if key == 'nav-articles' and path == Path('blog/index.html') else ''
        links.append(f'<a href="{href}" hreflang="{target_lang}" id="{key}"{current}>{html.escape(label)}</a>')

    language_control = ''
    brand_attributes = ''
    sandbox_navigation = ''
    if path is None:
        brand_attributes = ' aria-current="page"'
        choices = '\n'.join(
            f'<a href="{page_path(code)}" lang="{code}" hreflang="{code}"'
            + (' aria-current="page"' if code == lang else '') + f'>{name}</a>'
            for code, name in LANGUAGES.items()
        )
        language_control = (
            f'<details class="language-picker"><summary>{LANGUAGES[lang]}</summary>'
            f'<nav aria-label="{html.escape(locales[lang]["language"])}">{choices}</nav></details>\n'
        )
    elif path == SANDBOX_PAGE:
        brand_attributes = ' id="home-link"'
        language_control = (
            '<button class="ctl" id="lang-toggle" type="button" lang="en" '
            'aria-label="Switch to English" hidden>EN</button>\n'
        )
        translations = {code: _navigation(code, locales[code], prefix) for code in ('de', 'en')}
        data = json.dumps(translations, ensure_ascii=False).replace('<', '\\u003c')
        sandbox_navigation = f'\n<script type="application/json" id="sandbox-navigation">{data}</script>'
    return template.substitute(
        prefix=prefix, home=_home_path(lang, prefix), brand_attributes=brand_attributes,
        links='\n'.join(links), language_control=language_control,
    ).strip() + sandbox_navigation


def _sync_site_headers(base: Path, *, check_only: bool) -> list[str]:
    """Refresh opt-in blocks outside the generated homepages."""
    source = base / 'docs'
    template = Template((source / 'templates/site-header.html.template').read_text(encoding='utf-8'))
    locales = _read_locales(base)
    stale = []
    for path in iter_public_documents(source, suffixes={'.html'}):
        relative = path.relative_to(source)
        if relative.parts[0] not in {'guides', 'blog', 'sandbox'}:
            continue
        original = path.read_text(encoding='utf-8')
        if HEADER_START not in original and HEADER_END not in original:
            continue
        lang = re.search(r'<html\b[^>]*\blang="([a-z]+)"', original)
        before, _, block = original.partition(HEADER_START)
        _, end, after = block.partition(HEADER_END)
        if not (lang and lang[1] in locales and end and original.count(HEADER_START) == original.count(HEADER_END) == 1):
            raise ValueError(f'Invalid shared site header in {relative}')
        header = _render_header(template, locales, lang[1], relative)
        updated = f'{before}{HEADER_START}\n{header}\n{HEADER_END}{after}'
        if updated != original:
            stale.append(relative.as_posix())
            if not check_only:
                path.write_text(updated, encoding='utf-8')
    return stale


def _tour_media_url(base: Path, path: str) -> str:
    fingerprint = hashlib.sha256((base / 'docs' / path).read_bytes()).hexdigest()[:12]
    return f'{path}?v={fingerprint}'


def _sync_article_tour(base: Path, *, check_only: bool) -> list[str]:
    """Use the current shared film in the release article's existing player."""
    relative = 'blog/lixity-093-manuscript-revision.html'
    article = base / 'docs' / relative
    if not article.is_file():
        return []

    original = article.read_text(encoding='utf-8')
    updated = original
    for path in (TOUR_MEDIA[field] for field in ('tour_portrait_mp4', 'tour_landscape_mp4',
                                                'tour_landscape_webm', 'tour_landscape_poster')):
        updated = re.sub(rf'"\.\./{re.escape(path)}(?:\?v=[a-fA-F0-9]+)?"',
                         f'"../{_tour_media_url(base, path)}"', updated)
    if updated == original:
        return []
    if not check_only:
        article.write_text(updated, encoding='utf-8')
    return [relative]


def _sync_demo_discovery(base: Path, *, check_only: bool) -> list[str]:
    """Keep the analytics allowlist and the localized sitemap block in sync."""
    report_paths = ', '.join(f"'/{demo.report_path}'" for demo in DEMOS.values())
    english_demo = DEMOS['en']
    pdf_paths = ', '.join(f"'/{english_demo.directory}/{name}'" for name in DEMO_LAYOUT_PDFS)
    sitemap_entries = '\n'.join(
        f'  <url>\n    <loc>{BASE}{demo.report_path}</loc>\n    <lastmod>{demo.last_reviewed}</lastmod>\n  </url>'
        for demo in DEMOS.values() if not demo.publication_modes
    )
    sections = (
        ('assets/analytics.js', '  // Public demo paths (generated)', '  // End public demo paths',
         f'  const demoPaths = new Set([{report_paths}]);\n'
         f"  const demoPdfOrigin = '/{english_demo.report_path}';\n"
         f'  const demoPdfPaths = new Set([{pdf_paths}]);'),
        ('sitemap.xml', '  <!-- Localized demo reports (generated) -->', '  <!-- End localized demo reports -->',
         sitemap_entries),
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

    try:
        from check_release import source_version
    except ModuleNotFoundError:
        from scripts.check_release import source_version

    base = ROOT if root is None else root
    dictionaries = _read_locales(base)
    tour = json.loads((base / 'docs/videos/product-tour-timing.json').read_text(encoding='utf-8'))
    social_duration = sum(end - start for start, end in tour['social_ranges'])
    tour_urls = {field: _tour_media_url(base, path) for field, path in TOUR_MEDIA.items()}
    share_image = 'screenshots/dashboard-measurement-focus.png'
    tour_urls['tour_share_image_url'] = (
        _tour_media_url(base, share_image) if (base / 'docs' / share_image).is_file() else share_image
    )
    template = Template((base / 'docs/templates/home.html.template').read_text(encoding="utf-8"))
    header = Template((base / 'docs/templates/site-header.html.template').read_text(encoding='utf-8'))
    footer = Template((base / 'docs/templates/home-footer.html.template').read_text(encoding="utf-8"))
    german_footer = Template((base / 'docs/templates/home-footer-de.html.template').read_text(encoding="utf-8"))
    operator = Template((base / 'docs/templates/home-operator.html.template').read_text(encoding="utf-8").strip())
    version = source_version(base)
    preview_image = base / 'docs/screenshots/dashboard-light.png'
    image_width, image_height = struct.unpack('>II', preview_image.read_bytes()[16:24])
    results = {}
    for lang, content in dictionaries.items():
        if set(content) != set(dictionaries['en']):
            raise ValueError(f'Incomplete public translation: {lang}')
        if any(not isinstance(value, str) or not value.strip() for value in content.values()):
            raise ValueError(f'Empty public translation: {lang}')
        fields = {
            key: html.escape(value.replace('{version}', version)
                             .replace('{tour_duration}', str(tour['duration']))
                             .replace('{social_duration}', str(social_duration)), quote=True)
            for key, value in content.items()
        }
        fields.update(tour_urls)
        fields['tour_cues'] = ''.join(
            f'<li data-start="{scene["start"]}"><time class="tour-cue-time">'
            f'{scene["start"] // 60}:{scene["start"] % 60:02d}</time> '
            f'{fields["tour_" + scene["id"]]}</li>'
            for scene in tour['scenes']
        )
        fields['headline'] = html.escape(' '.join(content['headline'].splitlines()))
        fields['lang'] = lang
        fields['language_name'] = LANGUAGES[lang]
        fields['version'] = version
        fields['image_width'] = str(image_width)
        fields['image_height'] = str(image_height)
        fields['canonical'] = page_url(lang)
        fields['home_path'] = _home_path(lang)
        fields['site_header'] = _render_header(header, dictionaries, lang)
        fields['install_path'] = 'guides/installation-de.html' if lang == 'de' else 'guides/installation.html'
        fields['install_language'] = 'de' if lang == 'de' else 'en'
        fields['sandbox_language'] = 'de' if lang == 'de' else 'en'
        demo = DEMOS[lang]
        reading_copy = demo if 'reader' in demo.publication_modes else DEMOS['en']
        fields['demo_path'] = demo.report_path
        fields['demo_language'] = demo.language
        fields['reading_copy_path'] = reading_copy.publication_paths('reader')[0]
        fields['reading_copy_language'] = reading_copy.language
        fields['audio_example_path'] = DEMOS['en'].publication_paths('reader')[0] + '#publication-audio-player'
        fields['dossier_example_path'] = f'{DEMOS["en"].directory}/{DOSSIER_PDF}'
        fields['comparison_path'] = (
            'guides/manuskriptanalyse-werkzeuge.html' if lang == 'de'
            else 'guides/manuscript-analysis-tools.html'
        )
        fields['passage_guide_language'], fields['passage_guide_path'] = (
            ('de', 'guides/first-look-de.html#beleg') if lang == 'de'
            else ('en', 'guides/first-look.html#passage')
        )
        fields['first_look_path'] = fields['passage_guide_path'].partition('#')[0]
        fields['rhythm_guide_path'] = (
            'guides/first-look-de.html#vergleichen' if lang == 'de' else 'guides/first-look.html#contrast'
        )
        fields['evidence_clip_lang'], fields['evidence_clip_path'] = (
            ('de', 'blog/warehouse-4-dossier-pruefung-de.html#belegfilm') if lang == 'de'
            else ('en', 'guides/first-look.html#decision')
        )
        fields['chapter_revision_lang'], fields['chapter_revision_path'] = (
            ('de', 'blog/warehouse-4-dossier-pruefung-de.html#vorher-nachher') if lang == 'de'
            else ('en', 'blog/lixity-093-manuscript-revision.html#try-the-swap')
        )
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
            'image': f'{BASE}screenshots/dashboard-light.png',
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


def build(*, check_only: bool = False, root: Path | None = None) -> list[str]:
    """Render localized homepages, shared navigation, film and download links."""
    try:
        from desktop_downloads import build as build_downloads
    except ModuleNotFoundError:
        from scripts.desktop_downloads import build as build_downloads

    base = ROOT if root is None else root
    stale: list[str] = []
    for name, text in render_pages(base).items():
        target = base / 'docs' / name
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if current != text:
            stale.append(name)
            if not check_only:
                target.write_text(text, encoding="utf-8")
    stale.extend(_sync_site_headers(base, check_only=check_only))
    stale.extend(_sync_article_tour(base, check_only=check_only))
    stale.extend(_sync_demo_discovery(base, check_only=check_only))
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
