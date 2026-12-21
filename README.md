# <img src="https://lixity.de/assets/brand/icon-192.png" width="64" height="64" alt=""> Lixity

[![PyPI](https://img.shields.io/pypi/v/lixity)](https://pypi.org/project/lixity/)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](https://github.com/mfahsold/lixity/blob/main/LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23390297.svg)](https://doi.org/10.5281/zenodo.23390297)

**Lixity helps you write and revise a novel on your own computer.** Find
a line you cut from an earlier draft, or read the passages where two
characters use the same turn of phrase. If you’re editing someone else’s
draft, keep your notes with the passages you’ll want to discuss. Lixity
is open source and its built-in analysis runs offline.

- [Download the desktop app preview](https://lixity.de/guides/installation.html#desktop)
  for macOS, Windows or Linux to open and save your own draft.
- [Watch the product tour](https://lixity.de/#product-tour-preview) to see how
  a receipt changes a sentence in the example novel.
- [Open the read-only example novel](https://lixity.de/demo/report.html) to
  follow a marked passage back to its source.

<a id="what-changes-when-you-move-a-pause"></a>

## A punchline or the start of a ghost story?

> Dad came round for tea every Sunday. Even after his funeral.

That pause gives the storyteller time to raise an eyebrow. Try it with a comma.

> Dad came round for tea every Sunday, even after his funeral.

Now it sounds like a family arrangement. Who sets his place?

[Write the next line in both drafts](https://lixity.de/sandbox/index.html?lang=en&practice=en-rhythm).
Switch between A and B as you write. Lixity shows the word and sentence
counts for both versions. Copy your favourite before leaving or reloading
the workshop. It runs in your browser without an account or installation.

[Follow a manuscript from first line to reading copy](https://lixity.de/blog/index.html) ·
[Try the dialogue exercise](https://lixity.de/guides/word-echo-en.html#dialogue) ·
[Zur deutschen Schreibwerkstatt](https://lixity.de/guides/word-echo-de.html)

## Could you read this scene to a stranger?

> Mum set three plates on the table. Then she put one back.

Who did you expect to walk in? A reader six chapters in might already
know whose plate it was. Someone at a reading has only those two lines.
Try the same check in your own novel. Find the last mention of the
person before the scene, then read the scene on its own. What will
your audience need to know?

[Read the next sentence and decide whether to cut it](https://lixity.de/guides/revise-a-manuscript.html).

## Bring a question from your manuscript

| What happened in the draft? | Where to start |
| --- | --- |
| The chapter lost its nerve after a cut. | [Read the same exchange in a different order.](https://lixity.de/guides/compare-novel-drafts.html) |
| The narrator keeps explaining a gesture. | [Try the scene without its last sentence.](https://lixity.de/guides/revise-a-manuscript.html) |
| A character knows something too soon. | [See what changes when a clue comes earlier.](https://lixity.de/guides/review-story-structure.html) |
| A witness could never have seen the event. | [Follow a corrected record back to the scene.](https://lixity.de/blog/lixity-095-corrected-customs-record.html) |

<a id="start-here"></a>

## Install and start

1. Choose the [desktop preview](https://lixity.de/guides/installation.html#desktop)
   for your computer and [check the installer](https://lixity.de/guides/installation.html#installer-check).
2. Open Lixity. Choose **Try the example offline** for an editable sample,
   **Open a project folder** for an existing project, or **Import a manuscript**
   for a Word (.docx), Markdown or plain text file.
   [First session](https://github.com/mfahsold/lixity/blob/main/docs/ONBOARDING.md)

[Anleitung auf Deutsch](https://lixity.de/guides/installation-de.html#desktop) ·
[PyPI setup for the local browser app and CLI](https://lixity.de/guides/installation.html#install)

<a id="choose-what-leaves-the-project"></a>

## Work with a draft

- **Did the cut change the scene?** Compare saved drafts, read the changed
  lines in context and reopen an earlier version.
  [Writing and recovery](https://github.com/mfahsold/lixity/blob/main/docs/WORKSPACE.md#write-a-manuscript)
- **Which source backs this detail?** Link a passage to a note or an exact
  quotation. Open the saved source to check what it actually says.
  [Research and dossiers](https://github.com/mfahsold/lixity/blob/main/docs/research/USAGE.md)
- **Where do you run out of breath?** Read a scene aloud with the
  teleprompter or listen to a paragraph with a configured voice. If you
  choose an external speech service, it receives the selected text.
  [Audio first steps](https://github.com/mfahsold/lixity/blob/main/docs/AUDIO.md#getting-started)
- **What should a reader see?** Export a manuscript or dossier PDF, or prepare a
  reading website with the chapters and background you choose.
  For a confidential handoff, prepare an agreement before you share the draft.
  [Confidentiality agreement](https://github.com/mfahsold/lixity/blob/main/docs/USAGE.md#nda-agreements) ·
  [Reading website export](https://github.com/mfahsold/lixity/blob/main/docs/WORKSPACE.md#export-a-reading-website)

The interface supports seven languages. Choose the manuscript's analysis
profile before comparing results. English is the default. Analysis coverage
and validation are deepest for German and English.
[Language coverage](https://github.com/mfahsold/lixity/blob/main/docs/LOCALIZATION.md) ·
[Methods](https://github.com/mfahsold/lixity/blob/main/docs/METHODS.md) ·
[Manuals by task](https://github.com/mfahsold/lixity/blob/main/docs/README.md)

Measurements such as sentence length and repetition point to passages worth
rereading. Use the surrounding text to make the editorial decision.
[Validation and limits](https://github.com/mfahsold/lixity/blob/main/docs/STABILITY.md)

## Try the 0.9.6 preview

Use a copy of your project to try these workflows in the CLI and browser
package. Check the [release page](https://github.com/mfahsold/lixity/releases/latest)
for the available package and the [desktop guide](https://lixity.de/guides/installation.html#desktop)
for the version and signing status of each desktop build.

- **Is “Rose” crowding out other words?** Open Project → Analysis and expand
  the sentence rhythm and dialogue settings. Lixity suggests frequent words
  that also appear in character profiles. Review the list before applying it.
  Hiding *Rose* also hides the flower. The manuscript and the character’s
  appearances stay intact. [Word lists](https://github.com/mfahsold/lixity/blob/main/docs/USAGE.md#lixity-motifs)
- **Should “we” count alongside “I”?** Compare the opening counts, choose
  a preset or enter your own words. Each language keeps its own choices.
  Passage explanations also indicate when a project rule replaces or
  disables a built-in pattern.
- **Did I check this cover with this draft?** Reopen the saved print or
  e-book review. A changed file calls for a fresh check. You choose whether
  to include reviews in a backup.
  [Publication tasks](https://github.com/mfahsold/lixity/blob/main/docs/WORKSPACE.md#keep-track-of-publication-tasks)

<a id="try-the-development-version"></a>

## In the development checkout

- **The flashback comes later in the book. When did it happen?** Record what
  happens first, then switch to manuscript order to see where the linked
  passages appear in the open edition.
  [Story and manuscript order](https://github.com/mfahsold/lixity/blob/main/docs/research/USAGE.md#story-order-and-manuscript-order)
- **Which details in this dossier still need a check?** Review source links,
  manuscript links and pending decisions in one CLI report.
  [Research gap reports](https://github.com/mfahsold/lixity/blob/main/docs/research/USAGE.md#research-gap-reports)

## Use the analysis engine

Use the CLI for repeatable file analysis. Choose `--language auto` to opt
into detection. The same engine supports the Python and local HTTP APIs.
The MCP server exposes read-only tools by default, with quotation review
writes available by opt-in for one project.
[Commands and configuration](https://github.com/mfahsold/lixity/blob/main/docs/USAGE.md) ·
[Automation contracts](https://github.com/mfahsold/lixity/blob/main/docs/AGENTS.md) ·
[Agent skill](https://github.com/mfahsold/lixity/blob/main/skills/lixity/SKILL.md)

Try the same repeated word in four tools and trace the result to the passage.
[Compare manuscript analysis tools](https://lixity.de/guides/manuscript-analysis-tools.html)

## How the project is built

The same passage can raise three different questions. How often does a
word occur? Lixity counts it. Has the narrator slipped into the past?
Language-specific rules flag possible shifts and show the cues. Does the
shift work? That decision stays with you.

We check the rules against annotated passages and use [Lean 4 specifications](https://github.com/mfahsold/lixity/tree/main/proofs)
for selected mathematical properties, including the effect of a single
tense cue. These proofs assume the supplied counts. [Product direction](https://github.com/mfahsold/lixity/blob/main/docs/PRODUCT.md)
explains how we decide what to automate.

The Python engine serves the CLI, local browser app and Rust/Tauri desktop
host. The desktop host provides the native window, platform controls and
bundled runtime. Project files and retained research stay in project storage.
Optional connected services have their own data requirements.
[Architecture](https://github.com/mfahsold/lixity/blob/main/docs/ARCHITECTURE.md) ·
[Project backup](https://github.com/mfahsold/lixity/blob/main/docs/PROJECT_BACKUP.md) ·
[Product direction](https://github.com/mfahsold/lixity/blob/main/docs/PRODUCT.md)

## Contribute and verify

Report the installed build, operating system and steps to reproduce the problem
with synthetic or public-domain text. Use the
[documentation map](https://github.com/mfahsold/lixity/blob/main/docs/README.md#maintain-the-documentation)
to find the source of a guide or example before editing it.

```sh
make install-dev
make check
```

[Report an issue](https://github.com/mfahsold/lixity/issues/new/choose) ·
[Contributor guide](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md) ·
[Security policy](https://github.com/mfahsold/lixity/blob/main/SECURITY.md)

## Release, citation and license

> **Version line:** The documentation source version is **v0.9.6**, in the pre-1.0 **0.x** line.
> The 0.x releases are the current preview line. The release history below
> explains the older tags and the criteria for a stable 4.0.0 release.

GitHub and PyPI publish the local browser app and command-line package. The
[desktop download page](https://lixity.de/guides/installation.html#desktop)
shows which installer version is available for your computer. To check the
installed build, open **Tools → System Status & Extensions** on desktop or
run `lixity doctor` for the local browser app.
[Latest GitHub release](https://github.com/mfahsold/lixity/releases/latest) ·
[v0.9.6 release notes](https://github.com/mfahsold/lixity/blob/main/docs/releases/v0.9.6.md) ·
[Changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md) ·
[Release history and numbering](https://github.com/mfahsold/lixity/blob/main/docs/releases/README.md)

Lixity is licensed under **AGPL-3.0-or-later**. You can write and sell your
books with it, including through self-publishing. The former non-commercial
license belongs to historical releases. A separate commercial license is
available for closed-source integrations.
[Licensing guide](https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md) ·
[Funding information](https://lixity.de/guides/support.html) ·
[Legal notice and contact](https://lixity.de/#impressum)

For a specific release, cite its version DOI from the
[release notes](https://github.com/mfahsold/lixity/tree/main/docs/releases)
or the version list on Zenodo. The
[project DOI](https://doi.org/10.5281/zenodo.23390297) covers all archived
versions, including desktop previews.
[Citation metadata](https://github.com/mfahsold/lixity/blob/main/CITATION.cff) ·
[Software paper draft](https://github.com/mfahsold/lixity/blob/main/paper/paper.md)
