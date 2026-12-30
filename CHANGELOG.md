# Changelog

Changes in development and the current release. Earlier entries are in the
[changelog archive](CHANGELOG-ARCHIVE.md).

## [Unreleased]

- Follow the third use of a phrase in the English and German Lixity
  overviews. Try the shorter reply, inspect two chapter comparisons and
  follow a saved decision into a chapter overview. The captioned films
  end inside a reading copy of chapter three.

- Use smaller images for social link previews on the blog, guides and
  examples while preserving the original artwork on the pages.

- Highlight possible German and English speech tags outside quotations
  in chapter comparisons. Label heuristic percentages in all seven
  interfaces. Check for resumed predicates after embedded relative
  clauses and distinguish some temporal and demonstrative uses of
  ambiguous explanation markers. Recheck English tense priorities when
  a subordinate clause precedes the main verb. Preserve historical decisions.

- Keep an initial English elision from carrying a quotation into later
  turns. Recognize more purpose and reason markers and keep German dotted
  ranges such as “2. bis 4. Mai” together. Add offline comparisons against
  annotated editions, including a separate check for chapter boundaries.
- Save exact, language-specific spellings in the project's word bank
  from a manuscript selection or project settings. Export a text list
  and review local LanguageTool reports with approved spelling alerts
  grouped separately. Keep grammar alerts and manuscript counts intact.
- Show the preceding sentence for German and English self-correction
  cues when a short restart continues the same passage. Keep recognizable
  speaker changes, chapter boundaries and uncertain quotations separate.
- Rate single sentences and longer passages without seeing engine output.
  Compare two to six completed sheets locally, with separate counts for
  disagreements and uncertainty. Add 200 synthetic development examples
  and use the same agreement logic in the workspace and the evaluator.
- Attribute named dialogue only with supporting evidence. Resolve tags
  across paragraphs before highlighting them. Voice calibration now uses
  normalized prose and excludes link targets, images and inline code.
- Pool genre rhythm by sentence and keep its six-word reference independent
  of project limits. Ignore punctuation-only endings when scoring a chapter.
  Derive chapter vocabulary comparisons from compatible token counts and
  leave unsupported style and register measurements unavailable.
- Use counted chapter prose for motif expressions, word forms and reader
  context. Keep project term hits out of link targets, images and inline
  code. Identify matches without an exact reader passage. Verify scene
  links against the original paragraph even when text repeats. Compare
  chapters with a single viewpoint or include shared viewpoints.
- Preview how custom tense expressions change both counts with
  `profile --preview-past-regex` or `--preview-present-regex`. Show the
  remaining tense when one pattern is explicitly empty. Respect German
  paragraph breaks in perfect constructions and English verb components
  in narration-only review. Reuse local grammar results during
  analysis and detect short noun phrases in German and English.

- Open a saved chapter's author decisions, research links, story connections
  and translation reviews in the reader or with `analysis-review --chapter`.
- Compare earlier text, check linked translations and preview a single term
  exclusion from a selection. Show an author's choice beside a repeated word.
- Compare possible fragments, self-corrections and explanation cues in two
  chapter ranges. Filter counts and examples by recognized quotations,
  declared viewpoint and register. German and English fragment checks
  retain verb evidence when tense markers or tense scope change. With
  a local grammar model, distinguish relative clauses and groups without
  finite verbs from evidence of a complete sentence. Reuse
  chapter measurements for scenes that cover a whole chapter.
- Reuse English paragraph tense counts for matching chapter text when
  the paragraph boundaries preserve the analysis.
- Restore a cut sentence and discover the earlier note in the seven localized
  homepage exercises. Include the research summary in exported reading demos.

- Preserve ordered Word text and manual line breaks. Ask which revision to
  preview before importing tracked changes and stop on ambiguous content.
- Keep the working text visible during a save conflict. Open the text differences
  first, with measurements available separately, including for small changes in long drafts.
- Save an author decision and its reason on a selected passage. Review changed
  quotations, chronology and chapter associations in context.
- Page through all candidate dossier quotations. Follow term exclusions on
  unique, unchanged paragraphs and show the sentence around a match.
- Compare both sides of a translation against their previous texts. Record
  when a translation intentionally departs from the source.
- Compare sentence rhythm across two selected chapter ranges and open examples.
  Chapter results without a corresponding paragraph measure open in plain reading.

- Edit selected chapters together in two Lixity workspaces using the optional Rust
  service. Authors can invite editors and readers, revoke access and compare the
  shared chapter with the local manuscript before adopting a draft. Concurrent
  edits to the same paragraph pause for review.

- Keep an in-flight term preview when a delayed field event leaves the draft unchanged.

- Update the Desktop Linux dependency lock for the D-Bus fix and the supported field-offset release.

- Load research workspace counts without preparing full archive listings.
- Prepare manuscript link and term reviews without blocking unrelated workspace actions.
- Show when both editions changed since the last confirmed review.
  Read-only comparisons release the workspace while resolving saved passages.
- Preview how an edited term profile adds, removes or retains manuscript matches before saving. Exclude individual matches and restore them from the term manager.
- Find exact manuscript matches for existing dossier quotes and confirm a link to a claim.
- Show supporting source links alongside manuscript quotations in dossier claims.
- Flag an occupied port in `doctor` when no managed Lixity service could be verified.

- Enable the optional Rust review pilot in Project Settings. Prepare a share for
  the selected chapters in the existing export dialog and open the configured
  review portal. Reviewers can submit proposals tied to the shared revision.

- Select individual chapters in the reading-website dialog and export their
  reading text in manuscript order.
- Serialize concurrent Lixity writes to the same manuscript across processes.
  Keep the second editor's draft for recovery when its revision is stale.
- Wait for the browser matrix before attesting a release candidate.
- Start exported reading websites with the manuscript on narrow screens.
  Keep the reading context and chapter controls reachable without a nested
  scroll area. Bring the writing workshop's passage closer to its A/B controls
  and give the homepage walkthrough link a larger touch target.
- Let the analysis measure and trend controls share a row on narrow screens,
  with larger touch targets for moving between passages.
- Batch workshop analysis while typing and update the report before copying.
  Keep the current passage when a file is unreadable, oversized or superseded
  by a newer edit, and show localized import and clipboard errors.
- Keep scene cue headings in order in the workspace and published reports.

- Preserve screenshot aspect ratios and frame boundaries on article pages.
  Encode homepage screenshot sizes losslessly from the same raw capture, and
  verify delivered screenshots and English video streams before Pages deploys.

- Export a chapter-limited manuscript reading website without a publication
  profile or research archive read. The desktop save path now displays the
  same bounded website preparation failures as Check export.
- Keep walkthrough video frames after the final narration cue and duck the
  background beneath speech. Restore CLI guidance on voice presets and
  passage direction, and complete fixture requests before the native WebView
  smoke server closes its responses.

- Add opening discourse connector classification (`causal_adversative`,
  `additive_temporal`, `direct`, `unavailable` on `generic`), consecutive
  additive opening chain detection (`additive_runs`), word-balanced four-quarter
  narrative arc summaries (`arc_quarters`), and non-prescriptive editorial
  review prompts (`arc_questions`) in `scenes` and CLI/MCP payloads.
- Surface four-quarter narrative arc cards, editorial prompts, transition
  badges, open-thread / setup-to-payoff balance filtering in L3 Scene Rehearsal,
  an expanded seven-language metric & craft glossary (`scenes` entries plus
  metric/threshold review notes and draft-review hints), Command Palette / Desktop Help
  access to the offline reference modal, a Rich `lixity scenes --arc` view, and annotated
  dramaturgical metadata in `lixity canvas` exports.
- Tighten inline UI tooltips, panel guidance, and CLI `--help` text across all
  seven languages to concise one-sentence summaries linked to the offline
  metric reference guide (`metric_reference`) and user manuals.
- Harmonize **Scenes & style registers** and the **Narrative arc** view with
  shared `.kpi`, `.structural-list`, and `.metric-context-comparison` grammar:
  suppress zero-count clutter on quarter cards, group recurring review
  prompts into shared jump rows, separate transition cues from closing-impulse
  scores in the overview table, align per-scene L0–L3 evidence cards with
  single-instance method caveats, and lay out implicit scene-break chapters in
  an expandable multi-column grid.

## [0.9.8] - 2026-12-24

- Add optional local Pokka 1.0 narration on Apple Silicon. Preview passages
  and render chapters with the full Q8 model using a preset or one saved
  voice reference.
- Find project motifs and their dossiers by name or by an alternative assigned
  to one term. Choose the project result explicitly when terms share an
  alternative. Identify result types when the same name appears more than once.
- Show one project motif when a term and a motif expression share a name.
  Keep the term's dossier link and count identical text matches once.
- Open a unique, unchanged dossier passage in the current manuscript after
  other text has changed. Retain the original version reference.
- Remove an outdated reading from the review queue after an explicit
  confirmation in the browser or desktop app. Preserve other readings and
  dossier entries.
- Confirm dossier withdrawal, draft discard and collection changes before
  applying them in the desktop app and browser. Keep the saved revisions
  and evidence when a dossier is withdrawn.
- Confirm work-marker removal and rehearsal card deletion in the desktop app
  and browser. Keep an unsaved card when cancelling a switch, and reject
  marker removal against a changed manuscript.
- Ask for a fresh reading when a saved language cue's quotation
  context changes around an unchanged passage.
- Preserve a newer role when saving a draft change to the review status of
  the same reading from another view.
- Confirm removal of a recovery copy, closing an edited comparison and
  replacing unsaved editor text in the browser and desktop app. Protect a
  recovery copy that changes while its confirmation is open.
- Keep the selected passage visible when WebKit lays out skipped chapters
  during a jump from analysis to the manuscript.
- Keep the dossier transfer button clear of the focused selection's help and
  describe the retained dossier when retrying a stale preview.
- Change the status of an identifiable passage directly from saved reading
  decisions, including decisions outside the current sample.
- Open the preserved current passage that supports a possible scene alignment
  in the saved-version comparison.
- Offer the desktop installation guide after keeping a version in the public
  writing workshop. Link the first-look guides directly to manuscript import
  instructions and add desktop and browser demo links to package metadata.
- Stream decoded desktop blobs to the atomic export writer with bounded memory.
- Confirm the accepted archive snapshot before returning an unchanged source
  import or recording a completed checkpoint item.
- Require a JSON boolean for Word import overwrite approval and validate the
  destination before conversion starts.
- Return from a native microphone startup timeout without waiting on the
  driver. Release the recording slot when the cancelled worker exits.
- Resolve English auxiliary lookahead only for candidate words and aggregate
  repeated phrases once per chapter to reduce analysis work and memory.
- Resolve unchanged research anchors at their current lines after manuscript
  edits. Line or file digest changes alone do not add link revisions. Exact duplicate
  paragraphs still require a clear selection when the file changed.
- Display live manuscript summaries and chapter tables in current dossiers
  without rewriting authored Markdown or updating archive revisions.
- Reuse verified dossier evidence and recent manuscript measurements in
  Research. Project selection checks archive metadata before the command
  loads the records it needs.
- Prepare several dossier edit files against one snapshot and validate one
  atomic packet. Check explicitly assigned Markdown files without first
  creating a dossier collection.
- Accept positional research search and update commands. Default to readable
  dossier and manuscript review output in interactive terminals while
  retaining the JSON default for redirected output.
- Count opening the writing workshop separately from opening the second
  repetition draft and choosing a version in the public demo.
- Use one exercise picker in the writing workshop. Shorten the repetition
  exercise and keep the A/B controls close to the text on small screens.
- Use concrete action and result captions in the homepage films and portrait
  clips. Describe what each screenshot shows and use the app workspace in
  the installation guide preview.
- Rebuild the six localized portrait social clips as three distinct story
  beats with localized titles, per-language evidence crops, readable portrait
  layouts and a footer address. Keep their copy, crops, layout and tones in
  `docs/videos/localized-social-story.json`, and allow reviewed pre-encoded
  masters to use an explicit zoom cap.
- Filter research gaps by dossier and review source evidence, manuscript
  anchors and calendar placement together. Include pending decisions and their
  review reasons.
- Use explicit “happens before” links to read a story sequence, or follow
  verified manuscript links in the order they appear in the open edition.
- Page through research sources in JSON with a snapshot guard. Group ambiguous
  term hits by term and chapter, and explain when a character refresh needs a
  fresh preview.

- Place the writing Format menu clear of the visible text selection when
  there is room. Keep commands reachable in short and narrow windows.

- Show active manuscript formatting in the toolbar and the Format menu.
  Keep the selection visible while choosing a command and restrict inline
  emphasis to selections that can be formatted without disturbing existing
  Markdown. Remove an existing style from the caret without inserting
  placeholder text.

- Style Markdown headings, emphasis and scene breaks in Write. Adjust shared
  text size, line width and spacing directly from the writing toolbar.
- Keep selected prose when inserting a scene break. Toggle emphasis and
  change an existing chapter heading level with independent undo steps.

- Return to the verified passage after opening Write from the manuscript
  toolbar and saving changes that shift the passage.

- Stage a verified passage and its reading in a dossier directly from saved
  reading decisions. Reopen the picker if the dossier changes during selection.
  Use the same paragraph checks for literary jumps, saved choices and dossier
  drafts.

- Refresh product stills and walkthroughs. Show saved literary readings,
  linked dossier evidence, motif examples and scene comparison in the
  German and English manuscript revision guides.

- Find saved literary decisions after resampling. The review queue shows
  their earlier readings and opens only verified passages.
- Refresh a conflicting literary review without discarding in-progress
  choices. Keep analysis readable when the review file is unavailable.

- Verify the selected analysis and exact passage before saving a literary
  decision. Bind new dossier references to their archive and edition.
- Distinguish changed scene positions from possible scene alignments.
  Ignore spacing and case differences in variable phrase fills.
- Check every desktop log slot before rotation so an unexpected file type
  leaves the existing logs intact across platforms.

- Save literary readings and review status per manuscript. Stage a passage
  in a dossier and follow its version-bound link from the workspace reader.
- Compare variable phrase frames, nearby motif words and selectable earlier
  and closing examples. Inspect possible scene moves, splits and merges.

- Step through filtered literary results and compare the earliest and latest
  examples. Chapter buttons reveal intermediate examples on demand.

- Group unassigned translation passages by chapter and edition direction in the reader.

- Inspect changes in matched chapters and explicit scene positions in the
  revision comparison. Locate contiguous paragraph edits in the current text.

- Open literary analyses directly in the matrix, rhythm, scenes, surface
  signals and motifs reports. Follow a quotation or example to its exact
  highlighted range and return to the originating control.

- Explore literary traces in the local analysis reader. Compare saved
  revisions, inspect chapter and scene rhythms, review recurring phrases
  and language cues, and follow motifs and ending echoes to passages
  and linked term dossiers.

- Locate quotations on their physical lines and recognize German elisions.
  Show full-text and chapter denominators, review song lyrics and italic
  titles, and suggest works from references and earlier author choices.

- Classify marked quotations per occurrence in the workspace, CLI and
  project-bound MCP tools. Review contextual suggestions, compare confirmed
  shares by chapter and preserve decisions in project backups.

- Follow quoted words and other measurements from a manuscript total through
  chapters to individual paragraphs. Compare absolute values alongside local
  outliers, explore sentence openings and lengths, or check a temporary word
  list without changing the manuscript.

- Link overview measurements to the relevant report, column or style band.
  Return to the original tile and consult individual formula guides when
  a chapter breakdown is unavailable.

- Show measured sentence counts and the active short-sentence limit in
  overview tooltips. Explain the direction of tense shifts and give authors
  practical reading prompts for rhythm, vocabulary and chapter comparisons.

## [0.9.6] - 2026-12-18

- Keep the German reader toolbar on two rows at 320 pixels with wider system fonts.
- Reserve the correct space for WebP screenshots before they load in
  guides and articles. The screenshot generator now reads the encoded
  image dimensions for both PNG and WebP files.
- Test default microphone cancellation and restart with an explicit
  local opt-in. The hardware probe checks the WAV in memory.
- The macOS WebView smoke test reports an invalid Mach bootstrap port
  before starting AppKit and directs the tester to a logged-in session.

- German passive highlights now include more constructions with *worden*
  and past forms such as *wurde empfangen*. Selected modal verbs and
  declined adjectives are less likely to produce misleading highlights.

- Metric help follows custom and disabled rules in the dashboard and local
  guide. Returning to a rewritten passage explains why its highlight is gone
  and restores keyboard focus without opening a tooltip.

- A full recovery store opens Versions and explains how to free a draft slot.
  The next save includes edits made after the rejected request.

- New print and digital review receipts ignore frequent-word display filters.
  Configuration changes still invalidate stale writes and download requests.

- German passive cues avoid selected active future and perfect constructions
  and recognize additional participles when followed by *worden*.

- Backup and restore receipts show review and task counts separately and
  indicate when private submissions were excluded. An empty revision history
  no longer reports a recorded baseline.

- Switching back to a manuscript edition in the same tab reuses its open
  workspace after checking the project and source. Separate windows still
  get their own workspace.

- Named translations use their own cue rules. Revision comparisons account
  for the selected language's rules and ignore frequent-word display filters.

- Desktop quit requests now check for unsaved editor and research changes,
  recordings, retained takes and active audio jobs.
- Writing from a visible motif opens its paragraph. Project word lists accept
  commas and show their language. Save changes to another explicit language
  separately from list edits. Custom sentence openings match NFC equivalents.

- Saving again after a manuscript conflict opens a comparison with the latest
  edits. Recovery entries show seconds and a short identifier.

- Frequent words that match names or aliases in character profiles can be
  added to the exclusion list for review before saving.

- Hide or restore multiple words in the frequent word list in one step
  from project settings. Other languages and manuscript text stay intact.

- Edit first-person opening words directly in the project settings for each
  analysis language. Apply an empty list to stop counting or choose a preset
  to restore its words.

- Project settings show custom first-person sentence openings and the number
  of matching sentences. An empty list explains why the count stays at zero.

- Passage explanations distinguish custom and disabled rules for passive,
  perception, sensory and nominal patterns. Keyboard users can read the
  opening line of a dialog without a shortcut hint covering it.

- German passive cues include *verschlossen war* in subordinate clauses
  and additional participles such as *behoben*. Selected active perfects
  such as *ist zurückgekommen* no longer count. Reanalyse both drafts
  before comparing passive densities across versions.

- English passive cues now highlight the auxiliary and candidate participle
  together. Standalone *been* and *being* no longer count. Use `--passive`
  in the offline lexical audit to check annotated auxiliary links.

- Default filter counts skip selected German, French and Portuguese noun
  uses such as *der Hörtest*, *du sens* and *por via postal*. The offline
  lexical audit can now compare retained and removed filter matches with
  annotated word classes using `--filter-verbs`.
- English sensory counts no longer treat *humour* as humming or *source* as
  a sour taste. Dutch *natuur* no longer counts as wetness.
- German analysis now skips noun uses such as *sein Glaube* and *beim Hören*
  in default filter counts. Writing and striding words such as *Schreibtisch*
  and *schreiten* no longer trigger the sound cue for *Schrei*.

- Preview first-person sentence counts with and without plural forms in
  project settings before choosing which openings to count.
- Set sentence starters and word patterns once per analysis language in
  `[cue_patterns_by_language.en]` and related project tables. Switching
  editions selects the applicable rules.

- Keep passage explanations open when you move quickly onto the card or
  focus one of its controls with the keyboard.

- Dutch passive hints now show the auxiliary and participle together. A change
  of state such as *Het wordt koud* no longer triggers a hint on *wordt* alone.

- Continue writing at the reviewed change after adopting a draft. If you edit
  the draft in the preview, the editor follows your cursor.

- Show the changes in a verified paragraph when previewing a workshop edit
  or a sentence cut, even in a long novel. Jump to the wording in the full draft.

- Resume the last active draft and its selection when returning to a workshop exercise or reader paragraph.

- Keep the active workshop draft and text selection in view when the window narrows.

- Link directly to the software license in exported readers and companions.

- Open the exact explanation from the style projection and chapter comparison
  panels in all seven languages, including links in existing reports.

- Preview a sentence omission in the local manuscript editor. Review
  the cut in context and save it explicitly, even when the same sentence
  appears elsewhere. The public trial remains read-only.

- Compare pattern counts and open newly matched wording after editing
  a single paragraph directly from a marked example. Keep the comparison
  visible on narrow screens when a distant chapter finishes loading.

- Keep the newly matched wording selected when a revision count is
  opened before its evidence finishes loading.

- Show additions and removals together when a revised paragraph swaps
  matched wording. Open a newly matched phrase first when identifiable.

- Open current examples directly from a saved paragraph’s pattern counts.
  Press Escape to return to the count you selected.

- Preview a chosen workshop paragraph in the local manuscript editor.
  Verify the source revision and exact lines before offering the draft,
  even when the same paragraph occurs twice. Saving requires confirmation.
  Return to the updated paragraph details when closing the editor after
  saving the exact single-paragraph preview. Compare pattern match counts
  in that paragraph when the project settings still match.

- Start a comparison from the reader’s paragraph actions. Each paragraph
  keeps its own temporary drafts without changing the manuscript.

- Compare your own paragraph in the writing workshop. B follows A until
  you edit B, leaving practice drafts and the manuscript untouched.

- Open the exact passage from each revision guide in the writing workshop.
  The demo and local app share four more exercises in all seven languages.

- Start either sentence rhythm draft directly in the workshop from the English
  and German articles. Return to the same exercise from the editor.

- Reduce offline website size by sharing identical research responses across
  prepared queries while preserving each approved lookup.

- Link English demo visitors directly to the canonical homepage and build
  workspace requests and offline resource keys from relative route names.

- Clear outdated excerpt previews as soon as the options change. Copy and
  download require a successful preview for the current selection.

- Keep pending excerpt checkbox changes visible during a settings save.
  Applying again can restore the previous excerpt defaults and genre profile.

- Show the metric picker when analysis opens on small phone screens.

- Keep local publication checklists for reviewed print and e-book file
  pairs. Include saved task status in opt-in edition review backups.

- Show saved review counts by edition. Identify a changed book file, changed
  cover or unreviewed combination and distinguish earlier revisions.

- Restore a verified backup from Open Project, even on the welcome screen.
  Choose an existing destination folder for backup or restoration.

- Create a local backup from Project with separate choices for settings,
  print and digital reviews, private submissions and earlier drafts.

- Move saved print and digital review fingerprints with
  `project-backup --include-edition-proofs`. Schema 5 keeps this choice
  independent of private submission history.

- Save a local review for a specific print or digital file pair and find it
  again after reopening the same project and manuscript revision.

- Use the shared inset dropdown arrow for teleprompter chapters, dossier
  file assignments and version filters.
- Check print and digital file pairs separately in the local Project view.
  Clear both proofs when the saved title or author changes.
- Keep the next keyboard action focused after the writing workshop closes.
  Explain that moving a project can change the context of a saved submission.
- Back up and restore private submission history for the selected manuscript
  with `project-backup --include-submissions` (bundle schema 4).
- Distinguish preferred and mandatory sample lengths. Attach an optional
  author bio as a separate PDF and reselect it for each new recipient.
- Preview the exact saved sample and synopsis before sharing them in a
  workspace with a built-in PDF viewer.
- Keep keyboard focus in submission history after recording or removing a note.
- Stack submission fields and wrap long recipient notes on narrow screens.
- Keep the source and review date of submission requirements. Record sent
  dates, replies and follow-ups privately alongside each saved submission.
- Prepare a recipient-specific opening sample and optional synopsis under
  Project actions. Keep the original PDFs in a private local history and
  reuse requirements after a revision. Preparation never sends a submission.
- Show one save confirmation for manuscript and dossier PDFs on desktop.
  The download-started message is reserved for browser downloads.

- Export the opening pages of an A4 manuscript as a separate sample in
  the PDF dialog or with `lixity pdf --layout sheet --sample-pages N`.
  Samples omit the configured author and draft notice. The dialog checks
  the saved revision and rejects requests for the entire manuscript.
- Inset the dropdown arrow in the writing workshop language picker and
  standalone app controls. Keep the system arrow in forced colors.

- Explain how Lixity finds repeated wording and compares drafts across
  the seven homepages, documentation and package descriptions. Distinguish
  the scope of Lean proofs from linguistic and editorial judgment.

- Hide and restore individual frequent words per project and analysis
  language. Phrases, tracked motifs and prior review decisions stay intact.
  Saved language-specific motif rules also take effect on the first refresh.

- Open **Frequent words** in the motifs panel to read repeated words in
  context and return to the same entry in the list.

- Report invalid language keys and motif expressions consistently when
  saving or using multilingual project settings, including other editions.

- Keep Overview and the dossier within reach on narrow phones. The demo
  also gives the chapter picker more room beside the home link.

- Compare a dialogue opening with a later start. Follow sensory details to
  the first measured paragraph, try hiding the sentence around a marked
  word and return to the same overview link.

- Follow character mentions to specific paragraphs, compare mentions on
  either side of a gap and return to the same link in the character overview.

- Keep the following paragraph in view while hiding and restoring a sentence.
  A reading question helps check what readers can infer across the two paragraphs.

- Try reading a paragraph without its opening, middle or closing sentence.
  A question about the remaining text follows each choice in the preview.

- Start with recent projects and writing actions on the welcome screen.
  Practice stays separate from editable example copies. The German sample
  opens its own comparison and source passages. Online examples follow
  the welcome screen language.

- Keep hover explanations clear of the paragraph menu. The German welcome
  screen explains that the example creates an editable local copy.

- Open the sentence preview directly from a pinned sentence length finding.
  The preview selects the exact occurrence and leaves the manuscript intact.

- Show more manuscript text on small screens and place Write next to Focus
  before the teleprompter in editable projects. Keep the visible paragraph
  in place when chapter measurements appear above it.

- Return to the localized home page from the public demo via the Lixity link.
  Closing the workshop restores keyboard focus. The installation guides flag
  workshop and sentence preview availability for the reviewed desktop preview.

- Try hiding and restoring a sentence in Paragraph details. Compare the
  passage without editing the manuscript or changing its measurements.

- Require a participle candidate for German passive cues. Link the auxiliary
  and participle in the reader and exclude common active perfect forms.
  Project-specific patterns remain authoritative.

- Keep repeated phrases visible without a jump link when chapter locations are empty.

- Link adjacent chapters with the largest change in sensory word density
  from the word pattern panel. Open each chapter with sensory words highlighted.

- Check retained manuscript versions against their revision checksum before
  loading them as drafts. Keep older recovery entries with opaque IDs readable.
- Link the character overview to similar names, groups of first mentions and
  returns after chapter gaps. Open the longest run of dialogue-heavy paragraphs
  from the dialogue panel and review how many of those paragraphs are short.

- Reject research backups missing retained source or extraction bytes even if
  the archive inventory omits them. Report when the store is already restored
  but installing project settings or synchronizing the directory failed.

- Reject non-boolean preview flags before research ingestion or purge. Check
  distinct length and media declarations even when records share retained bytes.

- Speed up dialogue tag lookup in chapters with many quotations by indexing
  quote boundaries. Use the same turn calculations for chapters and whole manuscripts.

- Keep audio controls usable after a failed audio context close. Record failed
  audio diagnostic delivery locally without the underlying error text.
- Keep review selections available on the current page when browser storage
  fails. Ignore unrelated pointer releases while rotating the style plot.

- Preserve recent projects when browser storage fails. Keep a rejected manuscript
  edition out of subsequent opens on the same page even if removal fails.

- Return a failed exit status when a listening plan or converted transcript
  cannot be written. Protect both transcript and audio inputs during conversion.
  Distinguish model startup failures from failures during the first synthesis.
- Preserve unrelated files on dossier draft staging collisions and reject a
  detected staging file replacement before linking the draft.
- Preserve the sign of overflow when converting an exact scaled ratio to float.

- Preserve existing outputs when comparison reads or text decoding fail.
  Reject ambiguous raw PDF page counts during native extraction. Keep
  worker exception details out of OCR fallback warnings.

- Discard audio status results when the project dashboard refreshes during
  a device or worker check. Clients can request the current status again.
  Close truncated speech worker error responses and report the HTTP failure
  without resending the synthesis request.

- Make local source checks flag newly suppressed errors and ignored results
  as failures by default. Share quote and revision checks across individual
  and batch research edits.

- Organize research panel and project dialog rendering by task and separate CLI command handlers
  from option registration, project resolution and document analysis. Share
  term settings checks and dossier metadata across research views.

- Stop microphone capture if the caller disconnects during startup. Report
  desktop window, log rotation and staging cleanup failures without recording
  paths or device names. Surface a failed workspace launch on the main thread.
- Share service ownership and readiness checks across lifecycle actions.
  Centralize manuscript link context validation and dialogue report rounding.
  Separate voice probe selection, partitioning and pronunciation handling.

- Retry a failed desktop project notification once while keeping its path queued.
  Record failed window events without including project data in diagnostics.
- Separate chapter headings, reader sections and measurement groups in the
  dashboard renderer.

- Split dashboard rendering and research command handling into smaller units.
  Use the same source eligibility checks for research analysis and comparison.
- Record desktop menu, external link and new window failures without logging
  URLs or paths. Show a localized message if the logs folder cannot open.
- Highlight new findings and growing functions in local debt reports.

- Include a local technical debt report in source checks and release
  rehearsals. Run `make debt-verify` for evidence from nine browser suites.

- Show localized feedback when desktop saves, project opening, folder access,
  preference changes or audio studio loading fail. Wait for the save result
  before confirming an agreement download. Report unconfirmed recording
  cancellation and warn if the speech worker cannot shut down cleanly.

- Open the twelve writing exercises directly in the Lixity workspace.
  Compare editable drafts side by side or switch between them on a phone.
  Each draft shows its own counts. The exercise list shows your choices.
  Closing the workshop keeps your practice edits until you reload.

- Try the writing workshop in all seven site languages. Switch languages
  without losing edits or changing the saved website preference.

- Start with a familiar Sunday visit in all seven rhythm exercises. Find
  manuscript language settings, follow the German example in the first
  tour and read the explanations of chapter comparisons in everyday terms.

- Browse articles by writing task, try a close reading inside each article
  and edit both opening lines in the English and German rhythm exercises.
  Follow the same examples from the homepages and README.

- Compare a comma and a full stop in a German story opening, from the
  sentence rhythm article to the editable workshop.

- Try four short decisions about revision, draft comparison, voice and suspense
  in all seven languages. Switch languages within each guide.

- Read both versions of a scene on the homepage and open the same pair in
  the editor in the selected language. Clarify which examples are editable
  and how to keep revisions.

- See word and sentence counts for both workshop drafts while editing
  either one. The comparison stays visible as you switch versions.

- Edit both versions of the rhythm, dialogue and conflict exercises in the
  browser. Switching between A and B keeps local edits until the page closes
  or reloads.
- Configure demo media, PDF downloads, entry chapter, clip duration and
  size budgets in the workshop catalog. Add a local configuration audit.

- Start a revision from the writing workshop on each localized homepage
  or in the demo's navigation. A shared catalog orders the exercises,
  selects the featured comparison and connects the localized reports.

- Try sentence rhythm and dialogue exercises in seven languages from the
  public hallway scene. Both comparisons work without JavaScript.

- Keep distant counted results visible and focused when the live reader
  lays out a chapter in WebKit. The macOS probe now checks that the result
  stays open after the initial paint.
- Prove that applying unchanged context twice preserves the review rank,
  and check the same property against the Python scoring rule.

- Compare two versions of a scene in seven languages from the public demos,
  choose which pause to keep and open the full draft in the browser sandbox.
  The public site counts comparison and decision steps without sending the choice.

- Filter tense findings by trigger, sensitivity, quotation context and
  intervening breaks. Resume open reviews, reset an empty selection and
  keep other unsaved choices when recording a decision on an unchanged
  finding. The seven localized guides explain review priority and scope.
- Narrow the cue list in a paragraph without changing the counts. Return
  to the selected cue on small screens and retain keyboard focus across
  review. Open short sentence examples before loading a chapter, and show
  when a selected chapter has no examples for a rhythm group.
- Explain tense cues in paragraph details and opt-in evidence across all
  seven languages. Locate repeated forms, inspect recognized verb groups
  and compare counts inside and outside quotations. Show uncertain
  boundaries and explain when a break prevents comparison with the
  previous paragraph. Review priorities and saved decisions stay intact.
- Document research on narrative time, speech, recollection and thought.
  Add a reproducible audit and Lean proofs for quotation membership bounds.
- Apply the same strict 60% dominance boundary to both tenses. Show both
  shares for mixed paragraphs and explain when one fewer cue would undo
  the mixture. Recheck saved tense decisions, including those made with
  custom patterns and grammatical models. Other review decisions keep
  their existing context.
- Exclude selected English noun and adjective readings, keep quoted clause
  markers out of narrative support and preserve priority when count evidence
  increases with context held fixed. Add Lean checks and a paired audit on
  local Universal Dependencies files.
- Keep the reading position when the comparison controls close before
  the next frame on a narrow screen.
- Count recognized compound tenses once, reduce noun and infinitive matches
  and leave selected ambiguous forms uncounted in the default lexical matcher.
- Show the eligible chapter count, required minimum and reason for missing
  comparisons. Use the actual chapter deviations for paired suggestions.
  Distinguish zero observations from undefined dialogue ratios and explain
  the matching-word window for vocabulary comparisons.
- Preserve exact BH/BY decision boundaries, correct scale sensitivity in
  the Huber location helper, reject nonfinite Qn input and improve HD-D,
  MTLD and Yule arithmetic. Add optional Lean proofs and parity checks.
- Add offline checks against Universal Dependencies and Portuguese Fables-DTR,
  and a reproducible simulation of same-sample selection. Document coverage
  losses and the limits of nominal error rates. Keep Wilson interval
  endpoints exact when all or none of the observations match.
- Reduce gaps in crowded PDF tables to keep long tense labels intact.
- Improve English tense and perception cues for contracted forms, noun
  phrases, auxiliaries and nonfinite verbs. Reuse perception decisions in
  paragraph evidence, chapter counts, showing and scene entry and exit cues.
- Adjust English review priority using sentence order, quotation boundaries
  and explicit subordinate clauses. Show the method, threshold and reason in
  the reader. Keep measured values visible for sparse chapter comparisons
  and flag comparisons that would lose their scale with one more zero.
- Add paired review controls and a separate English count audit by prose
  style. Include optional Lean proofs and Python parity checks for the
  arithmetic rules. Existing English tense decisions may require rechecking.
- Keep reading menus and text match explanations clear of the desktop
  sidebar. Keep the dossier section link below its tabs, prevent map controls
  from covering it and let clicks reach the text when toolbars fade out.
- Keep the comparison counter the same size as the current paragraph
  changes so the toolbar stays still while reading or choosing filters.
- Show one paragraph-analysis notice for the front matter, each group of
  footnotes and the appendix. Give the manuscript title and notes distinct
  typography, simplify the sidebar and keep reading choices together on
  narrow screens.
- Locate the visible passage among search matches or filtered paragraphs
  when changing the reading layout or switching to writing. This avoids
  measuring the hidden parts of long manuscripts.
- Apply the desktop appearance and zoom before showing a workspace window.
  Update native window colors when the theme changes and avoid redundant
  preference writes at the zoom limits.
- Add a genre profile selector to the project settings and drive the excerpt
  dialog's marks, formats, marker states and context limit from the engine
  contract instead of repeating them in JavaScript.
- Anchor research marks in excerpts by their resolved line as well as the
  paragraph digest, so repeated paragraph text no longer duplicates a claim
  onto every twin.
- Reuse the profiled paragraphs of one manuscript across excerpt requests
  through a bounded cache, and mount the editor excerpt entry when the editor
  toolbar appears instead of assuming it exists at page load.
- Use the published Flesch-Douma intercept (206.84) for Dutch readability and
  count the manuscript-link paragraph limit in Unicode codepoints, matching
  the excerpt contract.
- Share the root-local settings-file names and the voice-probe schema
  constants between their consumers instead of repeating the literals.

- Add one excerpt contract, `lixity-excerpt/1`, shared by the Python API, the
  new `lixity excerpt` command, the `lixity_excerpt` MCP tool, `POST /api/excerpt`
  and the reader/editor dialog. Selections are a 1-based paragraph, an inclusive
  range, a chapter (0 = preface) or an exact user selection (paragraph identity,
  Unicode codepoint offsets and quote). Text is never normalized or mixed with
  marks; context, marker/analysis/research marks, availability reasons and the
  source SHA-256 are explicit. Project defaults live in `[tool.lixity.excerpt]`.

- Work markers now carry an `open`/`done` state: completing a marker keeps its
  line (so paragraph and research anchors stay stable), completed markers can be
  reopened, and removing them is an explicit cleanup. Status counts, the MCP
  listing and the marker panel distinguish open from completed work.

- Converge the web UI on the shared design tokens: the sandbox page now loads
  the canonical `design-tokens.css` and `components.css`, the focused-reading
  paper tones live in the token file (`--reading-bg`, `--reading-surface`), and
  redundant literal fallbacks were removed from the dashboard and site styles.
  In the interactive analysis overview, the rhythm and language KPI groups fold
  behind native disclosures so the scope card row stays on the first screen;
  standalone reports remain fully open.

- Read design tokens at compile time in the desktop shell: `design_tokens.rs`
  embeds the shared CSS with `include_str!`, and the macOS window backdrop
  resolves through it. A token guard test fails on new palette literals outside
  the shared file, on stale allowlist entries and on Rust lookups of undefined
  tokens.

## [0.9.5] - 2026-12-11

- Clarify agent instructions: route social/outreach publishing to the private
  workspace approval gate, restore the closeout authorization qualifier in
  AGENT_PROFILE, add a write gate to the Lixity skill, and consolidate browser
  changed-path mapping tests into `test_ci_selection.py` (no assertions removed).

- Accept the project path before or after service options on every
  supported Python version: `service restart --json <path>` now parses
  on Python 3.10 as well (its argparse rejects intermixed optionals
  with the optional project positional). The hosted native workflow
  also installs ffmpeg on Windows for the demo-audio decode tests.

- Fetch the offloaded video binaries in the hosted test, browser and
  native workflows (and install ffmpeg on the macOS/Windows native
  jobs), so fresh checkouts run the full video pipeline tests again.
  The demo-audio decode helper also no longer holds its temporary WAV
  open on Windows while ffmpeg overwrites it.

- Accept two embedded `dompurify` advisories (GHSA-qm7q-q8h9-jg8q,
  GHSA-hrxw-jjj6-2g2j) in the vendor audit baseline until 2027-03-31:
  the vulnerable copy is embedded in the latest `@mermaid-js/tiny`
  release, which has no fixed upstream build yet. The audit prints
  accepted entries with their reason and fails on expired or stale
  baseline entries. Regenerate the desktop third-party notices for
  the 0.9.5 pins.

- Replace the `orjson` runtime dependency with a standard-library JSON
  helper (`lixity._json`) that preserves the previous serialization
  semantics (non-finite floats as null, native datetime/UUID handling,
  compact and indented forms). The change removes four PYSEC-2026
  advisories against the latest available orjson release, for which no
  fixed version exists yet; output bytes for existing payloads are
  unchanged in the affected tests.

- Clarify help for book PDF credits, analysis thresholds, scene measures and
  audio review in all seven languages. Simplify the NDA guide.

- Remove the footer notice from generated confidentiality agreements in all
  seven languages.

- Name current dossier and decision revisions consistently across languages.
- Use the shared request helper for teleprompter speech planning and repair
  the parallel browser runner retry check.

- Add optional local LangExtract passage suggestions for characters, places and
  movement statements with exact, reviewable manuscript selections. The live
  research view can open each result in the reader or prepare an unsaved dossier.
  Open the same review form directly from a manuscript paragraph or its analysis
  details. Movement proposals retain the suggested participant and route in the
  draft even when it already has a title.

- Filter inferred character dossier names with the selected language's stopwords
  and rank whole-name occurrences. Configured names and aliases keep precedence.

- Guide a first session in three steps on the welcome screen (start with the
  example, a Word/Markdown/text import, or an opened project; confirm the
  manuscript language; open a marked passage, decide, and save), and offer
  the offline example from the empty analysis state as well.

- Separate maintainer media operations (screenshots, videos, brand assets,
  share cards and examples) into `Makefile.ops`, included optionally by the
  everyday `Makefile`; `make help` now groups development/service and
  release/maintainer targets, and `make help-ops` lists the media group.

- Reserve the 1.x through 3.x release lines as burned historical lines:
  keep 0.x as the supported preview line until the 4.0.0 stable gates pass,
  reject burned lines in release preparation and source preflight, and
  require explicit stable-gates confirmation for a major >= 4 release.

- Fix the reader speech button after the speech bundle has lazy-loaded (the
  reused placeholder never received a click handler), restore focus to the
  invoking control for every speech dialog mode, and make `jsonApi`/`postJson`
  safe to destructure so scene rehearsal intent loading works again.

- Harden the browser test runner: per-suite timeouts terminate the whole
  process group (exit 124) instead of hanging forever, failed parallel suites
  are retried once in isolation and reported as passes on retry, held-route
  waits are bounded via a shared `awaitHeld` helper, and a fixture-import
  guard catches renamed-module rot in embedded Python snippets at check time.

- Clarify the documentation layers (user guides, reference, maintainer and
  historical records), mark proposal status in the documentation index, mirror
  the three welcome steps in the first-session guide, and state the capability
  tiers that apply until the 4.0 stable gates pass.

- Skip hashing for plain text reads. Compare text exports with one read and
  bound the binary comparison by the size of the new output.

- Stage stable build links and fallback copies in a private directory.
  Scan timestamped exports without following symlinks.

- Bound NDA templates and completed drafts to 2 MiB of UTF-8 each. Reject
  special files and templates that change while being read. Use one PDF
  object serializer for agreement drafts and composed documents.

- Open the confidentiality agreement form on demand under **Project**.
  The local draft remains available in an empty workspace.

- Explain the English analysis default and list configured compatibility keys
  that have no effect when running `lixity analyze`. Keep JSON output separate
  from those stderr notices.

- Store localized analysis and CLI wording in locale catalogs and share the
  same editorial marker filter between both speech projection paths.

- Upgrade desktop audio capture to CPAL 0.18.2. Use native device IDs to
  distinguish microphones with the same label, accept older label selections,
  and handle 24-bit PCM input.
- Upgrade the desktop HTTP client to reqwest 0.13.5 with platform certificate
  verification for update checks and a header limit for loopback responses.
  Update Windows Job Object bindings and let the standard library own the
  handle that ties the Python runtime to the desktop process.

- Update the locally bundled dashboard to Preact 11.3.0 and Mermaid Tiny
  12.4.1. Use Mermaid's global SVG-label setting and retain offline diagrams.
- Update Tauri to 2.13.0, refresh the locked desktop dependencies and regenerate
  their notices. Generate desktop session tokens directly from system entropy
  and clear the temporary byte buffer. Update the desktop build tools and the
  Playwright browser pin.

- Include locked Rust dependency notices in native desktop packages and
  document the separate licenses for optional local providers and their data.

- Add optional local Tachyon place suggestions in the dossier editor and a
  German tiny-voca-de quick preview in the reader audio controls. Place
  suggestions carry OpenStreetMap attribution and are saved with the dossier
  draft. Quick previews use the selected passage and stay outside chapter audio.

- Add localized shortcuts to the manuscript, chapter comparison and research
  across all seven public demos. Align the English and German guides, reader,
  companion and chapter analysis with those routes.

- Connect all seven chapters of the German example to its research dossiers.
  Add the fictional receipt and ledger exhibits, clarify the open historical
  checks and place work markers beside the passages they concern.

- Give the English and German demo a guided first decision. Read Mara’s passage,
  inspect the receipt, then compare the sentence in the matching browser
  exercise. Keep the full project and publication formats available for further
  exploration.

- Give all seven public demos the same research question and historical harbour
  reference. The five compact editions now retain the credited image beside
  their localized customs source. Document the available reading copies, audio
  and downloads by edition.

- Fix pre-freeze modal click-flow blockers and wire genre reference corridors into
  HTML views: guard `modal.showModal()` in `openExistingProject()` against
  `InvalidStateError` when selecting a recent project inside `#modal-project-open`,
  route `.lixity-modal` backdrop clicks through `requestClose()` / cancelable
  `cancel` events so dirty-edit and in-flight modal guards cannot be bypassed, and
  wire `reports["genre_corridor"]` through `DashboardContent`, `server/views.py`,
  and `site_export.py` into `render_pacing_panel()` with localized `Metric`
  headers, explicit `%`/word units, and grounded provenance/caveat notes.
- Consolidate frontend `escapeHtml` and HTTP `fetch()` helpers in
  `component-layer.js`, decompose `speech.js` (3,470 LOC) into 7 modules under
  700 LOC each, lazy-load Leaflet, teleprompter, and speech bundles on demand,
  and add automated dead i18n key enforcement (`test_no_orphaned_workspace_label_keys`).
- Reduce `docs/` repository footprint while preserving all seven localized
  editions and live Pages URLs: deduplicate shared workspace/publication CSS,
  JS, and Mermaid bundles into `docs/demo/assets/` across all 7 demo languages
  (-32.6 MiB), remove redundant screenshot PNGs in favor of WebP while keeping
  the 12 `og:image`/`twitter:image` social cards (-9.7 MiB), transcode reviewed
  demo chapter audio from WAV to 96 kbps AAC `.m4a` (-7.1 MiB), generate
  `docs/llms-full.txt` and the 29 `docs/{blog,guides}/*.html.md` alternates at
  Pages staging time (-1.2 MiB / -162k generated words from Git), and wire
  manifest-verified GitHub Release (`media-assets`) video staging via
  `scripts/media_assets.py` and `docs/videos/manifest.json` (`make videos-upload`
  / `make videos-fetch`).
- Remove 0.x compatibility wrappers and aliases: `hd_d`/`hd_d_stats` no longer
  accept ignored `seed`/`min_samples` arguments, `research.api.claim_matrix()`
  no longer accepts `format=` (use `render_claim_matrix()` or
  `claim_matrix_format()`), and the top-level `lixity schema` alias for
  `lixity about` is removed. Style fingerprint `consistency` now returns `None`
  (`null` in JSON) instead of `1.0` when `measured_cells == 0`, and fossil
  `-unreleased` anchors were removed from `docs/AGENTS.md`.
- Streamline built-in NDA templates across all seven locales into a single
  parameterized one-page plain-language draft, remove unused legacy `new_nda`/`status_nda` locale keys, and
  tighten NDA documentation while keeping the stateless five-field generator
  and PDF/text downloads intact.
- Ground optional genre reference corridors (`src/lixity/corridors.py`) in
  peer-reviewed corpus-linguistics provenance (`provenance`,
  `metric_provenance`, `CORRIDOR_CITATIONS`, `gamma_staccato_tail_pct`) with
  explicit epistemic stratification and language/period caveats in
  `docs/METHODS.md` and `docs/STABILITY.md`, and add reproducible empirical
  quantile derivation (`derive_empirical_corridor`,
  `evaluate_custom_corridor`) reporting `insufficient_samples` below the sample
  floor.
- Add `docs/FRONTEND_SIMPLIFICATION_RFC.md` documenting the frontend JS/i18n
  baseline and phased consolidation plan, remove 31 unused UI localization keys
  across all seven languages (217 entries) and unreferenced
  `docs/assets/translation-review/compare.png`, remove
  marketing/outreach/custom-domain ops from `CONTRIBUTING.md`, and trim unused
  AI-tool entries and redundant prose from `.gitignore`, `AGENTS.md`, and
  `AGENT_PROFILE.md`.

- Ship the two offline examples with a shared compressed research file. Each
  example still restores with its own verified snapshot and source inventory.

- Verify live Pages assets with up to four concurrent requests while retaining
  byte comparisons and deployment checks.

- Store reviewed demo images, audio and video once in the checkout. Pages
  staging verifies and publishes the existing demo URLs from those files.

- Avoid German past-tense false positives for selected adjectives after an
  auxiliary, including `habe gelben`. Identify `lixity schema` as a compatibility
  alias in CLI help.

- Improve logging and diagnostics across CLI, HTTP server, desktop host and
  browser UI: include tracebacks and `stack_info` in JSON log output, correlate
  HTTP requests via `diagnostic_scope()` with `LIXITY_SLOW_REQUEST_MS` slow-request
  logging, add `lixity service logs` and logging/service-log checks in
  `lixity doctor`, align UTC timestamps and 3-backup log rotation in the Rust
  desktop host, and expose a client-side `window.LixityLog.recent()` ring buffer.
- Speed up local build, verification and release-rehearsal workflows: faster
  `sync_docs.py` drift checks, parallel 7-language `build_examples.py`,
  concurrent `run_release_rehearsal.py`, hardlink staging fast-path,
  `MACOS_DMG ?= 0` default, anchor/staging caching in `test_documentation.py`
  and `test_pages.py`, and shared staging with concurrent contexts in Playwright
  browser suites.
- Pair the research dossier view with the claim view on the English homepage;
  localized editions keep their single reviewed still.
- Serve the homepage hero through responsive WebP widths, use WebP for the
  remaining homepage stills and defer the portrait tour poster until it is near
  the viewport.
- Keep the project settings action bar visible while scrolling and trim the
  project ribbon to six destinations with clearer names. German interface copy
  addresses the reader consistently.
- Report the selected project's editor recovery journal in
  `doctor --project` and in the editor's Versions panel without migrating or
  writing it.
- Resolve quotation context with sorted span lookups instead of rescanning
  every range for each counted word.
- Scope thematic signal expressions to their analysis language with
  `signal_keywords_by_language`. Legacy rules follow their owning project
  language across edition selection. Empty expressions produce zero matches.
- Apply registered edition settings to dossier draft analysis and persisted
  analysis reviews.

- Select registered manuscript editions in analysis commands with `--edition`.
  An edition can set its own appendix marker. Corpus analysis reports the
  selected edition and source digest, and warns if a configured marker is absent.
- Local phrase echo reports disclose results omitted by the display limit.
- Open the complete linked translation from a manuscript paragraph's details,
  including reviewed links and pairs with different paragraph boundaries.

- Compare the editing history of a configured manuscript with `lixity diff`
  or `lixity diff --project PATH`. Comparisons honor registered edition
  languages and reject history selectors in two-file mode.
- Check startup project paths before `service restart` stops the current
  listener or changes saved settings.
- Preserve spaces and shell metacharacters in Bash path completion.
- Use `lixity research search --format text` for terminal previews with
  copyable passage and record IDs. The default JSON output stays compatible.

- Use one local MLX-Audio worker binding for synthesis, tempo, caching and
  controls. Equivalent forms of the default speech URL now select model speed
  without requiring FFmpeg. Transcription shares the existing service default.
- Resolve the desktop interpreter from the bundled runtime manifest so that
  startup uses the same Python executable that packaging and smoke checks use.
- Generate sitemap entries for demo reports and their publication modes from
  the public demo catalog.

- Bring the main desktop window back into view when its saved position is
  off-screen after a display change.
- Use the shared translated Close label in desktop dialogs and notifications.

- Share the localized product tour with a direct link, a language-matched
  preview card and downloadable media. Add short portrait clips and reusable
  outreach packages for all seven website languages.

- Share resource footers and return links across the public site. Give long
  screenshots compact previews with links to their full size. Use
  `make pages-preview` to review the same public tree that Pages will stage.

- Use language-matched workspace screenshots and product tours on the seven
  localized homepages. Capture the media locally from the published demo
  editions and reuse the German captures in the first-look and comparison guides.

- Publish the Warehouse 4 manuscript demo in all seven website languages. One
  catalog drives the report build, localized links, sitemap and Pages checks.
  Each new edition includes a working draft and a linked fictional source.

- Start the German and English public demos at a marked paragraph in the
  second chapter. Direct links still open their specific research view or passage.

- Share navigation and card styling across the public website. Lead with the
  browser exercise, clarify how local manuscript analysis works, and match
  the homepage screenshot to the selected theme.

- Add a native German WIP demo manuscript (`samples/first-look-de.md`, *Die Kiste an Schuppen 4*, seven chapters including an unfinished WIP chapter and native `LIXITY-MARKER` annotations), its bundled workspace and static site (`src/lixity/example/warehouse-4-de/`, `docs/demo/de/`), and five localized browser sandbox presets (`es`, `fr`, `it`, `nl`, `pt`) in `docs/sandbox/index.html`.
- Calibrate 7-language text analyzers across `src/lixity/`: include Italian and Portuguese articulated prepositions in function-word lexicons, expand third-person narrative filter verbs across DE/ES/FR/IT/NL/PT, add Romance irregular past participles for passive detection, handle elided French `qu’` indirect speech, preserve accented abbreviations such as `éd.` in sentence splitting, fix IT/PT spaced-incise dash punctuation, align hyphenated word and Dutch dialogue regex parity, and prevent Italian noun-article tense homographs from flagging past-tense prose as mixed.
- Expand the English and German manuscript tool comparison guides (`docs/guides/manuscript-analysis-tools.html`, `docs/guides/manuskriptanalyse-werkzeuge.html`) with a dated side-by-side task, licensing and complementary-workflow comparison for Lixity, Papyrus, ProWritingAid, AutoCrit and novelWriter, and add missing blog links to both comparison guides.

- Show distant word edits in manuscript comparisons, label bounded comparisons, and bring manuscript links and dossier claims requiring review into view first.

- Add optional anonymous feedback after comparing both browser exercise versions and aggregate campaign counters on the public guides.

- Update the bundled Markdown editor to CodeMirror view 6.44.2 and Markdown language support 6.5.3.

- Refine the blue Lixity mark for small sizes and share its outline across the website, manuscript workspace and desktop icons.

- Align teleprompter control corners with the shared control radius and reuse workspace spacing across audio, research and analysis tools.

- Show the selected take and changed chapter text above recording metadata, emphasize claim assessments in research search, and align compact teleprompter controls with form typography.

- Bring prose forward on compact screens, keep manuscript counts under project actions, and fold the companion chooser after a successful selection in narrow panels. Highlight the current audio take and the next bilingual review action.

- Distinguish chapter text changes, movement and measurement changes in revision comparisons. File comparisons show word replacements.
- List complete dossiers and their release chapters in capped website preflights. Claim search and revision details show the author assessment beside evidence-link roles.
- Group scene boundary suggestions by chapter, flag the ambiguous German lexical cue “werden”, and improve review-table wrapping and mobile reading space. Enable `preserve_line_breaks` for line-sensitive reading and book layout.

- Surface unassigned bilingual paragraphs, record deliberate omissions, resume comparisons and export selected pairs as a bilingual reading sample.
- Apply registered edition languages to CLI analysis and support language-specific motif expressions. Show the effective expression in the motif report.
- Set PDF running notices per edition, wrap long notices, link reader footnotes and identify work notes before review downloads.

- Review contiguous bilingual passage ranges, inspect changed pairs directly from either manuscript and retain block highlighting for large source edits.

- Link individual paragraphs across manuscript editions, review source edits beside the translation and confirm each passage pair independently.

- Align workspace typography with the shared type scale, give narrow reading and audio controls predictable widths, and render command palette icons correctly.

- Space manuscript edition fields, chapter comparisons and listening edition actions consistently across desktop and narrow windows. Project inspection also identifies a missing edition by its registered path.

- Register named manuscript language editions in Project overview. Open a translation from a subfolder with its own analysis language and the shared project research archive. Compare and explicitly confirm chapter pairs against their last reviewed source. Include registered texts and review baselines with `project-backup --include-manuscript-editions`.

- Check the selected chapter microphone with an audible sample and live meter, review or continue the draft, and compare alternative takes from the chapter row.

- Mix and trim one or two retained chapter takes with the local SoundCraft CLI, keeping the result and recipe alongside the originals.

- Review complete passage preview input and audition the beginning or last five seconds of its recording.

- Accept official ZONOS3 services that advertise speaker CFG while keeping synthesis at neutral guidance.

- Manage named chapter-based listening editions, retain alternative takes, record recoverable chapter drafts, render missing chapters, play a selection continuously and export or back up an edition.

- Verify each selected chapter recording once when packaging a reader site. Chapter inventory checks release the workspace lock during audio verification, and the output panel reloads an unknown inventory after a successful import.

- Add reader-only passage notes to the teleprompter and editorial timeline. Audited takes offer contextual playback and separate digital silence, low-level audio and transcript timing.

- Filter a collection check to differing or unassigned dossiers and expand individual
  differences. CLI file assignments accept bare UUIDv4 selectors. PDF OCR identifies
  rendering failures and checks physical page numbering before recognition.

- Check a dossier collection against selected Markdown files in the browser or
  with `research check-dossiers`. Reports retain exact revisions and leave
  authored files and decisions untouched. Editing a named collection preserves
  unrelated named tables.
- Project diagnostics expose search-index freshness and archive audit scope.
  Website preflight identifies ordinary image references by dossier and revision.
  Reader and companion CLI exports can package local PNG/JPEG files from an
  explicitly selected project-relative image base.

### Changed

- Show managed startup context and optional project diagnostics, compare local UTF-8 files with saved dossier revisions in the workspace, and summarize passage direction, pronunciation substitutions and planned silence in audio previews.

- Fade internal joins when local ZONOS3 recovers an incomplete long segment,
  and record recovery and final output duration in local audio diagnostics.
- Release the workspace lock during manuscript-based voice reference selection
  and validate the captured context again before returning the suggestion.

- Suggest a manuscript passage for a single author-voice recording in the recording studio or with `audio-reference reference-take`.

- Place the active audio passage marker in the reader margin, clear of the text.

- Find installed FFmpeg in standard macOS package directories when the desktop app starts from Finder.

- Keep up to 1,500 characters of each paragraph in one local MLX ZONOS3 generation.
  Normal chapter renders also group adjacent undirected paragraphs when using
  the default paragraph pause, giving the model context across the join.

- Clear finished speech progress, show preview text on demand and hide the spectrum while playback is idle.

- Align measurement-card typography across analysis and research. Reuse shared
  compact controls for playback speed, skipping and recent-project removal.
  Show recording state without a continuous pulse.

- Share overlay surfaces and heading styles across the workspace. Give the
  floating passage evidence card a stable title and more readable spacing.

- Reuse sentence tokenization for length and starter measurements, retain only
  one chapter's lexical tokens at a time, and scope chapter projections to a build.
- Skip remaining dashboard stages when a newer view supersedes the build.
  Revalidate lazy editor and diagram scripts with ETags and negotiate gzip.
- Use the shared tab styling in research term comparison and token-based hover
  feedback for its terminology controls.

- Show counted sensory cues when selecting that measurement for the first time.
  Strengthen the manuscript evidence highlight and distinguish the inspected hit.

- Bound retained live dashboard HTML to 64 MiB per server. Reopening an
  evicted view rebuilds it from the selected project and preserves its route.

- Materialize exact live reader evidence on demand from the published paragraph
  inputs. Keep sentence navigation, compact counts and offline evidence intact.

- Render dashboard refreshes for page, rebuild, marker and editor requests
  outside the workspace lock. Recheck source, settings and view generation
  before publishing, and coalesce concurrent page refreshes.
- Reuse function-word, modal, repetition and quotation-cue scans between
  paragraph counts and their evidence projection.
- Reject ambiguous Content-Length headers and incomplete JSON request bodies.
- Add a lock-free listener health route and a correlation header for HTTP 5xx.

- Stop pending reader jumps when scrolling takes over or the destination view
  closes. Land distant manuscript jumps directly while offscreen chapters use
  estimated heights. Apply reduced motion to shared scrolls and update command palette
  keyboard selection without animating the list.

- Build option grammar only for the selected Research CLI command while keeping
  every command and alias visible in help. Share bounded UTF-8 file reads across
  research JSON inputs and authored dossier bodies.

- Reuse chapter Markdown, sentence ranges and quotation word counts across
  core analysis and supplementary reports.
- Build the default workspace once at startup, render live dashboards directly
  to UTF-8 and send per-response markup without copying the complete page.
- Reuse chapter splits across reports and sentence spans within a dashboard
  build. Keep chapter layout work near the viewport in the live reader.
- Use workspace-before-document lock ordering for marker writes. Bound native
  dashboard builds to two at a time and manuscript sources to 16 MiB.
- Verify the saved revision and paragraph anchor before opening a review
  comparison from the analysis overview or evidence card.
- Save a revision-bound review decision on an exact repetition or passive-pattern
  match in the passage evidence card and reopen deferred matches from the
  analysis overview.
- Choose an evidence-backed measurement in Paragraph details and review exact
  examples without switching the manuscript-wide reading layer.
- Start the Warehouse 4 example from a version-comparison or source-check task.
- Show a decision tied to the exact claim version alongside the passage.
- Bring the original dossier control into view after a return when the layout shifts.
- Open revision-specific source quotations from the manuscript research panel.
- Reject oversized native runtime responses with a declared length before
  reading their bodies, and reserve bounded space for ordinary responses.
- Clarify that the desktop update check reports stable installers, and point
  users to the download guide for public previews. Align the installation and
  first-launch instructions with the shipped app.
- Update installation, audio, recovery and automation guidance to reflect
  the published capabilities and clarify how to identify each build.
- Explain word matching and the searched record types after an empty research
  search, and discard results when the query or scope changes.
- Show the retained source version alongside the title in evidence citations
  that carry a verified source sequence.

- Align the revision workflow and privacy promise across all seven homepages.
  Offer the German Effi Briest exercise alongside the shared Warehouse 4
  example. Clarify both comparison guides and remove homepage funding links.

## [0.9.4] - 2026-11-30


### Added

- Track desktop installer activation separately from opening the installation
  guide with the privacy-preserving `download-click` website event. Guide
  opens keep `install-open`; installer file clicks are a separate observation,
  not a completion or installation proof.

- Show how a dossier was created in Research and reader exports. Add a native
  manuscript-derived dossier for the Warehouse 4 finale.

- Open Warehouse 4 from the installed desktop or browser welcome screen as
  an editable sample with the manuscript and retained research archive.
- Extend the Warehouse 4 ending with a choice at the harbour fork and two
  research records that cover different parts of the driver's route.
- Share framed surfaces between the public homepage and dossier media.

- Compare CLI package contents with the running service's startup fingerprint
  in `doctor`, including when the installations declare the same version.
- Show the product engine fingerprint in System Status & Extensions.
- Give the homepage separate entry points for the editable exercise, reading
  example and installation. Update the tour with the evidence-to-editor
  workflow and render a shorter cut for sharing.

- Compare the exact retained passage behind a prior tense decision, and inspect
  unmatched decisions individually.
- Preview and apply a source-bound character dossier refresh in the manuscript
  companion panel.

- Align spacing at separators in the version comparison, passage dock and research review.

- Return to an exact counted span after a paragraph split when unchanged
  surrounding text bounds the edit and the selected span has one match.

- Navigate between bounded text excerpts in the manuscript version comparison
  and select each changed range in the full version.
- Position counted-text cards with the locally bundled Floating UI engine,
  respecting the viewport and, where space permits, the open context dock.

- Add read-only discovery of covered manuscript dossier proposals and an
  explicit preview/apply CLI and Python workflow for character dossier
  refreshes bound to the reviewed manuscript and archive state.

- Add optional `project-backup --include-recovery` for a selected manuscript's
  retained prior text and unresolved drafts. Restore those copies in a fresh
  editor journal at the new path; continue to accept saved-file-only bundles.
- Derive a deterministic, project-specific voice probe from the selected
  manuscript. The CLI and local HTTP API produce a private
  `lixity-voice-probe-script/1` with a 120–180 second target, sentence-aligned
  parts, project terms and pronunciation cues; short or invalid inputs remain
  explicit, unsavable previews without padding or duplication.
- Save immutable 3–6-part `lixity-audio-reference-set/1` recordings through the
  Author's voice studio and HTTP API. Sets require author-confirmed exact
  transcripts, explicit retention permission, a 1-based fallback part and
  120–180 seconds of actual PCM audio; singles and sets have separate library
  lists and safe deletion rules.
- Let ZONOS3 and IMS-Toucan aggregate ordered reference-set speaker embeddings,
  while Qwen Base uses only the declared fallback part through its existing
  singular protocol. Keep embeddings in versioned process memory, never in
  project files or logs, and reject sets for Coqui/F5.
- Show on-demand reference-quality notes in the voice library, with localized
  guidance for clipping, low level, noise, digital pauses and band limiting.
  Recommend a 15-second quick check and a preferred 30–60-second continuous
  sample in the intended narration style.
- Return stable Toucan pronunciation validation codes such as
  `unsupported_phoneme` and `invalid_modifier_order` instead of a generic
  HTTP 500, and send only phonetic overrides that match the current segment.
- Record bounded ZONOS3 generation metadata and reject silent, incomplete,
  budget-exhausted or implausibly short audio before it can be cached.
- Log a per-render `render_summary` audio event (INFO) with segment count,
  cache hits/misses, maximum applied gain, peak-limited segment count and the
  count of alternate-delivery segments that keep their level apart from peak
  protection. `segment_end` (DEBUG) additionally reports `delivery_preserved`
  and the leveling result reports whether the sample peak limited the gain,
  so level jumps between spoken sentences can be traced without listening.
- Add source-bound internal pause and emphasis spans to passage direction. Pauses
  compile to exact silence-only segments; Qwen emphasis is model-interpreted and
  official ZONOS3 emphasis is hidden-space steered. Authored breath remains
  explicit export intent and fails rendering instead of receiving a silent
  substitute. Direction, plan and timeline `/3` retain the new controls.
- Add an explicit `advanced`-tier `zonos3-official` adapter and audio-settings `/6`.
  It validates the live v2 checkpoint, decoder, speaker mode and steering bundle,
  supports conservative hidden-space delivery controls and rate-placed emphasis,
  rejects raw identity controls/reference sets and never falls back between
  reference and embedding conditioning.
- Add strict `lixity-audio-event/1` audio observability across source/plan access,
  reference materialization and embedding/prompt reuse, cache, synthesis,
  pause/tempo/level/fade/encode assembly, atomic publication, chapter retention and
  opt-in site-audio selection. Profile/delivery
  switches emit a content-free WARNING, and the Services queue exposes the random
  diagnostic ID. No prose, instructions, transcripts, reference/speaker IDs,
  paths, provider bindings, hashes or credentials enter the event registry.

### Changed

- Offer a German installation guide with the same verified desktop downloads,
  localized file-check feedback and German website notices.

- Lead with revision across the homepages, browser exercise and local welcome
  screen. Compare two drafts of the Warehouse 4 sentence in the browser and
  follow it into the chapter walkthrough.

- Lead the seven homepages with the passage exercise and label the desktop
  preview explicitly. Use the same public scene in both tool comparison guides.

- Land the desktop installation link at the installer cards, including on small screens.

- Bring the browser exercise into the shared website layout and theme, and
  reuse the app’s measurement cards and selected control states.

- Make the browser passage exercise the primary homepage action on all seven
  entry pages. The read-only demo stays available; desktop preview downloads
  remain explicitly labelled previews.

- Exchange dossier geography with RustGIS through a local GeoJSON download
  and import. Validate the imported geometry and metadata before saving.

- Give the full version texts more room in the comparison dialog. Expand
  the first-difference preview when you need its excerpts and jump controls.

- Keep comparison jumps and dock scroll targets visible below their headers on
  short screens, with focus rings inside the dock tab boundaries.

- Show the previously reviewed version, decision time and reason for staleness
  on matching tense findings. Align version comparison fields and keep reader
  dock labels and wrapped research navigation readable in narrow layouts.

- Show the first literal text difference between adjacent versions in the
  editor comparison, including changes with unchanged or unavailable metrics.

- Return from **Open paragraph in editor** to refreshed paragraph details and the selected
  analysis layer when the saved passage can be identified. Explain ambiguous
  or unavailable returns and open the original chapter when it can be located.

- Present writing, manuscript analysis, research evidence and reading exports
  as one workflow on the public homepage and in the English and German
  manuscript tool comparisons.

- Simplify the homepage navigation and content hierarchy. Keep language
  selection in the header and make FAQs and technical references expandable.

- Reorder the public homepage and installation guide around first-use tasks.
  Give guide screenshots and videos more room, and enlarge the product tour's
  focal areas in landscape and portrait. Stage Pages from the canonical
  Lixity domain without rewriting published documents.

- Add practical interpretation prompts to the analysis help and measurement
  reference, and show how to read related metrics together in the author guide.

- Give the Python distribution a task-focused summary and keywords, link its
  homepage and documentation directly, and limit package discovery to the
  regular Lixity packages under `src` with explicitly declared data files.
- Lead the public product pages with a reader-first revision journey, distinguish
  the browser exercise, read-only demo and film, clarify website versus analysis
  language, label desktop downloads as previews, and move funding out of the
  primary homepage flow while payments remain pending. Add Articles to the main
  navigation and give the origin story a media-led article layout with an embedded
  walkthrough and passage-specific evidence. Redirect `/de/` to the canonical
  German homepage instead of returning a 404.
- Centralize `LIXITY_*` and `XDG_*` runtime environment parsing in
  `src/lixity/env.py`, unify audio schema version and control registries around
  `lixity-audio-settings/6`, and graduate `zonos3-official` and passage
  direction controls to capability-driven `advanced` tiers in the workspace UI,
  localizations and documentation (keeping `breath` explicit-error and `f5-tts`
  retired).
- Add engaged-delivery and emphasis starting prompts, an editable energetic
  IMS-Toucan prosody starting point and capability-driven internal span controls
  to the passage editor. Keep unsupported controls visible and explicit rather
  than hiding authored intent or claiming a model can honor it.
- Choose implicit ZONOS3 preset voices by profile language and require a
  project reference for Dutch. Keep custom MLX speed in FFmpeg postprocessing
  so it is not applied twice and cache identity matches the effective request.
  Show model-speed and instruction controls only for the adapters that actually
  implement them.
- Measure reference speech level against a low-frame floor instead of the
  median, so sparse speech is not averaged with digital silence and continuous
  speech does not invent a noise floor.
- Canonicalize external speech endpoints and include the credential environment
  name in narrator and timeline identity.
- Bundle ZONOS3 speech into complete-sentence fragments up to 600 characters
  instead of 220, retaining paragraph prosody while staying below the model's
  default 2,000-frame generation budget and the shared transport limit.
- Bundle IMS-Toucan speech into longer sentence-aligned fragments (up to
  1,800 characters) so duration, pitch and energy predictions retain paragraph
  context instead of being sampled independently for each sentence. Qwen and
  other engines keep shorter fragments. Enforce the same adapter-specific
  bound in the worker and invalidate old Toucan sentence-cache entries.
- Bound loudness jumps between generated speech segments with active-window
  RMS gain correction and −2 dBFS PCM peak headroom while retaining raw cached
  PCM and logging per-segment level diagnostics.
- Share preview passage selection and direction validation between the CLI and
  workspace with O(1) indexed passage lookup, scoping preview checks to the
  selected passage while keeping full chapter renders subject to all saved
  directions.
- Count the download section links on all localized homepages. Keep in-page
  jumps inside public reports, articles and the installation guide out of the
  corresponding website opening events.
- Arrange the analysis overview around four compact choices and one active
  report. Put the suggested passage on the measurements view and open method
  help and readability formulas in place.
- Recut the Warehouse 4 film as a 65-second author workflow that starts in the
  manuscript view. Open sentence evidence and the next paragraph's research
  link, compare and save an actual edit, then check and open the generated
  reading copy. Use larger workspace details and separately framed FilmCraft
  sequences. Match homepage captions in seven languages, the release article,
  posters and social downloads to the same cut, with consistent browser colors
  across codecs. Reframe complete controls and matched manuscript passages,
  vary title and inset placement by beat, and retain FilmCraft review frames
  on both sides of every cut.
- Document the FilmCraft production workflow and add `make video-review` to
  decode receipt-matched frames from the product tour encodes.
- Make the Lixity and FilmCraft skills discoverable through `.agents/skills/`.
  Verify source availability and native chapter markers before encoding the
  product tour.
- Give the reading website preflight result more time on screen during the
  Warehouse 4 tour and start guide clips at their first ready workspace frame.
  Add a local MCP connection check for Lixity and FilmCraft.
- Pace the product tour's click sequences and reading holds separately.
  Soften the screen crops and selected entrances with editable FilmCraft masks
  and preserve clear text during the manuscript comparison.
- Preserve the full Save and Close labels when the editor status row shrinks.
- Store local release rehearsal and macOS build evidence under a configurable
  shared root. Fingerprint untracked source files, record the verified app
  identity and require a clean source checkout for release artifact promotion.
- Include shared project configuration and native desktop commands in browser
  test selection when changes span multiple surfaces.

- Offer ZONOS3, IMS-Toucan and an OpenAI-compatible endpoint when creating a
  voice profile in the workspace. Keep saved profiles and their engine-specific
  behavior available.
- Share ordered workspace asset bundles and keep Zotero command handling within
  its research integration. Select the relevant browser suites for audio and
  product tour changes. Reuse the standard desktop Cargo cache for local macOS
  app builds.
- Link directly to desktop downloads and audio setup. Retain CLI manual
  bookmarks for browser and audio topics in a compact index.

- Keep audio diagnostic requests bound to their local origin in macOS WebKit.
  Log native capture stages, terminal job reads, and worker disconnect details
  without retaining manuscript text, device names or reference audio.
- Record invalid WAV responses from a native speech worker with the render ID
  and worker type, including wrong content types, oversized bodies and PCM
  format mismatches.
- Put new local macOS build copies and rollback bundles in directories excluded
  from Spotlight indexing. Document the exact installed app to reopen.
- Make the Audio and Workspace manuals the main references for their workflows.
  Preserve the installation and CLI links to those procedures.
- Route onboarding, configuration, export, troubleshooting and interpretation
  to their maintained manuals. Keep existing bookmarks valid, synchronize the
  source version across the references and use the wiki as a short entry to
  the manuals. Record the v0.9.3 review scope and distinguish current research
  behavior from proposals.

- Correlate local audio diagnostics from the desktop launch to render, native
  worker, playback and reference saving. Record why audio becomes stale and
  whether generated chapter audio was retained.
- Put recording, paragraph previews and chapter rendering first in Audio.
  Group audio options and supporting actions in labeled disclosures. Align
  workspace icons, form typography, focus and keyboard navigation across
  dialogs, settings and research.
- Add a local release rehearsal with the editable Warehouse 4 author journey,
  public-domain reference checks, corpus comparison and isolated wheel smoke.
  Retain source, fixture, result and artifact identities for the next
  development pass. Pin manual Pages builds to the reviewed commit.
- Give the Warehouse 4 film more room on the homepage. Keep both portrait
  destinations aligned through full and partial builds, and review the encoded
  frames with captions at phone and desktop player sizes.
- Clarify the paths from the website to the first exercise, the read-only
  example and the desktop download. Update the English and German guides and
  articles, verify research references and align terminology with the app.
- Create new Unix desktop service directories with private permissions so
  the local browser service can read its status when started after Desktop.
- Add a full-inventory Pages verification mode for website and asset rollouts.
  Compare every served file with the staged build for the deployed commit.
- Explain direct desktop preview installation and per-file checksums on the
  download page and in the installation manual. Keep the separate archive
  instructions available for downloads from a workflow run. Match the welcome
  actions to the installed package and the English and German tour captions to
  the recorded actions.
- Give every shareable page its own landscape preview (all under 1 MB with
  `og:image:secure_url`/`type`, matching Twitter image/alt and JSON-LD image).
  Guides, blog posts, demo, reader, companion and examples no longer share one
  generic fallback: installation uses the CLI screenshot, first-look and
  passage reviews use the reader, interpretation uses the editorial note,
  tool comparison and style posts use the heatmap, research PDF uses dossiers,
  support uses the brand card, and Effi Briest / Pride and Prejudice use
  heatmap / dark-reader views. Demo no longer points at the 3.2 MB Hamburg
  map. Blog posts carry `article:published_time`/`modified_time`/`author`/
  `section`; support is a large card; sandbox Twitter copy matches OG.
  `tests/test_pages.py` enforces canonical `og:url`, large cards, matching
  Twitter copy, landscape dimensions, existing sub-1 MB previews and distinct
  images across sections.
- Organize manuscript audio around passage direction, listening and chapter
  output. Use provider capabilities to label the available voice controls and
  share playback control names between tooltips and assistive technology.
  Suppress help popups that repeat visible labels or field descriptions.
- Make `https://lixity.de/` the canonical source for all product docs, guides,
  blog canonicals, sitemap, feed, `llms.txt`, installers and desktop update
  checks. The Pages build still verifies the legacy
  `https://mfahsold.github.io/lixity/` deep links via path-preserving
  redirects, but new staging defaults to the apex and rewrites either host.
  Feed entry IDs move to apex canonicals (one-time reader churn documented
  here); live Atom `<id>` values stay stable afterwards.
- Add an optional project pronunciation lexicon with IPA and explicit
  respellings. Edit it in Voice profiles, keep voice-specific spellings, and
  inspect the selected pronunciation route in direction exports.
- Document the first recording, passage preview and chapter render as one
  workflow. Explain speech service setup, engine-specific direction and
  pronunciation, the CLI and local API contracts, and audio verification.
- De-escalate narratological and inferential UI display labels across all seven
  locales (`Deviation candidate` / `Abweichungskandidat`, `Surface signals` /
  `Oberflächensignale`, `Closing cues (rule)` / `Schlussmerkmale (Regel)`, and
  `Uncalibrated selection (self-comparison)` for `z*`/FDR) while keeping public
  JSON contracts stable.
- Add an offline held-out contemporary-style prose benchmark
  (`scripts/evaluate_contemporary_prose.py`) with 95% Wilson confidence
  intervals for English and German sentence boundaries, dialogue cues and tense
  cues, and strengthen `docs/STABILITY.md` and `docs/METHODS.md` caveats.
- Align public case-study blog posts, `README.md`, `docs/PRODUCT.md` and the
  seven-language homepage copy with `STABILITY.md` and document
  AI-model version disclosure in `CONTRIBUTING.md`.
- Open local measurement explanations inside the desktop workspace and style
  their controls consistently in passage cards, panels and revision comparisons.

- Update the vendored CodeMirror editor dependency `@codemirror/view` from
  `6.44.0` to `6.44.1` (rebuilding `codemirror-editor.js` and its license
  inventory) and apply semver-compatible patch updates in `desktop/Cargo.lock`
  (`sha2` `0.11.2`, `zerocopy` / `zerocopy-derive` `0.8.66`).
- Link home pages directly to desktop downloads and offer a one-click browser
  exercise on every localized home page. Explain the GitHub sign-in
  requirement beside test archives and document a terminal-only setup.
- Give CLI users next steps for a folder passed as a manuscript or multiple
  manuscripts passed to `characters`. Localize the remaining German dialogue
  report labels, show a project example in top-level help, and explain where
  to start reading a style comparison and why a short input can lack one.

- Tighten the narrow-viewport workspace entry so the first manuscript paragraph
  sits higher on 320 px screens: fold the project support link inline into the
  compact metadata row below 1100 px while keeping the sidebar button on wide
  desktops and the footer licensing link everywhere.
- Reduce first-click installation friction before signed desktop installers are
  published: keep the published login-free local browser app instructions open
  on the installation guide, add an opt-in `publish_preview_release` workflow
  input on `desktop-release.yml` to publish unsigned/ad-hoc desktop preview
  installers as a public GitHub prerelease without a GitHub account or 30-day
  expiry, and support `preview_release_tag` in `docs/desktop-test-build.json`.
- Use `https://lixity.de/` in the application, package metadata, funding and
  citation links. The earlier GitHub Pages address redirects to the same path
  on the new domain. The Pages build rewrites site links for the selected base.
- Keep the local ZONOS3 speech worker warm between segments and release it
  after 300 seconds of inactivity. Reuse the latest speaker embedding for the
  same reference. New voice profiles prefer ZONOS3 when it is ready. Smooth
  the joins between rendered speech segments without changing output frame
  counts or explicit pauses.
- Remove the obsolete single-book export, sync, audit, prune and gdrive
  controls from unconfigured workspaces. Hosts that explicitly provide these
  capabilities can still render their controls. The standalone server keeps
  answering these actions with HTTP 501.

- Lead the product site and setup guides with platform downloads. Check the
  desktop installer locally in the browser and keep terminal setup available
  as a fallback.
- Show plain-language computer names and package formats on the download page.
  Use the Lixity mark on the download page, in the workspace and in the offline
  Mac setup guide. Use platform and chip names on new hosted archives and
  versioned local Mac disk images.
- Find the installed Lixity executable through uv when creating a Linux menu
  entry outside the tool's executable search path.
- Give Mara a decision about what she signs in the Warehouse 4 demo. Add a
  dispatch receipt, an office ledger, a captioned witness statement and two
  authored journeys. The reader plays two chapter recordings and reveals
  selected research as readers progress.
- Introduce the workspace and its writing, analysis and research tools on all
  seven product pages. Group the Warehouse 4 editorial examples below the
  product overview and simplify the German first-look guide. Link the analysis
  feature directly to a chapter comparison with counted sentences.
- Store each prepared research response once in a static review export while
  preserving its exact token-bound routes.
- Keep map numbers from blocking nearby features at narrow widths. Keep every
  feature selectable in the list when the map has room for fewer numbers.
- Keep the writing toolbar visible during pauses and scrolling. Open editing
  and formatting actions from the text or the toolbar, with keyboard access
  and selection restoration.
- Explain the first funding priorities in a dedicated section on all seven
  product homepages. Keep the support link in the app welcome screen and project
  navigation. The support page shows the funding status and company contact.
- Prepare GitHub Pages staging and verification for `lixity.de`, including the
  site links, sitemap and feed. Let new desktop builds follow the exact
  download catalog redirect during the domain change.

### Fixed

- Keep dossier creation labels visible when opening a saved dossier from a
  passage or inspecting an earlier revision.

- Replace the withdrawn `sha2` 0.11.2 dependency used by Tauri code generation
  with the compatible 0.11.3 release.

- Reopen the uniquely identified paragraph after rewriting a counted span.
  Report that the original words are missing and preserve the chapter fallback
  for ambiguous replacements and splits.
- Keep the current desktop reading position when closing a dossier whose
  originating paragraph has moved offscreen.

- Report the managed listener's package version from the owned process at
  readiness. Include its port in the restart hint for version mismatches.
- Apply the same port limits in service control, installation diagnostics and
  MCP. Report invalid environment values without echoing their contents.

- Recover quoted notes from malformed legacy work-marker comments when the
  original writer layout identifies the note unambiguously.

- Preserve quoted work-marker notes across save and reload, keep existing
  literal entity text readable, and preserve manuscript line endings when
  adding, updating or resolving markers.
- Check desktop build flags without depending on their order and initialize
  the log-rotation fixture before opening its Windows append-only handle.

- Publish project backups and restores with owner-only root permissions on Unix,
  reject restore destinations inside the bundle, and avoid rereading the staged
  backup to enforce its final size limit.
- Mark the primary content of exported companion sites as an HTML main landmark
  and declare the dimensions of retained images in curated exports.
- Keep guide walkthrough captions readable as they fade out and refresh the
  published clips.
- Share integer-PCM WAV validation (including partial-frame rejection) across
  workers, cache, providers and assembly, and isolate FFmpeg tempo conversion
  to a fresh output file so a previous segment cannot replace a missing one.
- Reject stale or mismatched draft directions during preview, verify segment
  cache reads with bounded checksummed I/O, and re-check shared native workers
  on a mid-render cache miss so eviction preserves existing output.
- Classify FFmpeg and local ZONOS3 timeouts as `error=timeout` in speech
  diagnostics and distinguish ZONOS3 worker startup timeouts from per-segment
  response timeouts.
- Exclude reserved private directories and credential files from local Pages
  staging, including inside approved public subtrees.
- Keep the home navigation, language picker and blog index within the page at
  narrow widths and enlarged text sizes. Let homepage titles wrap naturally.
- Keep delayed editor requests from taking over a newer workspace or focus
  choice. Preserve the cursor across an unchanged return to Write and complete
  pending saves before leaving. Include draft edits in the comparison dialog
  in the desktop close guard.
- Keep unsaved voice profile edits open when applying a reviewed audio settings
  upgrade. Bind the upgrade review to the manuscript open in the app.
- Show the selected speech worker's availability and setup link beside the
  rendering controls.
- Bind reading-site exports to the exact project-configuration bytes and file
  identity used for rendering, and allow canonical temporary-directory aliases
  while still rejecting symlink targets and protected project destinations.
- Ignore relative `XDG_DATA_HOME` and `XDG_CACHE_HOME` values consistently with
  the other XDG directories instead of creating working-directory-dependent
  backup or speech-cache paths.
- Publish smoke-install reports through an atomic sibling-file replacement and
  reject symlink or non-regular report destinations without overwriting their
  targets.
- Show the Zotero Local Bridge as available when the desktop runtime reports a
  ready or connected local API, matching the existing Zotero status contract.

[Unreleased]: https://github.com/mfahsold/lixity/compare/v0.9.8...HEAD
[0.9.8]: https://github.com/mfahsold/lixity/compare/v0.9.6...v0.9.8
[0.9.6]: https://github.com/mfahsold/lixity/compare/v0.9.5...v0.9.6
[0.9.5]: https://github.com/mfahsold/lixity/compare/v0.9.4...v0.9.5
[0.9.4]: https://github.com/mfahsold/lixity/compare/v0.9.3...v0.9.4
