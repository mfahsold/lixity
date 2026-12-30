# Contributing to Lixity

Lixity is **open source under the AGPL-3.0-or-later**; contributions are
accepted under the same license. A separate written commercial license exists
for closed-source integrations that cannot meet the AGPL.
See [licensing](docs/LICENSING.md).

<a id="ground-rules"></a>

## Start a contribution

Run `make install-dev` from the checkout. For a first change, start with the
[checks for the affected surface](#select-the-checks-for-your-change) and the
[pull request checklist](#pull-requests). The [repository rules](AGENTS.md)
cover dependencies, language defaults, data boundaries and compatibility.
For language-dependent analysis and UI text, see the
[language contract](docs/LOCALIZATION.md).

For maintainer work, go to [release preparation](#preparing-a-release),
[documentation and Pages](#updating-documentation-and-pages) or
[local rollout](#change-closeout-and-local-rollout).

### Hand off a maintenance task

Give the next contributor the exact commit, the affected surface, a synthetic
project or reproduction command, and the latest check results. Link to the
existing issue or review when it contains that context. A contributor can
reproduce local failures and propose fixes from a fresh checkout. A release
handoff also records which hosted checks ran and which signing or publishing
steps require the maintainer's access.

Record which accounts control package publishing, the domain, signing and
release recovery in the private maintainer handoff. Keep the public procedure
usable from a fresh checkout. Package author and maintainer metadata identify
the current contact.

### AI-assisted development

When AI coding assistants or language models materially assist code,
documentation or evaluation, record the exact tool name, version or build,
and model ID in the PR description or reproducibility note. When updating
the software paper, maintain its separate disclosure in `paper/paper.md`.
Apply the same human review, deterministic checks and licensing requirements.

## Where work belongs

| Material | Location | Commit / publish |
| --- | --- | --- |
| Engine behavior and shared UI | `src/lixity/` | Commit with relevant checks |
| Desktop host, runtime bundle and installers | `desktop/` | Commit host and packaging changes with the [app checks](desktop/README.md#local-build-and-verification) |
| Regression coverage and reusable tooling | `tests/`, `scripts/` | Commit when it protects or operates the product |
| Reviewed sample inputs and manuscript fixtures | `samples/` | Keep public-domain and synthetic inputs with their attribution and use the [example project procedure](#generate-and-preview) for derived examples |
| Installation, usage, methods, interfaces and supported architecture | `docs/` | Keep the [technical manual index](docs/README.md) current and label proposals and unreleased behavior |
| OSS project entry and contributor procedures | `README.md`, `CONTRIBUTING.md` | Maintain the repository entry and link to the guides that own command details |
| Public site and examples | `docs/templates/`, `docs/locales/` and approved Pages paths | Edit canonical sources and follow [generation and preview](#generate-and-preview) |
| Repository-wide agent rules | `AGENTS.md` | Commit concise, durable guidance |
| Agent operating rules that `AGENTS.md` delegates to | `AGENT_PROFILE.md` | Commit only durable rules; a session log belongs in `.planning/` |
| Reusable agent workflows | `skills/<name>/SKILL.md` | Keep one canonical copy of each skill with links to the manuals that own implementation details |
| Product requirements, milestones, task plans and operational study protocols | `.planning/` | Local only, ignored |
| Participant contact details, consent, session notes and recordings | Separate private study storage | Local only. Publish approved, de-identified findings separately when appropriate. |
| Browser screenshots, traces and diagnostic scratch output | `.artifacts/` or `/tmp` | Local only; reviewed public examples are a separate deliberate addition |
| Local outreach and marketing operations | Separate local storage, optionally linked through `outreach/` | Local only, ignored. Governed by `outreach/AGENTS.md` (agents) and `outreach/START-HERE.md` (human cockpit); reference `docs/` assets directly rather than copying into `Publishing/` subfolders. |
| Private manuscripts, retained source material, applications, agreements, correspondence and backups | Separate private project storage | Local only, including exports and diagnostics derived from them |
| Local-only copies needed in a checkout | A `private/` or `confidential/` directory | Ignored at any depth and excluded from Pages staging |
| Credentials and signing material | A credential store or the service's private configuration | Public examples use placeholders |

`docs/AGENTS.md` describes the shipped automation interface; keep proposals
clearly marked and task checklists out of product documentation.

Follow [change closeout](#change-closeout-and-local-rollout) when staging and
committing changes. Review generated HTML, PDFs, archives, images and
recordings for embedded project text, references and metadata. When a Git rule
is unclear, diagnose the path with `git check-ignore -v -- PATH`, and check
tracked paths against the ignore rules with
`git ls-files --cached --ignored --exclude-per-directory=.gitignore` (ignore
rules govern untracked files; tracked files remain in the index). If private
material is already tracked, pause publication and report it privately, preserve
local copies, coordinate removal from Git history with the maintainer, and
rotate any exposed credentials.

## Development setup

Use `make install-dev` to create the checkout's isolated `.venv` with dev tools.
The [installation guide](docs/INSTALLATION.md) covers platform prerequisites.
The [audio manual](docs/AUDIO.md#choose-a-synthesis-route) covers optional
speech environments.

For the dashboard, follow the [service and rollout procedure](docs/INSTALLATION.md#running-the-server)
and [verify the selected listener](docs/INSTALLATION.md#refresh-a-checkout-or-a-packaged-service)
after loading a change.

### Agent setup and verification

Start with [repository guidance](AGENTS.md) for checkout work. Open the
[Lixity skill](skills/lixity/SKILL.md) for manuscript, research and workspace
automation. Open the [FilmCraft skill](skills/lixity-filmcraft/SKILL.md) for
capturing and reviewing product media in the checkout.

The `skills/` directories use the portable `SKILL.md` format. Open the linked
file directly or place a copy or supported link in your client's documented
skill location. Repository links in `.agents/skills/` enable discovery in
clients that scan that directory.
Keep client-specific configuration local. [Agent Skills specification](https://agentskills.io/specification) ·
[Codex discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) ·
[Claude Code discovery](https://code.claude.com/docs/en/skills#choose-where-skills-load) ·
[VS Code discovery](https://code.visualstudio.com/docs/agent-customization/agent-skills)

For MCP, configure the intended executable as a local stdio process using the
[shipped startup and readback contract](docs/AGENTS.md#model-context-protocol-mcp-server).
Run `make mcp-check` to smoke-test the local server. Use
`make mcp-check MCP_CHECK_ARGS='--filmcraft-project PATH'` to include the
headless FilmCraft connection for a generated project. Confirm the same server
identity and advertised capabilities in the client that will use it.

When revising a skill, check discovery in the intended client and exercise
realistic requests in isolated sessions. The [FilmCraft evaluation scenarios](skills/lixity-filmcraft/evals/evals.json)
cover fault isolation, a partial rebuild and a new capture. A manuscript-only
edit exercises the boundary between the skills. Compare what each run inspects,
rebuilds and delivers. [Agent Skills evaluation guidance](https://agentskills.io/skill-creation/evaluating-skills)

### Select the checks for your change

| Change | Check |
| --- | --- |
| Source | Run the affected test first, then `make check` for pinned Ruff, `mypy --strict` and the full pytest suite with warnings as errors. |
| Shared UI behavior | Use `make browser` for the fast group or `make browser-changed` to select suites from modified paths. Run `make browser-full` on the final source before a release affecting rendered output. See [browser prerequisites and coverage](tests/browser/README.md). |
| Native desktop behavior | Follow the [desktop maintainer guide](desktop/README.md#rust-and-native-webview-checks) for locked Cargo tests, Clippy, bundled runtime checks and the macOS WebView smoke test. |
| Documentation | Follow [generation and preview](#generate-and-preview), then run `make docs-check` for a standalone docs pass. When also running `make check`, add `make docs-generated-check` to cover the generators without repeating the Python docs tests. |
| GitHub workflows | Run `make workflow-check` with `actionlint` installed. Override `ACTIONLINT` to use an explicit executable. |
| Packaging | Run `make build` or add an isolated install smoke test with `.venv/bin/python scripts/check_release.py --build --smoke`. |
| Public release | Follow [release preparation](#preparing-a-release) for the local and remote gates. |

Use both UI rows when a change crosses the desktop bridge. Browser tests
exercise the shared interface in Chromium. The native smoke exercises the
bridge and navigation through WKWebView on macOS. For changes to OS menus,
dialogs or input methods, use a synthetic project in the app on the affected
platform.

For a focused Python check, use
`make test PYTEST_ARGS='-n 0 tests/test_NAME.py'`.
Run Ruff as `.venv/bin/ruff check src tests scripts` and mypy as
`.venv/bin/mypy --strict src`.

After a failure, pytest's `--ff -x` runs previous failures first and stops at the
next failure. Use `--lf` in a repair loop and run the selected gate again at the
end. `make test` reports the 15 slowest cases. For pytest 9, the default
output shows failed subtests. To display passing subtests, include
`-o verbosity_subtests=1` in `PYTEST_ARGS`. Default Ruff, mypy and pytest
caches stay inside each checkout. Override `RUFF_CACHE`, `MYPY_CACHE` or
`PYTEST_CACHE` to use a different location.
`make clean-caches` removes the default checkout caches and coverage output.
Custom cache overrides have a separate lifecycle. `make clean` also removes
the checkout's `build/`, `dist/` and Python package metadata.
Use the same pinned Ruff in the editor and optional commit hook; its native
[language server](https://docs.astral.sh/ruff/editors/) reports issues while
editing. Keep strict mypy as the shared type-checking authority rather than
introducing a second incompatible checker configuration. For edited JavaScript,
`node --check path/to/file.js` catches syntax errors before a browser run.
These checks complement focused behavior tests; they do not prove runtime behavior.

Create disposable checkouts under the ignored `.worktrees/` directory and keep
results, receipts and review artifacts under the main checkout's `.artifacts/`.
Set `LIXITY_BUILD_OUTPUT_ROOT` to an absolute shared directory there for
release rehearsals and local macOS builds; both scripts accept an explicit
`--output-root` override and create a subdirectory for their own output. Pass
the main checkout's absolute `desktop/target` as `CARGO_TARGET_DIR` to reuse its
native build cache, and pass `-I -B` when invoking the installed desktop's
bundled Python directly so new bytecode files do not break the app signature.

Before removing a checkout with `git worktree remove <path>`, inspect its
status, ignored files, uncommitted changes and evidence references (`git worktree list`
inventories registered checkouts; `git worktree prune --dry-run --verbose`
identifies stale registrations). After review, move retained release and QA
evidence—receipts, associated revision and reviewed media together—to separate
local storage, leaving a local link from the original archive path if needed.
Check disk usage with `du -sh .artifacts desktop/build desktop/target` from the
main checkout, treating `desktop/target` as a rebuildable cache.

#### Trace runtime warnings

Record the emitting command or browser action, runtime version, and first
relevant source frame. For an installed service, compare the installed and
running versions with `lixity doctor` and use the log for the affected port.
Keep captures with project context in ignored local storage.
[Service diagnostics](docs/INSTALLATION.md#logs)

| Where the warning appears | How to reproduce it |
| --- | --- |
| Python CLI or server | Add `-W default::DeprecationWarning -W default::FutureWarning` before `-m lixity` in the affected invocation. Repeat the focused test with `-W error`, then use `make check` on the supported interpreter. |
| Isolated package build | Run `PYTHONWARNINGS=error .venv/bin/python scripts/check_release.py --build --smoke` to include the build backend and the installed-wheel entry points. |
| Node tool | Prefix the affected command with `NODE_OPTIONS=--trace-deprecation`. Install editor build dependencies from their lockfile with `(cd scripts/editor && npm ci)`, then check the bundle with `npm run --prefix scripts/editor check`. |
| Browser | Use the repository's Playwright pin and repeat the actual interaction. Capture console warnings and page errors, plus the affected browser and viewport. `scripts/run_browser_suites.py --only SUITE --diagnostics DIR` retains bounded synthetic evidence. |
| GitHub Actions | Match the job to the exact commit and action pin. Trace a bundled dependency warning to the action release and check the upstream fix before changing a pin. Use `make workflow-check` for YAML validation. |

Keep intentional API deprecations covered by their compatibility tests and
move maintained callers to the successor API. Treat rejected inputs,
interrupted transfers and unhandled failures according to their diagnostic
meaning. Verify that a quieter normal path still exposes the operational
failure a maintainer needs to investigate. For a warning in an upstream action,
record its owner and tracking link until a qualified replacement is available.

The pinned Pages deployment action can emit Node `DEP0040` from its bundled
dependencies during a successful deployment. Check the job conclusion and
the deployed source SHA. [Upstream tracking issue](https://github.com/actions/deploy-pages/issues/434)

Portable review HTML opened from `file://` can emit the `ScriptProcessorNode`
deprecation during its local recording workflow. Native browser recording
loads the packaged `AudioWorklet` from the loopback service. Exercise both
entry points for recording changes. [Browser coverage](tests/browser/README.md)

#### Reproduce a performance finding

Use the included public-domain texts and synthetic chapters for analysis
profiling. Run this command on both source revisions with the same inputs
and iteration count.

```sh
PYTHONPATH=src .venv/bin/python scripts/benchmark_pipeline.py --iterations 3 --json
```

Compare stage medians and result digests. The command reports peak resident
memory for the run in MiB on macOS and Linux. The JSON uses `null` when memory
usage is unavailable. For workload design, archive benchmarks and regression
assertions, follow [Investigating performance](#investigating-performance).

#### Review technical debt

By default, `make check` fails on new error suppression or ignored results
detected by the scanner. Inspect the caller and test the failure before
changing the handler. Use `make check DEBT_BASE=<commit>` to cover a series
of commits. Use `make check DEBT_ARGS=--fail-on=all` for structural
warnings as well.

Run `make debt-report` for an advisory scan. Review
`.artifacts/technical-debt/debt.md` and use the adjacent `debt.json` for
comparisons. The scan requires a Git checkout. It compares a dirty tree
(including new unignored files) with HEAD, or a clean HEAD with its first
parent. With no parent the comparison is against HEAD itself. Use
`make debt-report DEBT_BASE=<ref> DEBT_ARGS="--depth 30"` to choose another
base and history window. Only locally available commits are consulted.

The terminal shows up to ten warnings. Both reports list all new signals
and increases in length or branch count for functions already over a threshold.
A renamed function can appear as a removal and an addition. Check the diff.
Use `make debt-report DEBT_ARGS=--fail-on=handling` to fail on newly detected
suppressed errors or ignored results. Use `--fail-on=all` to include structural
warnings. Both options leave unchanged findings advisory.

Use `make debt-verify` to run the nine critical browser suites and retain a
fresh report and browser diagnostics under `run-*`. It returns a nonzero
exit status on missing or unsuccessful checks. A static scan never reuses
previous outcomes. The release rehearsal records its own four journeys
in the rehearsal directory alongside the same two reports. Other suites
remain `not_run`. A missing suite file is `missing`. Test results describe
synthetic journeys, with no inference about line coverage or real users.
Changes to the checkout during verification invalidate the report.
The rehearsal receipt marks an unavailable review explicitly. The number
of findings does not gate release promotion.

Follow [failure review](AGENT_PROFILE.md#review-failure-paths) when triaging
new signals, inspecting persistent owners and verifying fixes against the
original operation.

- Scope covers Python and JavaScript in `src/lixity` and Rust in
  `desktop/src-tauri/src`. Vendor, minified, private and confidential inputs
  are excluded. Results contain source locations and identifiers, so keep
  them local.
- Python syntax trees identify pass-only handlers and broad suppression.
  JavaScript patterns flag empty catches and rejection callbacks. Rust
  `let _ =` statements may discard a result or deliberately ignore a value.
  These candidates need review of the caller and any fallback.
- Review thresholds are heuristics. A long function spans over 100 physical
  lines. A branch-heavy function exceeds 15 decision markers, including
  nested bodies. Python counts conditional expressions, conditionals, loops,
  handlers, match cases and comprehensions. JavaScript and Rust use named
  declarations, indentation, closing braces and keyword counts. Strings,
  comments, anonymous functions and unusual formatting can distort results.
- Duplicate locations share 12 consecutive nonblank, trimmed lines with at
  least 180 characters after skipping full-line comments. Equal hashes group
  occurrences. Consecutive matching windows are collapsed. One function may
  appear under several signals.
- Identities use file, rule, owner, relevant context and occurrence order.
  Moved lines can retain identity. Renames and context changes can appear
  as a removal and addition. A missing pattern alone cannot prove a fix.
  Dates show the earliest uninterrupted observation within the latest 12
  first-parent revisions touching product paths by default. Gaps reset the
  date. Older findings may predate the window. No AI authorship is inferred.

#### Evaluate a new revision aid

Follow the [product direction](docs/PRODUCT.md). Identify the repeated step
and the existing engine or data source that can do it once. Exercise a
deliberate exception and a missing input. Compare changed observations on
the same manuscript and settings. If a decision boundary has a useful
mathematical invariant, prefer a small Lean 4 specification and test the
production rule against it. Run the existing proof comparisons locally
with Lean 4 on PATH or set `LEAN` to the executable.

```sh
.venv/bin/python -m pytest -q -rs tests/test_dominance_proofs.py tests/test_review_proofs.py tests/test_narrative_context.py tests/test_step_up_proofs.py
```

Check for skipped comparisons. Keep proof scope, annotated language
examples and observations from writers distinct in the change report.

#### Rehearse a release and review the results

Run `make release-rehearsal` locally with the [browser tools](tests/browser/README.md)
installed. The browser run connects the following author-facing checks.

| Behavior | Reviewed input and expected result |
| --- | --- |
| Continue editing at the reviewed passage | The editor opens the change in a long synthetic novel, keeps the cursor at the reviewed wording after adoption and leaves the file untouched until explicit save. Separate cases exercise sentence cuts, repeated paragraphs and a changed source. |
| Read, revise and reopen an editable project | Warehouse 4 opens in a real loopback workspace. The explanation marks 22 of 31 words, the draft comparison leaves the file alone, explicit save survives reload, and the earlier pinned claim is still reachable. |
| Trace a measurement across surfaces | Seven manually annotated public-domain excerpts agree across the CLI, dashboard and server. The hand annotations cover counting and evidence boundaries. |
| Open the first-run product tour | The staged Pages site plays the actual responsive videos with localized captions and a working fallback. |
| Smoke-install the fresh wheel | An isolated environment opens the installed CLI and local browser entry point and exports a project. The build keeps verified distributions and checksums together. |

The same run measures analysis and supplementary reports on Warehouse 4,
*Effi Briest* and *Pride and Prejudice*. It writes an incremental
`results.json` with source commit, working-tree fingerprints, fixture digests and
step outcomes under a new `.artifacts/release-rehearsal/run-*` directory by
default. `LIXITY_BUILD_OUTPUT_ROOT` or `--output-root` moves the run under
`release-rehearsal/` in the chosen directory. Output inside the checkout must
be Git-ignored so it stays outside the source snapshot. Browser diagnostics,
corpus digests and medians, and distribution
checksums belong to that run. Use `make release-rehearsal REHEARSAL_ARGS=--skip-wheel`
for the shorter iteration after a change. A run from an edited checkout is
development evidence and fingerprints tracked differences and the actual bytes
of untracked files. Use a clean checkout for `make release-check` or to promote
distribution artifacts with `--dist`.

The manuscript editor's browser log records the elapsed time to open a
synthetic passage, adopt the draft, see save confirmation and return to the
reader. Compare these observations on the same machine and browser under
similar load. The larger text fixtures measure editor mounting and typing.

```sh
.venv/bin/python scripts/run_browser_suites.py --summary <run>/browser
.venv/bin/python scripts/run_release_rehearsal.py --compare <baseline-run> <current-run>
```

After a change, reproduce a failed action on a fresh copy of the same project.
Review changed result digests against the hand-checked passages, expected
setting and output boundary. Compare timings on the same machine under similar
load. Record an intentional analytical change in the affected method or release
notes. For an unintended change, preserve the smallest meaningful assertion
in the owning test and rerun the workflow. Keep edge-case unit tests for
thresholds, interrupted writes and error paths alongside the realistic
journeys. Keep raw runs and private inputs local. A public issue or release
note needs the reproducible fixture, action and result.

At promotion, retain the rehearsal result for the reviewed commit alongside
`make rc-verify` and the [published-channel verification](#preparing-a-release),
then complete any authorized [desktop](desktop/README.md#local-macos-development-rollout)
or [Pages](#publish-and-verify-pages) checks and record skipped platforms or
channels as unverified. This local rehearsal uses the same fixtures for fast
feedback while the release gates cover the broader platform, artifact and
publication contracts.

#### CI and test environments

Following the [repository CI policy](AGENTS.md#layout-packaging-and-constraints),
run everyday verification locally (`make check`, `make browser` /
`make browser-changed`, `make docs-check`, `make workflow-check`, `make audit`,
`npm run --prefix scripts/editor check`,
`python scripts/dependency_inventory.py audit-vendors`, and local macOS
desktop checks) and reserve GitHub Actions for cross-OS verification,
installer builds (`desktop-release.yml`, verified by `desktop.yml`; see
[desktop workflow inputs](desktop/README.md#installer-workflows)), release
qualification/publication (`rc.yml`, `release.yml`) and Pages deployment
(`pages.yml`). Only `release.yml` runs automatically on `v*` tags.

Dispatch `tests`, `browser`, `dependencies` or `research-platforms`
manually (`workflow_dispatch`) when targeted hosted evidence is needed, and
match the run's commit to the change. `tests.yml` runs on Linux with Python
3.10 and 3.12, Poppler and FFmpeg, executing `make test` and an isolated wheel
smoke-install on both interpreters plus Ruff and mypy on Python 3.12; the
development extra includes NumPy for audio fixtures and independent numerical
tests. For filesystem, process lifecycle, packaging and other native-tool
changes, verify Windows and macOS locally or through `research-platforms`. That
workflow defaults to the pytest `portability` marker
(`python -m pytest tests -m portability -W error -q -p no:asyncio`), covering
archive/filesystem, service observation, installed-package notices and read-only
export seams, plus real start/restart/stop, simultaneous starts and the Windows
PowerShell wrapper. Select `scope=full` only when the full research/lifecycle
suite is needed on both systems. The ordinary local full suite still runs every
test; markers do not remove coverage from `make check`.

The shared `scripts/check_release.py` builds
the source archive and wheel in a fresh temporary directory, compares both
packages' Python modules, typing marker and UI assets against source filenames
and bytes, and checks exact version metadata. Only after validation does it
replace managed `dist/` artifacts and write `SHA256SUMS`. Unrelated files or
directories in `dist/` cause an error and are preserved. The release workflow
uses the same checker.
The source archive also includes and verifies shared Python test fixtures.

Native PDF tests need Poppler (`pdftotext` and `pdftoppm`) and report an explicit
skip if it is missing. Select them locally with `pytest -m native_pdf`.
FFmpeg exercises speech tempo processing and verifies the published media in
the Python suite. The browser suite uses checked-in synthetic clips.
Synthetic worker and Tesseract protocol tests need no model or installed OCR engine.
For optional hooks, install `pre-commit` separately and run
`pre-commit install`. See [`.pre-commit-config.yaml`](.pre-commit-config.yaml).

### Test architecture

Keep numerical reference cases close to the primitive they verify, with expected
values derived independently of the implementation. Pipeline tests should check
composition: selected chapters, register exemptions, emitted diagnostics and
preserved contracts. Use enough varied chapters to exercise a diagnostic; an
assertion loop over an empty result does not verify its values.

Test settings markup directly for component contracts, HTTP handlers for saved
state and conflicts, and browsers for rendered interactions. Shared mechanics
belong in `tests/support.py`, `tests/research_support.py` or the browser support
directory; test modules should not import fixtures from one another. Cached
fixtures must be immutable or return fresh mutable state.

Render every supported locale at desktop and mobile widths when labels or
layout vary. Run language-independent interaction and failure scenarios once
per relevant viewport unless localization affects their behavior. Preserve
native HTTP workflows separately from intercepted browser scenarios.

For shared interactions, cover entry, visible state, action scope, dismissal
and return to the same task by pointer and keyboard. Keep the destination
visible and the return control reachable after scrolling. Preserve manuscript
text and selection, exact research anchors and unsaved input according to the
view's contract. Exercise pending, unavailable, stale and failed states, and
verify disappearance and recovery when backend freshness changes.

Follow the [annotation semantics](docs/ARCHITECTURE.md#annotation-semantics-and-visual-identity)
for research associations, measured comparisons, counted spans, search and
author tasks. Check overlap, Analysis Off, selection, forced colors and both
themes. Verify that units and counts remain meaningful when changing their
presentation. Apply these checks in the native and read-only review views.
Use the [geometry checks](AGENT_PROFILE.md#prevent-ui-clipping-and-layout-collisions)
for clipping, focus destinations and toolbar widths.

For workbench changes, test composed transitions with the existing browser
runner rather than proving each isolated control independently:

| Journey | Required invariant |
| --- | --- |
| Manuscript → analysis toggle → values → dossier → overview → return | The document/profile nodes and passage remain the same; analysis visibility and dossier choice are distinct |
| Quotation → pinned claim/dossier → saved associations → passage | Version and source context remain explicit; unresolved anchors are reviewed rather than guessed |
| Menu/form → workspace switch → Escape | Only the active visible surface dismisses or receives return focus; permitted unsaved drafts survive ordinary view changes |
| Changed/unavailable source → retry → recovery | Saved analysis is labelled, cached source identity stays truthful, and successful validation removes the notice |

Use synthetic mixed-structure documents to cover source-order joins, repeated
text, custom chapters, code/notes and one profile spanning multiple list items.
Keep analytical scope, exact profile hashes/offsets, PDF adapter behavior and
versioned JSON contracts unchanged when changing presentation. For large-book
work, record generated size, reader-ready/reflow timing and native selection/find
behavior before considering virtualization; a short fixture or one unthrottled
sample is not a performance guarantee. See [browser coverage](tests/browser/README.md)
for the maintained suites and temporary artifacts.

Consolidate repeated setup and parameterize equivalent cases before removing
coverage. Remove a test only when retained assertions cover its failure mode
more precisely. For subtle regressions, verify that the assertion detects a
small representative fault in an isolated copy; never mutate the shared source
tree while other tests or agents are using it. Test counts and single-run
timings alone do not establish coverage or performance.

### Investigating performance

- Measure the complete operation an author waits for. Keep fixture setup and
  profiling outside timed runs. Repeat comparable runs on the same machine
  without other test workers. Record the source revision, runtime, wall and CPU
  time, input shape and result limit. Distinguish fresh repository instances,
  repeat requests and warm filesystem caches. Keep synthetic inputs and
  measurements in ignored `.artifacts/`. [Kalibera and Jones](https://kar.kent.ac.uk/33611/45/p63-kaliber.pdf)
- Attribute CPU time and allocations in separate profiling runs. For a Rust
  candidate, include serialization, copying, startup and peak memory in the
  end-to-end comparison. Use small and large inputs, including image and PDF
  payloads where relevant, and check output and failure parity.
  [Python profiling](https://docs.python.org/3/library/profile.html) ·
  [Python allocations](https://docs.python.org/3/library/tracemalloc.html) ·
  [Scalene study](https://www.usenix.org/conference/osdi23/presentation/berger)
- Preserve bounded I/O, digest verification, schemas, quote verification and
  project isolation. Check missing or changed files, symlinks, withdrawals,
  pinned versions and fresh reads. A shared snapshot cache would also change
  model ownership and detection of external changes. Keep operation-count
  regressions for archive scans, history traversal and evidence lookups.

### Preparing a release

Keep Unreleased and the latest published release in the [changelog](CHANGELOG.md)
so preparation can resolve the comparison base. Move older entries and their
comparison references to the [archive](CHANGELOG-ARCHIVE.md) when the active
file gets hard to scan. Record changes that matter to users and integrators,
including migrations and changes in behavior. Git records internal maintenance.

Use Python 3.10 or newer for release tooling. In a fresh worktree, run
`make install-dev` with a supported `PYTHON`, or select an existing environment
with `VENV=/path/to/environment` when running the release commands.

Check the chosen version against existing Git tags, published package versions
and desktop updater ordering. The [release history](docs/releases/README.md)
explains the numbering reset and the historical `v1.0.0` tag. The preparation
command rejects a locally existing tag before writing any file.

To prepare a new release, bump the version, scaffold pending release notes (explicitly
marking publication date and verification results as pending) and synchronize
documentation with the same generators used by GitHub Pages:

```bash
make release-prepare VERSION=X.Y.Z
```

Review and complete the draft in `docs/releases/vX.Y.Z.md` and follow the
[generation procedure](#updating-documentation-and-pages) for changed UI or
public guides. The preparation target keeps the changelog date pending and
compares against the last published version. When the release date is known,
run `make release-prepare VERSION=X.Y.Z RELEASE_DATE=YYYY-MM-DD` to record it in
the changelog and citation. Both invocations update local files and preserve
reviewed release notes. The software paper cites the exact archive and sample
tag used for its case study. That evidence is maintained with the paper.
Refresh the [native third-party notices](desktop/README.md#third-party-notices)
after updating the desktop version pins or dependencies. The build checks
the committed notices against the locked workspace.
Commit, push, tag and publication each use their own operation.

1. **Verify the local candidate.** Run `make release-check RELEASE_TAG=vX.Y.Z`,
   `make workflow-check` and, for changes affecting rendered output,
   `make browser-full`. The release check validates the proposed tag string
   against the source version and requires release notes before running the
   source checks, generated documentation check and dependency audit. The
   [local rehearsal](#rehearse-a-release-and-review-the-results) then checks the
   author journeys and corpus before smoke-installing the candidate. Use an
   isolated checkout of the reviewed commit for promotion. The rehearsal
   checks that HEAD still matches the full source checks and builds into its
   own run directory before promoting archives and `SHA256SUMS` to `dist/`.
   When keeping earlier artifacts,
   set `RELEASE_DIST=.artifacts/release-X.Y.Z/dist` to build in a dedicated
   output directory. To recheck existing archives, use
   `.venv/bin/python scripts/check_release.py --tag vX.Y.Z --smoke` with
   `--dist` when they are outside the default directory.
2. **Qualify the candidate and push a matching tag.** Review the commit and
   run `make github-check RELEASE_TAG=vX.Y.Z`. Inspect the clean-worktree and
   authentication fields, review the reported GitHub/PyPI state and resolve
   any pending release-note placeholders. If an ambient token or askpass
   override prevents Git or `gh` from using authorized keyring credentials,
   clear it for the affected command with
   `env -u GH_TOKEN -u GITHUB_TOKEN -u GIT_ASKPASS -u SSH_ASKPASS`.
   Push the reviewed commit to `main`, then run the candidate workflow and
   verify its result from the reviewed checkout:

   ```bash
   make rc-gate RELEASE_TAG=vX.Y.Z
   # Wait for the dispatched run to finish on GitHub Actions.
   make rc-verify RELEASE_TAG=vX.Y.Z
   ```

   `rc-gate` sends the full local commit SHA to GitHub. The workflow stops at
   preflight if the dispatch resolves to a different commit. `rc-verify` reports
   the successful run, retained artifact ID and SHA-256 digest for that commit.
   If a check fails, diagnose it before creating the annotated `vX.Y.Z` tag.
   Qualify each corrected commit again. If the build artifact is missing or has
   expired, rerun the original workflow in full or dispatch qualification again
   while the reviewed commit is at the tip of `main`. Compare the reviewed SHA
   with `git rev-parse 'vX.Y.Z^{commit}'` before pushing the tag, then verify the
   dereferenced remote tag and the release run's SHA.
3. **Follow tag publication.**
   The candidate workflow (`rc.yml`) checks the release notes, then runs the
   reusable full source checks (`tests.yml`
   across Python 3.10 and 3.12, including isolated wheel build + smoke),
   six Chromium shards (`browser.yml`), full native tests
   (`research-platforms.yml` on `windows-latest` and `macos-latest`) and the
   dependency gate concurrently.
   The Python 3.12 source job stages its smoke-tested archives and a CycloneDX
   SBOM from that same install. After every gate passes, the candidate workflow
   verifies the handoff against its checkout and attests the archives on `main`.
   The tag workflow (`release.yml`) checks release notes, tag identity, the
   candidate run and any selected signed desktop bundle. It downloads the
   candidate by run and artifact ID and repeats the same checks for source
   contents, checksums, and the SBOM's source commit and archive hashes. It
   then verifies the hosted build attestations and reuses the exact archives
   for the release. It adds tag-bound
   attestations for the archives and their SBOM, attaches the archives to a draft,
   verifies the draft manifest, digests and provenance with `verify-draft`,
   publishes the immutable GitHub Release and confirms it with `verify-github`.
   For an already published tag, `scripts/release_channels.py recover` retrieves
   and verifies the immutable GitHub assets independently of candidate retention
   or desktop handoff configuration changes.
   After GitHub publication and a successful or intentionally skipped PyPI
   step, the release pipeline considers Pages from that exact tag. The
   serialized Pages job checks whether the tag is still the latest published
   release and whether its commit can advance the live deployment. A rerun
   skips deployment when the live site already includes newer or diverged work.
   Set the repository variable `PAGES_DEFERRED_RELEASE_TAG` to the exact tag
   before pushing it when the website must stay at its measured revision.
   The matching tag still publishes to GitHub and PyPI. Verify those channels
   with `RELEASE_VERIFY_ARGS=--skip-pages`, then use the separately reviewed
   Pages deployment when the measurement window closes. Remove the variable
   after that deployment has been verified.
4. **Verify each channel and perform any authorized local rollout.**
   Run `make release-verify RELEASE_TAG=vX.Y.Z` from the exact tagged checkout
   to check the GitHub Release and attestations, PyPI archive bytes, live Pages
   and the version-specific Zenodo status. Use
   `RELEASE_VERIFY_ARGS=--skip-pypi` if PyPI publication was intentionally disabled.
   Follow the
   [local rollout procedure](docs/INSTALLATION.md#refresh-a-checkout-or-a-packaged-service)
   for the checkout or installed environment that owns the selected port.

To verify a historical release after a newer Pages deployment, pass
`RELEASE_VERIFY_ARGS=--skip-pages`. Add `--skip-pypi` to the same quoted value
when neither channel applies. From the current maintainer checkout, set
`RELEASE_VERIFY_ROOT=/path/to/tagged-checkout` to use these checks for an older
checkout. Set `RELEASE_VERIFY_DIR` to a separate download directory for each
tag when verifying multiple releases.

Verify a downloaded artifact with:

```bash
gh attestation verify dist/lixity-X.Y.Z-py3-none-any.whl -R mfahsold/lixity
```

Repository-level immutable releases are enabled, so published assets and tags
remain fixed. Prepare and review release notes before tagging. Corrected code or
artifacts belong in a new patch release, preserving the earlier checksums and
provenance.

The tag workflow always verifies the Python package. To include desktop
installers for an upcoming tag, qualify a single `desktop-release.yml` run from
the exact release commit on `main` (signed runs produce
`lixity-desktop-release-bundle`; unsigned runs produce
`lixity-desktop-test-bundle`) and set `DESKTOP_RELEASE_TAG`,
`DESKTOP_RELEASE_RUN_ID` and the reviewed `DESKTOP_RELEASE_QUALIFICATION` JSON
before pushing the tag. Preflight checks the signed run and exact source SHA,
and the tag workflow verifies the desktop build attestations before attaching
the qualified installers to the same release draft while keeping Python
wheel/sdist uploads to PyPI separate.
[Desktop qualification and catalog procedure](desktop/README.md#public-desktop-downloads)

If a tag-triggered run fails, check the workflow, the remote tag target, the
GitHub release and PyPI publication status before deciding how to recover.
Prefer a new patch release when corrections are needed; do not silently move a
public tag. An exception for a visible tag that has not been published as a
release or package requires explicit authorization and a record of its previous
and corrected targets. Never replace an already published release or artifact.

Every tagged release is distributed and archived automatically:

- the workflow uploads wheel and sdist to PyPI when the repository variable
  `PUBLISH_PYPI` is `true` (trusted publishing, environment `pypi`); initial
  tag runs reuse the verified artifact set from `publish`, while reruns and
  manual PyPI catch-up dispatches (`workflow_dispatch` with `tag`) use
  `scripts/release_channels.py` (`inspect`, `recover`, `stage-pypi`,
  `verify-pypi`) from the workflow commit to recover the immutable GitHub Release
  assets, verify `SHA256SUMS`, GitHub digests, source equivalence and GitHub
  attestations, reconcile existing PyPI filenames and SHA-256 digests, and upload
  only missing identical distributions without rebuilding or using `--skip-existing`;
- Zenodo archives GitHub release source snapshots once the repository is
  enabled there and assigns a version DOI after processing. Public desktop
  prereleases can also appear in the same Zenodo version series.

Zenodo processing is asynchronous and outside the Actions result. Check the
specific release independently with
`.venv/bin/python scripts/release_channels.py verify-zenodo --repo mfahsold/lixity --tag vX.Y.Z`.

For a version-specific channel receipt, run the following from the matching
checkout. Keep the receipt and recovered files in local artifacts.

```bash
mkdir -p .artifacts/release-status
.venv/bin/python scripts/release_channels.py release-status --root . \
  --tag vX.Y.Z --expected-commit "$(git rev-parse HEAD)" --repo mfahsold/lixity \
  --dist .artifacts/release-status/vX.Y.Z-files \
  > .artifacts/release-status/vX.Y.Z.json
```

The receipt records the retained qualification run, channel states and
artifact identities. A partial PyPI publication records the visible
distributions and the filenames still missing. A published channel can
carry a verification failure. A disabled channel requires an explicit
decision, for example `--disabled-channel 'pages=Approved deferral for this tag'`.
Run the same command after recovery to check the immutable files again.
This command reports observations and returns the receipt even when one
channel is blocked. Use `make release-verify` as the strict verification gate.
The check matches the requested version and repository in the public record,
including records whose citation metadata links to the repository root.
Confirm the DOI before reporting archival complete. Once confirmed, add the
version DOI to that release's notes in the repository so readers can cite the
exact source snapshot. Keep the project DOI distinct in `CITATION.cff`.
When a newer stable software archive is verified, update the root README badge
and its software archive link to that version DOI. The project DOI identifies
the Zenodo collection, whose latest record can be a media release or desktop preview.
When a desktop preview has its own record, identify it as a preview in its
public metadata and link to the matching stable version DOI. Investigate a
missing record in Zenodo's GitHub integration release/error view rather than
republishing an immutable tag. When both metadata files exist,
`.zenodo.json` takes precedence over `CITATION.cff`; maintain their product
description consistently. Update existing record metadata in the Zenodo
dashboard when a public link or description changes. Repository edits apply
to future deposits.
[Zenodo metadata guidance](https://help.zenodo.org/docs/github/describe-software/) ·
[Edit published records](https://help.zenodo.org/docs/deposit/manage-records/#edit-published-records)

The GitHub Pages environment must permit release tags (`v*`). Manual release
dispatches promote an already published release to PyPI only. See the
[Pages channels](#publish-and-verify-pages) for exact-source verification.

Advance the package version from the latest published package release.
Desktop preview tags identify installer builds and stay outside that sequence.
Installations from the historical pre-reset version line need an explicit
version selection to move to the current line because package managers
compare version numbers.

### Updating documentation and Pages

Start with the [documentation source map](docs/README.md#maintain-the-documentation).
Update the relevant manual, guide, README and changelog together when behavior
changes. Preserve section IDs, exact quotations, mathematical limits and JSON
compatibility notes. Check release claims against the public tag.

Edit article and guide content in HTML. Update the visible date, structured
`dateModified` and `sitemap.xml` entry together for substantive changes. Use
midnight UTC for article timestamps. The blog feed reads the visible
`<time datetime>` value. Retain the content date for metadata or domain changes.

Maintain canonical technical manuals in English and preserve localized guides,
metric references and entry pages. Keep the seven homepages equivalent. Each
uses a stable URL, a self-referencing canonical and reciprocal `hreflang` links.
Label English-only destinations from localized pages.

Use the [shared HTML blocks and styles](docs/ASSETS.md#public-site) for new
guides and articles. Keep page-specific breadcrumbs and section navigation in
the HTML source.

<a id="blog-article-standard"></a>

#### Blog article standard (Release → Blog → Outreach)

Keep release notes and blog articles strictly separate:

- `docs/releases/vX.Y.Z.md` holds concise technical release notes.
- `docs/blog/` holds **worked author walkthroughs** that explain Lixity on a
  concrete manuscript task. Never publish a short changelog stub as a blog
  article or outreach anchor.

Every active blog article in `docs/blog/` must meet this operational contract:

1. **Clear reader value and structure:** searchable, benefit-oriented `<title>`
   and `<h1>`, a concrete manuscript scene or writing question up front, a clear
   narrative arc (problem → visible action in Lixity → author decision → next
   reading step), and substantive prose (~700–1,400 words for new articles).
2. **Visible media in the article body:** at least one verified screenshot or
   illustration inside `<main>` (no text-only articles), a visible editorial
   cover (`.article-hero-cover`, same artwork as `og:image`) for series, overview and
   release articles, and an embedded captioned walkthrough video (`.article-film`)
   whenever an interactive workflow is available.
3. **Bilingual parity for new articles:** publish new series, overview and
   release articles in English and German together with reciprocal `hreflang`
   links.
4. **Honest surface boundary:** never tell readers to edit, format or confirm
   changes inside the read-only browser demo; distinguish read-only inspection
   (`demo/`) from editable local work (`guides/installation*.html#desktop`).
5. **Shared chrome and catalog hygiene:** preserve `<!-- site-header -->`,
   `<!-- site-footer -->` and `<!-- site-back-top -->` markers, link the article
   from a visual card on `docs/blog/index.html`, and run `make docs-sync` and
   `make docs-check` before deployment.

Follow one linear sequence for releases that warrant outreach:
**Release (`vX.Y.Z` + `docs/releases/vX.Y.Z.md`) → Canonical bilingual blog
article (`docs/blog/` + verified visuals) → `make docs-sync && make docs-check`
→ Pages deploy & verify → Outreach channel drafts (`outreach/`).**

Review outreach attachments in the dashboard at phone width before marking a
draft ready. Give the first image one concrete writing question and enough
context to understand it in the feed. When showing Lixity, capture a populated
state with the relevant passage, controls and result in view. Check the image
edges and the legibility of the example at its rendered preview size.

Use `article-media-card` for tall editorial screenshots and diagrams. Link
the preview to the full-size asset and keep its caption next to it. Use
`article-media-pair` when two figures explain the same step. The pair sits
side by side where space permits and stacks at phone width.

Use descriptive titles, readable HTML, accurate metadata, source links and
current release information. Keep `llms.txt` tied to published evidence.
`docs/indexnow-key.txt` and `docs/BingSiteAuth.xml` are public domain-ownership
proofs staged verbatim by Pages, not account credentials.

#### Generate and preview

| Change | Generation order |
| --- | --- |
| Website layout, homepage copy, templates or Markdown manuals | `make docs-sync` |
| Homepage headline, brand mark or workspace still used in link previews | Refresh the underlying asset if needed, run `make share-cards`, then `make docs-sync`. |
| Large covers and screenshots used in link previews | Run `make link-previews` after updating the originals. Review the [compact PNGs and metadata](docs/ASSETS.md#sharing-media) and refresh any affected examples. |
| Packaged UI assets or edits that change captured guide examples | `make screenshots`, `make examples`, then `make docs-sync` |
| Demo editions or localized capture inputs | Build the updated reports with `make examples`, then run `make website-media` to refresh localized images, link previews, full and short tours, and generated pages. Follow the screenshot-first order above when also changing shared UI assets. |
| Selected image or film | Use the scoped commands and inspect the outputs. [Screenshots](docs/screenshots/README.md) · [Videos](docs/videos/README.md) |

`make docs-sync` updates version pins, generated pages, the blog feed and
localized metric references. Review the generated diff with the source edits.
`llms-full.txt` and `<page>.html.md` alternates are generated directly at
GitHub Pages staging time by `scripts/stage_pages.py`.

Start `make pages-preview`, then open the printed loopback URL. The command
checks the generated sources and serves the staged Pages inventory from a
temporary directory. For a fixed port, use
`make pages-preview PAGES_PREVIEW_PORT=8000`.

Run the [documentation and browser checks](#select-the-checks-for-your-change).
Inspect affected routes on desktop and mobile. Use absolute GitHub links for
repository-root files such as the changelog and contributor guide when linking
from Pages.

`make docs-generated-check` also compares each Warehouse 4 report with a fresh
analysis of its sample in the corresponding language. It checks paragraph
text, displayed values and evidence, including highlighted spans. If a
language rule changes those results, run `make examples` and review the
affected passages. To check one edition without rebuilding, run
`PYTHONPATH=src .venv/bin/python scripts/build_examples.py --check-evidence --only nl`.

The Warehouse 4 project is generated through `scripts/example_project.py`.
After changing the manuscript or research fixtures, generate both backups and
pack them in the development environment. The commands require fresh output
directories.

```bash
python scripts/example_project.py --backup --language en --output .artifacts/example-en
python scripts/example_project.py --backup --language de --output .artifacts/example-de
python scripts/pack_example_backups.py .artifacts/example-en .artifacts/example-de .artifacts/example-packed
```

The packing script verifies both examples through the standard project backup
restorer. Review the output and replace `src/lixity/example` with the packed
files. The welcome screen uses the shared research file to reconstruct and
verify the selected example offline.

Capture, the generated catalog and Pages staging share
`docs/screenshots/manifest.json`. See [docs/screenshots/README.md](docs/screenshots/README.md).

Check labels, screenshots, capability limits and release versus current-main
claims together in README, the relevant Pages guide and the demo. Check
the public tag before carrying release-status terms such as “unreleased” into
the user manuals. Keep compatibility notes tied to the affected version and
retain old section anchors when changing published headings. The
visual-consistency browser check covers palette, contrast, focus and enlarged
text spacing. Describe the measured results within the
[documented scope](docs/ARCHITECTURE.md#visual-consistency-and-evidence).

#### Publish and verify Pages

1. Review the staged pages, assets and generated bundles. Use reviewed public
   source material for every input that feeds the published site.
2. Push the reviewed commit to remote `main`. For an authorized rollout, run
   `make pages-deploy`. The workflow verifies the submitted commit SHA and
   generated documentation before staging. Release tags supply their verified SHA.
3. Wait for the workflow and check its URL and `source_sha` in the
   [deployment record](https://lixity.de/deployment.json). Open the changed routes.
4. Run `make pages-verify` from the deployed checkout. For a broad website or
   asset change, use `make pages-verify PAGES_VERIFY_ALL=1`. This compares the
   complete served inventory, including articles, screenshots and reader media.

#### Maintain the Wiki and historical references

Keep `docs/wiki/` for public navigation pages linking to maintained manuals.
Inspect the content and links in `python scripts/sync_wiki.py`'s preview. Use
`python scripts/sync_wiki.py --publish` only for an authorized Wiki update.
The script publishes to the Wiki repository's default branch. Pages publication
and a push to the product repository leave the Wiki unchanged.

Before archiving a document, audit its inbound links and the generators,
workflows and release references that use it. Update active references to the
canonical owner. Retain published URLs as short signposts when readers still
use them, and preserve tagged snapshots and Git history. Keep private project
files, research archives and backups outside the documentation cleanup.
See the [historical records and proposals](docs/README.md#historical-records-and-proposals)
for archived material and its scope.

## Release migrations and the current product path

Under the [single-path convention](AGENTS.md#working-conventions) and
[agent workflow](AGENT_PROFILE.md#evolve-one-current-product-path), a
presentation-only change does not require rewriting project data; discuss
concrete unresolved data or workflow conflicts before implementing a migration.
When existing projects actually require conversion, document the affected
versions, exact scope, implemented procedure, validation and recovery in the
release notes and relevant usage guide. Test on a synthetic project and a
restored copy before applying to the original. Preserve retained source bytes,
immutable revisions, provenance and evidence links. Do not relabel schema
versions, rewrite accepted history or delete old records merely to make a
project open in the new UI. Version intentional public JSON contract changes
explicitly.

Use the [verified backup and restore procedure](docs/PROJECT_BACKUP.md) for
project copies and the [manifest storage migration](docs/research/USAGE.md#migrate-manifest-storage)
for legacy plaintext research manifests. For storage changes, cover staging
interruption, post-marker cleanup retry, stale snapshots and unchanged evidence
links. Validate the migrated store, restore its portable backup and check the
affected analysis, citation, import and publication workflows before resuming
services. Identify the backup scope for manuscripts, Zotero data and app profiles.
Keep the pre-migration backup until recovery and the affected workflows have
been verified. Implement and test migrations before describing them as available.
Project migration, release publication and restart each require their own scope.

## Change closeout and local rollout

Use these steps when the task authorizes commit, push and rollout.
Documentation-only changes may skip the desktop rebuild; state any skipped
surface explicitly.

1. **Verify and review.** Run the affected checks, inspect `git diff` and
   `git diff --stat`, then stage explicit product paths and leave ignored
   material local. Inspect both `git diff --cached --name-status` and the
   complete staged diff; if confidential material is tracked, pause publication
   and follow the [remediation steps](#where-work-belongs).
2. **Commit and push.** Record the commit SHA. Do not mix unrelated local edits
   into the commit.
3. **Browser service.** For runtime or shared-UI changes, follow the
   [service refresh and build verification procedure](docs/INSTALLATION.md#refresh-a-checkout-or-a-packaged-service).
   Reopen a synthetic project on the managed port and repeat the changed action.
4. **Installed desktop app.** When packaged product bytes change, follow the
   [local macOS rollout](desktop/README.md#local-macos-development-rollout).
   Build from the reviewed commit and exercise the changed workflow in the
   installed app with a synthetic project.
5. **Report.** State the commit SHA, installed app code hash, browser-service
   state, checks and any surface skipped or not verified. A green build or test
   suite alone does not complete the rollout.

## Pull requests

1. Branch from `main`.
2. Keep public JSON contracts stable or bump `schema_version`
   (`docs/AGENTS.md`).
3. Update `CHANGELOG.md` under `[Unreleased]`.
4. New metrics: document formulas in `docs/METHODS.md` and caveats in
   `docs/STABILITY.md`.
5. Report degraded behavior. If a measurement cannot be determined, return
   unknown rather than guessing. Distinguish unreadable, invalid and absent data.
6. Replace obsolete interfaces through an explicit
   [release migration](#release-migrations-and-the-current-product-path) rather
   than adding compatibility branches by default, and test the current path and
   migration behavior. If a transition warning is deliberately retained, state
   its removal version and test that ordinary current usage remains warning-free
   under `-W error`.
7. When a change crosses Python, Rust or JavaScript, name the owner of the
   decision in the review description. Point to the existing call sites that
   consume its result and to the checks for the payload they receive. A port
   needs parity evidence and a plan for removing the superseded path.
   [Analysis ownership](docs/ARCHITECTURE.md#analysis-ownership-across-python-rust-and-javascript)
8. Run the [checks for the affected surfaces](#select-the-checks-for-your-change).

## Reporting bugs

For a [bug report](https://github.com/mfahsold/lixity/issues/new/choose), include
the operating system, install method, expected result and exact steps. Attach
a minimal synthetic example when the issue depends on a project. Identify the
surface and version that actually showed the problem.

| Where it happened | Include |
| --- | --- |
| CLI | `lixity --version`, Python version and the command with private paths replaced |
| Local browser app | Browser and version, running Lixity version and URL path without project IDs or query data. Check the running version with `lixity doctor`. [Service diagnostics](docs/INSTALLATION.md#logs) |
| Desktop app | Version from **About Lixity**, installer or test-build identity and relevant lines from the desktop log. [Desktop logs](docs/INSTALLATION.md#find-the-desktop-logs) |
| Public website, demo or sandbox | Public URL, browser and version, and the deployment source when available. [Deployment record](https://lixity.de/deployment.json) |

Review logs, diagnostics and screenshots for manuscript excerpts, account
details, local paths and secrets before sharing. Report security issues
privately. [Security policy](SECURITY.md)

## Handling security reports

1. **Acknowledge privately.** Confirm receipt in the original channel, agree on
   a follow-up date and ask for missing version, impact or access details.
   Keep the report, evidence and working notes in restricted storage outside
   the checkout. Request sensitive evidence only if a synthetic example is
   insufficient and a private transfer method has been agreed.
2. **Establish scope.** Record the affected versions, distribution channels,
   access required and possible impact. Check whether the current release,
   desktop preview, Pages deployment or an optional runtime is affected.
   For dependencies, check the installed or shipped version and whether the
   affected component is used. Start with the release SBOM or vendor inventory,
   then verify the actual environment. Use `make audit` for the project
   dependency resolution and `python -m pip_audit --path PATH` for a specific
   installed Python package directory. Audit the editor lock and vendored
   assets separately. [Dependency checks](#ci-and-test-environments) ·
   [Vendor inventory](src/lixity/ui/assets/vendor/README.md)
3. **Contain and verify privately.** Assess whether an affected artifact
   should be withdrawn, credentials rotated or users given a workaround.
   Verify the fix and a regression check with synthetic data. Keep sensitive
   diffs, issues and hosted check output private until disclosure is agreed.
   Use the existing qualification and publication process for each affected
   distribution. [Release preparation](#preparing-a-release)
4. **Coordinate publication.** Agree on disclosure timing and credit with the
   reporter. Publish affected versions, fixed versions or builds, impact and
   upgrade or mitigation steps in an advisory. Link it from the release notes,
   confirm the fix is available through each affected distribution channel and
   notify the reporter. Keep private evidence out of public artifacts.

If sensitive material appears in a public issue, avoid quoting it in replies
or copying it into a new issue. Restrict further exposure where possible,
move follow-up to the private reporting channel and assess what may already
have been copied.

## Support and governance

Lixity is maintained by its author, Matthias Fahsold. Bug reports and feature
requests run through GitHub issues; security reports follow
[`SECURITY.md`](SECURITY.md). Releases are tagged, recorded in the changelog and
distributed through PyPI, GitHub Releases and Zenodo. There is no foundation or
steering committee: changes arrive through pull requests under the repository
license, and public discussion happens in issues. The maintainer aims to respond
to reports within a couple of weeks; there is no paid support.
