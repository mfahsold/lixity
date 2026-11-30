# Architecture and integration boundaries

This document records shared responsibilities and integration boundaries.
Product maturity, response schemas and research storage versions are independent.
[The documentation map](README.md) routes to the CLI, workspace, audio and research
manuals. [Automation](AGENTS.md) owns request and result contracts. The
[research documentation map](research/README.md) separates implemented archive
behavior from unimplemented proposals.

### How to read this document

- Builders: start with [Layers](#layers), then [Desktop host boundary](#desktop-host-boundary).
- Integrators: start with [Configuration and multiple projects](#configuration-and-multiple-projects),
  then [Presentation and trust boundaries](#presentation-and-trust-boundaries).
- UI contributors: start with [Presentation and trust boundaries](#presentation-and-trust-boundaries),
  then [Shared document orientation](#shared-document-orientation-and-metric-presentation).
- Website maintainers: see [Public website measurement](#public-website-measurement)
  for the browser adapter, external counter and local read boundary.

`lixity.research` owns explicit-project captures, immutable snapshots, citations,
authored records and a rebuildable SQLite/FTS5 index. It does not import into
`lixity.pipeline`. Source analysis may use the shared engine and UI, but research
sources never join manuscript baselines automatically.

The [local data model](research/DATA_MODEL.md) diagrams the current reference
chain and publication process, and separates authoritative archive data from
the disposable search database. Historical interchange proposals do not define
the accepted local schema.

## Evolution without a second product path

### One project, connected activities

The product is a local manuscript workspace, not only an analysis report viewer.
Writing, close reading, research, linguistic investigation, audio preparation
and publication are activities around an explicit project. The app is the
interactive workspace; CLI and Python APIs make supported operations repeatable.
“Platform” describes these shared foundations, not cloud collaboration or a
general-purpose plugin marketplace.

Editing introduces a mutable working text alongside retained source versions,
research evidence and derived analysis. Those lifecycles must stay distinct:
an old analysis does not become current because a save succeeded, and a retained
quotation does not silently move to a new passage. The editor marks analysis as
outdated while writing. Its reading session requests a document identity and
acknowledged source hash, checks the analyzed and current source hashes, and uses
the ordinary dashboard in a same-origin frame. The parent keeps CodeMirror and
its undo history alive. Only this dedicated native response allows same-origin
embedding; ordinary dashboards deny framing. The bound session hides
project-switching controls. Automatic anchor remapping and continuous analysis
remain future work.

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
| `manuscript_editing` | Selected-source conditional writes, local recovery and shared in-process write coordination | Silent conflict merging, automatic quotation remapping or current-analysis claims |
| `project_backup` | Explicit file inventory, checksums, optional selected recovery copies and verified new-folder restoration | Live whole-project snapshots, unselected files or save receipts |
| UI | Render results using shared components and bundled assets | Recompute statistical decisions in JavaScript |
| `publication` / `pdf_export` | Validate entered publication data; compose shared PDF bytes | Infer legal identities, establish rights or write output files |
| `lixity.server` | Loopback transport, request guards, one shared dashboard assembly and selected-workspace transitions | A second renderer, a second analysis path or CLI/service lifecycles |
| `config` / `io` / `workspace` | Explicit project metadata, atomic byte I/O and manuscript discovery | Implicit identity/publication defaults or duplicate writers |
| `lixity.service` | Managed local process lifecycle (start/stop/restart/status) | Adopting externally managed units |
| `desktop/src-tauri` | Native windows and OS integrations, bundled runtime supervision and authenticated bridge | Analysis and rendering, manuscript mutations, research storage or background network telemetry |
| Project adapters | Manuscript access, publication actions and local services | Copies of the engine |

### Analysis ownership across Python, Rust and JavaScript

Python owns text classification, measurement, evidence offsets, comparison
reference values and statistical selection. The renderer projects available
analysis destinations from one registry for the reader and the overview. The
chapter median and measured value travel together in the same unit, and the
quotation projection supplies both quoted and total words to the reader.
Sticky-sentence evidence already satisfies the configured selection rule.
The reader formats the supplied counts and thresholds for the active locale.

Rust owns native file selection, windows and authenticated transport. The
WebView forwards the selected project path exactly as received. Python resolves
the manuscript and returns its canonical project directory for the desktop
recent-project store. JavaScript owns selection, focus, scrolling and rendering
the supplied values. Conversion from code-point offsets to DOM ranges happens
at the display boundary.

The live reader renders compact evidence counts with the manuscript. It loads
the exact ranges for a chapter batch from the corresponding rendered workspace
view. The server holds the serialized batches with that view, and the reader
creates DOM ranges for the requested layer. Static reports retain their
embedded evidence so that reading and passage navigation work offline.

The pipeline tests check dependency direction. The dashboard tests compare the
rendered measurements, comparison positions and selection flags to prepared
Python cells. Browser tests exercise the available destinations, source ranges
and the unchanged project selector. The native WebView smoke exercises the
authenticated Rust bridge. [Selecting maintainer checks](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#select-the-checks-for-your-change)

The desktop and its system menu use the same Rust recent-project store. The
desktop imports its earlier browser-local entries once. Standalone browser
sessions manage their own history. Native menu actions identify the project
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
    Speech --> Planner[Speech plan compiler]
    Planner --> Exchange[Timeline JSON and SSML]
    Planner -->|CLI| Render[Shared PCM renderer]
    Planner -->|Native HTTP| Jobs[Server-owned SpeechJobs]
    Jobs --> Render
    References[Single references and ordered sets] --> Policy[Reference identity and engine policy]
    Policy --> Render
    Render -->|Fresh or cache miss| Adapter[Selected native worker or explicit provider]
    Render -.->|Chapter cache hit| Cache[Verified raw PCM segment cache]
    Adapter --> Assembly[PCM assembly, tempo, level, fades and pauses]
    Cache --> Assembly
    Assembly --> Audio[Atomic CLI output or temporary native job WAV]
    Audio -->|Chapter scope| Artifacts[Source-bound retained chapter audio]
    Renderer --> Browser
```

Arrows show delegation or derivation, not a second analysis or storage path.
Research measurements use the same core only when explicitly requested; retained
source passages do not enter manuscript baselines. The browser owns transient
selection/display state. Durable writes remain with their domain owner: research
records in the repository, manuscript and recovery bytes in the editor, project
settings in the prepared project writer, speech direction/references/chapter
artifacts in their project-local stores, and complete site bundles in the exporter.

One server process can retain independent project views through its bounded
`WorkspaceRegistry`; tabs that use the same view share that view's state.
Opening selects an existing project in a view; importing browser bytes creates
one at an explicit destination. A browser filename does not identify its original
parent directory. An archive may open without a manuscript.
`workspace.resolve_project_target` resolves explicit selectors; API research
calls stay explicitly scoped. An occupied port fails startup. Since
v0.7.2, an invalid explicit `serve` selector fails before binding or selecting a
workspace. Valid directories without a unique manuscript can still open as empty
workspaces; `--no-project` explicitly starts without project selection.

`DocumentAnalysis` reuses corpus/chapter measurements for the fingerprint and
renderers. Core analysis and supplementary reports share parsed chapters and
counted quotation projections for identical body text within that analysis.
Reports reuse the prepared projections only for the same source and analysis
configuration. Motif locations verify the original displayed paragraph and
source lines before exposing a text anchor. It also prepares paragraph-layer cells, including
rounded z and the canonical notability decision. The typed `DashboardRenderInput`
passes these through to `render_prepared_dashboard`; `render_analysis` accepts
`DashboardContent` for reports and `DashboardOptions` for presentation and host
capabilities. The low-level `render_dashboard` remains a thin input-preparation
adapter to this same assembly. A bounded bundle cache retains all current
presentation combinations instead of evicting the native CSS/JS on every render.
Backend-owned `AnalysisIdentity` keeps source scope and pinned provenance
independent of unverified document context and renders them even without scripts. Narrower profile/fingerprint requests use the same pipeline. Native
and review-site adapters obtain dialogue, pacing, motifs, showing and scenes from
`pipeline.supplementary_reports`, reusing the supplied analysis measurements.
The supplementary reports reuse the quotation projection and sentence ranges
for identical chapter or scene bodies within that call. Explicit scene
dividers still produce independently projected scene bodies.
Character error policy and reader construction remain at the adapter boundary;
smaller CLI/API projections do not acquire additional panels.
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

The archive reader reduces read cost within these existing operation boundaries.
Revision reads perform one complete containment walk immediately before bounded
I/O, followed by checksum and schema validation; public checked-path helpers
retain their safety contract. A small initial read avoids allocating the entire
32 MiB object ceiling for tiny JSON records. Larger seekable objects rewind
and use the original bounded read, avoiding a second payload-sized allocation;
nonseekable buffered streams retain bounded continuation. Timestamp parsing uses the native ISO calendar
parser for strict ASCII records, with guards for older accepted syntax. Full
snapshots still read and verify every accepted revision; no filesystem metadata
shortcut or cross-request parsed-record cache replaces those checks.

Citation batches derive active source-version heads once per verified snapshot
read, while each citation still verifies its pinned passage against retained
bytes. The comparison head never changes the cited version. History selects one
identity's contiguous accepted revisions and serializes change metadata without
copying dossier bodies. These projections are local to the call. The existing
lifecycle index keeps citation availability separate from factual accuracy.

Plain inline prose uses the existing markup cleaner directly when it contains
none of the escape, code or link openers. Syntax-bearing input retains the same
delimiter recognizer; the optimization changes neither the counting projection
nor exact source/display identities. Language profiles own word boundaries;
first-person matching normalizes apostrophe variants only in its comparison key,
leaving source text and starter-diversity tokens intact.

Research backup export and restoration share complete manifest-chain validation
in `research.archive`: bounded, checksum-verified objects must satisfy the
versioned manifest model, project identity, consecutive generations and root
termination. Invalid or incomplete history fails before output replacement or
restored-store publication. Inventory paths use the repository's existing
containment/symlink boundary, which also rejects parent components. Record and
manifest schemas describe canonical JSON independently of its physical encoding.

**Since v0.7.6:** `research/storage.json` explicitly selects the current gzip
manifest layout (`research-storage-local/1`, `manifest_encoding: gzip`). New
projects store manifests as `research/manifests/HASH.json.gz`. The shared
repository accessor bounds both compressed input and decompressed JSON, checks
gzip integrity and verifies SHA-256 over the exact original JSON bytes. HEAD,
parent hashes, revision records and retained source bytes keep their identities.
Normal reads require the current marker; plaintext archives need the explicit
`research migrate-storage` command. The old plaintext transport is restricted to
migration and portable restore, rather than silently selected per file.

Migration validates the accepted ancestry and creates or verifies a
non-overwriting portable backup outside research storage and its cache. It
restores and audits that backup before taking the final writer lock and comparing
HEAD. All accepted gzip objects are staged, flushed and verified before atomic
marker publication. Only then are their matching plaintext copies removed;
unpublished recovery files remain untouched. Interrupted staging keeps the
plaintext layout authoritative. Interrupted cleanup leaves valid compressed
storage and can be retried with the verified backup. Temporary backup verification
requires room for a restored copy as well as both physical manifest encodings.

**Since v0.7.6:** explicit research audit reuses this manifest-chain validator.
Its `records` count describes accepted revision objects, including historical
authored revisions, rather than current identities or source files. Additive
`manifest_history_checked` and `manifest_capacity` fields distinguish verified
ancestry from entry usage; incomplete checks and unavailable capacity remain
unknown. The capacity ceiling comes from the existing manifest model, with an
advisory warning at 90% usage.

Each accepted write retains a complete compact JSON manifest of accepted revision
entries, compressed as an individual gzip object. Sources and blobs are referenced
by hash, while authored record files retain complete immutable revisions.
Consequently, many small edits can make
manifest storage grow faster than new record bytes. Unchanged authored edits
create no snapshot, and grouped transactions reduce the number of full manifests.
Old manifests remain necessary for accepted ancestry verification. Compression
reduces their byte size; it does not introduce delta manifests, change full-snapshot
growth or remove the 100,000-entry ceiling, which includes historical revisions.

Portable exports retain `research-export-local/1` and canonical uncompressed
`research/manifests/HASH.json` members inside the gzip-compressed tar container.
The physical storage marker is omitted. Inventory checksums still describe those
canonical bytes, not compressed-object hashes. Restore validates the portable
envelope and complete ancestry, then converts manifests in its private staging
directory to the current gzip layout before validating and publishing the store.

**Since v0.7.3:** export owns the repository writer lock from
accepted-snapshot selection until its compressed candidate is self-contained.
This serializes commits and purge against the copied records/blobs. Root pointers
come from that snapshot; stored object content addresses and the bytes actually
copied must agree. The candidate is flushed before output replacement. A failure
before replacement preserves the previous backup; a later directory-sync failure
reports published output with uncertain durability. Restore validates envelope
shape, identifiers, digests and optional sizes before inventory reads, rejecting
duplicate members. Export format and canonical records remain unchanged.

## Manual manuscript associations

`research.manuscript` owns `ManuscriptClaimLink`, separate from imported source
evidence. Explicitly permitted quote retention pins a reviewed claim revision and
an immutable `paragraph-profile-text/1` anchor: project-relative path, source and
displayed-paragraph hashes, source lines and Unicode-codepoint offsets. The first
opted-in save requires record/manifest v7; reads never upgrade existing archives.
Historical v3.0.1 supports only v1–v6 despite its higher product number.

`pipeline.paragraph_identity` supplies the same identity to rendering and research.
Anchor reads use the same displayed-paragraph projection as the
full profiler, without running linguistic counters or chapter aggregation.
The parser's chapter membership, inline display text, line spans and hashes
remain shared. Literal occurrence matching counts overlapping occurrences;
an ambiguous quotation is rejected rather than pinned to its first match.
`FileUtils.read_source_snapshot` binds raw bytes and decoded text; creation checks
source containment and bytes again before publication. Review uses the validated
archive snapshot and existing pipeline paragraphs. It preserves anchors and claim
pins, distinguishes missing from unreadable sources, and leaves ambiguous or moved
candidates for explicit review. It does not infer factual support.

Manuscript routes validate both selected manuscript and archive contexts before
calling the API. Saved-quote counts join explicit associations from one coherent
snapshot, disclose differing revision pins and do not establish manuscript use or
nonuse. Rendering preserves exact resolved quote spans and complete text search.

**Since v0.7.2:** relation navigation opens an association's pinned
claim revision, then its explicit pinned dossier reference. Scoped Review routes
join saved manuscript associations by those references, independently of the
dossier's derived current-claim list. Only existing exact anchor matches offer
passage jumps. The document origin/return context is ephemeral and guarded by the
current project/source/research context. Its compact work thread displays the
return destination (chapter/line span or originating dossier) and one return action.
Record identity and pinned/current revision metadata belong to the record viewer,
where they can be inspected without repeating them in primary navigation.
Return or a changed project/source/research context clears the thread;
no archive/backend schema is introduced.
Native selection uses ephemeral paragraph-local UTF-16 offsets and direction,
rebuilt against exact paragraph text on return so annotation repaint cannot
mutate a saved live Range. Saved archive offsets remain Unicode codepoints. Existing citation
envelopes retain source version, passage identity, hashes and offsets. Ordinary
source reading is not relabelled as the historical cited version. Retained quote
cards do not provide a full historical-source reader. Dossier readers group
authored notes, derived current-linked claims and citations, while global claims
and decisions remain available through their existing routes.

Ordinary authored CLI updates require a reviewed revision, change kind and reason;
when the archive snapshot is omitted, the backend's current read guards the same
strict writer. Changed associations require reviewed pins; races fail without retry.
`research.revisions` shares candidate validation across exact writes,
dry runs and batch preparation. Prospective comparison uses one snapshot for both
values; historical comparison resolves saved revisions without repinning. Section
reconciliation changes only the selected body subtree while ordinary field changes
use the same candidate. HTTP, images, acknowledgements and batches retain their
explicit guards. No preview establishes that a future write will succeed.

Since v0.7.2, normalized authored content equality is decided in
`research.revisions` after complete metadata, field and association validation.
An unchanged candidate returns the exact prior record, preserving its revision,
encoding and historical pins. Mixed batches publish changed members only; invalid
operations reject the entire batch. `research.repository` retains the writer
lock and concurrent HEAD check even for an empty commit, then returns without
rewriting retained bytes, HEAD or the disposable SQLite index. Immutable JSON
records, blobs, manifests and HEAD remain authoritative; no archive migration or
second store is introduced. Decision acknowledgements remain append-only events,
not authored-content no-ops.

`research.dossier_edit` encodes an explicit leading JSON comment and
the exact body as a Markdown draft. It validates identity/base and delegates to
existing three-way preparation; ready changes become ordinary batch operations.
Versioned reviewed packets bind project and snapshot through the shared backend.
The archive stays authoritative: there is no parallel store, watcher or two-way
sync. Exports use exclusive publication outside the archive/internal directory.
The canonical project writer lock remains the only mutex; diagnostic error types
distinguish contention, read-only/permission failures and other I/O errors.

### Passage research presentation

**Since v0.7.6:** manuscript review can inspect a unique moved/adjusted quotation
before accepting its new anchor. `manuscript-links.js` reuses the report's current
line span and resolved Unicode offsets, verifies its exact saved quotation and
rechecks the displayed project/source context at activation. The existing navigation
bridge opens the paragraph without a write; resolved-only inline markings and
explicit re-pin acceptance remain separate. This adds no archive fields or
semantic contradiction detector.

**Since v0.7.6:** the shared lightweight paragraph projection also retains the
parser's chapter number and title. Manuscript review derives
`resolved_chapter_num` and `resolved_chapter_title` from the unique current
paragraph, including unaccepted moved/adjusted candidates. Missing, unreadable,
changed or ambiguous passages return null chapter fields. These are additive
fields in `research-manuscript-review-local/1`, not new archive data. Native and
read-only review group retained quotations by current chapter; CLI review exposes
the same location. This does not count character appearances or scene membership.

Authored dossier content and derived manuscript views have different ownership:
refreshing locations must not create dossier revisions or rewrite accepted pins.
Future term discovery must distinguish a lexical mention from physical presence;
consistency checks need explicit author-approved rules and contextual scope.
Chronology conflicts require explicit time/place assertions, not inferred dates
presented as facts. Dossier composition and semantic conflict detection are not
implemented by this chapter view.

Current character dossier evidence measures coverage and match positions
before materializing paragraphs. A native read expands the requested page
within its paragraph and byte limits. The full saved report expands all
matching passages when the project requests excerpts. Its compact form uses
the same measurements with no passage rendering. Pagination still binds the
source and analysis digest and keeps absolute chapter-body ranges and verified
reader targets.

**Since v0.7.6:** creation rejects an active association for the same claim and
exact source-path/paragraph/line/offset occurrence. The current source and claim
guards still apply; a different occurrence is not deduplicated merely because
its wording matches. `ManuscriptLinkExistsError` carries the existing link ID;
the native route reports `duplicate-link`, distinct from stale-context/archive
errors. Native selection keeps the existing association and prevents repeated
submission for that claim. Existing stored duplicates are not automatically
merged, withdrawn or re-pinned.

**Since v0.7.6:** dossier navigation supports named collections with explicit
reading order. A dossier can appear in several collections, and unassigned
dossiers remain discoverable. Membership and order live in the project's
`[dossier_collections]` configuration, independently of authored record revisions
and accepted evidence pins. The [workspace collection editor](WORKSPACE.md#organizing-dossier-collections)
and `lixity research dossier` share the same collection operations.

**Since v0.7.3:** `manuscript-links.js` selects exact saved
associations with the same resolved lines, paragraph hash, codepoint span and
quotation matcher used for manuscript marks. Explicit paragraph activation
composes existing GETs for pinned claim/dossier records and current dossier
decision reviews; it adds no endpoint or archive schema. The first five
associations and first five decisions per displayed dossier have explicit totals.
Current dossier context is distinct from the historical claim/dossier pins.

This composition stays in the existing link closure, with its root, project,
source and review-generation guards. Duplicate exact reads coalesce within an
activation; inconsistent snapshot envelopes fail instead of mixing versions.
`LixityWorkbench` owns the `research` context tool alongside values and dossier,
and `LixityReadingThread` owns the exact passage return. Opening a context neither
replaces the prose node nor saves records. Unlinked text, an uninitialized archive,
unavailable data and failed/stale reads have distinct states. The public demo
uses the same static website projection and read-only profile as exported
project reading copies.

### Static reading websites

`site_export.prepare_site` reads an explicit project and assembles a bounded
`SiteBundle`. Review mode uses the shared pipeline and `render_analysis`, with
the native UI's read-only capabilities. Its research data is a separate opt-in
projection of one verified snapshot; original source files and full extraction
text require another opt-in. Snapshot-scoped native response helpers avoid
repeatedly loading the archive. No global cross-request archive cache or relaxed
corruption check is involved.

```mermaid
flowchart TD
    Project[Explicit project and selected manuscript] --> Options[Validate mode, profile, chapter cap and opt-ins]
    Options --> Source[Read source and root config; apply appendix boundary]
    Source --> Need{Research snapshot needed?}
    Need -->|Review with research, reader or companion| Snapshot[Verify one accepted research snapshot]
    Need -->|Default review| Mode{Mode}
    Snapshot --> Mode
    Mode -->|review| Review[Full manuscript analysis; optional prepared research reads]
    Mode -->|reader or companion| Curated[Resolve profile; apply physical cap; select entries and resources]
    Curated --> Extras[Optional reader analysis and source-bound chapter audio]
    Review --> Bundle[SiteBundle with static files and versioned manifest]
    Extras --> Bundle
    Bundle --> Check[Recheck source, config identity and bytes, and any selected research HEAD; validate inventory]
    Check -->|Changed or invalid| Reject[Explicit failure; no output published]
    Check -->|Current| CLI[CLI directory export]
    Check -->|Current| HTTP[Native HTTP ZIP export]
    CLI --> Stage[Stage files, flush and fsync]
    Stage --> Directory[Atomic no-replace directory publication]
    HTTP --> Recheck[Recheck selected manuscript context]
    Recheck -->|Changed| Stale[409; discard candidate]
    Recheck -->|Current| ZIP[In-memory ZIP attachment]
    Bundle -.->|Optional preflight invocation| Preflight[Measure complete HTML, ZIP, files and media]
```

Preflight measures an already complete candidate and is not a mandatory stage of
ordinary export. Preparation itself enforces data, revision and bundle limits, so
invalid or oversized candidates can fail before a preflight report exists.

Reader and companion modes resolve a validated root `site_publications` profile
against that snapshot. They select current or explicitly pinned dossier versions,
unique heading subtrees, public titles and chapter release gates before rendering.
They never serialize native Research responses. Manuscript analysis is absent by
default; the explicit reader analysis option calls the shared pipeline on the
physically exported chapter text, with default language settings and thresholds.
Chapter selection applies the original project's appendix boundary before the
export is assembled. The analysis then uses only the selected chapter bodies
with editorial comments removed and their line boundaries preserved.
Whole-dossier citations and geography require explicit profile fields; original
image, document and video bytes require a separate, one-export choice. Reverse associations, internal
claims, decisions and history are not inferred publication selections.

An export cap removes later entries and dependency assets before serialization;
reader mode additionally truncates canonical manuscript chapters and omits markers,
front matter and appendices. Companion mode passes no manuscript blocks to the
shared reading shell. Both reuse the literal ReaderBlock renderer and native
Markdown, diagram, image and geographic components. Browser-local progress is an
explicit reading aid, scoped to publication identity, source hash and cap. It does
not establish access rights: included later bytes remain inspectable. Invalid or
unavailable storage starts at chapter zero, and preview never advances progress.

Curated publications use a subset of the existing dashboard script recipe,
omitting controllers whose workspace/editor DOM is absent. Shared Markdown,
citations, media, navigation and the static read provider remain the same code.
The offline Mermaid library is included only when the introduction or any prepared
entry contains its case-insensitive keyword, including entries revealed later.
This deliberately conservative test can retain unnecessary bytes; it does not
introduce another Markdown parser or fetch a missing library from a CDN. Native
workspaces retain their complete script recipe for interactive content changes.

The embedded `lixity-read-only-site-data/1` response table contains enumerated
prepared reads. Validated token variants reference their exact prepared response
so the site stores each payload once. The first-loaded static transport returns
these reads without a server, rejects mutation and unknown requests, and never falls back to a
host's `/api`. Shared UI owners suppress unsupported editing and administrative
actions. Retained media uses explicit bundled-resource mappings; maps start
with offline geometry, without external tiles or implicit analytics requests.
Browser-local reading preferences remain available.

**Chapter audio, available in 0.8.0,** is a separate reader-only export opt-in. Successful
native chapter rendering retains a bounded project-local artifact with exact source
identity and WAV integrity metadata; explicit imports bind a recording to a selected
chapter and source without claiming alignment. The export adapter selects only
current-source artifacts within the physical chapter cap, verifies them, and copies
WAV bytes into `assets/audio/`. It never invokes synthesis or exports reference
recordings, private profile configuration or provider credentials.

The public `lixity-reader-audio/1` inventory contains chapter/title, file hash/size,
duration and generated/imported origin. It is shared by the site manifest (`/3`
when audio is included) and curated publication data (`/2` with audio). The existing
player consumes these static files; no parallel player or live `/api` fallback is
introduced. Partial chapter coverage is explicit, and an audio request with no
matching current artifact fails. Existing default and analysis-only exports retain
their schemas and capability boundaries.

`export_site` publishes a fresh directory only after complete assembly; existing
destinations are rejected. The native `site-export` route downloads an in-memory
ZIP, bound to the current manuscript metadata token and rechecked selection.
It does not publish a site or create files in the source project. The website
manifest inventories scope, source identities and file digests. It is a public
projection contract, separate from archive entity/manifest versions; it does
not supply accounts, encryption, copy prevention or a restorable backup. See
[the data model](research/DATA_MODEL.md#reading-website-projection) and
[the sharing workflow](WORKSPACE.md#export-a-reading-website).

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

`FileUtils.atomic_write_bytes_if_changed` is the shared text/binary writer:
same-directory staging, complete write, flush, mode preservation, fsync and atomic
replacement. Unchanged bytes skip replacement and its optional guard. Errors
propagate, temporary stages are cleaned, and no direct-overwrite fallback exists.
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
its responsive layout. For example, `.ui-surface-frame` supplies the shared
border and shape for homepage panels and dossier media. Local frame variants
use the component's background and radius properties. Test shared styles in
both the staged site and a packaged workspace.

The sandbox uses the public site shell and theme with the packaged panels,
controls and measurement cards. Its exercise layout and visualizations live in
`assets/sandbox.css`. The shared site script respects its analytics opt-out.

The dashboard is a self-contained HTML file. Python bundles CSS and scripts; no
CDN or frontend build step is required. Chapter-title tooltips use text nodes,
not executable markup. Rendering and point picking share projected coordinates. Animation
is scheduled only while rotation is enabled and the page is visible. The live
shell applies a per-response script nonce and default-deny CSP; bundled components
require no `unsafe-eval`.

Research media reuse bundled PhotoSwipe 5.4.4 for retained images and
generated diagrams. Mermaid Tiny 12.3.0 owns diagram syntax/layout and initializes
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

The local dashboard, reading exports and Pages share `ui/assets/design-tokens.css`.
Components use its heading, body, metadata, reading measure and spacing roles.
Fields and secondary actions use distinct boundaries, with shared surface and
elevation tokens for panels, tables and dialogs in both themes.
The manuscript reader can override its own font and leading. Authored Markdown
notices and modal shadows resolve through the selected color scheme, including
the system setting. Heatmap
text selects contrast from cell luminance. Native controls, visible boundaries,
focus outlines and non-color cues support navigation. [WCAG contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html),
[target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)
and [text-spacing overrides](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html)
inform the checks. The shared defaults define the product's presentation.
Exact tokens and dimensions belong to CSS and executable checks rather than a
second prose specification.

**Since v0.7.3:** prose heading roles cover all six Markdown
levels; subordinate headings do not fall through to small browser defaults.
Fenced code inherits its block's size instead of compounding inline-code scaling.
Shared controls inherit the interface font; canvas labels resolve the same UI and
technical font tokens through the existing style probe. Serif manuscript text,
system interface text and monospace technical notation remain distinct roles.
[Fluent typography guidance](https://fluent2.microsoft.design/typography) informs
this role-based hierarchy. [Wallace et al. (2022)](https://research.adobe.com/publication/towards-individuated-reading-experiences-different-fonts-increase-reading-speed-for-different-individuals/)
found individual differences in font-related reading performance; that does not
establish one best font or a reading-speed benefit for Lixity.

The manuscript is the primary workspace. Analysis supports passage selection
and interpretation; retained evidence and authored dossiers provide context.
These are connected views over the same project, not independent products.

**Since v0.7.2:** interactive dashboards use a fixed project sidebar
on wide screens, with manuscript/analysis first, research second and settings
third. Narrow screens keep a horizontal switcher. Tab orientation and keyboard
navigation change together; the sidebar scrolls independently if its controls
exceed the viewport. Plain exported reports retain their document layout.
Both presentations use the same renderer, labels, data and action handlers.
The desktop navigation uses the shared `ctl` toggle. Companion reading applies a
temporary collapse override only in the analysis view; closing restores the manual
choice. Responsive changes keep the mobile switcher available. Exact manuscript
return actions reuse the existing paragraph navigation and the same anchor matcher
as inline association marks, with a current project/source context check on click.

**Since v0.7.3:** the native shell renders the product row,
primary destinations, project identity, project actions and secondary version/
license information in that DOM order. Navigation no longer depends on runtime
reparenting. App chrome uses interface typography; exported document headers keep
their existing presentation. The shared collapse owner hides project context and
actions while retaining product identity and all three destinations.

### Annotation semantics and visual identity

**Since v0.7.6:** [the central product vocabulary](LOCALIZATION.md#product-vocabulary-and-ownership)
distinguishes counted observations, interpretations, actions and saved state.
The existing resource packs own labels; each resolved key has one definition.
Presentation names describe actual measurements and effects while public
numeric identifiers remain language-neutral. The localization contract also
defines action/category distinctions, German voice and the native language
setting's existing analysis/interface coupling.

The [claim ladder](LOCALIZATION.md#evidence-levels-for-analysis-claims) adds
explicit evidence levels and an author-intent role. In the scene panel, the
analysis engine supplies recognized quotation counts, sentence lengths and
within-scene comparisons. The renderer labels the evidence and its scope.
The two measurement tracks share the order of the manuscript. A separate
detail shows the quote-block length classes and their thresholds. Review
questions and author-entered hypotheses sit in the intent role. They use
ordinary interaction feedback and a neutral surface, distinct from measured
directions and magnitudes. [Method cards and rationale](METHODS.md#scene-evidence-and-dramaturgical-rehearsal)

**Since v0.7.6:** manuscript annotations distinguish the assertion
being made, using pattern, position and a visible label as well as color. This
is the central design contract; exact token values and dimensions remain in CSS.

| Layer | Meaning and visual role | Existing owner |
| --- | --- | --- |
| Counted text | Violet solid underlines identify mapped words, sentences or patterns counted by the selected metric. The inspected span can receive a temporary wash. | `analysis-evidence.js` and native CSS Highlight ranges |
| Paragraph comparison | Blue/orange direction and raw-value markers compare a paragraph with its chapter reference; notable paragraphs have a subtle edge wash. A difference is not a quality verdict. | Shared paragraph profiles, `dashboard.js` and reader CSS |
| Saved research | Neutral dotted inline borders identify exact saved quotation associations. A book icon and localized Research/count label open their context. Neither count nor line pattern establishes truth, confidence or statistical significance. | `research.manuscript`, `manuscript-links.js` and its stylesheet |
| Search | The active query's background mark identifies literal matches. It can coexist with a research border or native analysis highlight. | `interactions.js` text renderer |
| Work markers | Explicit author notes and tasks remain authored actions. A diagnostic never creates one automatically. | Existing marker API and controls |
| Author intent | Explicit author cards record why an information beat is placed at a point in the manuscript. The interface labels the authorship and the review state in text. | Scene panel and project-local rehearsal state |

The same measurement semantics apply in the native workspace and read-only
review website. Rehearsal state belongs to the editable workspace. Curated
reader/companion publications expose only their selected content.

The rehearsal keeps an experimental card order in memory. Saving an intent or
its order requires an explicit action. A saved order describes one hypothesis
about disclosure and leaves measurement rows in manuscript order. The server
checks source, analysis and author-state identities before updates. Changed
evidence leaves a saved card available with a visible review state. A reviewer
selects the current scene again before confirming the card. Measurements,
authored rehearsal state and the source manuscript have separate storage and
write paths. [Character knowledge proposal](research/KNOWLEDGE_HORIZON_RFC.md)

Research uses neutral foreground/surface/line tokens. Its icon is decorative;
the visible localized label supplies the accessible meaning. The selected
research context tab retains a navigation underline and surface, rather than
borrowing the quantitative comparison scale. Dotted borders remain distinct from
solid counted-text underlines in forced colors. Global focus/hover/selected
feedback keeps its interaction role and does not become a new analytical result.

The architecture keeps one source document and separate projections. The research
owner resolves persisted codepoint anchors with project/source/version guards;
`renderParagraphText` composes their DOM marks with search matches and preserves
native selection. Analysis owns derived, verified UTF-16 ranges through CSS
Highlights. It must invalidate those ranges after DOM-mark changes rather than
replace research markup, count DOM decoration or infer source identity from a
color. Opening either context neither retains new source bytes nor writes records.
Pointer evidence cards anchor beside the hovered words on their actual rendered
line, rather than at the start of a potentially long sentence. The initial
horizontal pointer offset remains stable while reading; moving to another line
of the same span reanchors the card. Explicit next/previous navigation returns
to the selected range anchor, independently of the old pointer position.

The existing Markdown counting projection applies NFC before linguistic matching.
`text_normalization.counting_view` supplies conservative inverse codepoint ranges
for literal evidence without normalizing display text or manuscript bytes. The
NFC identity path needs no offset table; changed canonical clusters map only at
complete boundaries. Ambiguous cuts keep the measured count and report incomplete
mapping. Original paragraph hashes, line anchors and research quotation identities
remain authoritative. This is not a parallel parser or a full grapheme segmenter.

`tense.TenseMatcher` is the shared lexical cue owner for corpus measurement
units and paragraph profiling. Default finite-form precedence resolves a curated
present-only form against a productive past guess; explicit pattern overrides
keep independent matching. This owner does not perform a full grammatical parse.
Its bounded German construction pass owns recognized auxiliary/participle spans
before counting remaining lexical cues. Positive and ambiguous candidates stay
distinct internally; inventory absence must not imply grammatical certainty.
The same result feeds corpus units, paragraph profiles and native review.
The project-local review policy includes a semantic identity so a counting-rule
change invalidates saved decisions even when source and configuration are equal.

Each measurement explanation must identify the metric, unit, granularity,
comparison reference and availability/support. The paragraph-layer selection and
chapter metric dialog currently have separate view owners; their values and
standardizations must not be treated as interchangeable. A future consolidated
selector, distribution/trend strip or redesigned measurement dialog must reuse
those measured projections and the existing workbench/return owners. Those
specific presentation changes remain design proposals, not shipped controls or
a new analysis engine. See [reader usage](WORKSPACE.md#reading-paragraphs) and
[automation hooks](AGENTS.md#34-dashboard-interaction-contract-for-embedding-and-ui-automation).

The lightweight cue engine remains the default. Since v0.7.6, optional installed
grammatical models provide a separate explicit measurement mode. The
[shared backend](#shared-grammatical-tense-backend) exposes model/language/version
and policy identity, preserves exact source-offset mappings and keeps grammatical
predictions distinct from observed word-pattern evidence. Opening an analysis
view never downloads a model or invokes remote manuscript processing. See
[language validation](LOCALIZATION.md#direction-for-deeper-grammatical-analysis).

### Shared manuscript reader

**Since v0.7.2:** `ui/manuscript_reader.py` emits the shared command
surface. The interactive manuscript stays continuous while an **Analysis** toggle
exposes diagnostic presentation in place. Turning the layer on does not open a
dock or apply the navigation-collapse override. Its absolute gutter marker does
not consume prose width or change line wrapping. The constant accessible name,
pressed state, switch indicator and visible On/Off text distinguish that choice
from the active context tool; the state label reserves enough width for either
localized value. Dense comparisons use an overview with a return to the preserved
passage and prior overlay choice. There is one
canonical manuscript DOM; changing tools or analysis visibility does not replace
its source text or create a hidden duplicate reading tree. Loaded-project chrome
uses a class emitted by the renderer; it does not use a body-level `:has` query
over the mutable prose tree, which would broaden annotation/style invalidation.
Project identity remains visible in the workspace shell independently of authored
document headings. Reading hides the analysis overview's navigation and releases
its reserved column; the overview retains its own destinations. The original
source heading stays intact. The existing workbench owner controls this state;
no prose observer or second navigation state is introduced.

Exact analysis evidence in v0.7.3 is a separate optional projection, collected
inside the existing paragraph-profile pass. `ParagraphMatcher` owns the same
resolved counters used for profiles and literal evidence; the UI does not run a
parallel linguistic detector. `DocumentAnalysis.evidence` is not part of default
analysis/profile JSON. The renderer appends its paragraph-identity envelope to
existing lazy paragraph data. Native CSS Highlight ranges preserve the prose DOM;
a single Preact leaf owns the explanation card. Only visible paragraph generations
are prepared, with explicit codepoint-to-UTF-16 conversion and hash validation.
Search/research mark changes invalidate derived ranges, not source identities.
Analysis visibility, metric changes and workspace changes cancel stale cards and
marks. Unsupported or unprovable mappings remain explicit unavailable states.
Tense evidence extends the same optional envelope without adding
measurement layers or paragraph JSON fields. `TenseMatcher.spans` and `count`
share effective cue selection; the existing normalization mapper retains exact
display offsets. The backend names mixed, switched or combined triggers. The
passage inspector shows verified cue buttons before collapsed counts and help;
the existing evidence owner verifies and reveals their ranges independently of
the selected measurement. It never repeats a tense detector in JavaScript.
Since v0.7.4, the paragraph menu opens one existing passage inspector. Its
measurement action captures the source point and uses the evidence owner; its
research action delegates to the existing explicit passage association reader.
An identical accepted manuscript-review report in the same source/project
context retains its list nodes, preserving native dialog focus-return targets.
A changed report or list filter still renders; errors clear the accepted report.
The presentation keeps computed counts and authored research separate without
a new context state or transport contract. The dashboard prepares the paragraph
comparison score and scale position together. The floating card renders that
position and the native counts. If the position is missing, the card shows the
comparison label and score without a scale.

The reader's directly visible controls share one metric selector and independent
switches for underlining counted passages and marking differing paragraphs. A
single projection of the active filters drives the deviation count, arrow targets
and empty state. Explicit passage actions restore the confirmed source position
and clear a filter that blocks their destination. Tense cues use the same evidence
owner and stay independent of the selected measurement. Passage details and the
chapter measurement dialog show the reason and main action directly. Tooltips
provide optional context.

Browser preferences preserve each choice, including deliberate None and disabled
switches. The desktop bridge sends validated updates to the existing Rust display
preferences store so changes in loopback origin leave the choices usable. First
explicit Analysis On defaults to `asl` only without a saved choice. Explicit
measurement inspection delegates visibility to the workbench owner without
overwriting disabled paint. Missing cryptographic verification remains distinct
from a mismatching paragraph identity.

The existing paragraph menu snapshots a native pointer caret as a transient
UTF-16 paragraph offset and evidence identity. After normal source verification,
inspection selects the existing counted span containing that point; it does not
run another detector or guess a quotation after reflow. Ellipsis and keyboard
actions without a literal pointer point keep the first-match entry. A transient
opening token cancels superseded requests across the reader's layout wait while
allowing its own position restoration; explicit pointer, wheel, scroll-key and
view/layer changes take precedence.

`manuscript_document.manuscript_blocks` supplies source-ordered semantic blocks
with absolute inclusive line spans, before PDF-specific title suppression and
endnote movement. Its existing `manuscript_sections` adapter retains the strict
PDF inline/TeX contract. `ui.manuscript_document.reader_blocks` joins source blocks
to existing `ParagraphProfile` owners by interval, preserving each original
`p-N`, exact text, hash and source span. One profile can cover several presentation
list items; that profile remains a single owner. Partial overlaps retain uncovered
source lines literally, while overlapping profile owners fail explicitly.

Source-holding API, CLI, native and retained-source render paths pass the optional
presentation to the same dashboard renderer. Profile-only callers retain their
existing fallback. Preface, empty chapters, supported headings/quotes/code/dividers/
notes and the analysis-excluded appendix remain readable without acquiring
statistical coverage. Unprofiled blocks have no invented values or claim-writing
actions. Pipe tables and unsupported inline syntax stay literal; HTML/TeX-looking
text is escaped, and manuscript images are not fetched automatically. In
particular, rich link/footnote normalization cannot change the existing exact
paragraph-text quotation contract. This is a bounded source presentation, not
a new editor, general Markdown engine or analysis JSON schema.

The reader uses native buttons, selects and disclosures with shared `ctl` styles
and the seven-language label pack. Size, width, spacing and split preferences live
in browser storage; denied or malformed storage falls back to usable defaults.
Focus mode is reversible and temporary. Layout changes capture the first visible
source block and restore its viewport position after reflow where possible, rather
than persisting a second text offset or editing manuscript content.

Paragraph ellipsis, pointer context menus and keyboard context-menu shortcuts
share one action builder; valid single-paragraph selection adds a small toolbar.
Marker and claim actions retain existing save, capability and retention guards.
**Paragraph details** reuses the paragraph's measured markup in the closable
context inspector without changing global Analysis. **Explain measurement**
delegates to the evidence owner and can enable Analysis; a saved-research route
uses existing association reads. Tool changes retain each selection, and closing
the dock does not hide manuscript marks. Analysis Off preserves an explicitly
open inspector or dossier. Overview return restores prior visibility and context.
On narrow screens, an explicit tool request stores its own origin and reveals
the stacked dock; close/Escape restores that passage and focus instead of an
unrelated reading anchor. Desktop tools remain adjacent. Menus retain
arrow/Home/End navigation and Escape focus return.
Association refreshes skip unchanged annotation DOM and preserve native selection
endpoints when marks change. Automatic review uses the existing research-status
read before requesting archive records; context-bound pending reads are coalesced
and invalidated on project changes.

**Since v0.7.3:** the existing reading thread owns one nearest
dossier departure above an optional manuscript origin. An accepted dossier render
provides its project/research context, saved revision and a current-render guard;
departure captures the requesting control, tab and scroll ancestors. Return
restores that existing DOM and exact offsets after display work settles. It does
not repin records or reload a dossier. Replaced roots and changed contexts
invalidate the return. The same control moves from the desktop sidebar into the
mobile page flow; its observed height offsets other sticky controls.

Reader layout restoration has one revision-guarded owner for tool changes. Until
the opening frame commits, later arrangements reuse the stable reading anchor;
once it commits, deliberate scrolling becomes the next origin. Reading settings
observe their native disclosure state before rendering so initial placement does
not depend on the later native `toggle` event.

**Since v0.7.3:** the existing dock measures its available
desktop scrollport against the viewport, sticky return thread and containing
grid's lower boundary. Dossier return settles this geometry at the restored
document position before restoring inner scroll offsets, avoiding premature
clamping. Temporary overview/focus suspension preserves accepted or stale/retry
presentation; expired asynchronous reads cannot revive it.

Reading feedback does not own layout or navigation. Persistent Analysis/local
Values gutters use separate paint from the temporary arrival cue; its expiry
does not reset the persistent marker's opacity. Prose avoids a second arrival
outline. Interrupted context reveals continue from rendered opacity. The Analysis
toggle's local selected-state recipe preserves text contrast during transitions;
reduced motion retains static state and cancels active reveals.

The shared jump helper reveals a real destination, accounts for sticky controls
in its own scroll area and accepts start, center or nearest alignment. Arrival
feedback observes the destination and its scrolling ancestors until stable;
new jumps cancel pending and visible obsolete cues. Exact context restoration
uses the observer without realigning the restored position. Reduced motion is
read at navigation time. [W3C C43](https://www.w3.org/WAI/WCAG22/Techniques/css/C43)
and [focus-obscuration guidance](https://www.w3.org/WAI/WCAG22/Techniques/failures/F110.html)
inform clearance checks, including short viewports and wrapped controls.

Workspace changes remember their existing `#view-…` fragment through
`replaceState`, without adding history entries. Fragment-driven navigation keeps
its more precise destination. The hash handler ignores events
whose destination no longer matches the current URL, so an older queued passage
jump cannot reverse a newer view choice. A later genuine fragment still navigates.

Action explanations reuse `tooltips.js`, localized label packs and native
controls. `LixityComponents.setControlLabel` keeps the accessible name and
`data-help` synchronized on icon controls, including changing playback states.
It clears the native `title` so one control has one tooltip. Use visible field
help for prerequisites, capability limits and blocked actions. The tooltip
suppresses help that repeats a visible action label or an equivalent visible
note linked through `aria-describedby`, while retaining distinct explanations
and shortcuts. Its accessible description preserves existing description links
and adds only new copy. Detailed methods belong in disclosures and the existing
command reference. German help avoids direct address. All seven locales retain
the same meaning and placeholders.
CLI help leads with purpose, default read/preview behavior and write flags, then
one example. It must state partial-success boundaries for multi-link acceptance.
Storage help describes retained data, not an unconditional historical format
upgrade. Future capabilities remain explicitly labelled as unimplemented in
architecture documentation, not offered as available actions.

**Since v0.7.6:** mouse hints use a 600 ms first dwell, an 80 ms
neighbor transition and a 1,000 ms warm window. These are interaction choices,
not research-derived thresholds. One pending owner cancels on departure, scroll,
activation, Escape, view changes or window blur; hovering the visible hint keeps
it readable. Keyboard focus and explicit touch help remain immediate. A hint
groups the existing control name, explanation and declared `aria-keyshortcuts`;
the visual heading is excluded from its accessible description to avoid repeating
the control name. No new copy registry or tooltip dependency is introduced.
The tooltip does not contain actions or take focus. Actual shortcut bindings also have a visible
reference under Reading settings. Important workflow information stays in labels,
state and empty-state actions. Pointer-triggered hints use the dwell point with
a 12 px cursor offset on both axes, clamped to
the viewport and scrollport. Their initial pointer offset stays stable while
reading. Focus/touch hints clear the complete owning toolbar, including wrapped
adjacent controls; a mouse handoff reanchors an already visible focus hint.
Action activation dismisses help until fresh
pointer/focus intent; vendor-owned PhotoSwipe controls retain their own titles
and keyboard behavior. The [WAI-ARIA tooltip pattern](https://www.w3.org/WAI/ARIA/apg/patterns/tooltip/)
and [WCAG hover/focus guidance](https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus)
inform dismissibility, hover persistence and accessible descriptions. These are
targeted checks, not a claim of application-wide accessibility conformance.

[Adobe Spectrum's tooltip guidance](https://spectrum.adobe.com/web/swc/components/tooltip)
informs dwell, warmup/cooldown and concise non-interactive hints.
[Photoshop's tooltip documentation](https://helpx.adobe.com/photoshop/desktop/get-started/set-up-toolbars-panels/show-or-hide-tool-tips.html)
distinguishes tool identification from richer demonstrations. Longer task help
remains in explicit reader guidance and measurement inspection, rather than an
interactive tooltip. Grossman and Fitzmaurice's
[ToolClips study (CHI 2010)](https://www.research.autodesk.com/app/uploads/2023/03/toolclips-an-investigation-of.pdf_recbnW20cbxDanglq.pdf)
supports investigating contextual, segmented learning assistance; its tested
video tasks do not establish a benefit for Lixity, justify automatic video or
replace a comprehension study. Adobe's guidance is a design reference, not
independent experimental validation of this implementation.

Nielsen Norman Group's [tooltip guidelines](https://www.nngroup.com/articles/tooltip-guidelines/)
and [contextual onboarding guidance](https://www.nngroup.com/articles/onboarding-tutorials/)
inform the content boundary: short supplemental hints at the control, task
guidance at the relevant step, and required information visible without help.
Clear labels and visible state remain the first remedy for confusing controls.

The companion's desktop `separator` supports pointer dragging and keyboard
adjustment over a bounded manuscript-width share. The split is a local display
preference, hidden when readers stack on narrow screens. Images, geographic maps
and style-space retain their existing PhotoSwipe, Leaflet and canvas interactions;
manuscript dragging continues to select text. The reader does not create a
free-panning manuscript canvas or a manuscript editor.

The interface follows a reading-first hierarchy: a passage or visual comes
before its detailed measurements; advanced explanations stay near the control
that needs them. Shared design tokens own the paper-toned light surfaces, ink,
muted text, dividers and action accent across the native UI and Pages; the site
does not introduce a separate palette. Existing serif manuscript/chapter type
and system interface type distinguish prose from controls. The shared separator inset follows the spacing scale in native dialogs,
comparison frames and reader/research panels. Spacing and selective dividers
separate supporting content; warnings, editable fields, selection and
dialog boundaries retain their distinct roles. Reader composition and companion
spacing remain in their existing stylesheet owners, without a second display
state or altered reading preferences.

The interactive analysis overview opens on `analysis-measurements`. Its four
choices show one active report with a matching pressed state. The suggested
passage belongs to the measurements view, where method help, readability,
vocabulary and style details use native disclosures. Standalone reports start
with visible measurements and registry-backed section links. Disclosures retain
their state while a report stays mounted. The shared `scrollAndFlash` helper
reveals ancestors before measuring the target. The overview header uses the
reader's sticky clearance and returns to normal flow at short viewport heights.
Bounded tables support keyboard scrolling. Wide comparisons keep the chapter,
character or scene label visible during horizontal scrolling.

These presentation changes keep quotation measurements in manuscript order,
including measured zeros, and label pacing ASL units, bar scaling and the existing
ending-cue heuristic. The chapter matrix renders `0` for an available comparison with
no cutoff crossings and `–` for unavailable comparisons. Its `ChapterProfile`
values still cover profiled body paragraphs/lists; fingerprint measurements use
`CorpusMetrics`, which also includes blockquotes. The new coverage note explains
that existing difference without changing analysis coverage, scores or public JSON contracts.
Section tracking ignores hidden targets and handles the final section at the
page boundary. A scene-table drill focuses its revealed measurement region.
Overview-to-manuscript drills transfer focus when their overview source becomes
hidden; preserved passage/context returns retain their established owner.

Diagram frames follow content width within the reader, and
wide diagrams retain their label scale in a scrollable viewport. Style-space
navigation groups paired actions at responsive widths. Pages uses the shared
tokens and stylesheet, with direct demo and installation entry points and
screenshots of the same native components rather than a parallel product UI.

The public landing page demonstrates the product and routes to the demo or
installation. README owns purpose, first commands and the documentation/repository
map. The [workspace](WORKSPACE.md), [CLI](USAGE.md), [audio](AUDIO.md) and
[research](research/USAGE.md) manuals own operating instructions; illustrated
guides introduce tasks and references own detailed contracts. The
demo retains the native workspace with a compact return link, rather than a
second site navigation inside the application. Screenshot framing follows real
viewports or complete task boundaries; camera helpers do not override native
dialog scrolling or hide content to make an image fit.

The shell groups New/Open, guidance and PDF export in one native **Project
actions** disclosure. It starts closed with a loaded manuscript and open in an
empty workspace, while the three destinations remain directly available.
Disclosure visibility stays in the DOM; backend project state and capabilities
remain separate. Modal openers stay visible behind their dialog for focus return.

Native `details` elements own research composer visibility. Their field DOM stays
mounted across collapse and tab switches, preserving in-memory drafts without
introducing another state store. Shared disclosure helpers reveal ancestors for
contextual navigation and collapse the innermost level with focus restoration.
The companion delegates nested disclosure Escape handling before closing itself.
The shared component stylesheet also supplies disclosure affordances to Pages;
reduced-motion preferences disable arrow transitions. Catalogue previews derive
plain text using the existing safe renderer, without changing API contracts.

Publication and execution are separate boundaries. The Pages demo follows the
reviewed source checkout; the release badge names the published package. A local
installation replaces package files, while the managed service must restart to
load them. Unreleased builds can have the same product version, so parity checks
compare relevant asset bytes rather than relying on a version string alone.

Desktop/mobile rendering, keyboard focus, text-spacing overrides, reduced motion
and both themes are checked with synthetic content. Automated checks and the
selected contrast audits do not constitute a complete accessibility certification
or replace testing with readers and assistive technologies.

### Interaction ownership and evidence

`workspace-state.js` owns the small display transition state exposed internally
as `LixityWorkbench`: workspace, document/overview, analysis visibility, active
context tool, focus arrangement and transient ownership. `project-ui.js`,
`manuscript-reader.js` and `workspace-reader.js` adapt those transitions to existing
DOM and navigation hooks. Domain records, pending saves, revision guards and
native disclosure fields keep their established owners. Preact mounts research
subtrees; it does not remount the manuscript or all form drafts.

Analysis visibility is independent of a selected dossier and never implicitly
selects an analysis dock. Overview entry suspends the dock and retains document
context and the prior analysis visibility; returning restores that choice, the
eligible tool and passage. Focus temporarily suppresses surrounding chrome; requesting another tool
restores that arrangement before applying the new intent. Workspace changes
close temporary menus/settings and suspend manuscript tools, so dormant views do
not consume the active workspace's keys or restore focus. Browser appearance
preferences are separate from ephemeral, project-bound passage/relation context.

**Since v0.7.6:** chapter and passage jumps retire the previous
passage context before aligning the new destination. Reading another paragraph,
or deliberately scrolling the manuscript beyond the inspected passage, closes
that context; scrolling within a dossier or inspector retains it. Tool switching
uses the last explicitly requested passage, including when the previous tool
cached another paragraph. Reading marks expose a labelled **Tense pattern · review**
action that opens its heuristic explanation independently of the measurement
layer. These signals invite contextual review; they do not diagnose an error.

The research backend projects the paragraph context from the same verified
snapshot as manuscript review. Native HTTP and the offline exporter share this
projection: current/pinned record summaries, exact quotation associations,
dossier groups and current dossier decisions. The browser validates the transport
against the displayed source and renders it; it does not fetch separate record
versions or reconstruct the dossier graph to populate this tool. Explicit record
viewers still load their own full records. Missing projections remain unavailable,
and sparse absence in a valid projection means no exact associations. Library
callers opt in with `include_context=True`; default review/CLI contracts stay
unchanged. No retained source, revision, pin or manuscript byte is rewritten.

`workspace-motion.js` consumes committed display state; it does not own visibility,
navigation, focus or data. Optional native opacity feedback covers at most eight
modestly sized visible elements, and a gutter marker identifies a passage return.
The reader is never cloned or snapshotted for a transition; neither prose/root
transforms nor grid/width animations are used. Semantic changes are immediate.
Feedback is enabled only without a reduced-motion preference; a live preference
change cancels running native effects and layer feedback while retaining the
static return marker. The preference handling is informed by W3C's
[Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html)
and [C39 reduced-motion technique](https://www.w3.org/WAI/WCAG22/Techniques/css/C39).

Research tab buttons and panels have explicit IDs, `aria-controls` and
`aria-labelledby`; the existing manual keyboard tab behavior remains shared.
Overflow controls reveal narrow-screen destinations without activating a view.
Research card overviews prioritize visual scannability: cards present a
bounded excerpt (two-line clamp) and limit initial dossier section links
(up to 4 items) with a collapsible disclosure (`+N more…` / `+N weitere…`)
for remaining sections, preventing unbounded vertical expansion on extensive
editorial dossiers while preserving direct deep-link navigation.
Mermaid retains its lazy visible-context renderer, with a visible localized
pending status as well as `aria-busy`; success/failure removes that pending state.

The following evidence informs interaction design; it does not establish an
optimal Lixity layout:

- [Sellen, Kurtenbach and Buxton (1992)](https://www.billbuxton.com/ModeErrorsHCI.pdf)
  studied mode feedback in restricted editor tasks. The transferable concern is
  visible state and predictable input, rather than a universal ban on modes.
- [McGrenere, Baecker and Booth (2002)](https://www.cs.ubc.ca/~joanna/papers/CHI2002_McGrenere.pdf)
  evaluated user-controlled simplification with 20 Word users. Simpler defaults
  need an accessible path to the full capability; customization has costs too.
- [Iqbal and Horvitz (2007)](https://www.erichorvitz.com/CHI_2007_Iqbal_Horvitz.pdf)
  observed task interruption and resumption. Preserving a passage, selection and
  return route is a design inference; their timings are not Lixity switching costs.
- [Heer and Robertson (2007)](https://idl.cs.washington.edu/files/2007-AnimatedTransitions-InfoVis.pdf)
  evaluated chart transitions, including unfavorable staging tradeoffs. Motion
  can explain continuity; it does not justify animating every panel or a fixed
  universal duration.
- [Apple's context-menu guidance](https://developer.apple.com/design/human-interface-guidelines/context-menus)
  treats contextual commands as additional access routes. Core operations need
  discoverable controls without relying on right-click or hover.
- [Scarr, Cockburn and Gutwin's spatial-memory review](https://hci.usask.ca/wp-content/cache/mendeley-file-cache/1723ad47-9012-384f-885d-e1c35c62d2ec.pdf)
  explains how stable control locations support learned retrieval. For Lixity,
  predictable navigation and return controls are a design inference; rearranging
  commands by recent use would need separate evidence.
- [GNOME's header-bar guidance](https://developer.gnome.org/hig/patterns/containers/header-bars.html)
  groups a few relevant commands through placement and spacing, while
  [Fluent's button guidance](https://fluent2.microsoft.design/components/web/react/core/button/usage)
  distinguishes primary from minor actions. These inform control hierarchy,
  rather than requiring a platform framework or an icon-only interface.
  [NN/G's signifier experiment](https://www.nngroup.com/articles/flat-ui-less-attention-cause-uncertainty/)
  found greater effort with weak clickability cues in targeted web-page tasks.
  Quiet styling must retain recognizable controls, labels and focus feedback;
  the study does not establish an optimal Lixity button style or performance gain.
- [Fluent's drawer guidance](https://fluent2.microsoft.design/components/web/react/core/drawer/usage)
  distinguishes adjacent context from intrusive overlays. Dense comparisons may
  need more space than a narrow inspector. [Carbon's color roles](https://www.carbondesignsystem.com/building-blocks/foundations/color/tokens)
  distinguish surfaces, selected states and semantic feedback; color must also
  have a [non-color cue](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html).

Display preferences belong to the browser, not an additional server session
store. Selected-context tokens bind source/root/configuration; they establish
neither freshness nor authentication. Source digests, archive snapshots and
reviewed revisions provide separate checks. An exposed tool cannot bypass those
checks, and closing a view does not undo an already committed domain operation.

The canonical paragraph text and Unicode offsets remain authoritative for saved
research anchors. The richer source presentation joins different PDF/analysis
block boundaries explicitly by source intervals, never by text equality or list
position. UI work alone does not authorize an anchor migration, a new analytical
scope, automatic retention, or manuscript edits. Designs and local audit evidence
under review remain outside maintained product documentation.

Pages publishes `sitemap.xml` containing the canonical landing page and HTML
guides. Submit its public URL in Google Search Console; a sitemap aids discovery
but does not guarantee indexing. The project-path `robots.txt` is a policy
template, not the effective host-root crawler policy. Keep sitemap entries in
step with the HTML publication boundary and use real modification dates.

Optional mutation controls need a separate project server. The engine alone
does not start an HTTP service or send documents.
Shared `BookLayoutConfig` geometry and `inline_markdown_to_html` fragments remain
available to existing book adapters; they do not publish a book. Project author
and contact fields are explicit, with no personal contact default. The fragment
helper escapes attribute values and accepts HTTP(S), mailto, relative and fragment
links; executable schemes stay inert.
Server adapters must validate origins, hosts, request sizes and payloads,
restrict file/action access, and handle their own session lifecycle.

Since 2.0.0, `nda.py` is a pure five-field document generator.
`nda_templates.py` contains friendly text models in seven languages. The server
resolves the project language or an explicit document override, substitutes
literal values in the model or a confined UTF-8 template, and returns PDF/text
bytes. The browser previews inert text and downloads a Blob. The generator
has no recipient registry and creates no server files. Reviewed/signed documents
remain under the user's own storage policy.

Browser debug selection uses an explicit saved `1`/`0` before
window/server defaults. The server's response mixin supplies the shared UTC
writer for controlled request routes and error status. This separates a browser's
diagnostic preference from the server process's logging setting.

Project and research interface labels use the same language-profile resources
as the analysis dashboard. Python escapes the localized label dictionary into
an HTML attribute; JavaScript renders records as escaped text and applies
locale labels without changing stored identifiers or numerical results.
Seven interface languages do not imply equal linguistic validation: English
and German currently have the deepest coverage. Shared statistical routines
operate on language-dependent heuristic inputs.

### Component vocabulary and markup rules

`ui.components` and `assets/components.css` own shared panels, controls, fields,
status messages, badges and layout primitives. Views reuse them and the stable
[data hooks](AGENTS.md#34-dashboard-interaction-contract-for-embedding-and-ui-automation).
Visible strings come from the seven-language packs; mathematical identifiers stay
language-neutral. Prefer native elements and one primary action per form.

Local view tabs (style views, research and dialogs) share one component recipe:
a selected underline and surface distinguish navigation from primary actions.
Each tablist has an accessible name; project-dialog tabs explicitly name their
panels. The shared keyboard controller keeps one tab stop, follows orientation
and uses manual activation for research views that fetch data. Dialog switching
is scoped to the containing dialog so it cannot reset another editor.

Shared controls retain their geometry across hover and pressed states. Color,
border, shadow and focus feedback identify the action without moving its hit
target underneath a stationary pointer, including after dialog error messages.

Native `<dialog>` supplies modality, Escape and focus restoration. The shared
dialog frame keeps the title and close action above a scrolling form, uses
dynamic viewport height, and allows footer actions to wrap. Tabbed forms scroll
in their pane; direct forms scroll in the body. Avoid introducing competing
scroll containers or a custom focus trap. The [WAI dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)
and [WCAG focus visibility](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum)
guide this behavior; targeted tests do not constitute a full accessibility audit.

Field groups, form rows, labels, disabled actions and feedback use the shared
component layer. Disabled buttons do not show enabled hover/pressed feedback.
Labels preserve localized casing. Research catalogues use separated rows within
their enclosing panel; nested evidence and detail surfaces retain their own
boundaries. Keep these view-specific layouts in `dashboard.css`.

Passage navigation shares one toolbar component and the reader's existing
scroll clearance. Updating the position and text preserves the focused
control. The analysis pipeline supplies counts and verified source positions.
The browser checks the rendered passage before highlighting it.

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
draft removals per manuscript. Readers can continue during measurement.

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

Inline styles are reserved for measured/dynamic values. Layout and responsive
stacking belong in shared CSS; `tests/test_inline_styles.py` checks forbidden
spacing/typography patterns. New panels must remain usable at 320 px.

### Design system: one scale, one control language

CSS bundles in token → component → view order. The shared token and component
owners above apply to Pages and the dashboard; browser checks sample token use,
focus, contrast and text spacing.

### Stateful panels: the component layer (vendored Preact + HTM)

The Python renderer feeds both the live workspace and standalone exports.
Stateful research lists use vendored Preact/HTM through `LixityComponents`;
`vendor/README.md` owns the update procedure. Components own only their mounted
subtree, receive plain data and use shared localization helpers. Unmount before
imperative writes to their hosts; async card content belongs in the list model.
Stable class/data hooks remain part of component output. Domain actions, context
guards and pagination stay in panel scripts. Record keys preserve current details
or invalidate stale card state according to each renderer's refresh contract. Other panels migrate only
when their state requires it; a new component is not a second business-rule layer.

Since v0.7.3, claim evidence models also bind to the accepted archive digest,
project and context token. An identical record key alone is insufficient: links
and source availability can change independently of the claim. Only unchanged
bindings retain a loaded or pending panel; changed or absent bindings invalidate
its owner and reject late reads. Startup obtains the existing versioned claim
catalogue before exposing evidence actions, since the overview omits its digest.
These bindings remain ephemeral presentation state without changing the archive
contract.

### GitHub Pages & Brand Asset Pipeline

Public documentation pages under `docs/` use a minimalist 5-file favicon and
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
| Hosted counter and local reader | GoatCounter receives the GIF request and processes it under its site settings. The local reader uses separate authenticated statistics endpoints and retains the reported aggregates. [Read procedure](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#public-website-measurement) |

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
| `sandbox-open` | Follow a link to the browser exercise |
| `social-clip-open`, `pdf-download` | Open a named social clip or activate one of the five prepared manuscript PDF links |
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
research. Standalone browser sessions keep recent projects in browser storage;
the desktop host uses its native Rust store and imports legacy browser entries
once. Standalone read-only reports expose no project actions or welcome journey.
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

## Verification

Python checks cover domain behavior, orchestration, language resources, transport
and versioned contracts. Optional browser suites inspect synthetic desktop/mobile
workflows. Release verification compares packaged modules, UI assets and typing
metadata against source bytes. Adapter tests belong with their project; no private
manuscript is required. See [contributor checks](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#development-setup).

<a id="external-research-libraries-since-v1190"></a>

## External research libraries

Zotero owns acquisition, bibliographic editing, ordinary reading and notes.
Lixity owns retained evidence, authored project records and manuscript associations.
The optional `research.zotero` adapter captures selected evidence through the
[local HTTP API](https://www.zotero.org/support/dev/web_api/v3/local_api); it never
reads or writes Zotero's database. Keep the attachment selector and source-return
actions small. The retained passage reader serves evidence selection and review.
Captures preserve the version used by a claim independently of Zotero; they are
not a live library mirror. UI consolidation preserves source IDs, historical
citations and storage contracts.

The adapter adds no runtime dependency and bundles no Zotero application code.
Its additive RIS export preserves sources/citations and delegates import to
Zotero's supported workflow. Stable external attachment identities distinguish
repeated captures from refreshes; migration tags plus original-byte checksums can
associate an existing evidence source. Titles never establish identity.

Source versions with `external_reference` use `research-local/3`; their snapshots
use `research-manifest-local/3`. Readers support prior v1/v2 records without
rewriting them. Older applications reject v3 instead of silently dropping the
external identity. Evidence captures and references remain in Lixity backups;
Zotero's library and unselected media require their own backup.

Zotero is optional for existing analysis and retained evidence. There is no
automatic background or cloud synchronization. Since v0.7.0 it also captures
PNG/JPEG through the shared image pipeline; visual sources have no text passages.
The Zotero adapter captures text, PDF and PNG/JPEG sources; it does not capture
audio or video. Lixity's separate research-media path supports retained-only PDF,
MP4 and WebM attachments.
See [research usage](research/USAGE.md#zotero-desktop-bridge-since-v1190)
for implemented behavior and portability limits.

Since v0.7.0, optional, bounded GeoJSON is stored within existing Dossier revisions
(record/manifest v8). The same revision, conflict, search and backup paths apply;
ordinary dossiers retain their older encoding until a geographic save. Older
readers cannot open v8 archives. A shared offline coordinate view
serves dossier, history and manuscript-companion readers. Images remain separate
versioned sources; neither their presence nor a route line establishes geographic
calibration, navigability or historical accuracy.

<a id="shared-document-orientation-and-metric-presentation-current-main"></a>

## Shared document orientation and metric presentation

**Since v0.7.6:** `research-content.js` owns one dossier reading
presentation. It renders `display_body` when supplied, otherwise the exact saved
`body`, in source order. The exact body remains available for editing and history;
`section_map` is a grouped lookup projection, never a reading source. Repeated headings and
their original levels remain in place. Exact unambiguous section-edit actions
are attached to their authored headings. Record inspection adapts its envelope
to the same reader, gating authoring by capability and keeping exact source
versions. The inspection context does not query current linked claims for an
older record. Prose uses the shared reading measure; maps, media and tables can
use the available document width. Supplemental dossier/global actions follow
the reading content. No project data conversion or compatibility UI is needed
for this presentation change.

The section-navigation helper added in v0.7.3 tracks existing semantic links in
analysis and accepted dossier renderings. One instance per connected host resolves
the actual scroll root, coalesces reads/paint by animation frame and disposes
observers when replaced. It delegates activation, disclosure reveal, sticky
clearance and arrival to the existing interaction owner. Dossier heading IDs
combine render-instance identity and local ordinals; they never replace domain
record IDs or revision pins. Wide dossier containers place the native heading
tree in a persistent right rail; narrow and companion containers keep a compact
disclosure and current-entry link. The tree bounds its own navigation scrolling
without replacing the document scroll owner, route or canonical data. Compact
companion/review folders disable inline-size containment: asynchronous dossier
growth must preserve browser scroll anchoring above the manuscript. The context
dock preserves an
already reached end when its measured available height changes, and preserves
other reading offsets.

Paragraph layers reuse `layer_stats` and the shared descriptive cutoff, with
chapter median/MAD and rounded two-decimal z. The browser adds separate
gutter/value markers, not a whole-prose wash, without rewriting prose nodes or
combining metric colours. Colour, marker
membership, source/value/unit explanation and the opt-in `paragraph-layer/1` CLI
projection use the same comparison. Missing comparison is not zero. Display-only
register/declared-POV controls change heatmap row visibility, preserving the
accepted full-book analysis and existing exemption policy.

**Since v0.7.6:** `ui.heatmap.render_metric_context` projects the
existing 16-feature `StyleFingerprint` into one native chapter measurement
dialog. Heatmap cells, style-reference cutoff-hit counts and all dimension
loadings use the existing activation dispatcher and `metric-context.js`.
Metric switches retain the selected chapter without changing paragraph marks;
only the explicit reading action delegates to `jumpToChapter`, choosing an
applicable paragraph layer or clearing it. Native modality owns Escape and
closing restores trigger focus, while a reading action transfers focus to the
manuscript through its existing navigation owner.

Definitions, units, reference medians, sample counts and z* come from existing
feature/help packs and fingerprint values, not browser recomputation. Dimension
loadings keep their axis/coefficient origin separate from chapter measurements;
switching to another metric removes that caption. Chapter z*, within-chapter
paragraph z and PCA coordinates/loadings are distinct, not interchangeable
scores. The same renderer and bundled controller serve local dashboards and
generated read-only examples, without another data model, endpoint or archive
schema. [Usage](WORKSPACE.md#style-area) owns the interaction and scope comparison.

Decision/dossier review composes exact existing record-version GETs inside the
existing review surface. It retains pending, retry, unavailable and stale states;
request, project/root token, snapshot and record identity prevent late reads from
creating controls for another context. An author acknowledgement remains the
existing explicit guarded mutation. No semantic diff, inferred affected passage,
new archive schema or database authority is introduced.

## Project audio direction, timeline export and external audio pipelines

Local voice recording, the Teleprompter and speech-plan export are stable local
workflows; TTS synthesis adapters (local workers and external OpenAI-compatible
providers) are optional and still evolving.

```mermaid
flowchart LR
    Manuscript[Manuscript structure and scenes] --> Planner[Speech plan compiler]
    Project[Profiles, pronunciations and direction] --> Planner
    Planner --> Export[Timeline JSON and SSML projection]
    Planner -->|CLI| Render[Shared PCM renderer]
    Planner -->|Native HTTP| Jobs[Server-owned SpeechJobs queue]
    Jobs --> Render
    References[Single reference or ordered reference set] --> Policy[Validate identity and engine policy]
    Policy --> Render
    Render -->|Chapter cache hit| Cache[Verified raw PCM segment cache]
    Render -->|Fresh or cache miss| Adapter[Selected native worker or explicit provider]
    Adapter --> PCM[Validated 24 kHz mono PCM segment]
    PCM -.->|Chapter cache enabled| Cache
    PCM --> Assembly[Tempo, level correction, fades and exact pauses]
    Cache --> Assembly
    Assembly --> Cancelled{Cancelled?}
    Cancelled -->|Yes| Stop[No output]
    Cancelled -->|No| Route{CLI or native?}
    Route -->|CLI| CLIGuard[Source, settings, direction and reference check]
    CLIGuard -->|Current| Output[Atomic WAV or MP3 output]
    CLIGuard -->|Stale| Preserve[Preserve prior output]
    Route -->|Native| Temp[Temporary job WAV]
    Temp --> Current{Context still current and not cancelled?}
    Current -->|No| Drop[Discard temporary result]
    Current -->|Yes| Ready[Ready job audio]
    Ready -->|Preview| Download[Job download only]
    Ready -->|Chapter| Artifact[Retain source-bound chapter WAV and pointer]
    Output -->|Chapter WAV| Artifact
    Audio[Imported audio and optional timed transcript] --> Audit[Local signal and plan comparison]
    Export --> Audit
```

`speech_profiles.py` validates root-local audio settings and resolves saved or
explicit draft profiles. `speech_controls.py` defines each adapter's control
semantics and bounds. `AudioProfile.control_support` resolves the effective
capability for a specific profile, including the OpenAI-compatible provider's
explicit instruction declaration. The API reports the same capability
vocabulary. In the browser, `speech.js` exposes the selected profile's support
to settings, Studio and `speech-direction.js`. The server validates the actual
plan before a job can start.

`speech_direction.py` projects manuscript structure into spoken text, applies
saved profiles and exact passage ranges, and compiles one shared speech plan
used by both the CLI and browser (`build_speech_plan`). A structural pause is a
Lixity control; an instruction to a model is an adapter capability whose effect
needs listening review. Preview planning selects the target anchored passage
(up to 6,000 characters) before validating only the directions overlapping it,
and rejects any draft direction whose anchor does not match that passage or
whose manuscript digest (`source_sha256`) is stale. Passage lookup uses an O(1)
anchor-digest index (`_passage_texts`) for range validation and direction
updates. `speech_export.py` exchanges the compiled intent as timeline JSON or
SSML with explicit warnings, retaining original text, substitution provenance
and unsupported controls without reading voice-reference bytes, credentials or
probing any provider. Planned silence is known; speech duration and timing
remain unknown until measured. Plans and timelines retain `/1` where applicable,
use `/2` for extended phonetic/Toucan prosody controls and `/3` for passage spans
or official hidden steering. Pause spans compile to silence-only segments before
transport splitting; supported emphasis becomes a separate controlled subrange;
breath has no renderer and fails explicitly
([automation contract](AGENTS.md#external-audio-exchange-and-inspection)).

The local author-voice synthesis path uses a saved project reference with
ZONOS3; optional IMS-Toucan supports German and English reference voices with
IPA and structured prosody; an explicitly configured OpenAI-compatible provider
offers text delivery instructions when its profile declares support. These
paths have distinct controls and readiness checks. See the
[audio workflow](AUDIO.md) and
[native engine registry](#native-engine-registry-and-phonetic-author-voices).

`speech_providers.py` owns the explicit provider binding and the fixed local
ZONOS3 adapter. The generic binding accepts HTTPS or explicitly configured
local/private-IP HTTP, rejecting credentials in URLs, queries, fragments and
redirects. Rendering alone sends text, reads any configured credential and
validates the bounded WAV response; provider status stays unknown before
rendering. The fixed ZONOS3 adapter validates the saved reference identity,
materializes the selected single reference or ordered set as temporary WAV input
for the isolated MLX-Audio runtime and applies speed as a model condition. Its
status check and launcher share the same runtime and worker paths, and status
inspects the model cache without loading weights.
ZONOS3 enforces separate worker startup (120 s) and per-segment response
(300 s) deadlines via `SpeechBackendTimeout`, distinguishing both phases in
diagnostics. Only the fixed local binding accepts a project reference; the MLX
HTTP service remains the explicit Parakeet STT transport.

`speech_zonos3_official.py` is a separate capability-gated (`advanced`) v2 client. It verifies the
live checkpoint, decoder, speaker mode, language and steering bundle; resolves
default or ephemeral uploaded speakers; and sends bounded `/v2/generate` requests.
It permits only hidden-space controls, rejects raw identity controls and reference
sets, pins CFG/decoder/seed policy and never falls back between reference and
embedding conditioning. Official status distinguishes service readiness from raw
reference, pause-token, reading-follow and CFG availability.

`audio_pcm.py` owns the single integer-PCM WAV reader (`read_pcm_wav`) and
target format (`SPEECH_PCM_FORMAT`, 24 kHz mono 16-bit PCM) enforced uniformly
at worker, provider, cache and assembly boundaries, including rejecting partial
trailing frames. `speech.py` owns adapter dispatch, bounded PCM assembly and
atomic WAV/MP3 publication. When needed, FFmpeg normalizes provider audio to
that format and applies per-segment `atempo` into a fresh output file so an
earlier conversion can never replace a missing segment (ZONOS3 uses its model
rate alone). Independently synthesized segments can vary in level;
`speech_leveling.py` applies
[bounded active-window RMS gain](AUDIO.md#cache-tempo-and-saved-settings) with
a −2 dBFS sample-peak ceiling after tempo and before 5 ms edge fades, preserving
frame counts and exact pauses. Conversion failures, `SpeechBackendTimeout`
deadlines, cancellation and stale context preserve any existing output. The
direct-child FFmpeg deadline does not interrupt an in-process model call.

`speech_cache.py` reuses verified raw PCM (before tempo, leveling, fades and
pauses) in a private project-keyed cache outside the source folder, including
for read-only projects. CLI and Studio chapter renders share it; previews are
always fresh. Cache identity covers effective text, synthesis controls,
model/profile reference identity when applicable, ordered reference-set and
aggregation/fallback policy, and external binding identity.
Reads use bounded regular-file I/O and verify schema version, `request_sha256`,
`byte_length`, `audio_sha256` and PCM format before reuse. Preflight checks
shared native worker endpoints without holding cached audio in memory, and a
cache miss during rendering re-checks that endpoint so mid-render eviction
cannot mix incompatible models. Replays can succeed without a running worker,
but cached segments do not fingerprint local checkpoint bytes or devices; clear
the cache or request fresh audio when underlying assets change.

Native `SpeechJobs` own temporary copies of source text, the compiled plan,
selected reference objects and WAV outputs, one active render plus at most three
FIFO waiters per app, and bounded completion-based retention. Validity callbacks
recheck current source, settings, direction, reference and workspace identities;
every result read checks project settings and the source digest. A monotonic
workspace generation prevents a return to an earlier selection from reviving an
old job. The scheduler performs validity callbacks
outside its lock. An in-flight model call can finish after cancellation, but
an invalid job cannot publish. The browser sends source and profile choices
and displays server progress without assembling its own synthesis plan.

`audio_audit.py` computes local level, clipping, DC offset and heuristic
silence observations. Alignment comparison additionally requires an explicitly
supplied timed transcript. `audio-import-transcript` bridges external recognizer
output to `lixity-audio-transcript/1`, bound to the exact original audio's
SHA-256 hash. Missing alignment evidence stays unknown. The separate
`speech_reference_quality.py` API inspects bounded reference recordings.
Neither path edits audio or manuscripts.

Native workspace routing uses one bounded `WorkspaceRegistry` per
HTTP server. A project view owns independent handler state, cached HTML and an
RLock. The startup view is built once with its final route prefix. A published
dashboard encodes markup in pieces and retains UTF-8 bytes with offsets for
response-specific markup. The request sends unchanged slices alongside its CSP nonce, source-freshness
notice or editor identity. Native dashboard builds share a two-slot process
limit and read at most 16 MiB of manuscript data per source. Marker and editor
routes acquire the workspace lock before the document lock. Marker writes
release the document lock before rebuilding the view.
The request adapter reuses the parsed HTTP transport and existing route
mixins; it opens no extra listener and does not swap process-global selection.
Project changes prepare a candidate view before publishing its URL. All scoped
API, artifact and native dossier-image links retain the prefix. The shared
`SpeechJobs` scheduler belongs to the HTTP server, not any selected view.
Job ownership includes the view API prefix, so two views of the same project
cannot read, cancel or download one another's jobs.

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

<a id="native-engine-registry-and-phonetic-author-voices-unreleased"></a>

### Native engine registry and phonetic author voices

`speech_engines.py` owns native model identities, fixed endpoints and reference
requirements. `speech_worker.py` owns the bounded loopback HTTP protocol, exact
model and voice checks, serialized inference and sanitized diagnostics. Qwen,
Coqui and Toucan use this transport. Retained F5 profiles remain readable for
export and cached audio while the bundled inference runtime is unavailable.
`speech_toucan.py` loads a pinned acoustic model, vocoder and local ECAPA speaker
encoder in a separate environment. Its German and English eSpeak frontends
reject unsupported phonemes. No speech adapter adds core dependencies or
downloads models during synthesis.

Legacy `pronunciations` are literal spelling substitutions. Profile `phonemes`
are whole-word IPA overrides on effective spoken text. The project
`pronunciation_lexicon` is an optional table in settings schema `/5` that can
pair both forms for one term. The same pronunciation editor offers project
and profile scopes. The planner matches the project rule against original
spoken text, gives it precedence over overlapping spelling substitutions and
chooses IPA when the profile supports it. For a profile without IPA, an
authored respelling supplies the spoken form. An IPA-only match blocks
synthesis and survives export with a warning. Conflicts and direction ranges
that split a pronunciation term fail with a readable error. Transport
segmentation preserves supported phoneme matches. Projects on older schemas
require a reviewed upgrade before adopting the optional table.

Sparse profile and passage `prosody` values scale predicted duration,
intonation and energy variation, and internal pauses. Explicit passage values
override profile defaults. The controls describe model parameters and preserve
authored text and silence separately. See the
[automation contract](AGENTS.md#native-speech) for fields and ranges.

<a id="native-model-residency-unreleased"></a>

### Native model residency

`speech_lifecycle` owns the common native worker policy, spawned inference child,
completion-based idle deadline and shutdown/retry cleanup. Qwen, Coqui/OpenVoice
and Toucan entrypoints validate lightweight local assets and pass picklable
loaders into that shared serving path. Their explicit library loaders and the
shared `speech_worker` transport remain the existing adapter boundaries. Health
separates service readiness from model residency and never creates or refreshes
a model. Child exit releases allocator and device ownership. Browser clients
and generic HTTP provider profiles do not own native model processes.

The fixed ZONOS3 binding instead reuses a separate isolated MLX worker for the
life of the Lixity process or until five idle minutes elapse. A single reference
reuses one speaker embedding keyed by the reference WAV's SHA-256. An ordered set
uses ordered audio hashes plus the aggregation contract/version: ZONOS3 and
IMS-Toucan normalize each part embedding, average in order and renormalize the
result. Qwen Base selects the declared fallback part; Coqui/OpenVoice, retained
F5 and official ZONOS3 reject sets. Embeddings live only in worker memory and
disappear with the worker. Reference WAVs, transcripts and set records remain
private project data. The renderer checks the saved identity before synthesis
and the job checks reference validity before readiness or chapter retention.

### Authored passage direction

`speech_direction.py` owns the versioned project-local ledger and pure speech
plan compiler; `speech_direction_cli.py` is its explicit-project CLI adapter.
The existing renderer consumes resolved `SpeechSegment` values and remains the
single WAV/MP3/cancellation/cache path. Native jobs snapshot the plan and keep
source/settings/ledger validity checks; a completed result cannot survive an
observed ledger change. Each validity check reads only the bounded ledger digest,
not a new linguistic analysis. `speech-direction.js` owns the shared passage
editor. `speech.js` hosts it beside the reader or directly after the active
paragraph at narrow widths. The manuscript stays interactive. Start and end
lines and the paragraph hash identify the exact sibling prose; selections
inside the spoken-text field retain the server's projected character offsets.
The editor sends only direction and context to the API. Static exports omit it.

Direction fields use SSML-like separation of voice, substitution and silence.
The same-narrator check compares compatible saved bindings, including the
reference identity for ZONOS3. Toucan and other native reference adapters that
permit a different delivery recording leave speaker identity to the author's
review. Natural-language instructions are model-interpreted on adapters that
declare support. Toucan accepts IPA and structured prosody. Lixity produces
exact authored silences. Exports preserve unavailable delivery intent, and
rendering rejects unsupported controls instead of silently dropping them.

Design sources checked 2026-10-28: [W3C SSML 1.1](https://www.w3.org/TR/speech-synthesis11/),
[Qwen CustomVoice](https://github.com/QwenLM/Qwen3-TTS#custom-voice-generate),
[ElevenLabs turn-level voice and direction](https://elevenlabs.io/docs/overview/capabilities/text-to-dialogue),
[Gemini structured speech metadata](https://ai.google.dev/gemini-api/docs/speech-generation),
and [QVox segment instruction compilation](https://github.com/tecnomanu/qwen3-tts-api/blob/main/skills/qvox-tts/references/emotion-tags.md).
Their semantics informed the separation of concerns; their model-specific tag
sets, vendor benchmark claims and unknown-tag fallbacks are not adopted.

### Synchronized Teleprompter and Reading Runway

The manuscript teleprompter (`teleprompter.js`, `teleprompter.css`) provides a
focused, distraction-free reading runway embedded directly in the manuscript reader view.
Its architecture coordinates these components:
1. **Dynamic Runway and Auto-Scroll Engine:** Uses `requestAnimationFrame` for
   smooth pixel scrolling with an approximate words-per-minute setting (60–240, default 130).
   This heuristic does not measure narration timing or follow live speech.
   A fixed horizontal eye-level ribbon (~30% viewport height) establishes the focal plane
   for studio narration, with typography size scaling (`A−`/`A+`, 20–56px) and full keyboard navigation.
2. **Canonical Speech Plan:** Requests a manuscript-scope `/api/speech-plan` for the
   selected saved profile, without synthesis. Paragraph identities bind returned segments
   to the displayed source. All current range cues, effective structured prosody and
   pauses come from this plan; failed or stale requests clear previous cues.
3. **Shared Safe Presentation:** `speech-presentation.js` renders spoken text, IPA ruby
   and control summaries for both the prompter and Studio export preview using DOM text
   nodes. Unicode codepoint offsets preserve annotations without interpreting manuscript
   markup. Spelling substitutions and explicit IPA remain separate planner operations.
4. **Research Context:** The dossier drawer consumes the canonical manuscript-review
   passage projection, matching paragraph digest and line range before resolving exact
   dossier revision pins. Retained images use the shared renderer and source-version
   URLs; withdrawn versions remain explicit. A bounded 32-entry per-open detail cache
   and source/project/session guards prevent stale responses replacing the current
   context. With no exact context row, at most two title/tag candidates can appear as
   labelled suggestions. Loading and failure remain visible; no chapter fallback is
   invented. The persistent recording card is separate from this changing projection.
5. **Shared PCM Take Exchange:** `audio-take.js` owns WAV encoding, strict PCM inspection,
   SHA-256 verification and `lixity-audio-take/1` metadata for Studio and prompter captures.
   WAV/JSON downloads are explicit and playback never starts automatically. Missing, draft
   and confirmed transcripts remain distinct. Reference eligibility is narrower than
   portable-take validity; longer or incompatible takes are not silently trimmed or converted.
   Studio handoff carries captured project/source tokens, validates before replacing a draft,
   and requires explicit review before the existing reference-save endpoint is called.
   An operator-configured local SoundCraft CLI can process an explicit sample-range
   edit in a temporary directory. The server validates the returned PCM against
   the requested source slice. The UI keeps the original in the review dialog
   and starts the excerpt with a missing transcript.
6. **Manuscript audio workbench:** The reader pins direction editing to the exact
   line range and paragraph digest. The same modeless workbench offers chapter
   generation, import and transcript comparison under Chapter audio. Project
   settings own persisted profile defaults. The browser submits their saved ID
   alongside temporary run options. Playback shows elapsed time and preserves the
   selected passage. Text-length weighting is unsuitable as a timing source.

### Microphone hardware calibration and voice reference acquisition

`speech_record.py` owns optional local hardware capture through `arecord`,
`pw-record` or FFmpeg and ALSA mixer access through `amixer`. This is separate from
browser `getUserMedia` permission and capture. Device/control availability is
platform-dependent; the analysis engine has no required audio runtime dependency.

`run_calibration` applies an explicitly supplied gain once, then records one test
window. `analyze_signal` computes PCM peak level, clipping samples and half-second
RMS windows. Its reported noise floor is the quietest such window, and its `snr_db`
field is peak level minus that estimate. These are heuristic signal checks, not a
calibrated acoustic noise measurement or a validated speech-quality score.
The −13 to −7 dBFS peak band controls the displayed verdict and suggested mixer
setting; the suggestion is not automatically applied in a tuning loop.
An explicit ALSA input stays bound to that input through capture and mixer checks.
Stable card IDs identify mixers where one physical input can be attributed. An
ambiguous or unreadable mixer leaves hardware gain unavailable for editing.
The native Rust capture path has a separate calibration implementation. Both
implementations map digital silence to a −120 dBFS display floor.
Consolidate peak, clipping, RMS and verdict in one PCM analyzer while keeping
device capture and mixer access at their respective boundaries. Verify identical
PCM fixtures at the verdict and clipping thresholds, with silence and with
partial windows through both entry points before removing a path.

Browser Studio and Teleprompter captures use the shared `audio-take.js` PCM encoder
and validator. They show permission, recording and failure states, resume their
AudioContext, release streams on cancellation and retain source/project binding
through asynchronous work. An imported take replaces the current draft only after
metadata and SHA-256 verification. Editing its transcript removes confirmation;
invalid text blocks metadata export and Studio handoff while the WAV remains
available. These portable takes do not imply an immutable saved reference until
an explicit reference-save action succeeds.

`speech_recording_settings.py` owns the project-only recording preference and
the reference duration range shared by the backend and CLI. The browser reads
the resolved preference through the speech endpoint. The desktop bridge passes
that duration at capture start. Rust enforces it with both an elapsed-time and
a sample budget under the host's 60-second safety limit. The recording
preference lives in its own project table, independent of saved voice profiles
and reference validation.
