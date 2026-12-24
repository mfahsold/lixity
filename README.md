# <img src="https://lixity.de/assets/brand/icon-192.png" width="64" height="64" alt=""> Lixity

[![PyPI](https://img.shields.io/pypi/v/lixity)](https://pypi.org/project/lixity/)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](https://github.com/mfahsold/lixity/blob/main/LICENSE)
[![Zenodo source archive v0.9.6](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25392777-blue)](https://doi.org/10.5281/zenodo.25392777)

**Write and revise a novel on your own computer.** Work in chapters, compare an
edit in context and reopen the source behind a line. Choose which chapters and
background go into a reading copy. Lixity is open source and its built-in
analysis runs offline.

[Download the desktop preview](https://lixity.de/guides/installation.html#desktop) ·
[Open the browser example](https://lixity.de/demo/report.html) ·
[What is Lixity?](https://lixity.de/blog/what-is-lixity.html) ·
[Official website](https://lixity.de/) ·
[Anleitung auf Deutsch](https://lixity.de/guides/installation-de.html#desktop)

[![Lixity cover: One desk for a novel — Write, revise and share offline](https://lixity.de/assets/writing/lixity-overview-cover-en.png)](https://lixity.de/blog/what-is-lixity.html)

<a id="start-here"></a>

## Install and start

Choose the [desktop preview](https://lixity.de/guides/installation.html#desktop)
for macOS, Windows or Linux. The guide lists system requirements and signing
status and offers an [installer check](https://lixity.de/guides/installation.html#installer-check).
On the welcome screen, choose **Start writing** or **Open a project folder**.
Choose **Import a manuscript** to copy a Word (.docx), Markdown or plain-text
draft into a new project. **Try the example offline** opens an editable copy
of Warehouse 4 with its research sources. [First session](https://github.com/mfahsold/lixity/blob/main/docs/ONBOARDING.md)

<a id="choose-what-leaves-the-project"></a>

## Follow a manuscript from first line to reading copy

Start with the [full Lixity overview](https://lixity.de/blog/what-is-lixity.html)
([Auf Deutsch](https://lixity.de/blog/was-ist-lixity-de.html)), follow the
fictional Warehouse 4 manuscript in three walkthroughs with short films, or
explore the latest v0.9.8 editing and motif workflow.

| Task | Walkthrough |
| --- | --- |
| See how writing, analysis, research and export fit together | [What is Lixity? One offline workspace for writing, revision and research](https://lixity.de/blog/what-is-lixity.html) |
| Write the opening and pick up where you left off | [Write two chapters, save and reopen the same project](https://lixity.de/blog/start-a-manuscript.html) |
| Revise the line that depends on a source | [Follow the customs correction and compare Mara’s two replies](https://lixity.de/blog/lixity-095-corrected-customs-record.html) |
| Polish the opening and share a chapter | [Make a one-word cut and open the exported reading copy](https://lixity.de/blog/manuscript-to-reader.html) |
| Format visibly in Write, find motifs by alias and review safely (v0.9.8) | [Follow a motif from draft to dossier in Lixity 0.9.8](https://lixity.de/blog/lixity-098-writing-and-review.html) |

[All articles](https://lixity.de/blog/index.html) ·
[Was ist Lixity? (Deutsch)](https://lixity.de/blog/was-ist-lixity-de.html) ·
[Lixity 0.9.8 auf Deutsch](https://lixity.de/blog/lixity-098-schreiben-und-pruefen-de.html) ·
[Manuals by task](https://github.com/mfahsold/lixity/blob/main/docs/README.md#find-a-task)

<a id="what-changes-when-you-move-a-pause"></a>

## Try a line in your browser

> Dad came round for tea every Sunday. Even after his funeral.

Where would you leave the pause?
[Try both versions and write the next line](https://lixity.de/sandbox/index.html?lang=en&practice=en-rhythm).
The exercise runs without an account or installation. Copy the version you
want to keep before leaving or reloading the page.
[Zur deutschen Schreibwerkstatt](https://lixity.de/guides/word-echo-de.html)

## Read the results in context

Read a marked passage to decide whether to keep a repetition or a possible
tense shift. Compare drafts using the same manuscript language. The interface
supports seven languages, with the broadest analysis coverage in German and
English.

[Language coverage](https://github.com/mfahsold/lixity/blob/main/docs/LOCALIZATION.md) ·
[Methods](https://github.com/mfahsold/lixity/blob/main/docs/METHODS.md) ·
[Validation and limits](https://github.com/mfahsold/lixity/blob/main/docs/STABILITY.md) ·
[Project backup](https://github.com/mfahsold/lixity/blob/main/docs/PROJECT_BACKUP.md)

## Use the CLI or connect a tool

The [PyPI package](https://pypi.org/project/lixity/) includes the CLI and local
browser app. Python, local HTTP and MCP use the same analysis engine.
Choose `--language auto` explicitly to detect a manuscript language. MCP stays
read-only by default, with project-bound quotation review writes available
when enabled.

[Install the browser app and CLI](https://lixity.de/guides/installation.html#install) ·
[Commands and configuration](https://github.com/mfahsold/lixity/blob/main/docs/USAGE.md) ·
[Automation and MCP](https://github.com/mfahsold/lixity/blob/main/docs/AGENTS.md)

<a id="try-the-development-version"></a>

## Contribute and verify

```sh
make install-dev
make check
```

Include the installed build, operating system and a synthetic example when
reporting a problem.

[Contributor guide](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md) ·
[Report an issue](https://github.com/mfahsold/lixity/issues/new/choose) ·
[Security policy](https://github.com/mfahsold/lixity/blob/main/SECURITY.md)

## Release, citation and license

The documentation source version is **v0.9.8**. The download guide identifies
each [desktop preview](https://lixity.de/guides/installation.html#desktop) by build.

[Latest GitHub release](https://github.com/mfahsold/lixity/releases/latest) ·
[v0.9.8 release notes](https://github.com/mfahsold/lixity/blob/main/docs/releases/v0.9.8.md) ·
[Changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md) ·
[Release history and numbering](https://github.com/mfahsold/lixity/blob/main/docs/releases/README.md)

Lixity is licensed under **AGPL-3.0-or-later**. You can write and sell books
with it, including through self-publishing. A separate commercial license
is available for closed-source integrations.
[Licensing guide](https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md) ·
[Funding](https://lixity.de/guides/support.html) ·
[Contact](https://lixity.de/#impressum)

Cite the [v0.9.6 software source archive](https://doi.org/10.5281/zenodo.25392777)
or find the DOI for another version in its release notes. The
[project DOI](https://doi.org/10.5281/zenodo.23390297) identifies the full
collection, which also includes preview and media archives.
[Citation metadata](https://github.com/mfahsold/lixity/blob/main/CITATION.cff)
