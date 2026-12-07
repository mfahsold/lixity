# Asset sources and refresh pipeline

This is the maintainer index for Lixity's public visual assets. It records what
is authoritative, what is generated, and which runbook owns each change. Use it
before editing a logo, banner, screenshot, background or product film so a
refresh does not create a second source of truth.

> Working status: the December 2026 refresh is applied through the reviewed
> outputs: fine logo refinement, shared public-page background, refreshed
> screenshots and a recaptured product tour. The working record stays in the
> ignored `.planning/asset-refresh-2026-12/`.

## One map, four owners

| Area | Authoritative source | Generated or staged outputs | Runbook |
| --- | --- | --- | --- |
| Brand mark and icons | `docs/assets/brand/mark.svg` | `docs/assets/brand/mark-{adaptive,dark,mono}.svg`, `icon-*.png`, `icon-512.webp`, `apple-touch-icon.png`, `docs/favicon.ico` | [Brand assets](#brand-assets) |
| Social and header artwork | `docs/assets/brand/*.svg` banners | Matching `.png` files, website preloads | [Backgrounds and banners](#backgrounds-and-banners) |
| Public site layout | `src/lixity/ui/assets/design-tokens.css`, `components.css`, `docs/assets/site.css`, `docs/assets/home.css` | Seven localized homepages, guides and blog pages via `make docs-sync` | [Public site](#public-site) |
| Public demo editions | [Demo catalog](https://github.com/mfahsold/lixity/blob/main/scripts/public_demos.py) and [sample manuscripts](https://github.com/mfahsold/lixity/blob/main/samples/README.md) | Localized workspace reports and their configured reading assets via `make examples` | [Demo build](https://github.com/mfahsold/lixity/blob/main/docs/demo/README.md#rebuild-the-public-examples) |
| Screenshots | `docs/screenshots/manifest.json` | `docs/screenshots/*.png` / `.webp`, catalog table, outreach package | [Product screenshots](screenshots/README.md) |
| Product film | `docs/videos/README.md`, `docs/videos/product-tour-timing.json`, seven locale files | `docs/videos/*.mp4`, `.webm`, posters, `.vtt`, guide clips | [Product videos](videos/README.md) |

## Brand assets

`docs/assets/brand/mark.svg` is the single master geometry. Keep its `32 × 32`
viewBox so the current deterministic rasterization stays exact. Derived marks:

- `mark-adaptive.svg` — light/dark favicon used by the public pages.
- `mark-dark.svg` — explicit dark-surface variant.
- `mark-mono.svg` — `currentColor` fallback for monochrome contexts.
- `icon-16/32/48/64/128/192/256/400/512/1024.png`, `icon-512.webp`,
  `apple-touch-icon.png`, `favicon.ico` — generated sizes.
- `desktop/src-tauri/icons/*` — generated from the same brand outputs by
  `desktop/scripts/generate_desktop_icons.py`.

Regenerate and verify:

```sh
make brand-assets
.venv/bin/python desktop/scripts/generate_desktop_icons.py --check
make docs-generated-check
```

Do not hand-edit a generated PNG or a desktop icon. If an output needs a visual
change, change the SVG master and regenerate. Keep the mark recognizable at
16 px before adding detail for large placements.

## Backgrounds and banners

The site backgrounds come from shared tokens and small CSS layers, not from a
separate image pipeline. Work in `design-tokens.css` for color and motion
primitives and `docs/assets/site.css` / `home.css` for placement. Keep light and
dark themes equivalent and respect `prefers-reduced-motion`.

The four social banners are maintained as editable SVGs in
`docs/assets/brand/`:

| File | Placement |
| --- | --- |
| `banner-1500x500.svg` | Repository/social banner |
| `banner-reddit-1280x384.svg` | Reddit header |
| `social-preview-1280x640.svg` | Link preview |
| `devto-cover-1000x420.svg` | Article cover |

`build_brand_assets.py` renders matching PNGs. Reuse the same palette and
geometry ratios; a banner is not a new logo lockup.

## Public site

The localized homepages are generated from `docs/templates/` and
`docs/locales/`. Edit the template or all seven locale files, then run
`make docs-sync`. Static guides and blog pages are maintained in their HTML and
`.html.md` pairs. When a header mark path changes, update the shared generator
and every maintained page from one reviewed search, not page by page by memory.

## Product screenshots

Use the existing reviewed catalog; it already owns questions, alt text,
captions and destinations. Start with the lead and support images, which carry
the public explanation. A dark or mobile variant is a layout reference, not a
new benefit. Regenerate only named files and review the catalog table after:

```sh
.venv/bin/python scripts/make_screenshots.py --only dashboard-measurement-focus.png
.venv/bin/python scripts/make_screenshots.py --outreach-package /tmp/lixity-outreach-package
```

## Product film

The film is edited from verified recordings, not from a rewritten script alone.
Follow [product video production](videos/README.md) in order: decide whether a
beat needs recapture, exercise the real path, update the shared timing/cue plan,
then rebuild the affected variants. Keep raw takes and review frames in
`.artifacts/`; only reviewed outputs belong in `docs/videos/`.

```sh
.venv/bin/python scripts/make_screenshots.py --video --only product-tour
.venv/bin/python scripts/make_videos.py --only product-tour
make docs-sync
make video-review
make docs-check
```

## Verification before closeout

- `make docs-check` — generated pages, links and staged-site integrity.
- `make video-review` — current media against its build receipt.
- `make browser-changed` — rendered desktop and mobile states when site CSS or
  screenshots change.
- Installed desktop open test when a packaged byte changes; state explicitly if
  the change is documentation-only or outreach-only.
- Inspect staged public pages before an authorized Pages deployment.

Do not publish images, captions or film frames that contain private manuscript
text, retained sources or credentials. Use the synthetic Warehouse 4 project or
reviewed public-domain fixtures.
