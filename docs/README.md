# Lixity documentation

Use this index to find the reference for your task. The app and its metric
guides are available in German, English, French, Spanish, Italian, Portuguese
and Dutch. The technical manuals are maintained in English.
[Language coverage](LOCALIZATION.md)

## Start here

| Starting point | Read or try |
| --- | --- |
| Start with a reading question | [Compare two Warehouse 4 chapters](guides/first-look.html#contrast) · [Read the passage behind a mark](guides/first-look.html#passage) |
| Try a different entry point | [Editable browser exercise](sandbox/index.html) · [Read-only example project](demo/report.html) · [74-second walkthrough](index.html#product-tour-preview) |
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
| Visual assets, brand marks, backgrounds, screenshots and film | [Asset sources and refresh pipeline](ASSETS.md) owns the canonical sources, generated outputs and runbooks. |
| First session and UI workflows | [Onboarding](ONBOARDING.md) owns the first session; [Workspace](WORKSPACE.md) owns reading, writing, research and sharing controls. |
| CLI, configuration and machine contracts | [Usage](USAGE.md) owns commands and settings; [Automation](AGENTS.md) owns JSON, MCP and Python contracts and links to the HTTP and audio references. |
| Formulas, limits and audio | [Methods](METHODS.md) owns formulas; [Stability](STABILITY.md) owns caveats; [Audio](AUDIO.md) owns recording, direction and synthesis; [Research usage](research/USAGE.md) owns archive workflows. |
| Product website and localized homepages | Edit `templates/` and `locales/`. These sources generate the public homepages. |
| Illustrated guides and articles | Edit the HTML source under `guides/` or `blog/`. `make docs-sync` regenerates the paired `.html.md` alternates and the blog feed. |
| Installer cards in the installation guide | Update the reviewed [release catalog](desktop-downloads.json) or [preview record](https://github.com/mfahsold/lixity/blob/main/docs/desktop-test-build.json) through the [desktop download procedure](https://github.com/mfahsold/lixity/blob/main/desktop/README.md#public-desktop-downloads). `make docs-sync` generates the download cards and installer checksums in the HTML. |
| Localized metric reference | The app and Pages share the [metric reference renderer](https://github.com/mfahsold/lixity/blob/main/src/lixity/ui/metric_reference.py). `make docs-sync` generates `guides/metrics/` from it. |
| Shared styles | [Packaged design tokens and components](https://github.com/mfahsold/lixity/tree/main/src/lixity/ui/assets) also ship on Pages. `assets/site.css` owns shared website layout. Use `site-split` for a copy block followed by media, `site-split--media-first` for a leading image on wide screens, and `site-panel` and `site-media` for the shared surfaces. `assets/home.css` owns homepage-specific placement. |
| Demo, example reports and screenshots | Follow the [demo maintenance guide](https://github.com/mfahsold/lixity/blob/main/docs/demo/README.md) and [screenshot procedure](screenshots/README.md). They identify the source fixture, reviewed outputs and generation order. |
| Product tours and software or website walkthroughs | Use the [video runbook](videos/README.md). |
| Agent skills and local discovery | Use the [agent setup and verification guide](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#agent-setup-and-verification). |
| Wiki and offline reference bundle | `docs/wiki/` provides short entries into the manuals. The `llms-full.txt` bundle is generated from maintained documentation. |

Use [Product direction](PRODUCT.md) to check the audience, promise and evidence
before revising public copy. Keep the same canonical website URL when updating a
syndicated article. Check [the publication procedure](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#publish-and-verify-pages) for the deployed version.

Use the [public guides](https://lixity.de/#guides),
[articles](blog/index.html) or [Wiki](https://github.com/mfahsold/lixity/wiki)
for shareable introductions.
[Documentation workflow](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md#updating-documentation-and-pages)

## Historical records and proposals

- [Published releases](https://github.com/mfahsold/lixity/releases) link to the code and packages for each tag. The [release-note sources](https://github.com/mfahsold/lixity/tree/main/docs/releases) preserve numbering and migration history. The [changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md) tracks current development.
- The [manuscript editing design archive](MANUSCRIPT_EDITING_RFC.md) leads to the original design and acceptance criteria. The [workspace manual](WORKSPACE.md#write-a-manuscript) describes current editing.
- The [Rust evaluation](RUST_EVALUATION_RFC.md) records performance measurements and proposed experiments. [Architecture](ARCHITECTURE.md) describes the layers in use.
- The [research documentation map](research/README.md) links to the scientific review, archive design and later proposals.
