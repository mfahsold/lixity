# Architecture and integration boundaries

This document records shared responsibilities and integration boundaries.
Product maturity, response schemas and research storage versions are independent.
[The documentation map](README.md) routes to the CLI, workspace, audio and research
manuals. [Automation](AGENTS.md) owns request and result contracts. The
[research documentation map](research/README.md) separates implemented archive
behavior from unimplemented proposals.

### Automating a revision task

The [product direction](PRODUCT.md) starts with work a writer would otherwise
repeat. Keep the calculation and its evidence in the shared engine. Resolve
language data and project preferences once per analysis. A view can shorten
a preview or translate a label without recalculating the result.

For instance, `motifs.py` applies word exclusions before ranking individual
words. Phrase detection still sees the complete token sequence. A list
preference is outside the identity of a saved scene judgment. The UI can
therefore offer a reversible shortcut without changing that judgment.
For mathematical boundaries, see the [verification approach](METHODS.md#what-the-checks-establish).

### How to read this document

| Question | Reference |
| --- | --- |
| Who owns an operation? | [Layers](#layers) and [desktop host](#desktop-host-boundary) |
| How are projects isolated and served? | [Configuration](#configuration-and-multiple-projects) and [trust boundaries](#presentation-and-trust-boundaries) |
| Who owns reader state, evidence and controls? | [Workspace presentation](WORKSPACE_ARCHITECTURE.md) |
| How are archives, anchors and exports verified? | [Research and publication](RESEARCH_ARCHITECTURE.md) and [local data model](research/DATA_MODEL.md) |
| How do audio plans, jobs and recordings move through the system? | [Audio integration](AUDIO_ARCHITECTURE.md) |
| What does the public site measure? | [Website measurement](#public-website-measurement) |

## Evolution without a second product path

### One project, connected activities

Writing, reading, analysis, research, audio and publication share an explicit
local project. The app supplies the interactive workspace, and CLI and Python APIs
make supported operations repeatable. In an optional live room, each Desktop
editor uses its own authenticated Python runtime. It binds the request to
the current project and saved service origin, projects the selected reading
text and measures drafts locally. The Rust host owns the room, access grants
and atomic per-chapter revision checks. Clients synchronize a shared draft.
The author's separate comparison and save steps use the local editor journal.
The review-file workflow uses an independent proposal inbox.
[Collaboration pilot](https://github.com/mfahsold/lixity/tree/main/desktop/collaboration) ·
[Product direction](PRODUCT.md)

The working draft, saved manuscript, analysis and retained evidence have
independent lifecycles. The editor marks analysis as outdated while writing.
When the author opens the reading view, the bound session checks the
acknowledged source digest and keeps the editor buffer and undo history alive.
[Workspace presentation](WORKSPACE_ARCHITECTURE.md)

In the current checkout, a uniquely matched unchanged paragraph can resolve at
its current line without a new archive revision. Ambiguous and edited evidence
retains a review path. Retained source editions and archived pins keep their
original scope. [Research evidence and anchors](RESEARCH_ARCHITECTURE.md)

```mermaid
flowchart LR
    Draft[Editor buffer and undo history] -.->|Optional read-only action| Compare[Compare base, current file and draft]
    Draft -->|Autosave or explicit Save| Validate[Validate document, base revision, operation and text]
    Validate --> Receipt{Identical operation retry?}
    Receipt -->|Yes| Ack[Return stored receipt]
    Receipt -->|No| Base{Current bytes match base revision or exact journaled retry?}
    Base -->|No| Conflict[409; retain draft and pause autosave]
    Base -->|Yes| Journal[Commit draft and original bytes to recovery SQLite]
    Journal --> Write[Atomically replace source when bytes differ]
    Write --> Measure[Compute missing revision measurements outside state lock]
    Measure --> Commit[Commit measurements and receipt; remove draft]
    Commit --> Ack
    Write -.->|Failure or interruption| Recovery[Inspect retained draft and original before retry]
    Draft -.->|Dirty| Stale[Mark dashboard analysis outdated]
    Stale -->|Close writing after changed save| Reload[Reload, recalculate and restore reader position]
    Draft -->|Close writing with no changes| Keep[Keep editor, selection and undo history mounted]
```

The recovery store is `.lixity/editing/recovery.sqlite3`. Comparison is a
separate read-only operation; its optional settings fingerprint is not a save
guard. Save retries are idempotent only for the same operation and content.

Server middleware owns shared project configuration loading and request
validation. Editor comparison measures exact texts in the analysis backend,
sharing the same delta fields and chapter matching with revision history and
standalone text comparisons. The view handles debouncing, focus and presentation
of the returned state.

The local editor journal records a nullable verified base revision in SQLite
schema 3. It commits the draft and original recovery bytes
before replacing the source, then commits the immutable measurements and save
receipt together. The existing recovery limit keeps verified bases for pending
drafts ahead of other versions. An older pending draft can recover its text
without an inferred historical parent. An in-process lock orders saves and
draft removals per manuscript. Editor saves, marker mutations, Word conversion
and new project manuscript creation use the same OS lock for each destination
on a local filesystem.
The hidden lock file stays beside the manuscript across atomic replacements.
The source lock covers revision checking through replacement and is released
before measurement. External editors can still change the source independently.

Manuscripts in one project share the journal and retain separate document keys.
First writes in the same service serialize schema initialization. Regular reads
open the existing database in SQLite read-only mode, where SQLite can still
maintain WAL sidecars beside the file. Pre-schema and schema 1 files complete the
existing initialization before the first read, and schema 2 stays readable
until the next write upgrades it. Initialization retries transient journal-mode
contention and checks the version again under the migration transaction. A newer
schema is rejected. The connection disables trusted schema features and checks
that the database and journal sidecars are regular files.

The timeline returns the requested window of full measurements. A revision
comparison reads only revision IDs and timestamps within its selection window,
then captures both selected rows and any required recovery text in one SQLite
read transaction. It closes the connection and releases the document and
workspace locks before recalculating measurements. The result describes the
captured revision. A request bound to an analysis context checks that context
again before returning. SQLite withholds recovery content whose storage class
or size falls outside the editing contract before the Python process decodes it.
Chapter measurements preserve their existing JSON representation. Draft
recovery, comparison and timeline responses retain their schemas.
[SQLite isolation and snapshots](https://www.sqlite.org/isolation.html) ·
[WAL checkpoints](https://www.sqlite.org/wal.html#ckpt)

The optional backup transport reads the selected document's retained text from
one SQLite snapshot, with committed WAL entries visible. Restoration inserts
validated copies into a fresh private journal keyed to the final project path
before publishing the restored folder. Save receipts and measurement history
stay with the original journal. The whole-project backup still requires
stopping all writers.

The [workspace manual](WORKSPACE.md#write-a-manuscript) owns writing behavior and
limits. The [editing RFC](MANUSCRIPT_EDITING_RFC.md) records the original design
and deferred work. The [product direction](PRODUCT.md) links observed workflows
to their evidence and availability.

Python implements the shared engine, CLI and local HTTP server. JavaScript and
CSS implement the shared workspace interface. Analysis, rendering, editing
transactions, revisions and research storage use these entry points in every
host. Compatibility changes follow the reviewed migration process.
[Contributor procedures](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md)

## Desktop host boundary

The Rust/Tauri host starts and supervises one bundled Python 3.12
process bound to an OS-selected port on `127.0.0.1`. It delivers a per-launch
secret and initial nonce through stdin. The WebView exchanges a single-use
nonce at `/_desktop/handshake` for an HttpOnly session cookie. Additional
windows share the process and origin, with independent workspace views when
they open separate projects. The managed browser service has its own lifecycle
and port. [Installation and distribution status](INSTALLATION.md#packaging-direction)

Rust validates the bounded readiness message and stops the child if startup
fails. The bundled runtime watches the lifetime of the host process. Windows
also uses a Job Object for cleanup. The startup thread can finish after the
engine becomes ready while the workspace stays open.

Rust owns the native window lifecycle, file and save dialogs, export destination
writes, and microphone capture. The server still owns project selection,
validated writes and export bytes. A small `window.lixityDesktop` bridge exposes
specific commands under the Tauri workspace capability. The host confines
WebView navigation to the exact bound loopback origin and delegates allowed
external HTTPS and mail links to the OS. Native editor close protection uses
the shared editor's dirty state. The final workspace checks queued audio off
the event loop and rechecks local edits and recording state before closing.
Rust routes System Status, handshake nonce, queued-audio and validated export
requests through one authenticated loopback transport with no proxy or
redirects. The desktop host retains the credential and returns the OS-selected
filename after saving. Python provides the runtime inventory and export bytes.
The shared UI presents the inventory using the workspace language. Browser
sessions read the same inventory via the HTTP API.
The workspace supplies the current project name to Rust for the native title.
On macOS, the title bar uses the shared background tokens and keeps the system
window controls and title-bar gestures. The Window and Help menus register with
AppKit. Windows and Linux use their platform window decorations.
A common Rust store serializes updates to
each desktop preferences, recent projects or geometry file and replaces it
after staging the complete JSON. These files keep their paths and schemas.
Browser history updates require a readable list or an absent key. An unreadable
list remains untouched until an explicit clear. After native import, a failed
cleanup of the browser copy is retried on refresh.
When a preference write fails, the current page retains the selected edition,
view and reading or review position in memory. Transferring a review position
between pages requires session storage.
Analysis panels and editing behavior continue
to use the shared UI and require verification in the actual host WebViews.
[Desktop implementation and verification](https://github.com/mfahsold/lixity/blob/main/desktop/README.md)

```mermaid
sequenceDiagram
    participant Host as Rust/Tauri host
    participant Engine as Bundled Python engine
    participant View as WebView
    participant Registry as WorkspaceRegistry
    participant Routes as Scoped route handlers
    participant Domain as Pipeline, research, editing, site or speech owner
    Host->>Engine: Start with explicit selector or --no-project and send bootstrap secret and nonce on stdin
    Engine-->>Host: lixity-desktop-ready/1 with ready, host, port and version
    Host->>View: Create window and expose the guarded desktop bridge
    View->>Engine: Exchange one-time nonce for HttpOnly session cookie
    View->>Engine: Request scoped workspace page or API route
    Engine->>Registry: Dispatch the scoped prefix
    Registry->>Routes: Bind the selected workspace handler class
    Routes->>Domain: Validate context and delegate the operation
    Domain-->>Engine: Return the result
    Engine-->>View: HTML, JSON or exact retained bytes
    View->>Host: Request native save, export or microphone capture
    Host->>Engine: For export only, send an authenticated bounded loopback request
    Engine-->>Host: Validate export bytes or status
    Host-->>View: Return saved filename, captured audio or failure
```

For any prospective native analysis kernel, measure the complete pipeline with
the native boundary in place and preserve numerical results, source identity
and public contracts. [Rust analysis evaluation](RUST_EVALUATION_RFC.md)

## Layers

| Layer | Responsibility | Must not own |
| --- | --- | --- |
| Language resources | Lexicons, patterns, labels, formula coefficients | Project-specific character lists or file paths |
| Analysis core | Metrics, paragraph profiles, uncertainty and statistical diagnostics | HTTP sessions, exports or UI state |
| `lixity.pipeline` | Resolve document language; assemble one analysis result | Implicit file reads or mutable global project state |
| CLI / `lixity.api` | Input/output contracts and threshold resolution | Duplicate analysis algorithms |
| `manuscript_editing` | Selected-source conditional writes, local recovery and cross-process source write coordination | Silent conflict merging, automatic quotation remapping or current-analysis claims |
| `project_backup` | Explicit file inventory, checksums, optional selected recovery copies and verified new-folder restoration | Live whole-project snapshots, unselected files or save receipts |
| UI | Render results using shared components and bundled assets | Recompute statistical decisions in JavaScript |
| `publication_metadata` / `pdf_export` | Validate entered imprint data and compose PDF bytes | Infer legal identities, establish rights or write output files |
| `workspace_artifacts` | Update stable build paths and rotate timestamped exports | Render a document or choose material to share |
| `lixity.server` | Loopback transport, request guards, one shared dashboard assembly and selected-workspace transitions | A second renderer, a second analysis path or CLI/service lifecycles |
| `config` / `io` / `workspace` | Explicit project metadata, atomic byte I/O and manuscript discovery | Implicit identity/publication defaults or duplicate writers |
| `lixity.service` | Managed local process lifecycle (start/stop/restart/status) | Adopting externally managed units |
| `desktop/src-tauri` | Native windows and OS integrations, bundled runtime supervision and authenticated bridge | Analysis and rendering, manuscript mutations, research storage or background network telemetry |
| Project adapters | Manuscript access, publication actions and local services | Copies of the engine |

For reading websites, `site_export` selects and stages the material.
`ui.reader_publication` renders the read-only reader and companion.
`project_metadata` provides literal text validation for several project
settings, including the PDF imprint.

The root `manuscript_document` parses text into shared source blocks.
`ui.manuscript_document` projects those blocks into the browser reader.
`lixity.canvas` exports scene boards and `lixity.research.canvas` exports
dossier boards. Follow `lixity.api` for the engine facade and
`lixity.research.api` for archive operations.

### Analysis ownership across Python, Rust and JavaScript

Python owns text classification, measurement, evidence offsets, comparison
reference values and statistical selection. The renderer projects available
analysis destinations from one registry for the reader and the overview. The
chapter median and measured value travel together in the same unit, and the
quotation projection supplies both quoted and total words to the reader.
Sticky-sentence evidence already satisfies the configured selection rule.
The reader formats the supplied counts and thresholds for the active locale.

The WebView forwards the OS-selected path verbatim. Python resolves the manuscript
and returns its canonical project directory for the Rust recent-project store.
JavaScript owns selection, focus, scrolling, localized presentation and conversion
from Unicode code points to DOM ranges.

The live reader renders compact evidence counts and ordered sentence jump
targets. The server captures paragraph inputs from the published analysis and
materializes exact evidence by chapter batch without reading the current file
again. A per-view lock coalesces cacheable requests for the same batch, and an
LRU caps serialized evidence at 1 MiB per live view. A view change invalidates
the old evidence token. Static reports embed the full evidence for offline use.

The pipeline tests check dependency direction. The dashboard tests compare the
rendered measurements, comparison positions and selection flags to prepared
Python cells. Browser tests exercise the available destinations, source ranges
and the unchanged project selector. The native WebView smoke exercises the
authenticated Rust bridge. [Selecting maintainer checks](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#select-the-checks-for-your-change)

The desktop and its system menu use the same Rust recent-project store. The
desktop imports its earlier browser-local entries once. Standalone browser
sessions keep their history in browser storage. Native menu actions identify the project
shown in the menu, even if the list order changes before the callback runs.

`lixity.math_core` is the single mathematical vocabulary of the analysis core
(robust scale, significance z, normal tail, ratio/share/density totalization,
plug-in standard errors and published effect bands). Heuristics import it
instead of restating formulas; `style_fingerprint` re-exports the historical
names for callers.

Aggregate percentages combine exact hit/token counts before presentation rounding.
The corpus function-word share comes from corpus tokens; narrower chapter/paragraph
profiles retain their documented text scope. Renderers consume the resulting value
or show unknown for older payloads, rather than reconstructing a second estimate.
Configured cue patterns and signal/motif maps validate regular-expression syntax
before analysis, keeping configuration errors outside partial output generation.

The server separates transport (`runtime`, `_base`, `handler`), selected-workspace
state (`_state`), dashboard assembly (`views`) and domain route groups. Registered
route tables drive dispatch and discovery. Scoped handlers validate and shape
requests, then delegate to the shared analysis pipeline, research API, manuscript
store, site exporter, speech owners or PDF/publication composers. They do not
implement a second renderer, analysis algorithm or archive writer.

Use codes and structured values for author-facing outcomes that cross a route.
For example, the settings route reports a stale project token as `stale-context`
and the form explains how to recover in the active interface language. The
existing response message remains available to HTTP clients. Controls derive
language choices and preset values from the engine; the UI catalog supplies
their wording.

```mermaid
flowchart TD
    CLI[CLI and Python API] --> Pipeline[Shared analysis pipeline]
    CLI --> Research[Explicit-project research API]
    CLI --> Editing[Selected-source manuscript editing]
    CLI --> Site[Static site preparation and export]
    CLI --> Speech[Speech planning and rendering]
    Desktop[Rust and Tauri host] --> Server[Python HTTP server]
    Browser[WebView or standalone browser] --> Server
    Server --> Registry[Bounded WorkspaceRegistry]
    Registry --> Routes[Scoped route handlers and context guards]
    Routes --> Pipeline
    Routes --> Research
    Routes --> Editing
    Routes --> Site
    Routes --> Speech
    Pipeline --> Core[Analysis core and language resources]
    Pipeline --> Renderer[Shared report and dashboard renderers]
    Research --> Repository[Authoritative revisions, manifests and blobs]
    Repository --> Layout[HEAD, gzip manifests, storage marker and project record]
    Repository -.->|Explicit reindex or refresh-enabled search| Search[Rebuildable SQLite search projection]
    Research -.->|Explicit source analysis| Pipeline
    Editing --> Source[Selected manuscript file]
    Editing --> Recovery[Private recovery and timeline SQLite]
    Site --> Pipeline
    Site -->|When included or curated| Research
    Site --> Bundle[SiteBundle and optional preflight]
    Renderer --> Browser
```

Arrows show delegation or derivation, not a second analysis or storage path.
Research measurements use the same core only when explicitly requested; retained
source passages do not enter manuscript baselines. The browser owns transient
selection/display state. Durable writes remain with their domain owner: research
records in the repository, manuscript and recovery bytes in the editor, project
settings in the prepared project writer, speech direction/references/chapter
artifacts in their project-local stores, and complete site bundles in the exporter.

Each HTTP server has one bounded `WorkspaceRegistry`. A view owns handler state,
cached HTML and an RLock shared by its tabs. The registry reuses the parsed
transport and route mixins without another listener or global selection. A
transition prepares a candidate before publishing its URL, and scoped API,
artifact and dossier-image links preserve that prefix.

The startup view builds once with its final prefix. The server retains UTF-8
dashboard bytes encoded in pieces and streams unchanged slices around
response-specific CSP nonces, freshness notices or editor identity. A two-slot
process limit bounds concurrent builds, and each reads at most 16 MiB per source.
The registry retains at most 64 MiB of UTF-8 dashboard bodies, evicting the
least recently used views. A view keeps its URL, selected project and evidence
identity. A read rebuilds an evicted shell. If rebuilding fails and no shell is
retained, the server returns a localized HTTP 503 with a retry interval. An
oversized successful build can serve its current response without entering the
cache. Active responses, build allocations and paragraph evidence are separate
from the HTML byte budget.

Workspace writes acquire the workspace lock before the document lock. Dashboard
reads, explicit rebuilds and the refresh following a marker write share one
per-view build lock. They capture the selected source under the workspace lock,
render outside it and recheck workspace generation, source digest and settings
before publishing. A bound editor view rechecks its document and acknowledged
revision after rendering. Settings and project transitions still own their
serialized publication.

`workspace.resolve_project_target` resolves explicit selectors. Opening selects an
existing project, while import writes browser bytes to an explicit destination
because the browser filename carries no parent path. An archive or valid directory
without a unique manuscript can open without a manuscript. `--no-project` starts
without selection. Occupied ports fail startup, and invalid explicit `serve`
selectors fail before binding or workspace selection (since v0.7.2).

`DocumentAnalysis` prepares corpus/chapter measurements and paragraph-layer cells
with rounded z and canonical notability for the fingerprint and renderers.
`DashboardRenderInput` passes the cells to `render_prepared_dashboard`.
`render_analysis` accepts `DashboardContent` for reports and `DashboardOptions` for
presentation and host capabilities. `render_dashboard` adapts inputs to the same
assembly. A bounded bundle cache retains the current presentation combinations.
`AnalysisIdentity` renders source scope and pinned provenance without scripts,
independently of unverified document context.

Native and review-site adapters use `pipeline.supplementary_reports` for dialogue,
pacing, motifs, showing and scenes. Reports reuse the supplied measurements and
the parsed chapters and counted quotations within the same source and analysis
configuration. Identical chapter/scene bodies share quotation projections and
sentence ranges within the report call. Explicit scene dividers produce separate
projections. Motif anchors verify displayed paragraph text and source lines.
Paragraph counting and evidence reuse the same token captures for function
words, modals and repetition. Quotation cues reuse their offsets only when the
recognized and unclear quotation ranges also match.
Adapters own character error policy and reader construction. Narrow CLI/API
profile and fingerprint projections use the same pipeline with their own scope.

Dashboard builds scope chapter and sentence projection reuse to the operation.
Process caches also retain small chapter-prose checks and compiled patterns.
Live dossier views in the current checkout keep up to four aggregate
measurements, keyed by project, source path, verified digest and effective
analysis configuration. They reread the saved source and settings before reuse.
Each sentence contributes its length and starter in one regex scan. Chapter
lexical divergence consumes one chapter's tokens at a time. The fingerprint and
supplementary reports reuse the accepted chapter list. Structural lexical
diagnostics retain only content tokens for their shared co-occurrence graph and
count the two keyness partitions during the same pass.

English tense cues inspect auxiliary context only for forms that can introduce
a verb group. Motif analysis tallies each phrase's chapter count from its local
positions, retaining one membership per chapter for the repeated-phrase report.

Native editor and diagram scripts negotiate gzip and use representation-specific
ETags. The live document retains its per-response nonce and private, no-store
policy. A superseded dashboard build checks its generation on admission and
between analysis, supplementary reports and rendering. Publication still checks
the current source bytes and project settings.

Dashboard refresh validates manuscript bytes before serving cached measurements and rebuilds
when a readable changed source can be rendered. **Since v0.7.2:**
`RefreshOutcome` distinguishes unchanged/rebuilt, missing, unreadable and failed
refreshes. Missing/unreadable sources and config/render failures retain the last
successful HTML, metadata and source digest, with a per-response localized
freshness notice and a plain GET retry route. They do not relabel old measurements
with an unvalidated source identity. Recovery after a failed rebuild requires a
successful rebuild; recovery from a read outage can validate identical bytes
without recomputing. Explicit analyze/rebuild requests fail when the selected
source is unavailable. No versioned JSON fields or automatic configuration
watcher are added. Research overviews reuse one validated archive snapshot without
a persistent cache.

Plain inline prose uses the existing markup cleaner directly when it contains
none of the escape, code or link openers. Syntax-bearing input retains the same
delimiter recognizer; the optimization changes neither the counting projection
nor exact source/display identities. Language profiles own word boundaries;
first-person matching normalizes apostrophe variants only in its comparison key,
leaving source text and starter-diversity tokens intact.

### Shared grammatical tense backend

The optional `CorpusConfig.tense_model` selects `grammatical_tense.py` through
`TenseMatcher`; analysis adapters do not implement independent morphology.
`grammatical_parts` resolves chapter quotation context before paragraph-granular
parsing. The profiler includes blockquote context while retaining its established
body/list membership. Corpus/scene, paragraph, CLI and native/website evidence
reuse the same composition and exact component ranges. The private in-memory
LRU is bounded and never persists manuscript strings. `verb_grammar.py` owns
pure morphology and language-specific periphrase classification; it does not
load models, retain text or select evidence scope. `grammatical_tense.py` owns
dependency composition, bounded memoization and scoped evidence projection.
The `linguistic_models.py` adapter preserves common immutable `SyntaxToken`
offsets across spaCy and explicit Stanza profiles, including multiword-token expansions.
Installed models are explicit machine resources, with no inference-time download or regex fallback.
See [methods](METHODS.md#optional-grammatical-analysis) and
[configuration](USAGE.md#grammatical-tense).

## Manual manuscript associations

[Pinned manuscript associations and guarded research writes](RESEARCH_ARCHITECTURE.md#manual-manuscript-associations)

### Passage research presentation

[Passage matching, review and dossier context](RESEARCH_ARCHITECTURE.md#passage-research-presentation)

### Static reading websites

[Static website preparation, read-only transport and publication](RESEARCH_ARCHITECTURE.md#static-reading-websites)

## Configuration and multiple projects

This section owns isolation and multi-project selection. Field definitions live in
[USAGE configuration](USAGE.md#configuration-corpusconfig); the UI path lives in
[saved project settings](WORKSPACE.md#saved-project-settings).

`project_structure.inspect_project`
owns one metadata-only read model for the native Project overview, `lixity
project` and `api.inspect_project`. It reuses the strict root-local TOML reader
and workspace selectors; the inspector passes its bounded configuration mapping
to selection instead of reopening settings. Configuration byte limits apply to
the actual descriptor read, including a file that grows after metadata checks.
Ordinary analysis/settings reads retain their existing behavior.

The `lixity-project-structure/1` envelope distinguishes inspection completion
(`ok`), error findings (`has_errors`) and incomplete observations (`truncated`).
Roles describe existing conventions, not a second registry. Research directory
presence is not archive validation. Output provenance remains `unknown` until
a producing source/settings record exists; neither timestamps nor embedded
assertions establish it. Submission roles have no inferred dossier/path binding.

This is a bounded metadata observation, not an atomic filesystem snapshot. The
native route binds it to the selected project context; output downloads share
the eligibility checks, revalidate source/configuration aliases and file identity,
bound the descriptor read, and reject changed scoped contexts. The browser loads
the overview only on activation/refresh and drops stale pending responses. Static
reports/websites receive neither the overview shell nor local inventory data.
There is no migration, cleanup operation or general file manager. Explicit
document-role bindings and generation provenance remain future model work.

Explicit root settings own author identity, publication, reading-site profiles,
chapter registers and project-local character profiles; user/ancestor defaults cannot supply them.
The same boundary covers place names, term profiles and dossier preferences.
The native dossier and analysis detail settings use model schema bounds and
defaults for controls and submit through the prepared project writer. The
analysis limits that must increase in order share field groups between the
renderer and model validation.
The optional root `manuscript` setting follows the same project-only boundary.
`config.read_explicit_project_config` reuses the existing TOML parser but reads
only root pyproject/lixity files and promotes failed reads to errors.
The server middleware owns this lookup for dashboard analysis, PDF preparation,
manuscript search, linked research passages and revision requests. The native
term review can return a dossier's own occurrence rows while retaining overlaps
with other configured terms. Paragraph jumps check line range, hash and exact
quote offsets against the displayed manuscript.

The local workspace fetches the packaged diagram renderer when a diagram comes
into view. Concurrent diagrams share the request. The exported reader embeds
the renderer when a prepared publication contains diagrams so it can open offline.
The native view, PDF composer and website exporter all use this selected root,
including when the manuscript is in a subdirectory with another configuration.
`workspace.configured_manuscript` owns contained relative-path resolution without
reading source bytes. `discover` applies explicit → configured → conventional
selection and validates configured regular files. The read-only Research CLI
uses the same path owner after validating its archive, then preserves its domain
review of missing/unreadable source bytes. Python text-analysis APIs stay explicit.

**Since v0.7.3:** `workspace.resolve_manuscript_target` selects
one root/source pair before analysis configuration is loaded. Command-level
`--project` and root-configured omission use strict root-local settings; legacy
explicit files and conventional scenes/build discovery without `--project`
retain their existing merge. The Research CLI normalizes omitted manuscript
input after validating its archive. These selectors do not change a running server's project or any JSON
result encoding.
Output scene filters run after complete measurement; explicitly planned IDs remain
separate from measured rows and never influence descriptive baselines.

`project_identity` compares only bounded
manuscript metadata syntax, without rewriting text or affecting measurements.
`PublicationSettings`/`PUBLICATION_FIELDS` supply field validation to configuration,
settings and PDF composition. `pdf_export.compose_pdf` composes bytes for CLI and
HTTP; callers own output writes. Front matter uses entered data, and syntax checks
do not establish publication compliance.

Since v0.7.0, manuscript PDFs use one presentation projection
(`manuscript_document`) of the shared Markdown blocks. It retains structure and readable
inline styles rather than using the statistical prose filter. Book, editorial
and submission layouts share block placement and the same PDF document engine;
the analysis report retains its metric tables. Editorial geometry reuses
`BookLayoutConfig`, which also remains available to embedding adapters.

The dossier PDF starts from one accepted dossier revision and its pinned
quotations. It uses the same Markdown projection, table layout, font embedding,
pagination and PDF outline engine. The native route captures the research context,
renders from one archive snapshot outside the workspace lock, and validates the
selected context again before delivering the PDF.

`config.prepare_project_settings` validates one settings candidate while
preserving unrelated TOML values. The route renders that candidate,
commits through `PreparedProjectSettings`, then publishes session/cache state.
Decode, validation, render or replacement failures publish none of the candidate.
Selected-context tokens bind source/root and both root config digests. Publication/
register saves and manuscript PDF downloads reject stale required context. Config
reads accept regular nonsymlink files and verify the opened descriptor's identity.
The optimistic commit guard checks observed identity and bytes immediately before
replacement; it is neither an external-editor lock nor a manuscript content pin.

**Since v0.6.0:** explicitly requested language/threshold defaults
reuse this transaction and its project token. Session-only Apply remains the
default. Installed configuration metadata derives publication bounds from the
same model/field registry used by rendering and validation.

The text and binary writers share same-directory staging, mode preservation,
fsync and atomic replacement. An unchanged output skips staging and the optional
replacement guard. Text comparison preserves equivalent line endings. Binary
comparison reads at most the new output's length plus one byte. A larger
binary target is already known to differ. If a comparison read fails or
existing text cannot be decoded, the writer stops before staging.
Source snapshots still hash the exact bytes used for their normalized text.
`Workspace.publish` preserves distinct same-minute artifacts, recognizes historical
archive names and prepares the stable artifact before replacement. Failure stops
before archive rotation.

`load_project_config(path)` searches from its supplied path and merges supported
project/user settings. Pass the intended mapping to `resolve_document_config` and
`resolve_thresholds`; explicit options win. An empty mapping selects code defaults
without discovery. The facade's `profile`, `fingerprint`/`passport` and `dashboard`
accept that mapping; `None` retains threshold discovery for compatibility.
Use `analyze_document(text, config, thresholds)` when several outputs need the same
measurements. Project adapters own their characters, motifs, paths and artifacts.

Shared owners preserve failure signals across interfaces: configuration discovery
reports metadata/read failures and malformed TOML sections through its existing
warning channel; the guarded `FileUtils` source reader also serves dialogue,
pacing, motifs and showing CLI commands. Low-level structure reports reuse the
English `CorpusConfig` default, while explicit `auto` retains detection.
`StyleFingerprint.from_metrics` rejects non-finite feature values and invalid
standard errors before scoring; documented unavailable-value conventions remain
separate. Research claim-confidence and evidence-relation normalization belongs
to `research.api`; supplied invalid HTTP values fail rather than receiving an
omission default.

The analysis core computes chapter-versus-rest Cliff effects from sorted finite tie
groups in O(C log C) per feature rather than rebuilding and comparing C separate
rest-of-manuscript lists. Integer wins/losses and the C−1 denominator preserve
exact effect values, including ties and signed zero. This changes computation
cost rather than the statistical interpretation, reference scope or JSON schema.
Sn likewise selects each high inner median by binary partition of two monotone
distance sequences around a sorted observation, then takes the low outer median.
Finite observations use O(C log C) work and O(C) memory with the same Gaussian
scaling and floating-point distances. Direct nonfinite inputs retain the legacy
exhaustive behavior; production feature validation still rejects nonfinite data.

The shared Markdown parser defines measurement prose and chapter numbering.
Inline counting retains visible link labels and excludes link targets,
images and code. It stays separate from displayed paragraph text and quote identity;
zero-token chapters retain their source numbering. `characters.CharacterProfile`
owns literal alias/declared-POV validation and its discoverable schema; one resolver
serves CLI, API and dashboard. Declared POV stays separate from lexical mention counts.
Paragraph profiles cover body/list blocks; legacy whitespace counts remain
separate. Token regex flags are preserved, while linguistic cue patterns have a
case-insensitive compiler. [Methods](METHODS.md) defines exact scopes and numerical
conventions. Scene groups compare only explicitly assigned manuscript observations.

Research revision preparation, section edits and grouped saves reuse strict
validation and one repository commit. Section reads, preparation and image placement
share the code-aware ATX heading parser. Review follows recorded links and revision
pins, without inferring contradictions. Images reuse immutable source/version/blob
records, never fabricated text passages; textual analysis rejects them. Attachment
and dossier revision publish atomically. Purge retains identity for honest unavailable
placeholders, not image bytes. Shared limits come from `research.limits`.

**Since v0.7.6:** PDF/video attachments reuse that same capture,
source context, CAS transaction, revision and lifecycle model. Separate
`lixity:media/...` pins and additive `media` read arrays preserve the PNG/JPEG-only
image interfaces. Videos and retained-only PDFs opt into record/manifest v9; earlier accepted records
remain byte-identical and the manifest version never rolls back.
PDF attachments retain bytes without extraction; the existing PDF ingest path
still extracts text, and textual analysis reads its verified extraction rather
than decoding a PDF container as UTF-8. Video container checks do not claim codec
decodability or content safety. Native exact reads support bounded single ranges;
the UI uses ordinary video controls and explicit PDF/download links, never active
document embedding. Static exports reuse the same renderer and approved resource
maps, with source files omitted unless explicitly selected.

## Presentation and trust boundaries

Use packaged `design-tokens.css` for shared color, type, spacing and surface
roles. Put reusable markup styles in `components.css` and let each surface own
its responsive layout. Wrapping action rows and full-width form controls share
layout rules there. Use the spacing scale for tool gaps, including in compact
views, and the control radius for grouped teleprompter buttons. For example, `.ui-surface-frame` supplies the shared
border and shape for homepage panels and dossier media. Local frame variants
use the component's background and radius properties. Test shared styles in
both the staged site and a packaged workspace. Use the system sans-serif for controls,
section labels and dialog text. Use reading typography for manuscript prose and
monospace for code, paths and time readouts. Choose sizes and weights from the
shared type scale so controls retain the same hierarchy across tools.

The sandbox uses the public site shell and theme with the packaged panels,
controls and measurement cards. Its exercise layout and visualizations live in
`assets/sandbox.css`. The shared site script respects its analytics opt-out.
The workshop batches analysis after typing and refreshes pending results before
copying a report. A local file read only replaces the passage if the read
succeeds within the configured limit and no later edit or read has superseded it.

The dashboard is a self-contained HTML file. Python bundles CSS and scripts; no
CDN or frontend build step is required. Chapter-title tooltips use text nodes,
not executable markup. Rendering and point picking share projected coordinates. Animation
is scheduled only while rotation is enabled and the page is visible. The live
shell applies a per-response script nonce and default-deny CSP; bundled components
require no `unsafe-eval`.

Research media reuse bundled PhotoSwipe 5.4.4 for retained images and
generated diagrams. Mermaid Tiny 12.4.1 owns diagram syntax/layout and initializes
only when a diagram first becomes visible; restrictions disable resource loading,
click actions and configuration directives, with source retained on failure.
Leaflet 1.9.4 provides geographic vectors. In editable native workspaces, visible
maps enable OpenStreetMap tiles by default; users can turn off the background or
choose the offline sketch. Read-only exports start with offline vectors and no
tile requests. Tile requests stop outside the visible map/project context. Tiles
reveal the client IP and viewed area; attached historical images remain
independent evidence, not calibrated basemaps.

### Logging

`src/lixity/env.py` centralizes shared runtime, service, logging, speech and OCR
environment settings, enforcing consistent boolean (`1`/`true`/`yes`/`on`), port
and path parsing without reading project files or mutating process state.
Domain-specific variables remain with their owners, including `LIXITY_LANG`,
`LIXITY_PDF_FONT_*`, `LIXITY_SERVICE_RECORD` and OCR checkpoint fingerprint inputs.
XDG data, cache and state overrides must be absolute; empty or relative values
use the per-user defaults. `XDG_RUNTIME_DIR` must additionally name a usable
directory or remains unavailable.

`src/lixity/log.py` is the one logging entry point. Modules log through
`get_logger()` under the `lixity` tree; the CLI keeps stdout as its result
channel and sends logs and other diagnostics to stderr. Text logger lines use UTC
(`YYYY-MM-DD HH:MM:SS UTC LEVEL lixity.<area> message`) with standard levels,
resolved from an explicit argument, else `LIXITY_LOG_LEVEL`, else DEBUG while
`LIXITY_DEBUG`/`--debug` is active, else INFO. On current main,
`LIXITY_SPEECH_LOG_LEVEL=DEBUG` enables audio-specific data-flow diagnostics
without enabling DEBUG for unrelated branches. `LIXITY_LOG_FORMAT=json` emits
one structured Python record per line. `log_event` preserves numbers and
booleans alongside the text message and omits unavailable fields.
`speech_observability.py` adds the strict `lixity-audio-event/1` registry for
current audio events: only allowlisted primitive fields, random trace/span IDs,
per-render sequence numbers and stable reason codes are accepted. Unknown fields
and objects are counted and discarded, never stringified.

The managed service appends the child's stderr to `service-PORT.log`;
`rotate_service_log()` bounds that file at service start (one writer per file,
rotated to `.1`–`.3`). The stderr handler follows `sys.stderr` at emit time,
so `redirect_stderr`, the captured service descriptor and tests all see the
same stream. On current main, request diagnostics retain only controlled route
names, methods and status, omitting workspace IDs, query strings, unknown paths
and response error text. Audio events exclude manuscript, direction text,
references and paths. Captured stderr may contain other contextual details and
must be reviewed before sharing. Log rotation happens at service start, not
continuously while the service runs.

Trusted audio POST responses include a server-generated `X-Lixity-Diagnostic-Id`.
Their `audio_operation` record carries the controlled route, status and time
through response headers. Failures use WARNING. Successful writes use INFO and
frequent status checks and plan requests use DEBUG. Native browser fixtures can
retain this envelope in the bounded synthetic evidence produced by the test
runner's `--diagnostics` option. Desktop host logs combine Rust and Python lines.
Client-only microphone or WebView failures remain in the browser console.

Audio renders send the same random diagnostic ID to the worker in the optional
`X-Lixity-Render-Id` header; the request JSON is unchanged. The worker accepts
only 16 lowercase hexadecimal characters for this field, logs `unknown` for
other input, and assigns its own request ID. A received ID is untrusted and
serves only to correlate logs, never to authenticate a request. The Services &
audio queue exposes the same operational ID. DEBUG audio events follow source and
plan access, reference validation/materialization/embedding, cache
preflight/lookup/store/prune, synthesis request/response, pause/tempo/level/fade/
encode assembly, atomic publication, chapter retention and opt-in site-audio
selection. `audio_profile_switch` warns when
effective identity or delivery fields change between segments, using change
booleans only. No event accepts prose, instructions, transcripts, IPA, reference
or speaker IDs, paths, URLs, content hashes, custom provider bindings,
credentials or raw exceptions.

`ui/dimensions.py` renders a semantic score table from the same measured points
as the canvas. It keeps chapter titles, available scores and native chapter links
usable without JavaScript; native rotation/zoom controls call the same projection
renderer. Unmeasured chapters and absent axes are omitted.

### Visual consistency and evidence

[Shared visual roles, accessibility and navigation](WORKSPACE_ARCHITECTURE.md#visual-consistency-and-evidence)

### Annotation semantics and visual identity

[Annotation and measurement semantics](WORKSPACE_ARCHITECTURE.md#annotation-semantics-and-visual-identity)

### Shared manuscript reader

[Source blocks, evidence and passage controls](WORKSPACE_ARCHITECTURE.md#shared-manuscript-reader)

### Interaction ownership and evidence

[Workbench state, navigation and design evidence](WORKSPACE_ARCHITECTURE.md#interaction-ownership-and-evidence)

### Component vocabulary and markup rules

[Component contracts, dialogs and form controls](WORKSPACE_ARCHITECTURE.md#component-vocabulary-and-markup-rules)

### Design system: one scale, one control language

[CSS bundle order and verification](WORKSPACE_ARCHITECTURE.md#design-system-one-scale-one-control-language)

### Stateful panels: the component layer (vendored Preact + HTM)

[Stateful component and refresh contracts](WORKSPACE_ARCHITECTURE.md#stateful-panels)

### GitHub Pages & Brand Asset Pipeline

[Asset sources and refresh pipeline](ASSETS.md) is the maintainer index for the
brand, backgrounds, screenshots and film. Public documentation pages under `docs/` use a minimalist 5-file favicon and
web-manifest stack: `favicon.ico` (`sizes="any"` multi-resolution fallback),
`docs/assets/brand/mark-adaptive.svg` (adapting to `prefers-color-scheme: dark`),
an opaque `docs/assets/brand/apple-touch-icon.png`, `docs/assets/brand/icon-192.png`,
and `docs/assets/brand/icon-512.png`, wired via `docs/manifest.webmanifest`.
`scripts/build_brand_assets.py` (`make brand-assets`) deterministically renders the
raster PNG, ICO, and WebP derivatives from `docs/assets/mark.svg` using
ImageMagick. GitHub Pages runs the same `make docs-generated-check` gate as local
development before staging. Release preparation and `make docs-sync` use the
same generators for version pins, language-specific homepages, Markdown guide
exports, the agent documentation bundle, and the seven metric references.
The reference renderer shares the app's terminology and built-in defaults.

```mermaid
flowchart LR
    Sources[Templates, locales and maintained docs] --> Sync[docs-sync generators]
    Sync --> Generated[Homepages, Markdown alternates, feed, LLM bundle and metric references]
    Generated --> Verify[docs-generated-check]
    SVG[Reviewed SVG brand sources] --> Brand[build_brand_assets]
    Brand --> Icons[PNG, ICO, WebP and social derivatives]
    Verify --> Stage[stage_pages public tree]
    Icons --> Stage
    Stage --> Pages[Authorized Pages workflow]
```

### Public website measurement

GitHub Pages serves static public files at `https://lixity.de/`. A small browser
adapter classifies link activations and sends a measurement pixel to the hosted
GoatCounter site. A separate local Python process reads provider aggregates.
[GitHub Pages hosting](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)
· [GoatCounter pixel protocol](https://www.goatcounter.com/help/pixel)

```mermaid
flowchart LR
    subgraph Public[Public website]
        Pages[GitHub Pages]
        Browser[Visitor browser]
        Pages -->|HTML, JavaScript and public site code| Browser
        Browser --> Gate{Allowed origin and path, first activation, valid config and no DNT or GPC?}
        Gate -->|No| Skip[No measurement request]
    end
    subgraph Hosted[Hosted GoatCounter site]
        Pixel[Image GET /count]
        Totals[Processed aggregates]
        Stats[Statistics API]
        Pixel --> Totals --> Stats
    end
    subgraph Local[Local maintainer environment]
        Reader[Private Python metrics reader]
        Snapshots[Private JSON snapshots and Markdown report]
        Reader --> Snapshots
    end
    Gate -->|Yes| Pixel
    Reader -->|Authenticated HTTPS statistics read| Stats
    Stats -->|Totals and per-path rows| Reader
```

| Component | Responsibility |
| --- | --- |
| Pages loader and public config | `site.js` loads the adapter on ordinary instrumented pages. Public-domain work reports load it directly. Both use `analytics.json` for the public GoatCounter site code. [Loader](assets/site.js) · [Configuration](assets/analytics.json) |
| Author-workspace demo | The public demo generator pins the same site code in `data-site-code` and permits the exact `/count` image URL in its Content Security Policy. The demo snapshot keeps `connect-src 'none'`. [Demo generator](https://github.com/mfahsold/lixity/blob/main/scripts/example_publications.py) |
| Browser adapter | Checks the exact apex origin or legacy HTTPS project mount and stops before reading config for Do Not Track or Global Privacy Control. It activates once per document after a valid site code loads. [Adapter](assets/analytics.js) |
| Hosted counter and local reader | GoatCounter receives the GIF request and processes it under its site settings. The local reader uses separate authenticated statistics endpoints and retains the reported aggregates. |

The adapter uses the native `Image` API to send a fire-and-forget GET. For an
observed page load it sets `e=false`, `p` to the pathname, `t` to the public
title capped at 200 characters, and `r` to the referring origin when available.
For a matching `a[href]` click it sets `e=true`, `p` to the event name, `t` to
its fixed label, and `r` to empty. The outgoing HTTP referrer is suppressed.
`rnd` busts per-request caches. In-flight state stays in browser memory, with a
limit of 20 images and a ten-second timeout. The payload excludes full link
URLs, query strings, fragments, form entries and manuscript or research data.
The sandbox, metric reference, curated reader and companion, local app and
user exports operate outside this measurement path.
[Visitor notice](https://lixity.de/#website-measurement)

| Event | Recognized link action |
| --- | --- |
| `install-open` | Open the installation guide or reference, or select the download section of a supported homepage |
| `download-click` | Activate a desktop installer download on the installation guide (guide open and installer click stay separate) |
| `demo-open`, `blog-open` | Open the author-workspace demo or an individual blog article |
| `echo-install` | Open installation from the repetition guide or after an exercise in the public demo. The desktop link shown after keeping a version can count this event for any workshop exercise. The same click also counts as `install-open`. |
| `passage-arrival-{bluesky,mastodon}`, `passage-start-{bluesky,mastodon}` | Count a tagged first-look guide arrival and an exercise link activation on that guide for the December passage pilot. Only fixed event names leave the browser. |
| `exercise-completion` | After viewing both preset versions, the reader may explicitly confirm and return to the guide. The guide consumes a tab-session flag once. The sandbox sends no measurement request. Completion totals include untagged readers. |
| `sandbox-open` | Follow a link to the browser exercise |
| `social-clip-open`, `pdf-download` | Open a reviewed localized social clip or activate one of the five prepared manuscript PDF links |
| `repository-open`, `pypi-open`, `mastodon-open`, `bluesky-open` | Follow a recognized repository, package or profile link |

Same-path jumps inside the demo, an article or the installation guide stay
outside the corresponding opening events. The homepage download-section link
is a measured action. A link action and a measured destination page load are
separate observations. Event names carry neither the source page nor its
language. Delivery requires JavaScript, an activated adapter and a reachable
counter. Actions before activation are skipped. Provider session handling can
combine repeat actions or page loads. [GoatCounter events](https://www.goatcounter.com/help/events)
· [GoatCounter sessions](https://www.goatcounter.com/help/sessions)

## First-run journey (server contract)

Empty workspaces offer create/open/import actions. After a successful workspace
transition, a fresh render opens manuscript analysis when chapters exist, otherwise
research. Standalone read-only reports expose no project actions or welcome journey.
Shared language packs own the copy; the optional public-example link does not
affect offline operation.
Project creation selects the new workspace only after configuration and requested
Research setup succeed. A setup failure retains created files and the previous
selection, reports the incomplete destination, and explains recovery through
**Open Project** after correcting its configuration or archive.

## Repository tooling

Developer tools in `scripts/` operate releases, documentation staging, public
examples and browser checks; they are not packaged engine behavior. Existing
platform startup scripts delegate to `lixity service`. [CONTRIBUTING.md](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md)
owns workflows and checks; `make help` lists entrypoints.

Run `.venv/bin/python scripts/audit_configuration.py --json` for a local
review queue of numeric comparisons, string collections, timers and possible
language branches. Python collections and comparisons use the syntax tree.
Other matches use line patterns and can include comments or miss multiline
expressions. Review source modules separately from tests, vendored code and
generated examples. Keep protocol invariants in their owning implementations.
Move editorial defaults to catalogs and language rules to language profiles.

## Verification

Python checks cover domain behavior, orchestration, language resources, transport
and versioned contracts. Optional browser suites inspect synthetic desktop/mobile
workflows. Release verification compares packaged modules, UI assets and typing
metadata against source bytes. Adapter tests belong with their project; no private
manuscript is required. See [contributor checks](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#development-setup).

<a id="external-research-libraries-since-v1190"></a>

## External research libraries

[Zotero integration and geographic evidence](RESEARCH_ARCHITECTURE.md#external-research-libraries)

<a id="shared-document-orientation-and-metric-presentation-current-main"></a>

## Shared document orientation and metric presentation

[Dossier navigation and chapter measurement dialogs](WORKSPACE_ARCHITECTURE.md#shared-document-orientation-and-metric-presentation)

## Project audio direction, timeline export and external audio pipelines

[Speech planning, synthesis, job ownership and audio exchange](AUDIO_ARCHITECTURE.md#project-audio-direction-timeline-export-and-external-audio-pipelines)

<a id="native-engine-registry-and-phonetic-author-voices-unreleased"></a>

### Native engine registry and phonetic author voices

[Native engine registry and pronunciation controls](AUDIO_ARCHITECTURE.md#native-engine-registry-and-phonetic-author-voices)

<a id="native-model-residency-unreleased"></a>

### Native model residency

[Worker lifecycle and reference embeddings](AUDIO_ARCHITECTURE.md#native-model-residency)

### Authored passage direction

[Source-bound direction ledger and editor](AUDIO_ARCHITECTURE.md#authored-passage-direction)

### Synchronized Teleprompter and Reading Runway

[Teleprompter and recording exchange](AUDIO_ARCHITECTURE.md#synchronized-teleprompter-and-reading-runway)

### Microphone hardware calibration and voice reference acquisition

[Calibration, capture and reference acquisition](AUDIO_ARCHITECTURE.md#microphone-hardware-calibration-and-voice-reference-acquisition)
