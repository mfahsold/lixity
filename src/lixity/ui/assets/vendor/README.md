# Vendored browser libraries

Pinned third-party files inlined into the single-file dashboard. The dashboard
must stay self-contained and offline; these libraries are therefore vendored
(the installed application needs no build step, package manager or runtime
download). Releases ship the checked-in bytes.

## Native manuscript editor

`codemirror-editor.js` is a native-only, lazily loaded IIFE. It is not inlined
into reports or public reading exports. `scripts/editor/package-lock.json`
records exact dependency versions and registry integrity values; direct packages
are `@codemirror/view` 6.44.2, `@codemirror/state` 6.7.6,
`@codemirror/commands` 6.11.2, `@codemirror/lang-markdown` 6.5.3 and
`@codemirror/search` 6.7.3.
`codemirror.LICENSE` retains all production dependency notices. The esbuild
output inventory, `scripts/editor/bundle-inputs.json`, records the dependency
versions that contribute code to the shipped file.

To rebuild after reviewing upstream changes, run `npm ci --ignore-scripts` and
`npm run build` in `scripts/editor/` (esbuild 0.28.2). Commit the reproducible
bundle, notices, inventory, source and lockfile together. `npm run check`
reproduces them in memory and fails if any checked-in file differs. For a grouped
Dependabot editor update, run `npm run build` against the proposed lock and
include any regenerated files in the same pull request. Node and esbuild are
contributor tools. Installed Lixity needs no Node runtime or network to open the
editor.

| File | Library | Version | License | Upstream |
| :--- | :--- | :--- | :--- | :--- |
| `preact-11.3.0.min.js` | [Preact](https://preactjs.com/) | 11.3.0 | MIT (`preact.LICENSE`) | `https://registry.npmjs.org/preact/-/preact-11.3.0.tgz` |
| `htm-3.1.1.umd.js` | [htm](https://github.com/developit/htm) | 3.1.1 | Apache-2.0 (`htm.LICENSE`) | `https://registry.npmjs.org/htm/-/htm-3.1.1.tgz` |
| `leaflet-1.9.4.min.js`, `leaflet-1.9.4.css` | [Leaflet](https://leafletjs.com/) | 1.9.4 | BSD-2-Clause (`leaflet.LICENSE`) | `https://registry.npmjs.org/leaflet/-/leaflet-1.9.4.tgz` |

Verified when vendored (npm registry `dist.integrity`, sha512):

- preact-11.3.0.tgz: `sha512-wVrk8JgYg6prRFvdGssPI+ZDFNKc5sAlihtovQ/9ZiLYgqctQMGCzlXuPUeYuAO7WwjTPLhvsrD+xMrHZqdKfg==`
- htm-3.1.1.tgz: `sha512-983Vyg8NwUE7JkZ6NmOqpCZ+sh1bKv2iYTlUkzlWmA5JD2acKoxd4KVxbMmxX/85mtfdnDmTFoNKcg5DGAvxNQ==`
- leaflet-1.9.4.tgz: `sha512-nxS1ynzJOmOlHp+iL3FyWqK89GtNL8U8rvlMOsQdTTssxZwCXh8N2NB3GDQOL+YR3XnWyZAxwQixURb+FA74PA==`

Local changes to the JavaScript originals: only trailing
`//# sourceMappingURL=…` comment lines were removed so the inlined bundle never
requests a file we do not ship. Leaflet's three referenced PNG resources are
embedded as data URLs in its CSS; their original bytes come from the same
verified tarball, and no separate image requests are needed.
The dashboard exposes `preact` and `htm` as globals for the classic inline
script under a nonce CSP without `unsafe-eval`. To reproduce the Preact 11
build, extract the verified tarball to a temporary directory, install the
locked editor tools, and bundle the upstream ES module with esbuild 0.28.2:

```sh
scripts/editor/node_modules/.bin/esbuild /path/to/package/dist/preact.mjs \
  --bundle --platform=browser --format=iife --global-name=preact --minify \
  --target=safari15.4,chrome100 --outfile=src/lixity/ui/assets/vendor/preact-11.3.0.min.js
```

Preact 11 style objects require explicit length units and custom event names
are case-sensitive. Check affected component props when migrating.
[Preact upgrade guide](https://preactjs.com/guide/v11/upgrade-guide/)

Leaflet renders authored GeoJSON locally. Visible maps in editable native
workspaces enable standard HTTPS OpenStreetMap tiles by default. The map
control can disable the background. Read-only exports start without tiles.
Requests follow the visible map instance and viewport. The integration adds
no prefetch, offline tile cache, geocoding or routing.

## Evidence cards and version comparison

The bundled Floating UI Core and DOM UMD builds (both 1.8.0, MIT) position
counted-text cards in workspace and standalone analysis reports. Lixity owns
the card content, focus, dismissal and context dock boundary. The DOM UMD
already includes its utility code. The pinned tarballs, emitted files and
retained MIT notices are listed in `scripts/browser-vendor.json`.

The native editor bootstrap loads JsDiff 9.0.0 (BSD-3-Clause) for the
word-and-whitespace comparison preview. The preview is limited to 240,000
combined UTF-16 code units per pair, 512 token edits and a 40 ms search
budget. Its offsets select text in the existing version fields. The editor's
revision history and numerical comparisons use their existing backend.
The scripts retain their license notices when served or embedded in reports.
Both integrations load locally, without a CDN or dynamic code evaluation.

## Updating

1. Download the new tarball from the npm registry and verify `dist.integrity`.
2. Replace the file, update the corresponding source loader and record the
   package pin, tarball integrity and shipped file hashes in
   `scripts/browser-vendor.json`.
3. Run `make check` and the browser suites (`make browser`); the browser tests
   cover the component panels end to end.
4. Record the new SHA-512 here and in the release notes.

## Research media

Research uses PhotoSwipe 5.4.4 (MIT, `photoswipe.LICENSE`) for the shared local
image/diagram viewer, and Mermaid Tiny 12.4.1 (MIT, `mermaid.LICENSE`, bundled
third-party notices retained) instead of a second hand-written Mermaid parser.
The pinned UMD PhotoSwipe core and CSS are bundled locally. Review a maintained
alternative if an applicable security issue or supported-browser regression
persists without an upstream fix for the shipped viewer. Any replacement must
preserve the shared offline viewer and its keyboard and focus behavior.

Live workspaces fetch the bundled Mermaid script from the local server when
a diagram is visible. A self-contained HTML export can embed it as inert data.
Tiny omits ELK, mindmap, architecture and KaTeX. Lixity
additionally disables diagram images, custom styles, links and configuration
directives before rendering. The source remains readable when syntax is
unsupported or invalid. Tiny 12.4.1 includes DOMPurify 3.4.17, which fixes
advisories affecting the former 3.4.12 pin. The npm tarballʼs `dist/mermaid.tiny.js`
is preserved byte-for-byte, including the DOMPurify and lodash-es notices.

Verified npm tarballs (`dist.integrity`, sha512):

- `https://registry.npmjs.org/photoswipe/-/photoswipe-5.4.4.tgz`:
  `sha512-WNFHoKrkZNnvFFhbHL93WDkW3ifwVOXSW3w1UuZZelSmgXpIGiZSNlZJq37rR8YejqME2rHs9EhH9ZvlvFH2NA==`
- `https://registry.npmjs.org/@mermaid-js/tiny/-/tiny-12.4.1.tgz`:
  `sha512-7J/PqHLNKM3ElSIHuhnmGXZ+Qca9OAQVubhKvAD+6Rd+9OM7mdCBPH6uw4/TcmTqRTThIcOxgwl8WEL/WLdDQA==`

PhotoSwipe's trailing source-map reference is removed as with the older bundles.
PhotoSwipe CSS uses LF line endings; four whitespace-only lines are normalized to empty lines.
Official integration references are [PhotoSwipe](https://photoswipe.com/getting-started/)
and [Mermaid](https://mermaid.js.org/config/usage.html).

## Dependency evidence

The dependency workflow audits the editor lock, including contributor tools,
and queries the npm registry separately for the standalone vendor pins. For
Tiny, this includes the `mermaid` advisory coordinate for the shared renderer
and the verified DOMPurify and lodash-es versions. Review advisory applicability
against the code included in Tiny and Lixity's integration.

The Tiny 12.4.1 bundle still embeds DOMPurify 3.4.17. Its only
`SAFE_FOR_TEMPLATES` reference is the option read inside DOMPurify. Mermaid
does not pass the option, and Lixity neither enables it nor evaluates template
expressions in diagram output. The vendor audit still reports
[GHSA-qm7q-q8h9-jg8q](https://github.com/advisories/GHSA-qm7q-q8h9-jg8q) and
[GHSA-hrxw-jjj6-2g2j](https://github.com/advisories/GHSA-hrxw-jjj6-2g2j) until
Mermaid Tiny bundles an updated DOMPurify.

The CycloneDX inventory records the exact Python runtime resolution for the
reported interpreter and platform, the standalone vendor files and their known
embedded packages, and the CodeMirror inputs that contributed shipped bytes.
It excludes optional Python extras and contributor-only tools. Exact package
versions inside the prebuilt Mermaid bundle are limited to the retained upstream
notices. The upstream archive supplies no complete dependency manifest for the
minified bundle.
