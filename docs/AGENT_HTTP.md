# HTTP automation contracts

Scoped workspace routes, request guards, response schemas and export limits.

[Automation entry point](AGENTS.md)

- [Workspace scoping and discovery](#scoped-workspace-requests)
- [Reading website export and preflight](#reading-website-export-contract)
- [Dashboard refresh, settings and publication](#dashboard-refresh-settings-and-publication)
- [Research routes](#research-routes) and [revision and editorial review](#revision-and-editorial-review-routes)

## Scoped workspace requests

### Listener health and error correlation

`GET /_healthz` checks the HTTP listener using the ordinary host, origin and
desktop session guards. It returns `{"ok":true}` without inspecting project data,
probing audio workers or waiting for the workspace lock. It is available once
the listener starts and makes no claim about project freshness.
JSON POST requests require one decimal Content-Length header and a body matching
that length. Incomplete bodies fail before dispatch.

HTTP 5xx responses carry `X-Lixity-Request-Id`, a random correlation identifier
recorded in the server log with controlled route, method and status. Unexpected
handler failures also log the exception type and stack locations. Query values,
manuscript data and raw exception text are excluded from these diagnostic
entries. The audio diagnostic header retains its own existing contract.

### Route discovery

`GET /api` and `/api/` return `lixity-api-index/1`: the actual registered GET/POST
paths, implemented capability flags, cached project-state booleans/language and
the interface-reference link. It works without a loaded project and omits paths,
titles, manuscript text and archive records. A capability describes a registered
operation; project-state fields indicate whether its data is initialized.

### Project structure

Read-only inspection is also available via `api.inspect_project(project,
selected_manuscript=None)` and `lixity project [PATH] [--json]` (or
`--project PATH`). `lixity-project-structure/1` returns `ok`, `has_errors`,
absolute local `root`, `roles`, `artifacts`, `issues` and `truncated`.
Roles contain `role`, nullable relative `path` and `state`
(`available|missing|unassigned|invalid|ambiguous|unreadable|unsafe|unknown`).
The manuscript adds `selection` and nullable `configured_path`. Artifacts
contain `name`, relative `path`, nullable `size_bytes`, `provenance: "unknown"`
and `downloadable`. Issues carry stable `code`, `severity` and nullable
relative `path`. Localize codes through the shared workspace label pack and
keep exception strings out of labels.

An existing root returns `ok: true` even with findings. CLI errors exit 1.
Unavailable roots raise `ValueError`/`OSError` in Python or fail the CLI without
a report. Optional missing roles are normal. See [scan ceilings and read
scope](USAGE.md#lixity-project) and [workspace interpretation](WORKSPACE.md#inspect-project-structure).
`truncated: true` includes conservative stops exactly at a scan boundary.
Availability reflects metadata. Local paths remain private and are omitted from
static reports and reading websites.

`POST /api/project-backup` (development build) requires explicit permission
to create an unencrypted directory. Send `project_token` from
the manuscript PDF form, the displayed `source_sha256` and four required
booleans, `settings`, `edition_proofs`, `submissions` and `recovery`. The
saved manuscript and project research are always included. The server
chooses a fresh destination and returns the local CLI backup receipt.
Keep its absolute output path private. Stale project tokens return 409.
A changed manuscript or invalid selection returns 400.

`POST /api/project-restore` accepts the absolute backup directory as `path`.
It verifies the backup and returns the CLI restore receipt plus `edition`,
the registered ID of the restored manuscript or null. Pass that ID to
`project-open` when switching to the copy. Restoration
requires explicit permission and does not open the project. Opening a backup
directly returns 400 with `restore-backup`.

Both requests accept an optional `parent` naming an existing absolute
destination directory. Omit it or use an empty string to place the new folder
beside the source. Never pass an output filename. The server generates a
fresh directory and refuses destinations inside the source.

`GET /api/project-structure?project_token=...` requires the current token from
`#settings-form` and an explicitly selected project. It rejects absent/duplicate
tokens (400), stale selection/settings (409), and cross-origin requests (403).
Its token check uses the same configuration ceiling. A completed inspection
returns 200 even with findings; it neither changes the selection nor initializes
research. Overview `/artifact/<encoded-name>?project_token=...` links revalidate
the context and eligible file at download time (409 for a changed context).
Legacy unscoped artifact URLs remain accepted, with the same safe file checks.
Context tokens guard selection; they are not authentication or content-version
locks. Local metadata can change after an observation.

Use `lixity service start --open` for the ordinary managed app and
`lixity serve` for a foreground process. A browser view stays bound to its
origin and workspace prefix.

**Since v0.7.6:** `GET /` redirects to a retained `/w/<id>/` view.
Successful project-open/create/load responses add `workspace_url`; follow that
URL instead of assuming the root selection changed. Each view exposes its
`data-api` prefix and `GET <prefix>` advertises `api_base`; append action names
to that prefix. Existing canonical `/api` requests address the startup view.
All existing project/source/settings tokens remain required; a token from one
project cannot authorize a request in another view. View IDs are process-lifetime
identifiers, not authentication credentials. Expired scopes return 410.

`GET <prefix>/runtime` supports the browser's **Services & audio queue** view.
It uses `lixity-runtime-local/1` with `app`, `workspaces` and
`audio` (`targets`, content-free `jobs`). Same-origin/host guards apply. Target
health checks are bounded, use fixed loopback endpoints, ignore proxies, disallow
redirects and verify the expected model identity. Failed model health never
claims tunnel or GPU readiness. Runtime inventory also reconciles stale audio
jobs. Use service status for routine listener checks. `POST <prefix>/workspace-close` accepts only
`id`; it forgets an idle non-startup view without changing project files.


### Analysis review and passage evidence

Read `GET /api/chapter-brief?project_token=...&research_token=...&chapter=N`
in the current workspace for the [saved chapter overview](AGENTS.md#read-one-chapter-for-an-editing-session).
Use the manuscript project token and selected research context token.
A stale source or context requires a refresh (409). A separate research
root makes the research section unavailable. The route records no decision.

`GET /api/analysis-review?project_token=...`
reads the selected displayed analysis's review state. `POST /api/analysis-review`
accepts `project_token`, `observation_id`, `status`,
`expected_source_sha256`, `expected_analysis_sha256`, `expected_review_sha256`.
Omit the scope for the existing tense review. For one passage, send the three
GET query parameters `layer` (`echo` or `passive`), `start_line` and
`paragraph_sha256` together. The `lixity-passage-review/1` response uses the
same guards and reports one observation per mapped match with half-open
Unicode code-point offsets `start` and `end` in the displayed paragraph.
Echo observations can also include `author_decisions`. A `repetition`
selection contains this match and a `dismissed` selection matches its exact
bounds. Omission means there is no verified matching decision. A null value
marks unreadable author decisions. These hints carry neither quotation nor
reason and leave the separate passage review status unchanged.
Pass those three scope fields as a `scope` object on POST and use the exact
observation ID returned by GET. Scoped and tense saves share a state digest.
The unscoped response includes `deferred_passages` for passage decisions
saved as `later`. Each row includes the exact anchor and its saved source
and analysis context. These rows do not contribute to the tense counters.
A matching observation includes additive `previous_decision` metadata, or
`null` without a saved decision. It carries `source_sha256`, `analysis_sha256`,
`updated_at`, `source_changed` and `analysis_changed`. It returns no historical
passage text.
The token is `body[data-manuscript-project-token]`, shared with manuscript export
selection. Same-origin/host rules and the workspace lock apply; obsolete source,
settings or review state returns 409, invalid input 400. Unreadable state never
becomes an empty success. Writes change only project-local author review state,
never manuscript text or Research records. `enabled_actions=["analysis-review"]`
is an explicit native save capability; static reading sites omit private state.

The review envelope also returns `unmatched`, newest saves first, with saved
observation ID, status, timestamp and source/analysis identities. Native
`GET /api/analysis-review-history` takes `project_token`, `observation_id`,
`source_sha256` and `review_sha256`. Its `lixity-analysis-review-history/1`
response state is `ready`, `revision-unavailable` or `anchor-unavailable`.
Ready returns exact reviewed/current revision identities and decoded text,
with the verified earlier paragraph anchor. The comparison dialog requires the
expected current revision, the saved decision's reviewed revision and an
anchor within the reviewed text. This read never retains text or creates a
decision.

For a selected paragraph, the same history route accepts `project_token`,
`source_sha256`, `start_line` and `paragraph_sha256` in place of the two
decision identifiers. The optional `base` selects a different saved revision.
`lixity-passage-history/1` lists up to 200 snapshot identities and timestamps.
It returns the displayed paragraph and, when available, the previous text
as read under current settings. An `exact` match requires unique wording.
A `position` match identifies one slot in a uniquely titled chapter, bounded
by unchanged neighbours or chapter edges. Review the association yourself.
Missing text or ambiguous matches have no `reviewed_text`.

`POST /api/research-passage-suggestions` previews model suggestions for a
selected manuscript. Send `project_token`, `research_token`, `source_sha256`,
`start_line`, optional `end_line`, `kind` and the selected local `model`.
The installation selects the loopback Ollama port. Inference runs outside
the workspace lock. A changed project, research context or source revision
returns 409. The `research-passage-suggestions-local/1` response contains
unreviewed suggestions with exact displayed-paragraph selectors and a
rejected count. The endpoint creates no research records.

`POST /api/research-character-refresh` requires `project_token`,
`research_token`, `dossier_id` and `source_sha256` for one selected manuscript
and archive root. Omit `expected_preview_sha256` to read the character refresh
preview. Send the exact preview digest to apply the reviewed update through
the guarded archive revision transaction.

Workspace analysis accepts manuscript sources up to 16 MiB. An oversized
source is rejected with HTTP 413 when opening a project or explicitly
rebuilding an analysis. An existing view retains its last successful display
with a source-availability notice if its file grows beyond the limit. The
process runs up to two native dashboard builds concurrently.

**Live paragraph evidence:** `GET <prefix>/paragraph-evidence?view=…&batch=…`
reads one batch from the selected rendered view. Use the issued view and batch
identifiers. The view identifier incorporates the selected source, settings,
context schema and captured model identity when applicable. Reapplying
identical settings with the same inputs keeps the identifier valid. The
optional [tense context](AGENTS.md) travels with the existing batch. A
batch covers up to 64 paragraphs in one chapter. The per-view byte cache
holds up to 1 MiB and serves larger single batches without retaining them.
The response uses `lixity-paragraph-evidence-batch/1` and returns
`paragraphs` keyed by displayed paragraph ID; records retain the
`paragraph-evidence/1` text hashes and Unicode code-point offsets. A replaced
view returns 409 and an absent batch in the current view returns 404. The
normal workspace, same-origin and desktop session guards apply. CLI evidence
and offline reports continue to carry their own results.

#### Author intent endpoints

Native editable workspaces advertise `analysis_intents` in the
API index. The selected view uses `GET /api/analysis-intents?project_token=...`,
with its `body[data-manuscript-project-token]` selection token. A read returns
`lixity-analysis-intents/1` with `source_sha256`, `analysis_sha256`,
`intents_sha256` and `cards`. A card includes `id`, `scene_id`, `scene_title`,
`kind`, `intent`, `hypothesis`, `voice`, `review_status` (`current` or `stale`)
and `scene_available`. Availability tells whether the ID occurs in the current
scene report. It gives no assurance that a stale card still refers to the same
scene. Cards carry the author's text and last selected source and analysis identities.

`POST /api/analysis-intents` requires a flat JSON object with `project_token`,
`expected_source_sha256`, `expected_analysis_sha256`,
`expected_intents_sha256` and one explicit `action`.

| Action | Additional fields | Effect |
| --- | --- | --- |
| `save` | `scene_id`, `kind`, `intent`, optional `hypothesis`, `voice` and `id` | Save a new card or update an existing one. Explicitly selecting a current measured scene rebinds the card to the current analysis. |
| `delete` | `id` | Remove the selected current manuscript's card. |
| `save_order` | `ids` | Save a permutation containing each card for the selected manuscript once. Measured scene rows retain source order. |

Kinds are `question`, `delayed_answer`, `turning_point`, `reveal` and
`resolution`. The text limit is 600 characters each for `intent` and
`hypothesis` and 160 for `voice`. IDs are opaque 32-character lowercase
hexadecimal strings. The existing origin, host and selected-view guards apply.
Obsolete source, settings or state returns 409. Invalid or unreadable input
returns 400. On success the updated view uses the same response schema.

Explicit writes update `.lixity/analysis-intents.json` with the independent
`lixity-analysis-intents-state/1` schema. The project file is bounded to
1,000 cards and 4 MiB. Writes check the displayed source, effective settings
and state before atomic replacement. A read projects only the selected
manuscript's cards and writes no data. Manuscript bytes, research records and
reading exports are outside this state operation. Include the project file in
private backups. [Author workflow](WORKSPACE.md#compare-scene-evidence-and-rehearse-an-intent)

Browser API diagnostics report request metadata without copying response bodies
to the console.
Native reading-website exports additionally write content-free lifecycle logs
at the default INFO level. Their `X-Lixity-Export-ID` response header correlates
server preparation/socket writes with browser receipts. `POST /api/site-export-report`
accepts nullable `export_id` (32 lowercase hexadecimal characters), `stage`
(`response_read`, `zip_check`, `download_start`, `download_started`,
`profiles_invalid`, `profiles_empty`, `profiles_unsaved`, `profiles_available`,
`catalogue_failed`), nullable `error_name`
(`AbortError`, `NetworkError`, `TypeError`, `Error`, `Other`), nullable strict
integer `profile_count` (0–50) and `http_status` (0–599). Pre-export profile
observations have no export ID. These diagnostics are included in v0.7.7.
Extra fields are rejected. These same-origin receipts are browser observations,
not proof of successful file saving. They contain no project token or content;
see [service logging](INSTALLATION.md#logs).

Overlapping automatic browser
`GET /api/research/status` consumers share only a pending observation for the
same root/project/source and exact request. Settled responses are not cached.
Explicit refreshes always read again; context changes and writes invalidate
pending sharing. This changes no endpoint, response envelope or write guard.

## Reading website export contract

**Since v0.7.4:** `POST /api/site-export` requires
`{"project_token":"<current manuscript metadata token>","include_research":false,"include_source_files":false}`.
Optional fields are `mode` (`review`, `reader`, `companion`; default `review`),
`publication_profile`, `max_chapter`, `analysis_sections` and the
`include_audio` boolean (default false). The installed `export-site` command's
`scope_schema` describes the strict shared request options. Review mode rejects
profile/cap and requires research inclusion for source files. Reader/companion
require a root-local profile and reject raw research inclusion; selected source
files remain a separate choice. Booleans and chapter numbers are strict types.

For a manuscript-only reader export, send a nonempty `chapter_numbers` list
and the displayed `expected_source_sha256`. The selection uses canonical
chapter numbers and preserves manuscript order. It cannot be combined with a
chapter cap, profile, analysis or audio. A stale manuscript revision returns
409. The selected numbers are reported by preflight and recorded in the
`lixity-read-only-site/4` manifest. The curated payload uses
`lixity-reader-publication/3`. The CLI accepts repeated `--chapter N` with
`--mode reader`.

The route captures the explicit selected project, active language/title/thresholds,
assembles a static website and rechecks its manuscript metadata token and selection
before returning an `application/zip` attachment. It creates no source-project
export files and never publishes. The attachment name uses the exported public
title. Invalid input or unavailable data returns 400; stale selected context
returns 409; an oversized download returns 413. Review mode refuses to silently
combine a manuscript with a separately selected research root. Host and Origin
checks apply to every format.

Python callers use `lixity.site_export.prepare_site(project, *, manuscript=None,
language=None, title=None, thresholds=None, include_research=False,
include_source_files=False, mode="review", publication_profile=None,
max_chapter=None, analysis_sections=None, include_audio=False, chapter_numbers=None)` to obtain a `SiteBundle` with `files`, `manifest` and `to_zip()`.
`export_site(project, output, **same_options)` writes a new directory and returns
its `lixity-read-only-site/1`, `/2`, `/3` or `/4` manifest, depending on the selected
analysis, audio and chapter scope. Existing destinations are rejected.
The inline envelope is `lixity-read-only-site-data/1`. Review reads preserve native
response contracts; mutation and unknown requests fail closed. Curated formats
instead carry `lixity-reader-publication/1` with an empty response table. A
reader can explicitly select `analysis_sections` as `chapters`, `language`, or
both; `full` is an exclusive third choice. Empty is the default; review and
companion reject nonempty choices. The CLI accepts repeated `--analysis` flags;
`--analysis all` aliases `full`. Selected analysis is recomputed from the
physically capped chapter bodies with default language rules and thresholds,
with comments/work markers and project configuration omitted. Partial output
contains only its selected figures and chapter titles; full output includes
capped manuscript text and evidence. The files include `analysis.html` and the
manifest uses `lixity-read-only-site/2`, with `publication.analysis_sections`
and `capabilities.analysis=true`. Other exports retain the version 1 contract.
The [preflight report](#website-export-preflight) includes opt-in `analysis_sections`. An export cap removes content before serialization; local chapter
progress only hides included content. See [sharing scope](WORKSPACE.md#export-a-reading-website)
and [projection semantics](research/DATA_MODEL.md#reading-website-projection).

**Reader audio in 0.8.0:** `include_audio:true` is accepted only for reader mode.
The CLI spelling is `--include-audio`; false is omitted from serialized default
options. Export selects retained chapter artifacts matching the exact manuscript
SHA-256 and chapter cap. It does not invoke a worker. Missing/stale-only selection
fails; partial chapter coverage is valid and visible.

`audio-import --project ROOT --audio WAV --chapter N --source-sha256 HASH
[--manuscript manuscript.md]` retains an explicitly selected chapter recording after checking
its manuscript binding. It accepts complete mono/stereo 16-bit PCM WAV at 8–192 kHz,
without automatic conversion or transcript inference. The optional file selector uses
the project's normal manuscript resolution; the caller supplies the exact source hash.

The native `GET /api/speech-audio-artifacts` read requires the current
`project_token` and `source_sha256`; it returns verified metadata for the selected
source. `POST /api/speech-audio-import` accepts exactly those context fields,
`chapter` and base64 `audio`. Its raw WAV limit is 48 MiB within a 72 MiB JSON
request envelope; the CLI supports up to 200 MiB. Both use
`lixity-chapter-audio/1`, with explicit `origin:"imported"`, source/audio hashes,
chapter, byte length, duration, channel count, sample rate/width and frame count.
The latest successful recording per chapter is retained under
`.lixity/audio/exports`; previews and author-reference audio do not enter this store.
`POST /api/speech-audio-delete` requires the same context fields, a `chapter`
and the reviewed `audio_sha256`. A changed selection returns HTTP 409.
Successful deletion removes the active chapter recording from subsequent
exports. `cleanup_pending:true` means the selection was removed and the
unselected WAV could not be cleaned up.

Audio changes the site manifest to `lixity-read-only-site/3` and the curated
publication to `lixity-reader-publication/2`. Both carry the same `audio` object:

```json
{
  "schema_version": "lixity-reader-audio/1",
  "source_sha256": "<exact manuscript SHA-256>",
  "tracks": [{
    "chapter": 1,
    "title": "<chapter title>",
    "file": "assets/audio/<audio SHA-256>.wav",
    "sha256": "<audio SHA-256>",
    "byte_length": 48044,
    "duration_seconds": 1.0,
    "origin": "generated"
  }]
}
```

`origin` is `generated` or `imported`. This is a public playback inventory, not
an alignment or transcript-verification result. It excludes profiles, reference
IDs/bytes/transcripts and service endpoints. The ordinary `/1` and analysis-only
`/2` site contracts and publication `/1` remain unchanged when audio is absent.
No reference-save, hardware or synthesis capabilities are enabled in static copies.
Local `file:` playback avoids Web Audio routing because browser origin policy can
silence it; the shared controls remain usable and the spectrum reports unavailable.
Serving the same folder over local HTTP permits the measured spectrum without any
speech-service request.

The 10,000-revision limit applies
only to authored history in review exports with `include_research=true`:
`dossier`, `claim`, `evidence_link`, `decision`, `claim_relation` and
`manuscript_claim_link`. Source and passage records do not count; reader/companion projections
skip this history count. `manifest.research.revision_count` retains its existing
meaning: all accepted record versions, including sources and passages, when research
is included; otherwise 0. It is not the authored-history budget.
Separate limits remain: 64 MiB each for manuscript input, archive record input
and prepared website data, 50,000 prepared research responses and a 200 MiB
complete bundle. Oversized inputs fail without publishing partial output.

### Website export preflight

Native `POST /api/site-preflight` accepts the same strict
`SiteExportRequest` as `/api/site-export`, including the selected project token
and explicit research/source-file choices. It returns `{ok:true, preflight:...}`
with `lixity-site-preflight/1`, measuring the actual prepared HTML/ZIP/files and
media packaging/attribution-presence counts. No download or source writes occur;
selection/context conflicts fail as for export. No mobile or rights verification
is inferred. CLI `export-site --preflight [--json]` requires no output destination;
`--output` is refused in this mode. See [export checks](WORKSPACE.md#check-a-reading-website-before-exporting).

Successful preflight measures `sizes.html_bytes` for the entry page, together
with `total_bytes`, `zip_bytes`, `source_file_bytes` and `file_count` for the prepared
candidate. For reader analysis, `analysis_html_bytes` and `total_html_bytes` measure
the additional page and both HTML pages together. Counts describe exported dossier revisions
in review mode or selected publication entries after the chapter cap.
Available retained media without copied files is `not_packaged`, separate
from unavailable pins. The default counts ordinary Markdown image destinations
without opening loose files or external URLs. Attribution checks presence of
`origin_url` and `provenance_note` in retained metadata.
`mobile_layout_check` is `not_run` and `rights_check` is `not_performed`.
HTML over 10 MiB and ZIP over 20 MiB trigger advisory warnings. A later export
prepares its own candidate under the current selection.

Ordinary Markdown images are grouped by dossier ID, revision and destination in
`media.ordinary_image_locations`, with occurrence counts. In CLI reader and
companion exports, `--local-image-base DIR` explicitly resolves simple relative
PNG/JPEG destinations beneath a project-relative directory. Use the same option
for preflight and export. Packaged images use content-addressed paths. Missing,
unsupported and external targets remain visible as unresolved. Without this
option ordinary references remain unchecked. Rights clearance is separate.

Export data, revision-count and bundle-limit failures use
`lixity-site-preflight-error/1`: `ok:false`,
`complete:false`, `measurement:first_limit_crossing`, `files_written:false`,
`limit`, and `limit_*`, `observed_*`, `overflow_*` quantities (`bytes` or `count`).
`message` and `suggestions` explain the blocked scope; response failures include
safe route/record parameters and accepted byte totals by route. These partial
observations are not successful preflight totals. CLI `--json` emits the report
on stdout with exit code 1; native HTTP 413 returns it as `preflight` alongside
`ok:false` and `message`. Success retains `lixity-site-preflight/1`.

## Live editing

The authenticated workspace sends `POST /api/collaboration-live` JSON with
the current manuscript `project_token`, the confirmed service `origin`, a
personal `token` and an `action`. This contacts another process and can
publish text or grant access. Obtain the author's explicit instructions.
The project must enable collaboration and its saved `review_url` must match.
The client uses loopback HTTP or verified public HTTPS and rejects redirects.
Keep tokens out of URLs, logs and project files.

Success returns `ok: true`, `schema_version: lixity-live/1` and a validated
`live` object. After `status`, include its `room` identifier in every action.

| Action | Additional request fields | Receipt |
| --- | --- | --- |
| `status` | None | Room, role, ordered chapter numbers and titles, plus membership for the owner |
| `publish` | `chapter_numbers`, `expected_source_sha256` | Owner only, initial selection, updated status |
| `invite` | `id`, `role` (`editor` or `reader`) | Owner only, ID, role, grant identifier and personal token shown once |
| `revoke` | `id`, `grant` from the current membership | Owner only, withdrawn member ID and grant identifier |
| `read` | `number`, optional `revision`, owner-only `original: true` | Number, revision, text if changed or requested with original, optional original text |
| `write` | `number`, `revision`, `text` | Owner or editor, accepted chapter number, revision and text |

The grant identifies a particular invitation. Reusing the same name creates
a different grant. A stale revoke returns 409. Refresh membership before acting.
Rust serializes writes against the current chapter revision. On HTTP 409
with `code: live-conflict`, read the chapter and reconcile competing edits
before resubmitting. For a missing receipt check the current state first.
HTTP 401 or 403 requires renewed access. A local context conflict requires
reopening the current project. Text uses UTF-8, LF and no NUL. The remote
limit is 4 MiB for all chapters serialized together. See the
[wire contract and access model](https://github.com/mfahsold/lixity/blob/main/desktop/collaboration/DESIGN.md).

## Collaborative review file

With project-local `[collaboration]` setting `enabled = true`,
`POST /api/collaboration-share` accepts a manuscript `project_token`, the
`expected_source_sha256` from the displayed chapter selection, and a nonempty
`chapter_numbers` list of distinct positive integers. A stale selection
returns HTTP 409. With `preflight: true`, the response reports the selected
chapter numbers in manuscript order and the actual byte length under
`review_share`. Otherwise the response is a bounded JSON attachment with schema
`lixity-collaboration-share/1`. The route prepares the file locally for an
explicit handoff and never uses the optional `review_url` as a network target.


## Dashboard refresh, settings and publication

**Since v0.7.2:** `GET /` and `/index.html` validate the active
manuscript before reusing the dashboard. Missing/unreadable input or failed
config/render rebuilds retain the last successful HTML/info/source digest and add
`#dashboard-freshness[data-dashboard-freshness]` with localized status and a plain
GET retry link. These responses do not establish current-source availability or
change the cached source identity. An initial unavailable file with no successful
snapshot retains the missing-file presentation. Explicit `POST /api/analyze` and
`POST /api/rebuild` failures return HTTP 500 with `{ok:false,message:...}`, without
exception/path detail or a new success snapshot. Recovery clears the status only
after the required validation/build succeeds. Existing JSON versions are unchanged;
this is not a configuration watcher or browser preference/session API.

CLI analysis, research and build commands do not select a project in an existing
server. Use `POST /api/project-open`, or **Open Project** in the app, to switch
that server's workspace. The native `serve` command accepts a positional project
or manuscript path, not `--project` / `--manuscript` flags.

`POST /api/manuscript-pdf` accepts
`{"layout": "book", "project_token": "<opaque current-context token>"}`.
Layouts are `book`, `sheet` and `report`; since v0.7.0 they also include
`editor` for an A4 annotation copy, and v0.7.4 adds `document` for neutral A4 text.
The latter retains authored headings, puts entered title/author in metadata only
and adds no title page, byline, header/footer, line numbers or analysis.
The token belongs to the selected
manuscript context and must be passed unchanged; stale context is rejected
instead of exporting another project's manuscript. The response is binary
`application/pdf` with an attachment filename, not a JSON record envelope.
The rendered `#manuscript-pdf-form` supplies the token in `data-project-token`.
It identifies selected server metadata, not manuscript contents; generation
reads the selected file when requested rather than retaining the rendered text.
Generation uses the shared CLI composer,
creates no server export files and mutates no manuscript or research archive.
Invalid inputs or an unavailable/unrenderable manuscript return HTTP 400;
changed selected context returns HTTP 409. Successful downloads use
`<manuscript-slug>-<layout>.pdf` as the attachment filename. The token binds
selection metadata; file edits alone do not create a content-version lock.

**Opening samples (development build).** For `sheet` only, add both
`"sample_pages": 10` and `"source_sha256": "<displayed source digest>"`.
Read the digest from the same view as the project token. A mismatch at
read time returns 409. This check applies to samples only. The count must
be a positive integer below the full sheet count. A request that would
export the whole manuscript returns 400 with code `sample_too_long`.
The attachment is `manuscript-sample-10.pdf`. Check the retained title and
text for identifying details before sharing.

**Local submissions (development build).** Check `capabilities.submission`
on `GET /api`. Every `POST /api/submission` requires the current
`project_token` from the PDF form and one `action`. Requests are local.
Preparation requires explicit permission to retain the PDFs and recipient
details. The endpoint never sends mail or infers delivery.

| Action | Additional fields | Result |
| --- | --- | --- |
| `prepare` | `source_sha256` from the displayed manuscript, `requirements`, `synopsis`, optional `bio` | `ok` and the stored `id` |
| `history` | None | `ok`, `entries` and `more`. Up to 50 entries, each with `id`, `prepared` (UTC), `requirements`, `source_sha256`, `project_token`, `sample_sha256` and nullable `synopsis_sha256`. Included bios add `bio_sha256` |
| `download` | `id` and `part` (`sample`, `synopsis` or `bio`) | Verified PDF attachment from the retained entry |
| `activity` | `id` and optionally either `event` or `remove` | `ok` and `events` with an ID per event |
| `proof_tasks` | `review` | `ok`, `receipt_id` and a `tasks` object of boolean values |
| `proof_summary` | `source_sha256` | `ok`, `print` and `digital`. Each edition has a distinct current `pairs` count and an `other_context` boolean |
| `proof_compare` | `proof` | `ok` and `match` with the comparison described below |
| `proof_lookup` | `proof` | `ok` and `found` for the current project, revision and ordered file pair |
| `proof_save` | `proof` | Idempotent local author confirmation, returns `ok` and `found` |

For `proof_tasks`, send `review.kind` and `review.source_sha256`. Include
`review.proof` for an exact pair when several pairs match that context.
Reading requires a saved review. Only with explicit author intent, include
`review.change` with the returned `receipt_id`, a `task` key and boolean
`done` to change one flag. The keys are `listing`, `promotion` and either
`availability` for print or `sample` for digital. Flags are local reminders
and convey no authority to send, publish or contact a shop.

Summary and comparison check up to 10,000 receipts for the selected manuscript
and fail on corruption or overflow. They never write. Comparison prioritizes
`exact` for the current ordered pair, then `other_context` for the same pair
under different settings or revision. Otherwise `mixed` means both files
occur in separate current pairs. `book_only`, `cover_only` and `none` describe
the remaining current matches. No file fingerprints are returned.

For actions requiring `proof`, supply `kind` (`print` or `digital`), `source_sha256`,
`book_sha256` and `cover_sha256` inside `proof`. Use lowercase SHA-256 hex.
Send only digests for distinct files. A stale revision returns 409. The
server verifies the manuscript revision and trusts the caller’s file digests.
Save only after explicit author confirmation. A match records past review
and never implies distribution or approval by a provider.

The workspace embeds saved PDFs with `GET /api/submission-preview`.
Supply the current `project_token`, the receipt `id` and one `part` (`sample`,
`synopsis` or `bio`) as query parameters. This read-only route checks the same
project and file fingerprints as the download and returns the same PDF
bytes with inline disposition, same-origin framing and no caching.
The receipt and correspondence are never included in the PDF.

With only an ID, activity is read-only. An event contains `kind` (`sent`,
`reply` or `follow_up`), `day` (YYYY-MM-DD) and `note` (up to 1,000 characters).
Only follow-ups allow future dates. Identical events are stored once. Supply
the event ID as `remove` to delete one note. Require explicit permission for
each change. Optional requirement fields are `source` (up to 1,000 characters
of plain text) and `checked_on` (YYYY-MM-DD through today or null).

The requirements object contains `recipient` (1–160 characters), `pages`
(positive integer below the complete sheet count), `instructions` (up to
2,000 characters) and `synopsis_required` (boolean). Supply `synopsis` as
nonblank manuscript text up to 100,000 characters or null when optional.
Optional `requested_pages` (positive integer or null) records a preference.
If `exact_pages` is true, the requested count must be present and match
`pages`. History omits these fields when no count was requested. Supply
`bio` only with explicit permission for this recipient. Nonblank text up to
5,000 characters creates its own PDF. Omit the field or pass null to leave
it out. No file paths are accepted.
An unreadable receipt is listed with just `id` and `unavailable: true`.
Invalid requests and damaged document downloads fail with 400. A changed project or
source revision during preparation returns 409. Use the current project
token to read a prior entry even when the stored token differs.

- `GET /api/project-paths?path=<URL-encoded path>`: read-only browsing on the server computer. Omit `path` for the server user's home; a supported manuscript file lists its parent. Returns `{ok, path, parent, project, entries: [{name, path, kind, project?}], truncated}`, where `kind` is `directory` or `manuscript`. `project` on the listed folder is a minimal probe (`detected`, `config`, `research`, `title`, `language`, `manuscript`, `manuscripts`); directories additionally carry a boolean `project` marker so the chooser can badge known project folders. Reading the probe never changes the folder. Listings exclude hidden names, include at most 200 entries, and do not change the workspace. Use a typed path when a large listing is truncated. Host and Origin checks apply.
- `POST /api/project-create`: `{"title": "...", "language": "de", "author_name": "...", "template": "three_act", "init_research": true}`. **0.8.0 behavior:** a supplied `language` must be a supported concrete code, including `generic`, but excluding `auto`; invalid values return HTTP 400 before any write instead of silently becoming English. If omitted, the server's current concrete language is used; an `auto` session requires an explicit choice. Optional `author_name` is validated with the shared author rules (single line, at most 500 characters, 400 on failure before any write) and is written into a newly created `lixity.toml`; an existing project config is never overwritten.
  Configuration or requested Research setup failures return `{ok:false,message}`
  with HTTP 400 for invalid setup or 500 for I/O failure, without `reload:true`.
  Created files remain at the reported destination and the prior workspace stays
  selected. Correct its configuration/archive, then use **Open Project** to
  continue; initialize Research if needed. A valid existing archive is reused.
- `POST /api/project-open`: `{"path": "/path/to/project/or/manuscript.md"}`; selects the existing archive, including a research-only folder. The response's `manuscript` is `null` when no manuscript exists.
  Path errors from this route and `/api/project-paths` can include a `code`
  such as `path-missing`, `path-unreadable`, `invalid-project-path`, or
  `unsupported-manuscript-type` alongside the diagnostic `message`. A folder
  that requires an explicit manuscript selection returns `ambiguous-manuscript`
  from `project-open`. A folder without a manuscript or research archive can
  return `manuscript-missing`. A missing file at the configured manuscript path
  returns `configured-manuscript-missing`.
  Custom/startup titles remain only for the same workspace. A
  different workspace uses its configuration/shared manuscript title resolution
  for the header and NDA defaults. New project views use the selected root's
  language and thresholds. Launch overrides apply to the startup view.
- `POST /api/load`: `{"name": "manuscript.md", "content": "..."}`; legacy upload into `exports/manuscripts/`, not an existing-project opener. An existing saved filename returns HTTP 409 without replacing its bytes or switching the active manuscript.
- `POST /api/settings`: `{"language": "en", "z_mild": 2.5, "z_strong": 3.5, "fdr_q": 0.05}`.
  Project metadata and analysis detail limits use the `native_settings.persisted_keys`
  list from configuration discovery and save to the selected root's `lixity.toml`.
  Language and editorial highlight thresholds are session-only by default.
  Optional `author_name` needs
  an active project and single-line text up to 500 characters (empty clears).
  Publication uses the [shared field contract](USAGE.md#publication-settings).
  Numeric fields use JSON numbers; integer fields reject fractions and booleans.
  The shared threshold policy owns bounds/cross-field validation; see the
  installed configuration metadata. Unposted threshold fields retain active values.
  The workspace supplies the opaque `project_token` from `#settings-form` for
  project writes. `dialogue_paragraph_share` uses a ratio from 0 (exclusive)
  to 1 (inclusive), which the browser presents as a percentage.
  Any supplied token must match the selected root, source and both root configs;
  missing/stale required tokens return HTTP 409 with `code: "stale-context"`.
  An unsupported language returns HTTP 400 with `code: "invalid-language"`.
  A voice profile still referenced by a saved passage direction returns
  HTTP 400 with `code: "voice-profile-in-use"`.
  Title/author and session-only
  threshold requests remain accepted without one; the native UI sends it for
  active contexts. The server validates and renders before committing settings
  and publishing session/cache state. Failures return HTTP 400 without that
  publication. Success returns `{ok, message, reload, project_token}`.
  A `terms` save can supply `expected_source_sha256` to reject a manuscript
  that changed since the occurrence preview (409).
  The metric reference at `/w/<id>/guides/metrics/<language>.html` explains the
  corpus limits shown in that workspace's dashboard. The unscoped public
  reference uses defaults.
- `POST /api/marker-add`: `{"kind": "todo", "line": 42, "note": "Check dialogue continuity"}`
- `POST /api/marker-resolve`: `{"id": "m-abcd1234"}` (marks it done; the line stays)
- `POST /api/marker-reopen`: `{"id": "m-abcd1234"}`
- `POST /api/marker-remove`: `{"id": "m-abcd1234"}` (deletes the line; later line anchors shift)
- `POST /api/marker-remove-done`: `{}` (explicit cleanup of every completed marker)
  The workbench sends `project_token` and `expected_source_sha256` for both
  removals. When supplied, they must match the selected manuscript context
  and the exact source bytes. Stale values return HTTP 409 with
  `code: "stale-context"` before the file changes.
- `POST /api/excerpt`: `{"project_token": "…", "expected_source_sha256": "…",
  "selection": {"kind": "paragraph", "paragraph": 3},
  "options": {"context": 1, "marks": ["markers"], "format": "json"}}`.
  Returns the [`lixity-excerpt/1`](AGENTS.md#37-excerpt-contract-lixity-excerpt1)
  envelope, or the rendered `text`/`markdown`/`html` body with its content type.
  A stale selection is HTTP 409 with its stable code; missing optional marks
  stay in `availability` with HTTP 200.

**Since v0.6.0:** `save_analysis_defaults: true` also saves posted
language/threshold fields through that same transaction. Omitted or false keeps
session-only behavior. The value must be a JSON boolean (HTTP 400 otherwise);
true requires an explicit project and current `project_token` (HTTP 409 if
missing/stale). Unposted project defaults remain unchanged. See
[settings usage](USAGE.md#configuration-corpusconfig) and discovery's
`native_settings.optional_persistence` for the supported keys.

**Unreleased.** With the current `project_token`, `POST /api/settings`
accepts `starter_preset` for one language. For example,
`{"starter_preset":{"de":["Ich","Wir"]}}` sets literal opening words.
An empty list disables matching. A boolean chooses singular only (false)
or includes plural (true) and cannot overwrite a custom list.

**Unreleased.** `POST /api/settings` accepts `frequent_word_exclusions`
with the current `project_token`. Send the complete mapping of analysis
languages to arrays of literal words, including any other editions to retain.
For example, `{"de":["Mara"],"en":[]}` clears English exclusions and hides
Mara from the German [frequent word list](USAGE.md#lixity-motifs).

**Settings addition since v0.5.0:** `POST /api/settings` accepts optional
`register_profiles` and `chapter_registers` using the [chapter register
configuration](USAGE.md#chapter-register-settings). Either field
requires the current `project_token`. Both are validated as one candidate
against the selected manuscript and saved by the existing prepared transaction;
unposted register fields retain their current project values. Names and chapter
assignments are explicit project data, never inherited from ancestor/user
configuration. The native editor submits both fields together and preserves
newer draft rows if an earlier save completes.

Marker read/encoding/write failures return
HTTP 500 with `{ok: false, message}`. A failed staged write preserves the
manuscript and does not run a successful dashboard refresh.

## Research routes

- `POST /api/research-ingest`: `{"file": "...", "allow_retention": true, "title": "..."}`
- `POST /api/research-search`: `{"query": "...", "limit": 10}`
- `POST /api/research-dossier`: `{"title": "...", "body": "...", "evidence_ids": [...]}`; since v0.7.0 it also accepts `geography` as a supported GeoJSON FeatureCollection or `null`.
- `POST /api/research-compare`: `{"source_id": "...", "manuscript": "..."}`
- `POST /api/research-init`: `{"title": "...", "language": "en"}`
- `POST /api/research-claim-add`: `{"title": "...", "statement": "...", "confidence": "hypothetical", "dossier_id": "..."}`
- `POST /api/research-evidence-link`: `{"claim_id": "...", "passage_id": "...", "relation": "supports", "rationale": "..."}`
- `POST /api/research-decision-add`: `{"title": "...", "rationale": "...", "claim_id": "...", "dossier_ids": ["..."], "deviation_from_fact": false}`. Dossier IDs are optional strings in a list; new links pin their current revisions.
- `GET /api/research/status`: initialization state, selected project root,
  record counts and catalogue listings. With `?view=summary`, the response keeps
  project identity, counts and OCR status and omits the listings. The summary
  verifies records needed by those counts. Use the detailed view or archive
  audit for integrity checks beyond that scope.
- `GET /api/research/sources` and `GET /api/research/dossiers`: lists; add `?id=...` for details.
- `GET /api/research/manuscript-review`: current manuscript-link evidence and
  passage context from the selected manuscript and one verified archive
  snapshot. The handler checks both selection tokens before and after the
  read. It validates the records needed by the review. The archive audit
  remains the full integrity check.
- `GET /api/research/manuscript-terms`: configured occurrences in the open
  project. Each occurrence includes an `exclusion` anchor for a profile preview.
  A repeated paragraph also binds the anchor to this exact manuscript version.
  Supply at most one of `?term=...` and `?dossier_id=...`. The dossier
  response echoes `dossier_id` and returns that dossier's linked term profiles,
  including overlap evidence on their occurrences. Current dossier details
  expose `linked_terms_state` as `available`, `none` or `unavailable` where the
  active manuscript is in scope. `unavailable` means configuration failed to load.
- `POST /api/research-term-profile-preview`: preview one unsaved term profile
  with `research_token`, `project_token`, `term` and `profile`. The
  `research-term-profile-preview/1` response reports added, removed and retained
  matches and ambiguity counts on one manuscript snapshot. Each group shows up
  to 100 matches and its full count. This action writes no settings or records.
- `GET /api/research/claims`: the [`research-claims-local/2` list](AGENTS.md#51-research-api-lixityresearchapi)
  includes coherent `project_id` and `snapshot` regardless of token use.
  `?claim_id=...` returns linked evidence and citations.
- `GET /api/research/decisions`: author decision list.
- `GET /api/research/matrix?format=json|md|csv`: decision-matrix export.
- `GET /api/research/ocr-status`: configured OCR worker state; `?probe=1` adds a live test.
- `GET /api/research/zotero-status`: local Zotero bridge readiness.

For claim creation, omitted `confidence` defaults to `hypothetical`; accepted
values are `hypothetical|evidenced|disputed`. For evidence creation, omitted
`relation` defaults to `supports`; accepted values are
`supports|contradicts|qualifies|contextualizes`. Supplied strings are trimmed and
case-normalized. Empty, unknown, null or non-string values return HTTP 400 without
an archive write; omission alone receives a default.

- `GET /api/research/timeline?dossier_id=...&mode=calendar|story|reading`:
  current claim chronology, with optional dossier and mode. Calendar remains
  the default and returns `research-timeline-local/1`. Story and reading
  return `research-timeline-local/2`. Story uses authored `precedes` links
  and surfaces links with stale revisions. Reading checks the manuscript
  already selected in the workspace.
- `GET /api/research/dossier-pdf?id=...&revision=...&research_token=...`
  downloads an A4 PDF for one exact saved dossier version from the selected
  local research workspace. The response is an `application/pdf` attachment
  with `Cache-Control: no-store`. It contains saved body text, tables and
  geography descriptions, section bookmarks and pinned quotations. Repeated
  copies of the same generated character report are presented once. The
  download is composed in memory and creates no archive revisions or output
  files. An unavailable revision returns HTTP 404. A changed project returns HTTP 409
  with `code: stale-context`. A closed workspace can return HTTP 410.
- `GET /api/research/manuscript-dossier-drafts?kind=all|character|scene|location&language=...`:
  read-only deterministic character, scene and location dossier drafts
  (`manuscript-dossier-drafts/1`) derived from the loaded manuscript.
  Drafts covered by existing dossiers are excluded by default and counted in
  `skipped_existing`. Use `include_existing=1` to preview all suggestions.
  In an initialized archive the response includes `project_id`. Each file-based
  draft includes `preview_sha256` for its exact text, source and project settings.
  The native routes use the selected manuscript workspace for those settings.
  A combined request can return an `unavailable` map with `scene` or `location`
  settings errors alongside the available drafts. An explicit request for the
  affected kind fails with its settings error.
  Scene evidence uses `scene_scope: register|scene|chapter` and marks
  size-limited extracts with `excerpt_limited: true`. Character and place
  evidence includes `basis: configured|inferred`. Their `first_hit` and
  optional place `last_hit` carry chapter number, title, inclusive chapter-body
  `line` and `end_line`, and a literal or shortened `quote`. Inferred places
  include `reason_hit` for the directional cue and `qualifying_mentions` for
  the matches near place cues. This count is distinct from the total name
  count. Character hints include `includes_passages` for the proposed saved
  text. The `first_hit` may still carry the evidence shown only in preview.
  With `include_existing=1`, covered proposals carry `already_covered: true`.
  A covered character proposal carries `existing_dossier` when it can be linked
  to exactly one current generated dossier. Its `id`, `title`, `revision`,
  `project_id` and `snapshot` identify that accepted dossier read. The editor
  reads the selected character's full current analysis for a separate revision.
- `GET /api/research/dossier-character?id=...&research_token=...` reads the selected manuscript
  for a current dossier whose first revision was generated from a character
  suggestion. Native dossier and revision reads may include `display_body`
  for presentation. `body` and `record.body` retain the exact saved Markdown
  for editing and reconciliation. Native current dossier details advertise
  `character_analysis_available` when this reading is available. The read
  returns `dossier-character-local/1` with count, chapter distribution,
  available dialogue and declared viewpoint information, and a page of full
  matching prose paragraphs. A chapter with no matches has a count of zero.
  `context_sentences` gives the configured context target per side.
  `longest_gap_chapters` gives the inclusive first and last chapter numbers
  of the longest internal run without name matches, or null.
  Each passage carries its chapter-body line range and name match offsets in
  Unicode code points in `text`. The plain-text `context_before` and
  `context_after` fields contain nearby sentences outside the matching
  passage, when available. Presence counts refer to `matches` in `text`.
  A passage mapped to a displayed paragraph includes `reader_anchor` with its
  manuscript `start_line`, `end_line` and `paragraph_sha256`. Resolve it against
  the response's `source_sha256` and the displayed paragraph identity before
  opening the paragraph. Passages without a verified reader target omit it.
  The optional `chapter` limits passages to that
  chapter. To continue a page, repeat that selection and send `next_offset`
  as `offset` together with `analysis_sha256`. Changed manuscript content or
  analysis settings invalidate continuation. This read writes no archive
  records and is outside the read-only site export.
  To review a report for that exact current generated dossier, send
  `format=markdown` without chapter or pagination parameters. The response
  includes the complete Markdown `body`, aggregate counts, `analysis_sha256`,
  `max_body_chars`, `includes_passages` and the exact `existing_dossier`
  revision and snapshot for review. Add `prepare=1` to receive the proposed full `staged_body` that can
  replace verified, unedited generated text. No matches or an oversized body
  return a specific error. Saving the combined text uses the normal optimistic
  dossier revision request with the returned revision and snapshot.
- `POST /api/research-dossier-from-manuscript`: explicitly create one saved
  dossier from a manuscript draft. For native confirmation send `draft_id`,
  `preview_sha256` and the normal research context fields. Changed inputs or
  an already covered proposal return HTTP 409 with `code: "stale-draft"`.
  `language` and `actor` are optional. Omitted `manuscript` uses the loaded
  file. The direct creation form without a draft ID selects the first
  uncovered proposal matching `kind`. Explicit IDs from older previews
  resolve only when they identify one candidate.
- `GET /api/research/claim-relations?claim_id=...&include_retracted=true`:
  saved claim relations. Both filters are optional. Set
  `include_retracted=true` to see retracted links.
- `POST /api/research-claim-relation`: requires `project_id`, `research_token`,
  `expected_snapshot`, `from_claim_id`, `to_claim_id`, `from_claim_revision` and
  `to_claim_revision`. Optional fields are `relation`
  (`causes|results_in|precedes`), `rationale` and `actor`. It writes one
  authored claim relation. Invalid inputs return HTTP 400. A changed
  selection, project or snapshot returns HTTP 409.

The native `#research-manager` supplies `data-research-token`, an opaque token
derived from the selected resolved research root. It also works for research-only
projects and distinguishes restored copies sharing an archive project ID.
Pass it unchanged. `render_dashboard(..., research_context_token="")` accepts
this optional renderer metadata; standalone renderers have no native selection
token. Research GETs can include `research_token`; all research POSTs
can include it in their bodies to bind the selected root under the server state
lock. New claim relation writes, relation revisions and revision-batch
application require that token.

Evidence POST additionally accepts `project_id`, `expected_snapshot` and
`expected_claim_revision` as explicit guards. A stale guarded choice returns
409 without creating a link; invalid/unavailable evidence returns 400. Search
and read operations retain their own versioned envelopes. Tokens bind the root
selection; snapshot and revision guards bind the accepted archive context.

`GET /api/research/dossiers` also accepts optional
`project_token`, using the opaque selected-manuscript metadata token used for website exports. The companion reader supplies it to bind reads to the shown manuscript.
Invalid tokens return HTTP 400 and changed selected context returns HTTP 409.
Calls without the parameter retain their existing behavior and JSON envelope.

Dossier detail GET additionally accepts `section=Heading` and positive `revision=N`
for a bounded exact-version read. Full/section/summary reads include `project_id`,
`images` and canonical `editable_sections`. Since v0.7.6, reads also
include a separate `media` array for PDF/MP4/WebM; `images` remains PNG/JPEG only.
Both resolver arrays identify exact
source/version pins with `available|withdrawn|purged|missing` status; unavailable
entries have no image URL. Historical reads resolve the pinned image version,
not the latest source. Record/history dossier envelopes include both arrays.
Summaries resolve those references from the entire selected body,
not only its display excerpt. Python `list_dossier_images(project,
dossier_id=None, limit=100, offset=0, missing_provenance=False)` and CLI `research dossier-images` return
`research-dossier-images-local/1`: `project_id`, `snapshot`, `images`, `total`,
`offset`, `limit`, `has_more`. Entries identify current active dossier/revision,
nearest heading, exact marker/codepoint offsets and retained source/version,
context, SHA-256 and availability; ordinary destinations are `unretained`.
Counts are occurrences, not unique blobs. The limit is a strict integer 1–200;
offset is a nonnegative strict integer. No file, URL or source bytes are read.
See the [image inventory and replacement workflow](research/USAGE.md#keep-a-visual-reference-in-a-dossier).

Selected dossier reads additionally report
`section_level` (1–6 for an actual ATX heading, null for an implicit preamble).
Human section reads preserve that level. CLI `--section HEADING --format text
--body-only` emits only the selected `content` as UTF-8, without a display wrapper,
selected heading or appended newline. Existing surrounding CR/LF trimming and
descendant headings are retained. Use an actual unique `editable_sections` target
for section updates; explicit `--preamble` reads/edits the prefix before the first actual heading. Redirect source
containing terminal controls or Unicode formatting to a file; raw unsafe terminal
output is refused. See the [section roundtrip](research/USAGE.md#work-on-one-dossier-section).

Local image endpoints:

- `POST /api/research-image-ingest`: `{project_id, filename, content_base64,
  allow_retention: true, expected_snapshot?, source_id?, title?, context?, origin_url?}`.
- `POST /api/research-dossier-image`: additionally requires `dossier_id`,
  `expected_snapshot`, `expected_revision`; optional `alt`, `caption`, `section`,
  `reason`, `change_kind`. Capture and dossier revision are one commit. It returns
  the existing record envelope plus `capture` metadata, never the uploaded bytes.
- `GET /api/research/image?project_id=...&source_id=...&version_id=...`: exact retained
  PNG/JPEG bytes after identity, media, hash and size checks. No arbitrary path or
  remote URL is accepted. Host/Origin/fetch-site checks and no-store, nosniff and
  same-origin resource headers apply.

CLI/Python attachment uses the same atomic API. See the [image workflow](research/USAGE.md#keep-a-visual-reference-in-a-dossier)
for reviewed snapshot/revision tokens, context and local-file examples.

Image POST bodies use 32 MiB; the media POST bodies below use 72 MiB.
Other JSON bodies remain limited to 5 MiB.
Raw images are limited to 16 MiB / 64 million pixels. Permission must be the JSON
boolean `true`; source notes/URLs have 2,000-character bounds, alternative text
1,000 and captions 10,000. Structural/header checks are not full pixel decoding.
Images contain no passages and cannot enter textual analysis/compare. No raster
ingest path automatically retries an external conflict. Version-purge identity
metadata uses `research-local/2` Tombstones; 2.0.0 readers reject those records.
Existing v1 bytes stay unchanged. See [image workflow and limits](research/USAGE.md#keep-a-visual-reference-in-a-dossier).

**Since v0.7.6, local document/video endpoints:**

- `POST /api/research-media-ingest` and `POST /api/research-dossier-media` reuse
  the corresponding image payload and atomic transaction. They also accept
  PDF/MP4/WebM up to 50 MiB. They retain files without text extraction.
- `GET /api/research/media?project_id=...&source_id=...&version_id=...` reads the
  exact retained PDF/video. Same-origin, identity, hash and bounded-container
  checks apply. Single byte ranges return 206; malformed, multiple and
  unsatisfiable ranges return 416. PDFs use attachment disposition and a
  sandbox response policy; no arbitrary path or URL is accepted.
- `capabilities.research_media` advertises the registered native write routes.
  Python equivalents are `ingest_media`, `attach_dossier_media` and `read_media`.

Video and retained-only PDF `SourceVersion` records use `research-local/9`; manifests opt into
`research-manifest-local/9` without rewriting older records. Earlier clients
reject archives using this new version. PDF/video pins use `lixity:media/...`
with the same exact UUID identities as image pins. See the
[media workflow and compatibility limits](research/USAGE.md#retain-a-pdf-or-video-in-a-dossier).

## Confidentiality-agreement generation

- `POST /api/nda-draft` accepts `{name, address?, project_name, date, place,
  format: "pdf" | "text"}`. Send `date` as a `YYYY-MM-DD` calendar date.
- The response is binary `application/pdf` or UTF-8 `text/plain`, with an
  attachment name `nda.pdf` or `nda.txt`; it is not a JSON record envelope.
- The native server advertises `nda-draft`, including in an empty workspace.
  An embedding host must advertise this action explicitly. For HTML rendering,
  `nda_project_name` supplies a real project name; its default is empty so a
  placeholder display title cannot become an agreement field.
- Generation creates no server files, recipient identifiers or registry state.
  The five personal/document fields and the returned text are not diagnostic
  log data. Obtain explicit authorization before generating an agreement.
- Python clients use `lixity.nda.draft_document(...)`, which returns an immutable
  `NdaDraft` with `title`, `text`, `language` and `pdf()` returning bytes.
- Document selection is `nda.language`, resolved server/project language,
  project `language`, then `en`. Only the seven explicit supported codes are
  accepted. [Local template rules and literal fields](USAGE.md#project-nda-configuration-nda)
  also apply to this route. Template validation errors return HTTP 400.
- Native PDF encoding is Windows-1252; download the UTF-8 text for local rendering
  of a broader character repertoire. The friendly localized models in
  `nda_templates.py` are editable agreements, not a legal certification. User-facing
  titles use “Confidentiality agreement”; the technical route and `NdaDraft` type
  keep their existing names. Generating a file does not record consent or signatures.

## Revision and editorial review routes

The server also provides `GET /api/research/decision-impact?id=...` and
`GET /api/research/review`, returning `research-decision-impact-local/1` and
`research-editorial-review-local/1`. These use explicit links, dates and pins,
not semantic inference. Python equivalents are `decision_impact(project, id)`
and `editorial_review(project)`.

`POST /api/research-decision-acknowledge` accepts `{decision_id, dossier_id,
expected_snapshot, expected_decision_revision, expected_dossier_revision,
status, note?}`, with `status: applied|review_needed`. It appends an explicit
author event and returns `research-decision-acknowledgement-local/1`. Both exact
versions and the snapshot are mandatory; stale inputs return 409 and write none.
The pair must be structurally associated. This is an author's assessment, not
verified manuscript incorporation; old pins/withdrawal warnings remain.
The first event uses `research-local/5` and `research-manifest-local/5`; older
readers reject upgraded snapshots. Earlier record bytes remain unchanged.
CLI equivalents are `research mark-applied` and `research reopen`, with the same
snapshot/version tokens. Python uses `research.api.acknowledge_decision`.

`POST /api/research-record-prepare` accepts `{kind, id, base_revision, changes,
resolutions?}` and returns `research-revision-preview-local/1` with current
tokens, merged changes and unresolved conflicts. Resolution values are
`current|mine`; associations and revision pins form one comparison field.
It never writes. Save through the existing strict revise route.
For a dossier section, additionally send `section` and only `changes: {body:
"selected section content"}`. This uses `prepare_dossier_section`; conflicts
contain bounded section values and the prepared changes contain the full merged
current body. Unrelated current sections survive. Save through the same strict
revision route with its returned tokens; another intervening write still fails.
Prepared decision list changes include `dossier_revisions: {ID: revision}` for
the selected existing dossiers. Preserve these pins when submitting the preview.

Python `revise_record(..., expected_snapshot=None)` mirrors the CLI
convenience path: the backend checks the reviewed revision, requires explicit pins
for changed associations and commits against that same read; the strict HTTP
route keeps requiring an explicit snapshot. Claim revisions add the same
`warnings` list as claim creation.

Python `prepare_record_revisions(project, operations)` returns a read-only
`research-revision-batch-local/1` preview. Each operation supplies
`kind/id/expected_revision/changes/change_kind/reason`.
`apply_record_revisions(project, operations, expected_snapshot=...)` validates
all operations before one commit; errors and races accept none. Since v0.7.2,
normalized unchanged members retain their prior revision; only changed members
are published. It returns
record references, without duplicating full dossier bodies/citation graphs.
Duplicate IDs and references to future revisions inside the same batch are
rejected. See [research workflows](research/USAGE.md#research-workflows).
v0.7.1 accepts the full ready preparation envelope as well as a raw list in
both Python batch functions. A versioned envelope must match the selected project
and reviewed snapshot; replacing its guard with a newer snapshot cannot rebase it.

HTTP equivalents are `POST /api/research-revision-batch-prepare` with
`{operations}` and `POST /api/research-revision-batch-apply` with
`{operations, expected_snapshot}`. They return the same versioned envelope.

- `GET /api/research/record?kind=dossier&id=...&revision=1`: inspect a pinned revision; omit `revision` for the current record. Other kinds are `claim`, `evidence_link`, `decision`, `claim_relation` and `manuscript_claim_link`.
  An unpinned generated character dossier can expose `character_analysis_available: true`
  in a local view with a loaded manuscript. The update still requires an exact
  matching proposal from `manuscript-dossier-drafts`.
- `GET /api/research/history?kind=dossier&id=...`: revision metadata, newest first.
- `POST /api/research-record-revise`: `{kind, id, changes, expected_snapshot, expected_revision, change_kind, reason}`. `change_kind` is `correction` or `supersession`; reason is required. HTTP 409 means the draft's snapshot/revision is stale; reload explicitly before deciding what to save. HTTP 400 means invalid fields; immutable/unknown fields are rejected.

Since v0.7.2, an authored save whose fully validated, normalized content equals
the current record returns that exact prior revision and snapshot. Required
revision metadata, editable-field and association validation still apply; stale
revision/snapshot guards and the writer-locked concurrent HEAD check still run.
A successful no-op leaves archive bytes, HEAD and the rebuildable SQLite index
unchanged. This also applies to section saves and batch members; decision
acknowledgements remain append-only events. No response or archive schema changes.

Python equivalents are `research_api.get_record`, `record_history` and
`revise_record`. Read/revise returns `research-record-local/1` with `project_id`,
`snapshot`, `kind`, `record_id`, `record`, `latest_revision`, `is_latest`, `citations`, `citation_scope`,
`source_updates` and `reference_updates`. `citation_scope` is `pinned_passages`
for dossiers and evidence links, or `current_links_to_pinned_claim_revision` for
claims and decisions. The latter citations include `evidence_link_id`,
`evidence_link_revision`, `claim_revision` and the authored `evidence_relation`;
they do not reconstruct a historical archive snapshot. `reference_updates` reports newer revisions of an associated
claim or dossier without changing its pin.
For `claim_relation`, `citation_scope` is `pinned_claim_revisions` and the view
adds `from_claim`, `to_claim` and `review_needed`; it does not fabricate a source
citation. Use `from_claim_revision`/`to_claim_revision` for explicit repinning.

To repin explicitly, include `claim_revision` in evidence-link/decision changes
or `dossier_revision` in claim changes. An unchanged associated ID without an
explicit revision preserves its pin; a different ID without a revision selects
that target's latest revision. History returns `research-history-local/1`.
Revisions of dossiers, claims, evidence links and decisions use storage schema
`research-local/2`; snapshots containing them require
`research-manifest-local/2` or later. Causal relation revisions instead retain
their `research-local/6` contract and require a v6 manifest. Existing revision-1 files and pinned references
remain intact. Lixity 1.16.0 cannot read the resulting archive. See
[native editing and compatibility](research/USAGE.md#native-editing-and-history).

The standalone server renders one **Update analysis** action. Both
`POST /api/analyze` and `POST /api/rebuild` aliases remain available; embedding
hosts may advertise distinct supported actions. Its `POST /api/export`, `/api/sync`,
`/api/audit`, `/api/prune` and `/api/gdrive` return HTTP 501 with `ok: false`;
they do not create artifacts or report success. `render_dashboard` accepts
`enabled_actions` for embedding adapters to list the optional actions they
implement. `None` preserves the historical full control set for existing hosts;
adapters should supply their actual capabilities. Project, settings and research
controls are independent of that list.

**Since v0.7.2:** `research-manuscript-review` enables saved quote
review and highlights without association editing. Supply the selected
`manuscript_pdf_token`, `research_context_token` and `manuscript_source_sha256`.
The existing `research-manuscript-link` capability continues to enable both
review and editing. This capability does not make other project controls read-only.

Responses include `ok`; `message` is optional. Successful reads add the relevant
data envelope. Treat `ok: false` as unavailable data, not an empty archive.
Distinguish uninitialized status, empty lists and load failures. Respect
citation `availability` and `error`; no marked deviation on a decision does
not certify factual accuracy. Research calls never authorize edits to prose.
