# Lixity documentation

Write a scene, compare two drafts or follow a sentence back to its source.
The app and metric guides support seven languages. The technical manuals are
maintained in English. [Product direction](PRODUCT.md) · [Language coverage](LOCALIZATION.md)

## Start here

- **Desktop preview.** Choose the build for macOS, Windows or Linux. The
  download page shows its source version and signing status.
  [Desktop downloads](guides/installation.html#desktop) · [Installation auf Deutsch](guides/installation-de.html#desktop)
- **Published browser app and CLI.** Install the current package to work
  locally in your browser or terminal. [Published package setup](INSTALLATION.md#cli-current-release)
- **Development checkout.** Follow the setup and checks for working from
  source. Some features below are marked as development workflows.
  [Contributor guide](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#development-setup)

[Open your own draft or an editable example](ONBOARDING.md) · [Offline help](INSTALLATION.md#read-documentation-offline)

### From first line to reading copy

Follow the fictional Warehouse 4 manuscript through three worked examples.
Each article has a short film and written steps.

1. [Start a manuscript](blog/start-a-manuscript.html). Write the first scene
   and reopen your saved chapters.
2. [Revise against a source](blog/lixity-095-corrected-customs-record.html).
   Open the linked customs correction and compare two dialogue versions.
3. [Check a one-chapter reading copy](blog/manuscript-to-reader.html).
   Save a final edit and open the exported ZIP before sharing it.

[Deutsch](blog/manuskript-beginnen-de.html) · [Read-only example](demo/report.html) · [Browser writing exercise](sandbox/index.html?lang=en&practice=en-rhythm)

## Find a task

| Task | Where to start |
| --- | --- |
| Write and revise | [Edit, save and recover a draft](WORKSPACE.md#write-a-manuscript) · [Compare versions](WORKSPACE.md#compare-versions-and-resolve-a-conflict) |
| Read analysis in context | [Find the counted passage](WORKSPACE.md#explore-language-in-the-browser) · [Interpret chapter differences](guides/interpretation.html) |
| Review and record decisions | [Save a review decision](WORKSPACE.md#save-review-decisions) · [Check literary evidence after a revision](WORKSPACE.md#review-literary-evidence-across-revisions) |
| Work with research | [Open a dossier beside the manuscript](WORKSPACE.md#read-a-dossier-beside-the-manuscript) · [Review a draft dossier](ONBOARDING.md#review-a-manuscript-dossier) · [Research tasks](research/USAGE.md#find-a-task) |
| Bring in source material | [First Zotero capture](ONBOARDING.md#first-zotero-capture) · [PDF extraction and OCR](research/USAGE.md#self-hosted-pdf-and-ocr-extraction) |
| Read aloud and record | [First recording](ONBOARDING.md#record-or-share-a-reading) · [Teleprompter and listening](AUDIO.md#author-voice-recording-and-listening) · [Speech and chapter audio](AUDIO.md#choose-a-synthesis-route) |
| Share a reading copy | [Manuscript PDF](WORKSPACE.md#download-a-manuscript-pdf) · [Dossier PDF](WORKSPACE.md#download-a-dossier-pdf) · [Reading website](WORKSPACE.md#export-a-reading-website) · [Confidential handoff](USAGE.md#nda-agreements) |
| Inspect files, back up or restore | [Project structure](WORKSPACE.md#inspect-project-structure) · [Project backup](PROJECT_BACKUP.md) · [Research archive recovery](research/USAGE.md#export-and-restoration) |

Development workflows include [story and manuscript order](research/USAGE.md#story-order-and-manuscript-order)
and [dossier gap reports](research/USAGE.md#research-gap-reports).

<a id="which-document-owns-an-instruction"></a>

## Understand results and integrate Lixity

| Information | Maintained reference |
| --- | --- |
| Counting rules, limits and tested language coverage | [Metric reference](guides/metrics/en.html) · [Methods](METHODS.md) · [Validation and limits](STABILITY.md) |
| What tense cues can tell us about speech, memories and thought | [Narrative context research and offline audit](NARRATIVE_CONTEXT.md) |
| CLI, project settings and machine-readable responses | [Commands and configuration](USAGE.md) · [Automation contracts and editing](AGENTS.md) · [HTTP](AGENT_HTTP.md) · [Audio contracts](AGENT_AUDIO.md) |
| Use Lixity from an AI agent | [Lixity skill](https://github.com/mfahsold/lixity/blob/main/skills/lixity/SKILL.md) · [MCP setup and tools](AGENTS.md#model-context-protocol-mcp-server) |
| Architecture and data boundaries | [Application and desktop host](ARCHITECTURE.md) · [Workspace presentation](WORKSPACE_ARCHITECTURE.md) · [Research and publication](RESEARCH_ARCHITECTURE.md) · [Research data model](research/DATA_MODEL.md) · [Audio](AUDIO_ARCHITECTURE.md) |
| Services and diagnostics | [Local browser service](INSTALLATION.md#running-the-server) · [Public website measurement](ARCHITECTURE.md#public-website-measurement) |
| Licensing and project funding | [Licensing](LICENSING.md) · [Project funding and use of funds](guides/support.html) |
| Report a bug or security issue | [GitHub issues](https://github.com/mfahsold/lixity/issues) for reproducible bugs · [Security policy](https://github.com/mfahsold/lixity/blob/main/SECURITY.md) for private reports |

## Maintain the documentation

| Surface | Where to make the change |
| --- | --- |
| Homepages, shared controls and visual assets | Use `templates/` and `locales/` for the homepages. Use the [asset source map](ASSETS.md) for shared layout, branding, screenshots and films. |
| Guides and articles | Edit the HTML under `guides/` or `blog/`. `make docs-sync` updates the blog feed. `scripts/stage_pages.py` generates the Markdown alternates at staging time. |
| Demo editions and media | Use the [demo maintenance guide](https://github.com/mfahsold/lixity/blob/main/docs/demo/README.md) for fixture changes. Follow the [screenshot](screenshots/README.md) and [video](videos/README.md) runbooks for captures. |
| Installer cards | Use the [desktop download procedure](https://github.com/mfahsold/lixity/blob/main/desktop/README.md#public-desktop-downloads) to update the [release catalog](desktop-downloads.json) or [preview record](https://github.com/mfahsold/lixity/blob/main/docs/desktop-test-build.json). `make docs-sync` generates the cards and checksums. |
| Manuals and contracts | Update the guide for the task above and its owning contract. Use the [agent verification procedure](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#agent-setup-and-verification) for interface changes. Update the [shared metric renderer](https://github.com/mfahsold/lixity/blob/main/src/lixity/ui/metric_reference.py) for explanations shown in the app and on the site. |
| Wiki and reference bundle | Maintain the [Wiki](https://github.com/mfahsold/lixity/wiki) sources under `docs/wiki/` and the manuals they reference. `scripts/stage_pages.py` generates `llms-full.txt` at staging time (or run `python scripts/build_llms_full.py` locally). |

Check the audience, promise and evidence in [Product direction](PRODUCT.md)
before revising public copy. Keep the canonical URL of a syndicated article.
Each [blog article](blog/index.html) should give authors a passage or project
to work on, a concrete action in Lixity and a result they can inspect. Use
reviewed synthetic or public-domain examples for workflow demonstrations.
When retiring published copy, replace the article at its old URL with a
signpost to the relevant maintained page, remove it from the index and sitemap,
and regenerate the feed. Keep implementation details in the owning manual.
Use the [preview and publication procedure](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#updating-documentation-and-pages)
to review the staged version and verify the live result.

## Historical records and proposals

| Record | Status |
| --- | --- |
| [Published releases](https://github.com/mfahsold/lixity/releases) and [release notes](releases/README.md) | Packages, numbering and migration notes. Follow the [changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md) for current development. |
| [Manuscript editing design archive](MANUSCRIPT_EDITING_RFC.md) | Historical design and acceptance criteria. Current behavior is the [workspace manual](WORKSPACE.md#write-a-manuscript). |
| [Rust evaluation](RUST_EVALUATION_RFC.md) | Completed experiments and measurements. [Architecture](ARCHITECTURE.md) describes the layers in use. |
| [Frontend simplification RFC](FRONTEND_SIMPLIFICATION_RFC.md) | Proposed consolidation with measurements of maintenance cost. |
| [Research documentation map](research/README.md) | Index of current behavior, design and later proposals. |
