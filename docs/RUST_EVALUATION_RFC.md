# Rust evaluation for the shared analysis engine

The shared analysis engine runs in Python. The Rust/Tauri desktop host owns
native windows, OS integration and installers. This record preserves the
results of past Rust and Goose experiments. Native analysis work is on hold.
Reopen the evaluation when a reproducible author workflow shows a meaningful
delay and profiling identifies analysis as its cause.
[Evaluation log](#evaluation-log) ·
[Desktop host boundary](ARCHITECTURE.md#desktop-host-boundary)

The shared Python distribution supports Python 3.10 and later. Its runtime
dependencies are `pydantic`, `rich` and `tomli` on Python 3.10; JSON uses
the standard library via `lixity._json`.
Statistical code uses the standard library. The evaluation preserves
deterministic offline analysis, immutable revisions, evidence links and
the published CLI, JSON and archive contracts.
[Automation contracts](AGENTS.md)

## Shared analysis decision

The evaluation is closed. The November 24 baseline on Apple Silicon with
Python 3.12.16 used three runs per input. Median whole-pipeline times were
3.12 s for *Pride and Prejudice*, 2.62 s for *Effi Briest* and 2.22 s for the
120-chapter synthetic manuscript. See the [evaluation log](#evaluation-log)
for the later measurements and the reasons the engine stayed in Python.

### Desktop and large-project priorities

- **Native project history.** The native menu and welcome screen share the
  Rust recent-project store. Menu IDs follow the displayed project path.
  The desktop imports legacy browser-local entries once. DOM selection,
  keyboard navigation, input methods and CodeMirror history belong to the
  shared web interface. [Desktop host boundary](ARCHITECTURE.md#desktop-host-boundary)
  · [Tauri process model](https://v2.tauri.app/concept/process-model/)
- **Opening evidence.** Live paragraphs carry counts and load exact spans in
  chapter batches. On a synthetic manuscript with 2,000 paragraphs across
  20 chapters, the uncompressed initial HTML fell from 14.52 MB to 9.39 MB.
  Paragraph JSON fell from 6.30 MB to 1.18 MB. The first requested batch
  transferred 175 kB. These measurements describe payload sizes. In native
  macOS `WKWebView` (`1440×900`, Apple M2 Pro, commit `d1e56cb9`), standalone
  dashboards measured:
  - **50,000 words** (480 paragraphs, 20 chapters): cold open `466.7 ms`,
    warm open `193.2 ms`, first evidence jump `643.0 ms`, scroll frame
    p50/p95 `17.0 / 22.0 ms` (`0` frames `> 34 ms`), host RSS `296.91 MiB`.
  - **150,000 words** (1,440 paragraphs, 20 chapters): cold open `349.0 ms`,
    warm open `457.6 ms`, first evidence jump `720.0 ms`, scroll frame
    p50/p95 `22.0 / 82.0 ms`, host RSS `318.98 MiB`.
  - **300,000 words** (2,860 paragraphs, 20 chapters): cold open `648.9 ms`,
    warm open `904.7 ms`, first evidence jump `738.0 ms`, scroll frame
    p50/p95 `25.0 / 114.0 ms`, host RSS `340.45 MiB`.
  - **2,000 paragraphs** (104,063 words, 20 chapters): cold open `379.6 ms`,
    warm open `484.9 ms`, first evidence jump `745.0 ms`, scroll frame
    p50/p95 `19.0 / 92.0 ms`, host RSS `322.27 MiB` (`321.77 MiB` with two
    project windows open simultaneously).
  Measure WebView2 and WebKitGTK separately on Windows and Linux.
- **Research search and recovery.** SQLite already executes queries and
  transactions in native code. The research catalogue is a rebuildable FTS5
  index, and manuscript recovery is a separate transactional store. In a
  local synthetic test of 500, 2,000 and 6,000 dossiers, snapshot validation
  took `73.7 ms`, `479.7 ms` and `960.3 ms`, FTS5 index build took `6.4 ms`,
  `17.1 ms` and `35.6 ms`, and warm search using `Snapshot.lifecycle`
  without scanning non-source records took `1.18 ms`, `2.84 ms` and
  `11.07 ms` (with the SQLite FTS query and connection under `1 ms`).
  In an alternating macOS ARM64 comparison of `d54a55cb` and `dafe419c`, five
  fresh processes per version and manuscript each saved two edits to the
  final chapter. Median first-save time fell from `1058.3 ms` to `445.6 ms`
  on *Effi Briest* and from `1371.8 ms` to `572.1 ms` on *Pride and Prejudice*.
  Median second-save time fell from `516.7 ms` to `55.5 ms` and from `692.5 ms`
  to `79.3 ms`, respectively. Snapshot calculation timed inside the second
  save fell from `505.6 ms` to `44.4 ms` and from `678.8 ms` to `66.2 ms`.
  Each comparison preserved the snapshot JSON digests, revision hashes and
  idempotent retry results. Use the same input and save sequence to compare
  future changes.
  Revision comparison now selects from IDs and timestamps and decodes two
  snapshots. On macOS arm64 with Python 3.12.16 and SQLite 3.53.1, a synthetic
  history of 100 snapshots with 300 chapters each took a median of 50.98 ms
  before this change and 2.46 ms after it for automatic baseline comparison
  (30 alternating timed calls per variant, with matching responses). The full
  30-snapshot timeline took 14.02 ms and 14.37 ms, respectively. The benchmarks
  include chapter matching and omit HTTP and rendering.
  Historical revision remeasurement now closes the SQLite read transaction
  and releases the document lock after capture. In six alternating pairs with
  *Effi Briest*, the median time to open the document during remeasurement fell
  from 408 ms to 124 ms. The comparison took 421 ms and 420 ms, respectively.
  An HTTP regression verifies a parallel open and a conflict after settings change.
  An interleaved local run with 6,000 synthetic dossiers reduced warm all-scope
  one-hit search from 0.62 ms to 0.28 ms and a broad 20-hit search from 5.01 ms
  to 4.33 ms. Cold lookup still includes canonical archive verification. Keep
  investigating that cost at the archive I/O boundary before adding a native
  storage binding.
  In a later warm-file-cache test, a fresh repository with 7,249 revisions took
  455 ms before path assembly was streamlined and 439 ms afterward. Preparing
  1,200 new entries took 60.9 ms and 53.0 ms, respectively, with matching manifest
  bytes and SHA-256 digests. Full record and path validation remain part of each
  accepted snapshot.
  [Research storage](research/DATA_MODEL.md) · [SQLite WAL](https://www.sqlite.org/wal.html)
- **Scene transitions.** Reuse each paragraph's tokens and configured name cues
  across the adjacent cohesion windows. Across 30 alternating local pairs per
  input, this isolated stage took 64–67% less time for two public-domain books
  and a synthetic manuscript. The three workspace outputs matched. Whole-view
  timing varied with host load. Use a fresh-process, end-to-end comparison to
  evaluate release latency separately from this stage.
- **Computation candidates.** Profile the shared chapter and paragraph
  measurements after removing equivalent sentence and quotation preparation
  across report stages. Compare a Rust kernel only at a batch
  boundary that includes text preparation, offsets and transfer costs. The
  evaluated quote and motif prototypes below did not meet the whole-operation
  target. The first trial that qualifies should serve the same engine for the
  CLI, browser and desktop app.

Run the combined workspace benchmark with
`PYTHONPATH=src .venv/bin/python scripts/benchmark_pipeline.py --workspace --json`.
It measures analysis with evidence and supplementary reports, excluding HTTP
and rendering. Compare the result digests as well as the median times.
For changes near the first readable view, measure startup, text display, the
first evidence response and return as separate stages. Profile to locate work,
then compare alternating unprofiled runs with the same fixture and complete
output. Keep raw timings and distinguish repeated calls from independent
process starts. [Python profiler guidance](https://docs.python.org/3.12/library/profile.html) ·
[Kalibera and Jones, Rigorous Benchmarking in Reasonable Time](https://kar.kent.ac.uk/33611/)

### Live reader benchmark on macOS

Run `.venv/bin/python desktop/scripts/benchmark_macos_reader.py` from the
checkout in an active macOS desktop session. The probe uses the system
WKWebView, the authenticated checkout server and a disposable profile. It
starts a fresh server and WebView for each run. Use `--words` to select
synthetic manuscript sizes and `--runs` to set repeats. The defaults are
50,000, 150,000 and 300,000 words with three runs each.

The probe opens the visible manuscript, selects quoted-word share and follows
**Counted results** to a distant two-word quotation. It requires one real,
cold evidence batch request, checks the visible quotation, count and focus,
and checks them again after five more animation frames before closing the
jump bar. The extra frames are excluded from both interaction timings.
The return must restore the same paragraph within
two CSS pixels and focus the counted-results button. The JSON reports server
readiness, navigation to readable prose, click to visible evidence and return
latencies separately. It also records the batch size, checkout identity and
the individual runs. The measurement covers the checkout reader in the native
WebView. Packaged Rust host startup, physical input and other WebViews require
their own measurements.

The November 25 baseline used Apple Silicon, macOS 27.2.1 and Python 3.12.16
with a 1200 × 780 CSS-pixel viewport. The following figures are medians across
three runs per size in the checkout based on `9a2e225d`.

| Prose words | Server ready | Navigation to readable text | First evidence jump | Return to passage |
| ---: | ---: | ---: | ---: | ---: |
| 50,035 | 2,190 ms | 319 ms | 81 ms | 42 ms |
| 150,047 | 5,977 ms | 743 ms | 155 ms | 113 ms |
| 300,043 | 11,804 ms | 1,292 ms | 372 ms | 228 ms |

The loopback evidence request took a median of 2 ms in each case. All nine
runs returned to the original paragraph and control with zero measured vertical
offset. Profile server startup for the large fixture before choosing the next
optimization. The click and return results describe this counted-result
workload under the macOS probe.

The v0.9.3 candidate `4efec747` was measured on the same host during the release
test campaign. Its runtime code matches the release commit `2d55e564`. Three
cold runs per size gave the following medians while other tests were running.

| Prose words | Server ready | Navigation to readable text | First evidence jump | Return to passage |
| ---: | ---: | ---: | ---: | ---: |
| 50,035 | 3,274 ms | 385 ms | 114 ms | 44 ms |
| 150,047 | 9,309 ms | 784 ms | 209 ms | 127 ms |
| 300,043 | 13,656 ms | 1,443 ms | 444 ms | 257 ms |

Server readiness was the longest measured stage at each size. Profile it in
an isolated run before selecting a component to move or estimating a speedup.

The 16 December 2026 checkout based on `94765d74` includes the local
deferred chapter fix. The original probe lost focus at 50,035 words before
the change. With the fix, the settled card and return checks passed in all
12 fresh WKWebView sessions on macOS 27.2.1 (arm64, Python 3.12.16).
The return offset was zero CSS pixels throughout. These are three-run
medians on a development machine, with concurrent checks during some runs.

| Prose words | Server ready | Navigation to readable text | First evidence jump | Return to passage |
| ---: | ---: | ---: | ---: | ---: |
| 50,035 | 1,227 ms | 292 ms | 78 ms | 37 ms |
| 150,047 | 3,019 ms | 535 ms | 87 ms | 49 ms |
| 300,043 | 5,844 ms | 924 ms | 158 ms | 97 ms |
| 500,023 | 9,770 ms | 2,370 ms | 256 ms | 181 ms |

The largest fixture exceeded the proposed 200 ms jump and 100 ms return
targets. Measure chapter layout and server preparation separately before
attributing any timing difference to the change.

## Acceptance criteria

1. Set targets before writing the spike. Measure stage time, end-to-end
   latency, peak memory, cold start and install size. Use the same corpus,
   configuration, iterations and hardware throughout, with separate cold and
   warm runs.
2. Preserve deterministic bytes for the same inputs and settings. Extend
   parity fixtures around offsets, empty or missing measurements and language
   differences. Keep the public API and storage formats unchanged.
3. Account for the release and maintenance cost on macOS, Windows and Linux.
   Keep the published Python distribution, offline analysis and CLI availability.
   Review any new binary or required dependency with the existing security and
   release procedures. [Security policy](https://github.com/mfahsold/lixity/blob/main/SECURITY.md)
4. When the change affects interactive analysis, verify timings and keyboard
   access in the shared browser UI on desktop and mobile. Verify the relevant
   native WebViews when the interaction depends on the host.
   [Browser verification](https://github.com/mfahsold/lixity/blob/main/tests/browser/README.md)
5. Document any intentional change in mathematical meaning as a separate
   decision. Record formulas and limits together, and update the changelog.
   [Methods](METHODS.md) · [Stability](STABILITY.md)

Retain the Python implementation when the complete operation misses the
agreed targets. Keep the measurements so later work can revisit the decision
if the workload or available boundary changes.

The scene comparison uses the shared quotation projection in the current
engine. Its JSON fields serve the CLI, MCP and the desktop's bundled app.
The rehearsal card store uses the same selected-project guards as other
server writes. If profiling identifies a candidate, port the shared analysis
operation at its engine boundary and switch its consumers together. Compare
the exact counts, order, units, unknown values and API results on the same
fixtures before removing the prior implementation. The native Rust WebView
continues to exercise the authenticated host boundary.

## Evaluation log

- **2026-12-22 · Desktop Blob exports.** The Rust host now decodes desktop Blob
  payloads in bounded chunks into the same staged writer used for loopback
  exports. An isolated decoder comparison on an Apple M2 Pro used the locked
  Base64 0.22.1 library, a 64 KiB output buffer and five fresh processes per
  variant and size. Median peak RSS fell from 58.0 to 34.0 MiB for a 24 MiB
  payload and from 151.3 to 87.3 MiB for a 64 MiB payload. This measures the
  encoded input and decoding in the benchmark process. WebView IPC, native
  dialogs and disk synchronization were outside the measurement. Export tests
  verify the bytes and receipt, and check that a late decoder failure leaves
  the target unchanged and removes the staged file.

- **2026-11-11 · Nominal-suffix kernel.** The Rust regex/PyO3 prototype for
  `language.count_nominal_matches` was about 2.2× faster in isolation.
  The kernel took roughly 1 ms per book-scale run and surrounding work
  accounted for roughly 0.25 s. The projected whole-pipeline gain was below
  5%. The Python implementation remained in use. The same investigation
  recorded a byte-identical analyzer memoization result of about 42% on
  `analyze`.
- **2026-11-24 · Quotation membership.** On Apple Silicon with Python
  3.12.16, profiling attributed about 8–10% of runtime to
  `quotation._memberships`, including Python regex iteration and match
  extraction. A dependency-free Rust spike classified pre-extracted
  code-point spans. Its output matched exactly for 22 fixture spans
  and 2,353,850 word matches across *Pride and Prejudice*, *Effi Briest*
  and the 120-chapter synthetic benchmark. Three runs per corpus yielded
  3.75–4.51 ms for the Rust kernel. Extracting and packing its input in
  Python and calling Rust once per book took 312–373 ms altogether.
  The Python replay took 268–316 ms. The projected full pipeline was
  1.82–1.96% slower, missing the 5% minimum gain. The production operation
  remains in Python.
- **Workspace quotation extraction and counting.** On Apple Silicon with
  Python 3.12.16, three runs per corpus used `analyze_document` with evidence
  and supplementary reports. An in-process Rust prototype included UTF-8
  conversion, range preparation, default token extraction and quotation
  counting. Python still recognized quote delimiters and ran custom token
  regexes. All report and evidence digests matched. Separate comparisons
  covered 21,011 text scopes and capture cases across seven language profiles.
  Median overall time changed from 3.38 to 3.23 s for *Pride and Prejudice*,
  2.88 to 2.68 s for *Effi Briest* and 2.43 to 2.23 s for the synthetic book.
  The gains were 4.46%, 6.90% and 8.21%. One book missed the 5% threshold.
  Equivalent text, token pattern and quote ranges accounted for repeated
  work over 51–68% of the characters processed by count-only calls. The
  production engine remains in Python while shared counting, memory and
  packaging costs are evaluated.
- **Goose C interface.** Goose v2026.4 generated standalone C from an isolated
  quotation-span kernel. Clang built an Apple Silicon dynamic library. A
  single-threaded Python test matched the reference for 2,045 fixed and boundary
  cases and 100,000 seeded synthetic spans. Goose requires an exported function
  to run on the runtime's initializing thread. A Lixity benchmark must account
  for worker scheduling as well as input conversion. This first experiment
  measured the C interface and result parity on Apple Silicon.
  [Goose C interface](https://aardappel.github.io/goose/docs/goose_spec.html#711-exporting-goose-functions-to-c)
- **2026-11-24 · Reuse quotation counts within one analysis.** Paragraph
  evidence reuses the latest counts for the same normalized text and quote
  ranges. Pacing shares counts when a chapter forms a single scene. The
  count-only path skips extracting token strings. On Apple Silicon with
  Python 3.12.16, four runs of the full analysis with reader evidence and
  supplementary reports produced identical result digests on all three
  inputs. Median elapsed time changed from 3.310 to 3.215 s for *Pride and
  Prejudice*, 2.761 to 2.689 s for *Effi Briest* and 2.399 to 2.305 s for
  120 synthetic chapters. The medians of the three warm runs were 3.304 to
  3.215 s, 2.757 to 2.685 s and 2.387 to 2.301 s respectively. Peak resident
  memory across the runs changed from 244.27 to 245.42 MiB.
- **2026-11-24 · Compare the same quotation-membership interface.** On Apple
  Silicon, three alternating runs per implementation used the current
  Python pipeline and the same two books and synthetic manuscript. Python
  prepared the word spans for identical batch interfaces in Rust and Goose.
  Goose ran on a dedicated worker thread. All metrics, evidence, and report
  digests matched. Median full-analysis times in Python, Rust, and Goose were
  3.328 / 3.507 / 3.547 s for *Pride and Prejudice*, 2.781 / 2.869 / 3.092 s for
  *Effi Briest*, and 2.331 / 2.405 / 2.509 s for the synthetic manuscript.
  Goose calls including worker handoffs took 68–111 ms per analysis. Python
  regex preparation and packing took 234–313 ms. Both native implementations
  increased total time at this boundary. Evaluate a boundary that can avoid
  preparing and packing token spans only if profiling still identifies it as
  a substantial part of the workload.
- **2026-11-24 · Motif ranking.** A standard-library Rust process ranked
  repetitions and chapter echoes from the Python pipeline's normalized tokens.
  Python applied the configured tokenization and kept evidence offsets and the
  report projection. The comparison covered 936 report cases in seven languages,
  including custom token patterns, evidence variants and ranking limits. All
  full-pipeline digests matched. Four alternating runs per implementation on
  Apple M2 Pro used Python 3.12.16 and Rust 1.100. Including request packing,
  process startup and response decoding, median warm ranking latency changed
  from 190 to 65 ms for *Pride and Prejudice*, 149 to 54 ms for *Effi Briest*, and
  57 to 39 ms for the 120-chapter synthetic manuscript. Warm median total time
  changed from 3.397 to 3.321 s, 2.847 to 2.750 s, and 2.407 to 2.424 s
  respectively. The production engine keeps the Python path because the
  full-pipeline gains missed the 5% qualification target. The Apple Silicon
  prototype was about 544 KiB. Cross-platform installation was outside this
  measurement.
- **Scene-half quotation counts.** Count all words and the wholly quoted
  subset in one pass over sentences with recognized quotations. Four
  alternating runs on Apple Silicon used the same Python 3.12.16 runtime and
  the preceding installed build as the baseline. Median scene-stage time
  changed from 398 to 386 ms for *Pride and Prejudice*, 279 to 257 ms for
  *Effi Briest*, and 275 to 271 ms for 120 synthetic chapters. Report digests
  matched on all three inputs. These are scene-stage timings. Profile the
  full request again before selecting a native boundary.
- **2026-11-24 · Reuse complete chapter and scene prose.** Supplementary
  reports share the quotation projection and sentence spans for identical
  bodies within a request. Three alternating local comparisons produced
  identical metric, evidence and report digests. Median combined time went
  from 3.264 to 3.028 s for *Pride and Prejudice*, 2.670 to 2.505 s for
  *Effi Briest*, and 2.296 to 2.117 s for 120 synthetic chapters.
- **2026-11-24 · Batched Rust sentence-range scan.** A local Apple Silicon
  prototype handled prepared UTF-8 paragraphs in one call per prose unit.
  Python still protected abbreviations. The Rust scan matched 8,000 seeded
  cases across all eight profiles, including generic, and preserved all
  three full-workspace digests. Median complete times with conversion,
  buffer allocation and result unpacking were 3.225 → 3.144 s,
  2.803 → 2.810 s and 2.276 → 2.249 s on the same three workloads.
  The shared engine keeps its current splitter under the 5% acceptance
  target. The prototype did not test cross-platform packaging.
- **2026-11-30 · Specialize the quotation-counting prototype.** Dispatch the
  three built-in token rules once per Rust call and move the last quotation
  boundary out of the scan loop. On Apple Silicon with CPython 3.12.16 and
  Rust 1.100.1, four rotating runs per input used the workspace pipeline
  with evidence and supplementary reports at `528de4be`. The table shows
  median wall time in milliseconds, including UTF-8 conversion, span packing
  and decoding counts. Each variant produced the same report and evidence
  digests. The specialized scanner matched 21,011 multilingual count cases.

  | Input | Current Python | Original Rust | Specialized Rust |
  | --- | ---: | ---: | ---: |
  | First Look | 59.95 | 57.77 | 57.20 |
  | Pride and Prejudice | 2,988.53 | 2,827.51 | 2,876.67 |
  | Effi Briest | 2,604.02 | 2,405.36 | 2,451.93 |
  | Synthetic, 120 chapters | 2,159.85 | 1,995.68 | 1,981.92 |

  Specialization improved the synthetic result and regressed both book runs
  relative to the original Rust prototype. The specialized path missed the
  5% target on *Pride and Prejudice*. The original prototype reached 5.39%
  there in this run after reaching 4.46% in the earlier evaluation. The
  shared engine continues to use Python. A production candidate needs a
  repeatable gain on the public novels and verified native packaging across
  supported Python and OS targets.
