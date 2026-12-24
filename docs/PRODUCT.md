# Product direction and capability boundaries

Lixity is a local workspace for novelists and editors. The work begins with a
scene and continues through revision, research and preparation of a reading
copy. Someone reviewing a sentence should be able to find its other appearances,
read the surrounding text and get back to the same place after an edit.

<a id="first-revision"></a>
<a id="what-you-can-do"></a>

## What Lixity should take off the writer’s hands

| In revision | Lixity helps you | You decide |
| --- | --- | --- |
| A phrase starts to sound familiar | Find repetitions and read them in their passages | Whether the echo is part of the voice |
| Two versions of a line are on the table | Compare the wording in context and recover an earlier draft | What to keep and save |
| A sentence shifts in time | Inspect the words behind a possible tense change | Whether the shift is deliberate |
| A scene depends on a detail in the notes | Reopen the linked quotation and retained source version | What the source supports and what the character could know |
| A chapter is ready for someone else to read | Preview a selected excerpt or reading copy | Which wording and background to share |

[Follow one manuscript through these choices](blog/index.html) · [Find a task in the workspace manual](README.md#find-a-task)

<a id="a-review-decision-in-the-development-checkout"></a>

Take *Rose*. It could name a character, a flower or a past-tense verb. A writer
can review suggested names and aliases before hiding frequent words for a
project and language. Hiding *Rose* will also hide the flower in that word list.
Phrase counts and character evidence remain available. Compare drafts with the
same analysis settings. [Word-list controls](USAGE.md#lixity-motifs) · [v0.9.8 release notes](releases/v0.9.8.md)

<a id="what-should-come-next"></a>
<a id="product-direction"></a>

## Current priority

Make it easier to go from a finding to an edit, verify what was saved and return
to the passage. Use the same path for a repeated phrase, a question about tense
or a line linked to research. Start with the paragraph, comparison and dossier
actions already in the workspace. Add a new view when the task needs a different
way to see the text or evidence.

<a id="help-a-scene-travel-beyond-the-manuscript"></a>

The next question is whether a writer can prepare a short reading and a longer
editorial sample from the same scene without re-entering the selection. Reuse
the source version and passage settings. Show the difference before replacing
a selected excerpt. The writer checks what each audience needs to know and
what may be shared. [Current excerpt workflow](USAGE.md#review-changes-and-prepare-an-excerpt)

<a id="reuse-before-building"></a>

## How we decide what to automate

1. **Start with a repeated task.** Name the step, the passage or saved evidence
   already available, and the decision the writer needs to make. Reuse shared
   counts and locations across the reader, exports and automation interfaces.
2. **Make a finding inspectable.** Show the wording and analysis scope. Mark
   missing coverage, explain which cues produced a suggestion, and let the
   writer keep an exception or undo a change.
3. **Match the test to the claim.** Compare changed results on the same text
   and settings, including counterexamples and the languages covered. Use
   Lean 4 when a precise arithmetic rule or decision boundary warrants a
   formal check, and compare the executable specification with production.
4. **Watch an author or editor do the work.** Compare the same task with and
   without the shortcut. Record searches, repeated entries, wrong turns and
   whether participants can inspect and reverse the result.

### Evidence for this direction

Sommers found that experienced writers in her composition study revisited
earlier choices as their understanding of the draft changed. Returning to a
place in the manuscript is therefore a design priority throughout the project.
[Sommers, *Revision Strategies of Student Writers and Experienced Adult Writers*](https://publicationsncte.org/content/journals/10.58680/ccc198015930)

The 2025 Synthia study tested an interface that links feedback to relevant
text. Its participants revised provided argumentative essays. In a separate
workshop with 13 published writers, Wordcraft participants reported difficulty
getting generated prose in the voice they wanted. These studies inform two
specific choices in Lixity. Link findings to their passages and leave the
wording decision with the author. [Synthia study](https://chaozhang.design/assets/publications/synthia_uist25/synthia_uist25.pdf) · [Wordcraft Writers Workshop study](https://arxiv.org/abs/2211.05030)

Lixity’s synthetic workflows and corpus checks exercise particular features
and measurement rules. Independent sessions with novelists and editors are
still pending. Time saved, confidence in findings and editor handoff remain
questions for those sessions. [What the checks establish](METHODS.md#what-the-checks-establish) · [Validation and limits](STABILITY.md)

## Capability boundaries

- **Analysis.** Choose the manuscript language before comparing results.
  English is the default, and German and English have the broadest analysis
  coverage. The interface supports seven languages. Tense cues and repetition
  marks show where to reread. The author judges what the passage is doing.
  [Language coverage](LOCALIZATION.md) · [Methods](METHODS.md)
- **Local work and optional providers.** Built-in analysis runs offline.
  Recording uses your selected microphone. A remote speech provider receives
  the text needed to render when you choose that provider. [Audio setup](AUDIO.md#choose-a-synthesis-route) · [Data boundaries](ARCHITECTURE.md)
- **Sharing and publishing.** Review the excerpt, source material and files
  you intend to share. Demonstrations use invented scenes or cleared material.
  The edition checklist records which print or digital files the author
  reviewed. Printer acceptance, submission and publication are confirmed by
  the relevant service. Earlier drafts, edition reviews and private submissions
  are separate backup choices. [Reading website](WORKSPACE.md#export-a-reading-website) · [Publication tasks](WORKSPACE.md#keep-track-of-publication-tasks) · [Project backup](PROJECT_BACKUP.md)

<a id="implementation-and-release-status"></a>
<a id="from-a-revised-draft-to-a-reviewed-edition"></a>

## Installation and availability

Check the three delivery channels before relying on a described action.

| Channel | Where to verify |
| --- | --- |
| Published browser package and CLI | [Published release](https://github.com/mfahsold/lixity/releases/latest) and [installation](INSTALLATION.md#cli-current-release) |
| Native desktop preview | [Installer catalog and signing status](guides/installation.html#desktop) |
| Development checkout | [Unreleased changes](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md#unreleased) and [build verification](INSTALLATION.md#refresh-a-checkout-or-a-packaged-service) |

<a id="development-preview-for-passage-suggestions"></a>
<a id="development-status-for-author-voice"></a>

The development checkout can preview character, place and movement suggestions
from selected paragraphs using a configured local model. Review the text
selectors before adding a suggestion to a dossier draft. The preview leaves
the archive unchanged. [Local passage suggestions](research/USAGE.md#local-passage-suggestions)
For recording, transcript review and listening, check the installed build
against the [audio manual](AUDIO.md#author-voice-recording-and-listening).
