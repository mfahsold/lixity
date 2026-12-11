# Product direction and capability boundaries

> Version line: this documentation describes source **v0.9.4** on the pre-1.0 **0.x** line.
> [Release history and numbering](https://github.com/mfahsold/lixity/blob/main/README.md#release-citation-and-license).

Lixity helps novelists revise a draft with the passage in view. Chapter and
revision comparisons help locate a change. A measurement opens at the words
it counted. When a scene depends on research, the writer can reopen the
source version linked to that passage. The same record can support later
editorial feedback.

## Current priority

Run the [task-based user study](https://github.com/mfahsold/lixity/blob/main/docs/USER_STUDY_PROTOCOL.md) with 5–8 authors and
editors outside the project. Start with a novelist and the current desktop
preview. Observe whether they can open the passage behind a measurement,
return to their place, and save and reopen an edit without coaching. Use
the observed obstacles to decide what to fix next.

The study remains the priority for core product decisions. Maintain the
passage-to-revision workflow and qualify the desktop installation path.
Defer mobile ports, additional speech capabilities, publishing formats,
native analysis kernels and new promotional formats. Support the audio
workflows already in the checkout, including the optional German
tiny-voca-de passage preview.

Alongside the study, evaluate one bounded research improvement. Can
authors turn an identified passage into a useful dossier entry with fewer
manual steps, while checking the wording and deciding what to keep?
Start with place names and movement statements. Keep the public examples
focused on opening a passage, making a decision and saving an edit.

## Capability tiers until 4.0

| Tier | Capabilities | Development rule until the stable gates pass |
| --- | --- | --- |
| Core | Analysis, passage access, chapter/revision comparison, editing and recovery, review decisions | Prioritize features that address an observed obstacle from the study or the first-session checks. |
| Adjacent | Research archive and dossiers, PDF and reading-website export, confidentiality agreement | Maintain existing records and formats. Evaluate local passage suggestions in the existing research workflow before broader integration. |
| Studio | Audio engines and teleprompter, story rehearsal, genre corridors, geographic place lookup | Supported as shipped, but not expanded; new engines or formats need study evidence. |
| Maintainer ops | Brand assets, screenshots, videos, pages staging, release rehearsals | Kept out of the everyday product path and targets (see `Makefile.ops`). |

The core study and the bounded research comparison have separate evidence
requirements. A feature decision names the author task, the observed
obstacle and the acceptance evidence.

## First revision

1. [Read the Warehouse 4 scene](guides/first-look.html#receipt). Inspect
   Mara’s dispatch receipt and decide what she can sign for.
2. Compare the two versions of her sentence in the browser exercise. Decide
   whether the shorter version keeps her question about the blank line.
3. Explore the [full workspace](demo/report.html) to follow a measurement or
   a source back to its passage. The public report is read-only.
4. To revise your own manuscript, install the [desktop preview](guides/installation.html#desktop)
   or the [published CLI and browser app](INSTALLATION.md#cli-current-release).

[Find the next task in the documentation](README.md#find-a-task).

## The promise

The local workspace includes writing, reading and research. Built-in analysis
runs offline. The website and its seven demo editions have their own language
choices. The workspace follows the manuscript's analysis profile, with English
as the default. Analysis coverage is deepest in German and English.
[Language support](LOCALIZATION.md) · [Architecture](ARCHITECTURE.md)

### Reader-first narrative

Use this order in product pages, onboarding and public examples:

1. Read the passage and name the question.
2. Compare the surrounding chapters or versions.
3. Inspect the exact text behind the measurement.
4. Decide whether to keep or revise the passage.
5. Reopen research only when the decision depends on it.
6. Listen or share when the work is ready to be heard or read by someone else.

Introduce the worked example at the passage. Show an individual count when
it helps the reader check what the mark means.

### From a passage to a dossier

The author can follow a scene to a pinned source, review the exact wording,
and decide what belongs in a dossier. Keep the same interaction when
research suggestions help find names, locations or movement statements.
A useful suggestion reduces the search and assembly work while preserving
the context needed to judge it.

Development source includes an optional, explicitly invoked CLI preview
for selected manuscript paragraphs. It can suggest characters, places and
movement statements using LangExtract and a local Ollama model. It returns
unreviewed candidates with exact text selectors. Movement suggestions quote
the full sentence so reporting, planning and negation can remain visible.
The author checks the proposed interpretation before recording anything.
The public release and desktop preview claims remain tied to their exact
builds. [Local passage suggestions](research/USAGE.md#local-passage-suggestions)

Evaluate the current rules and simpler local model alternatives on the
same text before retiring a heuristic. The first proposed product step
is to review place suggestions in the existing dossier composer and
compare the time and corrections needed to prepare a usable entry.
[Research workflow](research/USAGE.md#manuscript-driven-dossier-drafts)

### Confidential editorial handoff

The confidentiality agreement generator supports authors who want to prepare
an agreement before sharing an unpublished manuscript with an editor or
reader. Open **Confidentiality agreement** under **Project**, including
before importing a manuscript. Preview or download the agreement before
deciding which manuscript material to share.
[Generate an agreement](USAGE.md#nda-agreements)

In the study, check whether authors find the compact entry without a hint
and understand that preview and download prepare a document for them to
handle separately.
[Study protocol](https://github.com/mfahsold/lixity/blob/main/docs/USER_STUDY_PROTOCOL.md#optional-handoff-probe)

## What Lixity counts — and what it cannot prove

| What Lixity counts (L0/L1) | What Lixity cannot prove (L3–L5) |
| --- | --- |
| **Deterministic surface counts:** words, sentences, recognized quotation spans, local phrase echoes and language-profile lexical cues. | **Literary quality or editorial verdicts:** measurements support human review; no deviation is a mistake, a prose grade or an instruction to rewrite. |
| **Internal draft comparisons:** chapter-to-chapter shifts and revision diffs under the same settings (medians, MAD corridors, exploratory `z*` / FDR review shortlists). | **Calibrated significance or reader effect:** baselines belong to the supplied draft, not a genre norm; exploratory shortlists are not calibrated p-values or measured reader reactions. |
| **Explicit evidence links:** passage locations for every count and version-pinned links to retained research records. | **Deep syntax, speaker identity or factual truth:** default cues are lexical heuristics; quotation spans are punctuation-based; optional grammar models remain bounded by documented parser limits; retaining a source does not verify its claim. |

[Methods](METHODS.md) documents the formulas. [Validation and limits](STABILITY.md)
records empirical bounds and known failure modes.

## Benefits we can demonstrate

| You want to… | What to show |
| --- | --- |
| See how sentence rhythm changes across chapters | Compare the two chapters in **Analysis overview**. Open the passage and inspect the counted sentences. Return to the draft to decide whether the contrast serves the scene. [Chapter comparison](guides/first-look.html#contrast) |
| See why a sentence was marked | Open a counted result in **Manuscript**, explain the count and return to the paragraph. [First look](guides/first-look.html#passage) |
| Decide whether to revise a passage | Compare the draft with the saved text in **Write** under the same settings. Check which version was saved and how to recover earlier text. [Writing and recovery](WORKSPACE.md#write-a-manuscript) |
| Revisit the research behind a scene | Open **Research for this passage** and follow a quotation or dossier to its retained version. [Dossiers beside the manuscript](WORKSPACE.md#read-a-dossier-beside-the-manuscript) |
| Try a different reveal order | Write an intended beat in **Story rehearsal** and try another order for the cards. Review a card again after the associated text changes. [Story rehearsal](WORKSPACE.md#compare-scene-evidence-and-rehearse-an-intent) |
| Rehearse in your own voice | Open **Teleprompter**, read with the passage cues and record a microphone take. Listen to it and review the transcript before using an excerpt as a voice reference. [Teleprompter](AUDIO.md#manuscript-teleprompter-direction-cues-phonetics-and-synchronized-dossier-images) |
| Hear a passage in the selected narrator's voice | Set the project's voice profile, then use **Listen and direct → Preview paragraph**. Adjust pronunciation or delivery and compare by ear. Use **Chapter audio** when you are ready to render, review and keep a chapter for a reader copy. [Audio workflow](AUDIO.md#getting-started) |
| Share the material a reader needs | Prepare a manuscript PDF, a saved dossier PDF or a reading website with the chapters and background you select. Check the prepared copy before sharing. [Reading website](WORKSPACE.md#export-a-reading-website) |

The [Warehouse 4 demo](demo/report.html) opens directly at a marked passage.
Use a synthetic local project to demonstrate editing, saving, recovery and
new exports. Use the same passage and task when assessing other tools.
[Workflow comparison and sources](guides/manuscript-analysis-tools.html)

## Capability boundaries

- **Measurements support review.** Show the words, the counting rule and any
  limit that affects interpretation. Identify the version, text, language
  profile and settings when comparing results.
  [Methods](METHODS.md) · [Validation and limits](STABILITY.md)
- **The project holds its text, decisions and evidence.** Saved references can
  point to a specific source revision. Review the selected project and file
  inventory when exporting, backing up or restoring.
  [Research guide](research/USAGE.md) · [Project backup](PROJECT_BACKUP.md)
- **Model suggestions carry evidence for review.** Keep optional extraction
  separate from deterministic measurements. A literal quote locates an
  observation. The author decides what the quote supports, whether a
  statement reports an event, and whether to save it. The CLI preview
  sends selected displayed paragraphs to a configured loopback daemon
  and creates no research records.
  [Local passage suggestions](research/USAGE.md#local-passage-suggestions)
- **Recording and generated speech have distinct setup needs.** Recording
  needs access to the selected microphone. Synthesis needs the chosen optional
  runtime or a configured provider. The selected engine determines which
  pronunciation and delivery controls apply. Preview the export to see which
  instructions it carries and listen to the rendered passage to judge the
  result. An explicitly selected remote provider receives the text required
  for rendering. [Audio workflow](AUDIO.md#getting-started) ·
  [Validation and limits](STABILITY.md)
- **Sharing is a deliberate step.** The site exporter prepares an explicit set
  of pages for sharing. The local agreement generator supports a confidential
  handoff and leaves the decision to send or share with the author.
  [Export a reader or companion](WORKSPACE.md#curate-a-reader-publication)

<a id="implementation-and-release-status"></a>

## Installation and availability

The browser app and CLI are distributed together as a Python package. The
desktop download guide shows the available preview builds and any qualified
release installers. Preview builds use ad-hoc signing on macOS and are
unsigned on Windows. Development changes appear in the changelog before
they reach a release. Check the source or artifact identity when the
declared version appears on more than one build.
[Downloads](guides/installation.html#desktop) ·
[Check the build you're using](INSTALLATION.md#refresh-a-checkout-or-a-packaged-service) ·
[PyPI](https://pypi.org/project/lixity/) ·
[Changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md)

[Project funding and payment status](guides/support.html) ·
[Desktop distribution](https://github.com/mfahsold/lixity/blob/main/desktop/README.md#public-desktop-downloads)

## Development status for author voice

The [v0.9.4 release](https://github.com/mfahsold/lixity/releases/tag/v0.9.4)
is the public download baseline. The changes below are in development source
after that tag.

- The recording studio and CLI suggest text from the current manuscript. The
  studio uses the project's saved limit of up to 60 seconds and transfers the
  selected wording to the draft transcript. [Recording workflow](AUDIO.md#select-text-for-a-single-recording)
- A local MLX ZONOS3 check on Apple Silicon used one synthetic voice and no
  directed segments. The installed app and CLI produced identical WAV bytes
  for that fixture. A regression test separately exercises split retries and
  verifies the join and frame count. [Development build](https://github.com/mfahsold/lixity/commit/740499fecfaaaccd29ae00830290dbc1d3949b17) · [Local ZONOS3 workflow](AUDIO.md#choose-a-synthesis-route)

The next evidence is repeated preview and chapter listening with synthetic or
reviewed public-domain passages. Compare short and near-limit references under
the same settings. Record failures, joins, intelligibility and opt-in author
feedback on voice resemblance. [Listening workflow](AUDIO.md#check-narration-continuity-before-a-chapter-render)

<a id="what-should-come-next"></a>

## How to judge progress

| Workflow | Evidence to collect |
| --- | --- |
| First session | Ask a first-time user to choose the offline sample, confirm its destination, explain one finding and return to the same paragraph. Then ask them to find **Write**. Repeat with keyboard, touch, larger text and a narrow window. [First session](ONBOARDING.md) |
| Chapter comparison | Ask a writer or editor to explain a difference between two chapters, find the contributing text and return to the reading position. Repeat when the comparison is unavailable and check whether they can still find measured passages. Record where they needed help. [Analysis marks and limits](guides/interpretation.html#analysis-marks) |
| Desktop distribution | Verify the exact candidate files and their hashes. Exercise a fresh installation, first launch, upgrade and rollback on each supported system. Open the sample in the installed app. [Installer qualification](https://github.com/mfahsold/lixity/blob/main/desktop/README.md#review-and-publish-one-candidate) |
| From evidence to editing and back | Ask an author or editor to explain a counted pattern, choose **Open paragraph in editor**, save a change and check the refreshed **Paragraph details**. Repeat with moved, duplicated or deleted text. Record whether the reader returned to an identified passage or explained why it could not. [Writing and return](WORKSPACE.md#write-a-manuscript) |
| Recheck an earlier review | Save a tense decision, then change the manuscript or analysis settings. Check that the earlier decision and reviewed revision are recognizable and that the current observation still needs an explicit decision. [Review decisions](WORKSPACE.md#save-review-decisions) |
| Revision and research | Ask an author or editor to make a recoverable change and open a dossier with a pinned source. Include a word replacement that leaves the measured totals unchanged and check that the comparison still shows the wording. Check the saved result after reopening, including interruption, conflict or restore when relevant. [Writing and recovery](WORKSPACE.md#write-a-manuscript) |
| Passage to dossier | Compare a manual entry with an entry prepared from local suggestions on the same passages. Record elapsed review time, omissions, corrections and unsupported interpretations. Include ambiguous names and reported, planned and negated movements. [Local passage suggestions](research/USAGE.md#local-passage-suggestions) |
| Audio | Ask the author to replay a microphone take, save a reviewed voice reference and audition a generated paragraph after editing a pronunciation. Ask which of those recordings will be available in a reader export, then check the retained chapter against the manuscript revision. Record runtime and model for synthesis checks. Listen for omitted or repeated words, voice changes and audible joins. [Audio workflow](AUDIO.md#getting-started) · [Audio methods](METHODS.md) |
| Large projects | Time readiness, readable text, the first evidence jump and return on the same input. Measure archive validation separately from index queries. Keep evidence, saved project data and recovery in the checks when changing implementation. [Desktop and large-project priorities](RUST_EVALUATION_RFC.md#desktop-and-large-project-priorities) |

Keep observation records free of private manuscript text and search terms. Use
the [task-based user study protocol](https://github.com/mfahsold/lixity/blob/main/docs/USER_STUDY_PROTOCOL.md) for structured
author and editor comprehension and usability sessions. For public discovery,
compare visits to the demo and installation guide, search impressions and
clicks over comparable periods. Record language and referral context before
attributing changes to copy or discovery work.

<a id="reuse-before-building"></a>

Build on the existing editor and shared engine. Compare implementation
alternatives on the same inputs and acceptance checks.
[Architecture](ARCHITECTURE.md#evolution-without-a-second-product-path) ·
[Archived product assessment](https://github.com/mfahsold/lixity/blob/d78968750b99ec27e8bfbae195c60bad7ff45fc0/docs/PRODUCT.md)
