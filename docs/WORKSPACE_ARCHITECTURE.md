# Workspace presentation architecture

Reader, annotation, interaction and component contracts for live and exported workspaces.

[Architecture overview](ARCHITECTURE.md)

## Visual consistency and evidence

The local dashboard, reading exports and Pages share `ui/assets/design-tokens.css`.
Components use its heading, body, metadata, reading measure and spacing roles.
Fields and secondary actions use distinct boundaries, with shared surface and
elevation tokens for panels, tables and dialogs in both themes.
The manuscript reader can override its own font and leading. Authored Markdown
notices and modal shadows resolve through the selected color scheme, including
the system setting. Heatmap
text selects contrast from cell luminance. Native controls, visible boundaries,
focus outlines and non-color cues support navigation. [WCAG contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html),
[target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)
and [text-spacing overrides](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html)
inform the checks. The shared defaults define the product's presentation.
Exact tokens and dimensions belong to CSS and executable checks rather than a
second prose specification.

**Since v0.7.3:** prose heading roles cover all six Markdown
levels; subordinate headings do not fall through to small browser defaults.
Fenced code inherits its block's size instead of compounding inline-code scaling.
Shared controls inherit the interface font; canvas labels resolve the same UI and
technical font tokens through the existing style probe. Serif manuscript text,
system interface text and monospace technical notation remain distinct roles.
[Fluent typography guidance](https://fluent2.microsoft.design/typography) informs
this role-based hierarchy. [Wallace et al. (2022)](https://research.adobe.com/publication/towards-individuated-reading-experiences-different-fonts-increase-reading-speed-for-different-individuals/)
found individual differences in font-related reading performance; that does not
establish one best font or a reading-speed benefit for Lixity.

The manuscript is the primary workspace. Analysis supports passage selection
and interpretation; retained evidence and authored dossiers provide context.
These are connected views over the same project, not independent products.

**Since v0.7.2:** interactive dashboards use a fixed project sidebar
on wide screens, with manuscript/analysis first, research second and settings
third. Narrow screens keep a horizontal switcher. Tab orientation and keyboard
navigation change together; the sidebar scrolls independently if its controls
exceed the viewport. Plain exported reports retain their document layout.
Both presentations use the same renderer, labels, data and action handlers.
The desktop navigation uses the shared `ctl` toggle. Companion reading applies a
temporary collapse override only in the analysis view; closing restores the manual
choice. Responsive changes keep the mobile switcher available. Exact manuscript
return actions reuse the existing paragraph navigation and the same anchor matcher
as inline association marks, with a current project/source context check on click.

**Since v0.7.3:** the native shell renders the product row,
primary destinations, project identity, project actions and secondary version/
license information in that DOM order. Navigation no longer depends on runtime
reparenting. App chrome uses interface typography; exported document headers keep
their existing presentation. The shared collapse owner hides project context and
actions while retaining product identity and all three destinations.

## Annotation semantics and visual identity

**Since v0.7.6:** [the central product vocabulary](LOCALIZATION.md#product-vocabulary-and-ownership)
distinguishes counted observations, interpretations, actions and saved state.
The existing resource packs own labels; each resolved key has one definition.
Presentation names describe actual measurements and effects while public
numeric identifiers remain language-neutral. The localization contract also
defines action/category distinctions, German voice and the native language
setting's existing analysis/interface coupling.

The [claim ladder](LOCALIZATION.md#evidence-levels-for-analysis-claims) adds
explicit evidence levels and an author-intent role. In the scene panel, the
analysis engine supplies recognized quotation counts, sentence lengths and
within-scene comparisons. The renderer labels the evidence and its scope.
The two measurement tracks share the order of the manuscript. A separate
detail shows the quote-block length classes and their thresholds. Review
questions and author-entered hypotheses sit in the intent role. They use
ordinary interaction feedback and a neutral surface, distinct from measured
directions and magnitudes. [Method cards and rationale](METHODS.md#scene-evidence-and-dramaturgical-rehearsal)

**Since v0.7.6:** manuscript annotations distinguish the assertion
being made, using pattern, position and a visible label as well as color. This
is the central design contract; exact token values and dimensions remain in CSS.

| Layer | Meaning and visual role | Existing owner |
| --- | --- | --- |
| Counted text | Violet solid underlines and a light wash identify mapped words, sentences or patterns counted by the selected metric. The inspected span uses a stronger wash and underline. Sensory cues enable these marks on first selection and preserve an explicit On or Off choice. | `analysis-evidence.js` and native CSS Highlight ranges |
| Paragraph comparison | Blue/orange direction and raw-value markers compare a paragraph with its chapter reference; notable paragraphs have a subtle edge wash. A difference is not a quality verdict. | Shared paragraph profiles, `dashboard.js` and reader CSS |
| Saved research | Neutral dotted inline borders identify exact saved quotation associations. A book icon and localized Research/count label open their context. Neither count nor line pattern establishes truth, confidence or statistical significance. | `research.manuscript`, `manuscript-links.js` and its stylesheet |
| Search | The active query's background mark identifies literal matches. It can coexist with a research border or native analysis highlight. | `interactions.js` text renderer |
| Work markers | Explicit author notes and tasks remain authored actions. A diagnostic never creates one automatically. | Existing marker API and controls |
| Author intent | Explicit author cards record why an information beat is placed at a point in the manuscript. The interface labels the authorship and the review state in text. | Scene panel and project-local rehearsal state |

The same measurement semantics apply in the native workspace and read-only
review website. Rehearsal state belongs to the editable workspace. Curated
reader/companion publications expose only their selected content.

The rehearsal keeps an experimental card order in memory. Saving an intent or
its order requires an explicit action. A saved order describes one hypothesis
about disclosure and leaves measurement rows in manuscript order. The server
checks source, analysis and author-state identities before updates. Changed
evidence leaves a saved card available with a visible review state. A reviewer
selects the current scene again before confirming the card. Measurements,
authored rehearsal state and the source manuscript have separate storage and
write paths. [Character knowledge proposal](research/KNOWLEDGE_HORIZON_RFC.md)

Research uses neutral foreground/surface/line tokens. Its icon is decorative;
the visible localized label supplies the accessible meaning. The selected
research context tab retains a navigation underline and surface, rather than
borrowing the quantitative comparison scale. Dotted borders remain distinct from
solid counted-text underlines in forced colors. Global focus/hover/selected
feedback keeps its interaction role and does not become a new analytical result.

The architecture keeps one source document and separate projections. The research
owner resolves persisted codepoint anchors with project/source/version guards;
`renderParagraphText` composes their DOM marks with search matches and preserves
native selection. Analysis owns derived, verified UTF-16 ranges through CSS
Highlights. It must invalidate those ranges after DOM-mark changes rather than
replace research markup, count DOM decoration or infer source identity from a
color. Opening either context neither retains new source bytes nor writes records.
Pointer evidence cards anchor beside the hovered words on their actual rendered
line, rather than at the start of a potentially long sentence. The initial
horizontal pointer offset remains stable while reading; moving to another line
of the same span reanchors the card. Explicit next/previous navigation returns
to the selected range anchor, independently of the old pointer position.

The existing Markdown counting projection applies NFC before linguistic matching.
`text_normalization.counting_view` supplies conservative inverse codepoint ranges
for literal evidence without normalizing display text or manuscript bytes. The
NFC identity path needs no offset table; changed canonical clusters map only at
complete boundaries. Ambiguous cuts keep the measured count and report incomplete
mapping. Original paragraph hashes, line anchors and research quotation identities
remain authoritative. This is not a parallel parser or a full grapheme segmenter.

`tense.TenseMatcher` is the shared lexical cue owner for corpus measurement
units and paragraph profiling. Default finite-form precedence resolves a curated
present-only form against a productive past guess; explicit pattern overrides
keep independent matching. This owner does not perform a full grammatical parse.
Its bounded German construction pass owns recognized auxiliary/participle spans
before counting remaining lexical cues. Positive and ambiguous candidates stay
distinct internally; inventory absence must not imply grammatical certainty.
The same result feeds corpus units, paragraph profiles and native review.
The project-local review policy includes a semantic identity so a counting-rule
change invalidates saved decisions even when source and configuration are equal.

Each measurement explanation must identify the metric, unit, granularity,
comparison reference and availability/support. The paragraph-layer selection and
chapter metric dialog currently have separate view owners; their values and
standardizations must not be treated as interchangeable. A future consolidated
selector, distribution/trend strip or redesigned measurement dialog must reuse
those measured projections and the existing workbench/return owners. Those
specific presentation changes remain design proposals, not shipped controls or
a new analysis engine. See [reader usage](WORKSPACE.md#reading-paragraphs) and
[automation hooks](AGENTS.md#34-dashboard-interaction-contract-for-embedding-and-ui-automation).

The lightweight cue engine remains the default. Since v0.7.6, optional installed
grammatical models provide a separate explicit measurement mode. The
[shared backend](ARCHITECTURE.md#shared-grammatical-tense-backend) exposes model/language/version
and policy identity, preserves exact source-offset mappings and keeps grammatical
predictions distinct from observed word-pattern evidence. Opening an analysis
view never downloads a model or invokes remote manuscript processing. See
[language validation](LOCALIZATION.md#direction-for-deeper-grammatical-analysis).

## Shared manuscript reader

**Since v0.7.2:** `ui/manuscript_reader.py` emits the shared command
surface. The interactive manuscript stays continuous while an **Analysis** toggle
exposes diagnostic presentation in place. Turning the layer on does not open a
dock or apply the navigation-collapse override. Its absolute gutter marker does
not consume prose width or change line wrapping. The constant accessible name,
pressed state, switch indicator and visible On/Off text distinguish that choice
from the active context tool; the state label reserves enough width for either
localized value. Dense comparisons use an overview with a return to the preserved
passage and prior overlay choice. There is one
canonical manuscript DOM; changing tools or analysis visibility does not replace
its source text or create a hidden duplicate reading tree. Loaded-project chrome
uses a class emitted by the renderer; it does not use a body-level `:has` query
over the mutable prose tree, which would broaden annotation/style invalidation.
Project identity remains visible in the workspace shell independently of authored
document headings. Reading hides the analysis overview's navigation and releases
its reserved column; the overview retains its own destinations. The original
source heading stays intact. The existing workbench owner controls this state;
no prose observer or second navigation state is introduced.

Exact analysis evidence in v0.7.3 is a separate optional projection, collected
inside the existing paragraph-profile pass. `ParagraphMatcher` owns the same
resolved counters used for profiles and literal evidence; the UI does not run a
parallel linguistic detector. `DocumentAnalysis.evidence` is not part of default
analysis/profile JSON. The renderer appends its paragraph-identity envelope to
existing lazy paragraph data. Native CSS Highlight ranges preserve the prose DOM;
a single Preact leaf owns the explanation card. Only visible paragraph generations
are prepared, with explicit codepoint-to-UTF-16 conversion and hash validation.
Search/research mark changes invalidate derived ranges, not source identities.
Analysis visibility, metric changes and workspace changes cancel stale cards and
marks. Unsupported or unprovable mappings remain explicit unavailable states.
Tense evidence extends the same optional envelope without adding
measurement layers or paragraph JSON fields. `TenseMatcher.spans` and `count`
share effective cue selection; the existing normalization mapper retains exact
display offsets. The backend names mixed, switched or combined triggers. The
passage inspector shows verified cue buttons before collapsed counts and help;
the existing evidence owner verifies and reveals their ranges independently of
the selected measurement. It never repeats a tense detector in JavaScript.
Since v0.7.4, the paragraph menu opens one existing passage inspector. Its
measurement action captures the source point and uses the evidence owner; its
research action delegates to the existing explicit passage association reader.
An identical accepted manuscript-review report in the same source/project
context retains its list nodes, preserving native dialog focus-return targets.
A changed report or list filter still renders; errors clear the accepted report.
The presentation keeps computed counts and authored research separate without
a new context state or transport contract. The dashboard prepares the paragraph
comparison score and scale position together. The floating card renders that
position and the native counts. If the position is missing, the card shows the
comparison label and score without a scale.

The reader's directly visible controls share one metric selector and independent
switches for underlining counted passages and marking differing paragraphs. A
single projection of the active filters drives the deviation count, arrow targets
and empty state. Explicit passage actions restore the confirmed source position
and clear a filter that blocks their destination. Tense cues use the same evidence
owner and stay independent of the selected measurement. Passage details and the
chapter measurement dialog show the reason and main action directly. Tooltips
provide optional context.

Browser preferences preserve each choice, including deliberate None and disabled
switches. The desktop bridge sends validated updates to the existing Rust display
preferences store so changes in loopback origin leave the choices usable. First
explicit Analysis On defaults to `asl` only without a saved choice. Explicit
measurement inspection delegates visibility to the workbench owner without
overwriting disabled paint. Missing cryptographic verification remains distinct
from a mismatching paragraph identity.

The existing paragraph menu snapshots a native pointer caret as a transient
UTF-16 paragraph offset and evidence identity. After normal source verification,
inspection selects the existing counted span containing that point; it does not
run another detector or guess a quotation after reflow. Ellipsis and keyboard
actions without a literal pointer point keep the first-match entry. A transient
opening token cancels superseded requests across the reader's layout wait while
allowing its own position restoration; explicit pointer, wheel, scroll-key and
view/layer changes take precedence.

`manuscript_document.manuscript_blocks` supplies source-ordered semantic blocks
with absolute inclusive line spans, before PDF-specific title suppression and
endnote movement. Its existing `manuscript_sections` adapter retains the strict
PDF inline/TeX contract. `ui.manuscript_document.reader_blocks` joins source blocks
to existing `ParagraphProfile` owners by interval, preserving each original
`p-N`, exact text, hash and source span. One profile can cover several presentation
list items; that profile remains a single owner. Partial overlaps retain uncovered
source lines literally, while overlapping profile owners fail explicitly.

Source-holding API, CLI, native and retained-source render paths pass the optional
presentation to the same dashboard renderer. Profile-only callers retain their
existing fallback. Preface, empty chapters, supported headings/quotes/code/dividers/
notes and the analysis-excluded appendix remain readable without acquiring
statistical coverage. Unprofiled blocks have no invented values or claim-writing
actions. Pipe tables and unsupported inline syntax stay literal; HTML/TeX-looking
text is escaped, and manuscript images are not fetched automatically. In
particular, rich link/footnote normalization cannot change the existing exact
paragraph-text quotation contract. This is a bounded source presentation, not
a new editor, general Markdown engine or analysis JSON schema.

The reader uses native buttons, selects and disclosures with shared `ctl` styles
and the seven-language label pack. Size, width, spacing and split preferences live
in browser storage; denied or malformed storage falls back to usable defaults.
Focus mode is reversible and temporary. Layout changes capture the first visible
source block and restore its viewport position after reflow where possible, rather
than persisting a second text offset or editing manuscript content.

Paragraph ellipsis, pointer context menus and keyboard context-menu shortcuts
share one action builder; valid single-paragraph selection adds a small toolbar.
Marker and claim actions retain existing save, capability and retention guards.
**Paragraph details** reuses the paragraph's measured markup in the closable
context inspector without changing global Analysis. **Explain measurement**
delegates to the evidence owner and can enable Analysis; a saved-research route
uses existing association reads. Tool changes retain each selection, and closing
the dock does not hide manuscript marks. Analysis Off preserves an explicitly
open inspector or dossier. Overview return restores prior visibility and context.
On narrow screens, an explicit tool request stores its own origin and reveals
the stacked dock; close/Escape restores that passage and focus instead of an
unrelated reading anchor. Desktop tools remain adjacent. Menus retain
arrow/Home/End navigation and Escape focus return.
Association refreshes skip unchanged annotation DOM and preserve native selection
endpoints when marks change. Automatic review uses the existing research-status
read before requesting archive records; context-bound pending reads are coalesced
and invalidated on project changes.

**Since v0.7.3:** the existing reading thread owns one nearest
dossier departure above an optional manuscript origin. An accepted dossier render
provides its project/research context, saved revision and a current-render guard;
departure captures the requesting control, tab and scroll ancestors. Return
restores that existing DOM and exact offsets after display work settles. It does
not repin records or reload a dossier. Replaced roots and changed contexts
invalidate the return. The same control moves from the desktop sidebar into the
mobile page flow; its observed height offsets other sticky controls.

Reader layout restoration has one revision-guarded owner for tool changes. Until
the opening frame commits, later arrangements reuse the stable reading anchor;
once it commits, deliberate scrolling becomes the next origin. Reading settings
observe their native disclosure state before rendering so initial placement does
not depend on the later native `toggle` event.

**Since v0.7.3:** the existing dock measures its available
desktop scrollport against the viewport, sticky return thread and containing
grid's lower boundary. Dossier return settles this geometry at the restored
document position before restoring inner scroll offsets, avoiding premature
clamping. Temporary overview/focus suspension preserves accepted or stale/retry
presentation; expired asynchronous reads cannot revive it.

Reading feedback does not own layout or navigation. Persistent Analysis/local
Values gutters use separate paint from the temporary arrival cue; its expiry
does not reset the persistent marker's opacity. Prose avoids a second arrival
outline. Interrupted context reveals continue from rendered opacity. The Analysis
toggle's local selected-state recipe preserves text contrast during transitions;
reduced motion retains static state and cancels active reveals.

The shared jump helper reveals a real destination, accounts for sticky controls
in its own scroll area and accepts start, center or nearest alignment. Arrival
feedback observes the destination and its scrolling ancestors until stable;
new jumps cancel pending and visible obsolete cues. Manual wheel, touch and scroll-key input interrupts a pending jump. Leaving its
workspace view or enabling reduced motion during a smooth jump also stops it at
the current position. Exact context restoration observes the restored position
without realigning it. Distant manuscript targets use an instant jump because
offscreen chapter height estimates can shift during a long animation. A single
realignment after layout restores clearance when the first jump lands off target.
Reduced-motion navigation uses instant scrolling even
when a scroll container requests smooth behavior in CSS. Command palette
keyboard selection keeps the active option in view with an instant reveal. [W3C C43](https://www.w3.org/WAI/WCAG22/Techniques/css/C43)
and [focus-obscuration guidance](https://www.w3.org/WAI/WCAG22/Techniques/failures/F110.html)
inform clearance checks, including short viewports and wrapped controls.

Workspace changes remember their existing `#view-…` fragment through
`replaceState`, without adding history entries. Fragment-driven navigation keeps
its more precise destination. The hash handler ignores events
whose destination no longer matches the current URL, so an older queued passage
jump cannot reverse a newer view choice. A later genuine fragment still navigates.

Action explanations reuse `tooltips.js`, localized label packs and native
controls. `LixityComponents.setControlLabel` keeps the accessible name and
`data-help` synchronized on icon controls, including changing playback states.
It clears the native `title` so one control has one tooltip. Use visible field
help for prerequisites, capability limits and blocked actions. The tooltip
suppresses help that repeats a visible action label or an equivalent visible
note linked through `aria-describedby`, while retaining distinct explanations
and shortcuts. Its accessible description preserves existing description links
and adds only new copy. Detailed methods belong in disclosures and the existing
command reference. German help avoids direct address. All seven locales retain
the same meaning and placeholders.
CLI help leads with purpose, default read/preview behavior and write flags, then
one example. It must state partial-success boundaries for multi-link acceptance.
Storage help describes retained data, not an unconditional historical format
upgrade. Future capabilities remain explicitly labelled as unimplemented in
architecture documentation, not offered as available actions.

**Since v0.7.6:** mouse hints use a 600 ms first dwell, an 80 ms
neighbor transition and a 1,000 ms warm window. These are interaction choices,
not research-derived thresholds. One pending owner cancels on departure, scroll,
activation, Escape, view changes or window blur; hovering the visible hint keeps
it readable. Keyboard focus and explicit touch help remain immediate. A hint
groups the existing control name, explanation and declared `aria-keyshortcuts`;
the visual heading is excluded from its accessible description to avoid repeating
the control name. No new copy registry or tooltip dependency is introduced.
The tooltip does not contain actions or take focus. Actual shortcut bindings also have a visible
reference under Reading settings. Important workflow information stays in labels,
state and empty-state actions. Pointer-triggered hints use the dwell point with
a 12 px cursor offset on both axes, clamped to
the viewport and scrollport. Their initial pointer offset stays stable while
reading. Focus/touch hints clear the complete owning toolbar, including wrapped
adjacent controls; a mouse handoff reanchors an already visible focus hint.
Action activation dismisses help until fresh
pointer/focus intent; vendor-owned PhotoSwipe controls retain their own titles
and keyboard behavior. The [WAI-ARIA tooltip pattern](https://www.w3.org/WAI/ARIA/apg/patterns/tooltip/)
and [WCAG hover/focus guidance](https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus)
inform dismissibility, hover persistence and accessible descriptions. These are
targeted checks, not a claim of application-wide accessibility conformance.

[Adobe Spectrum's tooltip guidance](https://spectrum.adobe.com/web/swc/components/tooltip)
informs dwell, warmup/cooldown and concise non-interactive hints.
[Photoshop's tooltip documentation](https://helpx.adobe.com/photoshop/desktop/get-started/set-up-toolbars-panels/show-or-hide-tool-tips.html)
distinguishes tool identification from richer demonstrations. Longer task help
remains in explicit reader guidance and measurement inspection, rather than an
interactive tooltip. Grossman and Fitzmaurice's
[ToolClips study (CHI 2010)](https://www.research.autodesk.com/app/uploads/2023/03/toolclips-an-investigation-of.pdf_recbnW20cbxDanglq.pdf)
supports investigating contextual, segmented learning assistance; its tested
video tasks do not establish a benefit for Lixity, justify automatic video or
replace a comprehension study. Adobe's guidance is a design reference, not
independent experimental validation of this implementation.

Nielsen Norman Group's [tooltip guidelines](https://www.nngroup.com/articles/tooltip-guidelines/)
and [contextual onboarding guidance](https://www.nngroup.com/articles/onboarding-tutorials/)
inform the content boundary: short supplemental hints at the control, task
guidance at the relevant step, and required information visible without help.
Clear labels and visible state remain the first remedy for confusing controls.

The companion's desktop `separator` supports pointer dragging and keyboard
adjustment over a bounded manuscript-width share. The split is a local display
preference, hidden when readers stack on narrow screens. Images, geographic maps
and style-space retain their existing PhotoSwipe, Leaflet and canvas interactions;
manuscript dragging continues to select text. The reader does not create a
free-panning manuscript canvas or a manuscript editor.

Passages and visuals precede detailed measurements. Dialogs, comparison frames
and reader/research panels use the shared separator inset. Reader and companion
stylesheets own their composition, with distinct boundaries for warnings, fields,
selection and dialogs.

The interactive analysis overview opens on `analysis-measurements`. Its four
choices show one active report with a matching pressed state. The suggested
passage belongs to the measurements view, where method help, readability,
vocabulary and style details use native disclosures. Standalone reports start
with visible measurements and registry-backed section links. Disclosures retain
their state while a report stays mounted. The shared `scrollAndFlash` helper
reveals ancestors before measuring the target. The overview header uses the
reader's sticky clearance and returns to normal flow at short viewport heights.
Bounded tables support keyboard scrolling. Wide comparisons keep the chapter,
character or scene label visible during horizontal scrolling.

These presentation changes keep quotation measurements in manuscript order,
including measured zeros, and label pacing ASL units, bar scaling and the existing
ending-cue heuristic. The chapter matrix renders `0` for an available comparison with
no cutoff crossings and `–` for unavailable comparisons. Its `ChapterProfile`
values still cover profiled body paragraphs/lists; fingerprint measurements use
`CorpusMetrics`, which also includes blockquotes. The new coverage note explains
that existing difference without changing analysis coverage, scores or public JSON contracts.
Section tracking ignores hidden targets and handles the final section at the
page boundary. A scene-table drill focuses its revealed measurement region.
Overview-to-manuscript drills transfer focus when their overview source becomes
hidden; preserved passage/context returns retain their established owner.

Diagram frames follow content width within the reader, and
wide diagrams retain their label scale in a scrollable viewport. Style-space
navigation groups paired actions at responsive widths. Pages uses the shared
tokens and stylesheet, with direct demo and installation entry points and
screenshots of the same native components rather than a parallel product UI.

The public landing page demonstrates the product and routes to the demo or
installation. README owns purpose, first commands and the documentation/repository
map. The [workspace](WORKSPACE.md), [CLI](USAGE.md), [audio](AUDIO.md) and
[research](research/USAGE.md) manuals own operating instructions; illustrated
guides introduce tasks and references own detailed contracts. The
demo retains the native workspace with a compact return link, rather than a
second site navigation inside the application. Screenshot framing follows real
viewports or complete task boundaries; camera helpers do not override native
dialog scrolling or hide content to make an image fit.

The shell groups New/Open, guidance and PDF export in one native **Project
actions** disclosure. It starts closed with a loaded manuscript and open in an
empty workspace, while the three destinations remain directly available.
Disclosure visibility stays in the DOM; backend project state and capabilities
remain separate. Modal openers stay visible behind their dialog for focus return.

Native `details` elements own research composer visibility. Their field DOM stays
mounted across collapse and tab switches, preserving in-memory drafts without
introducing another state store. Shared disclosure helpers reveal ancestors for
contextual navigation and collapse the innermost level with focus restoration.
The companion delegates nested disclosure Escape handling before closing itself.
The shared component stylesheet also supplies disclosure affordances to Pages;
reduced-motion preferences disable arrow transitions. Catalogue previews derive
plain text using the existing safe renderer, without changing API contracts.

Pages builds its demo from the reviewed checkout and labels the published package
version separately. A managed service restart loads installed package changes.
Parity checks compare relevant asset bytes because unreleased builds can share a
version string. [Installation and rollout](INSTALLATION.md)

Desktop/mobile rendering, keyboard focus, text-spacing overrides, reduced motion
and both themes are checked with synthetic content. Automated checks and the
selected contrast audits do not constitute a complete accessibility certification
or replace testing with readers and assistive technologies.

## Interaction ownership and evidence

`workspace-state.js` owns the small display transition state exposed internally
as `LixityWorkbench`: workspace, document/overview, analysis visibility, active
context tool, focus arrangement and transient ownership. `project-ui.js`,
`manuscript-reader.js` and `workspace-reader.js` adapt those transitions to existing
DOM and navigation hooks. Domain records, pending saves, revision guards and
native disclosure fields keep their established owners. Preact mounts research
subtrees; it does not remount the manuscript or all form drafts.

Analysis visibility is independent of a selected dossier and never implicitly
selects an analysis dock. Overview entry suspends the dock and retains document
context and the prior analysis visibility; returning restores that choice, the
eligible tool and passage. Focus temporarily suppresses surrounding chrome; requesting another tool
restores that arrangement before applying the new intent. Workspace changes
close temporary menus/settings and suspend manuscript tools, so dormant views do
not consume the active workspace's keys or restore focus. Browser appearance
preferences are separate from ephemeral, project-bound passage/relation context.

**Since v0.7.6:** chapter and passage jumps retire the previous
passage context before aligning the new destination. Reading another paragraph,
or deliberately scrolling the manuscript beyond the inspected passage, closes
that context; scrolling within a dossier or inspector retains it. Tool switching
uses the last explicitly requested passage, including when the previous tool
cached another paragraph. Reading marks expose a labelled **Tense pattern · review**
action that opens its heuristic explanation independently of the measurement
layer. These signals invite contextual review; they do not diagnose an error.

The research backend projects the paragraph context from the same verified
snapshot as manuscript review. Native HTTP and the offline exporter share this
projection: current/pinned record summaries, exact quotation associations,
dossier groups and current dossier decisions. The browser validates the transport
against the displayed source and renders it; it does not fetch separate record
versions or reconstruct the dossier graph to populate this tool. Explicit record
viewers still load their own full records. Missing projections remain unavailable,
and sparse absence in a valid projection means no exact associations. Library
callers opt in with `include_context=True`; default review/CLI contracts stay
unchanged. No retained source, revision, pin or manuscript byte is rewritten.

`workspace-motion.js` consumes committed display state; it does not own visibility,
navigation, focus or data. Optional native opacity feedback covers at most eight
modestly sized visible elements, and a gutter marker identifies a passage return.
The reader is never cloned or snapshotted for a transition; neither prose/root
transforms nor grid/width animations are used. Semantic changes are immediate.
Feedback is enabled only without a reduced-motion preference; a live preference
change cancels running native effects and layer feedback while retaining the
static return marker. The preference handling is informed by W3C's
[Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html)
and [C39 reduced-motion technique](https://www.w3.org/WAI/WCAG22/Techniques/css/C39).

Research tab buttons and panels have explicit IDs, `aria-controls` and
`aria-labelledby`; the existing manual keyboard tab behavior remains shared.
Overflow controls reveal narrow-screen destinations without activating a view.
Research card overviews prioritize visual scannability: cards present a
bounded excerpt (two-line clamp) and limit initial dossier section links
(up to 4 items) with a collapsible disclosure (`+N more…` / `+N weitere…`)
for remaining sections, preventing unbounded vertical expansion on extensive
editorial dossiers while preserving direct deep-link navigation.
Mermaid retains its lazy visible-context renderer, with a visible localized
pending status as well as `aria-busy`; success/failure removes that pending state.

The following evidence informs interaction design; it does not establish an
optimal Lixity layout:

- [Sellen, Kurtenbach and Buxton (1992)](https://www.billbuxton.com/ModeErrorsHCI.pdf)
  studied mode feedback in restricted editor tasks. The transferable concern is
  visible state and predictable input, rather than a universal ban on modes.
- [McGrenere, Baecker and Booth (2002)](https://www.cs.ubc.ca/~joanna/papers/CHI2002_McGrenere.pdf)
  evaluated user-controlled simplification with 20 Word users. Simpler defaults
  need an accessible path to the full capability; customization has costs too.
- [Iqbal and Horvitz (2007)](https://www.erichorvitz.com/CHI_2007_Iqbal_Horvitz.pdf)
  observed task interruption and resumption. Preserving a passage, selection and
  return route is a design inference; their timings are not Lixity switching costs.
- [Heer and Robertson (2007)](https://idl.cs.washington.edu/files/2007-AnimatedTransitions-InfoVis.pdf)
  evaluated chart transitions, including unfavorable staging tradeoffs. Motion
  can explain continuity; it does not justify animating every panel or a fixed
  universal duration.
- [Apple's context-menu guidance](https://developer.apple.com/design/human-interface-guidelines/context-menus)
  treats contextual commands as additional access routes. Core operations need
  discoverable controls without relying on right-click or hover.
- [Scarr, Cockburn and Gutwin's spatial-memory review](https://hci.usask.ca/wp-content/cache/mendeley-file-cache/1723ad47-9012-384f-885d-e1c35c62d2ec.pdf)
  explains how stable control locations support learned retrieval. For Lixity,
  predictable navigation and return controls are a design inference; rearranging
  commands by recent use would need separate evidence.
- [GNOME's header-bar guidance](https://developer.gnome.org/hig/patterns/containers/header-bars.html)
  groups a few relevant commands through placement and spacing, while
  [Fluent's button guidance](https://fluent2.microsoft.design/components/web/react/core/button/usage)
  distinguishes primary from minor actions. These inform control hierarchy,
  rather than requiring a platform framework or an icon-only interface.
  [NN/G's signifier experiment](https://www.nngroup.com/articles/flat-ui-less-attention-cause-uncertainty/)
  found greater effort with weak clickability cues in targeted web-page tasks.
  Quiet styling must retain recognizable controls, labels and focus feedback;
  the study does not establish an optimal Lixity button style or performance gain.
- [Fluent's drawer guidance](https://fluent2.microsoft.design/components/web/react/core/drawer/usage)
  distinguishes adjacent context from intrusive overlays. Dense comparisons may
  need more space than a narrow inspector. [Carbon's color roles](https://www.carbondesignsystem.com/building-blocks/foundations/color/tokens)
  distinguish surfaces, selected states and semantic feedback; color must also
  have a [non-color cue](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html).

Display preferences belong to the browser, not an additional server session
store. Selected-context tokens bind source/root/configuration; they establish
neither freshness nor authentication. Source digests, archive snapshots and
reviewed revisions provide separate checks. An exposed tool cannot bypass those
checks, and closing a view does not undo an already committed domain operation.

The canonical paragraph text and Unicode offsets remain authoritative for saved
research anchors. The richer source presentation joins different PDF/analysis
block boundaries explicitly by source intervals, never by text equality or list
position. UI work alone does not authorize an anchor migration, a new analytical
scope, automatic retention, or manuscript edits. Designs and local audit evidence
under review remain outside maintained product documentation.

Pages publishes `sitemap.xml` containing the canonical landing page and HTML
guides. Submit its public URL in Google Search Console; a sitemap aids discovery
but does not guarantee indexing. The project-path `robots.txt` is a policy
template, not the effective host-root crawler policy. Keep sitemap entries in
step with the HTML publication boundary and use real modification dates.

Optional mutation controls need a separate project server. The engine alone
does not start an HTTP service or send documents.
Shared `BookLayoutConfig` geometry and `inline_markdown_to_html` fragments remain
available to existing book adapters; they do not publish a book. Project author
and contact fields are explicit, with no personal contact default. The fragment
helper escapes attribute values and accepts HTTP(S), mailto, relative and fragment
links; executable schemes stay inert.
Server adapters must validate origins, hosts, request sizes and payloads,
restrict file/action access, and handle their own session lifecycle.

Since 2.0.0, `nda.py` is a pure five-field document generator.
`nda_templates.py` contains friendly text models in seven languages. The server
resolves the project language or an explicit document override, substitutes
literal values in the model or a confined UTF-8 template, and returns PDF/text
bytes. The browser previews inert text and downloads a Blob. The generator
has no recipient registry and creates no server files. Reviewed/signed documents
remain under the user's own storage policy.

Browser debug selection uses an explicit saved `1`/`0` before
window/server defaults. The server's response mixin supplies the shared UTC
writer for controlled request routes and error status. This separates a browser's
diagnostic preference from the server process's logging setting.

Project and research interface labels use the same language-profile resources
as the analysis dashboard. Python escapes the localized label dictionary into
an HTML attribute; JavaScript renders records as escaped text and applies
locale labels without changing stored identifiers or numerical results.
Seven interface languages do not imply equal linguistic validation: English
and German currently have the deepest coverage. Shared statistical routines
operate on language-dependent heuristic inputs.

## Component vocabulary and markup rules

`ui.components` and `assets/components.css` own shared panels, controls, fields,
status messages, badges and layout primitives. Views reuse them and the stable
[data hooks](AGENTS.md#34-dashboard-interaction-contract-for-embedding-and-ui-automation).
Visible strings come from the seven-language packs; mathematical identifiers stay
language-neutral. Prefer native elements and one primary action per form.

Local view tabs (style views, research, term comparison and dialogs) share one component recipe:
a selected underline and surface distinguish navigation from primary actions.
Each tablist has an accessible name; project-dialog tabs explicitly name their
panels. The shared keyboard controller keeps one tab stop, follows orientation
and uses manual activation for research views that fetch data. Dialog switching
is scoped to the containing dialog so it cannot reset another editor.

Shared controls retain their geometry across hover and pressed states. Color,
border, shadow and focus feedback identify the action without moving its hit
target underneath a stationary pointer, including after dialog error messages.

Analysis and research measurement cards share their surface, spacing and type
roles. Evidence counts use the same measurement size. Each view retains its
grid, labels, units and comparison semantics. Compact playback and removal
actions use the shared control sizing and focus feedback. Playback speed uses
the existing pressed state. Recording pairs its visible start/stop label and
icon with the shared action color and a static active state. The flagged-passage
list uses the shared table frame and sticky header. Editor comparison text
resolves its prose and technical metadata from the existing typography tokens.

Dialogs, evidence cards, reader settings, context menus and action toasts
share opaque overlay surfaces, borders, rounding and elevation. The evidence
card reuses the dialog heading and keeps its title and close action visible
while its content scrolls. Compact tooltips use the same surface and border
with a smaller shadow. Placement and keyboard behavior stay with each owner.

Native `<dialog>` supplies modality, Escape and focus restoration. The shared
dialog frame keeps the title and close action above a scrolling form, uses
dynamic viewport height, and allows footer actions to wrap. Tabbed forms scroll
in their pane; direct forms scroll in the body. Avoid introducing competing
scroll containers or a custom focus trap. The [WAI dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)
and [WCAG focus visibility](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum)
guide this behavior; targeted tests do not constitute a full accessibility audit.

Field groups, form rows, labels, disabled actions and feedback use the shared
component layer. Disabled buttons do not show enabled hover/pressed feedback.
Labels preserve localized casing. Research catalogues use separated rows within
their enclosing panel; nested evidence and detail surfaces retain their own
boundaries. Keep these view-specific layouts in `dashboard.css`.

Passage navigation shares one toolbar component and the reader's existing
scroll clearance. Updating the position and text preserves the focused
control. The analysis pipeline supplies counts and verified source positions.
The browser checks the rendered passage before highlighting it.

Inline styles are reserved for measured/dynamic values. Layout and responsive
stacking belong in shared CSS; `tests/test_inline_styles.py` checks forbidden
spacing/typography patterns. New panels must remain usable at 320 px.

## Design system: one scale, one control language

CSS bundles in token → component → view order. The shared token and component
owners above apply to Pages and the dashboard; browser checks sample token use,
focus, contrast and text spacing.

## Stateful panels

The Python renderer feeds both the live workspace and standalone exports.
Stateful research lists use vendored Preact/HTM through `LixityComponents`;
`vendor/README.md` owns the update procedure. Components own only their mounted
subtree, receive plain data and use shared localization helpers. Unmount before
imperative writes to their hosts; async card content belongs in the list model.
Stable class/data hooks remain part of component output. Domain actions, context
guards and pagination stay in panel scripts. Record keys preserve current details
or invalidate stale card state according to each renderer's refresh contract. Other panels migrate only
when their state requires it; a new component is not a second business-rule layer.

Since v0.7.3, claim evidence models also bind to the accepted archive digest,
project and context token. An identical record key alone is insufficient: links
and source availability can change independently of the claim. Only unchanged
bindings retain a loaded or pending panel; changed or absent bindings invalidate
its owner and reject late reads. Startup obtains the existing versioned claim
catalogue before exposing evidence actions, since the overview omits its digest.
These bindings remain ephemeral presentation state without changing the archive
contract.

<a id="shared-document-orientation-and-metric-presentation-current-main"></a>

## Shared document orientation and metric presentation

**Since v0.7.6:** `research-content.js` owns one dossier reading
presentation. It renders `display_body` when supplied, otherwise the exact saved
`body`, in source order. The exact body remains available for editing and history;
`section_map` is a grouped lookup projection, never a reading source. Repeated headings and
their original levels remain in place. Exact unambiguous section-edit actions
are attached to their authored headings. Record inspection adapts its envelope
to the same reader, gating authoring by capability and keeping exact source
versions. The inspection context does not query current linked claims for an
older record. Prose uses the shared reading measure; maps, media and tables can
use the available document width. Supplemental dossier/global actions follow
the reading content. No project data conversion or compatibility UI is needed
for this presentation change.

The section-navigation helper added in v0.7.3 tracks existing semantic links in
analysis and accepted dossier renderings. One instance per connected host resolves
the actual scroll root, coalesces reads/paint by animation frame and disposes
observers when replaced. It delegates activation, disclosure reveal, sticky
clearance and arrival to the existing interaction owner. Dossier heading IDs
combine render-instance identity and local ordinals; they never replace domain
record IDs or revision pins. Wide dossier containers place the native heading
tree in a persistent right rail; narrow and companion containers keep a compact
disclosure and current-entry link. The tree bounds its own navigation scrolling
without replacing the document scroll owner, route or canonical data. Compact
companion/review folders disable inline-size containment: asynchronous dossier
growth must preserve browser scroll anchoring above the manuscript. The context
dock preserves an
already reached end when its measured available height changes, and preserves
other reading offsets.

Paragraph layers reuse `layer_stats` and the shared descriptive cutoff, with
chapter median/MAD and rounded two-decimal z. The browser adds separate
gutter/value markers, not a whole-prose wash, without rewriting prose nodes or
combining metric colours. Colour, marker
membership, source/value/unit explanation and the opt-in `paragraph-layer/1` CLI
projection use the same comparison. Missing comparison is not zero. Display-only
register/declared-POV controls change heatmap row visibility, preserving the
accepted full-book analysis and existing exemption policy.

**Since v0.7.6:** `ui.heatmap.render_metric_context` projects the
existing 16-feature `StyleFingerprint` into one native chapter measurement
dialog. Heatmap cells, style-reference cutoff-hit counts and all dimension
loadings use the existing activation dispatcher and `metric-context.js`.
Metric switches retain the selected chapter without changing paragraph marks;
only the explicit reading action delegates to `jumpToChapter`, choosing an
applicable paragraph layer or clearing it. Native modality owns Escape and
closing restores trigger focus, while a reading action transfers focus to the
manuscript through its existing navigation owner.

Definitions, units, reference medians, sample counts and z* come from existing
feature/help packs and fingerprint values, not browser recomputation. Dimension
loadings keep their axis/coefficient origin separate from chapter measurements;
switching to another metric removes that caption. Chapter z*, within-chapter
paragraph z and PCA coordinates/loadings are distinct, not interchangeable
scores. The same renderer and bundled controller serve local dashboards and
generated read-only examples, without another data model, endpoint or archive
schema. [Usage](WORKSPACE.md#style-area) owns the interaction and scope comparison.

Decision/dossier review composes exact existing record-version GETs inside the
existing review surface. It retains pending, retry, unavailable and stale states;
request, project/root token, snapshot and record identity prevent late reads from
creating controls for another context. An author acknowledgement remains the
existing explicit guarded mutation. No semantic diff, inferred affected passage,
new archive schema or database authority is introduced.
