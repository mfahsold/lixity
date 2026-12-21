# Local research data model and storage contracts

[Research usage](USAGE.md) owns workflows; [research and publication architecture](../RESEARCH_ARCHITECTURE.md)
owns component boundaries. This document describes the implemented local model,
not the broader interchange proposal. Inspect installed entity definitions with
`lixity research schema` and supported contracts with `lixity about --json`.
Product, entity, manifest and response versions are separate.

## Display vocabulary and state boundaries

The [central vocabulary](../LOCALIZATION.md#product-vocabulary-and-ownership)
distinguishes source copies, excerpts, claims, evidence links, dossiers and
authored decisions. Retention and byte integrity do not verify a source's content.
The source-content badge describes that system boundary, not an unfinished
human-review task or a claim about whether the author has read the source.

A passage action fills an existing draft; only explicit submission creates a
saved relation or dossier revision. Research comparison prompts follow recorded
associations, dates, versions and author acknowledgements. A pending comparison
does not establish a semantic contradiction or require a new source pin.
Existing accepted references remain pinned until an explicit guarded update.
These names and explanations change no stored enum or record identity.

## Reading website projection

`lixity.site_export` produces a static publication projection of
one selected project. It does not add a reader role to an archive entity or
change a stored permission: the recipient receives a copy of the included
content. The source archive's entity and manifest contracts are unchanged.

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

`lixity-read-only-site/1` is the default website manifest, `/2` adds selected
reader analysis and `/3` adds reader audio (with or without selected analysis).
`lixity-read-only-site-data/1` remains the embedded prepared-response envelope.
These are export contracts, not new research record versions. The manuscript
SHA-256 is always recorded. Review exports with research inclusion also record the
accepted research snapshot; curated reader/companion exports record publication
identity, source hash and resolved selected revisions. File hashes detect changed
bytes; they do not authenticate the sender.

The default review copy contains manuscript analysis and no research. Explicit
research inclusion adds authored records and their history, exact pinned
associations and cited excerpts. Source files and full extraction text require
a separate opt-in. Current entry navigation and linked historical revisions
retain their distinct meaning. Missing or withdrawn evidence remains an
availability state, never replacement evidence or an automatically updated pin.
This export is not a restorable archive and does not reconstruct the entire
project directory.

`site_publications` belongs to the explicit project's configuration, not to a
research entity. Its generated schema is exposed through configuration metadata.
A named profile contains a public title/introduction and ordered entries:
`dossier_id`, optional `revision` and unique `section`, `reveal_after_chapter`,
optional public `title`, `include_citations` and `include_geography`. Omitted
revision means current at export time; the actual resolved revision remains in
the publication. Omitted section explicitly selects the entire dossier body.
Citations and geography belong to the whole selected dossier revision, not an
inferred section. Both fields default to false. Source redistribution consent
is a per-export choice and is never stored in the profile.

The chapter display gate shows an entry once chapter N is marked finished;
zero makes it visible from the beginning. This is a presentation preference,
not access control: a later entry may already be present in the package.
The separate maximum-chapter selection physically omits later entries and their
unshared associated resources. A display-name change does not alter either rule.

The `lixity-reader-publication/1` projection contains only curated entries,
resolved versions, canonical chapter numbers, release gates and selected media;
`/2` adds the source-bound chapter-audio inventory.
Its envelope has an empty prepared-response table. Internal claims, decisions,
source context, history and reverse joins are excluded. `reader` includes literal
manuscript blocks through the export cap; `companion` includes none, and does not
publish private manuscript filenames. An explicit quote authored in a selected
dossier remains part of that author's selected body.

Release gates govern display after the reader confirms progress; they are not
permissions or encryption. `max_chapter` instead physically omits later entries
and their dependency assets, and truncates reader-mode manuscript chapters.
A manifest records mode, profile, publication identity, cap and entry count.
Changing a profile does not revise the original dossier or alter its links.

The response table permits only enumerated reads. Mutation requests and
unknown routes fail closed, including when the copy is hosted beside a live
`/api`. The UI uses the shared product components with an explicit read-only
profile. Browser display preferences may change locally; archive settings,
records, source bytes and manuscript text cannot be written through this
transport. No host paths, configuration, search databases, locks, credentials
or runtime diagnostics belong to the export. The [usage guide](../WORKSPACE.md#export-a-reading-website)
describes disclosure and hosting limits.

## Authority and identity

The table covers authoritative research data. Project-local editor and audio
state has different lifecycles and is listed separately below.

| Stored data | Responsibility | Recovery rule |
| --- | --- | --- |
| `research/revisions/<kind>/<uuid>/<revision>.json` | Immutable, strictly validated entity revisions; `<uuid>` is the UUID portion without the `urn:uuid:` prefix | Never replace an accepted revision |
| `research/blobs/<sha256>` | Retained originals and extracted text, addressed by exact bytes | Preserve every blob still referenced by an accepted record |
| `research/manifests/<sha256>.json.gz` | Compressed complete manifest; canonical JSON hash names accepted revision references, project, generation and parent | Validate complete accepted ancestry on backup/restore |
| `research/storage.json` | Physical manifest-layout marker, separate from record schemas | Use explicit migration for an older plaintext store |
| `research/HEAD.json` | Selects one accepted manifest | Atomic publication point; never select objects by modification time |
| `research/project.json` | Immutable initial project configuration, checked against its accepted record | Restore with the archive |
| `.lixity/research/catalogue.sqlite3` | Disposable lexical search projection | Rebuild from the accepted snapshot; SQLite alone is not a backup |
| Project-root `lixity.toml` or `[tool.lixity]` in `pyproject.toml` | Working preferences, including place names, dossier settings and term definitions | Preserve the project configuration when backing up the workspace |

```mermaid
flowchart LR
    Write[Locked and validated write] --> Records[Immutable revision JSON]
    Write --> Blobs[Content-addressed retained blobs]
    Write --> ProjectRecord[research/project.json]
    Write --> Manifest[Canonical manifest JSON]
    Manifest -->|SHA-256 of canonical JSON| Gzip[Deterministic HASH.json.gz object]
    Write -.->|Initial store layout| Marker[research/storage.json]
    Marker -.->|Normal reads require current layout| Repository[Repository]
    Repository -->|Bounded gzip read and canonical hash verification| Gzip
    Gzip -->|Verified candidate| HEAD[Atomic research/HEAD.json publication]
    HEAD --> Snapshot[Verified accepted snapshot]
    Snapshot -.->|Explicit reindex or refresh-enabled search| Cache[Rebuildable SQLite catalogue]
    Repository --> Portable[Portable tar.gz with canonical JSON manifests]
    Portable --> Restore[Verify ancestry; stage gzip and marker; publish store]
```

### Project-local editor and audio state

These stores are implemented project state, but none is research-archive authority.

| Store | Responsibility | Lifecycle and recovery |
| --- | --- | --- |
| `.lixity/editing/recovery.sqlite3` | Private editor drafts, retained originals, idempotent save receipts and revision measurements | Recovery data, not manuscript authority; excluded from project backup and static exports |
| `.lixity/audio-directions.json` | Authored passage directions bound to source, settings and ledger identities | Preserve with the project; stale records remain available for explicit review |
| `.lixity/audio-references/` | Immutable single-reference and ordered-set records, WAVs and transcripts | Private retained author data, not cache; back up explicitly with the project |
| `.lixity/audio/exports/` | Source-bound generated or imported chapter WAVs and pointer metadata | Generated audio may be recreated when its runtime is available; imported recordings require explicit preservation; reader-site audio is opt-in |
| `$XDG_CACHE_HOME/lixity/speech/<project-hash>/` | Verified raw PCM segments before tempo, leveling, fades and pauses | Disposable project-keyed cache outside the source folder; clear after underlying model assets change |
| Temporary `SpeechJobs` directories | Bounded copies of source text, compiled plans, selected references and output WAVs | Ephemeral job storage; never a backup or durable authority |

Each entity has a UUID URI, kind, project ID, revision, UTC creation timestamp,
creator and schema version. A `Reference` pins both ID and revision. SHA-256
identifies serialized bytes; it does not replace entity identity or establish
factual accuracy. Titles, filenames, URLs and equal quotations do not merge
entities. Successive source captures are separate `SourceVersion` entities with
increasing sequence numbers; authored edits append revisions of one entity.

## Relationships

Arrows point from a record to its stored reference. The manuscript remains an
external project file: its association retains only the explicitly permitted
quotation and anchor, not a manuscript archive blob.

```mermaid
flowchart TD
    M[ManuscriptClaimLink and anchor] --> C[Claim revision]
    E[EvidenceLink revision] --> C
    E --> P[Passage]
    P --> X[Extraction]
    X --> Act[Activity]
    X --> V[SourceVersion]
    Act --> V
    V --> S[Source]
    C --> D[Dossier revision]
    D --> P
    D -.->|Inline image or media pins| V
    CR[ClaimRelation] --> C
    CR --> C2[Another exact claim revision]
    Dec[Decision revision] --> C
    Dec --> D
    Ack[DecisionAcknowledgement] --> Dec
    Ack --> D
    Ack -.->|Optional supersedes| Ack
    Tomb[Tombstone] -.->|Withdrawal or purge target| Target[Target record or source version]
```

This is the main reading/research chain, not every field or cardinality. Optional
references and the remaining record types are specified below.

| Record | Implemented meaning and references |
| --- | --- |
| `Project` | Explicit project identity, title and language |
| `Source` | Retained source identity, title and language |
| `SourceVersion` | Source capture: `source_ref`, sequence, original blob, confirmed retention and source context; retained images/PDF/video need no extraction |
| `Activity` | Extraction operation, implementation and status, pinned to its source version |
| `Extraction` | Source version, activity and exact UTF-8 text blob; normalization `none`, Unicode codepoint offsets |
| `Passage` | Extraction reference, exclusive `[start,end)` span and exact verbatim text |
| `Dossier` | Authored Markdown, tags, passage `evidence_refs`, optional bounded GeoJSON and inline image/PDF/video source-version pins |
| `Claim` | Statement, optional dossier reference, scope and confidence: hypothetical, evidenced or disputed |
| `EvidenceLink` | Exact claim and passage revisions; supports, contradicts, qualifies or contextualizes |
| `Decision` | Author rationale, optional claim, dossier references and explicit deviation flag |
| `ClaimRelation` | Authored causality or precedence between distinct claim revisions, active or retracted |
| `ManuscriptClaimLink` | Exact claim revision, retained quote/anchor, active or retracted state and optional note |
| `DecisionAcknowledgement` | Append-only applied/review-needed statement about exact decision/dossier revisions; may supersede an earlier acknowledgement |
| `Tombstone` | Withdrawal or purge, target and reason; source-version purge can retain its owning source identity |

Confidence and causal relations are author assertions, not certification. A
dossier's current claim list is derived from claim associations; it is not a
stored `claim_refs` field. Historical views resolve explicit pins; current reverse
links do not reconstruct the whole archive at an earlier date.

### Dossier text and live evidence

Dossier list, detail and saved revision responses expose `origin` from the first revision.
`lixity-manuscript` identifies a saved Lixity manuscript suggestion and
`manual` identifies text explicitly marked with the `origin:manual` tag at
creation. Other records report `unrecorded`. The label describes creation.
A later correction or addition leaves it intact.

A manuscript suggestion is a read-only result. It contains the proposed text,
the selection rule and the relevant chapter or passage. A preview digest binds
the selected source and settings to the proposal the author can confirm.
Saving creates an ordinary dossier revision. A generated character section
contains a digest of its Markdown so a later refresh can identify unchanged
generated text. Exact edits and history use the saved `body`. The optional
`display_body` removes redundant generated material for reading and export.

A configured term's `dossier_id` associates a string to look up in the current
manuscript with the selected dossier. The setting belongs to the project
configuration and resolves by dossier ID. A save in the term editor changes
that configuration. Retained quotations and claim references continue to pin
their accepted revisions. These reading and configuration paths use the
existing entity and manifest formats.

### Keep manuscript observations separate from authored records

A name or term hit is a literal occurrence in one manuscript revision. Keep
the matching rule and source location with a proposal. Use its context to
distinguish a mention from a character's presence or a prop changing hands.
A scene index locates text in the draft's reading order and may change when
chapters move. The claim chronology orders accepted author statements with
explicit calendar labels. Story order, character recollection and calendar
order can differ.

Use a fresh preview after source or settings changes. An unattended process
can collect previews for review. Any process that applies a revision must use
the reviewed source and archive identities and preserve the author's text,
pins and prior versions.

## Validation and publication

`research.models` owns strict discriminated entity schemas, field constraints
and record-version rules. `research.repository` owns cross-record/project checks,
contiguous authored history, immutable publication and the writer lock. JSON
Schema alone cannot establish referential integrity or retained-byte availability.
Citation resolution additionally verifies bytes and exact substrings. Filtered
list reads validate their loaded kinds; they are not a complete archive audit.
The dossier PDF snapshot includes extraction activities so it can verify that
each extraction belongs to the pinned source version before composing the PDF.
Full writes validate the prospective snapshot before publication.

```mermaid
flowchart TD
    I[Validate request and reviewed context] --> L[Writer lock and expected HEAD check]
    L --> V[Validate prospective snapshot]
    V --> B[Publish blobs, revisions, project record and gzip manifest; initialize marker for a new store]
    B --> A[Atomically replace HEAD and synchronize publication]
    A --> C[Finish requested cleanup and catalogue invalidation]
```

The diagram shows a changed write's acknowledged path. Its early exits and error
outcomes are distinct:

| Outcome | Observed state and caller action |
| --- | --- |
| Expected HEAD differs | Conflict; retain the draft, no accepted write |
| Validated authored update is unchanged | Return its current revision after the locked check, without a write |
| Write fails with uncertain publication | An observed new HEAD or unknown outcome is reported explicitly; review before retrying, with recovery artifacts retained. A confirmed previous HEAD retains the ordinary failure |
| Cleanup fails after acknowledgement | Report the accepted snapshot and pending artifacts; do not repeat the write or claim completed erasure |

Ordinary authored updates request no artifact deletion. Ingestion, purge and
append-only acknowledgements have their own inputs and lifecycle effects.
Previews do not reserve a snapshot. A later save must still pass the locked comparison. Failed
drafts are never automatically retried or repinned to newer evidence.
Unchanged authored updates return their accepted revision after validation
and the locked check; acknowledgements remain append-only events.

Files are flushed before publication, with directory syncing on POSIX. Local
filesystem/OS guarantees still apply; this is not a distributed transaction.
An interruption before HEAD publication leaves the prior snapshot selected.
Unaccepted files may remain for recovery; they do not prove a save succeeded.
A cleanup failure after acknowledged publication cannot roll back the accepted
HEAD. If replacement was visible but its synchronization failed, publication
durability is uncertain; an unreadable HEAD leaves the outcome unknown. These
states must not be described as a write that definitely never happened. Preserve
valid interrupted authored revision bytes rather than overwriting them.
See [recovery](USAGE.md#export-and-restoration).

## Search database and deletion

`research.catalogue` builds a new SQLite database from one accepted snapshot
outside the project writer lock, then closes, flushes and atomically replaces
the cache under the lock after rechecking that HEAD still names that snapshot;
a HEAD that moved during the build discards the candidate and rebuilds, so
writers are blocked only for the digest check and replace.
A `metadata` table records the snapshot digest. Two FTS5 projections serve source
passages and current searchable passages/dossiers/claims/decisions; they are not
relational storage for domain entities or citation authority.

Search reads the cache digest and rows in one read-only transaction with
`trusted_schema=OFF` and bound query parameters. If the cache was replaced
concurrently, search checks whether its digest matches the newly accepted
snapshot. The transaction closes before search verifies results and prepares
citations or previews from that matching snapshot. Refresh-enabled search can
rebuild a missing, stale or unreadable cache once. Current search checks the
retained references and excludes withdrawn or purged sources and withdrawn
dossiers. Historical citations follow their own availability rules. See the
[search workflow](USAGE.md#search-current-authored-records).

Original-source and extracted-text descriptors both participate in blob
reachability. Equal bytes can be shared across either role and across sources;
purging one source must retain every blob owned by another accepted record.
Physical deletion and rebuilding a cache are separate from accepting a new HEAD.
Backups include authoritative records, manifests and blobs, not SQLite or locks.

### Backup validation and publication

Backup creation holds the existing project
writer lock until accepted records and blobs have been copied into a closed
compressed candidate. This includes protection from concurrent purge. The
candidate carries the selected HEAD and initial project bytes, with verified
content addresses and an exact copied-byte inventory. Writers are released before
external output publication:

```mermaid
flowchart LR
    S[Select snapshot under writer lock] --> H[Verify complete gzip manifest ancestry]
    H --> C[Copy revisions and blobs; serialize canonical JSON manifests into tar.gz]
    C --> U[Close candidate and release writers]
    U --> F[Flush and replace output]
    F --> D[Synchronize output directory]
```

Failure before replacement preserves the old output. Failure after replacement
reports published output with uncertain durability; it does not claim rollback.
Restore validates the envelope and inventory before selected-path reads, verifies
member checksums and the complete portable plaintext manifest ancestry, checks
every retained source and extraction against the verified inventory by digest
and measured length, stages
gzip manifests plus the storage marker, validates the current-layout snapshot and
only then publishes the research store. It rejects malformed metadata, duplicate
members, noncanonical paths and undeclared files. The optional lengths in older
valid inventories remain supported. The full accepted manifest ancestry must pass hash, schema, project,
generation and termination checks. The unsigned manifest detects corruption.
Authenticating the backup's creator requires separate evidence.

## Schema evolution and compatibility

The local reader supports entity/manifest versions 1–9. These are capability
levels, not migrations of every existing file. Writes opt into the format their
new records require; reads do not upgrade archives. Existing encodings and
historical pins remain intact. Unknown fields and unsupported versions fail
rather than being silently discarded.

| Capability | Local format requirement |
| --- | --- |
| Initial records and source/extraction chain | v1 |
| Authored replacement revisions; capture origin URL; owned source-version purge tombstone | Relevant v2 record contract |
| Structured local Zotero capture identity | v3 source version and manifest |
| Local Poppler/Tesseract extraction activity | v4 activity and manifest |
| Decision acknowledgement | v5 record and manifest |
| Claim causal relation | v6 record and manifest |
| Manual manuscript quote–claim association | v7 record and manifest |
| Structured dossier geography | v8 dossier and manifest; subsequent revisions retain v8 |
| Retained-only PDF or MP4/WebM media | v9 source-version and manifest |
| Claim precedence | v10 relation record and manifest |

Versions are scoped to each entity model: a v2 source capture is not a v2 authored
revision. The manifest retains the highest capability already accepted. HEAD
remains `research-head-local/1`; backup, search, preview and HTTP envelopes have
independent identifiers. Keep a complete verified backup before the first
higher-format write; an older application can reject that archive even if its
product number is larger. [Compatibility](USAGE.md#limits) records those boundaries.

Physical storage has its own `research-storage-local/1` marker. The live archive
stores complete gzip-compressed manifests named by their canonical JSON hash;
HEAD and canonical hashes are unchanged by compression. Normal reads require
this layout. [Explicit migration](USAGE.md#migrate-manifest-storage) verifies a
portable backup and restored copy before converting an older plaintext store.
Portable exports continue to carry canonical `.json` members and restoration
converts staging to the current layout before publication. Compression does not
prune accepted history or introduce delta manifests.

The manifest allows up to 100,000 accepted revision entries, up from the
earlier 25,000-entry limit. Capacity warnings begin at 90 percent. The separate
32 MiB canonical JSON limit still applies, and the reader bounds gzip input and
decompressed bytes. Increasing admission capacity requires no rewrite of an
accepted manifest. Inputs still have to pass record, reference and history
validation.

## Proposed work is separate

The [original interchange model](https://github.com/mfahsold/lixity/blob/427e2a3491bacd0b504ce4e3387a019340bd2e67/docs/research/DATA_MODEL.md#1-common-envelope-and-identity)
preserves the broader schema, selectors, interoperability mappings and synthetic
example. Its `research-search/1`, claim review/status fields, PROV/RO-Crate,
Qdrant and general manuscript targets are proposals, not accepted local payloads.
The [synthetic interchange example](examples/evidence-chain.json) illustrates that
proposal; it is not a local database export.

The broader [knowledge-horizon RFC](KNOWLEDGE_HORIZON_RFC.md) remains unimplemented.
Semantic retrieval, automatic factual certification and background synchronization
are not current capabilities. Current scene analysis supports only explicit
`scene_analysis.planned` IDs for assigned scenes that lack measurable text; these
appear as `planned_items` without fabricated metrics. Future extensions must define
their authoritative owner, references, failure states and compatible read/write
boundary before adding a projection or UI.
