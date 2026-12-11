# Frontend simplification RFC

**Status:** Proposed (replaces the closed [Rust evaluation](RUST_EVALUATION_RFC.md) as the primary performance and maintainability priority)

## Problem statement

The [Rust evaluation](RUST_EVALUATION_RFC.md) established that Python analysis completes full novels in 2.2–3.1 s and is not the bottleneck. The actual engineering and UX drag lives in the browser frontend (`src/lixity/ui/assets/`) and its localization surface (`src/lixity/locales/`).

### Measured baseline (v0.9.4)

| Surface | Measured size | Key structural cost |
| --- | --- | --- |
| First-party JavaScript | 56 files, 31,747 LOC | Concatenated globals; no module boundaries or static type checks |
| First-party CSS | 22 files, 4,882 LOC | `dashboard.css` (1,650 LOC) + `components.css` (1,045 LOC) |
| Vendored JS bundles | 9 files, 3.66 MB | `mermaid-tiny` alone is 2.85 MB; `codemirror-editor` is 534 KB |
| Global namespace coupling | 661 `window.Lixity*` references | Spread across 54 of 56 first-party JS files; load-order fragile |
| Split rendering paradigms | 3 concurrent styles | Preact+HTM in 5 files (94 calls); `document.createElement` in 40 files (521 calls); `.innerHTML` in 25 files (86 calls) |
| Duplicated plumbing | 3 `escapeHtml` defs; 28 `fetch()` calls | Local escaping/request/error logic duplicated across 13+ files |
| UI localization | 2,864 keys × 7 languages (20,048 strings, 1.60 MB) | Every new panel multiplies translation maintenance by 7× |

### Largest domain clusters

- **Research & dossiers:** 15 files, 8,929 LOC (`research-*.js`: 7,661 LOC across 13 files; `dossier-*.js`: 1,268 LOC).
- **Audio, speech & teleprompter:** 8 files, 5,732 LOC (`speech.js` alone is 3,470 LOC — 11% of the entire frontend; `teleprompter.js` is 1,139 LOC).
- **Manuscript reader, editor & links:** 3 files, 4,650 LOC (`manuscript-reader.js`, `manuscript-editor.js`, `manuscript-links.js`).
- **Dashboard & project chrome:** 4 files, 4,454 LOC (`dashboard.js` 1,698, `project-ui.js` 1,302, `project-overview.js` 805, `interactions.js` 649).
- **Analysis overlays & navigation:** 5 files, 1,970 LOC.

## Consolidation plan

### Phase 1: Shared primitives and automated hygiene (low risk, immediate)

1. **Deduplicate core utilities.** Consolidate `escapeHtml` (currently defined independently in `component-layer.js`, `desktop-bridge.js`, and `research-core.js`) and wrap the 28 raw `fetch()` call sites behind one shared JSON/error/abort client in `component-layer.js`.
2. **Enforce zero dead i18n keys in CI/local tests. Done:** `tests/test_localization.py::test_no_orphaned_workspace_label_keys` scans `src/lixity/` (respecting `scopedLabel(...)` prefixes and `*_one` plural pairs) and fails when orphaned keys accumulate across the 7 locale files. Do not add a second orphan-key test. *(31 verified-dead keys / 217 entries were removed alongside this RFC.)*
3. **Decompose `speech.js` (3,470 LOC) and lazy-load heavy optional bundles.** Only load `mermaid-tiny` (2.85 MB), `leaflet` (147 KB), and speech/teleprompter scripts when the user opens a dossier graph, map, or audio panel — never on initial manuscript load.

### Phase 2: Explicit ES modules via existing `esbuild` toolchain

Lixity already pins `esbuild` in `scripts/editor/` to bundle CodeMirror. Extending that same local build step to first-party UI scripts eliminates global script-order coupling without adding a framework or runtime dependency:

1. Convert the 56 global IIFE files incrementally into ES modules grouped by domain (`core/`, `manuscript/`, `analysis/`, `research/`, `audio/`), targeting **≤ 20 cohesive modules** and eliminating the 661 `window.Lixity*` globals.
2. Enable TypeScript `checkJs` (`tsc --noEmit --allowJs --checkJs`) on JSDoc-annotated modules to catch contract drift between Python JSON payloads and JS consumers before Playwright runs.
3. Emit deterministic, offline-safe bundles for both loopback serving and standalone read-only HTML exports (`asset_bundle.py`).

### Phase 3: Single rendering convention and tiered i18n

1. **Standardize interactive rendering.** Choose one rendering approach for new and refactored views: Preact + HTM (already vendored at 12.6 KB total and used in 5 files) for stateful panels, with `document.createElement` reserved only for low-level reader/editor DOM hooks. Ban new `.innerHTML` string-concatenation templates.
2. **Split i18n bundles by surface.** Separate core reader/analysis chrome (~600–800 keys) from optional research/audio/admin strings so standalone reports and initial loads do not ship all 2,864 keys inline, and review whether specialized internal diagnostic panels require 7-language parity.

## Constraints and non-goals

- **Offline-first & zero new Python runtime dependencies.** Built JS/CSS assets remain pre-built and packaged inside `src/lixity/ui/assets/`, keeping `pip install lixity` free of Node.
- **No SPA rewrite.** Keep server-rendered initial shell, native browser selection/find, and standalone read-only HTML export fidelity.
- **Preserve UX guarantees.** Every phase must pass `make check`, `make browser`, and the geometry/accessibility invariants in [AGENT_PROFILE.md](https://github.com/mfahsold/lixity/blob/main/AGENT_PROFILE.md#prevent-ui-clipping-and-layout-collisions).

## Exit criteria

- First-party JS reduced from 56 global files to ≤ 20 ES modules with zero `window.Lixity*` cross-file state.
- `speech.js` split below 800 LOC per module; `mermaid-tiny` and `leaflet` loaded on demand.
- Zero duplicate `escapeHtml`/HTTP wrappers; zero orphaned i18n keys verified by automated test.
