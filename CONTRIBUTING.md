# Contributing to Lixity

Lixity is **open source under the AGPL-3.0-or-later**; contributions are
accepted under the same license. A separate written commercial license exists
for closed-source integrations that cannot meet the AGPL.
See [licensing](docs/LICENSING.md).

## Ground rules

- Write documentation, code comments and docstrings in English. Localized
  resources, quoted source material and linguistic test fixtures are exceptions.
- English is the default language. Automatic manuscript-language detection is
  explicit (`--language auto`); never silently use German as a default.
- Localization includes linguistic profiles and scientific explanations, not
  just labels. Prioritize German, then English, then the other supported languages;
  see the [language contract](docs/LOCALIZATION.md). This does not change the
  default analysis language or establish equal accuracy.
- Keep language-independent mathematics and machine-readable identifiers stable.
  Language-specific coefficients need documented sources and numerical tests;
  heuristics must be labeled as such, not presented as validated measurements.
- Keep the analysis engine offline, deterministic and compatible with Python
  3.10+. Discuss new required dependencies. The current runtime uses
  `pydantic`, `rich`, `orjson` and `tomli` on Python 3.10.
- Statistical code stays stdlib-only (no numpy/scipy) so wheels stay tiny
  and installs stay predictable.
- Prefer small, reviewable PRs with tests.
- Follow the storage rules below for private projects and their outputs. Use
  [`.gitignore`](.gitignore) and [the security policy](SECURITY.md) for the
  repository and deployment boundaries.
- **AI-assisted development and reproducibility disclosure:** When AI coding
  assistants or language models materially assist code, documentation or
  evaluation work, record the exact tool name, version/build and exact model
  identifier (never vague labels such as "an LLM" or "latest") in the PR
  description or reproducibility note. Maintain the software paper's
  corresponding tool-and-model disclosure separately in `paper/paper.md` when
  updating the paper. AI-assisted changes follow the same human review,
  deterministic test gates and licensing requirements as human-authored work.

## Where work belongs

| Material | Location | Commit / publish |
| --- | --- | --- |
| Engine behavior and shared UI | `src/lixity/` | Commit with relevant checks |
| Desktop host, runtime bundle and installers | `desktop/` | Commit host and packaging changes with the [app checks](desktop/README.md#local-build-and-verification) |
| Regression coverage and reusable tooling | `tests/`, `scripts/` | Commit when it protects or operates the product |
| Installation, usage, methods, interfaces and supported architecture | `docs/` | Keep the [technical manual index](docs/README.md) current and label proposals and unreleased behavior |
| OSS project entry and contributor procedures | `README.md`, `CONTRIBUTING.md` | Maintain the repository entry and link to the guides that own command details |
| Public site and examples | `docs/templates/`, `docs/locales/` and approved Pages paths | Edit canonical sources and follow [generation and preview](#generate-and-preview) |
| Repository-wide agent rules | `AGENTS.md` | Commit concise, durable guidance |
| Agent operating rules that `AGENTS.md` delegates to | `AGENT_PROFILE.md` | Commit only durable rules; a session log belongs in `.planning/` |
| Reusable agent workflows | `skills/<name>/SKILL.md` | Keep one canonical copy of each skill with links to the manuals that own implementation details |
| Task plans, session notes, temporary implementation decisions | `.planning/` | Local only, ignored |
| Browser screenshots, traces and diagnostic scratch output | `.artifacts/` or `/tmp` | Local only; reviewed public examples are a separate deliberate addition |
| Private manuscripts, retained source material, applications, agreements, correspondence and backups | Separate private project storage | Local only, including exports and diagnostics derived from them |
| Local-only copies needed in a checkout | A `private/` or `confidential/` directory | Ignored at any depth and excluded from Pages staging |
| Credentials and signing material | A credential store or the service's private configuration | Public examples use placeholders |

`AGENTS.md` governs repository work; `AGENT_PROFILE.md` contains delegated
operating rules. `docs/AGENTS.md` describes the shipped automation interface.
Keep proposals clearly marked and task checklists out of product documentation.

Stage explicit product paths and review both `git diff --cached --name-status`
and the full staged diff. Review generated HTML, PDFs, archives, images and
recordings for embedded project text, references and metadata. When a Git rule
is unclear, diagnose the path with `git check-ignore -v -- PATH`. Check tracked
paths against the repository's ignore rules with
`git ls-files --cached --ignored --exclude-per-directory=.gitignore`.
Ignore rules govern untracked files. Tracked files remain in the index.
If private material is already tracked, pause publication and report it
privately. Preserve local copies and coordinate any removal from Git history
with the maintainer. Rotate credentials that have been exposed.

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

Create disposable checkouts under the ignored `.worktrees/` directory. Keep
results, receipts and review artifacts under the main checkout's `.artifacts/`.
Set `LIXITY_BUILD_OUTPUT_ROOT` to an absolute shared directory there for
release rehearsals and local macOS builds. Both scripts accept an explicit
`--output-root` override and create a subdirectory for their own output.
Use `git worktree remove <path>` after checking the checkout status, ignored
files and evidence references. Preserve uncommitted changes and release evidence
before removal. Pass the main checkout's absolute `desktop/target` as
`CARGO_TARGET_DIR` to reuse its native build cache. For a direct check of the
installed desktop's bundled Python, use `-I -B` to protect the app signature
from new bytecode files.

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

#### Rehearse a release and review the results

Run `make release-rehearsal` locally with the [browser tools](tests/browser/README.md)
installed. The browser run connects the following author-facing checks.

| Behavior | Reviewed input and expected result |
| --- | --- |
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
`make rc-verify` and the [published-channel verification](#preparing-a-release).
For Desktop, check the installed build and run the affected action in a copy of
Warehouse 4 using the real WebView. Keep the source revision and signed bundle
identity with the [desktop rollout receipt](desktop/README.md). For Pages,
confirm the [deployed commit and assets](#publish-and-verify-pages) after the
run. Record skipped platforms and channels as unverified. This local rehearsal
uses the same fixtures for fast feedback and the release checks cover the
broader platform, artifact and publication contracts.

#### CI and test environments

Lixity is **local-first** and uses GitHub Actions **only where hosted runners,
OIDC or release infrastructure are strictly technically necessary**:

- **Run locally** for everyday development: `make check` (Ruff, `mypy --strict`,
  full pytest with `-W error`), `make browser` / `make browser-changed`,
  `make docs-check`, `make workflow-check`, dependency audits (`make audit`,
  `npm run --prefix scripts/editor check`,
  `python scripts/dependency_inventory.py audit-vendors`) and local macOS
  desktop tests, Clippy and `.app`/`.dmg` rollouts.
- **Reserve GitHub Actions** for capabilities that genuinely require hosted
  infrastructure: cross-OS builds and portability checks (Windows, Linux, Intel
  Mac), pre-tag release-candidate qualification with build/SBOM attestations
  (`rc.yml`), immutable GitHub Release publication and PyPI OIDC trusted
  publishing (`release.yml`), signed/attested multi-OS desktop installers
  (`desktop-release.yml`) and GitHub Pages deployment (`pages.yml`).
- **Keep triggers minimal**: only `release.yml` runs automatically (on `v*`
  release tags). Do not add automatic `push`, `pull_request` or `schedule`
  triggers for checks that can run locally.

Dispatch `tests`, `browser`, `dependencies`, `desktop` or `research-platforms`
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

Measure the operation authors actually wait for: a fresh public API read, a
complete analysis, or a native browser interaction. Separate fresh `Repository`
instances from repeated reads on one instance, and label a warm filesystem cache
as warm. Record synthetic input size/shape, Python version, source revision,
wall time, CPU time and several individual runs; compare their medians on the
same machine without other test workers. For an archive request, record the
record count and the page or result limit. Fixture construction, profiling and
memory instrumentation belong outside timed runs. Check both tiny records and
large payloads, including image and PDF memory. Measure the complete workflow
again after optimizing an inner loop.

Use [cProfile](https://docs.python.org/3/library/profile.html) for call attribution,
then measure again without it: its instrumentation is not a benchmark. Inspect
allocations separately with [tracemalloc](https://docs.python.org/3/library/tracemalloc.html).
Keep profiles and measurements in ignored `.artifacts/`; never add a real book
archive to tests. The existing operation-count regressions cover revision path
checks, complete archive scans for citation batches, selected-history traversal,
anchor lookups without linguistic analysis and chapter effect comparisons.
Prefer these deterministic cost checks over machine-dependent time limits.

Faster reads must preserve bounded I/O, checksums, strict schemas, source quote
verification and project isolation. Test missing/changed files, symlinked path
components, withdrawals/purges, pinned versions and a subsequent fresh read.
A timestamp or file-size signature is not a checksum. A shared `Snapshot` cache
would also change nested mutable-model ownership and external-tamper detection;
do not extend its lifetime as a shortcut. Profile remaining work before adding
threads, dependencies, a database service or a native extension.

### Preparing a release

Use Python 3.10 or newer for release tooling. In a fresh worktree, run
`make install-dev` with a supported `PYTHON`, or select an existing environment
with `VENV=/path/to/environment` when running the release commands.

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
   four Chromium shards (`browser.yml`), full native tests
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
   and verifies the immutable GitHub assets independently of candidate retention.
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
installers for an upcoming tag, qualify a single desktop workflow run from
the exact release commit on `main`. Set `DESKTOP_RELEASE_TAG`,
`DESKTOP_RELEASE_RUN_ID` and `DESKTOP_RELEASE_QUALIFICATION` before pushing
the tag. The first variable selects the tag, the second identifies the
completed run, and the third contains its reviewed qualification JSON.
The signed run produces `lixity-desktop-release-bundle`. Unsigned runs produce
`lixity-desktop-test-bundle`. The preflight checks the completed signed run and
its exact source SHA. The workflow verifies the hosted desktop build attestations and
uploads the qualified files to the same draft as the Python package. It
verifies the draft and the immutable release against those bytes. PyPI receives
the wheel and sdist from the separate Python directory. Already published tags
recover their immutable files even after the desktop handoff configuration changes
or the original build artifact expires.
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
The check matches the requested version and repository in the public record,
including records whose citation metadata links to the repository root.
Confirm the DOI before reporting archival complete. Once confirmed, add the
version DOI to that release's notes in the repository so readers can cite the
exact source snapshot. Keep the project DOI distinct in `CITATION.cff`.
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

A new release with
a lower version number requires explicit version selection by installations
already using a higher version; this workflow does not change package-manager
ordering.

### Release communication

Use the verified release notes as the source for communication. Update an
existing canonical article when the workflow changed; keep short patch pointers
proportionate to their reader impact. Preserve established article identities
and canonical URLs instead of creating a competing copy for every patch.
For examples of distinct patch and feature communication, see
[NumPy's release guidance](https://numpy.org/doc/stable/dev/releasing.html).

The release workflow publishes packages and documentation; it sends no social
posts. Keep account credentials, exact drafts, approval/send state and metric
snapshots in the separate outreach workspace. Preview the final composed text
and platform-specific limits before an explicitly authorized send. A draft or a
successful dry run is not publication. Read the destination back after sending,
record its identity and source version, and inspect an uncertain result before
retrying. Keep delivery, article views, repository activity and website traffic
as separate observations; unavailable statistics remain unknown.

### Public website measurement

The [measurement architecture](docs/ARCHITECTURE.md#public-website-measurement)
owns the component map, payload, event names and collection limits.

To read the counts, sign in to the hosted dashboard or use the existing
local reader. `outreach/metrics.py` and `outreach/MEASUREMENT.md` belong to the
local outreach checkout. Store a **Read statistics** key as
`GOATCOUNTER_API_TOKEN` in the ignored `outreach/env` file. The public site code
in `docs/assets/analytics.json` selects the hosted property. [GoatCounter dashboard](https://mfahsold.goatcounter.com/)
· [Statistics API](https://www.goatcounter.com/help/api)

```mermaid
sequenceDiagram
    actor Operator as Maintainer or daily LaunchAgent
    participant Reader as Local metrics.py
    participant Site as Lixity Pages
    participant Stats as GoatCounter
    participant Files as Private metrics directory
    Operator->>Reader: Choose rolling or fixed UTC dates
    opt Rolling read
        Reader->>Site: GET deployment.json
        Site-->>Reader: Deployed commit at read time
    end
    Reader->>Stats: GET /api/v0/stats/total with read token
    Stats-->>Reader: total, total_events, total_utc
    loop Until all path rows are read
        Reader->>Stats: GET /api/v0/stats/hits with read token
        Stats-->>Reader: Path, event flag and count
    end
    Reader->>Files: Save rolling or fixed JSON snapshot
    opt Rolling read
        Reader->>Files: Update latest.md with counts and source status
    end
```

Run from the repository root on the configured host.

```sh
.venv/bin/python outreach/metrics.py
.venv/bin/python outreach/metrics.py --fixed goatcounter 2026-11-26 2026-11-26
jq -r '.data.paths[] | select(.event) | [.path, .count] | @tsv' SNAPSHOT.json
```

The first command reads the last 14 complete UTC days for GoatCounter alongside
other outreach sources. It writes a dated JSON file and `outreach/metrics/latest.md`.
The fixed read takes inclusive complete UTC dates and prints the filename of a
separate snapshot under `outreach/metrics/`. Replace `SNAPSHOT.json` with that
path. Its console totals summarize canonical page paths. Read event totals from
`.data.paths` in fixed snapshots or `.sources.goatcounter.data.paths` in rolling
snapshots using the `event` flag. `--report SNAPSHOT` renders a saved rolling
snapshot locally. Match dates and timezone when comparing to the dashboard.

For a measurement change, regenerate the public demo with `make examples` when
the site code changes, including when setting it to `null`. This updates the
pinned demo code and image policy together. For a property change, align the
local reader's pinned host and statistics key with the selected property. Use
the repository's adapter as the sole emitter. Verify the release in this order.

1. Run `node tests/browser/pages-analytics.cjs` to check path classification,
   privacy controls and the generated demo with intercepted pixels.
2. After an authorized Pages deploy, run `make pages-verify` and check the live
   actions with the counter requests intercepted. This verifies delivered bytes
   and the browser payloads.
3. Read a completed provider window for processed counts. Record the deployment
   time when event rules change so comparisons use matching definitions.

### Updating documentation and Pages

Update the canonical reference, changelog, README and relevant guides together.
Preserve mathematical limits and JSON compatibility notes. Reuse the shared
Pages stylesheet and scripts; distinguish unreleased behavior from the current
release. Keep `llms.txt` factual.

The published guide and blog Markdown alternates are generated from HTML.
Maintain section IDs and quoted examples in the HTML source. `make docs-sync`
regenerates the Markdown and preserves those anchors and quotations.
For a substantive public-page revision, update the visible date, structured
`dateModified` and `sitemap.xml` entry together. Use midnight UTC for article
timestamps. Keep the content date for changes limited to metadata or domain
migration. Blog feed update dates come from the article's visible
`<time datetime>` values.

Maintain installation, CLI/API and contributor references in English. Preserve
localized guides, metric explanations and public entry pages. Describe language
coverage according to the available translations and validation.

Public home pages are generated from `docs/templates/*.template` and complete
`docs/locales/*.json` dictionaries. Keep the seven localized entry pages
equivalent, with a static URL, self canonical and reciprocal `hreflang` links.
The optional language suggestion offers an explicit link and keeps direct URLs
stable. Link to English technical references explicitly. Page-path measurement
distinguishes entry pages without collecting manuscript data.

Search and AI retrieval use the same maintained public evidence: descriptive
page titles, one canonical URL, readable HTML, accurate application/article
metadata, source links and real modification dates. Keep release information
consistent with PyPI, the demo and installation guidance. Do not invent ratings
or turn roadmap items into published capabilities. Google's
[AI search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
does not require special AI markup; `llms.txt` serves documentation consumers,
not a promised Google ranking improvement. Crawlability and a sitemap do not
establish indexing, traffic or inclusion in generated answers. Inspect those
outcomes through authorized Search Console and analytics access, and report
unavailable measurements as unknown.

For participating search engines, `docs/indexnow-key.txt` is a public IndexNow
ownership proof, not an account credential. Pages stages it at
`https://lixity.de/indexnow-key.txt` (legacy `https://mfahsold.github.io/lixity/indexnow-key.txt`
redirects); use that exact `keyLocation`
with host `lixity.de` so submissions stay within the apex. After an
authorized deployment, verify the public key file and submit added, changed or
removed public URLs to `https://api.indexnow.org/indexnow`. Do not submit local
preview URLs or repeatedly notify unchanged pages. An accepted request confirms
receipt, not crawling, indexing or ranking. See the
[IndexNow protocol](https://www.indexnow.org/documentation). Bing Webmaster Tools
requires its own verified access for performance and indexing diagnostics;
Google Search Console credentials do not grant Bing access.
For Bing's XML verification, Pages publishes the downloaded public ownership
proof from `docs/BingSiteAuth.xml` verbatim at the site's root. After deploying,
verify the exact bytes at `https://lixity.de/BingSiteAuth.xml` and complete
verification in Webmaster Tools.

#### Generate and preview

1. Run `make screenshots` and then `make examples` when UI assets or published
   guides change. The examples use the captured image dimensions. Review the
   captures. The docs tests compare the bundled UI assets with source bytes.
   For a product film or walkthrough, use the [video runbook](docs/videos/README.md)
   to select the capture, rebuild and review scope.
2. Run `make docs-sync` to sync version pins and regenerate the public home
   pages, Markdown alternates, `llms-full.txt` and localized metric references.
3. Run the [documentation and browser checks](#select-the-checks-for-your-change).
   Inspect desktop and mobile layouts, titles, links and reviewed media.
4. Serve the staged preview from the apex root on a loopback-only address and
   open `http://127.0.0.1:8000/` while the server is running. The staging rules select
   published content and copy the shared design-token and component assets. Add
   public paths deliberately and use absolute GitHub URLs for repository-root
   documents. The documentation tests validate links in the staged tree.

   ```sh
   pages_preview_dir="$(mktemp -d "${TMPDIR:-/tmp}/lixity-pages.XXXXXX")"
   python3 scripts/stage_pages.py --output "$pages_preview_dir" &&
     python3 -m http.server 8000 --bind 127.0.0.1 --directory "$pages_preview_dir"
   ```

The Warehouse 4 project is generated through `scripts/example_project.py`.
After changing the manuscript or research fixtures, run
`python scripts/example_project.py --backup --output NEW_DIRECTORY` in the dev
environment. Verify the new bundle and replace
`src/lixity/example/warehouse-4` with it. The shipped welcome screen restores
that bundle through the standard project-backup path.

Screenshot selection is maintained once in `docs/screenshots/manifest.json`.
Normal capture, the generated catalog and Pages staging use that inventory;
adding an image alone does not publish it. Prepare the reusable lead/support
asset handoff with `scripts/make_screenshots.py --outreach-package NEW_DIRECTORY`.
It records the source revision, working-tree status, exact media hashes, captions,
text alternatives and destinations without sending or scheduling posts. Keep one current
editorial package in the separate outreach workspace; old publication records
remain history rather than additional active campaigns. See the
[screenshot catalog](docs/screenshots/README.md).

Check labels, screenshots, capability limits and release versus current-main
claims together in README, the relevant Pages guide and the demo. Check
the public tag before carrying release-status terms such as “unreleased” into
the user manuals. Keep compatibility notes tied to the affected version and
retain old section anchors when changing published headings. The
visual-consistency browser check covers palette, contrast, focus and enlarged
text spacing. Describe the measured results within the
[documented scope](docs/ARCHITECTURE.md#visual-consistency-and-evidence).

#### Publish and verify Pages

Review the staged site inventory and the actual contents of generated pages,
reports, media and the LLM bundle before deployment. The staging rules exclude
the reserved private directories. Use reviewed public source material throughout
the documentation, including from paths that can feed generators.
A push to `main` leaves the site at its previously deployed commit. After the
reviewed commit reaches remote `main`, use `make pages-deploy` for an authorized
documentation rollout. The command passes the full local commit SHA. The workflow
checks that the dispatch resolved to that SHA and verifies the checkout before
building. The tag pipeline supplies its verified release SHA. Both paths
verify the generated documentation before staging.
Wait for the run on the intended commit, then check `source_sha` and
`workflow_run_url` in the live [deployment record](https://lixity.de/deployment.json)
(legacy `https://mfahsold.github.io/lixity/deployment.json` redirects)
and open the affected public routes. Run `make pages-verify` from that deployed
checkout to compare the exact SHA and public files with live Pages. The byte
comparison covers the localized home pages and guides, crawl files, measurement
assets, shared styles, demo, sandbox and reviewed video files. The check works
for deployments from `main` and from release tags.

After a broad website or asset update, run `make pages-verify PAGES_VERIFY_ALL=1`
to compare the complete served staging inventory. This includes individual blog
pages, fonts, screenshots and reader media. The verifier checks the deployment
identity before and after the comparison. It retries transient gateway and
transport failures on read-only requests and still requires exact bytes.
GitHub's `.nojekyll` control file is checked in the staged artifact.

#### Move Pages to the verified custom domain

The Pages workflow uses the base URL reported by GitHub. The staging script
requires the canonical custom domain at its root.
Preview the custom-domain output in a fresh directory before switching DNS.

```sh
pages_preview_dir="$(mktemp -d "${TMPDIR:-/tmp}/lixity-domain.XXXXXX")"
python3 scripts/stage_pages.py --base-url https://lixity.de/ --output "$pages_preview_dir/site"
```

Verify domain ownership in the repository owner's account settings. During the
coordinated switch, save `lixity.de` as the project's Pages custom domain, then
replace the apex web records at the DNS provider and point `www` to
`mfahsold.github.io`. Keep the ownership TXT and existing mail records. Recheck
DNS, wait for the Pages certificate and enable HTTPS before announcing the new
address. Follow the [GitHub custom-domain procedure](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site).

Deploy from the intended commit and run
`make pages-verify PAGES_BASE_URL=https://lixity.de/`. Check the `www` redirect,
the feed and the desktop download catalog.
Verify the new property in Search Console, submit its sitemap and record the
switch time in the measurement history.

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

Maintain one current product and UI path. Existing projects move forward at
releases through explicit, reviewed migrations when conversion is needed; do not
add legacy UI modes or parallel compatibility branches for an older presentation.
A presentation-only change does not require rewriting project data. Discuss
concrete unresolved data or workflow conflicts before implementing a migration.

For changes that require conversion, document the affected versions, exact scope,
implemented procedure, validation and recovery in the release notes and relevant
usage guide. Test on a synthetic project and a restored copy before applying to
the original. Preserve retained source bytes, immutable revisions, provenance and
evidence links. Do not relabel schema versions, rewrite accepted history or delete
old records merely to make a project open in the new UI. Version intentional
public JSON contract changes explicitly.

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

Use this closeout for authorized implementation work. Keep it proportional:
documentation-only and outreach changes do not require a desktop rebuild.

1. **Verify and review.** Run the affected checks, inspect `git diff` and
   `git diff --stat`, then stage explicit product paths. Inspect both
   `git diff --cached --name-status` and the complete staged diff.
2. **Commit and push.** Record the commit SHA. Do not mix unrelated local edits
   into the commit.
3. **Browser service.** For runtime or shared-UI changes, run `make restart` and
   `make doctor`. Reopen a synthetic project on the managed port and repeat the
   changed action.
4. **Installed desktop app.** For changes to `src/`, `desktop/`, packaged UI
   assets or other bytes shipped in the app, use a clean checkout of the reviewed
   commit and run:

   ```sh
   make macos-desktop-rollout
   make macos-desktop-verify
   make desktop-native-check
   ```

   The build requires a clean tree and updates `/Applications/Lixity.app` with a
   verified backup. Open the installed app in a new instance with a synthetic
   project:

   ```sh
   open -n -a /Applications/Lixity.app --args /absolute/path/to/synthetic/lixity.toml
   ```

   Confirm the window names the synthetic project, match **Tools → System Status
   & Extensions → Build** to the commit, exercise the changed workflow, quit the
   app and confirm its loopback engine exits. Never invoke bundled Python without
   `-B` or `PYTHONDONTWRITEBYTECODE=1`; direct execution can modify signed app
   resources.
5. **Report.** State the commit SHA, installed app code hash, browser-service
   state, checks and any surface not verified. A green build or test suite alone
   does not complete the rollout.

## Pull requests

1. Branch from `main`.
2. Keep public JSON contracts stable or bump `schema_version`
   (`docs/AGENTS.md`).
3. Update `CHANGELOG.md` under `[Unreleased]`.
4. New metrics: document formulas in `docs/METHODS.md` and caveats in
   `docs/STABILITY.md`.
5. Report degraded behavior. If a measurement cannot be determined, return
   unknown rather than guessing. Distinguish unreadable, invalid and absent data.
6. Replace obsolete interfaces through an explicit release transition rather than
   adding compatibility branches by default. Document the replacement and any
   required project migration; test the current path and migration behavior.
   If a transition warning is deliberately retained, state its removal version
   and test that ordinary current usage remains warning-free under `-W error`.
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
