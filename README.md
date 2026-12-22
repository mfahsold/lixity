# <img src="https://lixity.de/assets/brand/icon-192.png" width="64" height="64" alt=""> Lixity

[![PyPI](https://img.shields.io/pypi/v/lixity)](https://pypi.org/project/lixity/)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](https://github.com/mfahsold/lixity/blob/main/LICENSE)
[![Zenodo source archive v0.9.6](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25392777-blue)](https://doi.org/10.5281/zenodo.25392777)

**Write and revise a novel on your own computer.** Start a chapter, compare
two versions in context, or return to the source behind a line. When you
share a draft, choose which chapters and background your reader receives.
Lixity is open source and its built-in analysis runs offline.

[Official website](https://lixity.de/) ·
[Download the desktop preview](https://lixity.de/guides/installation.html#desktop) ·
[Open the browser example](https://lixity.de/demo/report.html) ·
[Anleitung auf Deutsch](https://lixity.de/guides/installation-de.html#desktop)

<a id="start-here"></a>

## Install and start

1. Choose the [desktop preview](https://lixity.de/guides/installation.html#desktop)
   for macOS, Windows or Linux. The download guide lists platform support,
   signing status and an [installer check](https://lixity.de/guides/installation.html#installer-check).
2. On the welcome screen, choose **Start writing** for a new manuscript,
   **Open a project folder** to keep working on an existing project, or
   **Import a manuscript** to copy a Word (.docx), Markdown or plain text
   draft into a new project.
3. To explore with a prepared manuscript and sources, choose
   **Try the example offline** for an editable copy of Warehouse 4.
   [First session](https://github.com/mfahsold/lixity/blob/main/docs/ONBOARDING.md)

<a id="choose-what-leaves-the-project"></a>

## Follow a manuscript from first line to reading copy

The Warehouse 4 series uses one fictional story to show how the work moves
through Lixity. Each article has a passage to try, a short film and an
observable result.

| Task | Walkthrough |
| --- | --- |
| Write the opening and pick up where you left off | [Write two chapters, save and reopen the same project](https://lixity.de/blog/start-a-manuscript.html) |
| Revise the line that depends on a source | [Follow the customs correction and compare Mara’s two replies](https://lixity.de/blog/lixity-095-corrected-customs-record.html) |
| Polish the opening and share a chapter | [Make a one-word cut and open the exported reading copy](https://lixity.de/blog/manuscript-to-reader.html) |

[All articles](https://lixity.de/blog/index.html) ·
[Die erste Szene auf Deutsch](https://lixity.de/blog/manuskript-beginnen-de.html) ·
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

Counts, repetition marks and possible tense shifts lead back to the words
in the manuscript. Read the passage to decide what belongs there. The
interface supports seven languages. Choose the manuscript language before
comparing measurements. German and English have the broadest analysis coverage.

[Language coverage](https://github.com/mfahsold/lixity/blob/main/docs/LOCALIZATION.md) ·
[Methods and validation limits](https://github.com/mfahsold/lixity/blob/main/docs/STABILITY.md) ·
[Project backup](https://github.com/mfahsold/lixity/blob/main/docs/PROJECT_BACKUP.md)

## Use the CLI or connect a tool

The [PyPI package](https://pypi.org/project/lixity/) includes the CLI and
local browser workspace. Use the CLI for repeatable file analysis and choose
`--language auto` to opt into language detection. The same engine supports
Python, local HTTP and MCP. MCP is read-only by default and supports
project-bound quotation review writes when enabled.

[Install the browser app and CLI](https://lixity.de/guides/installation.html#install) ·
[Commands and configuration](https://github.com/mfahsold/lixity/blob/main/docs/USAGE.md) ·
[Automation and MCP](https://github.com/mfahsold/lixity/blob/main/docs/AGENTS.md) ·
[Architecture](https://github.com/mfahsold/lixity/blob/main/docs/ARCHITECTURE.md)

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

The documentation source version is **v0.9.6**. The download guide identifies
each [desktop preview](https://lixity.de/guides/installation.html#desktop) by build.

[Latest GitHub release](https://github.com/mfahsold/lixity/releases/latest) ·
[v0.9.6 release notes](https://github.com/mfahsold/lixity/blob/main/docs/releases/v0.9.6.md) ·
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
