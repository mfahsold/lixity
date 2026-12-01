# Product direction and capability boundaries

> Version line: this documentation describes source **v0.9.4** on the pre-1.0 **0.x** line.
> Historical 1.x/3.x tags predate the numbering reset; a larger number does not mean a newer release.

## First revision

1. Load two versions of a Warehouse 4 sentence in the [browser exercise](sandbox/index.html?lang=en).
   Compare what changed and decide whether Mara’s question about the blank line survives.
2. [Open the passage in context](guides/first-look.html#passage) and inspect what was counted.
   Compare the surrounding chapters before changing your own draft.
3. Install for your system: [desktop preview](guides/installation.html#desktop)
   or the [published CLI and browser app](INSTALLATION.md#cli-current-release).
4. In your own project, compare a draft with the saved version, reopen linked
   research, then listen or share only when the passage calls for it.

If you only read one more page after this, make it the [documentation map](README.md#find-a-task).

## The promise

Lixity helps authors revise a novel with the passage in view. It is especially
useful when a draft depends on research or when an editor needs to explain a
change against an earlier version. A chapter comparison locates a passage. A mark shows
what entered the count, and a draft comparison shows what changed during revision.
When a detail depends on research, the linked source version can be reopened.
Listening and sharing come after the editorial decision, not before it.

The local workspace includes writing, reading and research. Built-in analysis
runs offline. The **website language** is selected independently. The **workspace
language follows the manuscript's analysis profile**. Interface resources cover
seven languages (German, English, French, Spanish, Italian, Portuguese and
Dutch), while analysis coverage varies and is deepest for German and English.
English is the default analysis language. [Language support](LOCALIZATION.md) ·
[Architecture](ARCHITECTURE.md)

### Reader-first narrative

Use this order in product pages, onboarding and public examples:

1. Read the passage and name the question.
2. Compare the surrounding chapters or versions.
3. Inspect the exact text behind the measurement.
4. Decide whether to keep or revise the passage.
5. Reopen research only when the decision depends on it.
6. Listen or share when the work is ready to be heard or read by someone else.

The 22-function-word example belongs inside the explanation of a mark. It is
not the product's opening promise.

## What Lixity counts — and what it cannot prove

| What Lixity counts (L0/L1) | What Lixity cannot prove (L3–L5) |
| --- | --- |
| **Deterministic surface counts:** words, sentences, recognized quotation spans, local phrase echoes and language-profile lexical cues. | **Literary quality or editorial verdicts:** measurements support human review; no deviation is a mistake, a prose grade or an instruction to rewrite. |
| **Internal draft comparisons:** chapter-to-chapter shifts and revision diffs under the same settings (medians, MAD corridors, exploratory `z*` / FDR review shortlists). | **Calibrated significance or reader effect:** baselines belong to the supplied draft, not a genre norm; exploratory shortlists are not calibrated p-values or measured reader reactions. |
| **Explicit evidence links:** passage locations for every count and version-pinned links to retained research records. | **Deep syntax, speaker identity or factual truth:** default cues are lexical heuristics; quotation spans are punctuation-based; optional grammar models remain bounded by documented parser limits; retaining a source does not verify its claim. |

Full formulas live in [Methods](METHODS.md); empirical bounds and known failure modes live in [Validation and limits](STABILITY.md).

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

The [Warehouse 4 demo](demo/report.html) is a fixed example for close reading.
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
- **Recording and generated speech have distinct setup needs.** Recording
  needs access to the selected microphone. Synthesis needs the chosen optional
  runtime or a configured provider. The selected engine determines which
  pronunciation and delivery controls apply. Preview the export to see which
  instructions it carries and listen to the rendered passage to judge the
  result. An explicitly selected remote provider receives the text required
  for rendering. [Audio workflow](AUDIO.md#getting-started) ·
  [Validation and limits](STABILITY.md)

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

| Workflow | Status |
| --- | --- |
| Prepare a single author-voice take | The recording studio and CLI suggest a contiguous passage from the current manuscript. The studio uses the project's saved recording limit up to 60 seconds and carries the chosen wording into a draft transcript. [Recording workflow](AUDIO.md#select-text-for-a-single-recording) |
| Preview a saved voice and render a chapter | The local MLX ZONOS3 route was exercised on Apple Silicon with one synthetic voice reference and zero directed segments. The installed app and CLI produced identical WAV bytes for that fixture. [Development build with that check](https://github.com/mfahsold/lixity/commit/740499fecfaaaccd29ae00830290dbc1d3949b17) |
| Recover from incomplete long takes | A regression test forces the split retry and verifies the join and the exact frame count. A successful ordinary render does not exercise that branch. [Local ZONOS3 workflow](AUDIO.md#choose-a-synthesis-route) |

Next, repeat the same preview and chapter task across several synthetic or
reviewed public-domain passages and collect opt-in author feedback on
intelligibility, voice resemblance and audible joins. Review short and
near-limit references with the same passage and settings. Track render
failures, output duration and use of retries. Use the resulting listening
notes when evaluating voice quality. Compare one supported control at a time
against the baseline. [Baseline and direction workflow](AUDIO.md#check-narration-continuity-before-a-chapter-render)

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
