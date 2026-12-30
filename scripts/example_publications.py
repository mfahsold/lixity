"""Reviewed Pages wrappers around ordinary project exports.

Project creation and screenshot HTTP fixtures belong to separate modules. Only
reviewed synthetic manuscript bytes may enter these public project examples.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path, PurePosixPath
from uuid import uuid4

from lixity import __version__
from lixity.site_contracts import SiteManifest
from lixity.site_export import SiteBundle, prepare_site
from lixity.ui.asset_bundle import (
    DIAGRAM_LIBRARY_FILE,
    MAP_LIBRARY_FILE,
    PUBLICATION_SCRIPTS,
    PUBLICATION_STYLES,
    REPORT_STYLES,
    TELEPROMPTER_SCRIPTS,
    WORKSPACE_SCRIPTS,
    WORKSPACE_STYLES,
    bundle_assets,
)
from lixity.ui.components import FAVICON_DATA_URI, modal_footer, script_json
from scripts.build_demo_audio import read_reviewed_recording
from scripts.build_public_site import (
    PREVIEW_BYTE_LIMIT,
    home_path,
    home_share_card_alt,
    home_share_card_path,
    preview_path,
)
from scripts.example_project import (
    DEMO_MANUSCRIPT,
    DEMO_MANUSCRIPT_DE,
    localized_demo_copy,
    manuscript_title,
    reviewed_visual_sources,
)
from scripts.public_demos import (
    DEMO_ENTRY_CHAPTER,
    DEMO_SETTINGS,
    DEMOS,
    DOSSIER_PDF,
    SHARED_DEMO_ASSETS,
    SHARED_DEMO_MEDIA,
    WORKSHOP,
    PublicDemo,
)

ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = ROOT
SITE = "https://lixity.de"
OG_IMAGE_ALT = "Lixity continuous manuscript reader with chapter navigation and contextual tools"
LICENSE_URL = "https://github.com/mfahsold/lixity/blob/main/LICENSE"
DEMO_DOSSIER_PDF = DOSSIER_PDF


def _finalize(report: str) -> str:
    # Snapshot keys are offline lookups. Keep them out of the public URL space
    # while preserving the original keys when the reader parses the JSON.
    before, marker, rest = report.partition('id="lixity-site-data">')
    if marker:
        data, end, after = rest.partition("</script>")
        _require(bool(end), "Unterminated demo snapshot")
        report = before + marker + data.replace('"/api/', r'"\u002fapi/') + end + after
    return "\n".join(line.rstrip() for line in report.splitlines()) + "\n"


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def _demo_home(document: str, demo: PublicDemo) -> str:
    """Keep the public exit reachable when the navigation rail scrolls away."""
    translations = json.loads((ROOT / "scripts/sandbox.json").read_text(encoding="utf-8"))["translations"]
    label = html.escape(f'Lixity · {translations[demo.language]["homeLabel"]}')
    prefix = "../" * len(PurePosixPath(demo.directory).parts)
    attrs = f'data-demo-home href="{home_path(demo.language, prefix)}" aria-label="{label}" title="{label}"'
    icon = f'<img src="{FAVICON_DATA_URI}" width="20" height="20" alt=""/>'
    brand = f'{icon}<span aria-hidden="true">Lixity</span>'
    document = _replace_once(
        document, f'<span class="product-name" role="img" aria-label="Lixity">{brand}</span>',
        f'<a class="product-name" {attrs}>{brand}</a>', "public workspace brand",
    )
    toolbar = '<div class="manuscript-reader-controls" id="manuscript-reader-controls" hidden>'
    return _replace_once(
        document, toolbar, toolbar + f'<a class="demo-reader-home" {attrs}>{icon}</a>', "public reader controls",
    )


def _demo_entry(document: str) -> str:
    """Open the public example in its annotated manuscript on a bare URL."""
    body = '<body id="top" class="lixity-workspace has-reading"'
    _require(document.count(body) == 1, "the demo entry requires one manuscript workspace")
    chapter = f"ch-{DEMO_ENTRY_CHAPTER}"
    _require(document.count(f'id="{chapter}"') == 1, f"the demo entry requires chapter {DEMO_ENTRY_CHAPTER}")
    document = document.replace(body, body + f' data-demo-entry="{chapter}"', 1)
    # Keep the sticky toolbar stable when the counter switches between a
    # specific paragraph and the total number of marked paragraphs.
    styles = (
        '<style>\n'
        'a.product-name[data-demo-home] { min-block-size: 44px; min-inline-size: 24px; }\n'
        '.demo-reader-home { display: none; }\n'
        '@media screen and (max-width: 1099px) {\n'
        '  .demo-reader-home { display: inline-grid; place-items: center; inline-size: 36px; align-self: stretch; min-block-size: 36px; }\n'
        '}\n'
        '@media (max-width: 30rem) {\n'
        '  [data-demo-entry] .reader-chapter select { padding-inline-start: .25rem; }\n'
        '  [data-demo-entry] .reader-analysis-controls .reader-outlier-navigation {\n'
        '    inline-size: min(100%, 17rem);\n'
        '  }\n'
        '  [data-demo-entry] .reader-outlier-navigation output {\n'
        '    flex: 1 1 auto; min-inline-size: 0; overflow-wrap: anywhere;\n'
        '  }\n'
        '}</style>'
    )
    return document.replace("</head>", styles + "</head>", 1)


def _analytics_endpoint(root: Path) -> str | None:
    """Derive the demo's narrow image policy from its reviewed public config."""
    try:
        config = json.loads((root / "docs/assets/analytics.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if not isinstance(config, dict) or "site_code" not in config:
        raise ValueError("Public analytics configuration must declare site_code")
    code = config["site_code"]
    if code is None:
        return None
    if not isinstance(code, str) or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", code):
        raise ValueError("Public analytics site_code must be a hosted GoatCounter subdomain")
    return f"https://{code}.goatcounter.com/count"


def _demo_asset_prefix(directory: str) -> str:
    """Relative URL prefix from a demo directory to the shared docs/demo/assets/ tree."""
    parts = PurePosixPath(directory).parts
    _require(bool(parts) and parts[0] == "demo", f"Expected a demo directory, got {directory!r}")
    return ("../" * (len(parts) - 1)) + "assets/"


def _asset_bytes(files: tuple[str, ...]) -> bytes:
    return (bundle_assets(files).rstrip("\n") + "\n").encode("utf-8")


def _replace_once(document: str, target: str, replacement: str, label: str) -> str:
    _require(document.count(target) == 1, f"Expected exactly one {label} block to externalize")
    return document.replace(target, replacement, 1)


def _allow_external_styles(document: str) -> str:
    return _replace_once(
        document,
        "style-src 'unsafe-inline';",
        "style-src 'self' 'unsafe-inline';",
        "inline-only style-src policy",
    )


def _externalize_report_assets(document: str, demo: PublicDemo) -> tuple[str, dict[str, bytes]]:
    """Replace duplicated workspace CSS, JS and optional library payloads with shared relative links."""
    prefix = _demo_asset_prefix(demo.directory)
    css_text = bundle_assets(WORKSPACE_STYLES)
    js_text = bundle_assets(WORKSPACE_SCRIPTS)
    mermaid_text = bundle_assets((DIAGRAM_LIBRARY_FILE,))
    leaflet_text = bundle_assets((MAP_LIBRARY_FILE,))
    teleprompter_text = bundle_assets(TELEPROMPTER_SCRIPTS)
    document = _replace_once(
        document,
        f"<style>{css_text}</style>",
        f'<link rel="stylesheet" href="{prefix}report.css"/>',
        "workspace stylesheet",
    )
    document = _replace_once(
        document,
        '<script type="application/json" id="research-diagram-library">'
        + script_json(mermaid_text) + "</script>",
        f'<script type="application/json" id="research-diagram-library" data-src="{prefix}mermaid.js"></script>',
        "inline diagram library",
    )
    document = _replace_once(
        document,
        '<script type="application/json" id="dossier-map-library">'
        + script_json(leaflet_text) + "</script>",
        f'<script type="application/json" id="dossier-map-library" data-src="{prefix}leaflet.js"></script>',
        "inline map library",
    )
    document = _replace_once(
        document,
        '<script type="application/json" id="lixity-teleprompter-library">'
        + script_json(teleprompter_text) + "</script>",
        f'<script type="application/json" id="lixity-teleprompter-library" data-src="{prefix}teleprompter.js"></script>',
        "inline teleprompter library",
    )
    document = _replace_once(
        document,
        f"<script>{js_text}</script>",
        f'<script src="{prefix}report.js"></script>',
        "workspace script bundle",
    )
    return document, {
        "assets/report.css": (css_text.rstrip("\n") + "\n").encode("utf-8"),
        "assets/mermaid.js": (mermaid_text.rstrip("\n") + "\n").encode("utf-8"),
        "assets/leaflet.js": (leaflet_text.rstrip("\n") + "\n").encode("utf-8"),
        "assets/teleprompter.js": (teleprompter_text.rstrip("\n") + "\n").encode("utf-8"),
        "assets/report.js": (js_text.rstrip("\n") + "\n").encode("utf-8"),
    }


def _externalize_publication_assets(
    document: str, directory: str, *, include_audio: bool,
) -> tuple[str, dict[str, bytes]]:
    """Replace duplicated reader/companion CSS and JS payloads with shared relative links."""
    prefix = _demo_asset_prefix(directory)
    css_files = PUBLICATION_STYLES + (("speech-player.css",) if include_audio else ())
    js_files = PUBLICATION_SCRIPTS + (("speech-player.js", "reader-audio.js") if include_audio else ())
    style_links = f'<link rel="stylesheet" href="{prefix}publication.css"/>'
    script_tags = f'<script src="{prefix}publication.js"></script>'
    shared: dict[str, bytes] = {
        "assets/publication.css": _asset_bytes(PUBLICATION_STYLES),
        "assets/publication.js": _asset_bytes(PUBLICATION_SCRIPTS),
    }
    if include_audio:
        style_links += f'<link rel="stylesheet" href="{prefix}speech-player.css"/>'
        script_tags += f'<script src="{prefix}reader-audio.js"></script>'
        shared["assets/speech-player.css"] = _asset_bytes(("speech-player.css",))
        shared["assets/reader-audio.js"] = _asset_bytes(("speech-player.js", "reader-audio.js"))
    document = _allow_external_styles(document)
    document = _replace_once(document, f"<style>{bundle_assets(css_files)}</style>", style_links, "publication stylesheet")
    map_tag = '<script type="application/json" id="dossier-map-library">' + script_json(bundle_assets((MAP_LIBRARY_FILE,))) + "</script>"
    if map_tag in document:
        document = _replace_once(
            document,
            map_tag,
            f'<script type="application/json" id="dossier-map-library" data-src="{prefix}leaflet.js"></script>',
            "inline publication map library",
        )
        shared["assets/leaflet.js"] = _asset_bytes((MAP_LIBRARY_FILE,))
    document = _replace_once(document, f"<script>{bundle_assets(js_files)}</script>", script_tags, "publication script")
    return document, shared


def _externalize_analysis_assets(document: str, directory: str) -> tuple[str, dict[str, bytes]]:
    """Replace duplicated reader-analysis CSS with a shared relative stylesheet link."""
    prefix = _demo_asset_prefix(directory)
    document = _allow_external_styles(document)
    document = _replace_once(
        document,
        f"<style>{bundle_assets(REPORT_STYLES)}\n",
        f'<link rel="stylesheet" href="{prefix}analysis.css"/><style>',
        "reader analysis stylesheet",
    )
    return document, {"assets/analysis.css": _asset_bytes(REPORT_STYLES)}


def _write_atomic(target: Path, content: bytes) -> None:
    if target.is_file() and target.read_bytes() == content:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.{uuid4().hex}.tmp")
    try:
        tmp.write_bytes(content)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def _write_shared_assets(demo_root: Path, shared_assets: dict[str, bytes]) -> None:
    """Materialize deduplicated demo CSS/JS/diagram bundles once under docs/demo/assets/."""
    for name, content in shared_assets.items():
        _require(name in SHARED_DEMO_ASSETS, f"Unregistered shared demo asset: {name}")
        _write_atomic(demo_root / name, content)


def _demo_routes(document: str, demo: PublicDemo, project: Path, text: str) -> str:
    """Place localized routes next to the standard project controls."""
    from lixity.config import read_explicit_project_config, resolve_thresholds
    from lixity.pipeline import profile_document, resolve_document_config
    from lixity.ui.components import details_start

    language = demo.language
    copy = json.loads((ROOT / "docs/locales" / f"{language}.json").read_text(encoding="utf-8"))
    heading = copy["route_heading"]
    edition = WORKSHOP["editions"][language]
    copy.update(edition.get("labels", {}))
    settings = read_explicit_project_config(project)
    config, _ = resolve_document_config(text, language, project_config=settings)
    paragraphs, _ = profile_document(text, config, resolve_thresholds(project_config=settings))

    def passage(quote: str) -> str:
        matches = [f"#p-{i}" for i, paragraph in enumerate(paragraphs) if quote in paragraph.text]
        if len(matches) != 1 or f'id="{matches[0][1:]}"' not in document:
            raise ValueError(f"{language}: cannot identify the demo passage {quote!r}")
        return matches[0]

    prefix = "../" * len(PurePosixPath(demo.directory).parts)
    routes = []
    for route in WORKSHOP["routes"]:
        target = route["target"]
        if target == "workshop":
            href = "#workshop"
        elif target == "passages":
            routes.extend((passage(extra["quote"]), copy[extra["label"]])
                          for extra in edition.get("before_correction", []))
            href = passage(edition.get("correction") or localized_demo_copy(language)["anchor"])
        elif target == "fragment":
            href = "#" + route["path"]
        else:
            if not demo.publication_modes:
                continue
            href = (prefix if target == "site" else "") + route["path"].replace("{language}", language)
        routes.append((href, copy[route["label"]]))
    items = "".join(
        f'<li><a href="{html.escape(href, quote=True)}">{html.escape(label)}</a></li>'
        for href, label in routes
    )
    navigation = (details_start(html.escape(heading), element_id="demo-routes")
                  + f'<nav aria-label="{html.escape(heading, quote=True)}"><ul>{items}</ul></nav></details>')
    rail_footer = '<p class="workspace-product-details">'
    return _replace_once(document, rail_footer, navigation + rail_footer, "demo route disclosure")


def _publication_navigation(document: str, title: str, demo: PublicDemo, current: str) -> str:
    german = demo.language == "de"
    guide = "first-look-de" if german else "first-look"
    install = "installation-de" if german else "installation"
    root = "../" * (len(PurePosixPath(demo.directory).parts) + 1)
    labels = ("Arbeitsbereich", "Lesefassung", "Begleitheft", "Rundgang", "App installieren") if german else (
        "Author workspace", "Read with context", "Companion only", "Short tour", "Install app",
    )
    links = tuple(zip(("../report.html", "../reader/", "../companion/",
                       f"{root}guides/{guide}.html", f"{root}guides/{install}.html"), labels, strict=True))
    return _site_navigation(
        document, title, links=links, current=f"../{current}/" if current != "analysis" else None,
        navigation_label="Beispielansichten" if german else "Example views",
        back_to_top="Nach oben ↑" if german else "Back to top ↑",
    )


def _workshop_desktop_link(document: str, demo: PublicDemo) -> str:
    """Offer the desktop handoff only in reviewed public workshop reports."""
    edition = WORKSHOP["editions"][demo.language]
    prefix = "../" * len(PurePosixPath(demo.directory).parts)
    href = f'{prefix}guides/{edition["install"]}#desktop'
    link = (f'<a class="ctl" id="workshop-desktop-link" href="{html.escape(href, quote=True)}" '
            f'hreflang="{edition["guide_language"]}" target="_blank" rel="noopener">'
            f'{html.escape(edition["desktop_handoff"])}</a>')
    body = '<div class="modal-body" id="workshop-content"></div>'
    document = _replace_once(document, body, body + modal_footer(link, footer_id="workshop-desktop-footer"),
                             "public workshop body")
    style = ('<style>#workshop-desktop-footer {display:none} '
             '#writing-workshop:has(.workshop-draft.chosen) #workshop-desktop-footer {display:flex} '
             '#workshop-desktop-link {white-space:normal; text-align:center; min-block-size:44px}</style>')
    return document.replace("</head>", style + "</head>", 1)


def _review_report(
    root: Path, demo: PublicDemo, bundle: SiteBundle, *, title: str, description: str,
    entry_hint: str, preview_image: tuple[str, str],
) -> tuple[str, bool, dict[str, bytes]]:
    """Apply the shared entry, language metadata and public measurement policy."""
    document = _demo_entry(bundle.files["index.html"].decode("utf-8"))
    document = _demo_home(document, demo)
    document = _workshop_desktop_link(document, demo)
    document, shared_assets = _externalize_report_assets(document, demo)
    document = _replace_title(document, title)
    language_name = html.escape(demo.language_name)
    document = document.replace(f'<p class="sub">{language_name}</p>',
                                f'<p class="sub">{html.escape(entry_hint)}</p>', 1)
    head = _head_metadata(
        canonical=f"{SITE}/{demo.report_path}", title=title, description=description,
        language=demo.language, preview_image=preview_image, analytics=False,
    )
    alternates = "".join(
        f'<link rel="alternate" hreflang="{key}" href="{SITE}/{edition.report_path}"/>\n'
        for key, edition in (*DEMOS.items(), ("x-default", DEMOS["en"]))
    )
    counter = _analytics_endpoint(root)
    counter_source = f" {counter}" if counter else ""
    code = counter.removeprefix("https://").split(".", 1)[0] if counter else None
    settings = html.escape(json.dumps(code), quote=True)
    prefix = "../" * len(PurePosixPath(demo.directory).parts)
    analytics = f'<script defer src="{prefix}assets/analytics.js" data-site-code="{settings}"></script>'
    # Replace the private export policy so the public wrapper can count fixed
    # page actions through the one reviewed image endpoint and load shared assets.
    document = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>', "", document, count=1)
    restrictions = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
                    'script-src \'self\' \'unsafe-inline\'; style-src \'self\' \'unsafe-inline\'; '
                    f'img-src \'self\' data: blob:{counter_source}; '
                    'media-src \'self\' blob:; '
                    'connect-src \'none\'; font-src data:; base-uri \'none\'; form-action \'none\'"/>')
    return document.replace("</head>", restrictions + head + alternates + analytics + "</head>", 1), bool(counter), shared_assets


def _review_files(bundle: SiteBundle) -> dict[str, bytes]:
    return {name: content for name, content in bundle.files.items() if name not in ("index.html", "manifest.json")}


def _write_public_bundle(
    directory: Path, files: dict[str, bytes], *, docs_root: Path, include_notices: bool = False,
) -> None:
    for name, content in files.items():
        if name in SHARED_DEMO_ASSETS:
            continue
        if not include_notices and name.startswith("licenses/"):
            continue
        target = directory / name
        canonical = SHARED_DEMO_MEDIA.get(name)
        if canonical is not None and (docs_root / canonical).is_file():
            _require((docs_root / canonical).read_bytes() == content, f"Shared demo media changed: {canonical}")
            target.unlink(missing_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def _write_shared_notices(demo_root: Path, files: dict[str, bytes]) -> None:
    """Materialize the bundle's license notices once beside all demo editions."""
    notices = {name: content for name, content in files.items() if name.startswith("licenses/")}
    for name, content in notices.items():
        _write_atomic(demo_root / name, content)


def _write_review_report(
    root: Path, demo: PublicDemo, bundle: SiteBundle, document: str, files: dict[str, bytes], *,
    shared_assets: dict[str, bytes], analytics: bool, additions: str,
) -> Path:
    destination = root / "docs" / demo.report_path
    files = {**files, **shared_assets, destination.name: _finalize(document).encode("utf-8")}
    manifest = {
        **bundle.manifest, "entrypoint": destination.name,
        "disclosures": [*bundle.manifest["disclosures"], additions],
        "capabilities": {**bundle.manifest["capabilities"], "automatic_external_requests": analytics},
        "files": {name: {"sha256": sha256(content).hexdigest(), "byte_length": len(content)}
                  for name, content in sorted(files.items())},
    }
    SiteManifest.model_validate(manifest)
    files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    _write_shared_assets(root / "docs/demo", shared_assets)
    _write_public_bundle(destination.parent, files, docs_root=root / "docs", include_notices=demo.language == "en")
    return destination


def _head_metadata(
    *,
    canonical: str,
    title: str,
    description: str,
    language: str,
    about: tuple[str, str] | None = None,
    preview_image: tuple[str, str] | None = None,
    analytics: bool = True,
) -> str:
    escaped = html.escape(description, quote=True)
    escaped_title = html.escape(title, quote=True)
    image_path, image_alt = preview_image or ("screenshots/dashboard-light.png", OG_IMAGE_ALT)
    image_path = preview_path(image_path)
    image_url = f"{SITE}/{image_path}"
    image_bytes = (ROOT / "docs" / image_path).read_bytes()
    _require(len(image_bytes) <= PREVIEW_BYTE_LIMIT,
             f"social preview image exceeds {PREVIEW_BYTE_LIMIT} bytes: {image_path}")
    image_header = image_bytes[:24]
    _require(image_header[:8] == b"\x89PNG\r\n\x1a\n", "the preview image must be a PNG")
    width, height = struct.unpack(">II", image_header[16:24])
    _require(width >= 1000 and height >= 500,
             f"social preview image must be at least 1000x500 for large cards: {image_path}")
    _require(width >= height,
             f"social preview image must be landscape for link unfurls: {image_path}")
    structured: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": title,
        "description": description,
        "url": canonical,
        "mainEntityOfPage": canonical,
        "image": {"@type": "ImageObject", "url": image_url, "width": width, "height": height,
                  "caption": image_alt},
        "inLanguage": language,
        "author": {
            "@type": "Person",
            "name": "Matthias Fahsold",
            "url": "https://github.com/mfahsold",
        },
        "isPartOf": {"@type": "WebSite", "name": "Lixity", "url": f"{SITE}/"},
        "license": LICENSE_URL,
    }
    if about is not None:
        structured["about"] = {
            "@type": "Book",
            "name": about[0],
            "author": {"@type": "Person", "name": about[1]},
        }
    return (
        f'<link rel="canonical" href="{canonical}"/>\n'
        + ('<script defer src="../assets/analytics.js"></script>\n' if analytics else '')
        + f'<meta name="description" content="{escaped}"/>\n'
        '<meta property="og:type" content="article"/>\n'
        '<meta property="og:site_name" content="Lixity"/>\n'
        f'<meta property="og:title" content="{escaped_title}"/>\n'
        f'<meta property="og:description" content="{escaped}"/>\n'
        f'<meta property="og:url" content="{canonical}"/>\n'
        f'<meta property="og:image" content="{image_url}"/>\n'
        f'<meta property="og:image:secure_url" content="{image_url}"/>\n'
        f'<meta property="og:image:type" content="image/png"/>\n'
        f'<meta property="og:image:width" content="{width}"/>\n'
        f'<meta property="og:image:height" content="{height}"/>\n'
        f'<meta property="og:image:alt" content="{html.escape(image_alt, quote=True)}"/>\n'
        '<meta name="twitter:card" content="summary_large_image"/>\n'
        f'<meta name="twitter:title" content="{escaped_title}"/>\n'
        f'<meta name="twitter:description" content="{escaped}"/>\n'
        f'<meta name="twitter:image" content="{image_url}"/>\n'
        f'<meta name="twitter:image:alt" content="{html.escape(image_alt, quote=True)}"/>\n'
        '<script type="application/ld+json">\n'
        + json.dumps(structured, ensure_ascii=False)
        + "\n</script>\n"
    )


def _replace_title(report: str, title: str) -> str:
    head = report.partition("</head>")[0]
    match = re.search(r"<title>[^<]*</title>", head)
    _require(match is not None, "the dashboard must carry one title element")
    _require(head.count("<title>") == 1, "the dashboard head must carry exactly one title")
    return report.replace(match.group(0), f"<title>{html.escape(title)}</title>", 1)


def _inject_head_after_title(document: str, head: str) -> str:
    """Insert head metadata directly after ``</title>`` ahead of inline styles."""
    head_part, sep, rest = document.partition("</head>")
    _require(sep == "</head>", "the document must carry a closing head tag")
    if "</title>" in head_part:
        return head_part.replace("</title>", "</title>\n" + head, 1) + sep + rest
    return head_part + head + sep + rest


def _insert_notice(report: str, notice: str) -> str:
    _require(report.count("</header>") == 1, "the dashboard must carry exactly one header")
    # Public explanation belongs to the document, outside the native project rail.
    shell = '<div class="workspace-shell">'
    if shell in report:
        # The renderer emits this boundary after the complete shell and status
        # strip. Its position does not depend on nested action disclosures.
        boundary = "<!--dashboard-freshness-->"
        _require(report.count(shell) == report.count(boundary) == 1,
                 "the workspace must carry one shell and one content boundary")
        content_start = report.index(boundary)
        _require(content_start > report.index(shell), "workspace content must follow the shell")
        return report[:content_start] + notice + report[content_start:]
    return report.replace("</header>", "</header>" + notice, 1)


def _notice(heading: str, paragraphs: list[str], links: list[tuple[str, str]]) -> str:
    body = "\n".join(f"<p>{text}</p>" for text in paragraphs)
    anchors = "\n".join(f'<a href="{href}">{label}</a>' for href, label in links)
    return f"""
<section class="panel" id="example-context" aria-labelledby="example-heading">
<h2 id="example-heading">{heading}</h2>
{body}
<div class="license-links">{anchors}</div>
</section>
"""


def _site_navigation(
    report: str, title: str, *,
    links: tuple[tuple[str, str], ...] | None = None, current: str | None = None,
    navigation_label: str = "Lixity navigation", back_to_top: str = "Back to top ↑",
) -> str:
    """Keep public examples connected without adding external report assets."""
    stylesheet = (ROOT / "docs/assets/site.css").read_text(encoding="utf-8")
    start, end = "/* Public navigation start */", "/* Public navigation end */"
    _require(stylesheet.count(start) == stylesheet.count(end) == 1,
             "the shared public navigation stylesheet must have one bounded block")
    styles = stylesheet.partition(start)[2].partition(end)[0]
    public_links = links if links is not None else (
        ("../", "Home"), ("../#guides", "Guides"),
        ("../blog/index.html", "Articles"), ("../demo/report.html", "Demo"),
    )
    navigation = f'<nav class="site-return" aria-label="{html.escape(navigation_label, quote=True)}">'
    for href, label in public_links:
        active = ' aria-current="page"' if href == current else ""
        navigation += f'<a href="{html.escape(href, quote=True)}"{active}>{html.escape(label)}</a>'
    navigation += "</nav>"
    if links is None:
        navigation += (
            '<nav class="site-breadcrumbs" aria-label="Breadcrumb"><ol>'
            '<li><a href="../">Home</a></li>' +
            f'<li><span aria-current="page">{html.escape(title)}</span></li></ol></nav>'
        )
    if not re.search(r'<body\b[^>]*\bid="top"', report):
        report = re.sub(r'<body(?=\s|>)', '<body id="top"', report, count=1)
    _require(report.count('<body id="top"') == 1, "the report must have one top target")
    report = report.replace('<body id="top"', '<body id="top" tabindex="-1"', 1)
    report, class_count = re.subn(
        r'(<body\b[^>]*\bclass=")([^"]*)"',
        lambda match: match[1] + match[2] + ' site-page"', report, count=1,
    )
    _require(class_count == 1, "the report must retain its native body class")
    page = re.search(r'<(?:div|main) class="page"(?: id="[^"]*")?>', report)
    _require(page is not None, "the report must have one page container")
    if page is not None:
        report = report[:page.end()] + navigation + report[page.end():]
    report = report.replace('</head>', '<style>' + styles + '</style></head>', 1)
    return report.replace(
        "</body>", f'<a class="site-back-top" href="#top">{html.escape(back_to_top)}</a></body>', 1,
    )


def _demo_quick_start(text: str, project: Path) -> str:
    """Link draft examples using the same paragraph IDs and measurements as the report."""
    from lixity.config import read_explicit_project_config, resolve_thresholds
    from lixity.format import num
    from lixity.pipeline import profile_document, resolve_document_config
    from lixity.ui.components import details_start, panel_guide

    settings = read_explicit_project_config(project)
    config, resolved = resolve_document_config(text, settings.get("language", "en"), project_config=settings)
    paragraphs, chapters = profile_document(text, config, resolve_thresholds(project_config=settings))
    averages = {chapter.num: num(chapter.asl, resolved.key, 1) for chapter in chapters}
    if not {1, 2} <= averages.keys():
        raise ValueError("The quick start requires the first two profiled chapters")

    def passage_link(opening: str, title: str, layer: str) -> str:
        matches = [idx for idx, paragraph in enumerate(paragraphs) if paragraph.text.startswith(opening)]
        if len(matches) != 1:
            raise ValueError(f"The demo must have one paragraph starting with {opening!r}")
        index = matches[0]
        target = f"p-{index}"
        if layer == "tense":
            # Use the reader's tense-review action. An empty metric opens plain reading.
            action = (f'data-review-passage="1" data-review-tense="1" '
                      f'data-line="{paragraphs[index].start_line}" data-target="{target}"')
        else:
            action = f'data-jump="#{target}" data-layer="{layer}"'
        return f'<a href="#{target}" {action}>{html.escape(title)}</a>'

    checks = (
        (passage_link("It was only when she looked at it again", "Check a sticky sentence", "sticky"),
         "Which words delay Mara’s discovery?"),
        ('<a href="#motifs" data-jump="#motifs">Follow “For the time being”</a>',
         "Compare how three characters use the same phrase."),
        (passage_link("The foreman had brought the book", "Find the tense slip", "tense"),
         "Where does the narration shift to the present?"),
        (passage_link("Hansen said that he might", "Inspect reported speech", "indirect_speech"),
         "Compare “said that” with the dialogue in quotes."),
        (passage_link("No implement was recovered.", "Check a passive construction", "passive"),
         "Would naming the actor clarify the event?"),
    )
    draft_examples = "".join(f"<li>{link}. {prompt}</li>" for link, prompt in checks)
    return (
        details_start("Try the draft examples", element_id="demo-quick-start")
        + panel_guide(
            f'Chapter 2 averages <strong>{averages[2]}</strong> words per sentence. '
            f'Chapter 1 averages <strong>{averages[1]}</strong>. Read “A board moved. Mara turned.” aloud. '
            'Does the shorter rhythm fit the action?',
            element_id="demo-chapter-averages",
        )
        + '<div class="row">'
        '<a class="ctl primary" href="#ch-2" data-jump="#ch-2" data-layer="asl">Inspect chapter 2</a>'
        '<a class="ctl" href="#matrix" data-jump="#matrix">Compare chapters 1 and 2</a>'
        '</div>'
        + f'<ul>{draft_examples}</ul>'
        + '<p>Use <strong>… → Paragraph details → Explain this passage</strong> to see what Lixity counted. '
        'Compare the rhythm with the <a href="#ch-1" data-jump="#ch-1" data-layer="asl">opening chapter</a>.</p>'
        '<p><a href="../guides/first-look.html">Follow the walkthrough</a>.</p>'
        '<p><a href="../sandbox/index.html">Compare sentence lengths in your own text</a>.</p>'
        '<p><a href="#example-context">About this read-only demo</a></p>'
        '</details>'
    )


def build_research_demo(root: Path, project: Path, *, dossier_pdf: bytes | None = None) -> Path:
    """Wrap the production website export of the reviewed synthetic project."""
    from lixity.pdf_export import PDF_LAYOUTS, compose_pdf

    manuscript = project / DEMOS["en"].project_manuscript
    manuscript_bytes = manuscript.read_bytes()
    if manuscript_bytes != DEMO_MANUSCRIPT.read_bytes():
        raise ValueError("The public demo must use the reviewed synthetic manuscript")
    text = manuscript_bytes.decode("utf-8")
    title = manuscript_title(text)
    public_manuscript = root / "docs/research/examples/harbour-manuscript.md"
    public_manuscript.parent.mkdir(parents=True, exist_ok=True)
    public_manuscript.write_bytes(manuscript_bytes)

    demo = DEMOS["en"]
    bundle = prepare_site(
        project, manuscript=manuscript, include_research=demo.research, include_source_files=demo.publish_sources,
    )
    files = _review_files(bundle)
    document, analytics, shared_assets = _review_report(
        root, demo, bundle, title="Explore " + title,
        description="Explore the draft of The Crate at Warehouse 4. Start with the opening of chapter two and compare it with the harbour description in chapter one. Then open the research behind the scene. This example is read-only.",
        entry_hint="Open a sentence-length mark in the manuscript to see what Lixity counted.",
        preview_image=("screenshots/dashboard-heatmap.png",
                       "Chapter comparison map showing differences from the manuscript's own style"),
    )
    document = _demo_routes(document, demo, project, text)
    layouts = DEMO_SETTINGS["layouts"]
    _require(set(layouts) <= set(PDF_LAYOUTS), "Unknown demo PDF layout")
    pdf_links = [(item["file"], html.escape(item["label"])) for item in layouts.values()]
    if dossier_pdf is not None:
        files[DEMO_DOSSIER_PDF] = dossier_pdf
        pdf_links.append((DEMO_DOSSIER_PDF, html.escape(DEMO_SETTINGS["dossier"]["label"])))
    about_paragraphs = [
        "Under Research → Dossiers, Warehouse 4 case notes connects the customs log, an office discrepancy and exact manuscript quotations. "
        "The preliminary log and its correction disagree about where the crate was opened; claim versions preserve the earlier interpretation. "
        "Open the Warehouse 4 exhibit book to hear the watchman and inspect the dispatch and ledger. "
        "The claims timeline places these records alongside the inspection, and the case notes hold four authored journeys. "
        "Review identifies the two quotations still linked to an earlier claim version. Decisions records the author's fictional choices. "
        "These links are explicit associations, not automatic fact checks.",
        "Zotero normally owns bibliography, reading and source notes. Lixity retains selected evidence and authored records for manuscript work. "
        "This offline example has no live Zotero connection; local Zotero identities are omitted from the website. "
        "The retained passage, authored claim and manuscript quote are separate records.",
        "The customs log, weather notes, manuscript, people, Warehouse 4 incident and journeys are fictional demonstration records. "
        "The dated public-domain visuals provide setting references and do not verify events or conditions in 1923. "
        "Select a dossier image or diagram to enlarge and zoom it. Coordinates are approximate author-entered examples. "
        "Maps use the packaged coordinates and offline vectors without requesting background tiles. "
        "The coordinate sketch remains available. "
        "No route or line of sight is calculated.",
        "These short synthetic chapters and language-dependent heuristics support human review; "
        "they are not a benchmark, calibration corpus or writing-quality verdict.",
        f"Generated from the development checkout (base version {__version__}). This page cannot import, edit or save records.",
    ]
    notice = (
        '<details class="panel" id="example-context" aria-labelledby="example-heading">'
        '<summary id="example-heading">About this read-only demo</summary>'
        '<p>Explore the draft of <em>The Crate at Warehouse 4</em>. Start with the opening of chapter two and compare it with the harbour description in chapter one. Then open the research behind the scene. This example is read-only.</p>'
        '<div class="license-links"><a href="../">About Lixity</a>'
        '<a href="../guides/first-look.html">Follow the walkthrough</a>'
        '<a href="#demo-downloads">Download PDFs</a>'
        '<a href="../guides/installation.html">Install the local app</a></div>'
        + "".join("<p>" + paragraph + "</p>" for paragraph in about_paragraphs)
        + '</details>'
    )
    fallback = ('<noscript><style>.view-navigation,#project-controls,#view-pane-research,#view-pane-project,.reader-controls,.marker-row,#demo-quick-start {display:none !important;}'
                '#view-pane-analysis {display:block !important;}</style>'
                '<section class="panel"><p>Interactive research requires JavaScript. '
                'The complete manuscript analysis, PDF downloads and source credits remain available below. '
                '<a href="../guides/installation.html">Install the full local app</a>.</p></section></noscript>')
    document = _insert_notice(document, fallback)
    quick_start = _demo_quick_start(text, project)
    rail_footer = '<p class="workspace-product-details">'
    _require(document.count(rail_footer) == 1, "the demo must retain one native workspace rail")
    document = document.replace(rail_footer, quick_start + rail_footer, 1)
    credits = ['<section class="panel" id="research-source-credits"><h2>Image source credits</h2>']
    for item, _content in reviewed_visual_sources():
        credits.append(f'<h3>{html.escape(item["title"])}</h3><p>{html.escape(item["created_period"])}. '
                       f'{html.escape(item["credit"])}. {html.escape(item["rights"])}</p>'
                       f'<p>{html.escape(item["provenance_note"])}</p><p>'
                       f'<a href="{html.escape(item["source_url"], quote=True)}">Source catalogue</a> · '
                       f'<a href="{html.escape(item["origin_url"], quote=True)}">Wikimedia Commons record</a> · '
                       f'<a href="{html.escape(item["rights_url"], quote=True)}">Public-domain rights statement</a></p>')
    credits.append('<p><a href="../assets/research/sources.json">Reviewed image provenance manifest</a></p></section>')
    downloads = ('<section class="panel" id="demo-downloads"><h2>Download this project</h2>'
                 '<p>All PDFs use the same fictional manuscript shown in Analysis and linked in Research.</p>'
                 '<div class="license-links">' + " ".join(f'<a href="{href}" download>{label}</a>' for href, label in pdf_links) +
                 '<a href="../research/examples/harbour-manuscript.md">Synthetic manuscript source</a>'
                 '<a href="#demo-license">Distribution license</a></div></section>')
    license_text = html.escape((BASE_DIR / "LICENSE").read_text(encoding="utf-8"))
    appendix = ('<section class="panel" id="demo-license"><h2>Distribution license (AGPL-3.0)</h2>'
                '<p>This report and its synthetic manuscript are distributed under AGPL-3.0-or-later. '
                'The complete unchanged repository LICENSE follows; it is not part of the analyzed manuscript.</p>'
                '<details><summary>Read the complete LICENSE</summary><pre id="demo-license-text" '
                'style="white-space:pre-wrap;overflow-wrap:anywhere;font-size:var(--text-note)">' + license_text + '</pre></details></section>')
    document = document.replace("<footer>", notice + downloads + "".join(credits) + appendix + "<footer>", 1)
    for layout, item in layouts.items():
        files[item["file"]] = compose_pdf(
            text, manuscript=manuscript.name, layout=layout, language="en",
            title=title, author="Example Author", project_config={},
        )
    files["research.html"] = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"/>'
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>'
        '<title>Lixity project demo — research</title>'
        f'<link rel="canonical" href="{SITE}/demo/report.html"/>'
        '<meta http-equiv="refresh" content="0; url=report.html#research-manager"/>'
        '</head><body><p>Research is part of the same Warehouse 4 project. '
        '<a href="report.html#research-manager">Open the project research view</a>.</p></body></html>\n'
    ).encode()
    destination = _write_review_report(
        root, demo, bundle, document, files, shared_assets=shared_assets, analytics=analytics,
        additions="The public Pages wrapper adds reviewed navigation, PDF downloads, source credits and optional privacy-respecting analytics.",
    )
    # This response map belonged to the former demo-only transport.
    destination.with_name("research-data.json").unlink(missing_ok=True)
    return destination


def _decode_reviewed_audio_to_wav(path: Path, source: bytes, chapter: int) -> bytes:
    """Verify a reviewed demo recording and decode compressed web audio to PCM WAV for project retention."""
    audio = read_reviewed_recording(path, source, chapter)
    if path.suffix.lower() == ".wav":
        return audio
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError(f"ffmpeg is required to decode reviewed {path.suffix} audio for publication builds")
    # delete=False: on Windows the still-open handle of a delete=True
    # temporary file blocks ffmpeg from overwriting it (Permission denied).
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        subprocess.run(  # noqa: S603
            [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
             "-c:a", "pcm_s16le", "-ar", "24000", "-ac", "1", str(tmp_path)],
            check=True,
        )
        return tmp_path.read_bytes()
    finally:
        tmp_path.unlink(missing_ok=True)


def build_publication_examples(root: Path, project: Path) -> dict[str, Path]:
    """Publish two reviewed synthetic profiles through the production exporter.

    The reader includes all six chapters; the standalone companion is capped at
    chapter three. The reviewed audio is imported into the disposable project
    before export. Neither reading website includes analytics.
    """
    from lixity.speech_artifacts import retain_chapter_audio

    manuscript = project / DEMOS["en"].project_manuscript
    source = manuscript.read_bytes()
    if source != DEMO_MANUSCRIPT.read_bytes():
        raise ValueError("Public publications require the reviewed synthetic manuscript")
    reviewed_audio: dict[int, bytes] = {}
    for chapter in DEMOS["en"].reader_audio_chapters:
        m4a_path = BASE_DIR / f"docs/assets/audio/warehouse-4-chapter-{chapter}.m4a"
        reviewed_audio[chapter] = read_reviewed_recording(m4a_path, source, chapter)
        audio = _decode_reviewed_audio_to_wav(m4a_path, source, chapter)
        retain_chapter_audio(project, audio, source_sha256=sha256(source).hexdigest(), chapter=chapter, origin="imported")
    outputs = {}
    for mode, cap in (("reader", None), ("companion", 3)):
        bundle = prepare_site(project, manuscript=manuscript, mode=mode,
            publication_profile="readers", max_chapter=cap, include_source_files=True,
            analysis_sections=["chapters"] if mode == "reader" else [], include_audio=mode == "reader")
        document = bundle.files["index.html"].decode("utf-8")
        bundle_files = dict(bundle.files)
        bundle_manifest = json.loads(json.dumps(bundle.manifest))
        if mode == "reader" and bundle_manifest.get("audio"):
            for track in bundle_manifest["audio"]["tracks"]:
                chapter = int(track["chapter"])
                m4a_bytes = reviewed_audio.get(chapter)
                if m4a_bytes is None:
                    continue
                old_file = track["file"]
                old_sha = track["sha256"]
                old_len = track["byte_length"]
                m4a_sha = sha256(m4a_bytes).hexdigest()
                new_file = f"assets/audio/{m4a_sha}.m4a"
                new_len = len(m4a_bytes)
                bundle_files.pop(old_file, None)
                bundle_files[new_file] = m4a_bytes
                track["file"] = new_file
                track["sha256"] = m4a_sha
                track["byte_length"] = new_len
                old_fragment = f'"file":"{old_file}","sha256":"{old_sha}","byte_length":{old_len}'
                new_fragment = f'"file":"{new_file}","sha256":"{m4a_sha}","byte_length":{new_len}'
                document = _replace_once(document, old_fragment, new_fragment, f"chapter {chapter} audio track")
                document = document.replace(old_file, new_file)
                document = document.replace(
                    f'download="chapter-{chapter}.wav"',
                    f'download="chapter-{chapter}.m4a"',
                )
        document, shared_assets = _externalize_publication_assets(
            document, f"demo/{mode}", include_audio=mode == "reader",
        )
        title = ("Read The Crate at Warehouse 4" if mode == "reader" else
                 "Notes for readers of The Crate at Warehouse 4")
        description = (
            "Read The Crate at Warehouse 4. Six chapters follow Mara as she tries to work out what she can put her name to. "
            "Read or listen to the opening chapters, and open the background notes as you go."
            if mode == "reader" else
            "Notes for readers of The Crate at Warehouse 4. Open the background material through chapter three. "
            "Set your reading progress to see the notes that go with what you’ve read."
        )
        preview = (("screenshots/dashboard-reader-focus.png",
                    "Lixity continuous manuscript reader with chapter navigation and contextual tools")
                   if mode == "reader" else
                   ("screenshots/dashboard-dossier-diagram.png",
                    "Setting references and image credits for the Warehouse 4 companion"))
        document = _replace_title(document, title)
        document = re.sub(
            r'<header class="publication-header">.*?</header>',
            f'<header class="publication-header"><h1>{html.escape(title)}</h1><p>{html.escape(description)}</p></header>',
            document,
            count=1,
            flags=re.DOTALL,
        )
        metadata = _head_metadata(canonical=f"{SITE}/demo/{mode}/index.html", title=title,
            description=description, language="en", analytics=False, preview_image=preview)
        document = document.replace("</head>", metadata + "</head>", 1)
        document = _publication_navigation(document, title, DEMOS["en"], mode)
        introduction = ('<details class="panel"><summary>About this synthetic reading example</summary>'
            f'<p>{html.escape(description)}</p>'
            '<p>The people, records and incident are invented. Reveal context deliberately with the reading-progress control. '
            'All content included in a static file remains inspectable; chapter caps remove later material before export.</p>')
        reader_notes = ('<p>Choose <strong>Analysis</strong> above the reading view for a chapter overview, then '
               '<strong>Back to reading copy</strong> to return. This example includes all six chapters; '
               'the analysis is not hidden by reading progress.</p>'
               '<p><strong>Chapter audio</strong> contains synthetic readings of the first two chapters. '
               'Select a chapter and press Play, or download the recording. The reviewed recordings use a preset voice '
               'and are linked to the exact manuscript revision.</p>') if mode == "reader" else ""
        setting_note = ('<p>The map and harbour view are public-domain setting references from circa 1900, not evidence of the fictional 1923 incident. '
            '<a href="../../assets/research/sources.json">Image credits and reviewed provenance</a>. '
            'The ordinary product export has the same reading interface and no visitor counter. '
            'To export your own manuscript with private offline reading websites, '
            '<a href="../../guides/installation.html">install the local Lixity workspace</a>.</p></details>')
        document = document.replace("<footer>", introduction + reader_notes + setting_note + "<footer>", 1)
        files = {**bundle_files, "index.html": _finalize(document).encode("utf-8")}
        if mode == "reader":
            analysis = files["analysis.html"].decode("utf-8")
            analysis, analysis_assets = _externalize_analysis_assets(analysis, f"demo/{mode}")
            shared_assets.update(analysis_assets)
            analysis_title = "Compare chapters in The Crate at Warehouse 4"
            analysis_description = (
                "Compare the chapters in this reading copy. Choose a chapter to see its sentence lengths and "
                "recognised quotations, then return to the story to read the passage in context."
            )
            analysis = _replace_title(analysis, analysis_title)
            analysis = re.sub(
                r'<h1>.*?</h1>\s*<p>.*?</p>',
                f'<h1>{html.escape(analysis_title)}</h1><p>{html.escape(analysis_description)}</p>',
                analysis,
                count=1,
                flags=re.DOTALL,
            )
            analysis_metadata = _head_metadata(
                canonical=f"{SITE}/demo/reader/analysis.html",
                title=analysis_title,
                description=analysis_description,
                language="en", analytics=False, preview_image=("screenshots/dashboard-heatmap.png",
                    "Chapter comparison map showing differences from the manuscript's own style"))
            analysis = analysis.replace("</head>", analysis_metadata + "</head>", 1)
            analysis = _publication_navigation(analysis, analysis_title, DEMOS["en"], "analysis")
            files["analysis.html"] = _finalize(analysis).encode("utf-8")
        files.pop("manifest.json")
        files.update(shared_assets)
        manifest = {**bundle_manifest,
            "disclosures": [*bundle_manifest["disclosures"],
                "The reviewed public wrapper adds navigation, canonical metadata and visual credits; no analytics."],
            "files": {name: {"sha256": sha256(content).hexdigest(), "byte_length": len(content)}
                      for name, content in sorted(files.items())}}
        SiteManifest.model_validate(manifest)
        files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        directory = root / "docs/demo" / mode
        _write_shared_notices(root / "docs/demo", files)
        _write_shared_assets(root / "docs/demo", shared_assets)
        _write_public_bundle(directory, files, docs_root=root / "docs")
        outputs[mode] = directory / "index.html"
    return outputs


def build_research_demo_de(root: Path, project: Path) -> Path:
    """Wrap the production website export of the German WIP synthetic project."""

    manuscript = project / DEMOS["de"].project_manuscript
    manuscript_bytes = manuscript.read_bytes()
    if manuscript_bytes != DEMO_MANUSCRIPT_DE.read_bytes():
        raise ValueError("The public German demo must use the reviewed synthetic German manuscript")
    text = manuscript_bytes.decode("utf-8")
    title = manuscript_title(text)

    demo = DEMOS["de"]
    bundle = prepare_site(
        project, manuscript=manuscript, include_research=demo.research, include_source_files=demo.publish_sources,
    )
    document, analytics, shared_assets = _review_report(
        root, demo, bundle, title=f"{title} – Deutsche WIP-Demo",
        description=(
            "Erkunde das deutsche WIP-Buchprojekt Die Kiste an Schuppen 4: "
            "Kapitelrhythmus, Arbeitsmarker, ein unvollständiges Kapitel, "
            "Audio-Regieanweisungen und Recherche-Dossiers. Schreibgeschützt."
        ),
        entry_hint="Eine Markierung zur Satzlänge öffnet die Erklärung direkt an der Textstelle.",
        preview_image=("screenshots/dashboard-heatmap.png",
                       "Kapitelvergleich mit Abweichungen vom eigenen Manuskriptstil"),
    )
    document = _demo_routes(document, demo, project, text)
    notice = (
        '<details class="panel" id="example-context" aria-labelledby="example-heading">'
        '<summary id="example-heading">Über diese schreibgeschützte deutsche WIP-Demo</summary>'
        '<p><em>Die Kiste an Schuppen 4</em> ist ein fiktives deutsches Buchprojekt in Arbeit (WIP): '
        'sechs Rohfassungs-Kapitel, das bewusst unvollständige Kapitel 7, offene Arbeitsmarker, '
        'Audio-Regieanweisungen und verknüpfte Recherche-Dossiers.</p>'
        '<div class="license-links"><a href="../../index-de.html">Über Lixity</a>'
        '<a href="../../guides/first-look-de.html">Kurzer Rundgang</a>'
        '<a href="../report.html" hreflang="en">Englische Demo</a>'
        '<a href="../../guides/installation-de.html">Lokale App installieren</a></div>'
        f'<p>Erzeugt aus dem Entwicklungsstand (Basisversion {__version__}). Schreibgeschützte Momentaufnahme.</p>'
        '</details>'
    )
    document = document.replace("<footer>", notice + "<footer>", 1)
    return _write_review_report(
        root, demo, bundle, document, _review_files(bundle), shared_assets=shared_assets, analytics=analytics,
        additions="The public Pages wrapper adds reviewed navigation and optional privacy-respecting analytics.",
    )


def build_localized_research_demo(root: Path, project: Path, demo: PublicDemo) -> Path:
    """Publish a localized working draft with its retained fictional evidence."""
    manuscript = project / demo.project_manuscript
    draft = manuscript.read_bytes()
    if draft != (BASE_DIR / demo.manuscript).read_bytes():
        raise ValueError(f"The public demo must use the reviewed synthetic manuscript: {demo.language}")
    content = localized_demo_copy(demo.language)
    site_copy = json.loads((BASE_DIR / f"docs/locales/{demo.language}.json").read_text(encoding="utf-8"))
    bundle = prepare_site(
        project, manuscript=manuscript, include_research=demo.research, include_source_files=demo.publish_sources,
    )
    document, analytics, shared_assets = _review_report(
        root, demo, bundle, title=f"{manuscript_title(draft.decode('utf-8'))} – Lixity",
        description=content["description"], entry_hint=content["entry_hint"],
        preview_image=(home_share_card_path(demo.language), home_share_card_alt(site_copy)),
    )
    document = _demo_routes(document, demo, project, draft.decode("utf-8"))
    notice = f'<aside class="panel" id="example-context"><p>{html.escape(content["about"])}</p></aside>'
    document = document.replace("<footer>", notice + "<footer>", 1)
    return _write_review_report(
        root, demo, bundle, document, _review_files(bundle), shared_assets=shared_assets, analytics=analytics,
        additions="The public Pages wrapper adds language links and optional privacy-respecting analytics.",
    )


def build_publication_examples_de(root: Path, project: Path) -> dict[str, Path]:
    """Publish the German reader and companion websites for Die Kiste an Schuppen 4."""

    manuscript = project / DEMOS["de"].project_manuscript
    if manuscript.read_bytes() != DEMO_MANUSCRIPT_DE.read_bytes():
        raise ValueError("Public German publications require the reviewed synthetic German manuscript")
    outputs: dict[str, Path] = {}
    for mode, cap in (("reader", None), ("companion", 3)):
        bundle = prepare_site(
            project, manuscript=manuscript, mode=mode,
            publication_profile="readers", max_chapter=cap, include_source_files=True,
            analysis_sections=["chapters"] if mode == "reader" else [], include_audio=False,
        )
        document = bundle.files["index.html"].decode("utf-8")
        document, shared_assets = _externalize_publication_assets(
            document, f"demo/de/{mode}", include_audio=False,
        )
        title = (
            "Die Kiste an Schuppen 4 lesen" if mode == "reader"
            else "Begleitheft zu Die Kiste an Schuppen 4"
        )
        description = (
            "Lies das deutsche WIP-Beispielprojekt mit Kapitelanalyse und Begleitnotizen."
            if mode == "reader" else
            "Begleitnotizen zu Die Kiste an Schuppen 4 bis Kapitel 3 – freischaltbar nach Lesestand."
        )
        document = _replace_title(document, title)
        metadata = _head_metadata(
            canonical=f"{SITE}/demo/de/{mode}/index.html",
            title=title, description=description, language="de", analytics=False,
        )
        document = document.replace("</head>", metadata + "</head>", 1)
        document = _publication_navigation(document, title, DEMOS["de"], mode)
        files = {**bundle.files, "index.html": _finalize(document).encode("utf-8")}
        if mode == "reader":
            analysis = files["analysis.html"].decode("utf-8")
            analysis, analysis_assets = _externalize_analysis_assets(analysis, f"demo/de/{mode}")
            shared_assets.update(analysis_assets)
            analysis_title = "Kapitelvergleich: Die Kiste an Schuppen 4"
            analysis = _replace_title(analysis, analysis_title)
            analysis_meta = _head_metadata(
                canonical=f"{SITE}/demo/de/reader/analysis.html",
                title=analysis_title,
                description="Vergleiche die Kapitel im deutschen WIP-Manuskript Die Kiste an Schuppen 4.",
                language="de", analytics=False,
            )
            analysis = analysis.replace("</head>", analysis_meta + "</head>", 1)
            analysis = _publication_navigation(analysis, analysis_title, DEMOS["de"], "analysis")
            files["analysis.html"] = _finalize(analysis).encode("utf-8")
        files.pop("manifest.json")
        files.update(shared_assets)
        manifest = {
            **bundle.manifest,
            "disclosures": [
                *bundle.manifest["disclosures"],
                "The reviewed public wrapper adds navigation and canonical metadata; no analytics.",
            ],
            "files": {
                name: {"sha256": sha256(content).hexdigest(), "byte_length": len(content)}
                for name, content in sorted(files.items())
            },
        }
        SiteManifest.model_validate(manifest)
        files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        directory = root / "docs/demo/de" / mode
        _write_shared_notices(root / "docs/demo", files)
        _write_shared_assets(root / "docs/demo", shared_assets)
        _write_public_bundle(directory, files, docs_root=root / "docs")
        outputs[mode] = directory / "index.html"
    return outputs
