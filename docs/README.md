# Lixity documentation

Use this index to find the reference for your task. The app and its metric
guides are available in German, English, French, Spanish, Italian, Portuguese
and Dutch. The technical manuals are maintained in English.
[Language coverage](LOCALIZATION.md)

## Start here

| Starting point | Read or try |
| --- | --- |
| Start with a reading question | [Compare two Warehouse 4 chapters](guides/first-look.html#contrast) · [Read the passage behind a mark](guides/first-look.html#passage) |
| Try an example in the browser | [Editable exercise](sandbox/index.html) · [Example manuscript](demo/report.html) · [English walkthrough](index.html#product-tour-preview) · [Rundgang auf Deutsch](index-de.html#product-tour-preview) |
| Download Lixity or check your installed version | [Desktop previews](guides/installation.html#desktop) · [Installation auf Deutsch](guides/installation-de.html#desktop) · [Browser app and CLI](guides/installation.html#install) · [Installation and updates](INSTALLATION.md) |
| Open your first manuscript and inspect a finding | [First session in your project](ONBOARDING.md) |

Use **Tools → System Status & Extensions** to identify a desktop build, or
`lixity doctor --port PORT` to compare the invoked CLI with the managed browser
listener on that port. The [installation manual](INSTALLATION.md#refresh-a-checkout-or-a-packaged-service)
shows where to check the source, installed apps and public delivery channels.
[Offline help](INSTALLATION.md#read-documentation-offline)

## Find a task

| I want to… | Workflow | Detailed reference |
| --- | --- | --- |
| Write, compare versions and recover a draft | [Editing and recovery](WORKSPACE.md#write-a-manuscript) · [Compare versions](WORKSPACE.md#compare-versions-and-resolve-a-conflict) | [Editing contract](AGENTS.md#native-manuscript-editing) |
| Find counted text or compare chapters | [Analysis overview and reading marks](WORKSPACE.md#explore-language-in-the-browser) · [Read a difference in context](guides/interpretation.html) | [Metric reference](guides/metrics/en.html) · [Analysis commands](USAGE.md#linguistic-text-analysis) |
| Record a review decision or reopen a deferred finding | [Save review decisions](WORKSPACE.md#save-review-decisions) | [CLI and storage](USAGE.md#lixity-analysis-review) |
| Follow a quotation or review a character dossier | [Dossier beside the manuscript](WORKSPACE.md#read-a-dossier-beside-the-manuscript) · [Review a draft dossier](ONBOARDING.md#review-a-manuscript-dossier) | [Research manual](research/USAGE.md#find-a-task) |
| Retain material from Zotero or scanned PDFs | [First Zotero capture](ONBOARDING.md#first-zotero-capture) | [Zotero](research/USAGE.md#zotero-desktop-bridge) · [PDF extraction and OCR](research/USAGE.md#self-hosted-pdf-and-ocr-extraction) |
| Share a manuscript, dossier or reading website | [Manuscript PDF](WORKSPACE.md#download-a-manuscript-pdf) · [Dossier PDF](WORKSPACE.md#download-a-dossier-pdf) · [Reading website](WORKSPACE.md#export-a-reading-website) | [PDF layouts](USAGE.md#lixity-pdf) · [Dossier PDF contents](research/USAGE.md#download-a-dossier-as-pdf) · [Website scope](USAGE.md#lixity-export-site) |
| Rehearse a passage or record an author voice | [First recording and preview](ONBOARDING.md#record-or-share-a-reading) | [Teleprompter and author voice](AUDIO.md#author-voice-recording-and-listening) · [Manuscript passage for a single take](AUDIO.md#select-text-for-a-single-recording) |
| Set pronunciation, direct a passage or render chapter audio | [Baseline and chapter comparison](AUDIO.md#check-narration-continuity-before-a-chapter-render) · [Direction and pronunciation controls](AUDIO.md#choose-the-right-direction-control) | [Synthesis routes and setup](AUDIO.md#choose-a-synthesis-route) · [Speech automation](AGENT_AUDIO.md#native-speech) |
| Reopen a project or inspect generated outputs | [Project structure and outputs](WORKSPACE.md#inspect-project-structure) | [Build outputs](USAGE.md#lixity-build) · [Service and diagnostics](INSTALLATION.md#running-the-server) |
| Back up and restore | [Project backup](PROJECT_BACKUP.md) includes the selected project files and retained research | [Research archive recovery](research/USAGE.md#export-and-restoration) covers retained evidence |

<a id="which-document-owns-an-instruction"></a>

## Understand results and integrate Lixity

| Information | Maintained reference |
| --- | --- |
| Counting rules, limits and tested language coverage | [Methods](METHODS.md) · [Validation and limits](STABILITY.md) · [Language support](LOCALIZATION.md) |
| CLI, project settings and machine-readable responses | [Commands and configuration](USAGE.md) · [Automation](AGENTS.md) · [HTTP](AGENT_HTTP.md) · [Audio contracts](AGENT_AUDIO.md) |
| Use Lixity from an AI agent | [Lixity skill](https://github.com/mfahsold/lixity/blob/main/skills/lixity/SKILL.md) · [MCP setup and tools](AGENTS.md#model-context-protocol-mcp-server) |
| Application layers, desktop host and project boundaries | [Architecture](ARCHITECTURE.md) |
| Reader, annotations and UI component contracts | [Workspace presentation architecture](WORKSPACE_ARCHITECTURE.md) |
| Archives, evidence anchors and static reading websites | [Research and publication architecture](RESEARCH_ARCHITECTURE.md) · [Research data model](research/DATA_MODEL.md) |
| Speech planning, jobs, workers and capture | [Audio integration architecture](AUDIO_ARCHITECTURE.md) |
| Public website events and statistics | [Measurement architecture](ARCHITECTURE.md#public-website-measurement) · [Retrieve and verify counts](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#public-website-measurement) |
| Development, checks and publication | [Contributor guide](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md) · [Desktop maintainers' guide](https://github.com/mfahsold/lixity/blob/main/desktop/README.md) |
| Product priorities, feedback criteria and user study | [Product direction](PRODUCT.md) · [Task-based user study protocol](https://github.com/mfahsold/lixity/blob/main/docs/USER_STUDY_PROTOCOL.md) · [Compare manuscript workflows](guides/manuscript-analysis-tools.html) |
| Licensing and project funding | [Licensing](LICENSING.md) · [Project funding and use of funds](guides/support.html) |
| Report a bug or security issue | [GitHub issues](https://github.com/mfahsold/lixity/issues) for reproducible bugs · [Security policy](https://github.com/mfahsold/lixity/blob/main/SECURITY.md) for private reports |

## Maintain the documentation

| Surface | Where to make the change |
| --- | --- |
| Homepages, shared controls and visual assets | Use `templates/` and `locales/` for the homepages. Use the [asset source map](ASSETS.md) for shared layout, branding, screenshots and films. |
| Guides and articles | Edit the HTML under `guides/` or `blog/`. `make docs-sync` generates Markdown alternates and the blog feed. |
| Demo editions and media | Use the [demo maintenance guide](https://github.com/mfahsold/lixity/blob/main/docs/demo/README.md) for fixture changes. Follow the [screenshot](screenshots/README.md) and [video](videos/README.md) runbooks for captures. |
| Installer cards | Use the [desktop download procedure](https://github.com/mfahsold/lixity/blob/main/desktop/README.md#public-desktop-downloads) to update the [release catalog](desktop-downloads.json) or [preview record](https://github.com/mfahsold/lixity/blob/main/docs/desktop-test-build.json). `make docs-sync` generates the cards and checksums. |
| First session and recurring tasks | [Onboarding](ONBOARDING.md) covers the first session. [Workspace](WORKSPACE.md) covers reading, writing, research and sharing. |
| Commands, machine contracts and agent setup | [Usage](USAGE.md) covers commands and settings. [Automation](AGENTS.md) covers interfaces and response contracts. [Agent setup](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#agent-setup-and-verification) covers discovery and verification. |
| Analysis, research and audio | Use [Methods](METHODS.md) for formulas, [Stability](STABILITY.md) for limits, [Research usage](research/USAGE.md) for archives and [Audio](AUDIO.md) for recording, direction and synthesis. The app and site share the [localized metric renderer](https://github.com/mfahsold/lixity/blob/main/src/lixity/ui/metric_reference.py). |
| Wiki and reference bundle | Maintain the [Wiki](https://github.com/mfahsold/lixity/wiki) sources under `docs/wiki/` and the manuals they reference. `make docs-sync` generates `llms-full.txt`. |

Check the audience, promise and evidence in [Product direction](PRODUCT.md)
before revising public copy. Keep the canonical URL of a syndicated article.
Use the [preview and publication procedure](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#updating-documentation-and-pages)
to review the staged version and verify the live result.

## Historical records and proposals

- [Published releases](https://github.com/mfahsold/lixity/releases) link to the code and packages for each tag. The [release-note sources](https://github.com/mfahsold/lixity/tree/main/docs/releases) preserve numbering and migration history. The [changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md) tracks current development.
- The [manuscript editing design archive](MANUSCRIPT_EDITING_RFC.md) leads to the original design and acceptance criteria. The [workspace manual](WORKSPACE.md#write-a-manuscript) describes current editing.
- The [Rust evaluation](RUST_EVALUATION_RFC.md) records performance measurements and proposed experiments. [Architecture](ARCHITECTURE.md) describes the layers in use.
- The [research documentation map](research/README.md) links to the scientific review, archive design and later proposals.
