# Dashboard browser regression

`node tests/browser/manuscript-editor.cjs` starts a disposable synthetic native
workspace. It covers typing, undo across autosaves, return to reading with the
updated analysis, restored reader controls and focus, external-file conflicts,
and explicit recovery. A delayed recovery response must preserve newer typing.
Add `--firefox` for Firefox. The suite also mounts synthetic 50k/150k/300k-word
documents in the shared CodeMirror adapter and reports mount and six-keystroke
times as single-run observations. Desktop/mobile screenshots remain in temporary
storage.
The Python store suite separately checks persistence/recovery of a 300k-word
source. Real OS IME, screen-reader and power-loss tests remain manual gates.

`editor-features.cjs` covers localized search/replace integration, one-step
replace-all undo, reviewed comparison, cancellation and stale save rejection.
`editor-navigation.cjs` checks returning without edits, flushing a pending save
on close, and an external change that keeps the writer open in conflict. Both
accept `--firefox` and use synthetic native projects. They run in the analysis
browser group. The exact-revision `/api/manuscript-view` contract is covered
separately by `tests/test_manuscript_editing_http.py`.

Run after installing the Python development environment, Node.js 20 or newer,
and Playwright with Chromium. Install `axe-core` to run the audio direction accessibility
audit. `make browser-tools` installs the pinned Playwright 1.65.2, Chromium and
axe-core 4.14.1 into `$HOME/.local/share/lixity/browser-tools/`, outside the
product and repository dependency trees. The shared launcher discovers that
location automatically. Override `BROWSER_TOOLS_DIR`, `PLAYWRIGHT_VERSION` or
`AXE_CORE_VERSION` only while deliberately testing a tooling update.
Playwright and axe-core are optional tooling, not Lixity runtime dependencies.
The shared browser launchers mute desktop audio output in both Chromium and
Firefox. Media timing and analyser data remain available to synthetic playback
tests; the test browsers do not change the user's browser or system volume.

On managed macOS, run Chromium through the approved local runner. Launching
the same browser from a restricted shell can abort in `HIServices` application
registration before it loads a page. Repeat the suite through the approved
runner before diagnosing a Lixity regression.

### Optional Firefox on macOS

Install Firefox with the same Playwright package used for the Chromium checks.
On macOS 27.2.1, the pinned Firefox timed out before tests started.
The reader toolbar suite passed with the two temporary Firefox data directories
in the setup below. [Playwright startup issue](https://github.com/microsoft/playwright/issues/42768)

```sh
firefox_tools_dir="${BROWSER_TOOLS_DIR:-$HOME/.local/share/lixity/browser-tools}"
firefox_run_dir="$(mktemp -d "${TMPDIR:-/tmp}/lixity-firefox.XXXXXX")"
PLAYWRIGHT_BROWSERS_PATH="$firefox_tools_dir/browsers" \
  "$firefox_tools_dir/node_modules/.bin/playwright" install firefox
mkdir "$firefox_run_dir/app-data" "$firefox_run_dir/local-data"
MOZ_APP_DATA="$firefox_run_dir/app-data" MOZ_LOCAL_APP_DATA="$firefox_run_dir/local-data" \
  PLAYWRIGHT_MODULE="$firefox_tools_dir/node_modules/playwright" \
  PLAYWRIGHT_BROWSERS_PATH="$firefox_tools_dir/browsers" \
  node tests/browser/reader-toolbar.cjs --firefox
```

`manuscript-search.cjs --firefox` reports Firefox's scroll-linked rendering
advisory at source line 0. The suite still checks focus, visible results,
and every other console warning or error. [Firefox rendering advisory](https://firefox-source-docs.mozilla.org/performance/scroll-linked_effects.html)

`reader-audio.cjs` checks static chapter playback, seek/volume controls, explicit
track selection, WAV downloads and unchanged dossier disclosure at desktop/mobile
sizes. `--firefox` repeats it in Firefox. `audio-chapter-import.cjs` exercises the
native, source-bound WAV import with a synthetic project and muted playback.

`reader-toolbar.cjs` loads the real native Write entry and checks fully localized
toolbars in all seven languages and both themes. German and English cover all sampled
widths. Use `--exhaustive` to extend this coverage to every language.
At 320, 375 and 390 CSS pixels the suite repeats the mouse checks with touch
emulation. After tapping Analysis, the metric picker must be reachable and at
least two lines of the first sample paragraph must remain visible.
It also checks appearance controls, bounded focus controls, keyboard exit and
aligned dossier actions. Desktop tools compact according to available toolbar
width; mobile tools may wrap to preserve accessible actions.
Use `node tests/browser/reader-toolbar.cjs --firefox` for the same checks in Firefox.
`teleprompter-scroll.cjs` checks long-paragraph selection, chapter synchronization
and continuous automatic scrolling.

`dossier-return.cjs` checks exact dossier/passage returns and retained drafts at
desktop/mobile sizes. It also checks that the desktop return follows passage
visibility on scrolling and viewport resizing, while the mobile bar stays stable.

`teleprompter-context.cjs` checks lazy, project-bound context loading and clearing
previous speech context on reopening without audio capability.

`teleprompter-plan.cjs` checks canonical speech-plan reading text, safe literal
markup, IPA ruby, all range cues and structured/pause-only direction, preserved
selection and explicit stale-plan fallback at desktop/mobile widths.

`tooltips-dialog.cjs` checks readable, unclipped keyboard and pointer help inside
the shared native dialog at desktop and mobile sizes. It runs in
Chromium by default; `node tests/browser/tooltips-dialog.cjs --firefox` runs the
same geometry checks when Playwright Firefox is installed.

`audio-loading.cjs` holds the initial project audio response and verifies that
recording cannot begin before the current reading text arrives. A failed load
keeps capture disabled with an explicit error; closing and reopening retries.
It uses a synthetic native project at desktop and compact viewport sizes.

`audio-microphone.cjs` checks mixer-to-device association, actual gain limits,
unknown hardware state, explicit mixer updates and calibration without implicit
gain changes. All hardware status and mutation requests are synthetic; it never
records sound or changes the host mixer.

`audio-references.cjs` checks saved-recording names, missing/unnamed references,
selection persistence and readable recording labels in profiles, direction and
export previews across all seven locales at desktop and mobile widths.

`audio-probe.cjs` uses a disposable synthetic native project to exercise the
project voice probe at 1440, 320 and 2560 pixels. It generates a manuscript-derived
script, checks the 3–6-part bound and viewport geometry, imports a confirmed
synthetic WAV/transcript for every part, verifies that retention permission and a
1-based fallback are explicit, and checks that only the complete set is uploaded.
It then reopens the voice library, checks the set label and part count, counts
the per-part playback controls, and opens one part. The suite never starts a speech
worker, records a physical microphone or uses private fixtures. It does not test
ASR, perceptual quality, speaker similarity or actual multi-part synthesis.

`audio-phonetics.cjs` checks the reviewed format-5 upgrade, retained voice profiles,
named author references, separate IPA overrides, bounded profile/range prosody,
inheritance and JSON export at desktop/mobile widths. Free-text delivery remains
exportable but cannot be silently synthesized by a model that does not support it.
The fixture uses synthetic silence and never starts a speech worker.

`audio-take.cjs` validates portable PCM WAV/JSON metadata and transcript status.
`audio-take-studio.cjs` checks context-bound studio handoff, explicit transcript
confirmation, corrupt-import draft retention and the single reference-save path
with synthetic audio at desktop/mobile widths.
`teleprompter-take.cjs` uses synthetic capture to check visible microphone failures,
transcript editing, paired downloads/import, preservation on invalid input and
context-bound handoff. Pending permission and validation results cannot cross
project changes. Test audio is never played.

`audio-export.cjs` covers passage/chapter/manuscript JSON/SSML downloads,
reviewed settings migration, configurable external profiles, synthetic HTTP
speech responses, local recording/transcript comparison, export-only controls
and first-time Dutch provider configuration at desktop/mobile widths. It never
calls a real provider or uses private manuscript/audio fixtures.

`audio-permission.cjs` exercises the actual browser `getUserMedia` API against
native HTTP response headers. Chromium supplies a synthetic microphone device;
browser permission is granted or denied explicitly without replacing the API or
relaxing Permissions-Policy. It checks the workspace-scoped AudioWorklet URL,
24 kHz mono PCM WAV storage, reference activation and a warning-free granted
path at desktop/mobile widths, plus actionable permission-denial feedback.
This suite is in the everyday fast group so policy regressions cannot hide behind
the synthetic stream used for deterministic lifecycle tests.

`audio-recording-diagnostics.cjs` checks inline recording states and failed-start
console diagnostics with debug logging disabled, distinguishing audio-context
initialization from microphone permission failures. Synthetic failures include
private-text sentinels to verify that the scoped client diagnostics and logs
omit error messages and user content. It never requests a physical microphone;
test browsers remain muted.

`audio-studio.cjs` checks distinct audio tabs, keyboard navigation, contextual help,
permission refusal and retry, synthetic Web Audio recording, completed-take
playback, exact reviewed-transcript saves and microphone cleanup after stopping,
closing or a delayed permission response. It also audits each dialog tab with
axe-core when available and retains incomplete checks alongside violations.
Run `node tests/browser/audio-studio.cjs --firefox` with the matching optional
Playwright Firefox browser installed to exercise the same synthetic native flow
in Firefox. The default command continues to use Chromium.
`audio-player.cjs` checks the shared timeline, volume, real frequency
spectrum and unavailable Web Audio fallback. Both cover desktop and narrow mobile
layouts without requesting a physical microphone; captures stay under `/tmp`.
For a focused repair loop, `node tests/browser/settings.cjs --native-speech`
runs the native audio portion alone, including all seven desktop/mobile locales;
the default command still runs the full settings suite.

```sh
make browser          # everyday core surfaces (fast group, 3 workers)
make browser-changed  # only the suites affected by modified git paths
make browser-full     # every suite, run before a release (3 workers)
# or: python3 scripts/run_browser_suites.py --area research --jobs 3
# or: python3 scripts/run_browser_suites.py --area audio --jobs 2
```

The release rehearsal runs `manuscript-editor.cjs` on synthetic projects.
Its long manuscript contains the same paragraph twice. The test changes the
last occurrence, edits the preview and continues typing in the adopted draft.
It checks both the cursor position and the unchanged source file.

`warehouse-author.cjs` exercises the complete, disposable Warehouse 4 example
via the real local server. It follows the passage explanation, compares an
unsaved revision, saves and reopens it, then follows a retained research link
to its pinned version. Run it with `--only warehouse-author` or as part of the
[release rehearsal](../../CONTRIBUTING.md#rehearse-a-release-and-review-the-results).

`--list` prints the suite names, `--group fast|full` selects the everyday core
surfaces or everything, `--area NAME` runs one surface (`docs`, `research`,
`analysis`, `audio`, `project`, `sharing`, `tokens`), `--changed [BASE]` maps modified git paths
to the affected areas (falling back to the full set when a shared foundation
changed), `--jobs N` runs independent suites in parallel, `--only NAME`
selects suites and `--start NAME` resumes after a failure.
Audio profile, provider and capture changes select the audio area, including
the Teleprompter, recording, playback and settings. Product tour sources
select the website area, including playback, captions and media links.
Shared project configuration and the desktop host, sidecar and bridge select
all suites even in a mixed change. Native desktop commands select the audio,
project and sharing areas. Use the [native desktop checks](../../desktop/README.md#rust-and-native-webview-checks)
to verify the actual OS bridge and WebView.
After a parallel run, the runner reports all failed suites with an `--only`
command; completion order does not define a safe `--start` position. Repeat
the full suite before a release after fixing a failure.

### Writing resilient suites

- Bound every custom promise (held-route gates, pending-save markers) with
  `awaitHeld` from `support/await-held.cjs`; an unbounded await once hung a
  suite for twenty minutes instead of failing. Playwright's own waits already
  time out, custom promises do not.
- Keep `waitForFunction` predicates total: use optional chaining
  (`querySelector(...)?.value`) so the first poll before an element exists
  reports "not yet" instead of throwing on `null`.
- Load synthetic pages in production bundle order (vendor Preact/HTM before
  `component-layer.js`); the packaged page always does, and several modules
  now degrade instead of merely tolerating a missing predecessor.
- After a click that lazy-loads a bundle, wait for the opened surface
  (`locator.waitFor()`) before asserting on it; the click resolves before the
  bundle has loaded, let alone opened anything.
- Python fixture snippets embedded in suites are import-checked by
  `test_browser_fixture_python_imports_resolve`; renamed `lixity` modules
  fail there instead of at suite runtime.

The runner enforces a per-suite wall-clock budget
(`--suite-timeout`, default 900s or `$LIXITY_BROWSER_SUITE_TIMEOUT_S`):
an exceeded suite's whole process group is terminated and reported with
exit 124, including any partial output. Parallel failures are retried once
in isolation (`--retries`, default 1) and a pass on retry is reported as a
suspected contention flake, never silently absorbed. Timer-sensitive suites
should still be diagnosed alone (`--only NAME --jobs 1`) before a failure is
attributed to the product.
The manually dispatched `browser` workflow accepts an optional space-separated
`suites` input for focused GitHub-runner debugging (`--jobs 3`). Release and
`rc.yml` gates shard the full suite across four hosted runners on the selected
commit. The jobs use Microsoft's digest-pinned Playwright Noble image for
Chromium and its system libraries. Keep the image version and the installed
Playwright npm version in sync when updating the workflow. Before starting the
suites, the workflow launches Chromium through the same helper they use,
requires axe-core to resolve, and records the three tool versions. The hosted
launcher uses the bundled full Chromium headless channel, so the microphone
suite exercises Chromium's permission implementation.

For the equivalent local run, use
`make browser-full PYTHON=python BROWSER_JOBS=2 BROWSER_ARGS="--shard ${SHARD}/4"`.
`--shard INDEX/TOTAL` assigns suites in descending
estimated duration to the shard with the lowest estimated workload. Each shard
queues its longest suites first. All four shards together run every suite once.
Use `--list --shard INDEX/TOTAL` to inspect a shard's assignments.

The weights in `scripts/run_browser_suites.py` use the slowest observed wall
time per suite across three successful full-matrix release runs with two workers
per shard, rounded up to seconds. An unmeasured suite gets 49 seconds, the
rounded-up upper quartile of those weights. The latest retained full run completed
all 105 suites, with shard times of 405–555 seconds. The newly registered
`audio-probe.cjs` is not part of those timings and uses the unmeasured-suite
fallback until a comparable full run supplies its duration. Replaying the
recorded per-suite times
with the updated weights gives an estimated 453–494 seconds, excluding setup
and harness time. A hosted run is needed to measure the new assignment because
different pairs of suites can contend for resources.
[Release run 43936636750](https://github.com/mfahsold/lixity/actions/runs/43936636750) ·
[Release run 43955134184](https://github.com/mfahsold/lixity/actions/runs/43955134184) ·
[Release run 45481787784](https://github.com/mfahsold/lixity/actions/runs/45481787784)

To refresh the weights, download `browser-evidence-*` from comparable successful
full-matrix runs. Use `suites[].seconds` from all four passing `results.json`
manifests in each run. Update the table, the source run IDs and the upper-quartile
fallback, then run `pytest tests/test_browser_runner.py -W error -q` in the dev
environment to check coverage and estimated balance.

Passing `--diagnostics NEW_DIR` (or `LIXITY_BROWSER_DIAGNOSTICS`)
writes an incremental `results.json` manifest, `<= 128 KiB` role-sanitized
synthetic log tails per process, and at most 4 runner-owned PNG captures
(`<= 2 MiB` each, `64 MiB` total) from failed processes only; `--summary DIAGNOSTICS_DIR`
validates that manifest and prints a Markdown summary. Full synthetic fixture
workspaces stay temporary and are not retained in the evidence bundle.
For synthetic native server fixtures, this mode also forwards the production
`audio_operation` record into the suite log. Retained fields are the generated
diagnostic ID, route, operation, HTTP status and duration. Match the ID to the
response header when investigating an audio failure. The harness test exercises
the allowlist with synthetic values and verifies that unrelated stderr and request
contents stay outside this stream.

A failed Git comparison, including an invalid `BASE`, stops selection with an
error. Shared support files and runner changes select all suites, as do unknown
or deleted suite paths; they never silently select zero tests. Only an exact
registered root-level suite path selects that suite alone. Selection is an
iteration aid, not a substitute for the complete pre-release run.

Shared jump and tooltip changes select the full set: they affect research,
dialogs and the generated demo as well as the manuscript surface.
The `sharing` area covers the reading-website exporter, prepared transport,
reader/companion rendering, publication settings and public examples. Use
`--area sharing` for those boundaries; shared UI foundations still select the
full set.

Completed runs end with a summary of completed/selected suites, passed, failed,
not run and elapsed time. Failures include a sorted list of suite names and exit
codes. Sequential runs stop at the first failure; parallel runs finish all
selected suites before summarizing. A failed run retains a nonzero exit code.
The five slowest completed suites are reported immediately before the summary;
`--durations N` changes that count and `--durations 0` disables it. Durations are
wall times, including contention from other workers, not isolated benchmarks.
Compare equivalent selections and worker counts before changing coverage. This
report reflects the current run. Shard selection uses the versioned weights.

Before starting suites, the runner executes the support directory's Node tests.
These check disposable-server startup, malformed readiness data, early exits,
timeouts and cleanup. Research-status support tests cover pending-only sharing,
exact-context isolation, explicit refresh, failed-read retry and mutation invalidation.
`--list` only lists suites. Native-server helpers keep
readiness and termination handling shared without replacing the real HTTP flows.
Large Python-generated JSON fixtures use a disposable file-backed transport.
Complete dashboard HTML and bundled assets are retained without a fixed stdout
pipe budget; success, generation failures and malformed JSON all clean up files.
After staging, public-docs and visual-consistency checks remove their site copies
even if browser launch or assertions fail; screenshots remain available in the
reported artifact directory.

Public-docs checks also bound product previews, preserve their complete aspect
ratios and native full-size links, and verify the desktop introduction layout.
Lazy images are inspected after scrolling to them and decoding their bytes.
A held image response checks reserved preview space and stable following content.

Localized suites retain all seven languages at desktop and mobile widths for
rendering, labels and submitted machine values. Language-independent interaction
and conflict scenarios run once per relevant viewport. Native server saves and
intercepted responses cover different boundaries and remain separate.

The project-structure suite exercises local print and digital file checks,
independent proof confirmations and resets when the saved edition changes.
The workshop, teleprompter and dossier suites check that both halves of each
visible standalone dropdown arrow fit inside the reserved padding. The workshop
also measures every language name in the rendered control's font.

The project-structure suite checks the native read-only overview in seven locales,
desktop/mobile navigation, literal filenames, encoded output downloads, stale
project rejection and mismatched research contexts. Synthetic source, settings
and output bytes must remain unchanged after inspection.

The audio-pronunciations suite edits and filters synthetic pronunciation entries
at desktop and mobile widths, checks duplicate/draft guards and verifies saved
project settings retain unrelated replacements, including keys containing `=`.

The audio-profile-delete suite uses a synthetic native project at desktop and
mobile widths. It checks that referenced profiles remain selectable, removing an
unreferenced profile is a visible draft, and saving persists the removal.

The structural-coverage suite renders missing and partial chapter measurements
in all seven locales on desktop and mobile. It checks that unavailable results
are explained and not shown with success badges.

The anchor-navigation suite checks real nested scroll areas, short mobile
viewports, single arrival feedback, superseded jumps and live reduced motion.
Dossier-return uses a disposable native archive to check exact returns, saved
revisions, drafts, stale contexts and the same visible return control through
responsive changes. Contextual-help exercises localized hover/focus help, actual
keyboard bindings and the scrollable reading-settings reference, including its
first visible frame after resizing a closed menu to a short viewport. Typography-
localization checks complete prose heading roles, noncompounding code sizes,
intentional font roles and real source toolbars in all seven languages.

The scroll-regions suite checks six-row and long chapter charts in seven locales,
desktop/mobile and both themes. It samples the rendered final bar to detect faded
data, then verifies real keyboard, wheel and touch scrolling. Native `scrollend`
separates inputs so an unfinished keyboard animation cannot overwrite a wheel
result. Screenshots use only synthetic text.

The section-navigation suite checks shared analysis links and actual dossier
headings, compact current-section orientation, duplicate headings, nested scroll
areas and reduced motion in all seven locales. The analysis-scope suite combines
declared register/POV filters with FDR selection, reset and exact hidden-row jumps;
the whole-manuscript reference must remain unchanged.

The metric-overlays suite checks all seven paragraph metrics, raw-value/direction
markers with a clear prose background, independent counted-text/comparison
switches, Focus restoration, unavailable and valid zero results, Analysis Off,
and preserved native selection/source identities.
The analysis-evidence suite additionally checks exact verified text ranges,
hover, touch and keyboard inspection, Unicode offsets, asynchronous cancellation,
search/research mark coexistence and explicit unavailable mappings. Its geometry
check counts repeated rectangle reads rather than setting a wall-clock threshold.
The linguistic-reference suite uses manually annotated original-language literary
excerpts from `tests/fixtures/literary_reference.json`. It compares actual CLI,
backend and displayed counts, units and source ranges in all seven languages,
NFC/NFD forms and desktop/mobile viewports. It also checks distinct corpus/profile
scopes and keeps a new mobile explanation's count visible after navigation.
These are bounded counting and rendering regressions; scientific interpretation
and unresolved linguistic limits stay centralized in
[`docs/STABILITY.md`](../../docs/STABILITY.md#core-validation-status).
The analysis-triage-layout suite checks the native decision list at 1440, 1280,
1024, 768 and 320 px: readable action dimensions, columns/cards fitting the
available pane and keyboard navigation without manuscript writes.
The shared **Paragraph details** entry opens the existing context inspector, with
separate **Explain measurement** and **Research for this passage** actions. Native desktop
and mobile checks cover localized sentence word counts, paragraph comparison
scope and explanation opening when the mobile inspector moves prose offscreen.
Its disposable native first-entry flow enables Analysis through the visible control
without preselecting a metric, then checks the directly visible selector and
independent switches, compact quote/count cards, separate paragraph comparisons,
collapsed method guidance, direct inspection from Off or Focus reading, deliberate
None/disabled displays, keyboard operation and restored preferences across reloads
at 1440 and 320×480 pixels.
Analysis-navigation also checks the shared chapter measurement dialog from
heatmap cells and style-space loadings: all 16 metrics, chapter retention,
chapter-only layer limits, explicit manuscript navigation, metric switching and
Escape/focus restoration without writes.
Missing browser identity-verification support remains distinct from a hash mismatch.
The decision-review suite reads exact decision/dossier versions side by side,
stacks them on mobile, and checks read failures, late root-bound responses and
the existing guarded acknowledgement/reopen writes.

The claim-evidence-actions suite exercises empty evidence, the existing claim-bound
composer and source-search handoff without saving. It checks preserved drafts,
read failures/retry, stale responses and read-only capability boundaries at desktop
and mobile widths. Research-presentation checks all five authored record types
in seven locales: current entries by default, explicit earlier pins, a collapsed
lazy version list that never selects a record implicitly, one change reason,
localized fields, optional values and keyboard tab changes with retained drafts.
The list-filters suite also covers genuinely empty collections,
arrival of the first records and filters with no matches; failed reads remain
distinct from accepted empty results.

The pages-analytics suite intercepts the public origin and GoatCounter pixel
endpoint; no real counts are sent. It checks page paths and fixed link events,
privacy preferences, disabled configuration, failures and untrusted query data.
The actual generated demo runs under its reviewed CSP at desktop and mobile
widths. The suite checks the event emitted when a prepared PDF link is activated,
installation navigation and the read-only controls. The PDF click test cancels
the browser download and asserts the pixel for the link activation.
[Measurement architecture](../../docs/ARCHITECTURE.md#public-website-measurement)

`scripts/browser_tools.cjs` probes common local Playwright and Chromium
locations automatically; `PLAYWRIGHT_MODULE` and
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` remain optional overrides.
`PYTHON_BIN` optionally overrides `.venv/bin/python`, and all browser suites honor
`PYTHON_BIN` before falling back to `.venv/bin/python` (checked by
`tests/browser/support/python-entrypoints.test.cjs`).
The public Docs, homepage tour, language, typography and visual checks use the
same staging fixture, which runs the Pages build allowlist independently for
each suite. Staged files are temporary. The screenshot folders remain available
for inspection after the suites finish.
The style-space test generates a synthetic manuscript, checks canvas interaction,
keyboard/touch rotation and zoom, semantic chapter-score links with JavaScript
enabled and disabled, tooltip escaping, idle rendering, touch targets and mobile
layout, and prints its temporary screenshot
directory. It does not read any private manuscript or contact a server.
It also checks the shared band/deviation/FDR/paragraph legend and two-chapter
cutoff notice in all seven locales at 1440 and 320 px, plus the rank projection's
visible regularization notice. These checks establish rendering and interaction,
not statistical calibration.

The debug test uses an intercepted synthetic host. It checks explicit enabled
and disabled preferences across reloads, window/server defaults, unavailable
local storage, API diagnostic gating and desktop/mobile rendering. Browser
API logs retain request metadata without response contents. Preferences do not
change server logging. Backend request/error UTC timestamps
are checked separately in `tests/test_server_debug.py`.

Browser suites are local-first: run `make browser` after UI changes and before
preparing a release. Hosted runs keep
`browser-evidence-<run_id>-<attempt>-shard-<index>` for seven days. Each bundle
contains `results.json`, bounded logs and runner-owned PNGs from failed processes.
The job summary identifies the source commit and each setup stage's outcome. The
suite step has its own 20-minute deadline inside the job budget so a timeout can
still leave time to upload the last saved state. Full fixture workspaces stay
temporary. The manual `research-platforms` workflow covers macOS and Windows.

The research test starts its own disposable loopback server and archive. It checks
persistent New/Open/Show guidance actions after dismissal and in a loaded project,
server-local file/folder opening with an empty manuscript, file-picker and drag/drop
import (including preserved submitted bytes), cancellation, failed submit recovery,
and standalone capability gating. It also covers source/dossier detail views,
claim/evidence/decision creation, unavailable archive state, withdrawal and purge.
It renders all seven workspace languages at 320 pixels and also checks desktop
and 390-pixel layouts. It leaves screenshots under `/tmp/lixity-research-ui-*` and
stops its server on completion. It does not select or alter a running user project.
Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to use an existing Chromium installation.

The list-filters suite uses a disposable synthetic archive. It checks source and
dossier metadata matching, inert titles, preserved detail DOM, no API requests
while typing, delayed list refresh, complete association options and their
selected values. It inspects all seven languages at 1440 and 320 pixels and saves
screenshots under `/tmp/lixity-list-filters-*`.

The research-chronology suite checks the read-only claim timeline, explicit
cause/effect saves and revisions, keyword evidence selection, stale project and
draft responses, and inert data in all seven languages at 1440 and 320 pixels.
It uses a disposable archive and retains only temporary synthetic screenshots.

The ui-usability suite holds real synthetic HTTP create responses to check
single pending saves, preservation of newer drafts, nearby feedback, guarded
matrix downloads and shared keyboard tabs. It also checks reversible creation
disclosures, retained drafts, innermost Escape/focus, reduced-motion arrows and
plain dossier excerpts with line/table boundaries. The publication-settings suite uses
the existing Settings endpoint to check explicit metadata, fresh save tokens,
stale-token refusal, pending drafts and seven localized desktop/mobile forms.

The project-controls suite checks manuscript file/drop selection and inert
filenames, explicit native import confirmation, the existing embedding load
payload, persistent New/Open/guidance across the three views, and the initially
explicit NDA capability gating. Its synthetic examples and intercepted
requests exercise desktop/mobile layouts and seven languages. A native synthetic
workspace also checks actual worker model identity, an unknown model, refresh,
and preserved project navigation at desktop and mobile widths. Screenshots stay
under `/tmp/lixity-project-controls-*`.

The manuscript-pdf suite checks the native manuscript download controls in all
seven locales at 1440 and 320 pixels. It verifies explicit project-bound requests,
exact downloaded bytes for all five layouts, pending controls,
inert error messages, refused non-PDF responses and retry without losing the
chosen layout. Empty projects keep a disabled action; standalone and embedding
reports without the capability expose none, and disabled JavaScript prevents
incomplete form submission. Intercepted cases use synthetic responses; an additional
disposable native server verifies real PDF composition, extracted text and
unsupported-math rejection without changing the manuscript. For opening
samples, check an empty count, layout switching, the displayed source digest,
refusal to export the entire file and two numbered sheets without the ending.
The same native fixture prepares an explicit recipient, requires a synopsis,
compares the retained sample with the direct download, checks the separate
synopsis and bio and exercises reuse in the project menu. Verify that only
an exact page count blocks a mismatch and changing recipients clears bio consent. Open the preview, switch
documents, check inline responses and return focus without a download. At both widths the keyboard
test opens submission history, tabs to the event type, adds a follow-up and
removes it. Check focus after both operations and a separate row for each field.
Screenshots
and downloaded fixtures stay under `/tmp/lixity-manuscript-pdf-*`.

Run `node tests/browser/manuscript-links-native.cjs` for the real native quote–claim
save flow. It starts a disposable loopback server and synthetic archive, renders
the actual dashboard, and saves distinct quotes at 1440 and 320 pixels with
explicit retention. It checks exact codepoint offsets around an astral character,
current claim-version pins, archive format 7, real review reads, inert HTML-like
text, search-highlight overlap and lazy paragraph reopening, then validates the
saved records through a fresh repository read. Manuscript bytes remain unchanged;
no HTTP responses are mocked and screenshots stay under
`/tmp/lixity-manuscript-links-native-*`.

Run `node tests/browser/project-switch-native.cjs` for the real native project
switch regression. Two synthetic projects have distinct configured titles and
manuscripts; Alpha starts with an explicit startup title override. Actual Open
Project submission and reload at 1440 and 320 pixels must select Beta's source,
research root, heading and NDA project-name field, while reopening the same
project retains its explicit override. The test checks manuscript/config bytes
stay unchanged and no NDA is generated or downloaded. It mocks no responses and
keeps screenshots under `/tmp/lixity-project-switch-native-*`.

The workspace-reader suite checks the optional manuscript/dossier companion
view in seven locales at desktop and mobile widths. It verifies context-bound
reads, a read-only dossier, safe rendering, retry, restored analysis panels and
retained manuscript state. Screenshots stay under `/tmp/lixity-workspace-reader-*`.

The workbench-transitions suite checks explicit passage requests for Values and
Dossier at 1440, 390 and 320 pixels: the requested context is visible, closing
returns to the requesting paragraph with its keyboard focus, and desktop view
navigation retains the passage. Normal-motion cases deterministically hold the
opening layout frame while reversing or changing Analysis, and check deliberate
scrolling after a tool settles. Other cases cover tool switching and a live reduced-motion preference change. Source identity,
overflow, runtime errors and unintended writes remain checked throughout.
Screenshots stay under `/tmp/lixity-workbench-transitions-*`.

The manuscript-reader suite checks the continuous manuscript, explicit **Analysis**
On/Off layer and comparison overview in seven languages at 1440 and 320 pixels. Synthetic
paragraph text and source anchors must remain identical across modes, contextual
tools and companion changes. It exercises ellipsis/right-click/keyboard menus,
focus restoration, paragraph Values, reversible marker drafts, exact selection
transfer into the existing claim dialog, text size, width/spacing preferences,
focus mode and desktop pointer/keyboard divider adjustment. The reader must not
introduce horizontal page overflow or implicit writes; text resembling HTML stays
inert. Screenshots remain under `/tmp/lixity-manuscript-reader-*`. These cases
verify the browser behavior they exercise, not prose-editing capability or full
accessibility conformance.

The passage inspector names the source lines and routes saved-association review
to that paragraph. Local **Passage values** remains independent of global
Analysis, including overview return; the English 390-pixel touch case also
returns from research with the local tool intact.

The manuscript-selection suite covers delayed first-review responses and
annotation changes while native text remains selected, including backward
selections, UTF-16 offsets around emoji, cross-paragraph ranges and transfer
into the existing claim dialog. Its disposable native projects verify that
continuous reading does not request manuscript review before research setup,
that same-page initialization enables review, and that switching projects does
not reuse the previous archive's initialization state.

The dossier-claims suite uses a disposable native research archive to read the
current claim associations from dossier detail and the companion reader. It
checks titled rows, author-assigned review states, saved versions, inert titles,
shared claim history, empty lists, retry and delayed/wrong-root responses in
seven locales at 1440 and 320 pixels. It makes no research writes through the UI;
synthetic screenshots stay under `/tmp/lixity-dossier-claims-*`.
It also checks dossier notes/citations sections and project-wide record routes;
opening the full Claims list preserves an unsubmitted claim draft.

The research-selection suite uses a disposable synthetic archive to select
source text and prepare an evidence draft. It checks selection boundaries,
Unicode offsets, unavailable sources, project changes, explicit save and the
full retained passage's immutable citation. Screenshots and fixtures stay in `/tmp`.

The research-status suite holds real native reads at 1440 and 390 pixels to
verify shared startup observations, fresh explicit refresh and safe settlement
order. Leaving and returning to a token context cannot reuse its departed pending
read. The journey performs no writes and preserves synthetic project bytes;
screenshots stay under `/tmp/lixity-research-status-*`.

The research suite also exercises native record revisions: edit and history for dossiers,
claims, evidence links and decisions; cancellation; concurrent and failed saves
that preserve drafts; newer-source notices with original quotations retained;
and history dialogs across all seven locales at 320 pixels.

Grouped revisions cover explicit draft selection, replacement and removal;
cancelled review; stale previews and guided conflict resolution; failed saves;
and one atomic save with preserved reference pins. Drafts remain local to the
browser tab until submitted.

It also checks localized OCR status/fallback labels and imports a source with an
origin URL.

The research suite also filters search to current dossiers, verifies typed
revision results without source-citation actions, opens their revision viewer,
and captures the search view at desktop and mobile widths.

The research suite also mocks the Zotero local bridge: collection filtering,
attachment inspection, inert external titles, retention consent and instance-bound
capture, a fully mapped archive with direct import hidden, and continued evidence
access while Zotero is unavailable followed by successful retry. It renders the
Zotero controls at desktop and mobile widths. These
fixtures do not establish compatibility with a running Zotero installation or
validate a real library migration.

The docs suite stages the Pages publication set and loads the homepage, all
guides and articles, blog index and public reports through intercepted local
routes at 1440, 390 and 320 pixels. Representative homepage, guide, article and
report surfaces also cover light/dark themes with JavaScript enabled and
disabled. It checks canonical URLs, assets, console
errors, overflow, navigation, heading order and explicit content-image dimensions.
The read-only example also exercises keyboard paragraph expansion, filters,
chapter links and chart controls, with no API or external requests. Screenshots
stay under `/tmp/lixity-public-docs-*`.

The project structure suite opens the edition form and compares real chapters at
1440, 390 and 320 CSS pixels. It captures the expanded states and measures
separation between controls and between captions and fields. The chapter audio
suite also checks spacing between the listening edition actions.

The visual-consistency suite compares shared color roles between Pages and a
synthetic dashboard in light/dark mode at 1440 and 320 pixels. It checks primary
action contrast and target size, keyboard focus, reduced motion, increased text
spacing and theme switching. Paragraph chips and dimension controls are measured
with mouse/coarse pointers, including pressed paragraph targets. Screenshots stay
under `/tmp/lixity-visual-consistency-*`.
These targeted checks are not a full WCAG conformance audit.
The same suite checks short-window project dialogs: focused fields remain
visible, optional controls and footer actions remain reachable, disabled
buttons do not acquire enabled hover feedback, and switching project tabs
does not reset the separate research revision editor.

The analysis-overview suite checks the reversible manuscript-measurements
disclosure, retained values and open state, complete bounded flag lists, explicit
To-do draft/cancel, keyboard scrolling and pinned chapter/character identity. It
distinguishes measured zero from unavailable chapter comparisons in seven locales
at 1440 and 320 pixels, and checks expanded standalone values without JavaScript.
Screenshots stay under `/tmp/lixity-analysis-overview-*`.

The analysis-navigation suite checks section selection at the page bottom,
hidden targets, keyboard paragraph/chapter focus, nested disclosure reveal and
hidden Style-tab routes. Its combined desktop keyboard and narrow touch
journey checks measurement changes, reachable difference counts, filtered
chapter jumps, manuscript-order navigation and the return from a suggested
tense finding to its visible passage control. An empty tense filter has an
action that preserves the selected measurement. Normal/reduced-motion
journeys preserve the passage position, suspended Values and unrelated toolbar
focus. Seven desktop/mobile locales check the spacing and keyboard access of
the overview controls. Synthetic screenshots stay under
`/tmp/lixity-analysis-navigation-*`; browsing performs no writes.

The analysis-narration suite retains all 17 synthetic dialogue chapters in
manuscript order, including measured zero, and exercises bounded keyboard
scrolling and the final chapter route. It checks localized pacing ASL units,
relative bar-scale guidance and reversible Hook heuristic help in seven locales
at 1440 and 320 pixels. Screenshots stay under `/tmp/lixity-analysis-narration-*`.

The scenes suite renders seven locales at desktop and mobile widths. It checks
actual per-scene observations, inert project labels, direct comparison-row routes,
grouped keyboard-operated disclosures, readable bounded scrolling tables and
unavailable values. Screenshots stay under `/tmp/lixity-scenes-ui-*`.

The settings suite uses synthetic intercepted responses and disposable native
projects. It verifies locale-safe values, validation before submission, reset
without saving, FDR row filtering, mobile layout and the title's serif font. For
audio races, a real ready-status response is held until the target or manuscript
context changes. The test waits until the browser has consumed it before asserting
that audio stays hidden. A separate renderer gate keeps cancellation in flight;
neither check relies on a fixed inference delay.

The register-settings suite uses a disposable native project to verify register
and chapter-assignment saves, target validation, duplicate removal, inert names,
unchanged manuscript bytes and preservation of newer rows during pending saves.
It renders seven locales at 1440 and 320 pixels; screenshots stay under
`/tmp/lixity-register-settings-*`.

The layout test covers every panel at 1440, 768, 390 and 320 pixels, including
long chapter strips, consistent panel spacing, readable scrolling tables,
expanded settings/paragraphs and keyboard-accessible chapter matrix tooltips.
Synthetic screenshots are written to `/tmp/lixity-layout-*.png`.

The overlay-layout suite checks seven locales with synthetic documents. It covers
the sidebar control beside product identity, stable disclosure state and focus
after resize; reading settings at 390/320 by 480 pixels with enlarged text;
paragraph-action clearance at 901/1024 pixels and split limits; reachable revision
Close; and long provenance text wrapping. It records no manuscript writes and
keeps screenshots under `/tmp/lixity-overlay-layout-*`. The tooltip suite separately
checks updated action text and dismissal on nested scroll/resize.

The NDA draft suite checks the five-field form in seven languages at desktop
and mobile widths: local-calendar defaults, validation, inert preview, pending
and failed requests, private logging, reload behavior and exact PDF/TXT download
bytes. It uses intercepted synthetic responses and writes only under
`/tmp/lixity-nda-draft-*`. For download assertions, use a Chromium executable whose
temporary files are visible to Playwright; Snap's private `/tmp` can cause
`download.saveAs` to fail with `ENOENT`. The existing
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` override can select a bundled Chromium.

The setup-guide suite checks explicit OCR/Zotero metadata requests without an
archive, no automatic diagnostic calls, connection/readiness distinctions,
inert advanced messages and seven-language desktop/mobile rendering. It performs
no installation, configuration write or library/attachment browse.

The manuscript-search suite checks unopened paragraph contents stay outside the
live document, text precedes the collapsed Values disclosure, closing releases
rendered text, and the complete embedded manuscript remains searchable. It also
checks style-tab selection, keyboard navigation and existing metric jumps at
1440 and 320 pixels, including inert manuscript text containing a script terminator.
The loaded review entry opens a real passage with keyboard focus and links to
existing chapter/rhythm views. The setup suite also checks the empty-analysis
import shortcut without submitting or retaining a file.

The project-history suite checks recent-project links and clear history at
desktop/mobile sizes in seven languages, including blocked storage, malformed
entries, cancellation and unsuccessful opens. The decision-acknowledgement suite
checks exact displayed-version tokens, explicit applied/reopen actions, failed
requests preserving the view and stale/withdrawn warnings. Both use synthetic
fixtures and never connect to a running user's project.

The minimal-workflows suite checks explicit marker Save/Cancel, failed requests
with retained notes, duplicate-submit prevention, paragraph filter reset and
the one native analysis action at desktop/mobile widths in seven languages.

The dossier-images suite uses a disposable research archive and synthetic PNG/JPEG
files. It checks local preview and cancellation, byte/pixel limits before decoding,
atomic attachment, exact saved-version conflicts, full/section/history rendering,
withdrawal/purge placeholders, keyboard enlargement and inert hostile metadata.
No external image is fetched and no running user project is selected. Screenshots
remain temporary; these cases run in the existing single Chromium job.

The dossier-media suite uses the checked-in half-second, solid-color H.264 MP4
and VP8 WebM clips under `tests/browser/fixtures`. It checks the shared PDF/video
attachment dialog, explicit consent/cancellation,
exact downloaded PDF bytes, actual WebM playback, pinned-history immutability,
source-file export scope, no remote requests and 1440/320-pixel native/companion
layouts. Run with a canonical temporary directory when testing project paths:
`TMPDIR="$PWD/.artifacts" PYTHONPATH=src node tests/browser/dossier-media.cjs`.

The clips are checked in; no browser suite needs FFmpeg at run time. Regenerate
them only when intentionally changing the fixture, from the repository root
with FFmpeg and its libx264 and libvpx encoders.

```sh
for format in mp4 webm; do
  codec=libx264
  if [ "$format" = webm ]; then codec=libvpx; fi
  ffmpeg -y -nostdin -hide_banner -loglevel error \
    -f lavfi -i 'color=c=0x6594a3:s=160x90:r=10:d=0.5' \
    -an -c:v "$codec" -pix_fmt yuv420p -fflags +bitexact -flags:v +bitexact -threads 1 \
    "tests/browser/fixtures/synthetic-dossier-media.$format"
done
```

The dossier-workflows suite exercises titled contextual claim/decision forms and
the shared section editor against a disposable server: preserved drafts and pins,
body-only preparation, unrelated concurrent-section preservation, explicit
overlapping conflict choices and desktop/mobile rendering in seven languages.
It also switches between loaded manuscript suggestions before saving and checks
that the dossier title is on screen after opening the form in a short viewport.

The manuscript-links test uses synthetic intercepted responses in seven locales
at 1440 and 320 pixels, with its origin-return checks also at 390 pixels. It
verifies explicit quotation retention, current claim version pins, Unicode codepoint selection offsets, inert source text, overlapping
search/link highlights and lazy reopening. Additional cases reject metrics and
cross-paragraph selections, conflicting snapshots, changed sources, copied
projects and unavailable/read-failed sources; moved and ambiguous anchors stay
review hints. Held reads/writes verify context guards, pending deduplication and
preservation of a newer draft. Screenshots remain under `/tmp`.

The work thread shows the originating manuscript lines and one return action;
record identity and pinned/current versions stay in the record viewer. History/edit
transitions must not duplicate those details in navigation. Returning or changing
source context clears the thread. These cases also inspect the
thread in both themes and with desktop navigation collapsed.

Passage research consumes the shared backend projection. Native browser checks
assert no record/dossier reads for summary composition, then exercise explicit
viewers, exact historical pins, mixed/missing/unavailable model failures and late
responses after passage/source/project/navigation changes. Backend grouping,
bounded association counts and one-snapshot/no-write behavior are tested in
Python; export tests compare frozen context data with the same native projection.

When a temporary-filesystem quota is exhausted, browser fixtures can fail before
Chromium starts even when `df` reports free space. Keep evidence on local disk
and give the runner a task-local temporary directory instead of changing system
quotas or deleting another task's output. On POSIX shells, for example:

```sh
mkdir -p .artifacts/browser-temp
TMPDIR="$PWD/.artifacts/browser-temp" make browser-full
```

Everyday runs (`make browser` and `make browser-changed`) use a fast
representative matrix (`en`/`de` and core theme/pointer modes in
`scripts/browser_tools.cjs`) so local feedback stays quick. Set
`LIXITY_BROWSER_FULL=1` (used by `make browser-full`) before a release to run
all seven interface languages and every theme/pointer combination.

Keep `TMPDIR` short when using a deeply nested worktree. Chromium creates a
Unix socket below it; an overlong path fails with `Socket path too long` before
the app opens. In that case, use a short local directory such as
`$HOME/.cache/lixity-tests` instead.

`.artifacts/` is ignored. Review synthetic captures before publishing any file;
never place private manuscripts or credentials in test artifacts. Remove or
archive only outputs owned by the completed task. The browser helpers and their
Python fixture children inherit `TMPDIR`.

The `pages-language.cjs` suite exercises the staged seven-language product site:
browser preference ordering and regional tags, saved manual choices, direct
links, unavailable storage, English guides and JavaScript-disabled navigation.
It checks layouts from 320 to 2560 pixels, keyboard access to the support page,
and enlarged text in the language menu and blog index. It serves local assets
only and makes no production requests.

The `home-tour` suite decodes the homepage video, checks localized captions after
seeking, reduced-motion behavior, explicit and offscreen pauses, failure fallback
and desktop/mobile framing. Recordings use the synthetic example only.

Scroll regressions in the workbench, passage research, evidence and section
navigation suites check repeated layout reads and writes alongside navigation
outcomes. Use a long synthetic manuscript in the system WebView for desktop
profiling. Compare the same input sequence before and after a change and record
frame intervals separately from operation counts.

Large-paste caveat: an exploratory Chromium `keyboard.insertText` run took about
113 seconds for a 300,000-word insertion including persistence. The viewport
mount/typing measurements above do not establish acceptable bulk-paste latency.
Real IME composition, assistive technology and power-loss recovery still require
separate validation before treating the editor as release-ready.

The suite runner defaults each Node heap to 2048 MiB unless `NODE_OPTIONS`
already specifies a heap limit. This bounds Node allocations, not total Chromium
or machine memory. On a memory-constrained development host, run
`make browser-changed BROWSER_JOBS=1`; avoid concurrent build/browser batches.
