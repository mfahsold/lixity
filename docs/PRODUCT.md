# Product direction and capability boundaries

A novelist should be able to ask “Where else did I use that phrase?” and
start reading the answers straight away. Lixity takes on the work of finding,
counting, comparing and keeping track of sources. The writer decides what
a passage means and what belongs in the next draft.

## What Lixity should take off the writer’s hands

| Work the writer would otherwise repeat | What Lixity does | What the writer decides |
| --- | --- | --- |
| Search every chapter for familiar turns of phrase | Groups recurring phrases and links them to the passages it can locate | Does the repetition give someone a distinctive voice? |
| Read two drafts line by line to find a cut | Compares saved versions and shows the surrounding text | Which line, if any, should come back? |
| Check each verb while following a shift in time | Collects tense cues and shows the words behind a possible shift | Is the narrator remembering, quoting someone or slipping out of tense? |
| Retrace a fact through a folder of notes | Reopens the source version the writer linked to a scene | What could the character have known at that moment? |

A useful default works on the first reading. A writer who repeatedly dismisses
the same name from a word list should be able to hide it once for that project
and language. That choice should be reversible and leave character evidence
and phrase counts intact. The [word list](USAGE.md#lixity-motifs) illustrates
this in the development version.

### A review decision in the development checkout

Consider *Rose*. It may be a character, a flower or a past-tense verb.
Lixity compares the current frequent words with whole names and aliases
from the project’s character profiles. The writer can add those suggestions
to an editable list, remove an ambiguous entry and apply the rest together.
A name in a profile is never enough to hide a word automatically.

For a first-person narrator, the writer can compare singular and plural
openings or supply a personal list. The last analysis remains visible while
editing. A new analysis uses the saved choices for that language. A custom
or disabled passage rule should be identifiable wherever its count is
explained. To compare drafts, analyse both with the same settings.

## How we decide what to automate

Start with a task observed during revision. Name the repeated step, the
evidence already available and the decision that should stay with the writer.
Before adding a setting, try to remove a step using the text, saved versions
or links the writer has already supplied. Ask for input when the missing
information is a preference or an intention only the writer can supply.

1. **Compute once.** Use a shared algorithm for counts, comparisons and
   source locations. Keep language data and project preferences separate
   from the calculation. The reader, exports and automation interfaces
   should agree when given the same text and settings.
2. **Make uncertainty visible.** A counted word is an observation. A possible
   tense change is an interpretation based on cues. Show the passage and
   explain missing coverage. A writer can keep a deliberate exception.
3. **Check the rule against data.** Include annotated examples, deliberate
   counterexamples and the languages affected. Compare old and new results
   on the same corpus. Inspect changed passages before changing defaults.
4. **Prove tractable properties.** Prefer a small Lean 4 specification for
   consequential arithmetic or decision boundaries when it can settle a
   precise question. Compare the executable specification with production
   code on boundary cases. Keep ordinary editorial preferences editable.
5. **Check the benefit with writers.** Watch a writer complete the same
   revision task with and without the proposed shortcut. Record searches,
   repeated entries, wrong turns and whether they can explain and reverse
   the result. A passing test alone cannot establish time saved.

For example, Lean can check how a tense label changes when one cue is
added. Whether a verb in dialogue belongs to the narrator calls for
annotated passages. Whether the shift works in the scene belongs to the
writer. [Methods](METHODS.md) · [Limits](STABILITY.md) · [Architecture](ARCHITECTURE.md)

## Current priority

Make it straightforward to move from reading to editing and back to the
same place. A writer should be able to explain a finding, make a change,
verify the saved result and recover an earlier version.

Research supports that workflow. Dossiers keep notes and exact evidence
close to the manuscript. A useful suggestion helps the writer locate
relevant wording and decide what belongs in a dossier.

## Help a scene travel beyond the manuscript

A writer preparing a reading has a new audience. In the
[breakfast scene](guides/revise-a-manuscript.html), a reader of chapter six
may know who used to sit at the table. A listener joining at breakfast
has only the third plate to go on.

A writer can search earlier mentions and compare saved wording. The
development build also has a dialog to [review an excerpt](USAGE.md#review-changes-and-prepare-an-excerpt).
Desktop preview 0.9.5 does not include that dialog.
The writer chooses the passage and checks the exact copy others will see.

For future improvements, test whether a writer can prepare a short reading
and a longer editorial sample from the same scene without retyping either.
Reuse the existing selection, source version and context settings. If a
draft changes, show the difference before replacing a chosen passage.
Keep the source intact. A word match cannot establish what an audience
knows, whether a passage gives away the ending or whether it may be shared.

A public example should give someone a worthwhile decision on the page.
Link straight to the matching exercise in their language. Use an invented
scene or a cleared excerpt. Writing a novel with Lixity never makes that
novel promotional material. Account planning and publishing stay separate
from manuscript analysis.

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

### From a revised draft to a reviewed edition

The development checkout keeps a local record of which book and cover
files were reviewed together for print or digital publication. The author
can resume a checklist and see when a file or the manuscript has changed.
Edition reviews, earlier drafts and private submission history are separate
backup choices. A saved review records the author's work. It cannot certify
a printer's requirements or confirm a submission, publication or sale.
[Publication tasks](WORKSPACE.md#keep-track-of-publication-tasks)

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

Prioritize changes that remove repeated work across a whole manuscript.
For a proposed shortcut, describe the steps it replaces, the passage or
source the writer can inspect and how to undo it. Prefer extending an
existing reading or editing action. Compare the result on a short scene
and a book-length draft, then check whether writers still find their way
back to the same sentence.

<a id="reuse-before-building"></a>

[Documentation by task](README.md#find-a-task) ·
[Report a reproducible issue](https://github.com/mfahsold/lixity/issues)
