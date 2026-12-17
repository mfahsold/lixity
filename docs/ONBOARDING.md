# Start using Lixity

[Documentation map](README.md) · [Install Lixity](INSTALLATION.md) · [Workspace manual](WORKSPACE.md)

Pick a phrase you suspect you use too often. Let Lixity find where it
recurs, then read two of those passages. Would you keep the phrase in
both? You can start with the example before opening your own manuscript.

## Try a revision before opening a project

Try the [writing workshop](demo/report.html#workshop) in your browser.
In the development workspace, open it from the welcome screen or project
actions. Practice creates no project. Copy any lines you want to keep
before leaving or reloading. Check [desktop availability](guides/installation.html#desktop)
before downloading a preview. Choose [Conflict](guides/word-echo-en.html#conflict)
and give each answer one more line. Who has to decide what happens next?

[Compare the hallway scene](guides/word-echo-en.html#repetition).
Read A and B aloud. On a phone, tap A or B to switch. Mark the repetitions
to see where the pause disappeared. Clear the marks to edit either draft.
You can choose a version and return to it after trying another exercise.
Look above each draft for word and sentence counts. A check mark beside
the exercise title shows which version you chose.
Copy any lines you want to keep before reloading or leaving the workspace.
The exercise leaves your manuscript untouched.

For a second pass, [read the same words with different punctuation](guides/word-echo-en.html#rhythm).
Tap the table where you hear a pause. Then [compare two answers to Jonas](guides/word-echo-en.html#dialogue).
Which answer would make you try the handle yourself? These are prepared
reading exercises. Lixity does not score a character’s honesty or suspense.

[Open the full draft](sandbox/index.html?lang=en&preset=rough-draft-en) to select **hall** under **Repeated words**. The exercise
shows one prepared cut. The sandbox starts with the original, counts words
across the longer passage and lists eligible words only from three occurrences.
A word can drop off that list after a cut and still occur twice. Try the same
decision in a paragraph of your own. The sandbox keeps text in your browser.
For saved revisions use the local app and choose **Compare two versions**.

Before installing, [compare two Warehouse 4 chapters](guides/first-look.html#contrast)
or [edit a short sample in the browser exercise](sandbox/index.html). The
read-only demo and the film show different things: the demo is an explorable
English manuscript with research; the film shows a saved revision and export.
Use the [download guide](guides/installation.html#desktop) for desktop previews
or the published browser app and CLI.

<a id="the-journey-at-a-glance"></a>
<a id="see-a-finished-example-first"></a>
## Choose your starting point

| Your starting point | Action |
| --- | --- |
| A folder where you already work | Choose **Open a project folder**, select the folder containing your manuscript, and confirm in the form. From an open workspace, use **Project actions → Open Project**. |
| A file to copy into a new project | Choose **Import a manuscript** on the welcome screen, or **Project actions → New Project → Import manuscript**. Lixity previews a Word, Markdown, or plain-text file before copying it. |
| A new manuscript | Choose **Start writing**, enter a title and manuscript language, and create the project. From an open workspace, use **Project actions → New Project → Start new manuscript**. |
| An example to explore first | Choose **Try the example offline** in the desktop or local browser app to create an editable local copy with sources. A German workspace opens the German manuscript when bundled. Other languages use the English sample. |

If you have worked here before, choose a recent project at the top.
For a first review, expand **Your first manuscript review** below the actions.

1. Start with the example, import a Word, Markdown, or text manuscript, or
   open a project folder.
2. Confirm the manuscript language. Measurements compare only within one
   language profile, so this choice belongs before the first comparison.
3. Open a marked passage, decide whether it stays or changes, and save.

Choose **Compare two versions** or **Check a statement against its source**
on the welcome screen to create a fresh example and jump to that task. Comparing leaves the file
unchanged until you explicitly save. If you already created the example,
**Open a project folder** reopens your copy. In the desktop app, new and
imported manuscripts use a new folder under `~/Lixity` by default; check the
proposed folder in the form and change it before creating the project.

## Session checklist

1. Open or create the project and confirm its folder and manuscript language.
2. Read a paragraph in **Manuscript** and name the question it raises.
3. Compare the surrounding chapters or versions. Open one counted sentence,
   inspect its explanation and press Escape to return to the passage.
   [Read and explore](#read-and-explore)
4. Decide whether to keep or revise it. For a revision, choose **Write**, check
   **Saved locally**, then choose **Close writing**.
   [Writing and recovery](WORKSPACE.md#write-a-manuscript)
5. Reopen linked research, listen or prepare a reading copy only when that next
   step serves the decision.

Starting with an empty manuscript? Write a paragraph first. Later, follow a
[research link](#research-workflow) beside the text or [choose a reading copy](#record-or-share-a-reading).
For a library of sources without a manuscript, start with a [research project](research/USAGE.md#try-it).

## Start with a manuscript

In a Markdown manuscript, use `## Chapter title` headings and blank lines
between paragraphs. For an initial measurement from the terminal:

```sh
lixity analyze manuscript.md --language en
```

English is the default. For automatic language detection, choose
`--language auto`. Start a short-text review with counts, sentence lengths or quoted passages.
A style comparison needs enough measurable chapters and features to build a
reference from your own text. An unavailable comparison gives you no basis
to judge the prose. For a first style comparison, use a multi-chapter example
such as [Effi Briest](examples/effi-briest.html) or
[Pride and Prejudice](examples/pride-and-prejudice.html).
[Language support](LOCALIZATION.md) · [Command reference](USAGE.md#which-command-for-which-question)

## Use the interactive workspace

Open the installed desktop app from your applications menu. If you installed
through the CLI, start the browser workspace with this command
(canonical install in [CLI: current release](INSTALLATION.md#cli-current-release)).

```sh
lixity service start --open
```

For the browser app, open the address reported by the service. The default is
`http://127.0.0.1:8765/`. Use **Project actions** to open or create a project.
This menu starts expanded in an empty workspace. It may be collapsed when a
manuscript is already open. [Start, reconnect or change ports](INSTALLATION.md#running-the-server)

### Open or import?

**Open Project** connects to the existing folder and its research archive.
Use **File → New Window** in the desktop app or open the browser service's
root address in a new tab to keep a second project open. Browser tabs with
the same `/w/…/` address share a view. Reopen a browser project from the
service root after restarting. [Service management](USAGE.md#lixity-service)

**Import a manuscript** opens a preview of one Markdown (`.md`, `.markdown`),
plain-text (`.txt`), or Word (`.docx`) file. The preview estimates words and
chapters. Check the destination and choose the analysis language before
confirming. Confirmation creates a new local project with a manuscript copy and
its own settings.

If configuration or Research setup fails while creating/importing a project,
the app reports incomplete setup and keeps the previous project selected. Created
files remain at the destination named in the message. Correct or save
`lixity.toml`, repair the Research setup if needed, then use **Open Project** to
continue and initialize Research if it is still absent.

### Read and explore

The labels below follow the current source and the demo. The published package
can show older labels. [Check your installed version](INSTALLATION.md#cli-current-release)

1. Read a paragraph in **Manuscript**. Turn on **Analysis** and choose
   **Sentence length** under **Inspect passages**. **Analysis help (?)** explains
   the measurement.
2. Choose **Text matches** to open a counted sentence. Use the arrows in the
   card to continue through the matches in your current reading scope. To
   mark them throughout the visible prose, open **Reading marks** and choose
   **Underline counted passages**. To inspect the paragraph you are already
   reading, use **… → Paragraph details → Explain this passage**.
3. Read **Why this is marked** and **What to check while reading**. For sentence
   length, “A board moved.” counts as three words. In **Sticky sentences**, the
   card highlights the contributing function words and shows the rule and the
   count. Ask whether the sentence's connections are clear when you read it
   within its paragraph. Use **How it’s measured** for the full method.

**Try a cut in the [online demo](demo/report.html) or a development build.**
If you use desktop preview 0.9.5, you can read the same paragraph aloud
twice, skipping the second sentence on the second reading. The preview
installer does not include **Hide sentence**.

In the first paragraph of Warehouse 4, open the second sentence under
**Sentence length** and try **Hide sentence** in the paragraph preview.
Do the scratches on the lock tell you enough about what happened at the gate?
Restore the sentence and read again. Hiding the first or last sentence
instead gives you a different question. The preview leaves the file untouched.

In chapter six, find “Cart seventeen” in the ledger. Select the second
sentence and choose **Include the next paragraph**. Hide the sentence.
What might make Mara suspicious? Restore it. Which two times can you
compare now? The option appears only when another paragraph follows
directly in the same chapter.

**Mark differing paragraphs** compares a paragraph's measurement with its
chapter. The comparison needs enough eligible paragraphs and enough variation.
When the comparison scale is unavailable, **Matches in this chapter** opens
the counted passages that can still be located. For a word pattern, a measured
zero means the rule counted no matches.
[Counted text and paragraph comparison](WORKSPACE.md#counted-text-and-paragraph-comparison)

Once you have explained a marked passage in your own words, open **Analysis
overview** to compare chapters or explore patterns.
**Open passage** suggests the first tense-pattern flag in manuscript order, or
the opening paragraph when no flag meets the threshold. The suggestion explains
its selection. **Back to passage** restores your reading position and prior
analysis display. [Interpret the measurements](guides/interpretation.html)

### Choose a view

On a wide screen, choose a view in the project sidebar. On mobile, the same
views sit above the workspace. Start in **Manuscript** to read your text, open a
dossier alongside it for context, or use **Research** to work with sources and
saved records. Analysis points to differences you can inspect; it does not
decide whether a passage needs revision.

The book button labelled **Research** opens the saved associations for that
paragraph. Its dotted references stay visible with **Analysis** off.
[Read the mark key](guides/interpretation.html#analysis-marks)

The [reader reference](WORKSPACE.md#reading-paragraphs) explains display preferences,
keyboard controls, companion sizing and coverage. Changing a view writes nothing.

| What you want to do | Where to start |
| --- | --- |
| Compare chapter positions | **Analysis overview → Compare chapters → Style → Feature-rank projection**. Select a chapter or use a flat axis view to inspect overlaps. |
| Follow a source into an argument | **Research**: open a dossier, inspect its evidence and follow a saved manuscript quotation. |
| Change the manuscript or analysis setup | **Project**: check the active project and whether a setting is saved or session-only. |

[Dossier media and maps](research/USAGE.md#keep-places-and-journeys-in-a-dossier)
have their own controls. Map tiles use the network; local vectors and sketches
work without the tile background.

## Work through review notes

Open **Analysis overview → Review passages → Tense findings**. Expand a
finding's explanation, then read the passage and decide whether the shift
serves the scene. You can also start from a repetition or passive-pattern
example in **Paragraph details**.
[Save or revisit a review decision](WORKSPACE.md#save-review-decisions)

Read a passage before adding a marker. **Save marker** explicitly writes a
Markdown comment; cancelling writes nothing. Dashboards include marker notes,
so review them before sharing. [Marker usage](USAGE.md#work-markers-editor-visible)
explains retention and exports. Analysis does not rewrite prose.


### Recheck a passage after editing

1. Open a marked passage and use **Paragraph details** to inspect the counted
   text and the rule behind it.
2. Choose **Open paragraph in editor** in the evidence card, edit the passage and wait for
   **Saved locally**. Use
   **Versions → Compare versions** to check the wording against an earlier
   saved copy when needed. [Compare and recover drafts](WORKSPACE.md#compare-versions-and-resolve-a-conflict)
3. Choose **Close writing** to reopen the analysis at the saved passage when
   it can be identified. If the passage is unavailable or ambiguous, follow
   the return message and locate the wording in the chapter. For a tense finding, save a decision
   on the current observation if it still warrants review.
4. If the edit affects a linked quotation or claim, open the research review
   and check its anchor and pinned revision. Accept a changed link explicitly
   after reviewing it. [Review manuscript associations](WORKSPACE.md#link-a-manuscript-quote-to-a-claim)

## Research workflow

The [research guide](research/USAGE.md) owns capture, exact citations, authored
records, manuscript associations and recovery. Retain only permitted source bytes.
Claims and author decisions remain interpretations; saving or finding a passage
does not verify it. Review changed anchors and linked revisions explicitly.

A paragraph's saved associations show each record by title. Open the title for
the current entry; where a saved link points to an older revision, use the
separate **Linked version N** action to inspect that exact earlier record. The
viewer leads to linked dossiers and cited source passages. Close it, then use
**Back to passage** to return to the requesting text. See the
[association workflow](WORKSPACE.md#link-a-manuscript-quote-to-a-claim) for the
pinned/current distinction.
To create an association locally, select text in one paragraph, choose **Link
selection to claim**, review the claim and quote, and explicitly permit quote
retention before **Save association**. The association stores the selected
quotation and its manuscript location with the selected claim version. The
public demo lets you explore saved records without writing them.

### Review a manuscript dossier

Open **Research → Dossiers → From
manuscript → Show suggestions**. Choose a character, scene or place proposal and
read the preview before saving. For a generated character dossier, **Character
in the manuscript** shows the chapter distribution and matching passages in the
currently selected manuscript. A chapter can feature a character without
naming them.

Use **Preview addition** to review a supplement while keeping your earlier
notes. **Save dossier version** adds a new archived revision. To take that
revision to a reading session, reopen it and choose **Download PDF**. The PDF
keeps the saved text and its pinned source quotations. [Dossier proposals and
character reading](research/USAGE.md#manuscript-driven-dossier-drafts) ·
[Dossier PDF contents](research/USAGE.md#download-a-dossier-as-pdf)

<a id="use-zotero-for-sources-and-media-since-v1190"></a>
## Use Zotero for sources and media

### First Zotero capture

Enable Zotero's local API and download the needed attachments. Choose
**Research → Evidence captures → Capture from Zotero**,
then preview a library, collection and attachment before permitting retention.
The Zotero bridge captures PDF/text and PNG/JPEG; it does not capture audio or
video. Lixity separately supports [local PDF/video dossier attachments](research/USAGE.md#retain-a-pdf-or-video-in-a-dossier).
Scanned text needs an OCR backend. The [Zotero reference](research/USAGE.md#zotero-desktop-bridge-since-v1190)
owns setup, refresh, migration and paired backup. Capture enables no background sync.

## Record or share a reading

Open **Teleprompter** in **Manuscript** to rehearse a passage. To generate a
preview with your own voice in a writable project, use one paragraph first.

1. In **Project → Settings → Audio and services**, choose **Record author's voice**.
   In Lixity 0.9.5, choose **Manuscript** and **Suggest
   passage** to read an excerpt sized to your estimated reading speed and the
   saved recording limit. The shorter version ends one sentence earlier when
   available. [Select a passage](AUDIO.md#select-text-for-a-single-recording)
   Select the microphone, review your take and transcript, then choose **Save as
   author voice for this book**. A recording can be played as soon as it is ready.
   Using it as a voice reference also requires a suitable take and transcript.
2. Open **Voice profiles**. If saving the take did not activate it, select a
   profile that accepts a **Reference recording**, select the take and choose
   **Save profiles**. Use **Speech service** to check the engine setup. Recording
   works with microphone access. Generation requires a separate
   [runtime or provider](AUDIO.md#choose-a-synthesis-route).
3. Return to **Manuscript → Listen and direct**, select a paragraph and choose
   **Preview paragraph**. Follow the [baseline workflow](AUDIO.md#check-narration-continuity-before-a-chapter-render)
   to compare references or render a chapter. Then use the
   [direction control guide](AUDIO.md#choose-the-right-direction-control) to
   choose a timed pause, delivery instruction, emphasis or pronunciation change.

Choose **Project actions → Reading website** to share a review workspace, curated
novel or companion. The [workspace export instructions](WORKSPACE.md#export-a-reading-website)
explain chapter limits, included research, optional analysis and saved chapter
audio. Use [manuscript PDF layouts](USAGE.md#lixity-pdf) for a printable reading
copy, or [download a dossier PDF](WORKSPACE.md#download-a-dossier-pdf) for a
saved research record. Review the chosen contents before sharing. Use a
[project backup](PROJECT_BACKUP.md) to retain the selected project files and
archive for later restoration.

## Check your first session and return later

Check that the active project and analysis language match your manuscript.
The project stays in its folder between sessions. Open Lixity from your system's
application launcher, or run the same executable AppImage on Linux. Choose the
project from **Recent projects** in the welcome window or **File → Recent
Projects**. If you moved it, choose **Open Project** and select its new location.
To close, reopen or update the browser app, use
[service management](INSTALLATION.md#running-the-server).

Choose a [project backup](PROJECT_BACKUP.md) to copy saved manuscripts and
retained research together. For a research-only archive or a Zotero library,
start with [research backup and recovery](research/USAGE.md#storage-lifecycle-and-recovery).
Include linked attachments or other files separately when your backup scope requires them.
