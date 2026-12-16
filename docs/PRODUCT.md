# Product direction and capability boundaries

Lixity helps novelists revise a draft with the passage in view. Compare
chapters or revisions, open the words behind a measurement, then decide what
to keep or change. When a scene depends on research, reopen the exact source
version linked to the passage.

## Current priority

Make it straightforward to move from reading to editing and back to the
same place. A writer should be able to explain a finding, make a change,
verify the saved result and recover an earlier version.

Research supports that workflow. Dossiers keep notes and exact evidence
close to the manuscript. A useful suggestion helps the writer locate
relevant wording and decide what belongs in a dossier.

## First revision

Try a short [repetition exercise](guides/word-echo-en.html) before exploring the project. Compare two readings and choose which pause to keep.

1. [Read the Warehouse 4 scene](guides/first-look.html#receipt) and inspect
   Mara’s dispatch receipt.
2. [Compare two sentence versions](sandbox/index.html) and choose the wording
   that preserves her question about the blank line.
3. [Install the desktop preview](guides/installation.html#desktop) and follow
   the [first session](ONBOARDING.md) to try the workflow on an editable copy.

## What you can do

| Task | Guide |
| --- | --- |
| Find the counted text and interpret it in context | [Read a marked passage](guides/first-look.html#passage) |
| Compare, edit, save and recover a draft | [Writing and recovery](WORKSPACE.md#write-a-manuscript) |
| Reopen a quotation or dossier beside the scene | [Dossiers beside the manuscript](WORKSPACE.md#read-a-dossier-beside-the-manuscript) |
| Hear a passage with a configured voice or record a take | [Audio first steps](AUDIO.md#getting-started) |
| Prepare a reading copy or confidential editorial handoff | [Export a reading website](WORKSPACE.md#export-a-reading-website) · [Confidentiality agreement](USAGE.md#nda-agreements) |

## Capability boundaries

- **Measurements are invitations to reread.** Lixity shows the words behind
  counts such as sentence length and repetition. Comparisons describe the
  draft under its selected settings. Authors judge whether the pattern
  serves the passage. [Methods](METHODS.md) · [Validation and limits](STABILITY.md)
- **The project holds the draft and its evidence.** Built-in analysis runs
  offline. Research links can point to a specific retained source version.
  The author chooses which material enters an export.
  [Architecture](ARCHITECTURE.md) · [Project backup](PROJECT_BACKUP.md)
- **Language matters.** The interface supports seven languages. Choose the
  manuscript’s analysis profile before comparing results. English is the
  default. Coverage and validation are deepest in German and English.
  [Language coverage](LOCALIZATION.md)
- **Optional providers have their own setup and data requirements.**
  Recording uses your selected microphone. Speech synthesis uses a configured
  runtime or provider. A deliberately selected remote provider receives the
  text needed for rendering. [Audio setup](AUDIO.md#choose-a-synthesis-route)

<a id="implementation-and-release-status"></a>

## Installation and availability

The [published release](https://github.com/mfahsold/lixity/releases/latest)
identifies the published CLI and browser package. The
[desktop download guide](guides/installation.html#desktop) identifies preview
builds and their signing status. Development changes appear in the
[changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md).
Use [build verification](INSTALLATION.md#refresh-a-checkout-or-a-packaged-service)
to identify the exact installation.

### Development preview for passage suggestions

The development checkout can optionally preview character, place and movement
suggestions from selected manuscript paragraphs using the CLI and a configured
local model. In the workspace, authors can start from paragraph analysis
details and review the suggestions before adding one to a dossier draft.
Suggestions carry exact text selectors and require author review.
The preview creates no research records.
[Local passage suggestions](research/USAGE.md#local-passage-suggestions)

### Development status for author voice

The [audio manual](AUDIO.md#author-voice-recording-and-listening) describes
recording, transcript review and listening. Check the
[changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md) for
changes after the published release.

<a id="what-should-come-next"></a>

## Product direction

Keep editing, evidence and recovery in one local workflow. Develop optional
research assistance around the text a writer can inspect and the decisions
the writer makes. Use the same evidence and revision model across the reader,
editor and dossiers.

<a id="reuse-before-building"></a>

[Documentation by task](README.md#find-a-task) ·
[Report a reproducible issue](https://github.com/mfahsold/lixity/issues)
