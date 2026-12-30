# Asset sources and refresh pipeline

Choose the source for the asset or component you want to change. Its runbook
defines how to regenerate and review the output.

## Asset ownership

| Area | Authoritative source | Generated or staged outputs | Runbook |
| --- | --- | --- | --- |
| Brand mark and icons | `docs/assets/mark.svg` | `docs/assets/brand/mark-{adaptive,dark,mono}.svg`, `icon-*.png`, `icon-512.webp`, `apple-touch-icon.png`, `docs/favicon.ico` | [Brand assets](#brand-assets) |
| Social and header artwork | `docs/assets/brand/*.svg` banners | Matching `.png` files, website preloads | [Backgrounds and banners](#backgrounds-and-banners) |
| Homepage link previews | Homepage headlines, canonical brand mark and localized light workspace captures | `docs/assets/brand/share-card-*.png`, Open Graph and Twitter metadata | [Sharing media](#sharing-media) |
| Article link previews | Reviewed screenshot or cover based on the article’s scene | Original PNG or a compact copy in `docs/assets/previews/`, linked in the page metadata | [Sharing media](#sharing-media) |
| Public site layout and controls | Packaged `design-tokens.css` and `components.css`, `docs/assets/site.css`, `docs/assets/home.css`, `docs/templates/` and `docs/locales/` | Shared components, seven localized homepages, standard guide and article controls | [Public site](#public-site) |
| Public demo editions | [Demo catalog](https://github.com/mfahsold/lixity/blob/main/scripts/public_demos.py) and [sample manuscripts](https://github.com/mfahsold/lixity/blob/main/samples/README.md) | Localized workspace reports and their configured reading assets via `make examples`. The catalog also supplies the demo pages and review dates in the sitemap via `make docs-sync`. | [Demo build](https://github.com/mfahsold/lixity/blob/main/docs/demo/README.md#rebuild-the-public-examples) |
| Historical sources and fictional exhibits | `docs/assets/research/`, with provenance for historical images in its [source manifest](assets/research/sources.json) | Native dossier resources, staged demo copies, reviewed guide screenshots and outreach handoffs | [Demo editions](https://github.com/mfahsold/lixity/blob/main/docs/demo/README.md#editions-at-a-glance) |
| Screenshots | `docs/screenshots/manifest.json` | `docs/screenshots/*.png` / `.webp`, catalog table, outreach package | [Product screenshots](screenshots/README.md) |
| Manuscript series | Synthetic Warehouse 4 projects and the localized article sources in `docs/blog/` | Article-specific stills in `docs/assets/writing/`, plus the films, captions and posters under `docs/videos/manuscript-*` | [From first line to reading copy](videos/README.md#from-first-line-to-reading-copy) |
| Product film | Public demo editions, `docs/videos/product-tour*-timing.json` and the site locale files | `docs/videos/*.mp4`, `.webm`, posters, `.vtt`, guide clips | [Product videos](videos/README.md) |

## Brand assets

`docs/assets/mark.svg` is the single master geometry. Keep its `32 × 32`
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

The site backgrounds use shared colors and motion in `design-tokens.css` and
page placement in `docs/assets/site.css` and `home.css`. Check both themes
and reduced motion when changing them.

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

## Sharing media

Copy the permalink in the homepage tour's share panel, or send it through the
browser's share sheet where supported. The link opens the large player in the
selected language without campaign parameters. The panel groups the available
landscape video, short portrait clip, sentence explanation and social card for
that language. Use the image or MP4 when uploading media directly.

`make share-cards` composes seven 1200 × 630 PNGs from the current homepage
headlines, the master mark and the actual light workspace screenshots. The
cards are the homepages' social link previews. The
[Warehouse 4 series](blog/index.html) uses localized 1200 × 630 covers in
`assets/writing/warehouse-4-*-cover-{en,de}.png`. The illustrated layout in
`scripts/render_share_cards.cjs` combines AI-generated scenes with the
canonical mark, the light product palette and a localized line naming the
writing task. Pass the art as `illustration` and the localized task as
`subtitle`. Screenshots and film posters in the articles show the Lixity
workflows. The card renderer checks the actual artwork scale after cropping
and rejects inputs that would be upscaled.

Keep the social tags in the first 8 KiB of HTML and the linked PNG at or
below 300,000 bytes. These are local budgets for small, static responses.
Keep the original image in the article. For larger covers or screenshots,
add the reviewed source to `PREVIEW_SOURCES` in `scripts/build_public_site.py`
and run `make link-previews` with FFmpeg. This produces indexed PNGs at the
original dimensions. Check the lettering and colours before committing.
Use the same absolute image URL in `og:image`, `og:image:secure_url`,
`twitter:image` and the structured article image. Match the dimensions and
localized alternative text. Rebuild the compact copies when the originals
change, then refresh affected examples and run `make docs-sync` and
`make docs-check`.

Check the staged pages with `make pages-preview`. After deployment, fetch
both the published URL and its image. A platform may retain earlier metadata
or an earlier image in its cache even after both requests succeed.

Run `node scripts/capture_workshop_assets.cjs` to refresh the English
sentence-rhythm screenshot and explanatory diagram. Both read the same A/B
passages and counts from the staged workshop. The screenshot includes the
outside of its rounded frame and both assets use a 2× raster export.

The reviewed hero WebP and its 1440 px derivative serve the homepage. The
localized social cards serve link metadata. The research section uses the
historical harbour print with attribution. The [first-look guide](guides/first-look.html#receipt)
shows the fictional receipt in the native dossier at desktop and mobile
widths, with a separate link to the ledger. Localized outreach packages
include the credited harbour print alongside their local analysis capture.

## Public site

Homepage templates and locale dictionaries are the source for all seven
entry pages. For guides and blog articles, edit the HTML body and let
`make docs-sync` generate its Markdown alternate.

The homepage's first exercise (`#recover`) uses the two drafts from the
localized [three plates scene](guides/revise-a-manuscript.html#plates).
Keep the final sentence in its own paragraph in each guide. The same
passage feeds the editable workshop. The homepage adds a fictional
editorial note from `docs/locales/`. Opening and closing the native
disclosure restores and removes the sentence in the example, including
when JavaScript is disabled. Neither action reads or saves project files.
The follow-up link opens a fresh pair of workshop drafts with JavaScript
or the corresponding reading guide without it.

For a new guide or article, load `assets/site.css` and `assets/site.js` using
paths relative to the page. Place each shared marker pair at the matching
position. `make docs-sync` renders these blocks from the templates and the
page language. Authored footers with article-specific links can omit the
footer marker.

| Shared block | Position in the HTML source |
| --- | --- |
| `<!-- site-header -->` and `<!-- /site-header -->` | After the skip link |
| `<!-- site-footer -->` and `<!-- /site-footer -->` | End of `<main>` |
| `<!-- site-back-top -->` and `<!-- /site-back-top -->` | After `</main>` |

Use `site-container` and `site-section` for the shared page width and spacing.
Use `site-grid-2` or `site-split` for columns and `site-actions` for links that
wrap as a group. Keep text first in the HTML order for narrow screens. A
`site-panel ui-surface-frame` callout can pair text with an `img.site-media`.
Use a `site-media-link` around `img.site-media.site-media--fit` to keep a tall
screenshot fully visible and link to its original size.

The [preview and publication procedure](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#generate-and-preview)
defines the generation order and checks.

## Product screenshots

The reviewed catalog owns screenshot questions, alt text, captions and
destinations. It also provides the commands for a single capture, a localized
capture or a reusable outreach package. [Screenshot catalog](screenshots/README.md)

## Product film

Rebuild from verified recordings and the shared timing plan. Choose the
affected variants in the [video runbook](videos/README.md). Keep raw takes
and review frames in `.artifacts/`, with reviewed outputs in `docs/videos/`.

## Verification before closeout

Preview and test the rendered output before deployment. Review current media
against its build receipt with `make video-review`. For packaged UI changes,
also exercise the installed desktop app. [Verification procedure](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#select-the-checks-for-your-change)

Use the synthetic Warehouse 4 project or reviewed public-domain fixtures for
published captures. Keep private manuscripts, retained sources and credentials
outside the publication tree.
