# Lixity workspace manual

Lixity can find a recurring phrase across chapters, show where two drafts
differ and reopen the source you linked to a scene. Start with one of those
passages and decide what to change. The desktop and local browser apps
share the same workspace. Menus use the source
version's English labels. Localized routes prioritize German. Check your
[installed build](INSTALLATION.md#where-lixity-is-published) if controls differ.

In the [public demo](demo/report.html), follow **Lixity** to return to the
website. Press Escape to close the workshop and return to the control that
opened it. Direct workshop links return focus to the demo navigation.

In the current development build, try [the ticket scene](demo/report.html#workshop-ticket).
Does Jan sound more convincing if he shows you his ticket before he speaks?
Edit either draft in the workshop. If you narrow the window while editing,
the active draft stays visible with your selection intact. When you return
to an exercise, the workshop restores the last active draft and its text
selection. These edits last until you leave or reload the page. Copy any lines you want to keep. Your
project manuscript stays untouched.

Choose **Compare your own paragraph** from the **Exercise** list or after
picking a draft. Paste a passage into A. B follows A until you first edit
B. From then on both versions stay independent, even if you empty B or
switch exercises. Copy your preferred wording before leaving the workspace.
Pasted passages have no link to a manuscript file.

In the development build, open a paragraph’s actions in the reader and
choose **Compare paragraph**. The workshop opens two copies with the cursor
in B. The chapter and line numbers identify the source. Press Escape to return
to the paragraph. Reopening the same paragraph restores its comparison while
the document stays open and the source is unchanged. In the public demo, copy
your version before reloading.

In an editable project, change A or B and choose the version to keep.
Select **Preview in manuscript** to read it in context. **Text changes**
opens at the first difference when Lixity can compare the verified paragraph.
Select **Draft to review** beside an excerpt to jump to the change in the
full draft. Editing the full draft switches back to the whole manuscript
comparison and its size limits. Check the surrounding paragraphs, then choose
**Use as draft**. The cursor lands after the change you were reviewing. If
you edited the draft in the preview, you can continue where you left off.
The editor pauses automatic saving
until you choose **Save this draft**. Close the editor to refresh the analysis.
If you saved the preview unchanged as a single paragraph, the reader reopens
its details even if the original paragraph appeared twice. Choose **Compare
paragraph** again to start from the saved wording. You can compare earlier
revisions in the editor.

To try a cut, open **Paragraph details**, choose **How does the paragraph
read without one sentence?** and select **Hide sentence**. Read the next
paragraph alongside it if you like. In an editable project, **Preview in
manuscript** carries just the shortened paragraph into the comparison.
The following paragraph stays intact. Use **Show sentence again** to undo
the trial before opening the comparison.

You can also open a marked example and edit its paragraph directly.
Save and close the editor to compare the original with the revised
paragraph. Lixity skips the comparison if the paragraph only moved,
was split or deleted, or can no longer be identified reliably.

On return, the paragraph details show how many passages matched each
available passive, modal, nominal, filter or sensory pattern before and
after your edit. For example, **1 → 0** means the pattern no longer
matches. **1 → 1** means the count stayed the same. The words may have
changed. Check the marks in context before deciding whether to revise
again. Patterns with no matches in either version are omitted. Changing
project settings suppresses this comparison.

Replacing “might” with “can” leaves the number of modal verbs unchanged.
When a pattern gains and loses matches in the same edit, the count also
shows how many were added and removed. Lixity compares the exact marked
wording, including case, and counts repeated wording separately. Moving
the same wording within the paragraph preserves the count.

Select a count to open an example. Lixity starts with a newly matched
wording when it can identify one. If another copy of an existing match
appears, the count can change without identifying which copy was added.
You can open the count while the examples load. Press Escape to keep
the example closed. Once the example opens, **Next match** steps through
the other examples. Escape
returns focus to the count. The examples cover all current matches,
including ones that were already present. A row ending in zero has no
current example to open. If you had no measure selected, the first count
you open sets the reader measure. An existing selection stays in place.

If exact evidence is unavailable, incomplete or still loading, you may
see only the totals. The detailed comparison skips replacements longer
than 240,000 UTF-16 code units and categories with more than 512 original
matches. The temporary return record references the saved paragraph by
checksum and offsets without retaining the deleted wording.

Finish any pending editor changes first. If the file changed on disk, copy
your wording before refreshing the reader. If the paragraph differs from
its source lines (for example, because of formatting), copy your wording
into the editor by hand to preserve the original markup.

On compact screens, open **Project actions** to read the manuscript counts. In a narrow companion pane, choosing a dossier folds its controls into a summary bearing the selected title. Open the summary to switch dossiers. Website preflight reports the export language and any chapter limit alongside the included full dossiers.

Chapter headings and manuscript prose share a serif reading face. The workspace uses the system sans serif for controls and a monospace face for shortcuts and code. In research search and audio editions, record titles use the section heading size, decision status uses the control size, and revision, recording origin and duration use the smaller note size. Audio edition summaries identify a selected take and any chapter-text change before the chapter is expanded.

[Onboarding](ONBOARDING.md) covers creating, importing and opening projects.
[Installation](INSTALLATION.md) covers app setup, updates, optional workers
and integrations. See the [CLI reference](USAGE.md), [audio manual](AUDIO.md)
and [research manual](research/USAGE.md) for specialist workflows.

| Your next task | Start here |
| --- | --- |
| Write, undo or recover a draft | [Write a manuscript](#write-a-manuscript) |
| Inspect one language pattern while reading | [Connected first session](#a-connected-first-session), then [Reading paragraphs](#reading-paragraphs) |
| Investigate rhythm, vocabulary or readability | [Explore language in the browser](#explore-language-in-the-browser) |
| Understand a marked word or value | [Counted text and paragraph comparison](#counted-text-and-paragraph-comparison), then [Explore a passage](#explore-a-passage) |
| Find text or review analysis findings | [Search](#searching-the-manuscript), [Start a review](#start-a-review), [Save review decisions](#save-review-decisions) |
| Compare language patterns across chapters | [Style area](#style-area), [Settings and interpretation](#settings-and-interpretation), [Style-space navigation](#style-space-navigation) |
| Read evidence beside the text | [Dossier alongside](#read-a-dossier-beside-the-manuscript), [Claim associations](#link-a-manuscript-quote-to-a-claim) |
| Review and save character, scene or place notes | [Manuscript dossiers](#research-in-context), [Dossier proposal rules](research/USAGE.md#manuscript-driven-dossier-drafts) |
| Leave an explicit note in the manuscript | [Work markers](#work-markers-editor-visible) |
| Inspect files and project settings | [Project structure](#inspect-project-structure), [Saved project settings](#saved-project-settings) |
| Record a take, audition a passage or keep a chapter recording | [Audio workflow](AUDIO.md#getting-started) |
| Edit the delivery of a passage while reading | [Passage direction beside the manuscript](AUDIO.md#passage-direction) |
| Prepare a recipient's copy | [Manuscript PDF](#download-a-manuscript-pdf), [Dossier PDF](#download-a-dossier-pdf), [Reading website](#export-a-reading-website), [Preflight](#check-a-reading-website-before-exporting) |
| Recover an unavailable source or missing control | [Source freshness](#source-availability-and-saved-analysis), [Troubleshooting](#troubleshooting) |

## Before you begin

Open the desktop app from your application launcher, or use
[`lixity service start --open`](INSTALLATION.md#cli-current-release) for the local browser app. Choose **Open Project**
to reconnect an existing project, or confirm an import preview to create a
copy at the selected destination. The manuscript stays in its project folder.
[First session and offline example](ONBOARDING.md#choose-your-starting-point)

When saving a desktop export, wait for the save confirmation. Cancelling
the file chooser leaves the export unsaved. If saving fails, keep the draft
open, check the available space and try another folder. If opening a project
from your file manager fails, confirm that you can still access the file
and select it again using **Open Project**.

To work on two projects at once, open the app's home address in a new browser
tab and use **Project actions → Open Project**. Each project view has its own
`/w/…/` address and uses the selected project's settings. Duplicating a tab at
that address opens the same view. After a restart, return to the home address
and reopen the projects you need.
[Service commands and view limits](USAGE.md#lixity-service)

DOCX import caps source bytes and streamed document XML at 32 MiB each, ZIP
entries at 4,096 and converted UTF-8 at 16 MiB. Oversize imports fail before
publication. Atomic output preserves the source, including when a destination
aliases it. Local editing has its own limits.

<a id="write-a-manuscript-unreleased"></a>
<a id="write-a-manuscript"></a>

## Write a manuscript

In an editable project, choose **Write** (the pen beside the focus control)
to begin editing. On narrow phones, look for **Overview** and the dossier
beside **Analysis**. Scroll inside the toolbar for additional analysis tools.
The local app opens CodeMirror in the manuscript workspace and
loads its bundled assets locally. It supports selected `.md`, `.markdown` and
`.txt` files inside the project, in UTF-8, up to 4 MiB of encoded source.
UTF-8 BOM and uniform LF/CRLF are preserved. Mixed endings, CR-only text, binary
content and unsupported encodings are rejected rather than silently converted.
Public exports remain read-only and do not contain the editor bundle.

Use **Reading settings** in Write to adjust text size, line width and line spacing.
The same preferences apply in the reader. Markdown headings, emphasis and
scene breaks are styled in place, with their source markers visible and
editable.
Literal code has a fixed-width typeface and its contents stay available
for direct editing.

Autosave starts after 800 ms idle or up to four seconds of continuous typing.
**Saved locally** confirms server acknowledgement. The toolbar stays visible
while paused or scrolling. Undo and redo span autosaves. **Versions** offers
comparison, recovery and **Download draft**, which saves the editor buffer as
separate Markdown. See [project backup and restore](PROJECT_BACKUP.md) for
saved manuscript and research files.

**Close writing** saves pending edits and returns to the reader. A changed file
reloads the reader, recalculates analysis and resets undo history. Without a
reload, the previous analysis returns and the next **Write** retains the cursor
and undo history. Save failures and conflicts keep the editor open for status,
recovery or comparison.

Right-click in the editor, press **Shift+F10**, or open **Format** in the
writing toolbar to find editing and formatting commands. Your text selection
stays marked while you choose a command. The menu opens clear of the visible
selection when there is room. Escape closes the menu and returns
focus to the editor or its toolbar button. On narrow layouts, **Format**
also holds the commands shown directly in the wide toolbar. Use your usual clipboard shortcuts,
the desktop **Edit** menu, or Shift+right-click for the platform's text menu.

Select text within a paragraph to apply **Bold** or **Italic**. On a
formatted span, place the cursor inside it or select the entire span to
remove that emphasis. The toolbar and Format menu show the active style.
**Chapter heading** can change a Markdown heading that starts with `#`.
With text selected, **Scene break** inserts a separator after the selected
lines and keeps the selected text. Each formatting action can be undone in one step.

Open **Dossier alongside** to keep research beside the editor. Where text links
are available, use **Text associations** to show or hide them. Lixity remembers
this display preference in your browser. When reviewing a link in the reader,
inspect the candidate before accepting its association. Changes to manuscript
text leave accepted research links and past analysis decisions for you to review.

**Find / replace** opens the bundled CodeMirror search panel (also Ctrl/Cmd+F).
It supports case-sensitive, whole-word and regular-expression searches, individual
replacement and replace-all. Replacement edits the current buffer and follows
normal autosave. A replace-all is one undoable operation.

To edit a passage after reviewing an analysis finding, jump to the passage in
the reader and choose **Write**. The editor starts at the visible source block.
For a return to a specific measurement, use **Open paragraph in editor** in that
paragraph's evidence card. **Close writing** reopens **Paragraph details** and
the selected analysis layer when the saved reader can identify the paragraph.
If a counted span was selected, the reader highlights it when the same words
can be found. When unchanged surrounding text identifies one replacement
paragraph, the reader can reopen that paragraph and report that the selected
words are missing.
A split paragraph can reopen at the selected span when the surrounding source
identifies the edited area and exactly one new paragraph there contains the
span. When other lines also changed, the reader requires unique surrounding
anchors and an identifiable chapter. Paragraph details show the newly calculated values. Without a selected
span, the reader can reopen a unique moved passage or a single replacement with
unchanged surrounding text. An ambiguous or missing target falls back to the
identified chapter with an explanation. If the chapter cannot be identified
either, the reader reports that too. The return
does not save a review decision or update a research link.

### Compare versions and resolve a conflict

When another tab or an external editor changes the file, Lixity rejects the
conflicting save, retains the submitted draft and pauses autosave. The text in
the editor stays available. With a network error or interrupted save, use
**Versions → Download draft** to keep a copy of the current buffer.

The notice above the editor distinguishes a confirmed recovery copy from
edits still in the editor. Choose **Compare versions** to inspect the text
changes immediately. **Decide later** keeps saving paused while you write.
After a conflict, **Save** opens the comparison with the latest editor text,
including edits made after the rejected save. Cancelling leaves the file and
the editor unchanged. The retained copy remains available in **Versions**.

1. Open **Versions → Compare versions**. The dialog shows **Last acknowledged
   text**, **Current file** and **Draft to review**. The last acknowledged text
   is the editor's last confirmed revision. To compare a recovery copy, choose
   it in **Versions** before opening the comparison.
2. Inspect **Text changes** for each adjacent pair of versions. Conflict
   comparisons expand these changes first. Open **Measured values** when
   you want to inspect the numbers. Use
   **Previous change** and **Next change** to move between changed excerpts.
   Select a version label to focus that part of the full text. The preview
   updates as you edit **Draft to review**, independently of the measurements.
   If the comparison exceeds the preview limits, the full versions remain
   available below. Expand **Unsaved
   text in the editor** to copy from your current working text when there are
   unsaved changes. **Use as draft** brings your candidate into the editor with
   autosave paused. Lixity asks before replacing different unsaved text or
   closing a comparison with edits. **Cancel** in that confirmation keeps both
   the comparison draft and the editor text.
3. Choose **Save this draft** to apply the result. The save checks the exact
   file revision shown in the comparison. If the file changed again, open a
   fresh comparison before trying to save.

All three texts use the same settings and, with detection enabled, the
current file's detected language. Chapter deltas require a match. A dialogue
share rising from 25% to 50% increases by 25 percentage points. Text remains
available when measurements fail. Timeline values retain their original
measurement rules. New comparisons remeasure retained text where possible and
leave gaps when values cannot be compared.

**Versions → Session evolution** loads saved-revision measurements on demand.
Writing and autosave show text and save status.

### Use recovery copies and project backups

Choose an entry in **Versions → Choose a recovery copy**. **Load as draft**
opens a retained copy for review with saving paused. If the editor already has
unsaved changes, choose **Compare versions** to review the selected copy
alongside your working text. **Download draft** saves a separate Markdown copy
of the text currently in the editor. For saved versions identified by their
SHA-256 checksum, Lixity verifies the retained bytes before loading the text.
A mismatch leaves the manuscript and recovery copy untouched.
**Remove recovery copy** asks for confirmation. If the selected copy changes
while the prompt is open, Lixity refreshes the list so you can review it again.

Recovery lives in `.lixity/editing/recovery.sqlite3`, with up to 20 previous source
versions and eight unresolved drafts per document. Unresolved drafts are not
silently evicted. When all slots are occupied, **Versions** opens and the
current text stays unsaved. Download it first, then compare and explicitly
remove a reviewed draft to free a slot. Save again to submit your latest
edits. The
**Versions** panel shows the retained counts and the size of the project-wide
recovery store. This directory contains manuscript text and must remain private
and excluded from version control.
It is not included in public reading exports. Use [project backup and restore](PROJECT_BACKUP.md) for an explicit
verified inventory of saved manuscript, selected settings, research and attachments.
Add [the recovery option](PROJECT_BACKUP.md#include-editor-recovery-copies)
to include retained previous text and unresolved server-side drafts for the
selected manuscript. After restoring to a new folder, verify the copies from
**Versions → Choose a recovery copy** before saving any recovered text.
When the same save is retried after a process interruption, Lixity uses the
journal's verified base revision and retained source bytes to complete its
timeline. If the exact base cannot be recovered, the timeline keeps the gap.
Changes made before an autosave request reaches the server are not guaranteed
recoverable; failed/offline saves remain visibly unsaved. Browser-close warnings
are an additional safeguard, not reliable persistence. Atomic writes and retained
copies do not guarantee power-loss durability or prevent every race with an
uncooperative external editor.

| Surface | Available work |
| --- | --- |
| Local app | Read, inspect measurements, open projects, apply settings and explicitly save supported manuscript/research actions |
| `lixity dashboard` HTML | Offline manuscript and analysis snapshot; no project settings or manuscript/research writes |
| Review website | Fixed manuscript/analysis copy with the explicitly included research; no live project writes |
| Reader or companion website | Curated recipient view; no import, recalculation or local project editing |

## Explore language in the browser

Start with one question: do sentence lengths vary between chapters, or does a
passage use different vocabulary from its surroundings? Inspect the counts,
then read the passage to decide what the difference means in context.

1. Open the text and confirm its analysis language in **Project → Settings**.
   Website language preferences do not select a linguistic profile. Applying
   analysis settings rebuilds the dashboard; record the settings used for a comparison.
2. Open **Analysis overview**. In the local workspace, choose
   **Compare chapters** for the chapter matrix or style measurements, or
   **Explore patterns** for sentence rhythm. Choose a comparison within the
   supplied text rather than treating its internal reference as a population norm.
3. Return to a passage and open its measurement explanation. **Underline counted passages**
   exposes the words or sentences behind the value. **Mark differing paragraphs**
   describes a separate comparison with the chapter. Read both in context.
4. Check the [formula](METHODS.md), [language coverage](LOCALIZATION.md) and
   [interpretation limits](STABILITY.md) before drawing a conclusion. An unknown
   measurement is not zero, and a statistical difference is not a literary fault.
5. For a reproducible record, follow the [CLI text-analysis workflow](USAGE.md#linguistic-text-analysis)
   to export JSON alongside the input provenance, version and explicit settings.
   Keep samples, segmentation and preprocessing comparable across runs.

When two measurements change together, inspect their inputs and the counted
passages. For example, a chapter with more short dialogue turns can have a
lower overall sentence length while narration stays similar. See the
[worked comparisons](guides/interpretation.html#compare-signals).

The research archive can retain supporting evidence and authored observations.
It does not automatically merge retained sources into the manuscript's analysis.

### Start with one saved chapter

Open **Chapter overview** at a chapter heading in the local manuscript.
Choose a chapter or follow a connection to another one. The overview reads
the last saved manuscript. Save your draft first if you want to include edits.

- Read the exact quotation and reason behind a wording or other author decision.
  A passage that can no longer be located has no jump to a guessed paragraph.
- Compare the current claim with the revision pinned to a passage. The earlier
  statement is available when the revision changed. A change since linking
  can predate your last reading session.
- Follow other chapters linked to the same claim or a relationship you recorded
  between claims. Adjacent chapters are listed separately in manuscript order.
- Open a saved translation assignment from either edition to inspect the two
  current and, where retained, two earlier texts. Missing historical text stays
  unavailable. Unassigned passages appear separately from saved pairs.

Refresh the overview after another decision. A count of unlocated records
applies to the edition. Records with an unambiguous original chapter title
can still appear there for review. A failed check is labelled separately.
The equivalent [read-only command](USAGE.md#lixity-analysis-review) returns
these sections in one response.

### Work from a selection

Select text within one paragraph. **Compare earlier text** looks for that
paragraph in up to 200 retained versions. Check a proposed match against the
surrounding text. A position alone cannot prove it is the same passage.
**Compare linked paragraphs** uses saved edition links. **Exclude match**
opens the configured term in context in an editable research project. Confirm
the individual occurrence with **Save exclusion**. If the draft has changed,
reload it and check the passage again before saving.

### Review literary evidence across revisions

Select text in one paragraph and choose **Author decision**. For example,
choose **Keep the repetition** and record why the second occurrence matters.
Confirm local storage of the quotation and reason before saving. Text remains
editable. The decision applies to this edition and the exact passage.
**Review passages → Saved reading decisions → Author decision** lists the
decisions and lets you update or withdraw them. A changed paragraph calls for
review even if only the surrounding sentence changed. A unique unchanged
paragraph can move. A change to its chapter heading also reopens a chronology
decision. A meaning decision records your interpretation. Lixity cannot tell
whether an edit preserves that meaning.

A word echo inside a verified **Keep the repetition** passage carries that
decision. **Set this recurrence aside** folds only the exact match in the
review. Its count and the original text remain available. Neither choice
automatically marks a separate review task as complete.

Open **Rhythm → Chapter ranges** in the comparison selector. Choose two
non-overlapping ranges, for example chapters 1–5 and 6–20. Compare the
average sentence length and percentage of short sentences. Start with
**All sentences**, then choose a group under **Recognized quotations**.
You can read sentences inside or outside quotations, sentences crossing
a boundary, and sentences with an unclear boundary. An unmarked thought
or a line of speech can also appear outside recognized quotations.

If you [declared viewpoints](USAGE.md#character-profiles) or
[assigned registers](USAGE.md#set-chapter-registers), narrow both ranges
to comparable chapters. For example, if Alex has chapters 1, 3, 7 and 9,
selecting Alex compares 1 and 3 with 7 and 9 in the ranges above.
If Alex shares some chapters, **Only Alex** excludes them and **Includes
Alex** includes them, as in the chapter matrix. **Multiple viewpoints**
groups all shared chapters. Check
the chapter numbers on both sides, especially after reordering the draft.
If a chapter assignment goes stale, Lixity identifies the unavailable
filter. Correct its chapter assignments and reopen the manuscript.
If a side has no matching sentences, widen the selection.

The totals and up to three examples per range follow your selection.
Changing a filter uses the loaded report and leaves project settings,
saved decisions and the whole-book style reference intact.
The examples illustrate the measure. They cannot establish a change of voice.

Try **Possible fragments**, **Self-correction cues** and **Explanation cues**
to compare passages that can be located in the manuscript. For German
and English, expand **Expressions checked** to see the forms behind each
contextual rule. “The last train.” can appear as a possible fragment.
“Wait.” is excluded along with other single words. Open a highlighted
passage on each side and decide whether the difference matters.
For German and English with default quotation settings, choose
**Possible unmarked speech** to find examples like “Stay, she said.”
The highlight identifies the possible speech tag. Check the surrounding
passage before deciding whether anyone speaks. The percentage counts
sentences with a clue, including possible false matches.
See [the sampling method](METHODS.md#comparing-two-chapter-ranges).

For a sequence like “I wanted to go. No, I had to go.” the example can
show the earlier sentence above the marked restart. Only the marked
sentence counts. Read both sentences before deciding who is speaking.

**Rhythm → Blind review** opens a local rating sheet. Use a short code
and your own blank JSON file. For each passage answer the question shown,
or choose **Ambiguous** when two readings are plausible and **Too little
context** when the passage cannot settle the question. You can mark the
relevant words and leave a note. **Export sheet** saves a copy that you
can reopen with your code. Check the saved file before closing.

Give each reader a separately shuffled sheet with the same passages.
Once everyone has finished, choose **Compare rating sheets** and select
two to six completed files. The comparison separates agreement, disagreement
and uncertain answers. An absent agreement coefficient means it could
not be calculated. Reader codes distinguish the files. They provide no
access control. Keep the files private, including notes and marked text.
The [review protocol](https://github.com/mfahsold/lixity/blob/main/tests/fixtures/voice_cues/README.md)
explains how to prepare a set and compare ratings with engine results.

The [development workspace](USAGE.md#literary-traces-in-the-local-workspace)
lets you compare sampled motifs and closing echoes, explore variable phrases,
and compare scene positions and possible alignments across saved versions.
In **Possible scene alignment**, use **Show in manuscript** beneath a
preserved paragraph to open the text behind the proposed correspondence.
Close the passage navigator to return to the same comparison selection.
Open a passage to save a reading or add it to a dossier. Use **Review passages
→ Saved reading decisions** to see your decisions for this edition after
the examples or manuscript have changed. If a passage needs another look,
read the current text and save a new decision when appropriate. A decision about
a language cue can need review when the surrounding quotation changes, even when
the words of the paragraph stay the same. Use **Remove
old decision** on the outdated entry to clear it from the review list. Any
new decision and existing dossier entries stay available. See the
[method](METHODS.md#literary-traces) and [interpretation limits](STABILITY.md#literary-traces)
for the sampling and scene correspondence rules.

When you edit only the review status, your saved reading stays current even if
you changed it in another view while the status was still a draft.

After editing the manuscript, reopen the dossier beside it. **Exact match in
current manuscript** opens the same passage if its complete paragraph still
occurs once in the same edition. The dossier keeps the reference to the version
in which you saved the observation. If the paragraph changed or occurs more
than once, review the reference in context.

## Dashboard workflow

Follow the arrow on a measurement to inspect its evidence. Counts open the
chapter matrix with paragraph and sentence totals. Rhythm opens pacing or
the sentence distribution. When available, speech opens dialogue, sentence
starts and function words open their style columns, and Guiraud R and HD-D
open their respective comparison bands. Formula links explain manuscript-wide
values without implying a chapter breakdown. Use the back arrow in the
overview toolbar to return to the same tile. Return to passage takes you
back to the manuscript.

Hover over or focus a measurement label for a reading suggestion. The
short-sentence and sentence-opening tiles show counts when the analysis
retains them. The short-sentence limit follows the analysis settings. Read
several consecutive sentences aloud to hear whether a repeated opening or
pause fits the voice. A manuscript-wide percentage cannot show clustering.

For a tense shift, compare the two paragraphs in the indicated direction.
Check for a memory, quotation or change of speaker before editing. A shift
can be intentional even when the paragraph also mixes tenses.

In the local app, read in **Manuscript** and use **Analysis overview** for
comparisons. The manuscript toolbar stays visible while analysis is active and
while you browse the overview. On a small phone, turn on analysis to choose a
measurement, then scroll within the toolbar for more controls. See [analysis navigation](#reading-settings-and-first-analysis-help)
for the overview tasks and [Style area](#style-area) for chapter comparisons.
For a separate offline analysis snapshot, see [`lixity dashboard`](USAGE.md#lixity-dashboard).

**How it’s measured** opens the measurement reference in the interface
language from the overview, evidence card, chapter inspector or version
comparison. The reference gives the counting scope, defaults and examples.
The local app serves it offline. Exported reports link to the public reference.
Read the [English measurement reference](guides/metrics/en.html) to browse all
sections.

In the manuscript, **Measure** offers within-chapter paragraph comparisons for
sentence length, function words, perception and thought cues, sensory cues,
passive patterns, modal forms and nominal-style patterns. Quoted text, the
function-word sentence filter, dialogue tags, indirect-speech cues and repeated
words show text evidence. The selected
metric's help links directly to its method. The reader separates a measured
zero, missing language rules and a measured count without exact text ranges.
Reports without paragraph evidence omit the evidence-only options.

For example, “The door was locked” might describe what Mara found when
she arrived. Try “Jonas locked the door.” Which version tells the reader
more than Mara knows? Open the marked words to see what Lixity counted
and a question to try while rereading. When you [set your own search
rules](USAGE.md#different-reading-rules-for-each-edition) for passive,
perception, sensory or nominal patterns, the explanation identifies the
custom rule. An empty pattern turns that rule off and explains the zero.

In the installed workspace, all matching passages count toward navigation
before their detailed highlights load. Opening a finding loads its exact
text ranges for the current analysis. If the view has been replaced, reopen
the manuscript to see evidence from the current view.

Lixity computes these choices and their text ranges from the current source and
project settings. The browser stores the selected metric as a display preference.
SQLite retains selected aggregate measurements for saved versions. The
chapter matrix uses the same chapter measurements as
the version comparison. Look for the baseline date and changes below the word,
sentence-length or quoted-speech value. Deltas require a matched chapter and the
source revision shown in the reader.
[Revision comparison](#compare-versions-and-resolve-a-conflict)

**Quotes and marked speech** underlines the words recognized in the manuscript.
Open a mark to see how many of the paragraph's words contributed. A standalone
four-word reply can contribute all four words. The chapter bars in **Analysis
overview** show the share of all analyzed words in each chapter, so you can
compare the balance of marked and unmarked prose across chapters. A quote can
continue across paragraphs in the same chapter and scene. The evidence card
identifies the recognized marks and reports uncertain boundaries. A project's
`dialogue_regex` can declare other quotation or reply markers. The editor
labels a version delta with the date of its actual baseline.

In the character overview, expand a review question to compare similar names,
see which names first appear together or revisit a character after a gap.
Open **What does the character want?** to read the first two distinct
paragraphs that mention a name or one of its aliases. Follow the first link,
choose **Back to characters**, then follow the second. Who makes the decision
in each passage? Someone else might be speaking about the character.

For a gap, compare the last paragraph that mentions the name before the gap
with the first one after it. If Lixity cannot match the chapter text to the
reader, the chapter link still works. A character can be present throughout
a gap when the text uses a pronoun instead.

In **Quotes and marked speech**, choose **Read the passage** to revisit the
longest stretch of consecutive paragraphs with a high share of quoted words
within a chapter. The link appears when at least two such paragraphs occur
together. The short count covers whole paragraphs, including narration.
Choose **Compare two openings** and read the first two or three paragraphs.
Select **Start one paragraph later**. Who sets the course of the conversation
now? Clear the box to read the original opening. **Read the passage** takes
you to the complete passage. **Back to dialogue** returns to the comparison
with your choice intact. A paragraph can include narration or several voices.

In the word pattern panel, follow either chapter link under sensory details.
When a counted example is available, the link opens its paragraph. Pin a
marked word and try reading without the sentence that contains it. What can
you still hear or see? The preview needs at least two sentences in the
paragraph. **Back to sensory details** returns to the chapter comparison.

Use Zotero to manage your source library and Lixity to retain selected evidence,
record claims and decisions, and link them to manuscript passages. The
[research guide](research/USAGE.md) explains those roles and the optional local-import workflow.

### A connected first session

Follow the [first-session checklist](ONBOARDING.md#session-checklist) to open a
project, explain one result in its paragraph and return to the text. The routes
below expand that workflow when you want to compare chapters, open a dossier
beside the manuscript, check spoken delivery or prepare a reading copy.

The [demo workspace](demo/report.html), [reader copy](demo/reader/index.html) and
[standalone companion](demo/companion/index.html) show different projections of one
fictional project. They are fixed exports; they cannot import, record or save to your project.

### Navigation model and happy path

The workspace groups controls by how they affect your reading context. In the
manuscript toolbar, actions follow one left-to-right flow:
**Reading & Presentation** (`Chapter…`, `Aa Appearance`, `Focus`, `Teleprompter`,
`Listen and direct`), **Review & Companion Dock** (`Analysis Off/On`, `? Guide`,
`Analysis overview`, `Dossiers`), and **Writing** (`Write` / `Close writing`).

Across the application, controls use six distinct interaction patterns:

- **View tabs** (`Manuscript` / `Research` / `Project` in the left sidebar):
  switch the whole workspace context. Scroll position and draft state are
  preserved; nothing is saved or discarded by switching views.
- **Context dock panels** (`Paragraph details`, `Research for this passage`, and
  `Dossiers` in the right-hand split dock): open beside the manuscript on
  desktop (or stacked with a passage-return action on mobile) so you can inspect
  values, claims and notes without losing your place in the prose.
- **In-place disclosures** (`details`/`summary`, e.g. `Aa Appearance`, `? Guide`,
  `Paragraph measurements`, `Read these marks`, `Project actions`, research composers):
  expand where they are and close with `Escape` without leaving the current view.
- **Jumps and drill-downs** (review routes, section nav, `data-jump` KPI tiles,
  heatmap cells, 3D style-space chapter links, search hits, command palette,
  research and publication links): route through one shared scroll-anchor owner
  that switches to the target view or `document`/`overview` surface, reveals
  collapsed disclosures, cancels stale reader-restore timers, applies dynamic
  sticky-header clearance, preserves focus without unintended viewport jumps,
  and highlights the arrival target (including the owning passage for search
  hits) in a reduced-motion-safe style.
- **Dialogs** (project create/open, project audio settings, `Teleprompter`,
  command palette `Ctrl+K` / `Ctrl+P`, version comparison,
  dossier image viewer): modal overlays. They require an explicit close (`Escape`
  or close button) and keep the underlying buffer, selection and undo history intact.
- **Surface switches** (`Analysis overview` and `Write` mode):
  replace continuous reading with the statistical overview panels or the
  manuscript editor. Leave the overview with `Back to passage` (restoring your
  exact paragraph and prior analysis layer) and leave writing with `Close writing`
  to save and return to the reader.

Happy path for an author or lector (no technical setup beyond the local app):

1. Read with **Analysis Off**. Use the chapter selector, text search (`Enter` /
   `Shift+Enter`) or **Back to passage** to stay oriented.
2. Turn **Analysis On** for exactly one question. Use **Underline counted passages** or
   **Mark differing paragraphs**, then return to the unmarked passage before deciding.
3. Open **Analysis overview** to see **Manuscript measurements** and the
   first suggested passage. Choose **Review passages**
   (**Textstellen prüfen**), **Compare chapters** (**Kapitel vergleichen**) or
   **Explore patterns** (**Muster erkunden**) for a report. Pick a secondary
   view within the task when needed.
4. Follow research beside the text via **Dossiers** or **Paragraph details →
   Research for this passage**. Distinguish the exact retained quotation from
   the current dossier record; a changed source never silently updates a saved link.
5. Leave a work marker (`+ Review`, `+ Fact check`, `+ To-do`, `+ Attention`) or
   a triage/dossier decision instead of editing prose to fit a number.
6. Share a bounded copy (PDF, review workspace, reader/companion) and test it
   without the local service.

Alternative and power-user paths that reach the same features (all legitimate, pick one per task):

| Goal | Happy path | Other ways that work |
| --- | --- | --- |
| Chapter comparison | `Analysis overview` → `Compare chapters` → `Chapter matrix` | Heatmap cell click, KPI tile click, command palette (`Ctrl+K` / `Ctrl+P`) |
| Sentence rhythm, dialogue & scenes | `Analysis overview` → `Explore patterns` → sentence lengths, quoted text or `Scenes & style registers`; `Analysis On` → `Measure`, or `D` (**Dialogue only**) | Story Arc quarters (`Q1–Q4`), `Story rehearsal` (`L3`), measure layers (`Sentence length`, `Sticky sentences`, `Dialogue-tag density`, `Word echoes`, `Indirect speech`), command palette, KPI tile drill-down, outlier stepper `◀` / `▶` |
| Metric & craft definitions | `How it’s measured` / `Messung erklärt` in any panel, or `Help` controls (`?`) | Command palette `Metric & craft guide`, desktop **Help → Metric & craft guide** |
| Tense review | `Analysis overview` → `Review passages`, or paragraph review badge with `Analysis On` | Command palette `Highlight Grammatical Tense`, `#flags` triage table `Show in manuscript`, `.chip` click in chapter strip |
| Feature-rank projection & scenes | `Compare chapters` → `Style` → projection, or `Explore patterns` → scenes | Command palette `Open Style Space Comparison` / `Open Scenes & Registers`, `Stil` tabs (`Heatmap` / `Bänder` / `Projektion der Merkmalsränge`), 3D canvas point click |
| Try leaving out a sentence | Open a sentence length finding and choose `How does the paragraph read without one sentence?` to start with that occurrence. Alternatively, use Paragraph `…` → `Paragraph details` → `How does the paragraph read without one sentence?` | Choose a sentence and toggle it in the preview. Requires at least two verified sentences. Closing the preview resets it. The manuscript and measurements stay unchanged. |
| Passage values & evidence | Paragraph `…` button → `Paragraph details` → `Explain this passage` | Click paragraph with `Analysis Off`, click paragraph comparison badge, keyboard `Shift+F10` / right-click context menu, `?` guide actions |
| Research & quotation linking | `Research for this passage` in inspector or `Dossiers` | Select prose text → floating selection toolbar (`Link quotation`), inspector backlink card `Historical Evidence / Dossier`, command palette `Open Research Search` / `Create New Research Dossier` / `Open Chronology & Timeline` |
| Spoken review | In `Manuscript`, open `Listen and direct` for a passage preview or switch to `Chapter audio` to render or keep the chapter. [Audio workflow](AUDIO.md#getting-started) | Open a paragraph menu and choose `Passage direction`. |
| Rehearse aloud | In `Manuscript`, open `Teleprompter` to read with cues and record your microphone. [Teleprompter](AUDIO.md#manuscript-teleprompter-direction-cues-phonetics-and-synchronized-dossier-images) | Press `P` in the reader. |
| Project settings & PDF export | `Project` tab → settings form; sidebar `Project actions` → `Manuscript PDF` | Command palette `Switch to Project Settings` / `Export Manuscript as PDF`, URL hash `#view-project` |
| Writing | `Write` in the manuscript toolbar, then `Close writing` in the editor toolbar | `Undo`, `Redo`, `Find / replace` (`Ctrl/Cmd+F`), `Versions` for comparison, download and recovery, and `Dossier alongside`. |

If a control opens a side panel, it stays beside your text. If it clicks a view tab,
the whole workspace switches. If it opens a dialog, close it explicitly with `Escape`.
Surface switches (`Analysis overview` and `Write`) always expose an explicit return
action in their toolbars (`Back to passage` / `Close writing`).

<a id="reading-paragraphs-since-v230"></a>

## Reading paragraphs

### Follow a measurement (unreleased)

In the interactive workspace, turn on **Analysis** and select **Quotes & speech**.
The number of matches counts passages. The percentage beside the prose counts
words. A chapter with 21 quoted words out of 42 shows 50% even if the longest
paragraph contains all the quotations. Titles and thoughts can count too.

Open **Trend** to see the manuscript total and choose a chapter. The outlined
chapter follows the reading position. Each column under a chapter heading
represents one paragraph in reading order. Select a column to jump, or use
Left and Right followed by Enter. Clear **Show paragraph values** to keep just
the chapter charts. Select **None** in Trend to clear the charts.

The trend follows the text measurement. You can also choose a separate series
such as paragraph word counts, sentence openings, short or longer sentences,
tense hits or words shared with the previous paragraph. For **Custom words**,
type individual words separated by commas. The list stays in the current
view. These extra series leave the selected text underlines in place.
The totals cover all profiled paragraphs even when a reading filter hides some.
Local comparison arrows can disappear when a chapter has too few distinct
values. Absolute measurements remain available.

Interactive workspaces start with continuous
manuscript text and **Analysis Off**. Toggle **Analysis** to reveal diagnostic
presentation in place. The switch, visible On/Off text and pressed state identify
the choice while its accessible name stays **Analysis**. Showing the layer alone
does not open a dock or collapse navigation. Its gutter marker sits outside text
flow, preserving the prose width and line wrapping. Opening or closing the
dossier is independent of that state. Use
**Analysis overview** for chapter matrices, sentence rhythm and other comparisons,
then **Back to passage** to restore the document context and prior analysis
display choice. Hiding analysis leaves the overview and restores the prior
passage tool. The inspector and dossier work with Analysis On or Off.

### Counted text and paragraph comparison

The first explicit **Analysis On** selects **Sentence length**
unless you have already saved a metric choice.
Use **Inspect passages** to choose what to inspect in the text. Use **Paragraph
details** to review the current passage and decide what to check next. Open **Analysis
overview** to compare chapters or find manuscript-wide patterns. **Back to passage**
restores your reading position and selected measurement. Changing the measurement in
the reader keeps your place in the text.

**Analysis help** highlights the next step for the current state. Turn on
analysis, choose a measurement or open a counted passage near your reading
position. **Paragraph details** remains available from the help and the
paragraph menu. Close the measurement card or paragraph details to return to
the visible help control when you started there.

In a registered edition, open **Compare linked paragraphs** from the passage
details or from a verified analysis or echo result. The preview shows the
complete associated text, paragraph boundaries in each edition and changes
since review. Measure sentence rhythm in each language's own analysis and
use the surrounding passage to interpret the difference.

In the overview, read the reason beside the first suggested passage. The
button identifies whether it opens a tense flag or the manuscript start.
Choose a question to reach its available reports and their measurement guides.

Open **Reading marks** to choose which marks appear in the text and which
chapters stay visible. Each option explains its purpose. **Underline counted
passages** shows which words or sentences were counted for the selected
measurement. Its initial state follows inline-evidence availability and your
choice is remembered per measure. **Mark differing paragraphs** highlights
paragraphs whose values differ markedly from the typical value in that chapter.
It starts on and is shared across measures. For measurements limited to
counted passages, the visible legend points to the **Analysis overview** for
chapter comparisons.
If a chapter has too few eligible paragraphs or too many tied values to
calculate a comparison, the chapter strip explains why once. Choose **Matches
in this chapter** to read any counted passages there. The strip keeps its
paragraph links, and **Paragraph details** and **Explain this passage** still
show available measurements. A measured zero remains a value.

Use **Text matches** to open the next counted passage for the selected
measurement. The count and result arrows follow the active search and filters.
Use this to work through rare wording patterns whose distances from the typical
paragraph cannot be calculated. The match's text card explains the counting
rule and offers a question to consider in context.
For sentence length, every recognized sentence with words is counted,
so enabling counted text can underline almost the whole manuscript; this does not
mean that those sentences are unusually long or require editing. With counted text enabled,
violet underlines identify counted words, patterns, quoted speech or sentences.
Hover a mark for its explanation; a short stationary tap opens it on touch
screens. Escape closes it. Analysis Off and **None** hide both kinds of indicator;
unchecking either switch hides its own marks and key. The selected measure and
switch preferences persist, including deliberate **None** and disabled switches.
The desktop app also keeps them when it starts on a different local port.

The deviation count and arrow buttons use the paragraphs reachable across the
manuscript under the active filters. Each deviation is measured within its
own chapter. When a search or filter has no matching passages, use the adjacent clear
action to keep the measurement and see more text. Text search covers the whole
manuscript. Clearing the search resumes the active tense filter. **Chapters with
tense findings** works independently of the selected measurement. It keeps the
rest of each matching chapter available for context. **Review tense
findings** opens the cues for a specific passage, subject to the configured severity
threshold.

### Explore a passage

**Paragraph details** opens chapter/source-line context and measurements in the
existing passage inspector without changing global Analysis. Its **Explain
measurement** action inspects counted text; **Research for this passage** reads
explicitly linked claims, sources and decisions. Switch between passage values,
linked research and the chosen dossier explicitly. On mobile, a paragraph-to-tool
action reveals the stacked tool heading; close or Escape returns to that passage
and its control. Desktop tools occupy adjacent space; the reader toolbar compacts
to the available width when the context panel is open.

The visible keys explain violet underlines and the marks for differing paragraphs.
Notable paragraphs have a raw-value marker with a
down/up arrow and a blue/orange edge for below/above the chapter median; the prose
background receives only a subtle edge wash. Click the marker to see the paragraph
value and the typical measured value in that chapter in the same units. The evidence
card shows what was marked, why, and what you can review in context. Move the
pointer from an underlined passage onto its card to keep reading. Focusing a
control on the card keeps it open when the pointer leaves. Press **Escape**
to close it. The chapter
matrix uses the manuscript as its reference. **Read these
marks** keeps the comparison method and counting guidance collapsed until opened.
A marked sentence's word count and its paragraph's average are different
quantities.
The **Emphasize deviations in chapter strips** control dims other paragraph chips
in those strips; it does not remove manuscript paragraphs.

Saved research has a separate visual identity:
neutral dotted marks and a book-icon **Research · … associations** control. They
identify explicitly saved quotation links to claims, dossiers and decisions;
they are not measurement deviations or automatic fact checks. The count is
associations, not distinct sources or evidence strength. The control opens
research context by keyboard or pointer; an exact inline mark also opens it on
click when no text selection is active. Closing the context returns to the
passage. Research references remain visible with Analysis Off and coexist with
solid counted-text underlines and search backgrounds. The companion's **Text
associations** control applies to the open dossier. The
[annotation design contract](ARCHITECTURE.md#annotation-semantics-and-visual-identity)
explains the ownership and color roles.

These routes share existing actions rather than creating separate records:

| Task | Passage route | Other access |
| --- | --- | --- |
| Explain counted text | **Paragraph details → Explain this passage** | Hover, click or tap a marked word or sentence |
| Read explicitly linked research | **Paragraph details → Research for this passage** | The paragraph's association count |
| Link a quotation to a claim | **Link selection to claim** in the paragraph menu | The selection toolbar or `Alt+L`, with a valid selection inside one paragraph |
| Add a work marker | The paragraph menu's marker actions | The compact selection toolbar offers **Check**; the overview lists saved work markers |
| Keep a chosen dossier beside the text | **Dossier alongside** in the paragraph menu | The reader toolbar and the dossier context control |

**Dossier alongside** displays the dossier you explicitly choose. **Research
for this passage** follows associations saved for the selected paragraph. Merely opening
a dossier beside the manuscript does not link it to that passage.

**Paragraph details → Explain this passage** also works by keyboard or right-click,
including with Analysis Off or Focus reading. That explicit action enables
Analysis and chooses Sentence length if no metric is selected, while preserving
both display-switch preferences. The paragraph's measurement picker lists layers
with mapped examples in that passage. Choose one and open **Explain this
passage** to review its examples independently of the selected manuscript
layer. **Current measurement** uses the manuscript layer, including when it
has no mapped example there.

[Save a decision for a repetition or passive-pattern match](#save-review-decisions).

The measurement card shows the selected quotation and count, the reason for
the mark and a reading question when a text example is visible. Paragraph
measurements and chapter comparison have their own section. In **High function-word share**, a filled highlight identifies each counted function word in the
selected sentence. In the repeated-word
view, dashed underlines connect additional occurrences of the selected word.
Mapping limits appear under **What is counted**. A word count is not an editorial fault; a
perception-word match does not establish narrative distance. When exact
counting/display mapping cannot be verified, the value remains but its evidence
is explicitly unavailable. Browsers without native text highlighting retain
explicit inspection. Text, selection, saved quotations and search marks keep
their identities.

### Reading settings and first-analysis help

Choose a chapter in the reader toolbar. **Reading settings** groups **A−**/**A+**
for text size (16–28 nominal pixels), narrow/standard/wide text and
compact/standard/relaxed line spacing. Appearance and the desktop split are local
browser preferences; display changes do not edit the source.

Open **Reading settings** or **Analysis help** from your current passage.
On small screens, scroll within the open controls to reach the rest of the
help. In a long companion dossier, **Sections** stays below the tool tabs.
Select it to return to the dossier outline.

The local overview starts on **Manuscript measurements**. The four choices
above it switch between the measurements and the three report tasks.
The suggested passage appears with the measurements. **How it’s measured**
expands a brief explanation in place and links to the full reference.
Readability formulas, vocabulary measures and style details each expand separately.
Selecting **Review passages**, **Compare chapters** or **Explore patterns**
opens one report. Secondary choices switch reports within that task and retain your inputs.
Use **Sections** in the overview toolbar to reach the choices again
from a long table or chart. Opening the overview again starts at manuscript
measurements, with your previous choices still available inside each task.
Selecting **Manuscript measurements** opens its overview. Deep links reveal
their owning section before navigating, including nested style views.
**Back to passage** restores the manuscript position and analysis choice.
The live workspace uses JavaScript to display manuscript paragraphs. For
reading with JavaScript disabled, [generate a standalone HTML report](USAGE.md#lixity-dashboard).
Standalone reports show the complete text and tables.

With **Analysis On**, open **Analysis help (?)** in the reader toolbar. It
explains the selected measure and the steps from counted text to comparison.
Return from Focus reading or the overview to find it in the regular toolbar.
The overview's opening-passage action explains whether it selected a tense
finding or the opening paragraph.
CLI `profile --help` gives the same source-lines → counted-text workflow;
default outputs and JSON contracts are unchanged.

### Compare scene evidence and rehearse an intent

Open **Analysis overview → Explore patterns → Scenes & style
registers**. Read down the four-quarter **Narrative arc** (`Q1–Q4`) cards, any
**Editorial review prompts** (low-hook runs, flat-ASL streaks or consecutive
additive openings), and then the scene table in manuscript order. The table shows
word shares inside quotations or marked speech, mean words per sentence, and an
**Opening transition · Closing impulse** column (`Causal / turn` vs. `Additive /
time` openers and `0–3` closing hook cues). Each track keeps its own unit and
scale; pacing plateaus (three or more steady low-hook scenes in a row) are noted
without prescribing rewrites. If there are no scene dividers, the rows use chapters as their units.

Open a scene's detail to see how many quotation blocks are short, medium or
long and how the two halves compare. Check the counted words, sentences and
any unresolved quotation ranges before interpreting a change. Two scenes can
have the same share with very different block lengths. **Who has the floor
here?** is a question to take back to the text. Any voice entered in a card is
the author's own reading. [How the measurements work](METHODS.md#scene-evidence-and-dramaturgical-rehearsal)

Open **Story rehearsal** in the scene panel to add a card. The header summarizes
open setups, turns, payoffs and stale cards that need re-anchoring, with filter
pills (**All cards**, **Open setups**, **Needs re-anchoring**). Choose a
scene and a beat such as **Question**, **Delayed answer** or **Revelation**.
Write what that beat should disclose and, optionally, which voice it belongs
to and what effect you want to investigate. Save to retain the card with the
project. Move cards up or down to try a different order, then either reset it
or explicitly save it. The measurement rows keep the manuscript's order.
Deleting a card or switching cards with an unsaved draft asks for confirmation.
Cancel to keep the draft and the saved cards.

After a change to the source or analysis, a saved card can show that it needs
review. Open the current scene, select it in the card and save again to confirm
the current anchor. If the scene is missing, its earlier label remains in the
card for orientation. Use **Review scene anchor** to inspect the chosen scene and
**Return to intent card** to keep editing the same draft. After a conflict,
reloading shows the current saved order. If the card you were editing changed or
was removed elsewhere, your draft stays in the form and can be saved as a new
card. You can still review the saved cards if the scene measurements
are temporarily unavailable. If the manuscript has no chapters, open **Story rehearsal**
from the reader. The saved state belongs to the project and stays local.
[Storage and update contract](AGENTS.md#author-intent-endpoints)

### Save review decisions

| Finding | Where to open its decision |
| --- | --- |
| Tense | **Analysis overview → Review passages → Tense findings**. Expand the explanation to see cue counts and the rule for a mix or switch. Filter the list or use **Next passage**. From a flagged paragraph, **Paragraph details → Open review decision** takes you to its entry. |
| Repetition or passive pattern | In **Paragraph details**, choose the measurement and select **Explain this passage**. Find the exact match, then select **Open review decision** on its evidence card. |

In **Tense findings**, use **Filters** on narrow screens. Choose **Reason or
context** to check one question at a time. Combine it with a chapter, level
or saved status. The chapter and level selectors appear when there is a
choice. **Reset filters** restores the whole list. The completion count
always refers to the manuscript.

| Question | What to choose | How to read the result |
| --- | --- | --- |
| Where do the tenses change? | **Mix in one paragraph**, **Shift from previous paragraph** or **Both mix and shift** | A paragraph with both signals appears under all three choices. |
| Does a single cue make a difference? | **Mix depends on one cue** | Removing one cue from the smaller count, or from either side of a tie, would undo a default mixture. The separate switch may still stand. |
| Does the mix survive outside quotations? | **Still mixed outside quotes** or **Mixed only with quotes** | These results hold for every assignment within the calculated bounds. Uncertain boundaries can leave the result open. A missing comparison has a separate option. |
| Is the previous paragraph in another passage? | **Shift across a break** | A scene break, block quote or other intervening block separates the paragraphs. A new chapter restarts the comparison. |
| What did I leave open? | **All pending reviews** | Unreviewed, deferred and stale decisions remain open. If the project cannot confirm the saved state, reload it before filtering by status. |

The list offers the reasons represented in this manuscript. Level 1, 2 or 3
indicates review priority. A quoted memory or change of voice may explain a
signal. In a read-only report you can inspect findings without saving decisions.

Choose **Deliberately kept**, **Changed by me** or **Review later**, then select
**Save decision**. Use **Write** to edit the manuscript itself. The saved
decision records your assessment for the exact finding and revision.
Saving one row keeps other unsubmitted choices on unchanged findings in
this view. Reloading discards choices you have not saved.

**Review later** keeps the finding open. Use the decision filter for tense
findings and **Deferred passage reviews** under **Tense findings** for
repetitions and passive patterns. **Show in manuscript** opens the current
passage when its anchor can be verified.

Source or analysis changes can make a decision stale or leave it unmatched.
In **Tense findings**, expand the unmatched count to inspect those decisions.
From an earlier decision, **Compare reviewed version** opens the verified
paragraph in the read-only version dialog when manuscript recovery still has
that revision. If its revision or anchor is unavailable, Lixity reports
the reason beside the decision. Refresh the analysis before saving a decision
for the current finding.

[CLI commands, local storage and backup scope](USAGE.md#lixity-analysis-review)

### Keyboard, touch and focus reading

**Reading settings → Keyboard shortcuts** lists the passage menu, search and
close keys and opens the command palette. In the manuscript reader, use these
keys from the corresponding view or control.

| Action | Key and scope |
| --- | --- |
| Open the passage menu | `Shift+F10` on a focused paragraph |
| Open editing actions | `Shift+F10` in the writing editor, or **Editing actions** in the toolbar |
| Save the current text | `Cmd/Ctrl+S` in **Write** |
| Enter or leave focus reading | `F` or `Cmd/Ctrl+Shift+F` in the manuscript reader. `Escape` also leaves active focus reading. |
| Focus manuscript search | `/` or `Cmd/Ctrl+F` in the manuscript reader |
| Navigate search results | `Enter`, `Shift+Enter` or `Escape` in the search field |
| Clear a research list filter | `Escape` in the source or dossier filter field |
| Open Teleprompter | `P` in the manuscript reader |
| Toggle marked speech highlighting | `D` when the **Dialogue only** control is visible in the reader |
| Open the command palette | `Cmd/Ctrl+K` or `Cmd/Ctrl+P` in the workspace (also opens **Metric & craft guide**). In Markdown text, `Cmd/Ctrl+K` inserts a link. |
| Open the offline metric reference (desktop) | **Help → Metric & craft guide** in the native desktop menu |
| Format in the writing editor | `Cmd/Ctrl+B` for bold or `Cmd/Ctrl+I` for italics |
| Import a manuscript in the desktop app | `Cmd/Ctrl+Shift+I` from the native File menu |

Where a control provides help, its tooltip gives a compact one-line summary and
points longer rules, thresholds and formulas to the offline **How it’s measured**
reference guide (localized across seven languages). Text already visible in a field's
help or button label can serve the same purpose on its own. Mouse hints wait
briefly for deliberate hovering and switch faster between neighboring controls.
Keyboard focus and explicit touch explanations show help immediately. An open
hint stays available while its trigger retains focus or the pointer stays over
the trigger or hint. Press `Escape` to dismiss it. Moving away or starting an
action cancels a pending hint. All essential actions have accessible names.
Passage jumps wait for their scrolling area to settle before a brief destination
cue; reduced-motion preferences keep navigation immediate.

Each analyzed paragraph has an **…** button. It opens the same contextual tools as a
right-click on the prose or `Shift+F10`/the context-menu key while the paragraph
or its button has focus. Arrow keys move through the menu; `Home`/`End` reach its
first/last action. Escape closes it and restores focus. Actions depend on the
available capabilities: **Paragraph details**, work markers, **Link selection to claim**
for a valid selection, and the companion dossier. A selection within one paragraph
also offers a compact toolbar. Marker notes and claim associations still require
their existing explicit save and retention steps.
Use Shift+right-click to open the browser's native context menu instead.

**Focus reading** temporarily hides surrounding navigation and
tools, counted-text underlines and paragraph comparison markers; its visible exit
or Escape restores the workspace and prior display choices. Opening a tool exits
focus coherently. The compact toolbar keeps chapter selection bounded; dark-mode
surroundings become quieter without lowering manuscript contrast. Subtle color
transitions respect reduced motion. Text-size, layout and companion changes retain the visible
source block's position where available. Menus close on scrolling or resizing;
switching workspace closes temporary menus and reading settings.
Open **Reading settings** to adjust the text size, text width and line
spacing. Each row highlights the current choice. The title and footnotes
scale with the text, and keyboard shortcuts remain available below the controls.

Optional brief feedback marks changed controls, newly visible content and passage
returns. Visibility, selection and focus changes take effect immediately. The
workspace respects reduced motion, including preference changes while it is open;
running feedback is cancelled and the return gutter remains useful without motion.

### Source structure and coverage

The source-backed reader retains supported headings, multi-paragraph quotations,
list content, literal code, scene/page dividers and note definitions in source
order. Preface, empty chapters and the configured analysis-excluded appendix
remain readable. The reader marks the front matter and appendix once each.
Consecutive footnotes in a chapter share one notice. Other excluded passages
have a shared notice at the start of each group. The notice describes which
text contributes to paragraph analysis. It has no effect on editing permissions.
You can still search these passages. They have no paragraph measurements or
claim-save actions. Documents without measurable prose can still be read.

Analyzed paragraph text, line spans, hashes and quotation offsets remain exact.
One analysis paragraph can own several presentation list items, so those items
remain one text owner rather than duplicated passages. Links, inline code and
footnote markers inside those paragraphs are not normalized into a new rich-text
quote contract. Pipe tables remain literal text; embedded HTML and unsupported
TeX stay inert, and manuscript image URLs are not fetched automatically. This
bounded reader is not a general Markdown editor or full CommonMark/GFM renderer.
The [book PDF](USAGE.md#lixity-pdf) keeps its established presentation and stricter TeX
rules. Profile-only embedding callers retain their analysis-projection fallback.
Plain reports retain their report presentation, and the no-JavaScript fallback
keeps source text readable. Complete paragraph data remains embedded; deferred
interaction does not make the self-contained file smaller.

The manuscript is a document reader: dragging selects text and resizing text
changes its layout. Images use the shared zoom viewer, maps use Leaflet pan/zoom,
and style-space retains its own rotation and zoom controls.

<a id="research-in-context-unreleased"></a>
<a id="research-in-context"></a>

## Research in context

In **Research for this passage**, expand **Source quotations** to read the
citations linked to the saved claim revision. The source version and the
stored evidence relation appear with each quotation. If the archive changes
while the passage is open, refresh the passage before reviewing its quotations.

The research workspace uses five content tabs: **Dossiers**, **Claims &
evidence**, **Timeline**, **Decisions** and **Sources**. **Search research** and
**Review links** open shared tools above the selected content. Closing a tool
returns to the originating control; switching tools does not save a record or
replace an unfinished evidence draft.

**Search research** searches retained source passages and current authored
records. Choose all records or a source/dossier/claim/decision scope. From a
claim, **Find evidence** uses the same search in the source scope and returns to
that claim's evidence draft. Search-result details expose technical relevance
information. An exact retained quotation and the latest full source are distinct
reading destinations; opening the latest source does not update an existing pin.

In **Sources**, select a retained text source and choose **Compare vocabulary
with manuscript**. The explicit comparison uses the current captured source and
the loaded manuscript; shared terms and chapter links precede optional numeric
details. Word occurrences do not establish factual agreement, influence or evidence
strength. Missing extracted text or manuscript makes comparison unavailable with
an explanation. This does not replace reading exact cited passages. The
[comparison reference](research/USAGE.md#cross-corpus-comparison-and-evidence-grounding)
describes language, counting and chapter-parsing limits.

**Review links** remains available for the whole project, including unassigned
decisions and unresolved manuscript associations. Contextual dossier/decision
entries open the same review component. Exact-version comparison, author
assessments, manuscript-link repair and configured term variants retain their
explicit review/save steps; they are not automatic corrections. **Terms &
variants** is also reachable from manuscript inspection.

Open **Research → Dossiers → From manuscript → Show suggestions** and select a
character, place or scene to inspect its basis, excerpt and proposed text.
**Create dossier** saves the reviewed preview. Reload if the manuscript or
settings change. **Open saved dossier** opens the result. **New dossier** opens
the inline form and focuses its title. Choose **Character** to start manually.

Place previews show chapters with matches and the first and last passages.
Inferred places show the qualifying directional cue. Use place settings to
enter names or turn off suggestions. Scene previews show the measured opening
and closing sentences. Invalid place or scene settings leave other proposals
available.

For **Preview manuscript analysis**, **Review character analysis** and saving
or editing the combined report, follow the [character dossier workflow](research/USAGE.md#manuscript-driven-dossier-drafts).
The preview opens **Project → Analysis → Dossier suggestions and character
reports**. **Apply** saves inference and report settings. Compact drafts keep the
first passage visible separately from the proposed saved text.

**Current passages in the manuscript** shows live counts and matching
paragraphs. Expand the chapter table for the full distribution, including
zeros, or select one chapter. Check highlighted names in context. Review and
save the analysis before including it in a [dossier PDF](#download-a-dossier-pdf).

For an object or recurring expression, start with the **Object or term**
template. After saving the dossier, choose it in **Linked dossier** in
**Manage terms & props** and save the term.
**Configured term occurrences** then opens exact matches and their passages
from the current manuscript. [Configure terms and variants](research/USAGE.md#configured-terms-and-boundary-policies)

## Editing research text

Research text fields share one Markdown editor with localized formatting controls
and word/character counts. The formatting actions preserve the text selection;
`Ctrl`/`Cmd` + `B`, `I`, `K` and `H` apply bold, italic, links and headings.
`Tab` and `Shift+Tab` move between controls without changing the text. Pressing
`Enter` continues a list, including task checkboxes; an empty item ends the list.

In the research revision dialog, the action row remains outside the scrolling
fields. Saving still requires an explicit change type and reason. Formatting or
switching tabs does not save a revision automatically.

**Discard draft** asks before clearing an unsaved dossier. **Withdraw dossier**
previews the change and asks before removing the dossier from the active list.
Saved revisions, citations and links remain in the archive. **Cancel** returns
to the draft or dossier without applying the change.

## Organizing dossier collections

In **Research → Dossiers**, open **Collections and reading order**. Give the
collection a name, choose dossiers by title, and use **Add dossier** to include
them. Move entries up or down to set the reading order; removing an entry only
removes its membership in this collection. Select an existing collection to edit
it, or choose **New collection** to start another one. Changes take effect only
after **Save collection**. Choosing another collection with unsaved edits asks
before replacing the draft. **Delete collection** asks before removing the
collection and its reading order. Its dossiers remain saved.

Technical references are read-only and collapsed by default. New collections get
an identifier when saved; existing identifiers remain unchanged. Missing or
withdrawn dossiers stay in the reading order with an unavailable notice until
explicitly removed. Saving a collection changes project configuration, without
creating dossier revisions or changing retained sources or evidence links.
Interface labels follow the selected language; authored dossier titles stay as
written.

## Searching the manuscript

In the analysis overview, choose **Back to passage** to return to the manuscript.
Type a phrase in the manuscript search field to show matches before jumping to
one. `Ctrl+F` (`Cmd+F` on macOS) focuses the field when it is visible. Use the
arrows or `Enter` and `Shift+Enter` to move between matches. `Escape` or **Clear
search** restores the manuscript and reapplies **Flagged only** if it was active.
The count shows matching blocks out of the blocks searched, including readable
structural blocks and analyzed paragraphs.

Matching is a case-insensitive substring test: it does not stem, ignore
diacritics or cross paragraph boundaries. Text resembling markup remains text.
Research list filters only match loaded record metadata; use
**Research → Search** for retained source text.

Since v0.7.3, empty source and dossier collections omit their unused filter.
A filter that finds no matches stays available so you can change or clear it.

<a id="start-a-review-since-v230"></a>

## Start a review

In the interactive workspace, the **Analysis** switch has a visible
On/Off state while the manuscript remains continuous. Showing diagnostics keeps
the prose width and navigation choice; it does not open a context tool. An
analyzed paragraph's **Values** opens the **Passage values** inspector independently
of the Analysis On/Off choice. **Analysis overview** opens chapter comparisons and other dense views;
**Back to passage** restores the earlier analysis choice and document context.

**Available in 0.8.0:** the reading controls group chapter, text settings and focus
together. The analysis measure explains what its marks and paragraph comparison
show; comparison arrows sit with that switch. **Analysis help → Inspect the
count** examines a visible manuscript passage. Overview navigation includes
quoted text, names, pacing and signal groups in document order.

A tense review card names the trigger and the priority. Open a counted form
to locate it in the manuscript. Repeated forms keep their original occurrence
numbers. When mapped cues have different positions relative to recognized
quotations, use **Show cues** to narrow the list to a position. **All positions**
restores it. **Counts and comparison** continues to cover the paragraph. On
a narrow screen, **Back to tense cues** returns from the text to the selected
cue. A missing or unverifiable mapping is identified explicitly.

**Analysis overview** starts with a shortcut to the first tense finding
in manuscript order. With confirmed project decisions, the shortcut skips
completed findings and returns to deferred ones after other open findings.
When all have been reviewed, the overview says so. If no paragraph reaches
the threshold, you can still open the start of the manuscript.

Three controls have different scopes.

- **Chapters with tense findings** in the reader keeps whole chapters visible.
- **Reason or context** in [Tense findings](#save-review-decisions) filters
  the list of paragraphs. **Next passage** follows that list in priority
  order, then line order. Opening a single finding preserves the chapter filter.
- **Show cues** in the paragraph details changes only the displayed evidence.
  It leaves the counts, priorities and saved decisions unchanged.

The native overview keeps only the selected analysis section visible.
**Review passages** exposes flagged passages and work markers. Use **Compare
chapters** to ask where the writing changes, for example where sentences get
longer or more words appear in quotations or marked speech. The chapter table
gives average words per sentence and the percentage of words in those passages.
Under **Explore patterns**, the rhythm view puts chapter averages and the
sentence-length distribution together. Open the examples for a selected chapter
or length group to read actual sentences. The chapter selector narrows example
jumps and leaves the measured distribution intact. A group with no example
in the selection keeps its value and has no jump. The word-pattern view opens examples
for the selected pattern and indicates whether the match falls inside a quotation
or marked speech, outside it or across a boundary. It reports unclear boundaries
separately. The examples come from verifiable manuscript paragraphs.

Under **Motifs and repetition**, open a match or highlight related occurrences
together. The reading toolbar keeps previous and next actions within reach.
After opening a group of matches by keyboard, press Tab to reach the next
match. Closing the toolbar returns to the control that opened it for matches
and sentence examples. The native app also finds literal expressions and optional
patterns in the selected manuscript. A coverage note identifies counted hits
that could not be located or were outside the displayed limit.

Choose **Manuscript
measurements** to see the grouped scope, rhythm and language values immediately.
Expand the vocabulary and style disclosures for the additional measures.
Standalone reports open the main measurements by default, including without
JavaScript.

The flagged-passages heading shows the list count. Use **Show in manuscript**
to inspect its context. Add work markers separately from the passage menu.
Long flag and scene lists use bounded
scrolling regions: focus the region and use arrow or page-scrolling keys, or use
wheel/touch. Wide chapter, character and scene comparisons retain the row identity
while scrolling sideways. Workflow choices wrap to remain reachable on narrow
screens; keyboard passage/chapter drills focus the revealed text. **Back to
passage** retains its earlier passage position, analysis choice and context tool.

<a id="style-area-since-v230"></a>

## Style area

Tabs group the heatmap, style reference, dimensions and structural diagnostics.
`ArrowLeft`/`ArrowRight` moves between tabs; `Home`/`End` selects the first/last.
Links to `#heatmap`, `#bands`, `#dimensions`, `#structural` and `#feat-<field>`
select the relevant tab. All available panels remain readable without JavaScript.
**Available in 0.8.0:** static reports keep native chapter links and the dimension-score
table; interactive filters and the 3D plot are unavailable without scripting.

Keep the three comparison scopes separate:

| View | Measurement / reference | What it does not establish |
| --- | --- | --- |
| Paragraph comparison | One paragraph's raw value against that chapter's median/MAD | A chapter-level z* or a writing fault |
| Chapter fingerprint | One chapter feature against the manuscript reference, with noise-adjusted z* | A cross-metric ranking or an external writing target |
| Style dimensions | Chapter coordinates and axis loadings in standardized midrank space | Paragraph evidence, chapter z*, causal contributions or quality |

The [methods](METHODS.md) define these quantities; the
[interpretation guide](guides/interpretation.html) explains their limits.

Select a heatmap cell or a style-reference
cutoff-hit count to see what the selected metric measures, its unit and sample,
the chapter value and the manuscript's typical value (the median in the style
reference).
For example, if a chapter averages 8 words per sentence and the typical value is
12, its sentences are shorter on average. Read the chapter to decide how that
rhythm fits the scene. Expand **All measurements and comparisons** for all 16
chapter values, manuscript medians, reference sample counts and z* values.
Switching metrics keeps the same chapter and the current manuscript marks.
A dash means the value is unavailable.
**Read chapter** opens the chapter and selects the matching paragraph layer if
one is available. Chapter-only metrics clear the prior layer. Closing or
pressing Escape returns focus to the trigger.

The chapter matrix shows `0` when a style
comparison is available and no feature crosses its cutoff; `–` means that the
comparison is unavailable. **What is counted** explains the existing coverage:
chapter values use profiled body paragraphs and lists, while corpus/style
comparisons also include blockquotes. Their values can therefore differ;
the underlying coverage and scores have not changed.

## Settings and interpretation

Select a word in the manuscript and choose **Add to word bank**. Check
the entry in **Project → Settings → Word bank** and choose **Apply**.
You can edit or remove forms there. Enter each spelling on a separate line
for the current language, including any plurals or other inflections.
For example, approving *Starfell* leaves *starfell* and *Starfell-West*
open for review. The word still counts in repetitions and frequency lists.

Use **Save word list (.txt)** for a copy or **Open LanguageTool report**
to review an existing JSON check file up to 4 MiB. Lixity groups exact
spelling matches under **Approved words** and keeps grammar alerts under
**Review**. The report shows its own passages, which may differ from
your latest draft. This action runs no external checker, sends no request
to LanguageTool and changes neither your manuscript nor system dictionaries.
See [Project word bank](USAGE.md#project-word-bank).

In **Project → Settings → Analysis**, expand **Adjust highlights** to inspect controls
and explanations. **Apply** submits changes; restoring defaults only changes
the form. Choose a review profile to fill in the thresholds, then adjust any
field. The result of applying settings appears beside the button. If the project
or its settings changed elsewhere, copy any edits you want to keep before
reloading. [Configuration](USAGE.md#configuration-corpusconfig) explains
persistent project metadata and session settings.

In a writable project, expand **Sentence rhythm, dialogue and word-pattern
thresholds** to see how Lixity groups sentences and speech or selects the
function-word cue. Each field describes what changes and shows its default.
**Apply** saves edited values for the current project. The separate option to
save analysis defaults applies to the language and highlight settings above.
The local **How it’s measured** links show the limits used by the current
analysis. The public reference explains the defaults in a fresh installation.

**Manuscript language (analysis)** selects the language profile for counting and
also sets the generated interface language. English is the default.
**Detect automatically** (`auto` in configuration and CLI) estimates the profile
using function words. Check the result for short or multilingual texts.

The matrix color scale stays fixed at z* = −2.5 to +2.5. A **●** marks an
FDR-selected cell; color alone is not a significance decision. Cell details
include raw values, z*, standardized effect and Cliff's δ. The style reference
shows the manuscript median ± 2 robust standard deviations, with sample counts.
The legend distinguishes the ±2σ band, SE-adjusted
chapter cutoff, nominal FDR selection and chapter-local paragraph cutoff.
`consistency` counts measurable cells below the chapter deviation cutoff, not
inside the ±2σ band. A per-feature notice explains when only two distinct
comparable chapters make the configured deviation cutoff unreachable. This
retains calculated z* cells; absence of marks does not establish uniformity.
Normal-model tails and nominal FDR have no established error-rate calibration.

Its cutoff-hit counts differ from FDR decisions; the bands are neither
confidence intervals nor external editorial targets. Paragraph style layers
show measured values and flag unusual values relative to the chapter.

With **Analysis On**, choose one metric
in the direct **Measure** selector. Blue/orange raw-value markers and down/up
arrows identify notable paragraph comparisons against that chapter's median/MAD;
the prose background stays clear. The marker opens the paragraph measurement
and its local comparison; **Values** retains the full paragraph measurements.
**Next deviation** opens the paragraph. **Clear metric** removes
the selected metric and its deviation filter, leaving the flagged-paragraph
filter unchanged. **Show all paragraphs** clears both paragraph filters and the
selected metric. These are different reset scopes, not separate analyses.
Analysis Off hides the marks and related keys while retaining your choices.
Native text selection, search and saved research marks remain separate.

The strip's colour and notable membership now use the same within-chapter
comparison. The scale is fixed at z = −2.5 … +2.5; paragraph notability uses
`abs(round(z, 2)) >= 1.5`. This is separate from chapter cutoffs and FDR.
The comparison needs at least three eligible paragraphs and a nonzero robust
spread. It tries MAD first, then Sn and Qn if MAD is zero and values differ. The legend
reports comparable coverage and distinguishes no comparison from zero notable
paragraphs; raw paragraph values remain available in both cases.

In the **Style fingerprint** table, declared chapter registers and declared POV
can filter the visible rows. The choices combine with FDR-only. The visible
status states that the reference remains the full manuscript: no baseline,
score, global count, register target or style dimension is recalculated. Only
this table is filtered. **About this comparison** explains scope and register
exemptions; **Clear chapter filters** restores all rows. Name mentions are not
POV declarations. Following an exact hidden row anchor clears the display filters
before the existing jump. A separate within-voice reference is not implemented.

## Style changes and coverage

Open **Compare chapters → Style → Style over time** to review candidate
chapter boundaries, trends, and the first and second manuscript halves.
The cards state how many features were tested and how many were shortlisted.
The boundary search requires a complete chapter series per feature. Use its
chapter links to see where measurements are missing, including chapters below
the shared word floor. Trends use available observations in order. The two
halves retain their original chapter boundaries. [Methods and coverage](METHODS.md#4c-structural-diagnostics-structural_diagnostics)
explain the selection rules.

## Style-space navigation

In **Style map**, select a chapter above the plot or choose its point.
**Read chapter** opens the selected text. Drag to rotate, or use the labeled
rotation and zoom buttons. Use Shift with the mouse wheel to zoom. On touch
screens a vertical swipe scrolls the page. Toggle the trajectory or cutoff box
and reset the camera as needed.
Rotation is opt-in and pauses in a hidden tab. Cards show positive/negative
loadings; the table gives the same measured chapter scores and flags.

Every loading, including chapter-only metrics,
opens the same **Chapter measurements** view for the selected chapter.
The originating axis and loading coefficient remain distinct from the chapter's
measurement and z*. Selecting another metric removes that axis-origin caption;
it does not recompute scores, infer chapter contributions or establish causality.

The chapter selector keeps the chosen chapter's scores with the plot. Choose a
flat axis pair in **View** when points overlap. A cutoff ring can reflect an axis
outside that pair. Return to 3D to rotate the same data. The line follows chapter order, including
gaps where a chapter has no measured position. **Reset** restores the view,
without changing chapter scores or analysis settings.

This view is labelled a feature-rank projection. The regularization
notice shows ridge lambda and the complete-chapter/feature counts. Reported
variance shares refer to the regularized matrix's eigenvalues, not necessarily
empirical score variance. They do not establish literary registers. Mahalanobis
distances use the same rank coordinates as the covariance; recompute distances
from earlier mixed-space builds before comparing them.

**Available in 0.8.0:** the count beside the plot shows how many measured chapters
reach an axis cutoff. **Next chapter at cutoff** cycles through those chapters
in manuscript order. The cutoff uses unrounded scores and is a prompt for
contextual review, not a quality ranking or an FDR selection.

In the signal-group comparison, the centered bars show the signed difference
between the standardized groups, scaled to the largest absolute chapter value.
The method disclosure explains the underlying signals and their limits.

The box represents independent axis cutoffs, not a confidence ellipsoid.
Canvas points are pointer-operated; native controls and chapter-score links
provide keyboard/touch navigation and remain usable without JavaScript.
These provisions do not establish complete accessibility conformance.


<a id="read-a-dossier-beside-the-manuscript-since-v240"></a>

## Read a dossier beside the manuscript

Choose **Dossier alongside** to read a saved dossier while retaining manuscript
search and the current reading presentation. Analysis visibility remains a
separate choice: opening a dossier does not turn it off. Use the context area's
**Passage values** and **Dossier alongside** controls to switch the active tool; only
one tool occupies that area at a time. Project navigation keeps its chosen width
when tools or views change. Only its toggle collapses it; toggling preserves the
current reading passage. Drag the divider to change the desktop widths, or focus
it and use
`Left`/`Right` in five-point steps; `Home` and `End` select the 35% and 75%
manuscript-width limits. The split is a local browser preference. Narrow screens
stack the readers and hide the divider. When opened from a paragraph's tools,
the dossier heading scrolls into view on mobile; its close button or Escape
returns to that paragraph and its control. On desktop, closing restores the
paragraph control while its passage is visible. If you have read farther on,
the current passage stays in view and focus returns to **Dossier alongside**.
Close with the same toggle or the dossier's close button and refresh
explicitly for the latest revision. The
[research workflow](research/USAGE.md#reading-and-cli-workflows) owns
selection, evidence and retention semantics.

For a style dossier, add [live manuscript metrics](research/USAGE.md#live-manuscript-metrics-in-a-dossier)
to the saved notes. Open the dossier again after an edit to see the current
word counts and chapter table for the selected manuscript.

For a saved generated character dossier, choose **Preview manuscript analysis**
in the companion panel. Review the proposed dossier text, then select
**Apply reviewed update** to publish an exact guarded archive revision. A
changed manuscript, settings or newer archive revision requires a fresh
preview. The manuscript stays open alongside the dossier.

The workspace switcher comes before project
details, so a long title does not push Manuscript, Research and Project out of
reach. **Project actions** keeps New, Open, guidance and available PDF exports
together; version and license information follow those controls.

In the **Research** workspace, dossier cards offer a structured, scannable overview
with clean metadata pills (evidence links, revision numbers), a two-line preview
clamp, and direct section links. When a dossier contains more than 4 sections, an
accessible disclosure (`+N more…`) displays the remaining section links in a
scrollable container, keeping extensive editorial reports compact and readable.

<a id="link-a-manuscript-quote-to-a-claim-v030"></a>

## Link a manuscript quote to a claim

Use **Link selection to claim** (`Alt+L`) on text in one analyzed paragraph.
The selection toolbar and paragraph context menu reach the same action. Review
the claim and quote, then permit retention before saving. Preview writes nothing;
saved links pin exact claim/paragraph versions and need review after changes.
See [retention, anchoring and compatibility](research/USAGE.md#associate-a-manuscript-quote-with-a-claim).

The full manuscript-association list lives in **Research → Review**, outside the
reading surface. Passage controls still open the related saved records and offer
a return to the manuscript; expanding review never inserts a list above the prose.

A recorded association retains the exact claim and dossier versions used for it.
Claim and dossier views can open their manuscript associations in Review.
An unchanged paragraph offers a direct jump to its current position after
edits elsewhere. Changed, ambiguous and unavailable anchors need review.

Choose **Paragraph details → Research for this
passage**, its association count or a marked quotation to read the linked
context beside the manuscript. The context shows up to five associations with
their total, grouping quotations of the same claim version. Titles open the
current entry; a separate **Linked version** button opens an earlier pinned
version. **Text associations** contains the exact quotations and assessment of
the linked claim version. **Decisions in current dossier** expands separately,
with further decisions available beyond the first five. These decisions do not
reconstruct the quotation's historical context. **Review** remains a separate
action for changed or unresolved anchors. An empty summary means no saved
associations for this passage, not that no relevant facts exist. Opening or
refreshing the summary reads existing records without saving or repinning them.

When following a connection from the manuscript, **Back to passage** returns to
the preserved origin while the project/source context still matches. The work
thread groups this action with the originating chapter and lines. On desktop,
the passage return is hidden while its origin is visible and reappears when you
leave it. The mobile return bar stays in place to avoid moving the prose.
**Viewed version:**
introduces the title and version of the claim or dossier you opened. Labels distinguish a pinned
version from a current or viewed version; browsing history does not repin a
record. Using the return action, or changing the project/source context,
clears the corresponding journey; simply viewing its origin does not discard it.
Cited source
quotations remain pinned retained passages; opening an ordinary source reader is
not a new historical-source navigation contract.

Leaving an open dossier for its saved
associations or a global research collection offers **Back to dossier**. It
restores that saved version, tab, scroll position and requesting control without
reloading the dossier or discarding drafts. An earlier manuscript return remains
available after returning to the dossier. On narrow screens the return stays
above the current content. Closing or replacing the originating dossier, or
changing project context, removes an invalid return rather than guessing.

## Work markers (editor-visible)

The dashboard (local control server) can set **work markers** directly into
the manuscript: invisible HTML comment lines with stable IDs
(`<!-- LIXITY-MARKER id="…" kind="…" note="…" -->`) placed above the target
paragraph. The comments stay out of manuscript prose and PDF text, but exported
HTML dashboards include the marker list and notes. Review those before sharing
a dashboard. Markers move with the paragraph when editing and are idempotent (deterministic
content-hash IDs). Kinds: `pruefen`, `sachcheck`, `todo`, `achtung`. In the
dashboard, clicking a kind opens an inline note field. Type the reason and
choose **Save marker** or press Enter to commit. The marker stores the note in
`note="…"`, with an explicit encoding attribute when quotes need escaping. Lixity reads
recoverable old quoted notes in place and keeps the original comment until an
explicit edit.
**Cancel** or Escape discards the note. Failed saves show an error and retain
your text; pending requests disable repeated submission.
Confirm **Remove** or **Remove all completed** before deleting markers. If the
manuscript changes before deletion, reload the view and review the current
markers before confirming again.
Open the paragraph's **…** menu and choose a marker kind; this targets the exact
source line. Programmatic access: `api.markers(text)`,
`api.add_marker(text, kind, note, line)`, `api.resolve_marker(text,
marker_id)`.

Failed marker saves report an error and preserve the manuscript bytes and
permissions. The interface retains the draft for correction; HTTP details are
in the [automation contract](AGENTS.md).

## Inspect project structure

Open **Project** to see the selected manuscript, matching research workspace and
existing outputs. **Outputs** groups eligible files directly under `exports/`.
**Check again** repeats the read-only metadata inspection without rebuilding
analysis.

**Available** means filesystem metadata is accessible, not that an output is
fresh or the archive is valid. Existing outputs state **Source and generation
history unknown**. Missing optional folders are normal; ambiguous sources,
unsafe links, invalid settings and incomplete scans have explicit findings.
Nothing in this view creates, moves, deletes or repairs files.

See [`lixity project`](USAGE.md#lixity-project) for the same inspection without
a running service, its bounded scanning limits and exit codes. Use
[`lixity build`](USAGE.md#lixity-build) to deliberately regenerate reports and
[research audit](research/USAGE.md#export-and-restoration) for retained archive integrity.

## Saved project settings

Open **Project → Settings** to edit project metadata and publication profiles.
**Apply** commits the form and rebuilds the dashboard, which can reload the
view. If you change another setting while the save is in progress, the form
stays open. Choose **Apply** again to save those later changes.
Restoring defaults changes the form until you apply it. Title, author,
publication and register settings persist in the selected root. Language and
thresholds are session-only unless you select **Save analysis defaults for
this project**. Export and research revision saves are separate actions.
**Genre profile** orients the pacing panel with descriptive ranges for one
fiction category. Its short-sentence reference always uses up to six
words. Your own short-sentence limit applies to the chapter and range
measurements. **Excerpts** sets the defaults for the excerpt dialog, the
CLI and the API. Both are written to the selected project root when you apply
them.

Font size, line spacing and reading width apply immediately. The browser
remembers them when local storage is available. They leave project files intact.

**Audio and services** contains author voice, profiles and microphone setup.
**Save profiles** applies voices and pronunciations. **Save passage direction**
applies passage delivery. **Preview paragraph** auditions the current draft.
Check saved directions before planning or rendering a chapter. See
[audio setup](AUDIO.md#getting-started).

Reload before applying after a project or configuration change. Invalid input
or a conflict keeps the draft and prior saved state. See [configuration](USAGE.md#configuration-corpusconfig)
for TOML, persistence and discovery and [architecture](ARCHITECTURE.md#configuration-and-multiple-projects)
for isolation.

<a id="download-a-manuscript-pdf-since-v240"></a>

## Download a manuscript PDF

Open **Project actions → PDF export**, choose a layout and select **Download
PDF**. The browser initially selects **A4 editorial copy** with line numbers
and room for comments. Choose **A5 reading copy** for continuous reading,
**A4 manuscript sheets** for a submission grid, **A4 analysis report** for
measurements, or **A4 document** for neutral text such as a synopsis.

**Opening sample (development build).** If an agency asks for the first ten
pages, choose **A4 manuscript sheets**, check **Export an opening sample only**
and enter **10**. Save your changes first. Lixity checks the saved file against
the version shown in the workspace. Reload after an external edit. A sample
must leave at least one page out. For a full submission, clear the checkbox.

Open the downloaded PDF before sharing it. Check the last line, which can
end mid-sentence. The title stays and may come from the filename. The
configured author and draft notice are omitted, but names in the title or
text remain. The download does not send anything to an agency.

The browser returns a download. Use [`lixity pdf`](USAGE.md#lixity-pdf) to write
a chosen file from the terminal. Both paths use the shared composer and
project metadata. If the browser reports a stale export context, reload the
project view and select the layout again.

## Back up the current manuscript (development build)

Open **Project → Back up project** after saving. Select any private material
to include, then choose **Create backup**. The [backup guide](PROJECT_BACKUP.md#back-up-from-the-project-view-development-build)
explains where the copy goes and what it contains. To recover a project,
choose **Open project → Restore a backup** on the welcome screen.

## Check self-publishing files (development build)

Open **Project → Self-publishing · Check editions** in an editable local
project. Compare the saved ISBN, if present, with the edition you are preparing.

- For print, choose separate PDFs for the interior and full cover. Lixity
  flags identical files. The A5 reading PDF still needs a printer’s review.
- For an e-book, choose the EPUB and a JPEG or PNG cover.

Lixity checks extensions and file headers locally. Inspect the printed proof
or the e-book preview yourself before ticking its box. Changing either file
clears that edition’s confirmation. Reloading or changing the saved publication
details, title, author or manuscript revision clears both selections.

Opening the panel shows how many distinct file pairs you reviewed for
the current manuscript and settings. Print and digital reviews are counted
separately. A notice identifies reviews from another revision or settings.
The count alone cannot identify the files you have ready to upload.
For new reviews, changing the frequent-word display list does not invalidate
a pair. Older reviews still require the configuration used to create them.

After checking the box, choose **Save review** to remember the exact pair.
Later, select both files again and choose **Find saved review** with the box
unchecked. A match reports your previous review. It never checks the box for
you. If the book or cover alone matches, Lixity identifies which file
differs. If both appeared in different pairs, check the combination together.
An exact match also shows the next listing details to compare.
Clearing the selection leaves the saved record intact. A different
project configuration, manuscript revision or file can prevent a match.

### Keep track of publication tasks

After saving a review, mark each step under **Prepare for publication** as
you complete it. Check the listing details, verify print availability or
the e-book sample, and prepare an announcement. Untick a step to reopen it.
Each change is saved locally. Lixity does not check shops or publish anything.

With one reviewed pair for the current edition and revision, the panel
shows its progress when reopened. With several pairs, select the two files
and use **Find saved review**. Changing files hides the previous checklist.
A different pair starts with its own progress after review.

The browser fingerprints each file locally (up to 64 MiB per file for this
step). The project stores the edition type, fingerprints and task status under
`.lixity/edition-proofs/`. No file names or book files are sent or copied.
Keep that directory private. To move saved reviews, [include edition proofs](PROJECT_BACKUP.md#move-saved-print-and-e-book-reviews-development-build)
and the active settings files in your project backup. A match cannot verify the book contents,
certify compliance with a distributor’s requirements or publish your book.

## Prepare a submission (development build)

One agency asks for ten opening pages and a synopsis. Another wants thirty
pages alone. Save the manuscript, then open **Project actions → Prepare a
submission** in an editable local project.

1. Enter a recipient and the requested number of A4 manuscript sheets. If
   you already entered a sample length in PDF export, Lixity can copy it.
   The sample must be shorter than the full manuscript. Under **Page
   guidelines**, enter the agency’s preferred length. If the sample length
   is empty, the requested count fills it in. You can still choose a different
   length. Select **This exact page count is required** only when the agency
   requires that precise number. Lixity then blocks a mismatch. A maximum
   such as “up to ten pages” is a different instruction. Check it yourself.
2. Keep the requirements or their link in the private notes field. Check
   the recipient’s current instructions yourself. Lixity does not open links
   or interpret free text. Mark **Synopsis required** to prevent saving
   without it. Paste the synopsis to include it as a separate A4 document.
   Leave the text empty to omit it. To add an **Author bio**, select
   **Include an author bio as a separate PDF** and enter up to 5,000
   characters. Check the bio in the preview before sharing.
3. Choose **Save a local copy**. Open the saved entry and select **Preview**.
   Check the names, title and last sentence of the sample. Switch to
   **Synopsis** if you included one. You see the saved PDFs even if you
   have since revised the manuscript. Close the preview to return to the
   entry. If your browser has no built-in PDF viewer, download each file
   and check it locally. Nothing is sent or marked as delivered.
4. For a second agency, change the recipient, count and requirements. Clear
   the synopsis if it should stay private. **Use these requirements** copies
   a previous recipient’s settings into the form. It leaves the synopsis
   editor alone. Changing recipients or reusing requirements clears the
   bio selection. The text stays in the form so you can review it and
   select it again. It is omitted until you do.

Under **Source and review date**, paste the agency’s guidelines link and
enter the day you checked it. Lixity keeps both when you reuse requirements.
It never opens the link or updates the date for you.

After sending the PDFs yourself, open the saved entry and choose **Submission
history**. Choose **Sent**, enter the actual date and select **Add to history**.
Use **Reply received** for an answer or **Follow up** for a future date.
These are private notes. Lixity sends no mail or reminders. To correct a
mistake, expand the dated entry and choose **Remove this entry**. Your saved
PDFs stay intact.

Each entry refers to the exact saved revision. A changed manuscript or
project context is flagged when you reopen the list. Saving the same inputs
and PDFs again reuses the entry. Editing a manuscript leaves earlier PDFs
intact. The list shows up to 50 entries for the current manuscript path.
Moving or renaming the source changes which list you see.

Keep `.lixity/submissions/` private. It contains the PDFs and receipts with
recipient names, notes, preparation times and fingerprints. The editable
synopsis and bio are not retained separately. Keep their originals elsewhere.
The standard [project backup](PROJECT_BACKUP.md) does not include this
directory automatically. Add `--include-submissions` to the backup command
to move the selected manuscript’s saved history to a new computer. The read-only demo cannot prepare or retrieve submissions.

## Download a dossier PDF

In **Research → Dossiers**, open a dossier and choose **Download PDF**. The
same action is available beside the manuscript and when viewing a saved
version. Check the version beside the button. The A4 document includes saved
notes and tables, place and route descriptions, and pinned source quotations.
Use your PDF reader's bookmarks to move between sections of a long dossier.

To include current manuscript passages, review and save the analysis, then
download the new version. Repeated copies of the same generated report appear
once in the PDF. Use the attachment controls to open original media. See the
[research manual](research/USAGE.md#download-a-dossier-as-pdf) for what each
copy contains.

## Export a reading website

Open **Project actions → Reading website** and choose the format that fits
your recipient.

| Format | Included content | Intended use |
| --- | --- | --- |
| Review copy | Manuscript and analysis, with optional internal research and history | Author/editor review |
| Manuscript + selected background | Reading text, optional curated notes, analysis and opted-in chapter audio | Read the story with selected context and listening material |
| Selected background only | Curated notes without the novel or analysis | Background for someone reading elsewhere |

On narrow screens the reading edition places the manuscript before the
background notes. **Reading context** jumps to the notes and the chapter
picker jumps directly to a chapter.

1. The dialog opens with **Selected chapters**. Tick the chapters to share.
   The ZIP contains their reading text in manuscript order, with the original
   chapter numbers. Choose **Review copy** for the full manuscript, work-marker notes and
   analysis. Enable research only when the recipient should see the included
   records, earlier versions and cited excerpts. In **Manuscript + selected
   background**, choose **Manuscript only** to export selected chapters directly
   without opening the research archive. Choose a [saved publication
   profile](#curate-a-reader-publication) to add background. **Selected
   background only** requires a profile.
2. Set the chapter cap and any optional analysis, recording or source-file
   choices that apply to the selected format. Review and companion formats
   have different scopes. The dialog clears source-file inclusion when you
   change the format or profile.
3. Select [**Check export**](#check-a-reading-website-before-exporting) to
   inspect the chosen scope. Select **Download ZIP**, unpack the copy and
   open `index.html` to review what the recipient will receive.

The website is a fixed copy. The recipient can open the unpacked copy locally
or from static hosting. Export a new copy after project changes. For terminal
commands and fresh output directories, see [`lixity export-site`](USAGE.md#lixity-export-site).

Since v0.7.7, reader copies can add chapter figures, language measurements,
both summaries or full analysis. The default is off. A separate linked
`analysis.html` contains figures and chapter titles for summaries, or capped
manuscript text and evidence for full analysis. All omit work-marker notes.
The export remeasures included chapters with language defaults, so findings can
differ from the project. Reading progress does not hide these figures or
evidence. Set a chapter cap to omit later content from delivered files. See the
[CLI flags and manifest contract](AGENTS.md#reading-website-export-contract).

`--include-research` adds dossiers, claims, decisions, accessible authored
history, cited excerpts, manuscript associations, timelines and map geometry.
Check for internal notes and superseded wording before sharing. Review copies
need both `--include-research` and `--include-source-files` for original files
and full extraction text. Local retention permission is separate from
redistribution permission.

### Write together in two Lixity apps

The author and editor each open a local project with a manuscript. For the
editor, a new project with one sample paragraph is enough. Its language and
settings determine the local measurements. The author chooses which reading
text goes to the [live service](https://github.com/mfahsold/lixity/tree/main/desktop/collaboration).

1. In each app, open **Project Settings → Collaborative review**, enable
   collaboration, enter the service address and apply the settings.
2. Choose **Live editing** beside **Write** or in those settings. Verify the
   address before entering your personal code. The author gets the first code
   when the operator creates the room.
3. The author selects chapters once and confirms **Share chapters**. Review the
   selection carefully. Everyone in the room can read all selected text,
   including any notes or links within that text.
4. Under **Invitations and permissions**, give each person a distinct name
   and choose **Can edit** or **Read only**. Copy the new code while it is
   visible and share it privately. Use **Revoke access** to withdraw a code.
   The editor connects from their own Lixity app using their own code.
5. Choose a chapter. Edits sync automatically after a short pause. **Analyze
   locally** measures the current draft with this device's project settings.
   **Synced** confirms the shared revision. To keep a separate copy, use
   **Download draft**.

If a connection drops, keep the window open. The draft stays in memory while
Lixity reconnects. If both people changed the same paragraph or the paragraph
count changed during competing edits, read the shared version under the
editor. Combine both texts in the editor and confirm **Send my draft**, or
choose **Use shared version**. Download your draft before discarding it.

The author uses **Compare with manuscript**, checks the proposed change,
selects **Use as draft** and saves the local manuscript separately. This
requires the original chapter body to match the local source verbatim,
including the title and chapter number. If you have already revised the local
chapter or the reading copy omitted source markup, download the shared
draft and reconcile it manually. Start a new room for a different selection
or a new baseline.

### Prepare selected chapters for collaborative review

In **Project Settings**, open **Collaborative review** and enable it for this
project. You can save the optional review portal address here as well. Use the
HTTPS origin of your review service, or use its loopback address for a local
pilot. On Desktop, copy a loopback address into your browser.

From the same reading-website dialog, choose **Selected chapters**, tick the
chapters, and choose **Chapter review file (JSON)** under **Save as**. **Check export**
prepares the file in memory and shows the scope and size. Save the JSON into a
private directory. The file contains the selected reading text and its share
metadata. The export does not contact the review service.

The service operator loads that file and sets up the participants. Open the
configured portal to review proposals, then make any accepted changes in your
local manuscript. See the [review pilot instructions](https://github.com/mfahsold/lixity/tree/main/desktop/collaboration)
for starting the service and managing access.


<a id="include-existing-chapter-recordings-unreleased"></a>
<a id="include-existing-chapter-recordings"></a>

### Include existing chapter recordings

For a **reader** copy, select **Include chapter audio** in the export dialog or add
`--include-audio` to the CLI command:

```bash
lixity export-site --project . -o listening-copy --mode reader \
  --publication-profile readers --include-audio
```

Exports copy retained chapter WAVs without synthesis. The files must match the
current manuscript exactly and fall within the chapter cap. Generate or
explicitly import them first. See [formats and steps](AUDIO.md#retain-or-import-chapter-audio).

Each included chapter offers the shared player and a WAV download. Partial
coverage is visible, with text-only chapters where no recording matches. A
request with no qualifying recording fails. You can still export without audio.
Review and companion formats reject `--include-audio`.

The delivered files contain chapter/title, WAV hash and size, duration and whether
the recording was generated or imported. They contain no voice-reference bytes,
reference transcripts, speech-profile IDs or service endpoints. An imported WAV's chapter
binding is not transcript verification or forced alignment. Audio does not start
automatically and the recipient needs no synthesis service.
When opened directly from local files, playback keeps the normal controls but
reports the frequency spectrum as unavailable because of browser origin limits.
Serving the folder over local HTTP enables spectrum display; no speech service is needed.

Audio-inclusive exports use `lixity-read-only-site/3` and
`lixity-reader-publication/2`; analysis-only and ordinary exports retain their
existing schema versions. **Check export** accounts for the chosen files before
writing or downloading the copy. Review recording rights and listen to the output
before redistribution.

### Curate a reader publication

In **Project → Settings → Reading website profiles**, create a named publication
profile. Choose
an existing dossier, either its full body or a unique section, and the chapter
after which it may appear. Chapter 0 means before the first chapter. A blank
revision uses the current dossier when exporting; an explicit revision keeps
that version. Each export records the actual resolved version.

Export choices use only profiles saved with
**Apply** in project settings. An empty selector explains that no saved profile
exists and links directly to profile creation. Unsaved edits and malformed
stored settings have distinct messages; they are not treated as selectable
profiles. A failed dossier catalogue can be retried without discarding the
profile draft. Select a saved profile before choosing its chapter cap or
downloading a publication.

The profile is a validated root-local `site_publications` project setting,
separate from PDF imprint settings and accepted Research records. Save this TOML
in the selected project's root `lixity.toml` (or prefix its tables with
`tool.lixity.` in that root's `pyproject.toml`). Profiles are not read from
`.lixity/config.json`.

```toml
[site_publications.readers]
title = "Notes beside the story"
introduction = "Choose the last chapter you have finished."

[[site_publications.readers.entries]]
dossier_id = "urn:uuid:11111111-1111-4111-8111-111111111111"
section = "Harbour"
title = "The harbour setting"
reveal_after_chapter = 2
include_citations = false
include_geography = false
```

Use a real dossier ID from your project. The entries form an explicit allowlist:
reader and companion exports include only selected dossier bodies or sections.
Leave internal dossiers out of that list. Citations and geography are off by
default. If selected, these are the **whole pinned dossier's** citations or map;
there is no inferred section-to-citation/map association. Review that content
before including it. Publication modes do not automatically include claims,
internal decisions, reverse links, revision history, source context notes or
complete extracted source text. `--include-research` is rejected for these
formats; choose the curated profile instead. Selected retained media needs the
separate source-file inclusion choice.

PDF/video attachments use the same source-file choice and
dossier/section scope as images. They remain unavailable placeholders when the
original files are omitted. See the [shared media workflow](research/USAGE.md#retain-a-pdf-or-video-in-a-dossier)
for file limits, version compatibility and public credit requirements.

Inspect the installed profile JSON Schema without opening a project:

```sh
lixity about --section configuration |
  python3 -c 'import json, sys; print(json.dumps(json.load(sys.stdin)["configuration"]["site_publications_schema"], indent=2))'
```

This JSON describes the TOML setting; it does not create a separate configuration
file. Profiles accept `title`, `introduction` and `entries`. Each entry accepts
`dossier_id`, `revision`, `section`, `reveal_after_chapter`, `title`,
`include_citations` and `include_geography`; unknown fields are rejected.
Theme settings, paths and exclusion lists are not profile fields. Choose the
destination with `-o`; `--mode`, `--max-chapter` and the research/source-file
inclusion flags belong to `export-site`. Profiles do not inherit from user or
ancestor settings.

Readers explicitly set the last chapter they have finished. Scrolling and
chapter navigation do not count as reading. Later notes have no visible titles
or preview snippets. Progress is browser-local; unavailable or invalid storage
starts at chapter 0. Previewing later notes is separate from saved progress.

Progressive reveal is **display guidance**, not encryption: a full reading
website contains its later notes in inspectable files. For a bounded edition,
`--max-chapter N` excludes later notes and their dependencies before the website
is serialized. In novel-and-companion mode it also removes later novel chapters.
A companion-only copy contains no novel prose, diagnostics or work-marker notes,
except quotations the author deliberately selected in the published dossier.
One-off research/source-file choices are not stored as future redistribution
permission or automatically saved export defaults.

### Sharing limits and automation

Editing, project switching, import, analysis recalculation and research writes
are unavailable in the copy. Ordinary exports make no automatic analytics,
external font or map-tile requests. Dossier map geometry works offline; external
reference links require deliberate activation. `manifest.json` inventories scope,
source identity and files; `--json` prints it for automation. Exporting changes
neither the manuscript nor the research archive. The public website may add its
separately disclosed analytics wrapper; that is not part of ordinary exports.

A reading website is **not access control, encryption or a backup**. Anyone
with its files can read or copy the included content. Confidential hosting needs
its own access controls. For saved manuscripts, selected settings and attachments
alongside retained research, use [project backup and restore](PROJECT_BACKUP.md)
in 0.8.1. [Research archive export and restoration](research/USAGE.md#export-and-restoration)
covers the research store, not the manuscript or editor drafts.
CLI destination parents are canonicalized, so system aliases such as macOS
`/tmp` work. A symlink at the final destination and paths inside protected project
data are rejected. Limits fail explicitly rather than silently dropping
material: 64 MiB each for manuscript input, archived record input and prepared
website data; 50,000 prepared research responses; and 200 MiB for the complete bundle.

Review exports with research limit
authored history to 10,000 revisions (dossiers, claims, decisions and their links).
Source and passage records do not consume that count; curated reader/companion exports do
not apply the history count. The manifest's `research.revision_count` still counts
all accepted record versions when research is included, so it may exceed 10,000.
The byte and response limits above still apply. For a history-limit error, export
without internal research or select a curated reader/companion profile.

### Check a reading website before exporting

**Check export** prepares the selected package and reports its sizes, entries
and packaged media. It can take comparable time and memory to a download.
Changing the selection clears the result. Check again after changing which
chapters, notes or files to include.

Use the result to confirm the chapter cap, included notes and source files.
Media without copied source files appears separately from unavailable media.
The check reports known attribution fields. Review the unpacked copy on the
target screen and verify permission to share its contents and files.

If the report identifies a data or history limit, narrow the publication
scope. A curated profile can omit internal review history. If the bundle is too
large, review the copied source files and recordings. These choices affect the
export. The original project remains available for another export.


For a companion with ordinary Markdown images, select the directory that the
image paths were written relative to. For example, if a reading copy references `images/map.png`
and the file lives at `notes/images/map.png`:

```sh
lixity export-site --project ./novel --mode companion --publication-profile readers --local-image-base notes --preflight --json
lixity export-site --project ./novel --mode companion --publication-profile readers --local-image-base notes --output ./reader-copy
```

Look for `packaged` and `unresolved` in the preflight's ordinary image locations.
The supported files are local PNG and JPEG images below the selected directory.
The exported folder contains its own copies. A reference with an unknown base
can be checked later without choosing an image location now.

[Terminal preflight and export](USAGE.md#lixity-export-site) ·
[Preflight response contract](AGENTS.md#website-export-preflight)

## Source availability and saved analysis

Reloading the local dashboard validates the selected
manuscript before serving cached measurements. Changed readable bytes trigger a
rebuild. If the file is missing, unreadable or a rebuild fails, a last successful
view remains usable with an **Analysis freshness** notice and **Retry refresh**.
That label identifies saved analysis; it does not claim the unavailable source
is current. Restore access or correct the source/settings, then retry. Recovery
clears the notice only after the required read or rebuild succeeds. An initial
missing source without a successful snapshot keeps the existing missing-file
presentation. This is request-time validation, not an automatic file/configuration
watcher; an unavailable source is not presented as a newly validated analysis.

## Troubleshooting

This section owns reading, review, project-control and sharing failures in the local app.
For install/service failures see [installation troubleshooting](INSTALLATION.md#troubleshooting);
for command/config failures see [CLI troubleshooting](USAGE.md#troubleshooting).

| What you see | Next action |
| --- | --- |
| A control for saving, importing or recording is missing | Confirm that this is the local app, not a static demo/report/website, and that the selected project supports the action. |
| An old project-view URL no longer opens | Reopen the project from the app home after a server restart. |
| Saved analysis with a freshness notice | Restore the manuscript or correct the source/settings, then use **Retry refresh**; see [source availability](#source-availability-and-saved-analysis). |
| Text or measurements disappear after filtering | Clear manuscript search and check paragraph, chapter and review filters. [Search](#searching-the-manuscript) and [analysis controls](#settings-and-interpretation) have different reset scopes. |
| An exact counted span is unavailable | Read the stated mapping limit. A numerical value can remain available without verified text evidence; it is not permission to guess the span. |
| A save is rejected after editing the source elsewhere | Reload current observations/context and review again before saving. The app does not silently move a saved quotation or decision to new prose. |
| A research record or source is missing | Use the [research manual](research/USAGE.md); opening a dossier does not itself create passage associations or retain source bytes. |
| Microphone, voice profile or synthesis problem | Follow [audio troubleshooting](AUDIO.md#troubleshooting-and-limits). Recording, retained references and generated speech have separate prerequisites. |
| A website check fails or the copy is too large | Read the [preflight diagnostic](#check-a-reading-website-before-exporting) and select a smaller explicit publication scope. |

For installation/version mismatches and debug logging, use
[CLI troubleshooting](USAGE.md#troubleshooting).

## Workspace motion

Workspace entrances use short, finite opacity animations through the shared
`LixityMotion` controller. They leave passage geometry unchanged, replace an
interrupted entrance instead of stacking effects, and cancel immediately when
reduced motion is requested. Hidden pages and reduced-motion view changes skip
viewport animation scans. No permanent `will-change` layers or per-frame
JavaScript layout loops are used. The document reserves scrollbar space to avoid
width changes between short and long views.

This follows the [browser animation performance guidance](https://web.dev/articles/animations-guide):
prefer compositable properties and avoid speculative layer promotion. Actual
GPU composition depends on the browser and hardware; this is not an FPS guarantee.

## Classify quotations

In a local project, right-click a marked passage in the manuscript and choose
**Classify quotations**. You can also start from the review section or the
reader trend menu. Select the quotation layer to see tentative labels such
as **Book title?**. Open a label to inspect the cue and surrounding text.
A suggestion is a starting point. Saving requires an explicit decision.

Check the highlighted occurrence, choose its role and save. For identical
wording elsewhere, expand the matching passages and select only the additional
contexts that mean the same thing. The save button shows the selection size.
Removing a classification returns the occurrence to the queue. Undo restores
one previous choice per selected occurrence, including a removed choice.

The trend menu offers separate chapter and paragraph shares for each role
and for unreviewed words. The inclusive overlay still marks all recognized
quotations. A changed passage can leave a previous choice unmatched. Review
the new context before assigning it again. Project backups include decision
files for the selected manuscripts.
