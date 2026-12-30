# Local research archive

[Documentation map](../README.md) · [Browser workspace](../WORKSPACE.md) ·
[Research overview and design history](README.md)

Keep selected text, PDF, PNG/JPEG and MP4/WebM in an explicit local project.
Dossiers collect notes and evidence, claims record assertions, and decisions
explain author choices. Saved versions and exact quotations are preserved.
Analyze text sources independently or compare them with a manuscript.
See [design history and proposals](README.md#design-history).

The current reader supports record/manifest v1–v10, independently of product,
response and physical storage versions. Reads preserve record encodings.
Older plaintext stores require [manifest migration](#migrate-manifest-storage).
Check [compatibility](#limits) before using another build.

[Reading website](../WORKSPACE.md#export-a-reading-website) in Project actions
and `lixity export-site` create static copies. Opt-in research includes authored
history and cited excerpts. Original files and full extraction text are a
separate choice. Restoration and revocable hosted access are outside this format.

Use `lixity research --help` for commands, `lixity research COMMAND --help` for
arguments and formats, `lixity about --section commands` for command metadata
and supported versions, and `lixity research schema` for entity JSON Schema.
See [interface discovery](../AGENTS.md#choose-the-interface) for app and MCP.

### Output destinations at a glance

These commands have different output objects; their options name that object.
Research human output uses English, while stored titles and content remain unchanged.

| Command | Destination option | What is written |
| --- | --- | --- |
| `research matrix`, `research compare` | `--output PATH` (optional) | Report file; otherwise stdout |
| `research canvas` | `--output PATH` (optional) | Visual JSON Canvas 1.0 of dossiers, claims, relations and decisions |
| `research extract-article` | `--output PATH` (optional) | Clean structured Markdown with metadata and research frontmatter |
| `research export` | `--output PATH` (required) | Restorable `.tar.gz` research archive |
| `research dossier ID --export-edit PATH` | `--export-edit PATH` | Non-overwriting editable Markdown draft |
| `research dossier ID --prepare --edit-file PATH` | `--output PATH` (optional) | Reviewed packet for `revise-batch`, not an accepted revision |
| `research zotero-export` | `--output DIR` (required) | New RIS/files/provenance directory |
| `research restore` | `--from ARCHIVE --to DIR` | Restored research project at the explicit target |

`--format` selects a report format where supported; it is not a destination.
Use `lixity research COMMAND --help` for exact formats and write guards. Main
analysis reports use [`-o` / `--output`](../USAGE.md#command-reference);
research commands above currently use their listed long options.

The implementation provides local captures, lexical search, exact citations,
versioned dossiers/claims/decisions, explicit manuscript associations, review,
OCR integration and verified backup/restore. It does not provide remote web
imports, embeddings/semantic search, automatic factual verification, prose
rewriting or automatic Zotero synchronization. Interface text supports seven
languages; research CLI help/errors are English. Labels do not translate sources
or extend language-specific linguistic validation.

Dossier collections with explicit reading order (`[dossier_collections]`) and
configured manuscript terms/props (`[terms]`) are stored in project configuration
(`lixity.toml` / `pyproject.toml`), keeping reading organization and lexical
candidate review separate from revising authored records or accepted pins;
see the [architecture boundary](../ARCHITECTURE.md#passage-research-presentation).
The workspace's [collection editor](../WORKSPACE.md#organizing-dossier-collections)
selects dossiers by title and orders them with move controls. Technical
identifiers remain read-only; unavailable memberships are preserved unless
explicitly removed. Collection edits do not revise authored dossier content.

In the local workspace, open a dossier and choose **Compare with Markdown file**. Select a UTF-8 file up to 4 MiB to compare its original contents with the displayed saved revision. The comparison runs in the browser, preserves line endings and shows a unified diff from archive to local file.

## Find a task

For a first session, follow [Try it](#try-it) or the illustrated
[research walkthrough](../guides/research-pdf.html). The table points to the
maintained procedure for each task; UI and CLI use the same project archive.

| Task | Procedure |
| --- | --- |
| Start a research project and retain a source | [Try it](#try-it), [capture provenance](#origin-url-and-capture-provenance) |
| Capture selected Zotero attachments | [Zotero Desktop bridge](#zotero-desktop-bridge), [literature acquisition](#literature-acquisition) |
| Import several files or resume an interruption | [Batch ingestion](#batch-ingestion-and-non-interactive-progress), [checkpoints](#continue-an-interrupted-source-import) |
| Search notes or choose a source quotation | [Current-record search](#search-current-authored-records), [citation selection](#choose-citations-by-keywords) |
| Read dossiers beside the manuscript or inspect history | [Reading workflow](#reading-and-cli-workflows), [entries and earlier versions](#read-entries-and-earlier-versions-without-losing-context) |
| Read current manuscript measurements in a dossier | [Live metric blocks](#live-manuscript-metrics-in-a-dossier) · [Manuscript-driven dossier drafts](#manuscript-driven-dossier-drafts) |
| Record an assertion, its evidence and an author decision | [Create the linked records](#record-a-claim-evidence-and-an-author-decision) |
| Associate a manuscript quotation with a claim | [Exact selection, retention and review](#associate-a-manuscript-quote-with-a-claim) |
| Review claim dates or cause/effect links | [Claim chronology](#claim-chronology-and-causeeffect-links) |
| Compare the order of events with the order in your draft | [Story order and manuscript order](#story-order-and-manuscript-order) |
| Check which claims in a dossier still need evidence or review | [Research gap reports](#research-gap-reports) |
| List the retained sources in batches | [Read reports in the terminal](#read-reports-in-the-terminal) |
| Track configured terms and props | [Terms and boundary policies](#configured-terms-props-and-boundary-policies) |
| Edit a record and handle a concurrent change | [Native editing](#native-editing-and-history), [guarded CLI update](#update-one-reviewed-record), [draft conflicts](#resolve-conflicting-drafts) |
| Edit a dossier body, section or opening text | [Markdown round trip](#edit-an-exported-markdown-dossier), [section editing](#work-on-one-dossier-section), [preamble](#edit-the-dossier-preamble-explicitly) |
| Download a saved dossier version | [Dossier PDF](#download-a-dossier-as-pdf) |
| Compare an ordinary Markdown copy with a dossier | [Read-only body comparison](#compare-a-markdown-reading-copy) |
| Attach visual references, documents or video | [Images](#keep-a-visual-reference-in-a-dossier), [PDF/video](#retain-a-pdf-or-video-in-a-dossier), [provenance corrections](#correct-retained-media-provenance-without-reattaching) |
| Describe places and journeys | [Dossier geography](#keep-places-and-journeys-in-a-dossier) |
| Review decisions and save related changes | [Decision review/change sets](#review-decisions-and-save-related-revisions-together), [applied assessments](#mark-a-decision-as-applied-to-a-reviewed-dossier) |
| Extract PDF text or diagnose a scan import | [PDF and OCR](#self-hosted-pdf-and-ocr-extraction), [local Tesseract](#use-local-ocr-without-a-worker-service) |
| Analyze a source or compare its vocabulary | [Source analysis](#analyze-a-retained-source), [manuscript comparison](#cross-corpus-comparison-and-evidence-grounding) |
| Export a claim/evidence report | [Matrix export](#claim-evidence-matrix-export), [terminal formats](#read-reports-in-the-terminal) |
| Back up, restore or convert an older store | [Choose what to back up](../PROJECT_BACKUP.md), [research backup](#export-and-restoration), [manifest migration](#migrate-manifest-storage) |
| Retire or permanently remove retained material | [Withdrawal and purge](#withdrawal-vs-purge) |
| Share a reading copy | [Reading website manual](../WORKSPACE.md#export-a-reading-website); this is separate from archive backup |
| Automate the archive | [Python entrypoint](#python-api), [API contracts](../AGENTS.md#51-research-api-lixityresearchapi), [data model](DATA_MODEL.md) |

In the browser's research search, enter words from a source or authored
record. If you enter several words, all must match. A zero-result message
names the searched record types. Try a name, place or distinctive word,
or broaden the search to all record types.

## Try it

Install using the [installation guide](../INSTALLATION.md#cli-current-release)
or a development checkout (`make install-dev`). SQLite must include FTS5;
PDF extraction has the [separate prerequisites](#native-pdfs-versus-scans).
Prepare authorized `notes.txt` and an authored `notes.md` before these commands;
the latter is dossier content, not a second source capture.

```sh
lixity research init --project ./novel --title "Novel research" --language en
lixity research ingest --project ./novel --file ./notes.txt --allow-retention --dry-run
lixity research ingest --project ./novel --file ./notes.txt --allow-retention
lixity research search --project ./novel "reading room"
lixity research cite --project ./novel --passage PASSAGE_ID
lixity research dossier --project ./novel --title "Reading room" --file ./notes.md --evidence PASSAGE_ID
lixity research audit --project ./novel
```

Replace `PASSAGE_ID` with a full returned ID. To continue in the browser, choose
**Open Project** and select the same `./novel` folder used with `--project`. See
[project onboarding](../ONBOARDING.md) for the existing-project and import paths.

A new dossier without `--language` inherits the explicit
research project's language. An explicit language overrides it. Manuscript
analysis settings do not silently replace the research language, and ordinary
body updates preserve an existing dossier's language. The Python API and native
dossier creation use the same default.

Search selects current captures. Older passage IDs still cite their retained
source version. A local browser capture or a CLI ingest without `--source-id`
creates a distinct source. Refreshing an identified source with unchanged bytes
and context is a no-op. Zotero captures use their structured external identity.

`--allow-retention` permits a local copy, not redistribution or factual acceptance.
Passages stay `unreviewed`; evidence relations and author-selected claim states
require human assessment. Decisions are separate authorial records. An unmarked
`deviation_from_fact` does not certify factual accuracy. Exit codes are `0`
success, `1` operational/integrity failure and `2` usage error. Failed audits emit
`ok: false` and exit `1`; other errors use stderr without source contents.

### Capture and use a source in the browser

1. In **Research → Sources**, choose **Add source**. Choose a local file or
   enter text. Confirm permission to keep a local copy, then choose **Save and
   index source**. Use **Capture from Zotero** for selected attachments.
2. Open **Search research** and read the passage you want to cite. **Add to
   dossier draft** adds its citation to the unsaved dossier form. Review the title,
   body and citation, then choose **Save dossier** to keep the authored record.
3. To cite the same passage for an existing claim, choose **Prepare
   evidence-link draft**. Review the claim and its relation to the passage,
   then choose **Link evidence** to save the association.

Browser capture sends text for text files and preserves file bytes for PDF
uploads. For a text file whose original bytes matter, use the CLI
`research ingest --file` workflow above.

## Research workflows

Use Zotero for source collection, bibliographic metadata, ordinary reading,
annotations and general notes. Lixity connects selected evidence to authored
claims, decisions, dossiers and manuscript quotations. Historical maps and
photographs remain source material; character journeys and their scene context
are authored project records.

The research view starts with dossiers. The saved
evidence area keeps Zotero selection and optional local import behind compact
disclosures. Revision previews, historical comparisons and explicit Markdown
editing reuse the existing archive. Dossier `--file` now reads an existing UTF-8
file; migrate literal text arguments to `--body`. Archives and citations are unchanged.
Zotero is optional: retained evidence and authorized local imports work without it.

**Workspace navigation in 0.8.1:** Dossiers, Claims & evidence, Timeline,
Decisions and Sources are the content tabs. **Search research** and **Review
links** open shared tools while retaining the selected content and unfinished
forms. Search includes retained passages and current authored records; exact
quoted versions stay distinct from the current full source. Source-specific
vocabulary comparison starts in that source's reader. See the
[workspace workflow](../WORKSPACE.md#research-in-context) for return
controls and the whole-project review entry.

### Record a claim, evidence and an author decision

In a dossier, open **Dossier actions** to prepare a claim or decision in its
existing form. Claims hold assertions or hypotheses; decisions record what you
choose to do with them. Source evidence and manuscript associations have separate
save actions. In the terminal, use the dossier ID from creation or listing and a
passage ID whose citation you have inspected:

```sh
lixity research claim --project ./novel --title "Reading-room opening" \
  --statement "The source places the opening at noon." --confidence hypothetical \
  --dossier-id DOSSIER_ID
lixity research link-evidence --project ./novel --claim-id CLAIM_ID \
  --passage-id PASSAGE_ID --relation supports --rationale "Reviewed source paragraph"
lixity research decision --project ./novel --title "Move the fictional opening" \
  --rationale "Open at dawn for this scene." --claim-id CLAIM_ID \
  --dossier-id DOSSIER_ID --deviation-from-fact
```

Replace `CLAIM_ID` with the created claim's ID before the next two commands.
In JSON, `research claim` returns the new ID as `.claim_id`. When creating
claims in a mixed `research revise-batch`, select their receipt entries with
`jq -r '.records[] | select(.kind == "claim") | .id'`.
Each command saves a distinct record; they are not one atomic transaction.
The evidence relation records your interpretation of the source, and the
confidence records your assessment. Neither verifies the assertion. A decision's
`--deviation-from-fact` records a declared author choice, not a machine finding.
Use [citation selection](#choose-citations-by-keywords) to find a passage,
[manuscript associations](#associate-a-manuscript-quote-with-a-claim) to connect
your prose and [guarded updates](#update-one-reviewed-record) for later changes.

<a id="reading-and-cli-workflows-since-v240"></a>
### Reading and CLI workflows

Dossier, claim and decision creation starts behind
labelled disclosures, so existing records remain visible first. Evidence
association and cause/effect entry use the same pattern. Click the heading again
to collapse a form; the long creation forms also offer **Collapse** beside Save.
Collapsing and changing research tabs keep the current unsaved fields in memory.
This is not persistent draft storage: reloads and project changes can discard them.
Saving remains a separate explicit action.

Escape inside a disclosure closes its innermost open level and returns keyboard
focus to that heading. Native select menus and dialogs retain their own keyboard
handling. In the manuscript companion, Escape closes an open disclosure before
closing the companion itself. Contextual actions such as **Add historical claim**
or using a retained passage open the corresponding form and focus its next field.
Independent forms stay independent; opening a dossier in the companion replaces
the currently displayed dossier without creating another pane.

Dossier catalogue excerpts are plain-text reading previews. Markdown styling and
fenced code are omitted from the preview only, including code blocks cut short by
the excerpt limit; the saved body and API excerpt remain unchanged. Open the
record for full text, diagrams and provenance. Disclosure arrows use a brief
state transition, disabled when the operating system requests reduced motion.

Existing-archive commands may omit `--project` only when the current directory
itself is a validated initialized research project. No parent directory,
environment, global configuration or last-opened browser project is consulted.
Explicit `--project` wins; `init` requires it and restores require `--to`.
Python/HTTP project selection remains explicit.

```sh
cd ./novel
lixity research sources --format text
lixity research search --query "reading room"
lixity research link PASSAGE_ID CLAIM_ID --relation contextualizes
```

Use returned IDs. The CLI also accepts complete bare UUIDv4 selectors and
canonicalizes them to `urn:uuid:…`. The API and stored identifiers use canonical IDs.
Grouped help and discovery expose command aliases, including `dossiers`, `claims`
and `decisions`, without separate command implementations.
`link` creates evidence; `link-evidence` also supports
inspection and revisions. In the source reader, selecting text within one
uniquely resolved retained paragraph prepares an evidence draft. Review its
quote and full paragraph context, choose a claim/relation and save separately.
The citation still identifies the whole paragraph, not a sentence-level selector.
Ambiguous or cross-paragraph selections fail; whole-passage actions remain
available for touch use. Preparing a draft writes nothing.

Loading a claim's empty evidence list offers **Link passage
evidence to claim**. It opens the existing form and selects the claim only if
the draft has none; existing passage, claim and rationale choices stay intact.
Use **Find source passage** to continue the research. A claim can exist without
evidence, so **Open claim** remains meaningful independently of its citations.
Failed evidence reads show retry, not an empty list. Read-only examples do not
offer an unavailable editing route; the public demo marks it as a local-app
preview with an installation link. Unchanged archive refreshes keep an opened
evidence panel. A changed archive or project clears it so you can reload the
current evidence.

Loaded claim evidence is grouped under the
collapsible **Source quotations** heading. Closing and reopening it keeps the
loaded quotations and unsaved fields without another read. Authored search
results use **View entry** to open the current record; **View
details** on a dossier card expands its inline detail instead.

Claim choices in decision creation also use the existing evidence/relation
picker labels: title, recorded period and version, with an ID only when
those still match. The label helps distinguish records; choosing it does not
create or update an association.

In **Manuscript**, **Dossier alongside** opens a chosen dossier in a read-only
companion. It starts closed with no automatic selection. Refresh explicitly for
the latest dossier. The companion and paragraph **Paragraph details** inspector are
alternative tools; the **Analysis** display is a separate choice. Reading changes
neither document, evidence links nor the statistical baseline. See
[reader controls](../WORKSPACE.md#reading-paragraphs) for display preferences,
keyboard access, navigation and the desktop split.

Exact saved manuscript associations appear as
neutral dotted marks and a book-icon **Research** control with an association
count. They stay distinct from metric colors and counted-text underlines, even
with Analysis Off. Use the control or paragraph menu by keyboard; clicking an
exact mark opens the same research context when no native selection is active.
An association means the author saved that connection, not that a source is true
or the passage is statistically unusual. Selection and reading create no records.
See the [shared annotation contract](../ARCHITECTURE.md#annotation-semantics-and-visual-identity).

To connect the manuscript to research, select a nonempty text range within one
paragraph and choose **Link selection to claim** (or Alt+L). The
selection toolbar offers the same action; the paragraph's **…**, right-click or
keyboard context menu also reaches it when the selection is valid. Choose an existing claim,
review the quotation and explicitly allow retention before saving. This creates
an association; it does not turn a manuscript statement into source evidence.
The claim's dossier and retained evidence remain separate authored records.

For the reverse route, open **Review** in Research and use the saved manuscript
associations. **Open claim** opens the association's pinned claim revision, with the latest revision separately available; **Go to manuscript
passage** switches to analysis, reveals the paragraph, clears incompatible passage
filters and focuses the linked text. The return action is offered only when the
current paragraph hash, line range and exact quotation match the resolved anchor.
Moved, adjusted, ambiguous or unavailable anchors remain review tasks, with no
silently inferred jump or re-pin. The manuscript's saved-associations disclosure
provides the same actions while reading.

For a first read-only journey in the interactive workspace, open a paragraph's saved
associations and choose **Open claim**. Read the linked claim version, follow a
linked dossier version, then inspect its cited source passage. The pinned version
is the record the association actually used; opening a newer version does not
replace that pin. Close the record viewer, then choose **Back to passage** to
return to the requesting manuscript text. When starting in Research's **Review**
view instead, **Go to manuscript passage** opens the saved quotation directly;
that route does not create a manuscript-origin return context.
The [public demo](../demo/report.html) includes saved associations for this route;
it cannot retain a new quote or source. To save your own association, use the
native project workflow below. Source capture separately requires permission to
retain the source bytes.

Claims' **Author review state** labels map to stored `hypothetical` (**Author
assumption**), `evidenced` (**With evidence**) and `disputed` (**Disputed**).
These are author assessments, not probabilities. `evidenced` does not require an
evidence link or verify a source.

### Associate a manuscript quote with a claim

In the continuous manuscript reader, select text within one profiled paragraph. Choose **Link selection to claim** from
the selection/context tools or paragraph action (or press `Alt+L`). Review the exact quote, choose a
current claim, explicitly permit local retention of the quote, then **Save association**.
Selection, choosing a claim and previewing the form write nothing. Saving creates
a distinct `manuscript_claim_link`, with an exact claim-revision pin and paragraph
anchor. It does not edit prose, import the manuscript as a research source, create
source evidence or establish factual support. This workflow requires an explicitly
selected manuscript inside the initialized research project and a compatible
native server; standalone HTML cannot save links.

Only the selected quote, project-relative source path, raw-source SHA-256,
paragraph SHA-256, source line range and Unicode-codepoint offsets are retained,
plus an optional note and ordinary record metadata. The archive stores no full
manuscript blob. Quotes are nonblank and limited to 10,000 codepoints; notes to
2,000 characters. Offsets refer to the displayed `ParagraphProfile.text`, with an
exclusive `end`, rather than UTF-8 bytes or JavaScript UTF-16 units. The paragraph
hash is SHA-256 of that displayed text encoded as UTF-8. This established anchor
projection removes supported emphasis markers, comments and footnote anchors;
link and inline-code syntax remain as text. Soft-wrapped lines are joined and
source line endings normalized, while the raw-source SHA-256 binds the original
bytes. `find-anchor` matches the query exactly, case-sensitively, without fuzzy
matching or Unicode normalization. Use `word` for `*word*`, but retain link/code
syntax present in the paragraph text. An explicit
`--query-format markdown` also accepts copied inline formatting: it applies the
same supported emphasis/comment/footnote-anchor cleanup and trims outer
whitespace before exact matching. The default remains `--query-format display`.
This is not a general Markdown renderer: links, backticks and internal line
structure remain; heading/list block markers are not removed. Headings are not
paragraph anchors, so `# Chapter One` cannot select a chapter heading.
The returned `quote`, offsets and paragraph hash always identify the actual
displayed text. Overlapping matches also count as ambiguous: `ana` occurs twice
in `banana`, including after explicit Markdown cleanup. Prose counting uses a separate projection
that excludes destinations, images and code. Cross-paragraph, ambiguous or stale
selections fail. Paths escaping the project, including through
symlinks, are rejected. Source bytes are checked again before publication; this
optimistic guard does not lock an external editor.

`find-anchor --quote` aliases `--query`; in
`reconcile-manuscript`, `--quote` aliases `--new-quote` and retains its explicit
replacement semantics and `--link-id` requirement. Original flags remain valid.
Saving an already active link for the same claim and exact manuscript occurrence
is rejected without a write. The check includes the project-relative source path,
paragraph hash, codepoint offsets and the exact quote. It follows an unchanged
paragraph across line shifts. Identical wording in a different paragraph or in
another manuscript remains independently linkable. A changed
whole-file digest alone does not authorize a duplicate. The existing link ID is
reported for review or revision; native HTTP returns `duplicate-link`, separately
from a stale archive. No existing duplicates are merged or retracted automatically.

Saved quotes mark only exact resolved anchors in the shared reader, in the same canonical manuscript DOM. Displaying analysis or an overview preserves
the same text and anchor model. Manuscript search still checks complete text.
Review resolves an unchanged paragraph by its hash and exact quote at the saved
character offsets. If it moved down because text was inserted earlier, the
current line range appears immediately without an archive revision. Review
still reports newer or withdrawn claims, adjusted paragraphs and ambiguous
matches. An adjusted quotation needs an explicit re-pin. An edited quote
requires an explicitly reviewed replacement through `--new-quote`.

Manuscript associations are grouped by their current chapter
in the review view, also when opened from a dossier's quotation count. The CLI
`review-manuscript --format text` or `--format table` shows the same current
chapter; JSON adds `resolved_chapter_num` and `resolved_chapter_title` to each
review row. These fields describe the uniquely located current passage.
New anchors retain the heading at confirmation. If the heading changes,
**Review** shows both headings and asks whether the link still applies.
Choose **Confirm link in this chapter** after reading the passage.
Renumbering alone does not reopen a link. Identically titled chapters cannot
be distinguished by this check. Older anchors have no saved heading. Use
**Save current chapter title** to confirm a baseline for future review.
If a changed file
contains identical copies of the entire paragraph, the original line alone
cannot choose between them. Ambiguous, missing or changed quotations have
null chapter fields. Refreshing this view does not write dossier
revisions, change accepted links or detect all mentions of an entity. It is an
index of retained quotations, not a character-presence or scene matrix.

The paragraph menu's **Saved research**, its
saved-association count and exact saved quotation marks open the existing right
context tool. It shows up to five exact associations and their total, with pinned
claim/dossier titles and versions, author-assigned confidence and separately
labelled current dossier decisions. At most five decisions per displayed dossier
are shown with their total. Titles use the existing exact-version viewers;
**Review** remains available for unresolved anchors and the full review flow.
No saved association means no stored link for that passage, not an absence of
facts or relevant research. Opening, closing or retrying this summary performs
reads only, without retention, indexing, version upgrades or repinning. Research
setup remains explicit. This presentation adds no API or archive schema version.

The shared **Paragraph details** inspector calls
this **Research for this passage**. Quotations of the same pinned claim are
grouped under **Text associations**; its assessment belongs to that exact claim
version. The title opens the current entry, while **Linked version N** explicitly
opens an earlier pin. Current dossier decisions have their own counted
disclosure, including further decisions beyond the first five. Expanding these
details neither upgrades a link nor reconstructs its historical decision set.

Use guarded record revisions for retraction and changes to notes or claims.
`lixity research reconcile-manuscript --accept-moved` explicitly re-pins a
uniquely adjusted anchor, preserving its history. See the [fields and HTTP equivalent](../AGENTS.md#manual-manuscript-associations).

For a book with several language versions, keep the manuscript files in the
same project. Each version can link its own wording to the same claim revision
and dossier. Use the same `--project` directory and supply the manuscript
filename and exact quote for each link. Reviewing one manuscript checks the
anchors in that file. If the original changes, a resolved translation anchor
only confirms that its quoted wording still exists in the translation.
Comparing the meaning across languages requires a separate editorial review.

The same flow is scriptable from the CLI.
`--selection` takes the JSON selection object above (literal or a local file);
`--expected-snapshot` / `--expected-source-sha256` default to one initial read
and still fail when the bytes or the archive change before saving.

```sh
lixity research find-anchor --project ./novel novel.md --query "exact quote"
lixity research link-manuscript --project ./novel novel.md \
  --claim-id CLAIM_ID --claim-revision 2 --quote "exact quote" --allow-retention
lixity research manuscript-links --project ./novel
lixity research review-manuscript --project ./novel novel.md
lixity research reconcile-manuscript --project ./novel novel.md            # preview
lixity research reconcile-manuscript --project ./novel novel.md --accept-moved
lixity research reconcile-manuscript --project ./novel novel.md --accept-all-moved # batch refresh
```

#### Find a quote copied from Markdown

Use the explicit read-only query mode for a quote copied with
inline emphasis. For example, a paragraph containing `The **reading room** was
open.` can be located with:

```sh
lixity research find-anchor --project ./novel novel.md \
  --query '**reading room**' --query-format markdown > anchor.json
```

The JSON response contains `"quote": "reading room"`, the exact paragraph lines,
hash and Unicode-codepoint offsets, plus the project/snapshot envelope. Read the
returned quote before retaining it. If more than one occurrence exists, the
command fails; add `--line N` only after choosing the intended paragraph.
Read-only lookup changes neither the manuscript nor the archive.

For a subsequent association, `--selection` requires **only its six selection
fields**, not the complete response envelope. Extract them, then use the
reviewed archive snapshot as a write guard:

```sh
python3 - <<'PY'
import json
from pathlib import Path

anchor = json.loads(Path("anchor.json").read_text(encoding="utf-8"))
fields = ("start_line", "end_line", "paragraph_sha256", "start", "end", "quote")
selection = {key: anchor[key] for key in fields}
Path("selection.json").write_text(json.dumps(selection, ensure_ascii=False), encoding="utf-8")
PY
# Inspect selection.json; replace CLAIM_ID, CLAIM_VERSION and SNAPSHOT below.
lixity research link-manuscript --project ./novel novel.md \
  --claim-id CLAIM_ID --claim-revision CLAIM_VERSION --selection selection.json \
  --expected-snapshot SNAPSHOT --allow-retention
```

Use `snapshot` from `anchor.json` for `SNAPSHOT` and a reviewed current claim
version. Re-run the lookup/review if the archive changed. `--allow-retention`
confirms permission to retain the selected quote; it does not publish anything.
Existing `link-manuscript --quote`, `--selection` and reconciliation
`--new-quote` continue to require exact displayed text and unchanged write guards.

`review-manuscript`, `find-anchor`, `link-manuscript`, `unlink-manuscript`,
`reconcile-manuscript` and `compare` accept a positional manuscript path or
`--manuscript PATH`. Use one form. When you omit the path, the CLI uses the
selected project's explicit root setting, such as
`manuscript = "drafts/manuscript.md"`. Root `lixity.toml` takes precedence over
root `[tool.lixity]`. Python calls require explicit manuscript input.

The default is resolved inside the already validated explicit/working-directory
project, never inferred from a filename or another project. Invalid config or
escaping paths fail; no fallback selects another source. Review of a configured
or explicit file that is missing/unreadable retains the existing informative
`source_state` result, rather than pretending there are no saved associations.
See [default manuscript settings](../USAGE.md#default-manuscript).

<a id="compact-manuscript-link-command-reference"></a>
<a id="end-to-end-manuscript-link-lifecycle"></a>
After editing prose: **review → preview → accept → review again**.
Use each command's `--help` for flags and formats.

| Task | Command or flag | Writes? |
| --- | --- | --- |
| Check current locations and claim versions | `review-manuscript` | No |
| Preview links needing re-pinning | `reconcile-manuscript` | No |
| Accept an adjusted passage after checking its context | `reconcile-manuscript --accept-moved` | Yes, for a changed anchor |
| Batch-accept all uniquely adjusted passages | `reconcile-manuscript --accept-all-moved` | Yes, when there are anchors to update |
| Accept newer claim versions | `reconcile-manuscript --accept-claim-updates` | Yes; text anchors stay unchanged |
| Limit the operation to one association | Add `--link-id ID` | Follows the chosen operation |

Combining the two acceptance flags creates one revision **per association** when
its quotation resolves uniquely. Claim acceptance alone does not repair a
changed, ambiguous or unavailable quotation. For an edited quote, use the
explicit replacement below. `claim_changed` remains until that claim version is
accepted or the association is superseded.

Multi-link acceptance parses the manuscript once and commits all accepted link
updates in a single archive publication (`HEAD.json` + manifest), or commits
nothing if no link updates are accepted. Inspect `accepted`/`skipped`, then
review again. `unlink-manuscript` retracts one
association while retaining history, even if its manuscript is unavailable.
Optional snapshot/revision guards make retraction strict.

In **Research → Review**, **Inspect candidate passage** opens
the current paragraph for a uniquely moved or adjusted saved quotation before
acceptance. This also works in a read-only review website. From a dossier, its
saved manuscript-quotation count opens the corresponding filtered review.
The action checks the displayed source context, line span and exact quotation at the
resolved Unicode offsets again when clicked. It changes no saved pin or review
decision and adds no accepted inline mark. Ambiguous, changed or unavailable
quotations have no candidate action. This inspects an existing association; it
does not discover new entities or detect factual contradictions in prose.

A changed source-file digest (`source_changed`, for example after an edit in an
unrelated chapter) is informational while the paragraph hash, offsets and quote
still identify a unique passage. File digest and line changes alone create no
revision. An edit inside
the paragraph but outside the quote reports `anchor_adjusted` and can be accepted
with one command or click. Editing the quote itself reports `anchor_changed`;
the CLI can explicitly re-pin a uniquely resolvable replacement with
`reconcile-manuscript --accept-moved --link-id ID --new-quote "…"`, preserving
the earlier quote in history. Creating a fresh association is also possible.

Python uses `link_manuscript_claim`, `list_manuscript_links` and
`review_manuscript_links`; exact arguments and guarded native payloads are in
the [automation contract](../AGENTS.md#manual-manuscript-associations).
The native **Review** tab lists associations, anchor states and flags without
writing. Reading/listing/reviewing never opts into a newer storage schema.

Saving manuscript links requires archive support for v7 or later; it does not
downgrade a newer archive. The dialog's **What gets stored** explains quote
retention. Exported quotes remain private manuscript material; the full
manuscript is not retained. Restored links need the manuscript at its saved
project-relative path. Format details belong to the
[archive contract](../ARCHITECTURE.md#manual-manuscript-associations).

<a id="read-saved-versions-without-losing-context"></a>

### Read entries and earlier versions without losing context

Ordinary entry actions open the current
version in the shared read-only viewer. Explicit linked-version actions open
their exact pin. The **Versions** disclosure loads the version list only when
opened; expanding it never changes the displayed record. Choosing a version is
explicit. The context names the selected kind, version and current/earlier state
once; change provenance remains available without repeated version headings.
**Edit** keeps its separate draft. The browser displays
record names and source excerpts instead of technical IDs or snapshot hashes.
Reference selectors retain their exact stored IDs and version pins. When the
name of a pinned historical record is unavailable, the UI says so explicitly;
it does not substitute the current revision's title. IDs remain available in CLI
and machine-readable responses.

Read-only fields use the same localized choices as editing. Absent optional
fields are omitted; an explicit false value or measured zero remains visible.
A linked record and its pinned version appear together. **Source quotations**
are retained evidence excerpts; **Manuscript associations** refer to the
separate links back to your manuscript. Neither establishes factual truth.
Manuscript associations also feed `lixity excerpt --marks research`: exact
anchors become research marks in the excerpt envelope, while links that need
review are reported in `availability` instead of being dropped.
Arrow keys, Home and End move between the editor's tabs; returning to Edit keeps
an unsaved draft. Reading earlier versions does not revise or retarget a record.

For daily CLI reads, list dossiers and copy a complete ID into the next command.
Dossier, claim and decision lists print complete IDs in both human and JSON output.

```sh
lixity research dossier list --project ./novel --format table
lixity research dossier list --project ./novel --tag history --tag harbour
lixity research dossier --project ./novel --set-collection characters --collection-name "Characters" --dossiers ID1,ID2
lixity research dossier list --project ./novel --collection characters
lixity research dossier DOSSIER_ID --project ./novel --section "Timeline" --format text
lixity research dossier show DOSSIER_ID --project ./novel --section "Timeline" --revision 1 --format text
lixity research terms --project ./novel --set-term "brass compass" --aliases "mariner's dial" --scoped-alternative "old pocket-watch:1"
lixity research terms --project ./novel --manuscript novel.md --format table
```

`--tag` is an exact, case-sensitive list filter; repeat it to require **all**
specified tags. It matches current tags only, preserves list ordering and works
with JSON, text or table output. It cannot be combined with a selected record,
creation or revision fields. `--tags` remains comma-separated authored metadata;
always use that full spelling when creating or revising tags. Tags remain
1–50 characters and are classifications, not aliases or unique record IDs.
An existing provenance-style tag can be queried with its full literal value,
such as `--tag "ursprung:notes/history.md"`; prefix filtering is not implemented.

`--section` text output includes the matched heading and its content, including
nested subsections. Other sections are omitted; an empty section stays empty.
Heading lookup ignores case and surrounding selector whitespace, but duplicate
matching headings are ambiguous and require reading the full dossier. Direct ID,
`show ID`, `inspect ID` and `--dossier-id ID` use the same section read. An explicit
`--revision N` retains that version; opening text never re-pins or saves it.

### Local passage suggestions

The optional `langextract` installation extra enables a read-only
`research passage-suggestions` command. Use an installed local Ollama model
with cloud features disabled in the daemon. The command sends only the
selected displayed paragraphs to the local loopback port.

```sh
lixity research passage-suggestions --project ./novel --kind relocation \
  --start-line 12 --end-line 16 --model MODEL
```

Choose `character`, `location`, or `relocation`. `--port` selects the local
Ollama port (11434 by default). A line selects its whole displayed paragraph.
A request can cover up to eight displayed paragraphs and 6,000 characters.
Output includes the manuscript digest, exact paragraph selectors, an
unreviewed status and the number of rejected extractions. Movement
suggestions include the proposed person, origin, destination and statement
status. Check that status against the full passage before using it in a
dossier or timeline. A literal quotation can still support an incorrect
interpretation. Review accepted names in the existing dossier workflow.
The command neither retains text nor writes dossiers or timeline entries.

In the development browser workspace, open **Research → Dossiers → Dossiers from
the manuscript → Local passage suggestions**. Use **Use current paragraph**
after selecting a paragraph in the reader, or enter its source line
range. You can also use **Local passage suggestions** from the reader's
paragraph menu or analysis details to open the form with that paragraph filled
in. Choosing the action opens the form for review. Choose a suggestion type and
the name of an installed local model, then run the request.
Open a result’s passage to verify the wording or add the quote to the
dossier composer. The action preserves existing draft fields and text. Review the quote and any proposed movement status
before choosing the composer’s save action. The prepared draft contains
the quote and line range as text. For movement, it also records the proposed
participant, route and statement status. Use the existing manuscript-link workflow
when a stored, version-bound association is needed. The installed browser
runtime needs the optional extra and a reachable local model service. The
default port is 11434. Set the optional `ollama.port` in the installation’s
`local-providers.json` when using a different loopback port.

### Manuscript-driven dossier drafts

`dossier-drafts` inspects a manuscript and returns read-only character, scene
and place proposals
(`manuscript-dossier-drafts/1`) without writing to the archive.
`dossier-from-manuscript` explicitly creates one saved dossier from a chosen
`--draft-id` (or the first draft matching `--kind` when `--draft-id` is
omitted).

```sh
lixity research dossier-drafts --project ./novel ./novel/manuscript.md --kind location
lixity research dossier-from-manuscript --project ./novel ./novel/manuscript.md \
  --draft-id DRAFT_ID --preview-sha256 PREVIEW_SHA256 --actor local-author
```

If the manuscript is a registered edition, both commands use its language
and appendix marker. Use `--language` to override the language for this run.
`--kind` accepts `all`, `character`, `scene` or `location`. Previewing
defaults to `all`. A creation without `--draft-id` selects the first new
character by default. With `--draft-id`, pass that suggestion's `preview_sha256`
to confirm the manuscript, settings and saved text you reviewed.
Pass the manuscript path positionally or with `--manuscript`. Omit it to use
the explicit `manuscript` setting from the selected project. The CLI reads
settings from `--project`. The browser reads settings from the selected
manuscript workspace, including when its research archive is elsewhere.
Previewing is also available before the research archive is initialized.

In the browser, open **Research → Dossiers → From manuscript** and select
**Show suggestions**. Choose a suggestion and read **Why this suggestion?**
before using **Create dossier**. The preview explains the evidence and shows
the text that will be saved. It identifies project settings, measured text
and heuristic suggestions. Character and place references use lines in the
chapter body. Scene references use their position in the chapter.
If the manuscript or settings change before saving, reload and review the
revised proposal. **Open saved dossier** opens the created record.
**New dossier** opens the manual form, where you can choose the **Character** template.
When there are no new character suggestions, **Create a character dossier
manually** opens the same form and fills the template if the form is empty.

When the project supplies no character names, recurring capitalized words
can produce candidate names. The proposal filters stopwords for the
selected edition language and ranks candidates by paragraphs with a
whole-name match. Common nouns can still surface as candidates. Configured
names and aliases take precedence.

Each dossier can contain three kinds of material. The manuscript supplies
passages and counts. Project settings supply names, variants and declared
viewpoints. The author adds interpretations and links to claims and
retained research sources. For example, read the passages around a name
before recording a relationship or deciding that a location changed.

| Proposal | Why it appears | What you can review |
| --- | --- | --- |
| Character | A configured name matches the prose, or an unconfigured capitalized name recurs in separate paragraphs in a chapter. | Name matches by chapter and a first passage. The longer report can also show declared viewpoints, estimated dialogue and complete matching paragraphs. |
| Place | A configured name matches the prose, or a repeated capitalized phrase occurs near place cues, at least once with a directional cue. | The first and last matching paragraphs and, for inferred places, a separate excerpt with the qualifying directional cue. |
| Scene or scene register | A recognized divider splits the chapter. A chapter without a divider counts as one unit. | Units in manuscript order, word and sentence counts, and the opening and closing of each individual unit. Sentence classifications are heuristic. |
| Linked object or term | The author links a configured term profile to an existing dossier. | Literal names and variants in the current manuscript. See [configured terms](#configured-terms-and-boundary-policies). |

In a generated character dossier, choose **Preview manuscript analysis**. You
can also choose **Review character analysis** under **From manuscript**.
The preview groups name counts, chapters with matches and the selected report
sections. Choose **Save dossier version** to save the
analysis alongside your notes, or **Edit dossier text** to review and change
the combined text. An unchanged analysis keeps the existing version.
Refreshing can replace an earlier generated report that you have left unedited.
Older and edited reports with distinct content remain available. The dossier
reader and PDF combine copies of the same older report. **Current passages in
the manuscript** provides complete paginated reading if the analysis exceeds
the dossier size limit.
When a matching passage has a verified target in the current reader, choose
**Go to manuscript passage** to open the paragraph. If the reader shows an
earlier manuscript version, reload the page to follow the link from the dossier.

The scene register and individual scenes can be saved independently. Scenes
follow manuscript order and show the measured opening and closing sentences.
A sentence that would exceed the dossier size limit is shown as an excerpt.
A chapter without a recognized scene separator is measured as a whole chapter
and labeled accordingly. In the combined list, a scene settings error or an
invalid place list appears alongside the available proposals. An explicit
`--kind scene` or `--kind location` request reports its settings error.

#### Refresh one generated character dossier from the CLI

Include covered proposals to discover an existing generated dossier. A unique
binding supplies `existing_dossier.id`. Pass that ID to preview the refresh.

```sh
lixity research dossier-drafts --project ./novel --kind character --include-existing
lixity research dossier-refresh-character --project ./novel --dossier-id DOSSIER_ID
lixity research dossier-refresh-character --project ./novel --dossier-id DOSSIER_ID \
  --expected-preview-sha256 REVIEWED_PREVIEW_SHA256
```

The preview writes nothing. Read `staged_body` and `changed` in
`research-character-dossier-refresh-preview-local/1`. The receipt also gives
`existing_dossier`, `source_sha256`, `analysis_sha256` and `preview_sha256`.
The final command applies the exact reviewed refresh as a normal dossier
revision. An unchanged body keeps the existing revision. A changed manuscript,
settings or archive requires a fresh preview. When refreshing several
characters, review a fresh preview after each saved revision. The previous
preview binds the entire archive at the time you reviewed it. Repeat any explicit
`--manuscript PATH` and `--language` override on apply. The selected manuscript
must be inside the project. Use `--actor` to set the revision attribution.

The refresh replaces an unchanged generated section when it can verify the
section digest. Otherwise it stages a separate section and keeps existing
author notes and edited material. It refuses an unavailable binding, a character with no
matching passages or an oversized staged body. The Python entrypoint is
`lixity.research.api.refresh_character_dossier`.

#### Configure suggestions and report length

For places, choose **Configure place suggestions** in the place suggestions or
open **Project → Analysis → Place suggestions for dossiers**. Choose automatic
suggestions, enter the
names you want to track, or turn place suggestions off. Apply the settings
and reload proposals. These names guide a text search. The dossier's
[Places and routes editor](#keep-places-and-journeys-in-a-dossier) describes
geographic points and paths you add.

The browser and CLI use the same settings in the project root.
Open **Project → Analysis → Dossier suggestions and character reports** or
choose **Configure dossier suggestions and reports** in the character
preview. Change the limits, context or excerpt selection and choose **Apply**.
In a compact proposal, the first passage remains available for checking in
the preview. The saved-text area shows the body that will be stored.

```toml
locations = ["Bern", "Hafen Nord"]

[dossier_drafts]
inferred_character_limit = 12
inferred_location_limit = 12
character_context_sentences = 2
character_report_passages = true
```

Use `locations = "auto"` for automatic place suggestions or `locations = []`
to turn them off. Leaving `locations` unset also enables automatic suggestions.
Changing the list affects future previews.
Named profiles and explicit lists take precedence over inference. The two
inference limits accept 0–50. Zero turns off that inference. Set
`character_context_sentences` to 0–5 to choose how many nearby sentences
can supplement each side of a matching paragraph. Set
`character_report_passages = false` for a compact saved report and PDF with
summary, chapter table and any available dialogue measures. The live reading
still includes the complete passages.
In a `pyproject.toml`, put the settings under `[tool.lixity]` and
`[tool.lixity.dossier_drafts]`.

The place count follows whole-name matches in prose. Read the cited matches
to check whether the same place is meant and how it is introduced and
revisited. Headings and code blocks are outside this count.

In a generated character dossier, **Current passages in the manuscript** reads
the selected source. Expand the chapter table for all counts, including zero
matches, or choose one of the matching chapters to focus the passages. The
overview locates the longest gap between name matches. Viewpoint chapters come
from project settings. Dialogue measures require enough attributed turns.

**Read the matching passages** shows each matching prose paragraph in full,
with the counted name forms highlighted. The context setting applies to
neighboring sentences that would otherwise be missing from each side.
A paragraph can contain several mentions. Read in manuscript
order or choose a chapter. Load more paragraphs to
continue through the selection. Line labels refer to the chapter body.
Configured name variants are included. Pronouns and indirect references are
outside the search, so a chapter with zero matches may still feature the
character. These counts describe the text and its matching rules.

Existing manuscript-generated character dossiers offer this view while a
manuscript is selected. Opening it reads the current source without saving a
dossier revision or creating a citation. The saved notes and exact historical
versions retain their authored text. The computed passages stay in the local
workspace, outside reading exports.

<a id="configured-terms-and-boundary-policies"></a>

### Configured terms, props and boundary policies

Configured terms (`[terms]` in `lixity.toml`) let authors track recurring terminology,
props, characters and their chapter-scoped alternatives across a manuscript. Term
definitions are project configuration settings; declaring or reviewing terms never
revises the research archive or alters manuscript files.

The **Object or term** template in the new dossier form has sections for
variants, manuscript use and continuity notes. Save the dossier, then open
**Manuscript → Configured terms & props → Manage terms & props**.
Set **Linked dossier** and save the term. Clear the field and save to remove
the association. **Configured term occurrences** in that dossier shows
matches from the current manuscript and links to verified paragraphs.
The CLI uses `--dossier-id DOSSIER_ID` for the same project setting.

Use **Anchor existing dossier quotes** in a dossier to compare its Markdown
blockquotes and typographically quoted text with the open manuscript edition.
The list shows exact single-paragraph candidates and their line context.
The range and total cover the full scan. Navigate in pages of 40 quotes
and reveal more occurrences of the same quote as needed.
Choose a match and an existing claim from the same dossier, then confirm
retention in the manuscript-link dialog. The scan does not change dossier
text or create links. Supporting source links are counted separately from
manuscript links, against the displayed claim revision.

In the term manager, use **Preview changes** before saving. The added, removed
and retained lists compare the saved and draft profiles against the same
manuscript snapshot. Each match is highlighted in its sentence, with up to 160
characters on each side. Use **Exclude match** for one occurrence, then save the
profile. **Restore match** brings it back.

The term manager searches visible prose, including the text of links.
Link targets, link definitions, images and closed inline code are excluded.
Each highlight must fit one continuous range of the original paragraph.
When Markdown separates the words of a phrase, the term manager can omit
that phrase even if a chapter-wide motif expression counts it.

An exclusion follows a unique, unchanged paragraph when earlier lines move.
It stays with the same manuscript path and exact span. If the paragraph changes
or has several possible matches, the affected hits remain visible. Check
**Review exclusions** in the term manager, remove the old exclusion and
select the intended match in the preview. For identical paragraphs, the
original line identifies the chosen copy only in the confirmed manuscript
revision. Project settings retain positions and fingerprints without quoted text.

In the workspace, add chapter-specific variants one at a time. Each variant
has its own wording, chapter list and note. Open the chapter picker to select
existing chapters. You can also enter planned chapter numbers in the field.
Linked occurrences use the settings of the open project when the manuscript
is stored in a subfolder.

```sh
# Declare a term with aliases and chapter-scoped alternatives
lixity research terms --project ./novel --set-term "brass compass" \
  --aliases "mariner's dial" \
  --scoped-alternative "old pocket-watch:1,2" --dossier-id DOSSIER_ID

# Review occurrences against a manuscript
lixity research terms --project ./novel --manuscript novel.md --format table
```

In the development checkout, group the occurrences already marked ambiguous
by term and chapter to see where the project needs a closer look.

```sh
lixity research terms --project ./novel --ambiguity-summary --format table
lixity research terms --project ./novel --term "brass compass" --ambiguity-summary --json
```

The table gives the count and first line for each group. JSON uses
`research-terms-ambiguity-local/1` and includes `source_state` and
`ambiguous_count`. A count of zero means the manuscript was checked.
An unavailable manuscript returns a null count and its source state.

### Collect manuscript evidence for continuity review

A script can assemble three read-only views of the same project:

```sh
lixity research dossier-drafts --project ./novel --kind all --json
lixity research terms --project ./novel --term "brass compass" --json
lixity research timeline --project ./novel --dossier-id DOSSIER_ID --json
```

Use an explicit project with a configured manuscript and an initialized
research archive for the combined workflow. Read scene proposals in manuscript
order. Use configured aliases to locate object mentions, then inspect the
matching sentences before recording who has an object or when it moves. For
calendar order, review the claims and periods attached to a dossier. The
timeline includes unplaced claims and their reasons. Its dates come from
reviewed record fields. A date appearing in prose may belong to a recollection,
a quotation or dialogue.

A script can compare these outputs with an earlier reviewed run and queue
differences for author review. Preserve the source, settings and archive
identities that each operation supplies. Read again if any relevant input
changes between operations. The commands produce separate observations and do
not constitute a shared snapshot across calls.

#### Word boundary policies and hyphen matching

Ordinary matching uses Python Unicode word boundaries, where a hyphen (U+002D)
is a non-word character. A short identifier such as `"RM"` can therefore match
inside a composite code such as `"RM-CURIA-084"`. The boundary setting controls
this lexical match; it does not change manuscript tokenization.

To address this, term profiles support a tri-state boundary setting (`strict_boundaries: bool | None`):

- **Automatic default (`strict_boundaries = None`, omitted from config):**
  Follows `--case-sensitive`. Case-sensitive terms automatically treat hyphens as intra-word
  characters (`[\w-]`), preventing partial hits in hyphenated codes (e.g. `"RM"` matches
  standalone `"RM"`, but not `"RM-CURIA-084"`). Case-insensitive terms retain standard
  Unicode word boundaries.
- **Strict override (`--strict-boundaries`, `strict_boundaries = true`):**
  Forces hyphens to be treated as intra-word characters even for case-insensitive terms.
- **Unicode override (`--no-strict-boundaries`, `strict_boundaries = false`):**
  Treats hyphens as word boundaries even for case-sensitive terms, for authors who
  intentionally want to capture substrings inside composite codes.

```sh
# Require strict hyphen-aware boundaries for a case-insensitive prop code
lixity research terms --project ./novel --set-term "prop-42" --strict-boundaries

# Permit substring matching across hyphens even when case-sensitive
lixity research terms --project ./novel --set-term "CURIA" --case-sensitive --no-strict-boundaries
```

### Claims linked to a dossier

The dossier detail groups **Dossier notes**, **Linked claims** and
**Source quotations** in one place. Its reading
surface preserves the original heading order and nesting, including repeated
headings. The section lookup does not reorder or replace the document. Unique
editable sections have an editing action beside their heading; repeated names
remain readable without an ambiguous section-editing action. Images, documents
and geography use the same reader when opened in an embedded or record view.

Open **Dossier actions** below the reading area to create a claim or decision,
or choose **All project records → Claims** or **Decisions** to open the
corresponding project-wide list. Local creation actions prepare the
existing claim/decision forms; choosing a view does not save or retain anything.

Both the research dossier reader and **Dossier alongside** show the current
claims explicitly linked to the dossier. **Open claim** uses the existing record
viewer and saved-version history. The reverse list reads current claim records;
it does not reconstruct a historical claim list for an older dossier revision.

Each claim can show an active saved manuscript-quote count. The count joins
explicit links by claim ID and the linked claim revision's pinned dossier ID,
from the same archive snapshot as the claim list. A changed snapshot or failed
read makes the count unavailable. Zero means no matching active saved link in
that snapshot; it does not establish that the claim is unused in the manuscript.
Retracting a link (`state: "retracted"`) removes it from active quote counts and
causes `research-gaps` (`lixity_research_gaps`) to report the claim under
`unanchored_claims` if no other active, non-withdrawn link remains, while the
retracted link revision stays inspectable in history (`--include-retracted`).
Newer claim/dossier revisions do not silently change an older link's association.
Counts include links pinned to other saved versions of the same logical dossier;
the reader marks that version difference explicitly.

### Research gap reports

`research gaps` reviews one saved archive snapshot. In the development
checkout, use `--dossier-id` to review the current claims in one dossier and
the decisions associated with it. Use `--details` for the same per-claim
fields across the archive.

```sh
lixity research gaps --project ./novel
lixity research gaps --project ./novel --details
lixity research gaps --project ./novel --dossier-id DOSSIER_ID
```

The default report keeps the `research-gaps-local/1` envelope and its
unsupported, disputed, unanchored and unplaced lists. Both options select
`research-gaps-local/2` and add a claim table in `claims`. Use
`evidence_counts` to tell apart missing source links, supporting links,
context, qualifications and contradictions. `manuscript_anchor_count` counts
active saved links on the logical claim. Recheck the passage with
`research review-manuscript` to see whether its saved quote still resolves.
`timeline_placement` and `timeline_reason` describe the stored calendar
label. A claim can have a source link or a manuscript anchor and still lack
a calendar date.

The summary counts each pending decision once and includes its review
reasons. Dossier scope follows explicit decision-to-dossier links and the
dossier on the pinned claim revision. A withdrawn or unknown dossier returns
an error. Python and MCP accept the same optional `dossier_id` and
`details` fields.

<a id="claim-chronology-and-causeeffect-links-since-v300"></a>
### Claim chronology and cause/effect links

Open **Research → Timeline** to see current claim revisions in calendar order
by their recorded `time_period`. **Claims & evidence** returns to the claim cards.
Each dated claim shows its placed calendar range, both sections carry a count,
and the view names the recognized formats and how to place a claim. Every period
label is preserved and the record's creation date is never substituted. Opening
or filtering the timeline changes no archive records or index.

The overview strip starts collapsed for more than twelve dated claims. Era
filters narrow the same list, and **Show more** reveals additional cards. Long
statements have an explicit expand/collapse control; the saved text is unchanged.

The chronology places valid four-digit CE years (`0001`–`9999`), ISO months
(`YYYY-MM`), ISO calendar dates (`YYYY-MM-DD`) and ranges whose endpoints have the
same precision, for example `1912`, `1912-03`, `1912–1914`, `1912-05-01` and
`1912-05-01 / 1912-05-03`. Ranges accept `–`, `—`, `/`, `..` and a
plain hyphen between two four-digit years (`1924-1926`, spaces optional); ISO
month/day hyphens are never split. Missing periods, invalid
dates/reversed ranges and labels such as `autumn 1912` or `44 BCE` remain visible
under **Unplaced periods** with a reason; free-text periods such as
`present day` stay there on purpose. Temporal placement does not verify
chronology or establish a historical fact. Creating or revising a claim reports
an unplaceable period in the envelope's `warnings` list, and the native claim
form shows the accepted formats under the period field.

```sh
lixity research timeline --project ./sample-project
lixity research timeline --project ./sample-project --format text
lixity research timeline --project ./sample-project --format md --dossier-id DOSSIER_ID
```

`research-timeline-local/1` includes coherent project/snapshot metadata, `dated`
and `unplaced` entries. Original periods and claim revisions remain visible;
placed entries add their parsed range and precision, unplaced entries a reason.
This projects current claims, not earlier archive timelines.

Under **Claim connections**, choose the two claims by their displayed
labels, select the link type and review the saved versions. Add a rationale
if it helps explain your reading, then select **Save link**. Each link is a
separate authored `ClaimRelation`. The `causes` type records a proposed
cause and effect. The input alias `results_in` represents the same direction.
You can record cyclic causal assertions about distinct claims for review.

```sh
# Replace placeholders with complete claim IDs from research claim.
lixity research relate --project ./sample-project FROM_CLAIM TO_CLAIM \
  --relation causes --rationale "Author interpretation for review"
lixity research relate --project ./sample-project
lixity research relate --project ./sample-project --claim-id CLAIM_ID --include-retracted
lixity research relate --project ./sample-project --relation-id RELATION_ID --inspect
lixity research relate --project ./sample-project --relation-id RELATION_ID --history
```

New links pin the chosen claim revisions. The CLI/Python API use current
revisions when no explicit pins are supplied; `--from-claim-revision N`,
`--to-claim-revision N` and `--expected-snapshot DIGEST` let automation bind a
reviewed choice. A later claim edit does not retarget a link: its earlier
endpoint labels remain visible and `review_needed` marks newer endpoint revisions.
Creation returns `research-claim-relation-local/1` for a causal link, and a
causal-only list uses `research-claim-relations-local/1`. Creation or listing
with a `precedes` link uses the corresponding `/2` schema. The list includes
the project, snapshot, archive schema and revisions of the exact linked and
current claims. Use `--include-retracted` to see retracted links.

Use **Edit**/**Saved versions** or the ordinary revision workflow to correct
endpoints, change rationale or retract a relation. Unchanged endpoints keep their
pins; repinning requires explicit revisions. Three-way previews and atomic batches
accept `kind: "claim_relation"`. Retraction appends history. Archive integrity and
linked evidence do not verify causality. A first causal write opts into storage
schema v6. See [compatibility](#limits).

#### Story order and manuscript order

The development checkout adds two views to **Timeline**. A story may start
with a character returning to a room and explain how they left it much later.
In **Story order**, use **Link two events** and select **happens before**
to place the departure before the return. The link accepts claims without
calendar dates. The view shows exact sequences where the saved links determine
the order, displays explicit links for partial sequences, and shows conflicting
order or links that need a revision review. A dossier view includes relations
whose two claims belong to the selected dossier.

Choose **Manuscript order** to see verified saved quote locations in the
open edition. The same events can appear in the reverse order in that view.
Claims without a verified location stay visible separately. Use the calendar
view when a claim belongs on an absolute timeline.

```sh
lixity research relate --project ./novel DEPARTURE_CLAIM RETURN_CLAIM --relation precedes
lixity research timeline --project ./novel --mode story --dossier-id DOSSIER_ID
lixity research timeline --project ./novel --mode reading --edition de
```

In reading mode a script can select a configured `--edition` or a project
manuscript via `--manuscript`. The local workspace uses the open manuscript.
Both alternate views use `research-timeline-local/2`. Story groups carry
their explicit edges and whether their order is `ordered`, `partial` or
`cycle`. Stale revision pins appear under `review_needed` and do not assign
order. Reading rows report verified anchors in manuscript order, including
separate retained appearances of the same claim. Both views report reasons
for claims they could not place. Neither view changes the archive.

Saving the first `precedes` link requires record and manifest format v10.
Back up the project before the first write if you also open it in older
Lixity versions.

<a id="choose-citations-by-keywords-since-v300"></a>

### Choose citations by keywords

In the evidence-link form, select a claim and choose **Find source passage**.
This opens the existing Search view with **Sources** selected and keeps your
claim choice. Search keywords, read the matches and choose **Use for claim** to
return to the draft. Review the full retained paragraph, choose an evidence
relation and save explicitly. Search and draft preparation accept no claim and
write no authored record. Duplicate titles are not treated as identity.

The terminal can also resolve a paragraph without typing its UUID:

```sh
lixity research cite --project ./sample-project --query "reading room"
# For multiple matches, repeat the same query and displayed snapshot:
lixity research cite --project ./sample-project --query "reading room" \
  --pick 2 --expected-snapshot SNAPSHOT_SHA256
```

Exactly one match returns the existing full `research-citation-local/1`
citation. Zero or multiple matches return the unchanged source-search
`research-search-local/1` JSON with exit code `1`; multiple matches also print
safe numbered choices on stderr. No best-ranked hit is accepted silently.
`--pick` selects one of at most 20 displayed matches (`1`–`20`) and requires the
same query plus its displayed snapshot. Changed snapshots, unavailable sources
and out-of-range choices fail; search again before choosing. Ordinary search
may refresh its disposable index, but citation selection creates no claim/link
or source capture. `--passage PASSAGE_ID` remains precise retrieval of an exact
retained citation, including historical captures. It is mutually exclusive with
`--query`; `--pick` and `--expected-snapshot` apply only to query selection.

Both routes identify the complete retained paragraph with its source version,
hash and character offsets. They do not create sentence-level citations,
translate quotations or change lexical search into semantic search.

The native evidence draft binds its selected project, reviewed snapshot and
claim revision. If these change before saving, review the current context rather
than silently linking a newer claim. Python `link_evidence` accepts optional
`expected_project_id`, `expected_snapshot` and `expected_claim_revision` guards;
HTTP evidence creation accepts `project_id`, `research_token`, `expected_snapshot`
and `expected_claim_revision`. Supplied guards reject changed reviewed context;
guarded links also reject withdrawn evidence. Source withdrawal does not erase
historical citations.

Claim lists consistently return `research-claims-local/2` with `claims`,
`project_id` and `snapshot` from one accepted snapshot. Consumers of the earlier
v1 envelope must update; stored claims/history are unchanged.

### Continue an interrupted source import

```sh
lixity research ingest --project ./novel --file source-a.pdf source-b.txt \
  --checkpoint library.json --allow-retention --progress
lixity research ingest --project ./novel --checkpoint library.json \
  --resume --allow-retention --progress
```

A checkpoint remembers ordered files and capture settings. Resume verifies bytes,
project, OCR configuration and source identity, skipping verified completed captures.
Complete prepared extraction can survive interruption/failed publication; interrupted
or unrecorded extraction may run again. Changed files/order/settings need a fresh
checkpoint. Lost completion receipts are recovered from exact accepted identities.
An unchanged capture creates no archive revision. Both individual and checkpoint
imports confirm the accepted snapshot under the archive writer lock before
returning an unchanged receipt.

After another archive write, inspect the current archive and acknowledge its digest
with `--expected-snapshot DIGEST` when resuming. This authorizes that retry, without
rebasing decisions or restoring changed/purged captures. Original files must remain
present and unchanged.

Checkpoints are `.json` files under `<project>/.lixity/research/imports/`, including
when absolute paths are supplied. Limits are 1–1,000 files and 64 MiB of JSON
preparation/metadata; even one large or heavily escaped capture can exceed the
budget. Rejection preserves the previous readable checkpoint. Checkpoint imports
do not support `--dry-run`.

Preparation contains private source text outside accepted archive/export bundles.
`ingest --discard-checkpoint library.json` removes preparation/receipts, leaving
accepted records intact. Completed payloads are cleaned after publication.
Purge coordinates with matching checkpoints: busy, unreadable or malformed ones
can block it until explicit discard. Resume never silently restores deleted captures.
Progress phases use stderr; final envelopes are `research-checkpoint-ingest-local/1`
and `research-checkpoint-discard-local/1`. Import exits zero only when complete.

### Read reports in the terminal

```sh
lixity research sources --project ./novel --format text
lixity research audit --project ./novel --format text
lixity research review --project ./novel --json
```

In the development checkout, scripts can request a JSON page of sources
while an ordinary JSON list stays complete. Read `next_offset` and
`snapshot` from the first page before requesting the next one.

```sh
lixity research sources --project ./novel --json --limit 25
lixity research sources --project ./novel --json --limit 25 \
  --offset NEXT_OFFSET --expected-snapshot SNAPSHOT
```

The `research-sources-page-local/1` response includes `sources`, `snapshot`,
`offset`, `limit`, `total` and `next_offset`. Pages sort by title without
regard to case and then by ID. A null `next_offset` is the end of the list.
A changed archive fails a guarded continuation, so start a fresh read before
combining pages.

Human reports bound long lists/findings; request JSON for the complete payload.
`dossier`, `dossiers` and `review-manuscript` use text for interactive reads
when stdout is a terminal and you have not selected a format. Scripts using
redirected output keep the JSON default. Use `--json` to request it explicitly
in any environment. Mutation and preparation keep their existing formats.
The terminal default for manuscript review shows the total number of links and
lists only those that need attention. Use `--format table` to inspect every link.
`audit --format text` provides a human integrity report with scope, record totals
and bounded findings; audit remains read-only.

An audit describes one observed snapshot. Saving its exact live record/manifest
counts back into a mirrored dossier creates another revision and changes those
counts again. Keep the generated audit report outside the retained research
archive and cite its observation date/snapshot in project notes instead of
continually synchronizing live totals. A successful integrity audit checks stored
objects and references, not the truth of their content or equality with Markdown
reading copies. Use the [explicit body comparison](#compare-a-markdown-reading-copy)
for that separate question. There is no separate
"stable audit" mode that hides newly accepted revisions.

Audit also verifies the complete accepted manifest ancestry.
Missing, modified, foreign-project or non-contiguous ancestor manifests fail
integrity. Its `records` count refers to accepted revision objects, including
historical authored revisions, rather than current identities or source files.
`manifest_history_checked` counts verified manifests including HEAD, or is `null`
if ancestry verification did not complete. `manifest_capacity` reports
`entries_used`, `entries_max` and `entries_remaining`; used and remaining are
`null` when the current snapshot is unavailable. At 90% of the 100,000-entry
limit, `warnings` contains an advisory capacity warning without failing integrity.
The audit checks accepted revision objects, retained source/text bytes, citations
and dossier media pins; it does not establish factual accuracy, fully decode
media or check search-index freshness. When records share bytes, the audit
checks each distinct declared length, media type and applicable PDF validation rule.
For Python `ingest` and `purge`, pass `dry_run=True` to preview. Omitting it
or passing `False` requests a write. Other values raise `ResearchError` before
the operation starts. Checkpoint imports only accept `dry_run=False` or omission.
For exact output formats and defaults, inspect the selected command's `--help` or
`lixity about --section commands`. `--pager` requires explicit use with a human format and
interactive input/output; pipes never start one. Progress phases use stderr,
leaving stdout for the result. Imported values remain inert text.
For HTTP requests, read the selected workspace's API index first. Research
data routes use JSON. Dossier PDF downloads and retained media use the
documented file formats. See [interface discovery](../AGENTS.md#choose-the-interface)
and [research API contracts](../AGENTS.md#51-research-api-lixityresearchapi).

Claim creation accepts `hypothetical`, `evidenced` or `disputed` confidence;
evidence links accept `supports`, `contradicts`, `qualifies` or `contextualizes`.
Supplied strings are trimmed and case-normalized. Native HTTP creation defaults
only omitted fields (`hypothetical` and `supports` respectively); an explicit
empty, unknown, null or non-string value returns HTTP 400 without writing.

## Native editing and history

In the dashboard, choose **Edit** on a dossier, claim, evidence link or decision.
Change the fields, select **Correction** for a transcription/wording correction
or **Supersession** for a changed interpretation or authorial choice, and give
a reason. A changed save keeps the record's ID and adds one immutable revision;
an unchanged validated save returns the existing revision. **History**
opens earlier accepted versions; it does not restore or overwrite them.

Existing associations retain their saved pins; new associations use the target's
current revision. To associate evidence with a revised claim/dossier, explicitly
change that pin in the editor. Old associations remain inspectable in history;
editing a statement does not turn its old evidence into support for the new wording.

The editor preserves failed drafts. Any archive write after opening makes its
snapshot stale. Use [three-way review](#resolve-conflicting-drafts), or **Reload
current** to discard the draft explicitly; Cancel closes without writing.

Use the [ordinary update workflow](#update-one-reviewed-record) to inspect or
revise through the CLI. Omitted fields stay unchanged; explicit empty optional
values/lists clear them. The [automation reference](../AGENTS.md#51-research-api-lixityresearchapi)
owns Python/HTTP payloads and versioned envelopes.

Source refresh never rewrites authored records. Newer-capture notices compare
explicit citations with the latest capture while preserving the original quote.
Copied text, titles and filenames do not establish source associations.

Historical dossier and evidence-link views resolve their pinned passages.
Claim and decision views show the current evidence links to their pinned claim
revision, with each link's ID and revision; they are not a reconstruction of the
entire archive at an earlier date.

### Update one reviewed record

`dossier`, `claim` and `decision` accept `list`, `show ID`, `inspect ID` or a
positional ID; explicit update/history modes still work with that ID. Their
`--latest` convenience option selects the current revision and snapshot together;
a concurrent archive change before the save still rejects the write. Inspect the record first when human review is required.

Ordinary `dossier`, `claim`, `link-evidence`, `decision` and `relate` commands
with `--update` require `--expected-revision`, `--change-kind` and `--reason`.
The archive-wide `--expected-snapshot` is optional for these ordinary updates.
When omitted, the backend checks the reviewed target revision and uses that
read's snapshot for the strict commit. Earlier unrelated writes are allowed;
changed targets and later races fail without retry or rebase. An explicit
snapshot guards the entire archive, including unrelated changes.

Add `--compact` to
`--update [--dry-run]` on `dossier`, `claim`, `link-evidence`, `decision` or
`relate` for a short receipt without the record body. The opt-in CLI schema is
`research-revision-write-summary-local/1`; warnings are retained. Previews report
`candidate_revision` and `changed_fields`; applied results report accepted
`revision`. Unchanged requests report `changed: false`, `change: null` without
advancing HEAD. Default JSON and Python/HTTP responses remain complete.
`--format text --compact` gives a human receipt on `dossier`, `claim` and `decision`.

A validated authored update whose normalized content is unchanged
returns the existing record and revision. It does not advance the archive HEAD
or rebuild the index. Revision/snapshot guards, metadata and association checks
still apply; a stale request can fail even when its fields appear unchanged.
This also applies to unchanged members of an atomic revision batch. Changed
members receive revisions normally; an entirely unchanged batch leaves HEAD
unchanged. Decision acknowledgements remain explicit append-only events.

```sh
lixity research claim --project ./novel --claim-id CLAIM_ID --update \
  --expected-revision 1 --change-kind correction --reason "Reviewed wording" \
  --statement "A revised author assertion"
```

`--update --dry-run` validates the exact proposed
write, including revision, reason, association pins and optional snapshot, without
taking the writer lock or publishing records. It does not merge drafts or promise
that a later commit will succeed. `--diff` instead compares supplied fields with
the current record in one coherent read; it is a comparison, not write validation.
Add `--from-revision N` to compare saved versions, optionally selecting
`--to-revision M`; an omitted destination means the HEAD observed in that read.

```sh
lixity research dossier --project ./novel --dossier-id DOSSIER_ID --diff \
  --section "Smuggling route" --file revised-section.md
lixity research dossier DOSSIER_ID --project ./novel --diff --from-revision 1
```

Unchanged associations retain their exact saved pins. Without an explicit snapshot,
changed associations require explicit reviewed revisions; inspect command help for
the corresponding pin options. Historical comparisons never repin. Python shares
these semantics; HTTP, images, acknowledgements and batches keep explicit guards.

For dossier body input, use `--file existing.md` or `--body "Literal text"`, never
both. Missing, unreadable or non-UTF-8 files are rejected. This applies equally to
creation, updates, preparation and prospective comparison.

### Resolve conflicting drafts

The revision editor keeps the draft and reason after a conflict and prepares a
comparison of its base revision, the current record and the draft. Under
**Review concurrent changes**, inspect the preview and explicitly choose current
or draft values for overlapping fields. **Use reviewed changes** updates the
draft; save separately. Preparing or selecting a resolution writes nothing.
Another change before saving still rejects the save and keeps the draft.

CLI users can prepare a draft with `--prepare --base-revision N` instead of
`--update`. This is three-way reconciliation of the saved base, current record
and draft, unlike exact update dry-run. Resolve overlapping fields with repeated
`--resolve FIELD=current` or `FIELD=mine`.
Submit the resulting changes with the returned snapshot/revision tokens through
the existing strict update command. Association IDs and revision pins are
compared together; unchanged associations keep their historical pins.
Prepared decision lists include `dossier_revisions`, a map from selected dossier
IDs to existing revision numbers. Keep this map when applying the preview so a
restored draft link retains the revision you inspected.

### Work on one dossier section

Bounded reads accept named IDs, positional IDs and `show`/`inspect`
with the same section/summary/citation controls, including `--revision N`.
Section and summary are distinct modes; summary and citation omission apply only
to reads. `--summary` bounds the read's body excerpt, not mutation output.
Unbounded inspection keeps its record envelope. Section edits still use
the ordinary revision workflow below.

Human section reads preserve the
selected heading's original level. Add `--body-only` to a selected
`--section ... --format text` read to export only its content as UTF-8 Markdown,
including nested headings, without the dossier title, version or selected heading.
It adds no final newline. The ordinary human display is not a replacement file:
copying its title/version/heading into `--file` would store that display metadata
as section content. JSON remains the default and keeps its existing fields.

Omit `--section` from a selected dossier
`--format text --body-only` read to export its entire authored body with the same
exact UTF-8 bytes and no added newline. Redirect output to a file when the source
contains terminal controls or Unicode formatting. `--title` also accepts a
replacement dossier title with `--update` through the ordinary revision guards.

In a dossier, choose **Edit section** beside an unambiguous heading. The existing
revision editor opens that section's content, including its subsections. It keeps
your draft after a failed save. Concurrent changes in other sections remain intact;
overlapping edits need an explicit choice in the preview before saving.

Use `dossier --dossier-id ID --section "Heading"` to read a bounded section;
`--update --file section.md --section "Heading"` replaces only that section's
content, with the usual snapshot, revision and reason requirements. Both reading
and replacing a section include its subsections. Headings inside fenced code are
ignored; repeated heading names reject ambiguous reads/updates. Other text,
line endings and evidence references are preserved. Prepared section drafts
start from the selected base revision, never a silently substituted current body.

**Scope warning:** selecting a top-level H1 can select nearly the entire dossier.
Replacing it also removes or replaces its nested headings and their content.
Use the exact narrower heading for a local edit, and inspect `--diff` before
`--update`. There is no direct-content-only selector; the subtree semantics are
the same for reading and editing.
Use `--diff --format text --section "Heading"` for a human preview that also
reports the selected heading level and number of nested headings, when present.
The warning describes selection scope; it does not decide whether replacing it
is appropriate. JSON/API comparisons and ordinary mutation output are unchanged.

Preparation can combine section text and ordinary metadata changes through the
same revision path; unrelated current sections survive. Python entrypoints and
result contracts are in the [automation reference](../AGENTS.md#51-research-api-lixityresearchapi).

#### Read, edit and verify a section

This Bash example uses invented notes in a new scratch directory.

```sh
cat > notes.md <<'MD'
# Harbour notes

## Timeline

The ferry leaves at dawn.

### Crossing

Allow two hours.

## Characters

Mira keeps the blue notebook.
MD
lixity research init --project ./section-demo --title "Section editing demo" --language en
lixity research dossier --project ./section-demo --title "Harbour notes" --file notes.md
```

Creation returns JSON. Replace `DOSSIER_ID` below with its full `dossier_id`.
Read the current section and record the displayed revision, then export the
editable content and a comparison copy of its sibling:

```sh
lixity research dossier DOSSIER_ID --project ./section-demo --section Timeline --format text
lixity research dossier DOSSIER_ID --project ./section-demo --section Timeline --format text --body-only > timeline.md
lixity research dossier DOSSIER_ID --project ./section-demo --section Characters --format text --body-only > characters.before.md
```

The first command prints:

```text
# Harbour notes

Revision 1

## Timeline

The ferry leaves at dawn.

### Crossing

Allow two hours.
```

`timeline.md` contains only the content below `## Timeline`. Edit that file,
retaining any nested headings you want to keep. For this example, replace it with:

```sh
cat > timeline.md <<'MD'
The ferry leaves at noon.

### Crossing

Allow three hours.
MD
lixity research dossier DOSSIER_ID --project ./section-demo --section Timeline \
  --file timeline.md --diff --format text
```

The preview reports `H2 'Timeline' includes 1 descendant heading` and shows
`The ferry leaves at dawn.` → `The ferry leaves at noon.` and
`Allow two hours.` → `Allow three hours.`. Inspect the whole diff, including
the unchanged neighboring heading. Compare first, then validate the intended write
against the revision you read:

```sh
lixity research dossier DOSSIER_ID --project ./section-demo --section Timeline \
  --file timeline.md --update --dry-run --expected-revision 1 \
  --change-kind correction --reason "Corrected synthetic ferry timing" --compact --format text
```

Exit 0 validates this request without writing. The compact preview prints the
following, with your full ID in place of `DOSSIER_ID`:

```text
Preview ready · would create revision 2 · DOSSIER_ID
Changed fields: body
```

Revision 2 is a candidate; a dry-run does not reserve revision 1. To save the same
reviewed request:

```sh
lixity research dossier DOSSIER_ID --project ./section-demo --section Timeline \
  --file timeline.md --update --expected-revision 1 --change-kind correction \
  --reason "Corrected synthetic ferry timing" --compact --format text
lixity research dossier DOSSIER_ID --project ./section-demo --section Timeline --format text
lixity research dossier DOSSIER_ID --project ./section-demo --section Characters --format text --body-only > characters.after.md
cmp characters.before.md characters.after.md
```

The write prints `Saved revision 2 · DOSSIER_ID`; it does not echo the dossier body.
The section read shows `Revision 2`, the noon departure and three-hour crossing.
`cmp` exits 0 without output: the sibling still contains exactly
`Mira keeps the blue notebook.`. Revision 1 remains readable with `--revision 1`.

If another writer changes this dossier after your read, the guarded update fails
without saving. Read the new revision and use the [draft conflict workflow](#resolve-conflicting-drafts)
with `--prepare --base-revision 1` to review your file against it; repeat comparison
and validation with the resulting reviewed revision. Other dossier revisions can
advance independently when `--expected-snapshot` is omitted. Adding that snapshot
also rejects unrelated archive changes.

### Edit the dossier preamble explicitly

`dossier ID --preamble` selects the exact source
before the first actual ATX heading. It does not invent an `Overview` heading or
match a real section with that name. In a heading-free body, it selects the entire
body. Read a draft with `--format text --body-only`; update with `--file` or
`--body` and the ordinary `--update`, revision/snapshot guards, reason and change
kind. `--dry-run`, `--compact` and draft `--diff` remain available. Replacement
preserves the existing heading and all following bytes, using the body's newline
style and a blank line before the first heading. An empty replacement clears the
preamble. Whole-dossier `--body-only` requires no section selector. Human dossier
output labels authored states as revisions. Missing attachment/section targets
now list actual heading candidates; selection remains exact and unambiguous.

### Compare a Markdown reading copy

Before updating a dossier from an ordinary Markdown reading copy, inspect the
body difference without changing the archive:

```sh
lixity research dossier ID --project ./novel --file notes.md --diff --format text
```

This compares the file's literal UTF-8 body with the current dossier body. It
does not infer equivalence from matching titles, tags or a successful audit.
The report identifies the compared dossier revision; exit 0 means the comparison
completed, not that the bodies are equal. Front matter, headings and whitespace
are part of that body, so deliberate differences remain visible. The command
does not synchronize files or update title/tag metadata.

For the exact body without display headings or an added newline, use
`dossier ID --project ./novel --format text --body-only`. To accept a reviewed
change, use the existing guarded update or the exported-draft workflow below.
There is no directory mirror, background watcher or deletion synchronization.

### Check a collection of reading copies

In **Research → Dossiers**, choose a collection and open **Check dossier versions**.
Select Markdown files, assign each file to its dossier and choose **Check now**.
The report names the compared revisions and shows literal text differences.
Filter the report to differing copies or unassigned dossiers. Open a differing
row to read its diff. Unused files appear in the summary. **Remember file assignments**
stores only the explicitly assigned filenames for this project and collection in
this browser. Select the files again on the next visit. Duplicate filenames need
manual selection. The check never updates a dossier, review decision or file.

For repeatable scripts, pass the same explicit pairs again. A pair accepts a
complete bare UUIDv4 or its canonical `urn:uuid:` form. Edit exports carry
their original project, record ID and base revision and can be supplied directly:

```sh
lixity research check-dossiers --project ./novel \
  --pair DOSSIER_ID ./reading-copy.md --draft ./exported-edit.md --format json
```

Add `--collection notes` to check membership and include unassigned members.
Without a collection, the report covers only the supplied files and returns
a null `collection`. The report identifies one archive snapshot, the current compared revisions and
each draft's exported base revision. Ordinary files are literal UTF-8 including
line endings. Differences are a completed check (exit 0). A file read or draft
error returns a partial report (exit 1). Use the existing single-file comparison
for a terminal diff.

### Download a dossier as PDF

Open a saved dossier in **Research → Dossiers** and choose **Download PDF**.
The same action is available when reading a dossier beside the manuscript or
opening a version from its history. The button identifies which saved version
it will download. If the project changes, reopen it and choose the version again.

The A4 document includes section bookmarks, saved notes, tables and pinned
source quotations, with a text summary of any saved places and routes.
For character dossiers this includes the chapter distribution and passages
saved in that version. Repeated copies of the same generated report are shown
once, including in PDFs from earlier versions. To include current manuscript
matches, review and save the analysis first. Use the dossier's attachment
controls for original media and the research view for current claim links.

### Edit an exported Markdown dossier

The archive remains authoritative. Export an
existing dossier, edit the file, preview reconciliation, then apply the reviewed
packet explicitly:

```sh
lixity research dossier ID --project ./novel --export-edit draft.md
# Edit draft.md, retaining its leading lixity-dossier-edit/1 JSON comment.
lixity research dossier ID --project ./novel --prepare --edit-file draft.md
lixity research dossier ID --project ./novel --prepare --edit-file draft.md \
  --output reviewed.json --change-kind correction --reason "Reviewed draft"
lixity research revise-batch --project ./novel --file reviewed.json \
  --apply --expected-snapshot DIGEST
```

Use the snapshot returned with the ready packet. The versioned packet binds the
reviewed project and snapshot; a later archive change requires another preview,
not substituting a newer digest. Applying reads the packet, not later edits to
the Markdown file. Export and packet output require new files outside the archive
and its internal `.lixity` directory. Existing files are never overwritten.
If another file takes the staging name, retry the export after checking
the destination directory. Leave unrelated temporary files in place.

`dossier show ID --export-edit draft.md` and the direct ID form
are equivalent. Explicit incompatible inspection/editing modes still fail.

For several related edits in one dossier, change all affected sections in a
single exported draft. For several dossiers, pass the draft paths together in
one command. You can also repeat `--edit-file` for each path.

```sh
lixity research dossier --project ./novel --prepare --edit-file voice.md structure.md \
  --output reviewed.json --change-kind correction --reason "Reviewed drafts"
```

Preparation checks the drafts against one snapshot. Unchanged drafts create
no operation, and one conflict prevents the packet from being written.
Apply the reviewed packet once, with its expected snapshot. Each affected
dossier receives at most one revision. For a single direct update,
`research dossier update ID` uses the same guards as `dossier ID --update`.
This whole-body draft detects concurrent body edits as a conflict; it does not
automatically merge independently changed sections. Resolve the preview explicitly.

The leading comment identifies the project, record and base revision. Its
`fields` object edits title, language, tags, geography and evidence IDs; the
remaining file is the exact body, including ordinary front matter and line endings.
Keep the exported identity fields unchanged. Changed overlapping fields need an
explicit resolution. Unchanged or conflicting previews create no packet; inspect
`has_changes` and `ready` in the result. This is an explicit round trip, with no
new-record import, file watcher, deletion synchronization or automatic repinning.
`ingest` retains source evidence; it does not import authored dossier drafts.

### Live manuscript metrics in a dossier

Place either marker on its own line in the Markdown body outside fenced or
indented code. Keep the notes where you want them to appear.

```markdown
## Style notes

The opening speeds up after the watchman speaks.

<!-- lixity:metrics corpus_summary -->

## Chapters

<!-- lixity:metrics chapter_table -->
```

The latest dossier view reads the saved manuscript and shares one measurement
across both blocks. Reopening a dossier can reuse that measurement when the
saved bytes and effective analysis settings still match. The summary shows
words, sentences, mean sentence length, quoted-word
share and LIX. The table shows counts, mean sentence length and quoted-word
share by chapter number. These are the same corpus measurements as in
[`lixity analyze`](../USAGE.md#lixity-analyze). A dash is an unavailable rate.

The workspace uses its selected manuscript and analysis language. The CLI
uses the manuscript in the explicit project's settings unless you pass
`--manuscript PATH`. The current dossier's `display_body` contains the live
view, while `body` and editable exports retain the authored Markdown. Reading
the view does not revise the dossier. Historical views and static reader/PDF
exports do not expand these markers from a current manuscript. Replace a
manually maintained table by selecting that text yourself and saving the
marker once.

### Read manuscript changes in Git

From your writing project, limit Git history to the manuscript paths when
reviewing prose. For an individual file, use `--follow` to include renames.

```sh
git log --follow -p -- manuscript.md
git diff BEFORE AFTER -- manuscript.md translations/en.md
```

Use the native dossier revision history for archived notes and evidence.
Keep the research archive together when backing up or restoring the project,
including its manifest history and pinned records. [Project backup and restore](../PROJECT_BACKUP.md).

### Keep a visual reference in a dossier

Choose **Add image**, select a local PNG/JPEG, describe it, and confirm retention
permission before saving. Caption, source title/URL, provenance note and section
are optional. Browser preview writes nothing; image capture and dossier revision
commit together or accept neither. A stale save requires refresh and review.
An open **Review links** view refreshes to show the saved revision. Earlier
assessments keep the versions they reviewed.
Saving a UTF-8 dossier body does not ingest its images: ordinary relative,
`file:` and HTTP(S) Markdown image paths are neither loaded as images nor retained.
Use **Add image**/`dossier-image` to capture and attach a local image, or reference
an already retained exact version with `lixity:image/SOURCE_ID/VERSION_ID`.

The current dossier record viewer also offers this
action. Its notes occupy a full-width reading column rather than a metadata
cell. An ordinary missing image reference offers **Choose image file**; saving
replaces that exact, unique reference in one new revision, leaving other text
untouched. Historical, explicitly pinned and exported views stay read-only.

Earlier dossier revisions retain exact image versions. Withdrawn/purged/missing
images show unavailable placeholders. Source-page URLs are metadata, never fetched.
Click an image to enlarge it. Escape closes the shared zoom viewer, which also
opens rendered diagrams. Images create no text passages,
linguistic scores, OCR or factual verification. Label generated/reconstructed
references in the caption and `context.provenance_note`; retain the actual source
of documentary photographs.

Limits are 16 MiB/image, 64 million pixels and 32 MiB for image-specific HTTP JSON.
Static PNG and supported 8-bit Huffman JPEG containers undergo signature,
structure and dimension checks, not full pixel decoding or authenticity checks.
Animated PNG, SVG and raw HTML images are unsupported; browser decoding can still
reject damaged pixels. Original bytes enter the ordinary audit/backup lifecycle.

For a joint capture/attachment, inspect the dossier and pass its exact tokens:

```sh
lixity research dossier inspect ID --project ./novel
lixity research dossier-image --project ./novel --dossier-id ID \
  --file ./reference.jpg --expected-snapshot DIGEST --expected-revision N \
  --allow-retention --alt "Describe the reference" --section "Location" \
  --context '{"provenance_note":"Generated visual reference; not a documentary photograph."}'
```

Omit `--section` to append. `--context` accepts a JSON object or local JSON-object
file. Ordinary `ingest --file reference.png --allow-retention` captures without
attachment. Python `ingest_image` does the same; `attach_dossier_image` requires
exact dossier snapshot/revision guards. Canonical destinations are
`lixity:image/SOURCE_ID/VERSION_ID` with UUID URNs. Purge identity metadata uses
record schema v2; unprovable older image associations remain missing.

`dossier --summary` keeps its short body excerpt
but reports image and media references from the entire selected dossier revision.
It no longer misses attachments placed after the excerpt.

For a paginated, read-only image inventory across active dossiers:

```sh
lixity research dossier-images --project ./novel --limit 100 --offset 0
lixity research dossier-images --project ./novel --dossier-id ID --limit 100
```

`dossier-images --json` explicitly selects its JSON
output. `dossier-image --compact` and `dossier-media --compact` return the existing
`research-revision-write-summary-local/1` receipt after saving, without copying
the dossier body. Image batch saves accept the same flag; batch `--dry-run`
continues to return its bounded `research-dossier-images-preview-local/1` receipt.

`research-dossier-images-local/1` reports exact dossier/source revisions,
the nearest real heading, source context, availability and retained SHA-256.
Ordinary Markdown image references are marked `unretained`; their destinations
are data, never loaded or imported. Code literals are excluded. `total` counts
image occurrences, not distinct sources or files; use `has_more` and `offset`
for remaining pages (maximum 200 per page). This is an accepted-record inventory,
not a scan of loose project folders or a gallery of unattached sources.
Original filenames are not reconstructed from source titles. License/credit
notes appear only when supplied in source context; no rights are inferred.
Identical retained bytes already share a hash-addressed blob. Distinct source
identities can still record different provenance; the overview does not merge
those identities merely because their bytes match.

To replace a unique ordinary image marker exactly where it occurs, pass the
overview entry's complete `reference` string as `dossier-image --replace-reference MARKER`
instead of `--section` (quote the marker as one shell argument).
Supply the selected file, explicit retention and reviewed
snapshot/revision as above. The CLI reuses the same atomic backend operation
as the image placeholder action. Ambiguous, missing or code-only markers fail
without accepting a new source or dossier revision. Existing captions outside
the marker are not deleted. Moving/removing retained pins can use the ordinary
reviewed dossier/section edit or grouped revision workflow; do not ingest
another copy merely to move an existing pin.

Storage-full/user-quota CLI failures additionally identify temporary storage
(`TMPDIR`, `TEMP`, `TMP`) as a possible cause. Free filesystem space alone does
not establish remaining user quota. Check both the project and temporary
filesystems; the diagnostic does not authorize deletion or automatic repair.

For batch attachments, `dossier-image --batch FILE`
accepts an explicit `research-dossier-image-batch/1` JSON manifest with an
`items` array. Each item contains `file` and optional `alt`, `caption`, `title`,
`context`, `origin_url`, `section` or `replace_reference`. Section and replacement
are mutually exclusive. Relative file paths resolve beside the manifest, not the
project or terminal directory. This is not automatic Markdown scanning or
semantic assignment of an image to a dossier.

```json
{
  "schema_version": "research-dossier-image-batch/1",
  "items": [
    {"file": "plan.png", "alt": "Synthetic plan", "section": "Location"},
    {"file": "detail.jpg", "alt": "Synthetic detail", "section": "Evidence"}
  ]
}
```

```sh
lixity research dossier-image --project ./novel --dossier-id ID \
  --batch ./photos/batch.json --expected-snapshot DIGEST --expected-revision N \
  --allow-retention --dry-run
```

Preview validates every file and placement but publishes nothing. Its
`research-dossier-images-preview-local/1` receipt reports planned count, byte
total, hashes and candidate revision, not accepted source identities. Omit
`--dry-run` to apply against the same reviewed snapshot/revision. All captures
and **one** dossier revision commit together or none do; another writer rejects
the entire batch. An optional per-item `sha256` binds the previewed image bytes
when applying. Without it, application reads the currently selected file bytes.
Limits are 100 PNG/JPEG items, 128 MiB aggregate source bytes, 16 MiB per image
and a 1 MiB manifest. Source identities remain distinct for distinct provenance;
hash-addressed blobs deduplicate identical bytes. This batch is for one dossier;
multi-dossier operations and an interactive batch gallery are not implemented.

### Retain a PDF or video in a dossier

Choose **Add PDF / video** in the same dossier
toolbar. Select a local PDF, MP4 or WebM, provide an accessible description and
confirm retention. Existing files in your project's folders can be selected
directly; their original bytes and paths are not modified. Source title,
provenance note, original-page URL, caption and destination section use the
same controls as images. Capture and dossier revision remain one guarded
transaction. Cancel retains nothing.

PDFs appear as document cards with an explicit open/download action, not an
embedded active document. Videos use native controls without autoplay or
automatic preload, with an original-file download alongside. Playback depends
on the browser's codecs; a container accepted for retention may still fail to
play, in which case the UI reports that failure and keeps the download.
These components are shared by dossier sections, exact historical versions,
source details and reading-website exports.

The file limit is 50 MiB; media-specific HTTP JSON has a 72 MiB transport ceiling.
Checks cover PDF header/end markers, MP4 top-level boxes and WebM container
structure. They do not establish document validity, codec decodability, safety,
authenticity or redistribution rights. These attachments create no extracted
passages, transcription, OCR or linguistic scores. Ordinary PDF `research ingest`
still performs the existing extraction workflow.
Refreshing a retained-only PDF through that workflow adds a new source version
with extracted passages; the earlier dossier pin remains unchanged.

Python `ingest_media` retains an unattached file; `attach_dossier_media` accepts
the same snapshot/revision guards and placement fields as `attach_dossier_image`.
`read_media` requires explicit project, source and version identities.
CLI `research dossier-media --file note.pdf` (also MP4/WebM) accepts the same
explicit project, retention, snapshot/revision, description and placement flags
as a single image attachment, including exact ordinary-marker replacement.
It does not extract PDF text or transcribe video; there is no media batch flag.
PDF/video pins use ordinary Markdown image syntax with destination
`lixity:media/SOURCE_ID/VERSION_ID`;
PNG/JPEG pins and their existing API keep `lixity:image/...`. Dossier read
envelopes add a separate `media` array without changing `images`.
The ordinary CLI `research ingest --file clip.webm --allow-retention` can also
retain local videos without fabricated text extraction.

Video and retained-only PDF attachments opt into record/manifest schema v9.
Older archives and accepted record bytes are not migrated; once an archive contains these, older clients
that do not understand v9 reject it. Audit, backup/restore, withdrawal and purge
use the existing source lifecycle. As with images, withdrawal hides display
URLs but does not erase retained bytes: explicit exact-version reads remain
available for local inspection until purge.

Reading websites include original files only with the separate source-file
choice. A publication profile selects which dossier/section is exposed; internal
source-context notes are not publication content. Put required public image or
video credits and license information in the selected caption/body before
sharing. A Wikipedia/Wikimedia origin does not by itself remove attribution or
share-alike conditions, and Lixity does not infer permission from that origin.
No project folder is scanned and no URL is fetched automatically.

### Correct retained media provenance without reattaching

`research media-context` corrects `origin_url`
and/or `provenance_note` for a selected retained image, video or retained-only PDF.
Use the exact source/version identifiers from the selected dossier and preview
before saving:

```sh
lixity research media-context --project ./novel --dossier-id DOSSIER_ID \
  --source-id SOURCE_ID --source-version-id VERSION_ID \
  --expected-snapshot SNAPSHOT --expected-revision 3 \
  --context '{"origin_url":"https://example.org/source","provenance_note":"Credit and license supplied by the source; verify rights separately."}' \
  --reason 'Correct attribution' --dry-run
```

Remove `--dry-run` to accept the reviewed correction. The bounded JSON receipt
reports old/new source-version pins, context and the number of matching
occurrences. A new context version shares the same source identity and retained
blob; it does not duplicate media bytes. All active occurrences of the selected
pin in this dossier change atomically. Other dossiers, captions and alternative
text remain unchanged. Snapshot/revision guards reject stale writes. Repeating
an unchanged correction creates no revision. JSON `null` clears a supplied field;
other context fields are preserved. There is no separate verified-license field:
license/credit statements belong in `provenance_note` and remain author evidence.
PDFs with extracted text require their text-provenance workflow and are refused
here rather than losing extraction lineage.

`dossier-images --missing-provenance --json` filters image occurrences missing
`origin_url` or `provenance_note` before pagination. Each entry lists absent fields
in `provenance_missing`. This is a presence check, not license validation; it
includes ordinary/unavailable image references and does not audit PDF/video credits.

### Review decisions and save related revisions together

**Review** lists structural candidates: dated/unlinked decisions, old pins and
withdrawn references. **Affected dossiers** shows explicit direct/claim-based
links, section outlines and pinned/current revisions. CLI equivalents are
`research decision-impact --decision-id ID` and `research review`.
These reports do not find every affected passage, infer contradictions, verify
history or rewrite documents. Old pins may be intentional; audit is separate.

`stale_dossier_pin` means that a saved association names an earlier dossier
revision. It does not mean that its decision is wrong or that an update was
approved. Inspect the link's direct or claim-based origin and the two revisions
before preparing an explicit pin change in the owning decision or claim.
**Mark as applied** records an assessment; it does not retarget those links.
Atomic change sets can save reviewed revisions together, but a guided bulk-pin
review or `review --resolve-all` is not implemented.

**Read decision with dossier** opens a
reversible comparison inside **Review** or **Affected dossiers**. It reads the
exact latest saved decision and dossier versions named by that report. When an
earlier assessment exists, its dossier version is separately available; the
assessment labels both acknowledged versions. The columns stack on narrow screens.
The relation concerns the whole dossier: no affected passage or semantic diff
is inferred. Closing the comparison saves nothing. **Mark as applied** and
**Reopen review** remain explicit snapshot/revision-guarded acknowledgements;
failed, unavailable or stale reads do not establish that anything was verified.

Long dossiers have a **Sections** list generated from their actual rendered
headings, Notes, linked Claims and Citations. Close/reopen the native list; a
compact current-heading link remains within the dossier while scrolling and
returns to that list. Heading links use the existing scroll/reveal behavior,
including an active source-text preview. Places and routes have their own
destination in the contents. Local heading IDs last for that accepted
rendering; saved record/revision references are unchanged.

For a human-readable daily manuscript check, use the existing explicit format:

```sh
lixity research review-manuscript --project ./novel --format text
lixity research reconcile-manuscript --project ./novel --format table
```

Reconciliation previews write nothing. These commands keep JSON as their default
for automation; `--json` selects it explicitly. No new token, UUID workflow or
writer lock is needed merely to choose a human output format.

Choose **Add to change set** in the editor, then **Review change set** to inspect,
edit or remove queued drafts and reasons before saving together. Failed/stale
saves preserve drafts for review. Drafts exist only in that browser tab and are
lost on reload. After an uncertain network result, inspect history before retrying.

```sh
lixity research revise-batch --project ./novel --file changes.json
lixity research revise-batch --project ./novel --file preview.json \
  --apply --expected-snapshot DIGEST
```

Input is an operations list or `research-revision-batch-local/1` preparation
envelope; each operation has `kind`, `id`, `expected_revision`, `changes`,
`change_kind` and `reason` (or `kind: "decision_acknowledgement"` with
`decision_id`, `dossier_id`, `expected_decision_revision`,
`expected_dossier_revision`, `status` and optional `note`; `manuscript_claim_link`
also accepts source-verified combined `anchor` + `manuscript` updates).
Preparation writes nothing. Apply validates all
operations before one commit; invalid inputs/races accept none. Duplicate IDs
and references to revisions created by that same batch fail. Existing evidence
and explicitly pinned references stay intact. A versioned preparation envelope
must match the selected project and its reviewed snapshot at application; a raw
operations list uses the explicitly supplied snapshot guard.

### Mark a decision as applied to a reviewed dossier

**Mark as applied** records your assessment for exact linked decision/dossier
revisions; **Needs another check** reopens the pair. Neither inspects prose nor
establishes semantic consistency. Later changes make the acknowledgement stale.
The UI updates your matching controls/counts after success; external changes
still require explicit refresh. Outdated pins/withdrawal warnings remain.

```sh
lixity research mark-applied --project ./novel --decision-id DECISION \
  --dossier-id DOSSIER --expected-snapshot DIGEST \
  --expected-decision-revision 2 --expected-dossier-revision 4
```

`reopen` takes the same guards; both accept `--note`. Stale/foreign targets write
nothing. Events form an explicit supersedes chain, not wall-clock ordering.
The first acknowledgement opts into record/manifest v5; accepted earlier bytes
remain intact. See [archive compatibility](#limits).

### Keep places and journeys in a dossier

Use **Places and routes** in the existing dossier
editor to add named points, paths and areas, with descriptions, periods, actors
and transport choices. Import supported GeoJSON or enter coordinates in the form.
The [harbour example](examples/harbour-geography.json) contains deliberately
fictional positions and journeys. Field help, `research dossier --help` and
`research schema` describe the supported inputs; ordinary revisions and backups
retain them with the dossier.

#### Find a place with a local Tachyon index

In **Places and routes**, open **Find a place** and search the optional local
Tachyon index. Compare the returned names, place context and coordinates. Choose
a point to add it to the editor draft, check it in the sketch and save the
dossier when ready. An accepted point keeps its OpenStreetMap reference and
index date in its editable description. Match ranking can return unrelated
places. A modern match provides a location suggestion and historical
identification still needs dated evidence. Manual entry and GeoJSON import
also work for fictional places and uncertain locations.

The application sends only the query to the configured loopback server and
stores a point only when you save the dossier. See
[optional local providers](../INSTALLATION.md#optional-local-providers) for index
setup. [OpenStreetMap attribution and license](https://www.openstreetmap.org/copyright).

#### Exchange geography with RustGIS

In the dossier editor, expand **Places and routes** and choose **Download
GeoJSON**. The file contains the geography in the editor draft. Open it as a
layer in RustGIS, edit the places or routes, and export the layer as GeoJSON
using WGS84 longitude and latitude. Import that file into the Lixity editor,
review the replacement draft and save a new dossier revision explicitly.

The editor accepts RustGIS 0.8.0 layer exports with a collection name and
integer feature IDs. It omits those transport fields and decodes JSON-text
actor and waypoint lists before applying the existing dossier validation.
Retain each feature's label and keep waypoint labels in coordinate order.
The import accepts points, lines, polygons and unplaced entries within the
dossier limits. Other layer formats, added attributes, unsupported geometry
and invalid values require preparation before import. The CLI's dossier
geography input still takes the canonical Lixity feature collection.

To include a map image in a reading website, prepare the layout in RustGIS
and export a PNG. Attach the reviewed PNG through the
[retained image workflow](#keep-a-visual-reference-in-a-dossier) and select it
for publication. Record the map's sources and attribution in the dossier.
The retained image and its source pin are separate from the interactive map.
[RustGIS data formats](https://rustgis.app/user-guide/data-formats/) ·
[RustGIS layouts](https://rustgis.app/user-guide/layouts/)

To enter a route in the native UI:

1. Open the dossier's edit dialog, expand **Places and routes**, and choose
   **Add place or route**. Name the journey and select **Route (line)**.
2. Enter one longitude/latitude pair per line, in travel order. Enter
   `11.10, 46.70` followed on the next line by `11.12, 46.71`. For decimal
   commas, separate the numbers with a space as in `11,10 46,70`.
3. In the optional details, enter waypoint names in the same order, one per
   coordinate, and optionally add transport, people and period. Save the dossier.
4. Select the route on the dossier map or in its numbered list. Frame the
   selection to see the whole line; **Details** opens its geographic entry.

The line joins the supplied coordinates. It does not snap to roads. There is
currently no click-to-draw editor, route playback or animated journey. A map
feature's name is not an automatic link to a matching prose heading.

Coordinates are finite WGS84 longitude/latitude pairs. The
numbered sketch and interactive Leaflet vectors work offline. Maps open with OpenStreetMap. Turn off the background or choose the sketch for
offline use; tile requests disclose the viewed area and client IP to the provider
and stop outside the visible map/project context. The optional place search resolves points. Journeys still use the coordinates
you supply as a sketch of the route. Attached map images
remain separate evidence, not georeferenced backgrounds; unknown geometry stays
unplaced.

Only a geographic save opts into record/manifest v8. Later revisions remain v8
even after removing geography; reading ordinary dossiers preserves their older
encoding. Older readers cannot open v8 archives. Section edits affect prose only,
not the dossier's geographic data.

Select an object in the map or its list to read
its context and frame it. UI help and CLI `--format text` explain the measurements.
Response-only `geography_summary` (`research-geography-summary-local/1`) is
derived from the selected revision, separate from retained v8 records.

<a id="zotero-desktop-bridge-since-v1190"></a>
## Zotero Desktop bridge

Zotero owns the source library and its editable metadata, reading and notes.
Lixity retains explicitly selected evidence versions and authored project records;
these are stable captures, not a second synchronized library. Use **Open in Zotero**
to return to the source. Enable Zotero's **Settings → Advanced → Allow
other applications on this computer to communicate with Zotero**. No account,
cloud API key, plugin or additional Python dependency is required. The bridge
reads the local API and never writes Zotero's database or library.

```bash
# Preview pages; use the returned next_start as --start for further pages.
lixity research zotero --project ./novel --library users/0 --collections
lixity research zotero --project ./novel --library users/0 --query "history" --limit 20
# Replace illustrative keys and SERVER_ID with preview results.
lixity research zotero --project ./novel --library users/0 --collection-key ABCDEFGH
lixity research zotero --project ./novel --library users/0 --item-key ABCDEFGH
lixity research zotero-ingest --project ./novel --library users/0 --attachment-key JKLMNPQR --expected-server-id SERVER_ID --allow-retention --dry-run
lixity research zotero-ingest --project ./novel --library users/0 --attachment-key JKLMNPQR --expected-server-id SERVER_ID --allow-retention
lixity research reindex --project ./novel
```

Every call requires an explicit project and library. Use `users/0` for the local
user library or `groups/<numeric-id>` for a locally available group library.
Preview returns `research-zotero-local/1`, metadata and an instance `server_id`.
An item preview includes a page of attachments. Collections are paged in batches
of 100; item pages accept a limit of 1–100. `next_start` is a continuation hint,
not a total count; a final full page may lead to an empty page. External metadata
and notes remain untrusted evidence.

Capture selects one locally available PDF, UTF-8 text, Markdown, PNG or JPEG
attachment. Images use the visual capture pipeline and produce no text passages.
The existing ingestion pipeline retains stable bytes, the parent title and origin
URL. `provenance_note` records a bounded summary of creators, date, parent and
attachment versions. `context.external_reference` separately records provider,
server identity, library, parent/attachment keys and versions. This is not a
lossless bibliography export. Invalid URLs or overlong metadata fail without
publishing a capture. Language comes from the flag or project, not Zotero metadata.
Audio, video and unsupported attachments remain in Zotero. Image capture does
not interpret depicted places, extract map coordinates or establish authenticity.
Scanned PDFs require locally installed Tesseract or a configured OCR worker.
See [local OCR setup](#use-local-ocr-without-a-worker-service).

A repeated capture of the same instance/library/attachment finds its existing
active source. Identical bytes and context are a no-op, rather than a duplicate.
If the capture changed, explicitly pass its Lixity `--source-id` to refresh it.
The attachment identity must match; existing source criticism and tags are
preserved. Changed captures preserve earlier citations. A changed research
snapshot fails the operation instead of overwriting concurrent work. Titles and
languages retain the existing source-refresh restrictions. There is no automatic
background synchronization or content-based deduplication across different items.

Structured identity and safe refresh require the server identity provided by
Zotero 10 or later. An older client supporting the local endpoints may create
an unstructured CLI/Python capture, but safe refresh and identity deduplication
are unavailable. The browser requires a previewed server identity for capture.

The research dashboard lets users choose a library and collection, search items,
inspect attachments, open originals in Zotero and capture or refresh selected
eligible attachments after confirming retention. It marks captured attachments
and metadata-version changes. This indication is not a comparison of file bytes.

**Open in Zotero** uses the `zotero://` URL protocol: the Zotero installation
registers that handler for the desktop account, and the running or newly started
Zotero app selects the item. If a click has no effect, the protocol handler is
missing — for example with a manually installed or portable copy; update or
reinstall Zotero's desktop integration. This link is independent of the local API.
The local-import form stays available alongside Zotero. Standalone projects
can also import local sources through the CLI or Python API.

The bridge uses GET requests to `127.0.0.1:23119`, with a 10-second socket timeout,
bounded responses, no proxies or redirects. Files must resolve to local regular
files; download cloud-only attachments in Zotero first. Dry runs require retention
consent and validate/extract input, but leave the research store unchanged.
Temporary capture files are removed afterward. Do not grant retention merely
because a file is visible in Zotero: visibility is not redistribution permission.

Python entrypoints are `lixity.research.zotero.collections`, `.browse` and
`.ingest`, with explicit `project` and `library` arguments. They are independent
of manuscript analysis. Standard research export includes retained captures and
provenance, not the external library. Use the paired backup below for both stores.

<a id="literature-acquisition-workflow-url--zotero-reference--attachment--evidence"></a>
### Literature acquisition

A saved reference is metadata, not a retained PDF. Download an attachment in
Zotero, inspect it with `research zotero --item-key ITEM_KEY`, then capture the
selected attachment with the preview's server identity and retention permission.
`zotero-ingest --item-key ITEM_KEY` captures eligible attachments as a
batch. Finally search the retained passages and cite/link the one you reviewed.
Each step has a distinct result; a catalogue entry alone supplies no evidence.

### Additive migration to Zotero

```sh
lixity research zotero-export --project ./novel --output ./zotero-import --allow-retention --dry-run
lixity research zotero-export --project ./novel --output ./zotero-import --allow-retention
```

The destination must not exist. Export produces `library.ris`, `files/` and
`migration.json` (`research-zotero-export-local/1`). It selects the newest active
capture for each active source; withdrawn sources/captures are excluded. Original
bytes, source IDs, context and SHA-256 hashes are retained in the bundle. RIS
contains title, language, tags, origin URL and provenance notes, with an explicit
`lixity-source:<UUID>` tag and attachment file URI. Keep the reviewed bundle at
its exported location while importing RIS: attachment URIs are absolute.

Import `library.ris` through Zotero's import workflow and check its attachments.
This is additive: it neither deletes old Lixity evidence nor reconciles duplicate
Zotero imports. To bind an existing Lixity source, run `zotero-ingest` with its
`--source-id` and the imported attachment key. The parent must retain the exported
migration tag and the attachment bytes must exactly match the current capture.
Binding updates capture provenance while preserving source IDs and older citations.
A filename, title or similar text is never enough to establish this identity.

Before retiring duplicate workflows, compare active source counts and bindings,
audit the research archive, resolve representative old citations, and verify a
paired restore. A successful export is not proof that a project's migration has
finished. Preserve the pre-migration backup until restoration has been tested.

### Paired Zotero/research backup and restore

<a id="backup-scope-comparison"></a>

Use the [backup scope comparison](../PROJECT_BACKUP.md) if the same recovery
plan needs a manuscript or project assets.

Close Zotero before starting. `--confirm-zotero-closed` is the caller's explicit
confirmation. Use Zotero's **Settings → Advanced → Show Data Directory** to find
the directory containing `zotero.sqlite`. The [Zotero data directory guide](https://www.zotero.org/support/zotero_data)
explains the location and contents.

```sh
lixity research zotero-backup --project ./novel --data-dir /path/to/Zotero --output ./paired-backup --confirm-zotero-closed
lixity research zotero-restore --from ./paired-backup --to ./restored-pair
lixity research audit --project ./restored-pair/project
```

Both destinations must be new; existing directories are never overwritten.
The bundle contains `research.tar.gz`, a copy of the Zotero data directory, and
`BACKUP.json` (`research-zotero-backup-local/1`) with SHA-256 checksums and sizes.
Backup audits research and checks that Zotero files remain unchanged during
copying. Restore checks the complete inventory, checksums and research archive
before publishing `project/` and `zotero/` beneath the new destination. It does
not switch a running Zotero instance or restart Lixity.

Symlinks and special files are rejected; the paired inventory is limited to
10 GiB. External linked attachments, manuscripts and application profiles are
excluded. Use Zotero stored attachments for self-contained media backup, and
back up excluded project material separately. Verify the restored Zotero data
in a separate instance before adopting it. Open a representative stored
attachment and check an existing Lixity citation in the restored project. Rebuild
the search cache if needed with `lixity research reindex --project ./restored-pair/project`.

<a id="search-current-authored-records-since-v1190"></a>

## Search current authored records

The default CLI, Python and HTTP search covers source passages and returns
`research-search-local/1`. Select `--scope all`, `dossiers`, `claims` or
`decisions` to include current authored records with a typed
`research-search-local/2` response:

```sh
lixity research reindex --project ./novel
lixity research search --project ./novel --query "inspector" --scope all --format text
lixity research search --project ./novel --query "inspector" --scope decisions
```

Use `--format text` to review previews and copy passage or record IDs in the
terminal. Open the full source passage with `research cite --passage PASSAGE_ID`
in the same project. JSON remains the default CLI output.

Python: `api.search("./novel", "inspector", scope="all")`.
HTTP: `POST /api/research-search` with `{"query":"inspector","scope":"all"}`.
The dashboard defaults to **All records** and offers the same type filters.
Its details button opens the existing record history with the current revision.
Press Enter in the search field or use **Search** to submit the
same query. Highlighted excerpts preserve the source's literal text, including
ampersands and angle brackets.

Source hits have `kind: "passage"` and retain their citation fields. Authored
hits have `kind`, `record_id`, `revision`, `title` and a plain-text `excerpt`;
they have no `passage_id` and cannot be used as source citations. Claim hits
include the author-selected `confidence`; decision hits include
`deviation_from_fact`. A match does not make a claim verified or a proposal final.

The shared disposable FTS5 catalogue indexes current dossier bodies/tags, claim
statements/tags/scope, decision rationales/plot impact, and their titles. It does
not index revision history or revision reasons. `all` also indexes source titles
and current source passages. Titles receive extra ranking weight; scores are
lexical relevance, not authority. Query words must all occur in one record;
there is no semantic search, identity resolution or automatic contradiction
resolution. The result limit applies across all matching types. Use type filters
when numerous source hits obscure authored records.

The browser and CLI can rebuild a missing, stale or unreadable catalogue. Use
`--strict` to require an existing, readable and current index in the CLI. Python
defaults to strict behavior and accepts `ensure_fresh=True` to allow a rebuild.
The JSON `warnings` field reports a successful refresh and suggests `--scope all`
when the default `sources` search returns no passage hits. In text output, the
suggestion accompanies the empty result and the refresh appears on stderr.
The [data model](DATA_MODEL.md#search-database-and-deletion) describes the
snapshot and transaction checks that back these results.

### Batch ingestion and non-interactive progress

- **Batch ingest**: Pass multiple files to `lixity research ingest --project ./p --file a.pdf b.txt --allow-retention`.
  It returns `research-batch-ingest-local/1` detailing per-item outcomes (`succeeded`, `failed`, `items`), ensuring
  partial batch success is preserved even if one file fails validation.
- **Progress reporting**: Add `--progress` to `ingest` or `zotero-ingest`. Phase notifications with elapsed
  seconds are streamed to `stderr`, keeping `stdout` strictly machine-readable JSON.
  These are phase-boundary notifications, not periodic heartbeats, JSONL events
  or a per-page stream during worker inference.

<a id="section-bounded-dossier-inspection-and-revision"></a>
For bounded dossier reads/edits use the [section workflow](#work-on-one-dossier-section).

### Claim-evidence matrix export

`research matrix --format md|csv|json` connects claims, evidence, dossiers and
decisions. The dashboard and HTTP export use the same report. Support counts
summarize authored links, and `deviation_from_fact` records an author's explicit
choice; neither is a factual truth score.

## Python API

```python
from lixity.research import api

api.init("./novel", title="Novel research", language="en")
capture = api.ingest("./novel", "notes.txt", allow_retention=True)
results = api.search("./novel", "reading room", limit=5)
# Inspect a returned passage before using api.cite or linking it to a claim.
```

The project argument is mandatory; research discovers no manuscript and reads no
analysis thresholds. `lixity build` neither imports sources nor refreshes research
indexes. The [automation reference](../AGENTS.md#51-research-api-lixityresearchapi)
covers public entrypoints and envelopes.

## Analyze a retained source

Use the explicit source ID returned by `research sources` to analyze retained
text independently of the manuscript:

```sh
lixity research analyze --project ./novel --source-id SOURCE_ID
lixity research dashboard --project ./novel --source-id SOURCE_ID > source-report.html
```

The first command returns JSON; the second writes a standalone HTML report to
stdout. Add `--version-id VERSION_ID` to inspect an earlier available capture. Retained images, videos and PDFs attached without extraction have no text
analysis. To compare source vocabulary with a manuscript, use the separate
comparison workflow below.

Source analysis uses the shared engine, selected archived version/language and
explicit overrides. Both commands accept `--thresholds` as inline JSON or an
explicit UTF-8 JSON file. Inline objects and arrays are parsed directly. The
CLI bounds structured JSON inputs and authored dossier files to 32 MiB and
rejects files that change during the read. Its interpretation is `source_internal`, with
`context_status: user_supplied_unverified`; manuscript settings are not inherited.
`baseline_coverage.estimable_features` counts features whose standardized
comparison is available under the active style schema, excluding insufficient
chapter samples and zero-MAD references.
Period, place, genre, translation and language context do not validate a source or
make it a manuscript style baseline. Local title/tag filters search only loaded
metadata; use archive search for retained text.

### Cross-corpus comparison and evidence grounding

`compare` requires an explicit source and manuscript. In the workspace, open
**Research → Sources**, select a retained text source, then choose
**Compare vocabulary with manuscript**. The action compares the current source
capture with the loaded manuscript. Open a pinned quotation to read its exact
historical version.
The CLI accepts the manuscript as a positional path or via `--manuscript`.
Omit it when `--project` points to a project with an explicit manuscript
setting.

The comparison produces a separate report. With matching resolved language
profiles it measures lexical Jaccard/overlap, shared/exclusive terms, signed full
$2\times2$ Dunning $G^2$ keyness, register contrasts and per-chapter occurrences
per 1,000 words. Grounding describes where source vocabulary occurs in the
manuscript. Factual support and chronology require review of the evidence itself.
The term-list limit controls the number of reported rows.

```sh
lixity research compare --project ./novel ./novel/manuscript.md --source-id SOURCE_ID \
  --format md --output ./grounding-report.md
```

Counts share core prose scope: body paragraphs, lists and blockquotes, excluding
code/comments/footnote definitions. With chapters, headings/front matter/appendix
are excluded; otherwise remaining document prose is used. Comparison uses code-
default parsing and the archived source language; it does not inherit custom
project `chapter_regex`/`appendix_marker`. Inspect the chapter trace before
comparing with a differently configured dashboard.

The CLI uses explicit `--language` first, otherwise the selected
project's root-local `language`, otherwise English. Root `lixity.toml` overrides
root `[tool.lixity]`; ancestor, user and nested manuscript settings are excluded.
The archive's project language is not a fallback for a missing analysis setting.
Use `--language auto` to request detection explicitly, or set
`language = "auto"` in the selected root. A required malformed, unreadable or invalid language
configuration fails instead of silently using English or `generic`. Supplying
both a manuscript path and `--language` needs no project configuration read.
The Python API keeps its English default unless `language` is supplied. Check
the returned `manuscript_language`, `lexical_comparable` and comparison limits.

A profile match indicates that both inputs use the same counting rules. Two
`generic` inputs can contain different languages. When the resolved profiles
differ, the comparison (`schema_version: "research-comparison-local/2"`) keeps
per-side raw counts (`source_tokens`, `source_content_words`,
`manuscript_tokens`, `manuscript_content_words`, `source_vocabulary_types`,
`manuscript_vocabulary_types`, per-chapter `words` and `content_words`, and
per-side `register_contrast` measurements), sets `meta.lexical_comparable: false`
and `cross_language_lexical_comparison` in `comparison_limits`, and returns
`null` / `[]` for cross-corpus lexical overlap and similarity
(`shared_types`, `source_exclusive_types`, `manuscript_exclusive_types`,
`jaccard_similarity`, `overlap_coefficient`, `top_shared_terms`,
`top_source_exclusive`), Dunning $G^2$ keyness lists (`source_key_terms`,
`manuscript_key_terms`), `register_contrast[*].delta`, and per-chapter
`overlap_types`, `overlap_tokens`, `grounding_density`, `top_terms`, and
`key_terms_present`. The Markdown renderer displays `–` for those unavailable
cells alongside the limitation notice. Historical `research-comparison-local/1`
outputs remain valid in saved exports, while live comparisons emit `/2`.
Guiraud/register contrasts depend on length, language and discourse mode.
Matching a source is not a writing-quality objective.

## Storage, lifecycle and recovery

Keep the accepted store and its backups intact. Use [Export and restoration](#export-and-restoration)
for backup verification and the [local data model](DATA_MODEL.md#authority-and-identity)
when inspecting archive files.

- `research/project.json`: immutable initial project configuration.
- `research/revisions/`: immutable, schema-checked records.
- `research/blobs/`: SHA-256-addressed original source bytes and extracted text; originals are not normalized.
- `research/manifests/`: complete, gzip-compressed snapshots; `research/HEAD.json` selects one.
- `research/storage.json`: physical storage layout marker; canonical JSON hashes remain unchanged.
- `.lixity/research/`: disposable catalogue and writer lock.

### Withdrawal vs. purge

- **Withdrawal (`withdraw`)**: Preserves the audit trail and archived source text,
  records a tombstone in the manifest, excludes the source or version from default
  search, and marks existing citations as `availability: "withdrawn"`. Analysis
  fails closed for withdrawn sources.
- **Purge (`purge`)**: Permanently removes source records, extraction records,
  and passage records from the store and unlinks unshared original blobs. Citations
  for purged passages fail closed with `ResearchError`. Supports `--dry-run` to preview
  affected records and blobs before deletion. Authored dossiers and evidence
  links remain for their audit trail, but their purged citations are marked
  `availability: "purged"` and expose no deleted quotation text.

Original files and extracted text can share exact bytes across sources. The
purge plan checks both kinds of blob reference, preserves shared bytes and
removes unshared extraction text as well as originals. A dry run's
`deleted_blobs` lists the files it would remove.

`withdraw` also retires a dossier through the same
tombstone mechanism. In the active dossier details or current revision viewer,
choose **Withdraw dossier**, review the effect and confirm. **Discard draft**
in **New dossier** and **Discard changes** in the revision editor clear the
unsaved form. For the CLI, inspect the revision and snapshot, preview, then
repeat the command without `--dry-run` to accept the retirement:

```sh
lixity research dossier inspect DOSSIER_ID --project ./novel
lixity research withdraw --project ./novel --dossier-id DOSSIER_ID \
  --expected-revision REVISION --expected-snapshot SNAPSHOT \
  --reason "Consolidated into the reviewed dossier" --dry-run
```

Both guards must still match when saving. The dossier disappears from active
lists and search; its bytes, evidence, associations and backups remain. Explicit
revision reads, history and saved-revision comparisons remain available and
identify the withdrawal. Current reads, edits, new associations/repins, image
attachments and fresh acknowledgements reject retired dossiers. Existing pins
survive unrelated revisions of linked records.

`supersession` describes an ordinary revision's intent; it does not retire a
dossier. Retirement does not create a replacement link or merge records. Source
withdrawal and purge keep their existing contracts.

## Export and restoration

Use this archive to recover accepted research. To recover a manuscript and its
research together, use [project backup and restore](../PROJECT_BACKUP.md).

```sh
lixity research export --project ./novel --output ./backup-novel.tar.gz
lixity research restore --from ./backup-novel.tar.gz --to ./restored-novel
lixity research audit --project ./restored-novel
```

Export packages accepted history, manifests and retained source bytes. A root
`lixity.toml`, when present, is included whole after validation. Review it for
credentials and machine-specific paths before sharing an archive. Manuscripts,
`pyproject.toml`, search indexes, locks, Zotero and application profiles are
outside this archive's scope. The [paired backup](#paired-zoteroresearch-backup-and-restore)
adds the Zotero data directory.

`EXPORT_MANIFEST.json` records SHA-256 and byte lengths. Restore requires a new
or empty directory and validates paths, checksums, sizes, contiguous history and
project identity before publishing the store. The `research/` directory and any
included `lixity.toml` are placed separately. Inspect the destination before
retrying if publication reports an error. Rebuild the disposable index when
needed with `lixity research reindex --project ./restored-novel`.

Choose a new output outside `research/` and `.lixity/research/`. Export can
replace an existing file. It holds the project writer lock while copying the
accepted snapshot into a verified candidate and enforces the 10 GiB uncompressed
limit, including the manifest. A failure before replacement preserves the
previous output. If the command reports publication with uncertain durability,
inspect and restore-test that output before retrying. The [archive model](DATA_MODEL.md#backup-validation-and-publication)
describes backup validation and publication. Verify a restored copy with an
audit and a representative retained citation.

Restore checks that every retained source and extracted text referenced by the
accepted records is present with the expected checksum and length. If the store
was restored but settings could not be installed, keep the backup and retry in
a new empty directory. If directory synchronization failed, check the restored
project before retrying. Neither failure rolls back the restored store.

### Recover from an interrupted write

Use the reported outcome to decide how to continue. See the [write state reference](DATA_MODEL.md#validation-and-publication).

| Reported outcome | Next step |
| --- | --- |
| Writer busy | Let the current operation finish, then preview again. For permission or read-only errors, resolve the filesystem problem first. The lock file can exist while idle. |
| Reviewed snapshot changed | Reload and review the affected content before accepting with the new snapshot. |
| Publication uncertain | Preserve the store. Reload and audit the accepted snapshot before making another write. |
| Accepted snapshot, cleanup pending | Check the reported filesystem error and the named unreferenced files. Copies in independent backups or filesystem snapshots remain subject to their own retention policies. |
| Initialization interrupted | Preserve the incomplete directory for inspection. Initialization refuses to overwrite it. |

A later save can preserve an interrupted edit's valid next revision under a
content-addressed `.unpublished` filename. Review these files as recovery
material. The selected HEAD determines which revisions are accepted.

### Migrate manifest storage

New archives use compressed manifest storage. For an existing uncompressed
project, migrate explicitly before normal use.

```sh
lixity research migrate-storage --project ./novel \
  --backup ./backups/novel-before-manifest-compression.tar.gz --json
```

Stop every service/writer using that project first. The backup must be outside
`research/` and `.lixity/research/`; an existing backup is never overwritten.
An optional `--expected-snapshot HASH` binds the migration to the reviewed HEAD.
The migration verifies a restored backup, rechecks HEAD under the writer lock,
stages and verifies all accepted compressed manifests, then atomically publishes
the layout marker. Only verified accepted plaintext duplicates are removed.
HEAD, canonical manifest hashes, authored revisions, media and retained source
bytes stay unchanged. Interrupted staging leaves plaintext authoritative;
interrupted cleanup leaves a valid compressed store and can be retried using
the same verified backup. Unrelated recovery objects are not deleted.

Keep enough free space for the backup, its temporary restored copy and compressed
manifests before plaintext is reclaimed. The receipt reports original/compressed
manifest bytes and unchanged snapshot. Portable backups retain the existing
`research-export-local/1` transport with canonical `.json` members; restore
converts unpublished staging into current compressed storage before publication.
This reduces manifest bytes but does not introduce deltas or remove the 100,000
revision-entry ceiling. Old program versions cannot open the new physical layout;
rollback requires stopping writers and restoring the complete pre-migration
backup with the intended program version. Restart with the current installation
and audit after migration. There is one current storage/UI path, no compatibility
mode to select.

## Origin URL and capture provenance

Optional `--origin-url` / `origin_url=` is retained as
`SourceVersion.context.origin_url`, independently of title, tags and
`provenance_note`. Source details, lists and citation context expose it.
Refreshing identical PDF bytes verifies and reuses retained original/extracted
blobs and passage spans. Metadata-only changes create a new capture without
rerunning OCR; identical bytes/context remain a no-op. Earlier citations keep
their original capture.

```sh
lixity research ingest --project ./novel --file ./notes.txt --allow-retention \
  --origin-url https://example.org/archive/notes
```

The URL must be absolute HTTP(S), at most 2,000 characters, without credentials,
whitespace or control characters. It is stored as submitted, never requested or
used to accept a claim. Prefer stable source addresses over signed links with
private query tokens. The browser displays it as escaped text. Choose a local
file or pasted text for each import. If both contain data, the form asks you to
choose and retains both. Failed imports and edits made while
an import is in progress remain in the form. On success, only an unchanged
submitted form is cleared. The local importer remains available alongside Zotero.

On refresh, an omitted `origin_url` retains the context selected by the existing
API: supplied `context`, or the latest capture's context when omitted. An explicit
URL overrides `context.origin_url`. Changing only the URL creates a new capture;
identical bytes and context remain a no-op. To clear a URL deliberately, supply a
context mapping with `origin_url: null` (and any other metadata to retain).
Earlier citations resolve their own capture and retain the original URL. URLs,
filenames and titles never establish source identity automatically.

URL-bearing captures require schema v2, or v3 when carrying structured Zotero
identity. Capture sequence is distinct from authored-record revision history.
Earlier URL-free records retain their encoding. See [compatibility](#limits).

## Self-hosted PDF and OCR extraction

PDF ingestion retains the original PDF bytes and extracted UTF-8 text as
separate content-addressed blobs:

```sh
lixity research ingest --project ./novel --file ./document.pdf --allow-retention
```

The browser file input also accepts binary PDFs. It reads the selected file as base64 for transport and passes the decoded
bytes through the same import API as text and server-local files. The browser
shows reading/extraction/completion states and prevents duplicate submits while
waiting. This is not a streamed per-page progress feed.
Successful local and Zotero captures also show returned warnings in the import
status. Read those messages; a successful capture is not proof of OCR accuracy.

### Native PDFs versus scans

Install local Poppler tools: `poppler-utils` on Debian/Ubuntu, or `poppler` with
Homebrew. Both `pdftotext` and `pdftoppm` must be visible on the server's PATH.
`pdftoppm` rasterizes physical pages at 150 dpi for native/worker extraction
and 300 dpi for Tesseract; `pdftotext` extracts text layers.
Without page rasterization, the configured scan worker cannot receive normal
page inputs. Native text extraction may still work when the page count can be
determined; `partial` does not indicate a complete OCR setup.

An image-only scan has no usable text layer. Select
[local Tesseract](#use-local-ocr-without-a-worker-service) or a configured
self-hosted worker; Lixity does not install their engines, language data or
models. Run diagnostics in the same environment as the server:

```sh
lixity research ocr-status [--worker-cmd PATH] [--probe]
```

`--probe` (HTTP `?probe=1`) executes a synthetic worker/Tesseract request and
reports execution/latency; native mode has no worker to probe. Success upgrades
only `ready` to `ready (probed)`, never invalid configuration or `partial`.
Inspect `probe.ok` and configuration/dependencies together: the diagnostic CLI
exits `0` even when a probe fails.

The same information is available at `GET /api/research/ocr-status` and in
`GET /api/research/status`. The dashboard maps these codes to localized labels:

| Code | Configuration detected | Action |
| --- | --- | --- |
| `ready` / `ready (probed)` | Selected worker or Tesseract with requested language data, plus pdftoppm | Test an authorized scan and inspect extracted text |
| `native_only` | Native extraction with both Poppler tools | Native PDFs work; select Tesseract or a worker for scans |
| `partial` | Extraction/OCR engine available, pdftoppm missing | Install the rasterizer before multi-page use |
| `misconfigured_worker` | Worker absent/not executable, invalid timeout, or failed probe | Check worker path, permissions, service environment and `LIXITY_OCR_TIMEOUT` |
| `misconfigured_backend` | Invalid backend/native timeout, or unavailable Tesseract/language data | Check `LIXITY_OCR_BACKEND`, `LIXITY_OCR_LANGUAGES`, timeout and local installation |
| `missing_dependencies` | No complete usable setup | Install Poppler and select a scan backend when needed |

Diagnostics establish executable availability; a probe establishes only that
request's execution. Neither verifies model weights, GPU resources or recognition
accuracy. Worker model/recipe identifiers are requested constants, not attestations.

When rendered pages are unavailable, native extraction needs a reliable page
count. If Poppler's `pdfinfo` cannot supply it, Lixity checks simple PDF files
for one visible page tree whose direct count agrees with the visible page
objects. This limited check can reject valid nested or compressed PDFs.
If the count remains unknown, extraction stops to avoid saving an incomplete
document. Install Poppler or configure `LIXITY_OCR_WORKER` for these files.

Pass `--fallback` (or set `LIXITY_OCR_FALLBACK=1`) to permit native `pdftotext`
extraction if worker execution fails/times out or Tesseract extraction fails.
The result records a warning; review mixed/scanned pages for missing text.
Without explicit fallback, these failures reject the capture.

### Use local OCR without a worker service

A rendering failure identifies the Poppler stage, its exit code or timeout where
available, and the expected PDF page count when known. A numbering gap identifies
the first missing page before Tesseract recognition. Installed language data
and a successful worker probe alone do not verify a specific PDF.


Install Poppler, Tesseract and required language data on the server computer.
Select the backend in that service's environment and restart it:

```sh
export LIXITY_OCR_BACKEND=tesseract
export LIXITY_OCR_LANGUAGES=deu+eng
lixity research ocr-status --probe
```

Backends are `native`, `worker` or `tesseract`. When unset, a configured worker
wins, otherwise native Poppler is default. Explicit `worker_cmd`/`--worker-cmd`
wins over environment. Tesseract defaults to `eng`; requested languages must be
installed. Diagnostics report requested/available/missing data; nothing downloads
or starts automatically. Tesseract renders at 300 dpi with a bounded invocation
deadline; workers retain their 150 dpi protocol. Failures reject unless explicit
native fallback is allowed. A synthetic probe checks execution, not recognition.
New captures identify `tesseract-cli/1` or `poppler-native/1` and require storage
v4. Earlier cached provenance/bytes remain unchanged.

### Worker interface

Read [Unlimited-OCR integration and deployment boundaries](OCR_INTEGRATION.md)
before provisioning inference. Baidu's official entrypoints do not implement
this custom worker protocol; a separate adapter is required.

Set `LIXITY_OCR_WORKER` to one executable path or a command name on PATH. It is
invoked directly as `[worker, request_file]`, without shell parsing or embedded
arguments. Use an absolute path without `~` for portable service configuration.
`LIXITY_OCR_TIMEOUT` sets the worker subprocess deadline in seconds: an integer
from 1 to 3600, default 120. This is a total invocation deadline, not per page.
Set the variable in the service's environment and restart the server; exporting
it in another terminal does not update an existing process.

The temporary request JSON contains:

```json
{
  "model_snapshot": "<requested model snapshot>",
  "recipe_revision": "<requested recipe revision>",
  "pdf_path": "/absolute/path/to/input.pdf",
  "pages": [{"page_number": 1, "sha256": "<rendered PNG SHA-256>"}]
}
```

The [deployment reference](OCR_INTEGRATION.md) records the integration pins.
The worker provisions its own runtime/models; request identifiers do not attest
that an executable used those weights.
The request includes PDF access and page checksums, not image paths or image
bytes. A worker that needs raster images must obtain them from the local PDF.

Return JSON on stdout; send logs to stderr:

```json
{"blocks": [{"page_number": 1, "text": "Synthetic reading room note."}], "warnings": []}
```

Worker responses are validated before accepting a capture.
Every block needs a nonempty string `text` and an integer `page_number` from the
rendered request pages; at most 5,000 blocks are accepted. Optional `box` contains
four finite numbers. Optional `confidence` must be a finite number from 0 to 1;
omission or `null` means **unknown**, never an implicit score of 1.0. A supplied
score is worker-reported, not an independently calibrated accuracy estimate.

Every requested page must be covered by a block or listed in optional
`completed_pages`. Use that integer list for pages successfully inspected with
no readable text, such as a blank page; never use it to conceal a failed page.
For example, a two-page document with a blank second page may return:

```json
{"blocks": [{"page_number": 1, "text": "Synthetic note."}], "completed_pages": [2], "warnings": []}
```

Warnings, when supplied, must be a list of strings. Blocks are ordered by page
number while retaining their supplied order within each page; their trimmed text
is joined with blank lines. Coverage validates what the worker reports, not
whether it recognized every word. A completely textless document still cannot
be ingested as a searchable source.

A configured worker's nonzero exit or timeout fails the import by default;
explicit `--fallback` / `LIXITY_OCR_FALLBACK` can permit native text extraction
with a warning. Invalid block structure or missing reported page coverage still
fails closed. There is no silent native-text fallback. With no backend or worker configured, native
text-layer extraction remains available and can omit scanned pages; inspect mixed
PDFs for completeness. A successful native import is not an OCR-success claim.

For local scans, use the built-in Tesseract backend described above. Custom model
deployment belongs to a separately maintained adapter implementing this worker
protocol. The [adapter reference](OCR_INTEGRATION.md#historical-cpu-experiment)
records the retired CPU experiment.

### What is actually retained

`SourceVersion.blob` identifies original PDF bytes; `Extraction.text_blob` holds
extracted UTF-8. Passages cite exact character spans in that text. Page images,
boxes, confidence and runtime warnings are not retained as audited coordinate or
accuracy records, nor is there an attestation of which model ran.

`research-ingest-local/1` returns `warnings: list[str]` for committed, preview
and unchanged results. Successful local/Zotero batch items preserve them. Clean
or reused extraction returns `[]`; an unchanged response does not recover earlier
warnings. Save needed operational diagnostics separately and verify quotations
against the original scan. Core import is local; a configured worker's network
behavior belongs to its deployment's privacy boundary.

## Safe Markdown and offline diagram rendering

Dossier bodies support headings, emphasis, quotations, lists, code, tables,
callouts and a bounded subset of inline/display math. This is not a full
CommonMark or LaTeX implementation. Raw HTML stays escaped. The bundled Mermaid
Tiny renderer processes supported `mermaid` fences offline.
The library initializes when a diagram first becomes visible. Image/resource
syntax, click actions and configuration/style directives are disabled; unsupported
or invalid diagrams keep their inspectable source. Rendered SVGs share the local
PhotoSwipe zoom viewer with images. Both libraries run locally. Map tiles have
the separate network boundary above. For library versions and integration
details, see the [vendored media inventory](https://github.com/mfahsold/lixity/blob/main/src/lixity/ui/assets/vendor/README.md#research-media).

A small diagram uses a compact frame. Wide diagrams
keep their label size and scroll horizontally within the reader; focus the
viewport and use the arrow keys, or choose **Enlarge diagram**. The source remains
available below it. The renderer preserves the direction and relationships in
your Mermaid source; visual proximity does not establish evidence or causality.

## Limits

Research uses operation-specific `*-local/N` response envelopes and versioned
records/manifests, independently of the product version. It does not implement
the RFC's illustrative `research/1` bundle. Unknown fields/versions fail closed.
Check installed support with `lixity about --json` and entity contracts with
`lixity research schema`.

The [local data model](DATA_MODEL.md#schema-evolution-and-compatibility) maps
each write capability to its required record and manifest versions. Reading
alone keeps the format unchanged. Back up the complete store before opting in
to a higher format and use compatible readers and writers afterward.
Historical v3.0.1 supports through v6, v0.6.0 through v7, and v0.7.0/v0.7.1 through v8.
Retained-only media capture requires v9 support. Authored precedence requires
v10 support. Physical manifest compression has a separate compatibility boundary:
see [manifest migration](#migrate-manifest-storage).
Rollback requires the complete pre-upgrade backup, never editing HEAD, schema
labels or provenance by hand. Source identity metadata cannot be edited in place;
refresh creates a new capture.

The 100,000-entry snapshot cap and audit `records` count include retained
revisions. Status counts current logical records. Each accepted write retains
a complete manifest, so manifests can outgrow added record bytes. No-op edits
create no snapshot. Batches reduce manifest count. Backups verify the full
parent chain, so keep old manifests. Live manifests are compressed. Use
[explicit migration](#migrate-manifest-storage) for older plaintext stores.
Delta manifests and accepted-history pruning are unavailable.

Text inputs require UTF-8 without NUL and are capped at 2 MiB. PDFs are capped
at 50 MiB. Both allow 5,000 nonempty extracted passages. Search combines literal
Unicode words with AND, without stemming, translation or semantics. BM25 ranks
hits without assessing truth. Language tags leave quotations intact. Empty or whitespace-only queries
fail. Queries without searchable words return no matches. Missing FTS5 fails.
SQLite errors report the path and cause. After fixing it, run `research reindex`
to rebuild the disposable catalogue. Failure before replacement keeps the
published index. Rebuilding leaves canonical records intact.

Source analysis uses `original_language_supplied` when context names an original
language, replacing the experimental `historical_language` code. The free-text
value alone cannot establish historical language variety.

Audits check retained records, hashes and citations, not factual accuracy,
permissions or historical completeness. A citation's `availability` indicates
whether its source is currently available or withdrawn; a purged passage no
longer resolves. The web panel displays those evidence states for linked
passages.
The [licensing rules](../LICENSING.md) still apply; imported sources keep
their own rights.
