# Research and publication architecture

Archive validation, manuscript anchors, external captures and static publication boundaries.

[Architecture overview](ARCHITECTURE.md)

## Research CLI boundary

`research._cli_parser` owns command grammar, help and discovery. Ordinary CLI
invocations build options for the selected command or alias. Root help and shell
completion use the command registry. Full discovery derives output metadata from
the configured grammar. `research.cli` routes requests to the research API, with
authored revision commands in `_cli_revisions` and bounded local input handling
in `_cli_input`. Archive validation and writes remain in the research domain.

## Archive storage and verification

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
archive snapshot and existing pipeline paragraphs. The saved position refers to
the original text representation. The current checkout derives current lines
from the unchanged displayed paragraph, verifying the stored quote and offsets.
If identical candidates remain, the original source digest and lines can
disambiguate the original version. A line shift alone leaves a uniquely
resolved link and its claim pin intact. Ambiguous or edited passages require
review. Missing and unreadable sources receive distinct states.
[W3C Web Annotation selectors](https://www.w3.org/TR/annotation-model/#selectors)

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

The passage tool uses the [shared verified snapshot projection](WORKSPACE_ARCHITECTURE.md#interaction-ownership-and-evidence).
It checks the same lines, paragraph hash, codepoint span and quotation used for
inline marks. It shows up to five associations and five decisions per dossier
with explicit totals. Current dossier context and historical pins have distinct
roles. Root, project, source and review generation guard the view. Unlinked text,
an uninitialized archive, unavailable data and failed or stale reads have distinct
states. The public demo uses the same static read-only projection as project copies.

### Static reading websites

`site_export.prepare_site` reads an explicit project and assembles a bounded
`SiteBundle`. Review mode uses the shared pipeline and `render_analysis`, with
the native UI's read-only capabilities. Its research data is a separate opt-in
projection of one verified snapshot; original source files and full extraction
text require another opt-in. Snapshot-scoped native response helpers avoid
repeatedly loading the archive. No global cross-request archive cache or relaxed
corruption check is involved.

[Preparation and publication flow](research/DATA_MODEL.md#reading-website-projection)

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
prepared reads. Validated token variants reference their exact prepared response.
Within a route, distinct queries can share the first response when the serialized
public payloads match byte for byte and the reference is smaller. Each allowed
URL still counts toward the request limit. References always point directly to
a stored response. The first-loaded static transport returns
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
