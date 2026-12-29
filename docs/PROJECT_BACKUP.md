# Verified project backup and restore

Choose the procedure by what you need to recover. Save your changes and stop
project writers before capture. The project bundle verifies its declared inventory
of saved files during copying.

| What you need to recover | Backup and restore |
| --- | --- |
| Selected manuscript, explicitly selected settings and assets, and any accepted research | `lixity project-backup` and `lixity project-restore` |
| Listening editions, selections and alternative takes for the selected manuscript | Add `--include-audio-editions` to `project-backup` |
| Saved print and e-book reviews and task status for one manuscript (development build) | Add `--include-edition-proofs` to `project-backup` |
| Private submission PDFs, requirements and correspondence for one manuscript (development build) | Add `--include-submissions` to `project-backup` |
| Prior saved text and unresolved editor drafts for the selected manuscript | Add `--include-recovery` to `project-backup` |
| Accepted research history and retained sources, with root `lixity.toml` when present | [Research archive export and restoration](research/USAGE.md#export-and-restoration) |
| Accepted research plus a Zotero data directory and its stored attachments | [Paired Zotero/research backup and restore](research/USAGE.md#paired-zoteroresearch-backup-and-restore) |
| Saved voice references, reference sets, passage directions or chapter recordings | [Separate private audio backup](#back-up-private-audio-separately) |

## Back up from the Project view (development build)

Save your work and pause other writers. In the editable local app open
**Project → Back up project**. The backup starts with the saved manuscript
and project research, including retained research sources. Choose settings,
print and e-book reviews, private submissions or recovery copies as needed.
Saved literary decisions in `trace-reviews/` accompany their selected
manuscript or edition automatically. These private files contain review
scopes, choices and passage fingerprints. Explicit author approvals also
contain selected quotations, reasons and chapter headings. Edition reviews
can contain the earlier text of both languages. Treat backups as private.
All four boxes start unchecked. Include settings to preserve review matches.
Check both settings files for sensitive information before including them.

Choose an existing destination folder outside the project. In the desktop
app use the folder picker or enter the full path. In the local browser enter
the full path on the computer running Lixity. Leave the field blank to save
beside the project. Choose **Create backup**. The app displays the path of a
new, unencrypted `Lixity-…` folder. Keep the entire folder in private storage
on another device. A second copy on the same drive cannot protect
against drive failure. Check the reported counts before relying on a copy.

Use the command line for additional manuscripts, attachments or audio
editions. Keep production files separately.

## Restore from Open Project (development build)

1. Choose **Open project** on the welcome screen or in the project menu.
2. Select the backup folder containing `BACKUP.json` in the top field.
3. Expand **Restore a backup**. Optionally select an existing destination
   outside the backup. The default is beside the backup.
4. Choose **Restore a copy**. Lixity checks the backup and creates a fresh
   `Lixity-Restore-…` folder. The original and active project stay intact.
5. Check the displayed path. Choose **Open** to switch to the copy. With
   settings included, Lixity selects the saved registered edition. If the
   manuscript is in a subfolder and you omitted settings, select the restored
   manuscript explicitly. Check its contents before resuming work.

## Back up and verify a restored copy

```bash
lixity project-backup --project ./novel --manuscript manuscript.md \
  --settings lixity.toml --attachment images/cover.png --output ./novel-backup
lixity project-restore --from ./novel-backup --to ./restored-novel
lixity project --project ./restored-novel --json
```

Successful backup and restore commands print JSON with `research_included` and
the exclusions. Failures report a diagnostic and return a nonzero exit status.
Choose a new backup directory outside the project and a restore destination that
does not exist and is outside the backup bundle. On Unix, newly published
backup and restore roots are accessible only to their owner. A failed
verification leaves the destination unpublished.

Check the restored manuscript selection, settings and file paths. If the restore
reports `research_included: true`, run `lixity research audit --project ./restored-novel`
and check a quotation you expect to find. To continue in the browser, use
**Open Project** and select the restored copy in the existing app.

## Project folder and local stores

Keep each project in its own folder. The selected manuscript and root settings
are ordinary files. Use project-relative paths for project-owned assets you plan
to move to another machine. The accepted research archive lives under
`research/`; the recovery journal holds editor history separately at
`.lixity/editing/recovery.sqlite3`. The research catalogue under
`.lixity/research/` is a rebuildable local index. Back up the project using an explicit
inventory. Copy the result to separate private storage and test restoration
into a sibling folder.
The backup command leaves both the working project and previously published
backups in place.

## Inventory and scope

`--manuscript` selects exactly one project-relative source file, preserving its
bytes and relative path. Repeat `--attachment` for each additional source or asset
file you intend to retain. No directories are recursively selected. Repeat
`--settings` for root-local `lixity.toml` or `pyproject.toml`; these files are copied
whole, so review them for credentials and machine-specific paths before selection.
No settings are silently inferred, sanitized or rewritten.

If `research/` exists, its accepted immutable history, retained source bytes and
research configuration are exported using the existing research archive API. Root
`lixity.toml` is excluded from that nested archive; project settings are retained
only through explicit file selection. A damaged or
uninitialized research directory fails capture instead of appearing absent.
Capture verifies the research export by restoring a temporary copy; restoration
uses the existing archive validation and audits the resulting store. The project
wrapper does not change the research schema or rebind manuscript evidence.

For the default backup, `BACKUP.json` records the `lixity-project-backup/1`
wrapper schema, selected paths, research export metadata, exclusions, file
sizes and SHA-256 hashes. The bundle
contains selected files under `files/` and, when present, `research.tar.gz`.
Keep the entire bundle together. Hashes detect accidental corruption, not forgery
by someone able to replace both the files and the manifest.

By default the bundle excludes unselected manuscript files, external linked
attachments, hidden files and directories, browser drafts, recovery and undo
history, application profiles, Zotero databases, caches and generated exports.
Explicit attachments
must be visible files inside the project; hidden paths and the managed top-level
`research`, `exports` and `node_modules` directories are refused. File selection is
an explicit retention decision: visible filenames are not a guarantee that their
contents contain no secrets. Research retains only bytes already accepted into
its store. This is a complete backup of the stated inventory, not a disk image.

<a id="include-editor-recovery-copies-unreleased"></a>

## Include editor recovery copies

After saving your work and stopping project writers, request recovery explicitly.

```bash
lixity project-backup --project ./novel --manuscript manuscript.md \
  --settings lixity.toml --include-recovery --output ./novel-with-recovery
lixity project-restore --from ./novel-with-recovery --to ./restored-novel
```

This creates a `lixity-project-backup/2` bundle. Both commands report
`recovery_count`. A count of zero means no retained copies were found for the current manuscript
path. Copying or renaming a project folder directly can make its prior journal
entries unavailable.
Use a Lixity version that supports schema 2 to restore it. The current restore
command also accepts schema 1.

The backup reads retained prior text versions and unresolved drafts for the
selected manuscript using one read-only SQLite query. It includes committed
rows still in the write-ahead log. It can carry up to eight drafts and 21
previous versions, including the original captured by an interrupted save
before the editor prunes its journal back to 20 versions. The bundle stores
checksummed copy bytes under `recovery/`. On restore, Lixity validates the records and creates a fresh
local journal keyed to the new project and manuscript path. Open the restored
project and use **Versions → Choose a recovery copy** to check an earlier text
or a draft before saving it.

The copy files can contain private deleted passages and unresolved edits. Store
the bundle in private backup storage. Coverage is limited to the selected
manuscript's retained copies. Editor changes still only in the browser, live
undo history, historical analysis measurements and save retry receipts remain
outside the bundle. If a copy matters, verify it appears in a restored test
project. To move a project with recovery copies to a different path, restore
the bundle directly at that path.

## Move saved print and e-book reviews (development build)

Stop project writers first. To keep review matches after a move, select the
same manuscript path and all root settings files in use. For example, if
the only settings file is `lixity.toml`, run

```sh
lixity project-backup --project ./novel --manuscript manuscript.md \
  --settings lixity.toml --include-edition-proofs --output ./review-backup
lixity project-restore --from ./review-backup --to ./restored-novel
```

Open the restored project and select the original files under **Project →
Self-publishing · Check editions**. Choose **Find saved review**. The option
includes the selected manuscript’s local review fingerprints across revisions.
Copy the book and cover files separately. The backup is unencrypted.

A changed manuscript, file, title, language or project configuration can
prevent a match. Reviews saved before portable receipts were introduced
remain bound to their original location. Save those reviews again in the
original project before moving it.

With saved task records, this option selects `lixity-project-backup/6`.
Both commands report `edition_task_count`, the number of checklists,
including those with all boxes reopened. Each checklist must belong to a
verified review. Without task records the bundle still uses schema 5.
Both commands report
`edition_proof_count`, including zero. You can combine it with recovery,
audio, registered manuscripts and private submissions. Only
`--include-submissions` includes recipient records and submission PDFs.
The restore command checks receipt contents, names, inventory and count
before creating the destination. These checks do not authenticate the author.

## Include private submissions (development build)

The default backup leaves out submissions. To move your history to a new
computer, stop project writers and include it explicitly.

```bash
lixity project-backup --project ./novel --manuscript manuscript.md \
  --settings lixity.toml --include-submissions --output ./private-backup
lixity project-restore --from ./private-backup --to ./restored-novel
```

This creates a `lixity-project-backup/4` bundle. Both commands report
`submission_count`. Zero means the selected manuscript path has no saved
submissions. The bundle includes all saved entries for this path, even those
beyond the 50 displayed in the workspace. Other manuscripts retain separate
histories. You can combine this option with recovery and listening editions.

Keep the bundle private. It contains unpublished PDFs, recipient names,
requirements, sources and dated correspondence notes. It is not encrypted.
Both commands check receipts, PDF fingerprints and activity files before
publishing the destination. An unexpected file or a damaged record stops the
operation. After restoring, open the same relative manuscript path, preview
a saved sample and check its correspondence. The location or settings notice
can appear because the restored project lives in a new folder. It does not
mean that the saved PDF changed.

## Back up private audio separately

The bundle excludes these three paths. Copy the ones you need to protected backup
storage while project writers are stopped. Keep their project-relative paths,
the corresponding manuscript bytes and the root settings that select the saved
profiles.

| Project path | What to keep and check |
| --- | --- |
| `.lixity/audio-references/` | Immutable single `lixity-audio-reference/1` recordings and reviewed transcripts, plus immutable `lixity-audio-reference-set/1` manifests. A set manifest retains its ordered member IDs, source/settings/probe hashes, fallback selection and complete private probe script. Check **Author’s voice → Choose from recordings** or run `lixity audio-reference inspect --project ./restored-novel --reference-id ID` for a single recording. |
| `.lixity/audio-directions.json` | Passage range choices bound to the saved manuscript. Review them with `lixity audio-direction inspect --project ./restored-novel`. |
| `.lixity/audio/exports/` | Complete chapter WAVs and their source-bound metadata. Open the intended chapter and check that **Chapter recording** is ready for reader export. |

Copy the entire reference directory when retaining voice sets: a set is unusable
if any referenced member recording is missing or corrupt. Set deletion removes
only its manifest and retains the member recordings; a member cannot be deleted
while a set references it. These files also stay out of static reading-site
exports. Treat the directory as private voice and manuscript-derived data, not
as a disposable cache.

Restore these bytes only into the corresponding paths of a separate test copy.
Keep a verified copy before changing a live project. If a direction is stale or
a chapter recording is ineligible, check the restored manuscript revision and
saved settings using the [audio workflow](AUDIO.md). Preserve the original hashes
and references when investigating the mismatch.

## Verification limits

The wrapper permits up to 9,999 selected files, stops a scan after 20,000
filesystem entries and limits bundle bytes to 10 GiB, with a 4 MiB manifest
limit. The nested research archive retains its own 10 GiB uncompressed ceiling
and schema validation. Symlinks, special files,
absolute selected paths, traversal and backslash/drive paths are rejected.
Use physical source and destination paths when a directory alias is a symlink.
Files are streamed when hashed. Bundle inventories must match exactly, and restored
selected files are verified again before placement. Publication uses the existing
atomic no-replace directory primitive; unsupported platforms/filesystems fail
explicitly instead of replacing a concurrently created destination.

Restoration preserves file bytes and project-relative paths, not filesystem
permissions, timestamps or external absolute paths. Check restored settings and
external references before resuming work. Existing evidence links remain pinned
to their retained research versions; an audit does not claim that changed prose
still matches every manuscript quotation. Rebuild disposable research search
indexes when needed with `lixity research reindex --project ./restored-novel`.
Test restoration on the intended filesystem before adopting a backup as the
working copy.

To move editable listening editions to another project directory:

```sh
lixity project-backup --project ./novel --manuscript manuscript.md --settings lixity.toml --include-audio-editions --output ../reading-backup
lixity project-restore --from ../reading-backup --to ../restored-reading
```

In checkout builds, `--include-audio-editions` selects bundle schema `lixity-project-backup/3`. It can be combined with `--include-recovery`. The bundle also includes verified legacy chapter recordings matching the selected manuscript revision, so it can be created before the first edition. Restore rebuilds the project-local SQLite catalog from logical rows and verifies the referenced WAVs. For a mixed chapter, the bundle retains the input takes, rendered stereo WAV, track gains and range in sample frames. After restoration, open the edition, check the selected take and audition a source as well as the mix. A listener who only needs the selected recordings can use the edition ZIP; the project backup is the artifact for continued editing. Finish and save microphone drafts before backup. Unaccepted microphone drafts and voice reference material are outside the edition inventory.
