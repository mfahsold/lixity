# Lixity CLI and project reference

<a id="lixity--usage--reference"></a>
<a id="lixity-usage-reference"></a>

For a first session, see [Onboarding](ONBOARDING.md). See [Workspace](WORKSPACE.md)
for browser navigation, [Audio](AUDIO.md) for recording, listening and speech,
[Research](research/USAGE.md) for retained sources, citations, dossiers, Zotero,
backups and OCR, and [Automation](AGENTS.md) for JSON and HTTP contracts.

- [Run a first analysis](#quick-start)
- [Explore linguistic questions](#linguistic-text-analysis)
- [Choose a command](#which-command-for-which-question)
- [Read command workflows](#command-reference)
- [Inspect a project](#lixity-project)
- [Review and record a decision](#lixity-analysis-review)
- [Export a dashboard, PDF or website](#lixity-dashboard)
- [Start or inspect the app](#lixity-service)
- [Interpret results](#understanding-the-metrics)
- [Prepare a manuscript](#manuscript-format--how-to-operate-lixity)
- [Configure a project](#configuration-corpusconfig)
- [Use the Python library](#library)
- [Troubleshoot](#troubleshooting)

Examples use `manuscript.md` and `./novel` as placeholders for your own UTF-8
Markdown file and project folder. Analysis and ordinary file exports do not
require a running browser service. Check `lixity --version` and the installed
`--help` to confirm the commands available in your version.

## Installation

The [installation guide](INSTALLATION.md) covers supported systems, isolated
CLI/Python environments, updates, removal and shell completion. Commands here
assume `lixity` is on your `PATH`. For a source checkout, use
[CONTRIBUTING.md](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md).

## Use the installed help

```sh
lixity --help
lixity analyze --help
lixity research --help
lixity research ingest --help
lixity service --help
```

Since 0.8.0, commands are grouped by task. English help lists examples,
prerequisites, outputs and manual links. Audio/export options are grouped by
purpose. Research help states defaults and distinguishes inspection from
retention and other writes. Help needs no project or service and executes no
examples or worker calls. Substitute reviewed paths and IDs in examples.

Use `LIXITY_LANG` for presentation and each command's `--language` for analysis
or speech. `lixity about --json` gives automation metadata. Check installed help
for applicable options and write effects.

## Report language

Reports and CLI messages use English by default; `LIXITY_LANG=de` selects
German presentation. Other presentation languages fall back to English. This
is separate from the manuscript's analysis language: use `--language de`,
for example, or explicit `--language auto` for detection. Weak or ambiguous
evidence selects the generic profile. See [Localization](LOCALIZATION.md) for
coverage and project-supplied report text.

## Quick start

```bash
lixity analyze manuscript.md --language en
lixity analyze --project ./novel --edition en --json
lixity dashboard manuscript.md --language en -o dashboard.html
```

`analyze` prints a terminal report; `dashboard` writes a browsable HTML file.
Both leave the manuscript unchanged. Set the manuscript's actual language;
English is the default and automatic detection requires `--language auto`.

For a German manuscript and German dialogue report on macOS or Linux:

```sh
LIXITY_LANG=de lixity dialogue manuscript.md --language de
```

In PowerShell, set `$env:LIXITY_LANG = 'de'` before running the command.

For a folder containing individual chapter files, pass a file relative to
the project root. Run `characters` on each file or on a single manuscript
with chapter headings for an across-chapter view. Supply the names to count
with `--names Jonas,Anna` or configure them in the project.

```sh
lixity analyze kapitel1.md --project ./novel --language de
lixity characters kapitel1.md --project ./novel --names Jonas,Anna --language de
```

To omit the file, configure a default manuscript and use an explicit root:

```bash
lixity analyze --project ./novel --json -o analysis.json
lixity project --project ./novel
```

Configure the root-local [default manuscript](#default-manuscript) before omitting
the file. Quote paths containing spaces, for example `"drafts/My novel.md"`.
[Choose another command](#which-command-for-which-question) for focused analysis
or a different output.

## Linguistic text analysis

Use Lixity for exploratory, descriptive work on prose: compare sentence lengths
between chapters, inspect vocabulary diversity, or trace a readability result
back to its counts. The same engine serves manuscript revision and linguistic
questions; there is no separate research-only analysis mode.

Choose a question you can check against the actual passages:

| Question | Start with | Keep comparable |
| --- | --- | --- |
| Does sentence rhythm change between sections? | Sentence-length measurements and chapter comparison | Chapter boundaries, punctuation treatment and analysis language |
| Does vocabulary diversity differ between samples? | TTR, HD-D and MTLD, then inspect the counted words | Sample length, genre, edition and tokenization settings |
| Where do particular expressions recur? | Motif patterns and their chapter distribution | Pattern definitions, case handling and the same text projection |

These are descriptive comparisons. For a collection of documents, analyze each
explicitly and retain its identity with the output; do not treat one manuscript's
internal reference as a population norm. The research archive stores evidence
and citations separately and does not automatically add sources to that reference.

1. Define the question and text scope before inspecting the results. Keep a copy
   of the input, its source and edition, and any conversion or cleaning steps.
2. Choose the actual language explicitly. Keep chapter boundaries and settings
   consistent across runs; a different segmentation changes the comparison.
3. Export the measurements and inspect the counted passages in the dashboard.
   An unexpected value is a reason to inspect the text and method.
4. Record the Lixity version, input checksum, configuration and exact command
   alongside the output. Preserve unavailable values and warnings in downstream
   work rather than treating them as zero.

For an English UTF-8 text named `sample.md`:

```sh
lixity --version
lixity about --json > capabilities.json
lixity analyze sample.md --language en --json -o analysis.json
lixity dashboard sample.md --language en -o dashboard.html
```

These commands read the input and create reports; they do not alter the text.
Use `--language de` for German, for example. Browser language does not select an
analysis language. For project work, retain the root-local configuration too.
The [JSON contracts](AGENTS.md#3-json-contracts) describe result envelopes;
[Methods](METHODS.md) defines TTR, HD-D, MTLD, sentence measures and readability.

### Review academic and other structured prose

Work on a separate UTF-8 Markdown copy of the passages you intend to measure.
Give the abstract and body sections explicit `##` headings if they should
appear in section comparisons. Set `appendix_marker` in the selected project's
`lixity.toml` to the first references or appendix heading to exclude that
heading and the material after it. Check the chapter list before interpreting
the results.

Inspect sentence spans with `profile --layer asl --evidence`. Abbreviations
such as `et al.`, single-letter group labels at sentence endings and dates such
as `12. Mai` can affect the reported sentence count. Tables, display equations
and citation keys can contribute tokens to the Markdown prose projection.
Record any removal or conversion before comparing drafts or sharing results.

Pair `lixity diff` with a text comparison when dates, numbers, negation or
references matter. A metrics delta can remain zero when one of these changes.
Review the claims, quantities and qualifications in the actual text before
sharing a revision or an accessible summary.

**Interpretation:** chapter comparisons use this text's internal reference,
not a representative language corpus. Length, genre, segmentation and language
resources affect comparisons. Readability is a model estimate, not a reader
study; lexical diversity is not writing quality. Lexical tense cues are not a
complete grammatical parse. Optional syntax models have separate installation
and interpretation limits. Lixity does not establish authorship, causal effects
or equivalent validation across languages. See [Stability](STABILITY.md) and
[Localization](LOCALIZATION.md) before comparing datasets.

## Which command for which question?

| Question | Command | Key numbers |
| :--- | :--- | :--- |
| How does the manuscript read overall? | [`lixity analyze`](#lixity-analyze) | ASL, CV, TTR, HD-D, MTLD, Flesch, LIX, dialogue, registers |
| How did the manuscript change across snapshots? | [`lixity diff`](#lixity-diff) | word and sentence counts, sentence rhythm, function-word cues and chapter changes |
| Where do heuristic tense markers change or mix? | [`lixity profile`](#lixity-profile) | per paragraph: dominant tense, mix, switch, severity 0–3 |
| How does each chapter differ from this manuscript's reference? | [`lixity style`](#lixity-style) | median/MAD bands, z\*, FDR set, style dimensions |
| How is the dialogue structured? | [`lixity dialogue`](#lixity-dialogue) | turns, turn lengths, turns per 1,000 words, dialogue paragraphs |
| Who appears where — and when not? | [`lixity characters`](#lixity-characters) | mentions, chapters present, span, longest gap |
| Where do scene lengths and endings differ? | [`lixity pacing`](#lixity-pacing) | scenes, scene length, ASL curve, ending-cue count 0–3 |
| How does one scene compare with declared registers or story quarters? | [`lixity scenes`](#scene-registers-and-project-targets) | scene selection, opening transitions, closing hooks (0–3), plateaus, `--arc`, register references, planned scenes |
| I want to inspect scenes on a visual storyboard canvas | [`lixity canvas`](#lixity-canvas) | JSON Canvas 1.0 scenes/chapters with transition, hook and plateau annotations |
| Which tense observations have I reviewed? | [`lixity analysis-review`](#lixity-analysis-review) | current observations and explicitly saved kept/changed/later decisions |
| What repeats itself? | [`lixity motifs`](#lixity-motifs) | motif presence, top content words, repeated n-grams |
| How do word-pattern and quotation/short-sentence cues vary? | [`lixity showing`](#lixity-showing) | standardized signal groups and their difference; not a narrative classification |
| I want to browse the available analysis panels | [`lixity dashboard`](#lixity-dashboard) | self-contained HTML; research and writes require the local app |
| I want a foreground server for development or integration | [`lixity serve`](#lixity-serve) | loopback HTTP server, live settings, manuscript upload, research panel |
| I want to start or manage the installed app | [`lixity service`](#lixity-service) | managed start, stop, restart and status without a source checkout |
| Which installation and service am I using? | [`lixity doctor`](#lixity-doctor) | package versions, module/interpreter location, contracts and owned service status |
| Which files are sources or outputs, and are their locations usable? | [`lixity project --project PATH`](#lixity-project) | read-only roles, existing outputs and bounded structure findings |
| I want to manage and cite research sources | [`lixity research`](#lixity-research) | immutable archives, citations, dossiers, manuscript grounding |
| I want a printable document, report or reading copy | [`lixity pdf`](#lixity-pdf) | neutral/editorial A4, A4 report, A5 book, 30×60 sheet |
| I want a listening copy or a handoff to a speech engine | [`lixity read-aloud`](AUDIO.md#lixity-read-aloud) | plan the saved passage directions, export the planned instructions or render with an optional speech engine |
| I want to share a browsable reading copy | [`lixity export-site`](#lixity-export-site) | static website, optional research and original sources |
| I want a reproducible artifact set | [`lixity build`](#lixity-build) | `exports/`, archive rotation |
| What can the engine do? | [`lixity about --json`](#lixity-about-and-lixity-completion) | languages, features, thresholds, commands |
| What does the installed tool expose? | [`lixity schema`](#lixity-about-and-lixity-completion) | capability metadata, equivalent to `about --json`; not an analysis-result JSON Schema |

## Command reference

The [task table](#which-command-for-which-question) links to command workflows.
See also [grammatical tense](#grammatical-tense) and the [audio manual](AUDIO.md).

### Common options

The installed CLI owns exact arguments, accepted values and defaults:

```bash
lixity --help
lixity style --help
```

Use `lixity COMMAND --help` for concise command summaries, examples and the
matching `Manual:` URL. Explicit analysis flags
override project settings. [Report language](#report-language) explains
language selection. See [capability discovery](#lixity-about-and-lixity-completion)
for commands, formats, feature IDs, languages and thresholds. [Automation
contracts](AGENTS.md) cover versioned envelopes, exit codes and `GET /api`.

`analyze`, `profile`, `style`, `dialogue`, `pacing` and `showing`
accept `-o PATH` / `--output PATH` for their text or JSON report. Without it,
report data goes to stdout. With it, a successful result is written atomically
and stdout stays empty; diagnostics remain on stderr. A failed report/write
preserves an existing destination. The manuscript and its aliases cannot be
used as the report destination. PDF and dashboard keep their own file formats.

```bash
lixity analyze manuscript.md --language en --json -o analysis.json
lixity profile manuscript.md --language en --layer asl -o paragraph-review.txt
```

`dialogue`, `pacing`, `motifs` and `showing` use the same guarded manuscript
reader as `analyze`: invalid UTF-8 or a special file node returns processing
failure (exit 1), without waiting for a pipe writer or publishing a result.

### `lixity project`

Inspect the selected project without a running service:

```bash
lixity project --project /path/to/book
lixity project /path/to/book --json
```

Without a selector, the CLI inspects the current directory only. It reads root
`pyproject.toml`/`lixity.toml`, never user or ancestor settings. Manuscript
selection reuses the configured relative path and existing workspace discovery;
the live overview also identifies disagreement with the currently selected file.
Missing optional research/output folders are normal. Ambiguous or unavailable
sources, invalid settings, unsafe links and source/configuration aliases produce
explicit findings. Exit 1 means an error finding or an unavailable inspection;
warnings and an unassigned manuscript alone do not fail the command.

**Available** means the filesystem metadata was accessible. It does not certify
research integrity, output contents or freshness. Existing outputs always show
**Source and generation history unknown**: filenames and modification times do
not prove which manuscript/configuration generated them. Run `research audit`
for archive integrity and `build` to produce analysis outputs deliberately.
The submissions role stays **Unassigned** until a local
[submission history](WORKSPACE.md#prepare-a-submission-development-build)
directory exists (development build). Inspection only checks the directory.
It does not read recipient details, infer a synopsis or certify delivery.

Inspection reads no manuscript/output contents or research history. Configuration
reads stop at 1 MiB per file; discovery and output scans stop at 2,000 directory
entries and return at most 200 output files. Reaching a limit is reported as an
incomplete inspection, not a clean bill of health. Nested output folders are not
inventoried. The native view requires a current selected-project context; a changed
or oversized configuration can require reopening the view or CLI inspection.
Downloads recheck their file and project context when opened.

This feature creates, edits, moves and deletes no files. Git, backups, private
recipient records and unknown project files remain outside its remit. Static
reports and exported reading websites contain no local project inventory or
live structure controls.

### `lixity analyze`

Use the terminal report for corpus size, sentence rhythm, vocabulary,
readability, dialogue and chapter measurements:

```bash
lixity analyze manuscript.md --language en
```

For a German manuscript, use `--language de` or set `language = "de"` in
the project configuration. Use `--language auto` to request detection. If
neither the command nor the project selects a language, `analyze` reports
the English default on stderr. It also names configured `capabilities` and
`phrases` there because neither affects analysis. JSON output stays on stdout.

Add `--json` for the versioned metrics envelope. Counts distinguish full input,
prose and regex tokens; `clean_words` retains its legacy whitespace count.
`meta.language` identifies the resolved analysis profile. The historical field
name `metrics.flesch_de` stores the score for that profile. Use
`metrics.flesch_variant` to identify the formula.
`median_sl` retains the integer upper median; `median_sl_exact` averages the
middle pair. Dialogue percentages divide quoted tokens by tokens under the
same configured `word_regex`, including chapter `dialog_pct`. Regenerate both
sides of a comparison with the same analysis version. See
[metric definitions](#understanding-the-metrics) and
[JSON contracts](AGENTS.md#3-json-contracts).
The [language edition workflow](#analysis-of-registered-language-editions)
describes the edition settings and source identity recorded by this command.

<a id="grammatical-german-tense"></a>

### Grammatical tense

Since v0.7.6, explicitly installed local syntax models can replace lexical
tense cues with contextual verb-group analysis in de/en/fr/es/it/pt/nl. This is optional: the default
installation retains lightweight, incomplete pattern counts. Installing a model
does not silently change existing projects. Languages without an explicitly selected model retain their existing
profiles. No model or manuscript data is downloaded/uploaded during analysis.

For a new isolated application installation, install the extra and the
explicit model wheel in the same environment (network access is needed here):

```sh
uv tool install --python 3.12 "lixity[linguistics]" --with https://github.com/explosion/spacy-models/releases/download/de_core_news_md-3.8.0/de_core_news_md-3.8.0-py3-none-any.whl
```

For an existing tool installation, review its recorded additional requirements
first: replacing it can remove other installed models and dependencies. See
[updates and removal](INSTALLATION.md#updates-and-removal).

For a Python project, use `python -m pip install --upgrade "lixity[linguistics]"`
and install that model wheel into the same environment. The model is a separate
upstream artifact, not bundled in the Lixity wheel. Its published metadata lists
MIT licensing. Pin and review model versions independently; restart the app after
changing models. The core package still supports Python 3.10+; model/runtime wheel
availability is a separate platform prerequisite. Python 3.12 is the tested setup.

The initial CPU model choices were checked separately, not assumed equally
accurate. Models and their training data have separate licenses; none are
bundled in Lixity. Review the selected artifact's current terms before reuse:

| Analysis language | Initial tested model | Runtime | Published model terms |
| --- | --- | --- | --- |
| German | `de_core_news_md` 3.8.0 | spaCy | MIT |
| English | `en_core_web_md` 3.8.0 | spaCy | MIT |
| French | `stanza:fr_gsd`, resources 1.15.0, GSD nocharlm | Stanza CPU | Apache-2.0 model repository; GSD data CC BY-SA4.0 |
| Spanish | `es_core_news_md` 3.8.0 | spaCy | GPL-3.0 |
| Italian | `stanza:it_markit`, resources 1.15.0, MarkIT nocharlm | Stanza CPU | Apache-2.0 model repository; MarkIT data CC BY4.0 |
| Portuguese | `pt_core_news_md` 3.8.0 | spaCy | CC BY-SA4.0 |
| Dutch | `nl_core_news_md` 3.8.0 | spaCy | CC BY-SA4.0 |

Other supported-language spaCy pipelines can be explicitly selected; they need
a parser and POS/morphology annotations and their actual language must match.
The Italian spaCy models' CC BY-NC-SA terms are why the initial tested Italian
setup uses MarkIT instead. This records published terms, not blanket clearance
of every training source or voice model. See official
[spaCy model metadata](https://github.com/explosion/spacy-models/tree/master/meta)
and the [Stanza Italian](https://huggingface.co/stanfordnlp/stanza-it) and
[French](https://huggingface.co/stanfordnlp/stanza-fr) model repositories.

The Stanza profiles require `lixity[linguistics-stanza]` and a suitable CPU
PyTorch installation. Use the interpreter of the same environment that runs
Lixity; obtain resources explicitly during setup, never during analysis:

```python
import stanza
stanza.download("fr", package=None, processors={
    "tokenize": "gsd_nocharlm", "mwt": "gsd", "pos": "gsd_nocharlm",
    "lemma": "gsd_nocharlm", "depparse": "gsd_nocharlm",
})
stanza.download("it", package=None, processors={
    "tokenize": "markit_nocharlm", "mwt": "markit", "pos": "markit_nocharlm",
    "lemma": "markit_nocharlm", "depparse": "markit_nocharlm",
})
```

`STANZA_RESOURCES_DIR` can explicitly select the machine's resource directory;
use the same location during setup and app startup. The adapter selects only
these named processors, CPU mode and `download_method=None`; it does not select
a default/combined model if resources are missing. Set project `language="fr"`
with `tense_model="stanza:fr_gsd"`, or `it` with `stanza:it_markit`. For spaCy,
install the selected official 3.8.0 model wheel in the same environment, as in
the German example above. Pipeline failures are explicit; a single word whose
morphology is unknown is retained as an unresolved group instead of aborting
an otherwise annotated chapter.

Enable it explicitly at the project root, outside any TOML section:

```toml
language = "de"
tense_model = "de_core_news_md"
tense_scope = "narration"
```

Or select it for one invocation:

```sh
lixity profile draft.md --language de --tense-model de_core_news_md --tense-scope narration
lixity analyze draft.md --language de --tense-model de_core_news_md --json
```

`analyze`, `profile`, `analysis-review`, `style`, `dashboard`, `build`, `scenes` and foreground
`serve` accept these overrides. Saved project settings apply to CLI, native app,
Python pipeline and exports. `tense_scope = "all"` counts indicative verb groups
inside and outside recognized quotations; `narration` excludes recognized quoted
spans. This is quotation scope, not automatic narrator, thought or speaker
attribution. Scope is resolved over canonical chapter prose, including blockquote
context, before individual paragraphs are analyzed. Unmatched and unsupported
quotation formats can be missed; quotes do not continue across chapter boundaries.

A perfect construction such as `hat lange gesungen` counts once as past;
its auxiliary does not also count as present. Resolved present forms populate the present bucket; preterite, imperfect,
perfect, pluperfect and anterior perfect populate past. English and Dutch models
often omit Mood: those finite forms retain `mood="unmarked"` rather than being
relabeled indicative, but can contribute a resolved morphological tense. Future, conditional, modal,
subjunctive, imperative and nonfinite/unresolved groups do not populate them.
`ParagraphProfile.tense_analysis` and profile JSON preserve the detailed
`grammatical-tense/1` groups, exact component ranges, mood, voice, quotation scope,
selection and unresolved reasons. Component offsets address canonical counting
text; the existing evidence layer separately maps the enclosing cue span to
original displayed prose. It may contain intervening words. A coordinated
predicate can share an auxiliary with another predicate. The passage inspector
shows exclusions and unresolved groups, including paragraphs without a warning.

Explicit tense regex overrides cannot be combined with `tense_model`.
Missing models, annotation failures and paragraphs over 250,000 characters fail
explicitly; they never silently fall back to pattern counts. Parser model, model
version, spaCy version and composition policy are part of saved review identity.
Changing those settings invalidates prior review decisions rather than accepting
old decisions under a new measurement. Recompute reports after enabling a model.

The initial model comparison and known errors are documented in
[Stability](STABILITY.md#grammatical-tense). A grammatical form is not an
editorial error; historical present, recollections and dialogue need human review.

### `lixity profile`

Locate paragraph-level tense mixtures, switches and style densities with
source line anchors:

```bash
lixity profile manuscript.md > profile.json
```

The default JSON uses language-neutral `dominant` values (`present`, `past`,
`mixed`, `neutral`), localized in reports. With lexical/pattern cues, `mixed`
needs at least two markers per tense and a ≥25% minority share. `switch`
compares consecutive dominant tenses. Severity 0–3 ranks observations for review.
See the [classification contract](AGENTS.md) for the truth table and library controls.

Open **Paragraph details** for a tense observation. Select a counted
form to locate that occurrence in the text. Repeated words have distinct
positions. For a recognized verb group, check how the whole group counted.
Expand **Counts and comparison** to see how many cues fall inside,
outside or at uncertain boundaries of recognized quotations and marked
speech. An open quotation can link back to its original opening mark.

For a switch, compare the previous paragraph when the reader offers a
verified link. A scene break can prevent this comparison while leaving
the switch visible. For a mixture, the outside check retains embedded
clauses. The English priority rule also considers clause structure.
A result of “undetermined” leaves the question open. Reading the evidence
never saves a decision. See [the method](METHODS.md#quotation-membership-bounds)
and [test coverage](STABILITY.md#narrative-context-audit).

Since v0.7.7, German cues drop unknown `-te/-ten/-test` endings as sufficient
past evidence and add forms such as `übt`. This avoids some adjective matches
but misses some regular past forms such as `flatterten`. Ambiguities remain.
Recompute before comparing with v0.7.6. Retained decisions become stale for
observations still present and unmatched for those that disappear. The saved
decisions remain intact.

Densities count matches per 1,000 words. A few hits can dominate a short
paragraph. Nominalization suffix cues exclude curated function words unless a
project regex overrides them. They are heuristic pattern counts.

Inspect the same selected paragraph metric
from the terminal, without printing manuscript prose:

```bash
lixity profile manuscript.md --layer asl
lixity profile --layer filter --only-notable
lixity profile --layer filter --only-notable --json
```

Choices are `asl`, `function`, `dialogue`, `filter`, `sensory`, `modal`, `nominal` and
`passive`. Human output lists source-file/line anchors, raw values/units and local
z. `--only-notable` filters output after computing all chapter references; it
requires `--layer`. The summary keeps full profiled/comparable/notable counts
separate from rows shown. Empty human selections
explain the actual chapter limits (too few measurable paragraphs, zero MAD or no
measurable values) and provide a shell-quoted full-evidence command. German
analysis reports also use German explanations; machine identifiers remain stable.
Configured manuscript omission follows the existing
[project resolver](#default-manuscript). Without `--layer`, profile retains its
existing JSON v2 output, including when `--json` is omitted.

With `--layer --json`, the opt-in envelope is `paragraph-layer/1`; unavailable
comparisons have `z: null` and `notable: null`, while measured zero remains zero.
Densities remain word-pattern counts per 1,000 words, not exact token spans or a
grammatical interpretation. See [the contract](AGENTS.md#311-opt-in-paragraph-layers).

Since v0.7.3, add `--evidence` to a selected layer for literal counted spans:

```sh
lixity profile --layer filter --evidence
lixity profile --layer asl --evidence --json
```

Human output includes bounded quoted examples and source lines. JSON uses the
separate opt-in `paragraph-layer-evidence/1` envelope with exact Unicode-codepoint
offsets and paragraph hashes; default profile and `paragraph-layer/1` outputs are
unchanged. `--only-notable` still filters after full chapter references. Mapping
status distinguishes available, partial and unavailable evidence; measured zero
remains zero. See [the evidence contract](AGENTS.md#311-opt-in-paragraph-layers).

### `lixity analysis-review`

To prepare a chapter review, run
`lixity analysis-review --project ./novel --chapter 2 --json`.
For a specific edition, also pass `--manuscript ./novel/translations/en.md`.
This mode returns [the chapter overview](WORKSPACE.md#start-with-one-saved-chapter)
for the saved file. It accepts no decision, classification or write options.
The result includes private quotations and reasons. Keep it with the project.

Read the current tense observations and saved decisions for an explicit project.
Reading creates no files. To save, choose an observation and copy all three exact
identity values from that read into the write command below; `ID`, `SOURCE`,
`ANALYSIS` and `REVIEW` are placeholders. Status is `kept`, `changed` or `later`.
The [workspace review procedure](WORKSPACE.md#save-review-decisions) covers
tense decisions and exact repetition or passive-pattern matches.

```sh
lixity analysis-review --project ./novel --json
lixity analysis-review --project ./novel --observation ID --status kept \
  --expected-source-sha256 SOURCE --expected-analysis-sha256 ANALYSIS \
  --expected-review-sha256 REVIEW --json
```

The human-readable CLI also reports the unmatched count when it is nonzero;
the versioned JSON reports it as `unmatched_decisions`. Decisions are scoped to
the manuscript path. Renaming a file leaves its earlier decisions at the old path.
Use exact identities from the current read. A stale tab/writer/settings/source
returns an error; read again before deciding. **Changed by me** is explicitly
self-reported. State lives in `.lixity/analysis-review.json` with schema
`lixity-analysis-review-state/1`, bounded to 10,000 decisions and 4 MiB.
Reads create no files. Writes reuse the project writer lock and atomic file
writer; no research archive is initialized. Back up this local project state
separately from the Research archive if those decisions matter.

The entire source digest and resolved configuration/threshold signature bind
a decision. Even an unrelated text edit makes an earlier matching decision
stale; edited/moved paragraphs can instead appear as new observations, while the
prior decision is retained but unmatched. This is a conservative review boundary,
not semantic change detection or a “since last session” diff. Reading exports
do not serialize decisions or allow saves. No review data is sent to analytics.

### `lixity dialogue`

Inspect quoted-speech segments, their lengths and chapter distribution:

```bash
lixity dialogue manuscript.md
```

A turn is a quotation segment, without speaker attribution. A dialogue paragraph
has at least half its words inside detected quotations (configurable via
`dialogue_paragraph_share`). `--json` returns these summary and per-chapter
measurements for automation.

Beyond turn counts, `lixity dialogue` reports these quotation-based summaries:

- **Short turns** (≤ 12 words by default, configurable via `short_turn_max_words`):
  counts short quotation segments; it does not identify speakers or exchanges.
- **Long turns** (≥ 80 words by default, configurable via `long_turn_min_words`):
  counts extended quotation segments; it does not classify monologues.
- **Voice contrast (`ASL Δ`)**: difference between dialogue sentence length and narration
  sentence length (`dialogue_asl − narration_asl`). Its sign describes this manuscript's
  quotation/narration length difference; it does not identify a character's voice or register.

The browser dialogue chart retains every
measured chapter in manuscript order, including chapters with zero detected
turns. Long charts scroll within their bounded area rather than showing only
the chapters with the most dialogue. Click any chapter row to jump directly to
that chapter in the manuscript reader.

### `lixity characters`

Count supplied names or alias patterns across chapters:

```bash
lixity characters manuscript.md --name "Alex|Alexander" --name Morgan --json
```

Matching is whole-word and case-insensitive, excludes appendix/front matter,
and reports mentions, mention-based chapter span and longest gap. A match does
not establish physical presence, speaker identity or viewpoint. v0.7.1
can use [project-local literal profiles](#character-profiles) when explicit names
are omitted. Explicit names replace configured selections, including an empty
selection; the standalone command rejects empty names rather than discovering entities.
The [structure-result contract](AGENTS.md#35-structure-modules-dialogue-characters-pacing-motifs-showing)
documents all dialogue, character, pacing, motif and showing result fields.

### `lixity pacing`

Inspect scene lengths, sentence-length curves and chapter-ending cues:

```bash
lixity pacing manuscript.md
```

Markdown dividers split scenes. Without them, `explicit_scene_breaks=0` and
`scenes_are_chapters=true` describe chapter placeholders with no independent pacing evidence. Tempo proxies are
sentence length, staccato share (≤ `short_sentence_max` words), dialogue share
and scene length. The 0–3 hook score counts three closing cues: a nonempty
sentence of at most `hook_short_sentence` words (default 8), a terminal
`?`/`!`/`…`, and closing dialogue. These cues measure neither suspense nor
reader response.

`sentence_overlap_pct` is the share of eligible adjacent sentence pairs within
a paragraph that share a content word. `repeated_start_runs` counts runs of
consecutive sentences in a paragraph with the same lowercased first token
(default minimum 3, under `monotony_min_run`). See [counting rules and limits](METHODS.md#sentence-repetition-and-overlap).

Text summaries name the chapters with the lowest and highest mean sentence
length (`fastest_chapter` and `slowest_chapter` in JSON). Neither value measures
reading time or narrative speed. The pacing panel labels ASL in words per
sentence, scales bars to the largest chapter ASL and explains the hook cues.

Long chapter charts in **Sentence rhythm & scenes** and **Surface signals
(word patterns, quotes & short sentences)** scroll within their panels. Use the
wheel, touch or keyboard scrolling with a focused chapter row. All rows stay
reachable. Short charts fit without inner scrolling.

### Scene registers and project targets

Without chapter headings, a draft is measured as one chapter and keeps all its
prose. A leading `# Title` supplies its title; scene dividers still split the draft.

Use `lixity scenes manuscript.md --language de` to inspect each scene separately;
add `--json` for the scene envelope (schema version 1). The dashboard
shows the same observations in **Scenes & style registers**. Chapters serve as
scenes when there are no explicit dividers.

The scene comparison table stays visible in a
bounded scrolling region. Choose a scene's linked title to reveal its detailed
measurements inside **Scene measurements**. The catalogue and each scene use
native, reversible disclosures; close either summary when finished. These are
the same observations and project-defined comparisons, without a new analysis
or API format.

For everyday checks in a selected project:

```bash
lixity scenes --chapter 2
lixity scenes --scene 2:1 --json
lixity scenes --latest
lixity scenes --chapter 2 --latest
lixity scenes --arc
```

Use `--arc` to inspect a Rich four-quarter story-arc table, causal vs. additive
scene opening transitions, and structured editorial review prompts across the manuscript.

The optional file defaults to the current workspace's manuscript; configure it
explicitly as described [below](#default-manuscript). Chapter numbers and
`chapter:scene` IDs are the numbers printed by Lixity, not numbers embedded in
heading titles. `--latest` means the last **measurable scene in document order**,
not the most recently edited scene. It excludes plans. `--scene` and `--latest`
are mutually exclusive; a supplied `--chapter` must agree with `--scene`.
Unknown selections fail rather than return an empty success.

Filters reduce output after the entire manuscript is validated and measured.
They preserve scene IDs, measurements and full-manuscript register references;
they do not speed up analysis or hide invalid assignments elsewhere. Filtered
JSON adds `scenes.selection` with `chapter`, `scene`, `latest`, `selected_count`,
`total_count` and `reference_scope: "full_manuscript"`. Counts refer to measured
rows; when plans are configured, `selected_planned_count` and
`total_planned_count` describe those separately. Unfiltered JSON has no selection
object and retains its existing shape.

Register assignments and targets belong to your project. For example:

```toml
[scene_analysis.assignments]
"1:1" = "close narration"
"1:2" = "close narration"
"2:1" = "report"

[scene_analysis.groups."close narration".targets]
asl = [8, 15]
filter_density = { upper = 2 }

[scene_analysis.groups.report.targets]
modal_density = { lower = 3 }
```

Save this in the project's `lixity.toml` (or under `[tool.lixity.scene_analysis]`
in `pyproject.toml`). These numbers illustrate settings, not recommended prose.
Assignments use chapter:scene numbers; review them after inserting or removing
scenes. Invalid assignments are reported instead of silently moving a register.
Since v0.7.4, the error names measured scene and recognized divider counts for
each affected chapter, or states that the chapter is absent. Review missing
standalone dividers, removed/merged scenes and configuration; blank lines alone
do not separate scenes. Explicitly planned scenes remain separate from measurements.
Each group gets its own manuscript-only median and MAD, with at least two
available observations per feature. Unassigned scenes have no register baseline.
Research sources never enter these references.

To plan an unwritten scene without disabling stale-assignment checks, explicitly
list its assigned ID:

```toml
[scene_analysis]
planned = ["3:1"]

[scene_analysis.assignments]
"1:1" = "voice"
"3:1" = "voice"

[scene_analysis.groups.voice.targets]
asl = [8, 15]
```

`planned` must be a unique list of valid assignment IDs. Missing assignments not
listed there still fail. A plan has no analyzable text, measurements or baseline
membership. CLI output labels it separately; the analysis panel has an expandable
**Planned scenes** section. Once its text is measurable, the same ID appears as an
ordinary measured scene. Review positional IDs after inserting/removing scenes.
JSON adds `planned_items` only when a nonempty `planned` list is configured; its
rows contain `id`, `chapter`, `scene`, `group` and `state: "planned"`. It becomes
empty once all listed IDs are measurable. No plans are inferred from headings,
blank lines or missing assignments. A completely empty workspace still opens its
existing setup view; the CLI can inspect its plans without inventing measurements.

Targets use the fields reported by `lixity about --json`, such as `asl`,
`filter_density`, `modal_density`, `nominalization_density`, `passive_density`,
`sentence_cv` and `start_entropy`. `feat_*` names are translated display keys,
not API functions. HD-D uses **0–1**, not 28–48; staccato is **≤6 words** and
the long-sentence share is **>25 words**. Rhythm proxies do not measure musical BPM.

The report includes actual word/sentence counts, observations, approximate core
standard errors and descriptive target positions (below/within/above). HD-D is
unavailable below 100 tokens; CV needs at least two sentences. Zero plug-in
standard errors are withheld, and HD-D has no population error estimate.
These are not validated confidence intervals or a literary-quality score.
Analyze/profile use schema 2; the style schema and its migration are described
in [automation contracts](AGENTS.md).

### `lixity canvas`

Export manuscript scenes and chapters into the open [JSON Canvas 1.0](https://jsoncanvas.org/spec/1.0/) format.
The generated `.canvas` file arranges scenes visually in chapter groups annotated with words,
dialogue share, ASL, opening transitions, closing impulses and color highlights (plateaus, dynamic turns)
with connected narrative sequence edges, ready to open in visual canvas tools such as Obsidian Canvas:

```bash
lixity canvas manuscript.md -o storyboard.canvas
```

### `lixity motifs`

In the reader overview, expand **Frequent words** in the motifs panel.
Choose a word to see excerpts, then highlight its occurrences in the manuscript.
Close the navigation bar to return to that word. The list shows up to 15
frequent content words that occur at least twice. Capitalization is ignored
for counting and preserved in the text. The reader reports when it can only
open some of the counted occurrences.

In an editable project, choose **Hide from word list** beside a frequent
word. To undo, select **Show again** next to its name above the list.
To hide several words together, open **Project → Analysis** and expand the
sentence rhythm and dialogue thresholds. Under **Hide from the frequent
word list**, enter words separated by spaces or line breaks and choose
**Apply**. Remove individual entries or clear the field to restore them.
When a repeated word in the current ranking matches a full character name
or alias, **Add names to the list** copies the suggestions into the field.
Check them before applying. Hiding *Rose* also hides *rose* as a flower.
No part of a longer name is inferred. An alias must match a whole word.
The change is saved in this project for the current analysis language.
The next eligible word moves into the list. This does not edit the text,
hide phrases, change tracked motifs or remove character mentions.
Read-only reports show the resulting ranking without the editing controls.

To edit these preferences in the project file, list literal word forms
under the analysis language. For example, the following hides *Mara*
in German and *harbour* in English. Capitalization does not matter.
Use an empty array to clear one language. With automatic language
selection, the detected language determines which list applies.

```toml
[frequent_word_exclusions]
de = ["Mara"]
en = ["harbour"]
```

Configured motifs use the root-local `[motif_regexes]` table. The compatible
legacy `[motifs]` spelling is also accepted. Since v0.7.4, distinct names from
both tables combine consistently in chapter measurements, the live dashboard,
the motif panel in `build` dashboards, CLI and Python reports. Other optional
`build` panels retain their existing scope. Identical duplicates deduplicate;
different patterns under the same name fail explicitly. Prefer one table for a new project.
`--motif NAME=REGEX` replaces configured motifs for that invocation. In Python,
an omitted mapping inherits configuration; an explicit `{}` suppresses curated
motifs while leaving generic repetition analysis available. An empty configured
regex counts no occurrences, consistently with other empty cue patterns.

Track a curated regular-expression motif alongside frequent content words and
repeated n-grams:

```bash
lixity motifs manuscript.md --motif 'door=\bdoor\w*\b' --json
```

The report counts and locates repetition across chapters; deliberate repetition
is not an error. Function/stop words are excluded from top-word counts. See
[local repetition echoes](#local-repetition-echoes) for nearby clusters and
phrase-overlap handling.

### `lixity showing`

Compare a heuristic chapter balance against this manuscript's own baseline:

```bash
lixity showing manuscript.md
```

The word-pattern group combines perception/thought, modal, passive and noun-ending
cues per 1,000 words. The second group combines quoted-word and short-sentence
shares. The equally weighted group means yield `balance = show_z − tell_z`:
positive means the second group is higher relative to this manuscript's baseline,
negative means the first is higher. This does not classify narrative distance,
showing/telling or scene quality. Zero MAD falls back to standard deviation.

Comparison needs at least three chapters above the word-count floor. With fewer,
the app and CLI show `–`, JSON component scores and means are `null`, and raw
measurements remain available. Identical balances yield empty
`most_telling`/`most_showing` ranks. Empty ranks mean no distinguishable
ordering, not identical artistic effect.

In the native app, open **Analysis overview → Explore patterns → Word patterns,
quotes and short sentences** for these chapter values and manuscript links.
Review-workspace website copies include that analysis. Reader copies include it only
when full analysis is explicitly selected. Companion copies exclude it. Reader
copies recalculate on the capped chapters using default rules and thresholds.
Bar length shows the magnitude of the balance; its signed number gives the
direction between the two groups relative to this manuscript. For concrete wording, enable manuscript **Analysis**
and choose a component such as **Perception filters**, **Modals**, **Noun endings** or
**Passive patterns**. **Counted text** marks the exact
lexical cues independently of **Paragraph comparison**. Inspect a marked span
to read its count, counting rule and an editorial question. In **Sticky
sentences**, the card shows which function words contributed to the sentence's
share and which configured thresholds it reached. In the repeated-word
view, dashed underlines connect the other occurrences in the same paragraph.

The composite is chapter-level; it is not a word-by-word showing/telling
classification. It does not distinguish abstract adjectives from sensory verbs.
A marked perception verb is a counted filter cue, not proof of telling or a
request to remove it. Interpret the chapter contrast together with the scene's
purpose and the [heuristic limits](STABILITY.md#linguistic-proxies-and-literary-interpretation).

### `lixity style`

Compare chapter features with the manuscript's own style baseline:

```bash
lixity style manuscript.md --json
```

Inspect active thresholds in the JSON `meta` or dashboard legend rather than
assuming defaults. `lixity style --help` lists available overrides.

The reference describes sentence patterns, vocabulary and heuristic markers
against this manuscript's own baseline. Raw deviations, nominal FDR selections
and exploratory dimensions answer different questions; none establishes literary
quality or a guaranteed false-discovery rate. [Methods](METHODS.md) owns the
mathematical definitions; [Stability](STABILITY.md) describes inference limits.

Select a chapter in the style space, inspect its
values and open its passage. The view and CLI explain their coverage, axes,
cutoffs and unavailable values in place; JSON exposes `dimension_diagnostics`.

In the local workspace, open **Compare chapters → Style → Feature-rank
projection** when dimension scores are available. CLI standalone reports retain
direct section links. A dashed ring marks an axis cutoff;
a separate solid outer ring marks the selected chapter, including when both
apply. These cutoff marks include axes hidden in a flat projection and are not
the FDR selection. The blue–orange comparison scale elsewhere shows signed
deviations, not this binary cutoff. Loading bars use `+` and `−` for direction;
their lengths are relative within each axis. When fewer than three dimensions
are available, zero coordinates fill the display only; they are not measurements.

Compare scenes within their intended register and read the passages. A
deliberate change of voice can explain a deviation; the style reference does
not prescribe a writing target or decide whether to edit.

### `lixity diff`

List the earlier file first when comparing two versions.

```sh
lixity diff draft-1.md draft-2.md --language de --json
```

For matched chapters, the two-text comparison uses unchanged lines to locate distant word edits. When detailed comparison exceeds its work limit, JSON reports `word_changes_limited: true` and the CLI explains the missing detail.

Both files use the analysis settings resolved for the target, including its
registered edition if it has one. Use `--language` to override the selected
language. English is the default when neither is set.
`--language auto` detects the language from the target and applies it to
both files. JSON uses the `lixity-diff/1` schema.

Pass one file to compare it with its recorded editing history, or omit it to
use the configured manuscript in the current folder or `--project` root.

```sh
lixity diff manuscript.md --json
lixity diff drafts/manuscript.md --project ./novel --json
lixity diff --project ./novel --json
```

With an explicit file and no `--project`, this mode reads the history in the
manuscript's own directory. Select the same root as the editor with
`--project PATH`, especially for manuscripts in subdirectories. Relative paths
then start at the selected root and its local analysis settings apply.

This mode emits `lixity-timeline/1` JSON. To select specific recorded versions,
use their full revision SHA-256 values with `--base-rev` and `--target-rev`.
These options apply to history comparisons.
The default target is the current file. If no comparable baseline is available,
the JSON has `"has_baseline": false` and `"deltas": null`.

Without `--json`, the CLI prints the available manuscript-wide changes.
Use JSON for chapter pairs, matching status and the original measurements.
Chapter deltas require a clear match. `dialogue_ratio` and `sticky_pct` deltas
are differences in percentage points. A change from 25% to 50% is a 25-point
increase. [Measurement reference](guides/metrics/en.html#revisions)

### `lixity dashboard`

```bash
lixity dashboard manuscript.md -o dashboard.html
```

The output is one self-contained HTML file with manuscript text, measurements
and offline navigation; it needs no CDN or external requests. Identical input
and settings produce identical output. The panels cover sentence rhythm,
dialogue, curated character presence, scenes, motifs, word-pattern signal groups,
chapter style, paragraph profiles and work markers as data permits. The report
remains readable without JavaScript. It embeds the source, so review the
contents before sharing the file.

For live project actions and analysis navigation, follow the
[dashboard workflow](WORKSPACE.md#dashboard-workflow).
Archived-source reports identify their source-only reference and show pinned
provenance separately from unverified context.
If a projection cutoff is missing or invalid, the plot reports unavailability
and keeps the chapter-value table; it does not substitute a default.

### `lixity pdf`

Generate a PDF from the selected manuscript on disk. Choose a layout explicitly
when reproducing a browser download. The CLI defaults to `report`. The browser
initially selects the editorial copy.

```sh
lixity pdf --project ./novel --layout book --author "Example Writer" -o reading.pdf
lixity pdf --project ./novel --layout editor -o editorial.pdf
lixity pdf expose.md --layout document -o expose.pdf
```

| Layout | Page | Purpose |
| :--- | :--- | :--- |
| `editor` (since v0.7.0) | A4 | Editorial reading with line numbers and room for comments |
| `document` (since v0.7.4) | A4 | Neutral text with authored headings; no added title page, headers, footers or line numbers |
| `report` | A4 | Analysis report with cover page and repeated table headers |
| `book` | A5 | Continuous reading with serif text, mirrored margins and chapter openings |
| `sheet` | A4 | Submission grid, at most 30 lines per page and 60 characters per line |

**Opening sample (development build).** Run
`lixity pdf manuscript.md --layout sheet --sample-pages 10 -o sample.pdf`
to export the first ten physical sheets. Without `-o`, the filename ends in
`-sample-10.pdf`. Choose a positive integer smaller than the full page count.
Lixity lays out the manuscript before selecting pages, then numbers the
sample on its own. Unsupported markup elsewhere can still prevent export.
Check the title, headings and text before sending. The sample omits the
configured author and draft notice, including the PDF author field. Use
`--title` to replace a filename or identifying title.

Output defaults in the selected workspace root; `-o` selects another path. Unchanged input,
settings and fonts produce identical output. The manuscript is not modified.
PDF and dashboard CLI exports reject the source path and its symbolic/hard-link
aliases, before writing and again immediately before atomic replacement.
The [native download form](WORKSPACE.md#download-a-manuscript-pdf) uses the same composer
without writing a CLI output path.
For a saved research record, use the [dossier PDF workflow](research/USAGE.md#download-a-dossier-as-pdf)
in the local dashboard. This command takes manuscript text from a file.

Title selection prefers an explicit override, the selected project's title,
supported manuscript title metadata/heading, then the filename. Fenced code is
not a title candidate. `--author` overrides project `author_name`; an explicitly
empty value clears the byline. PDF metadata includes title/author when present
and the resolved language. A5 has chapter bookmarks and body-page title/author
headers; title/imprint pages omit decorations but count toward physical folios.
A4 editorial, sheet and report headers and page footers sit outside the prose/grid area.
The neutral `document` layout retains the authored first title and other headings;
configured title/author overrides affect metadata only. It adds no byline,
analysis, imprint, title page or running furniture.
The optional `draft_notice` project setting (or `--draft-notice` override) adds
a running-header notice in the other four layouts; `document` omits it.
An empty override clears the notice. See
[publication settings](#publication-settings) for optional A5 imprint text.

Fonts come from the host and can be pinned per role with CLI options listed by
`lixity pdf --help`, or `LIXITY_PDF_FONT_TEXT`, `_HEADING`, `_ITALIC`, `_BOLD_ITALIC`,
`_MONO`, `_SANS` and `_SANS_BOLD`. Only used glyphs are embedded, with searchable/copyable text maps.
Missing fonts, embedding restrictions or missing glyphs fail explicitly; a
glyph error identifies its font role and Unicode codepoint. Each role requires
a single-face TrueType outline font; collections and CFF outlines are
unsupported. There is no automatic mixed-script fallback, contextual shaping
or bidirectional layout. Font coverage alone does not establish correct
rendering for every script.

Since v0.7.0, manuscript structure is preserved independently of the analysis text:
prefaces, subheadings, scene breaks, lists, quotations and notes survive export.
Inline emphasis uses font styles; note definitions retain their text. Embedded
LaTeX text formatting is a bounded subset, never executed as TeX. Unsupported
TeX constructs report an error rather than silently changing the manuscript.
Compare the same six-chapter *The Crate at Warehouse 4* manuscript as an
[A4 document](demo/warehouse-4-document.pdf),
[editorial copy](demo/warehouse-4-editor.pdf),
[reading copy](demo/warehouse-4-book.pdf),
[submission grid](demo/warehouse-4-sheet.pdf) or
[analysis report](demo/warehouse-4-report.pdf).

The composer wraps paragraphs and overlong words but does not hyphenate, place
images, typeset mathematics, create page-numbered tables of contents or alternate
recto/verso running heads. Image references remain labelled text. See
[Architecture](ARCHITECTURE.md) for the shared composition boundary.

These fixed-layout PDFs are for everyday documents, editing, analysis, reading and submission.
There is no EPUB/DOCX export, custom trim size, bleed/crop marks, print color management, printer preflight or
PDF/UA/PDF/X certification. Searchable text, metadata and bookmarks alone do
not establish accessibility or production compliance.

### `lixity export-site`

Prepare a portable website from an explicitly selected project. Use the same
inclusion choices for the check and the export.

```bash
lixity export-site --project ./novel --preflight --json
lixity export-site --project ./novel --output ./review-copy --json
```

`--preflight` writes nothing and cannot be combined with `--output`. Ordinary
export requires `-o` and refuses existing destinations. `--json` returns the
export manifest; it does not replace the website files. The default `review`
mode contains the manuscript and analysis. Add `--include-research` only when
internal records, history and cited excerpts belong in the recipient's copy.

For a curated reading copy, save a root-local publication profile first.
Here both commands select the same profile and chapter cap.

```bash
lixity export-site --project ./novel --mode reader \
  --publication-profile readers --max-chapter 4 --preflight --json
lixity export-site --project ./novel --output ./reader-copy --mode reader \
  --publication-profile readers --max-chapter 4
```

`--mode reader` without `--publication-profile` exports the manuscript without
reading the research archive. `--mode companion` requires a profile and exports
only the selected background. Use `--max-chapter` in either mode to omit later
content. Optional `--analysis` and `--include-audio` apply to
reader mode only. A preflight measures the current scope. A limit failure in
JSON mode reports the first limit crossing and exits with status 1. See the
workspace manual for
[format and inclusion choices](WORKSPACE.md#export-a-reading-website),
[publication profile TOML](WORKSPACE.md#curate-a-reader-publication),
[chapter audio](WORKSPACE.md#include-existing-chapter-recordings),
[sharing limits](WORKSPACE.md#sharing-limits-and-automation) and
[browser checks](WORKSPACE.md#check-a-reading-website-before-exporting).
[Preflight JSON contract](AGENTS.md#website-export-preflight)

### `lixity serve`

Run a foreground local server for a selected manuscript or project:

```bash
lixity serve ./novel --open
```

The terminal remains attached; Ctrl+C stops this instance. Use `--no-project`
for an empty workspace, or `--port 9000` for an explicitly separate instance.
The default address is `http://127.0.0.1:8765/`. An invalid explicit selector
fails before startup; a valid folder without a unique manuscript can open empty.
For the ordinary installed app, use [`service start --open`](#lixity-service).
See [server setup](INSTALLATION.md#running-the-server) for lifecycle details and
the [workspace manual](WORKSPACE.md) for browser tasks.

### `lixity service`

Start the installed workspace without keeping a terminal open:

```sh
lixity service start --open
```

To inspect a specific running instance, use the same port for both commands:

```sh
lixity service status --port 8765 --json
lixity doctor --port 8765 --json
```

For an owned instance, `start` takes fresh settings and `restart` reuses saved
settings with explicit overrides. Set the startup project with the positional
path or `LIXITY_DIR`. Launch environment values are inherited on each run and
explicit launch overrides apply to the startup view. Before stopping a listener,
`restart` checks the startup project, its manuscript selection, and whether an
explicit research path exists. A failed path check leaves the listener and saved
settings in place.
Set `--min-chapters N` for the minimum available style reference chapters
(default 2, at least 2). The [installation guide](INSTALLATION.md#running-the-server)
covers the service backends, ports, startup and logs.

A single port supports up to 16 project views, including the startup view.
Expired view URLs return HTTP 410. See [opening projects and views](WORKSPACE.md#before-you-begin)
and [speech-worker and queue status](AUDIO.md#audio-status) for those workflows.

`status --json` reports `lixity-service-status/1` without changing app state.
Check `running: true` to identify a ready instance. For a local HTTP smoke
test, follow workspace redirects with `curl -fLsS http://127.0.0.1:8765/`.
A successful page response verifies HTTP delivery. Open the printed URL in a
browser to verify rendering and interaction. Use the
[service JSON contract](AGENTS.md#managed-service-and-installed-build) for
exit codes, fields and unknown states.

### `lixity doctor`

Use `doctor --project PATH --json` to include the bounded project inspection and its findings. The selected root and the service startup view are independent. With an explicit project, the report also summarises the editor recovery journal (state, bytes, documents, drafts and versions) without migrating or writing it. In the service observation, `startup_project` is true for a project startup, false for a project-free startup, and null when unavailable (including older services). Additional open browser views have their own context.

Inspect the installation and owned service without opening a manuscript project:

```sh
lixity doctor
lixity doctor --json --port 9000
```

Use the reported interpreter and module locations to identify the invoked
installation. Compare its version with the running listener. If you need to
verify a specific checkout fix, check the running build and exercise its
affected feature. The [diagnostic JSON contract](AGENTS.md#managed-service-and-installed-build)
defines the fields, exit codes and error states.

### `lixity mcp`

`lixity mcp` starts the local automation server. Follow the
[MCP contract](AGENTS.md#model-context-protocol-mcp-server) to configure a
client, verify the selected process and discover its read-only tools.

### `lixity build`

Create the reproducible artifact set for a project:

```bash
lixity build manuscript.md --dry-run
```

Remove `--dry-run` to write `exports/<slug>_metrics.json` (v2), `_profile.json`
(v2), `_style.json` (v5), `_style_passport.txt` (legacy filename), `_report.md`
and `_dashboard.html`. Identical content causes zero writes. Changed artifacts
get unique timestamped versions and atomically replace stable links or fallback
copies. A failed stable replacement preserves the previous artifact and reports
an error. The last 10 versions per artifact family remain in `exports/archive/`.
Archive rotation atomically replaces each same-named file on the same filesystem.
A failed move preserves the source and existing archive file; moving an archive
across filesystems fails explicitly rather than copying over a retained version.
Earlier successful archive moves are not rolled back if a later move fails.

An explicit manuscript path wins. Otherwise discovery uses the selected root's
[configured manuscript](#default-manuscript), then tries `<folder>.md`,
then `manuscript.md`/`manuskript.md`, then a sole Markdown file (ignoring
README/AGENTS/LICENSE/NDA). `--dry-run` displays the plan without writing.

### `lixity about` and `lixity completion`

`lixity about --json` describes installed capabilities and thresholds;
`lixity schema` is its JSON metadata alias. Plain `about` gives a terminal summary.
**Since v0.6.0:** `--section languages|features|heuristics|commands|configuration`
returns one section plus version metadata as JSON. See [configuration discovery](#configuration-corpusconfig)
for scope and older-release alternatives. For Bash/Zsh setup, follow
[shell completion](INSTALLATION.md#optional-shell-completion).

<a id="research-search-scopes-since-v1190"></a>
<a id="research-search-scopes"></a>
<a id="claim-chronology-causal-interpretations-and-keyword-citations-since-v300"></a>
<a id="claim-chronology-causal-interpretations-and-keyword-citations"></a>
<a id="zotero-integration-since-v1190"></a>
<a id="zotero-integration"></a>
<a id="research-batch-workflow-and-index-ergonomics-since-v1200"></a>
<a id="research-workflows-and-index-ergonomics"></a>

### `lixity research`

Research is a separate, explicit-project workspace. Its
[usage guide](research/USAGE.md) owns retained source capture, authored records,
lexical search, chronology, citations, Zotero, OCR, backups and archive versions.
Use `lixity research COMMAND --help` for installed arguments/formats and `GET /api`
for a running server's operations. Confirm permission to retain source bytes
before ingesting. Retrieved passages are evidence to review, not accepted claims.

Useful entrypoints: [source/current-record search](research/USAGE.md#search-current-authored-records),
[preview manuscript dossier proposals](research/USAGE.md#manuscript-driven-dossier-drafts),
[chronology and causal interpretations](research/USAGE.md#claim-chronology-and-causeeffect-links),
[keyword citations](research/USAGE.md#choose-citations-by-keywords),
[Zotero capture and recovery](research/USAGE.md#zotero-desktop-bridge),
[author revisions and acknowledgements](research/USAGE.md#research-workflows).
Use the same supported application version for every archive writer; product
release numbers, archive versions and response schemas are independent.

<a id="worked-example-a-sequel-in-the-authors-style"></a>
## Literary case study

The [Fontane case study](blog/effi-briest-case-study.html) explores a reference
built from a public-domain novel. Its linked excerpt and complete-book report
have different chapter sets and can have different baselines. These are named
case-study artifacts; the [Warehouse 4 project](demo/report.html) is the product
walkthrough. Matching any reference distribution does not establish literary quality.

## Work markers (editor-visible)

See [Work markers](WORKSPACE.md#work-markers-editor-visible) for the explicit
manuscript-write workflow and [automation contracts](AGENTS.md) for marker APIs.

## Understanding the metrics

Field reference for command output. Canonical interpretation lives in the
[interpretation guide](guides/interpretation.html) and [METHODS](METHODS.md);
limits live in [STABILITY](STABILITY.md). This table defines names, not reading advice.

Compare scenes or narrative voices using comparable language, passage length,
chapter boundaries and discourse mode. Inspect the prose alongside the values:
a dialogue scene and an expository scene may deliberately differ. Neither
short sentences nor low perception-filter counts establish effective pacing,
immersion or a writing defect. There is no automatic narrator-voice assessment.

| Metric | Definition | Interpretation limits |
| :--- | :--- | :--- |
| **ASL** | average sentence length in words | describes length, not syntactic complexity or dramatic pace by itself |
| **Median / σ** | middle sentence length and spread | a low median with high σ means short base plus bursts |
| **TTR** | type-token ratio V/N | sensitive to length, topic and tokenization; no universal novel target |
| **Guiraud R** | V / √N | remains length-dependent; compare with sampling and corpus context |
| **Yule's K** | vocabulary repetition measure | repetition does not establish a stable narrator or a quality verdict |
| **ASW** | average syllables per word | a language-dependent heuristic input to readability formulas |
| **MTLD** | mean segment length until TTR ≤ 0.72 (forward/backward averaged) | larger values mean longer diverse segments; requires ≥ 100 tokens |
| **MATTR** | moving-average TTR over a 50-token window | describes local repetition; compare the same window and tokenization |
| **Maas a²** | (log₁₀ N − log₁₀ V) / (log₁₀ N)² | requires ≥ 100 tokens; lower means more types at the same N, not better prose |
| **Flesch** | language-calibrated Flesch family (Amstad for German) | formula output is not clipped to 0–100; not reader comprehension |
| **LIX** | ASL + share of long words (Björnsson: more than six characters, all languages) | a surface-structure estimate, not a universal difficulty or quality threshold |
| **Quoted words** | share of configured word tokens inside detected quotations | quotation and token regexes affect counts; neither speaker attribution nor dialogue classification |
| **Function words** | share of articles, pronouns, prepositions, conjunctions, particles, auxiliaries, modals | language-profile counts describe grammatical patterns, not artistic value |
| **Perception filters** | curated word-pattern matches (e.g. German "hörte", "roch", "fühlte") | lexical cues include environmental descriptions and idioms; they do not classify narrator mediation or narrative distance |
| **Sentence classes** | staccato ≤ 6, medium 7–15, long 16–25, very long > 25 words | length bins; the legacy `complex_*` keys do not establish syntactic nesting |
| **Tense severity** | 0 = no cue, 1 = low priority, 2 = medium priority, 3 = high priority | flags switches and mixtures for review |

The 100-token minimum is a local short-text policy, not a reliability guarantee.
Maas is valid for a one-type text: 100 repetitions produce `maas_a2=0.5`.

Percentages use counts over their stated text scope. Chapter profile quotation
and function-word shares aggregate integer hits and tokens before rounding; they
are not averages of rounded paragraph rates. The manuscript function-word KPI
uses the corpus count, including text outside narrower paragraph-profile coverage.
Older result payloads without that corpus measurement show it as unavailable.
Unavailable estimates are `null` in JSON and shown as `–` in the dashboard;
legacy zero values on empty input must not be interpreted as measured quality.

Use actual JSON fields when automating: corpus metrics have `asl`,
`dialog_ratio`, `filter_density` and `nominalization_density`; chapter metrics
use `asl`, `dialog_pct`, `filter_density` and `nominalization_density`.
The style passport stores these feature identifiers in `features[].feature`
and its deviation/FDR entries. Display keys such as `feat_asl` and `feat_dialog`
belong to localized labels, not callable API functions or result fields.

<a id="unavailable-consistency-and-empty-manuscripts-since-v1180"></a>

### Unavailable consistency and empty manuscripts

Dashboard/text reports show `–` without measurable chapter–feature cells.
Empty chapters contribute no measurements; one chapter or fewer than configured
`min_chapters` is insufficient for a baseline. Style JSON reports
`measured_cells`: when zero, legacy `consistency: 1.0` is an unavailable sentinel,
not 100%. Otherwise consistency counts cells with `abs(z*) < z_mild`, not whole
chapters. See [interpretation](guides/interpretation.html) for short-text limits.

## Manuscript format & how to operate lixity

**Format (Markdown, UTF-8):**

- **Chapters** are level-2 headings: `## Title`. Everything before the first
  `##` is front matter and is not analysed when chapter headings exist. Without
  chapter headings, all prose is measured as one chapter. The boundary regex is
  configurable (`CorpusConfig.chapter_regex`).
- **Appendix** starts at `## Anmerkungen und Literaturverzeichnis`
  (`CorpusConfig.appendix_marker`); it is excluded from prose metrics.
- **Paragraphs** are separated by blank lines. Hard line breaks inside a
  paragraph are joined automatically – no manual reformatting needed.
- **Dialogue** in typographic quotes (`»…«`, `„…“`, `“…”`) feeds the dialogue
  ratio.
- **Work markers** are invisible HTML comments
  (`<!-- LIXITY-MARKER id="…" kind="…" note="…" -->`) placed directly above the
  paragraph. HTML dashboards include their notes; prose/PDF text omits the
  comments. They move with the paragraph when editing. Other HTML comments are
  ignored by the analysis.
- Explicit project title/metadata can supply the title; filenames remain the
  artifact naming basis.

For review, use [chapter measurements](WORKSPACE.md#style-area) or a paragraph's measurement
explanation, then read the passage against its intended purpose. A highlighted
value is not an editing instruction.

Line anchors in reports and dashboards refer to lines in the source file, so
findings stay navigable in the editor.
Shared counting excludes inline code, images and
Markdown link destinations while retaining visible link labels. This measurement
projection does not change displayed paragraph text, saved quote identities or
chapter numbering; a chapter without countable prose still retains its number.

## Known limitations & stability

[Methods](METHODS.md) documents estimator conventions;
[Stability](STABILITY.md) records evidence and inference limits.

- Minimum sizes (HD-D/MTLD/Maas ≥100 tokens; MATTR ≥50) are availability
  floors, not reliability guarantees. Short inputs can yield unstable values.
- Syllable, suffix and tense patterns are language-specific heuristics without
  established gold-standard error rates here; cross-language comparisons need
  separate justification. Curated filter-verb counts differ from broader
  editorial definitions.
- `signal_counts` is empty when there are no active
  [signal patterns for the analysis language](#signal-keywords-by-language).
  Vocabulary/JSD contrasts are in-corpus diagnostics, without external
  Delta authorship attribution or automatic narrator-voice assessment.
- Research source analysis is `source_internal`; explicit source–manuscript
  comparisons remain separate. Retained sources never become the manuscript's
  baseline automatically. Period/place/genre labels are unverified context.
- Determinism is byte-identical on the same interpreter; Python versions may
  differ in the final floating-point bits. Offline dashboard size grows with
  embedded text/data even though paragraphs are rendered on demand.
- Numeric details and keyboard/touch controls complement color scales, but
  pointer-operated canvas points and automated checks do not establish full
  accessibility conformance.

<a id="ai-agent-interface"></a>

## Library

### High-Level API Facade (`lixity.api`)

Use the deterministic facade for scripting. This example selects English and
explicit code defaults instead of discovering unrelated project configuration:

```python
from pathlib import Path
from lixity import api

text = Path("manuscript.md").read_text(encoding="utf-8")
metrics = api.analyze(text, language="en")["metrics"]
reference = api.fingerprint(text, language="en", project_config={})
html = api.dashboard(text, language="en", title="Example", project_config={})
Path("dashboard.html").write_text(html, encoding="utf-8")
```

Each convenience call analyzes independently. To reuse one analysis across
several outputs or integrate multiple projects, use the
[shared pipeline and configuration guidance](ARCHITECTURE.md#configuration-and-multiple-projects).
[Automation contracts](AGENTS.md) describe facade inputs, envelopes and marker
operations; `api.about()` returns runtime capability metadata.

### Low-Level Classes

Use `CorpusAnalyzer`, `CorpusConfig`, `ParagraphProfiler` and renderers for direct
object-model control; the [architecture reference](ARCHITECTURE.md) explains
these boundaries. Low-level structure reports also default to English when no
configuration is supplied. Automatic language detection is explicit and needs a text sample:
`resolve_language(CorpusConfig(language="auto"), sample_text=text)`.
Without a sample, `auto` resolves to `generic`; the CLI supplies its manuscript
automatically. `FileUtils.atomic_write_if_changed(path, text)` provides atomic,
idempotent output writes.

## Configuration (`CorpusConfig`)

This section owns field definitions, file locations and precedence.
For multi-project isolation see [architecture](ARCHITECTURE.md#configuration-and-multiple-projects);
for the UI path see [saved project settings](WORKSPACE.md#saved-project-settings).

Legacy CLI commands with an explicit manuscript path load settings relative to
that manuscript; otherwise workspace discovery starts in the current directory.
The `--project` and configured-omission modes added in v0.7.3 instead use strict
settings from the selected root; see [default manuscript](#default-manuscript).
Project settings live in `lixity.toml` or `[tool.lixity]` in `pyproject.toml`.
An explicit CLI option overrides its project value. Configured title affects
dashboard/build presentation; artifact names still follow the manuscript name.

Use `--min-chapters` on style/dashboard/build or server startup, or
`api.fingerprint(..., min_chapters=4)`, to require more usable chapters before a
style baseline is available. The minimum is 2; fewer usable chapters mean
unavailable evidence, not a perfectly consistent style.

Two distinct usable chapter values still receive z* scores. In
exact arithmetic, |z*| cannot exceed 1/1.4826; numerical zero-SE bounds additionally
guard the unreachable-cutoff notice against floating-point midpoint rounding.
The reference panel and text export explain this per feature and show a shared
legend for bands, deviations, nominal FDR and paragraph layers. Raising
`min_chapters` changes availability, not statistical validity. Normal-tail/FDR
outputs are exploratory model selections with no established error calibration.
The rank-projection panel displays regularization and its data support; its
Mahalanobis distances now consistently use rank coordinates. API consumers can
read the additive `meta.interpretation` and
`dimension_diagnostics.mahalanobis_space` contracts; see [Methods](METHODS.md).


For API project isolation, pass `project_config={}` to `profile`, `fingerprint`,
`passport` or `dashboard` to avoid implicit threshold lookup. A supplied mapping
provides thresholds and known `CorpusConfig` fields; explicit options win.
Language and title remain explicit API arguments. See
[configuration precedence](ARCHITECTURE.md#configuration-and-multiple-projects).

In the native workspace, **Apply** persists title, `author_name`, publication
and chapter register settings in the selected project's `lixity.toml`; language
and detection thresholds keep session behavior by default. Author/publication identity
comes only from the explicit selected root, excluding user/ancestor defaults.
Empty author clears it. Failed validation or saves keep previous metadata and
the active view; failed submissions retain the draft. Reload after a project or
root-config change instead of submitting stale values. An optimistic conflict
guard rejects observed concurrent changes; it is not an external-editor lock.

**Since v0.6.0:** check **Save analysis defaults for this project**
before **Apply** to persist the posted language and detection thresholds in that
project's `lixity.toml`. It starts unchecked and requires the current selected
project context. Unposted settings stay unchanged; `auto` remains an explicit
saved choice. The same transaction saves metadata and defaults together or neither.

The identity check compares configured title/author with explicit manuscript
metadata: flat leading YAML strings or a leading Markdown title page with
`by`, `von`, `Author:` or `Autor:`. It normalizes Unicode/whitespace and reports
missing, unsupported and unavailable evidence separately from a mismatch. A
missing manuscript value means it was not automatically detected in these
formats, not that the project setting is empty. The optional comparison does
not infer authorship or edit the manuscript. A display byline does not
identify a publisher or printer.

An existing unreadable/malformed config emits a warning naming the file and
ignores those settings. This includes non-table `tool`/`tool.lixity` sections in
`pyproject.toml` and failed permission/I/O checks while locating a config. Missing
files and paths that cannot exist beneath a file are silent. Check `meta.language`
and active thresholds after a warning, or supply explicit options. Invalid stored
publication fields remain visible for correction while analysis stays available.

**Since v0.6.0:** discover configuration keys, defaults and
constraints with:

```bash
lixity schema --section configuration
```

The `configuration` object (`lixity-configuration/1`) reports accepted keys,
project-only keys, uninterpreted keys, native-settings persistence/session scope,
and component schemas for corpus, threshold and publication settings. v0.7.1
also exposes the owning character-profile schema. Defaults
are annotations, not active project/server values. Scene and NDA settings retain
their owning component's validation; this is not a
single complete project-file schema. Threshold comments also state finite-number
requirements and `z_mild <= z_strong`, validated by the backend.

Older releases provide `lixity about --json` and `lixity COMMAND --help`; Python
callers can inspect `CorpusConfig.model_json_schema()` for corpus fields. Optional
`None` linguistic patterns use the selected language profile's defaults.
`phrases` and `capabilities` are accepted but uninterpreted by the bundled engine.
Configured cue regular expressions and signal/motif maps are syntax-checked before
analysis. A malformed pattern produces a configuration error; it does not silently
fall back to a language default or replace an existing output with a partial result.
Valid capturing groups and scoped flags retain their normal matching semantics.

### Default manuscript

In the selected project's root `lixity.toml`, set an optional relative path:

```toml
manuscript = "drafts/manuscript.md"
```

The equivalent is `manuscript` under `[tool.lixity]` in the root
`pyproject.toml`; root `lixity.toml` takes precedence. This is project data, never
inherited from user settings or an ancestor directory. Paths are relative to the
selected root, may contain spaces and must remain inside it, including symlinks.
Absolute paths and parent traversal are rejected. An explicit manuscript argument
wins. When selecting a configured default, an invalid/unreadable configuration
or missing/nonregular configured file fails selection instead of choosing another
manuscript. Explicit-file analysis retains its existing configuration warnings.

The published v0.7.2 release uses this setting for folder selection (Open
Project, service startup and `build`), omitted `scenes` input and read-only
Research manuscript review. Text-taking Python APIs do not discover files.

All manuscript analysis/export commands accept
`--project PATH`: `analyze`, `profile`, `dialogue`, `pacing`, `showing`, `style`,
`motifs`, `characters`, `dashboard`, `pdf`, `scenes` and `build`. With no file,
these commands use the selected root's configured manuscript. Only `scenes` and
`build` retain their existing conventional-file discovery when no default is set.

```bash
lixity analyze --project ./novel
lixity scenes --project ./novel --latest
lixity research review-manuscript --project ./novel
```

New explicit-project/configured-omission analysis reads settings only from that
root, excluding user and ancestor defaults. Language, title and registers belong
to the same root even when its manuscript is nested. Explicit CLI options win.
With `--project`, relative files belong to that root and absolute files must
also remain inside it. Without this option, an explicit file retains legacy
path/configuration behavior. Conventional discovery by `scenes`/`build` without
`--project` also retains its existing settings merge. Commands do not select
another running server's project. Project build exports and default PDF output belong to the
selected workspace root.

Research `review-manuscript`, `find-anchor`, `link-manuscript`,
`unlink-manuscript`, `reconcile-manuscript` and `compare` can reuse the validated
Research project's root-local default. They do not guess from other Markdown
files. Existing positional/option forms, acceptance, retention and snapshot
requirements remain. Read-only review retains informative `missing`/`unreadable`
source states. See the [research reference](research/USAGE.md).

### Character profiles

Define literal aliases and optional author-declared
viewpoint chapters in the selected project's configuration:

```toml
[characters.Alex]
aliases = ["Alexander", "A. Rivers"]
pov_in_chapters = [1, 3]
```

The profile name is also matched. Aliases are literal text, unlike legacy `names`
and explicit `--name` regular-expression patterns. Explicit name selections win;
an existing `characters` table, even empty, replaces legacy `names`. Profiles come
only from the explicit project root, not user/ancestor defaults. The CLI and
dashboard share this resolver; Python accepts explicit `project_config`.

Declared viewpoint appears separately as `declared_pov_chapters`; it does not
increase mention counts or fill mention gaps. Chapter numbers must exist in the
current manuscript. No pronoun resolution, narrator inference or named-entity
recognition is performed. Use configuration discovery for accepted fields and bounds.

For an existing adapter that keeps its own figure list, move the reviewed names
into `[characters]` profiles, then omit explicit `--name`/`--names` selections
when calling `lixity characters --project ./novel`. Pass the same root-local
settings as `project_config` to Python APIs; an explicit adapter name list still
overrides the profiles. Review literal aliases rather than mechanically copying
regex syntax, and never use a pronoun such as `I` as an alias for a viewpoint.
Verify the resulting mentions and declared POV separately. This does not edit
the manuscript or infer character presence.

### Manuscript dossier suggestions

`lixity research dossier-drafts` previews character, place and scene entries
using the selected project's settings. It reports the basis for each name
suggestion and where it appears. Use `lixity research dossier-from-manuscript`
with the reviewed draft ID and preview digest when you want to save one.
`lixity about --json` describes the accepted `dossier_drafts` settings.
The [research reference](research/USAGE.md#manuscript-driven-dossier-drafts)
covers the preview, exact place lists, inference limits and saved character
report sections.

### Project word bank

Use the [word bank](WORKSPACE.md#settings-and-interpretation) for
neologisms, specialist vocabulary and intentional spellings. In the
selected project's `lixity.toml`, list forms by language.

```toml
[word_bank]
de = ["Wolkenglas", "Wolkengläser", "Küsten-Kai"]
en = ["Starfell", "O’Lu"]
```

In `pyproject.toml` the equivalent table is `[tool.lixity.word_bank]`.
Supported keys are `de`, `en`, `es`, `fr`, `it`, `nl` and `pt`. Each list
accepts up to 5,000 forms of up to 100 Unicode code points after NFC
normalization. A form contains a letter and may include digits, combining
marks and internal apostrophes or hyphens. Capitalization and apostrophe
variants remain distinct. Duplicate normalized forms keep their first
position. An empty list clears that language.

The bank applies to imported spelling alerts in this project. A form
does not become a motif, pronunciation rule or frequent-word exclusion.
It has no effect on cadence, fragment, tense or word-count measurements.
The plain text export contains one spelling per line for the current
language. Check which import formats your external editor accepts.

### Chapter register settings

In the native workspace, **Project → Settings → Chapter registers** edits named
registers, optional feature bounds and chapter assignments. Since v0.7.4,
feature choices and target rows show the shared units, including per-1,000-word
densities and HD-D's 0–1 scale. The register comparison table links directly
to chapter headings in the manuscript reader (`#ch-N`).

Authors and editors can insert curated starter register templates with one click:
- **Dialogue scene (`dialogue_scene`)**: quoted text 45–85%, ASL 8–16, staccato share 20–55%.
- **Action scene (`action_scene`)**: ASL 7–14, staccato share 25–60%, passive density ≤ 4 / 1,000 words.
- **Reflective narration (`reflective_narration`)**: ASL 16–28, quoted text ≤ 25%, HD-D 0.82–0.95.
- **Epistolary (`epistolary`)**: ASL 16–32, first-person starts 8–35%.
- **Technical / institutional record (`technical_record`)**: ASL 14–28, passive density 5–18 / 1,000 words, nominal style 15–45 / 1,000 words.

#### Editorial threshold presets

Under **Project → Settings → Detection thresholds**, choose from four configurable editorial preset bundles (heuristic starting defaults; statistical error-rate calibration is not established) or keep individual custom values:
- **Balanced review (`balanced`, default)**: `|z*| ≥ 2.5`, `z_strong = 3.5`, Benjamini–Hochberg `q = 0.05`, paragraph severity floor ≥ 2.
- **Developmental editing (`developmental`)**: `|z*| ≥ 3.0`, `z_strong = 4.0`, `q = 0.02`, severity floor 3 (focuses on macro-structural chapter shifts and severe tense friction).
- **Line editing (`line_editing`)**: `|z*| ≥ 2.0`, `z_strong = 3.0`, `q = 0.10`, severity floor ≥ 1 (fine pass surfacing subtle chapter deviations and all paragraph tense notes).
- **Conservative multiplicity (`conservative_by`)**: `|z*| ≥ 2.5`, Benjamini–Yekutieli FDR under arbitrary dependence (`fdr_method = "by"`).

In the CLI, select presets via `--preset {balanced,developmental,line_editing,conservative_by}` across `analyze`, `profile`, `style`, `dashboard`, `pdf`, and `build`. Explicit CLI flags (such as `--z-mild`) override preset values.

<a id="structural-thresholds"></a>

#### Configurable structural thresholds (`[tool.lixity]` / `lixity.toml`)

Edit these values in **Project → Settings → Analysis → Sentence rhythm, dialogue
and word-pattern thresholds** or in root `lixity.toml` or `[tool.lixity]` in
`pyproject.toml`. Apply in the workspace saves changed values to `lixity.toml`.
Use `lixity about --section configuration --json` for the current defaults and bounds.

- `short_sentence_max` (default `6`): upper word limit for staccato sentences.
- `medium_sentence_max` (default `15`): upper word limit for medium sentences.
- `long_sentence_max` (default `25`): upper word limit for long sentences. Longer sentences form a separate group.
- `short_turn_max_words` (default `12`): upper word limit for rapid dialogue turns.
- `long_turn_min_words` (default `80`): lower word limit for extended monologue turns.
- `dialogue_paragraph_share` (default `0.5`): quoted-word share for grouping a paragraph as dialogue. The workspace shows percentages. Enter `0.65` in TOML for 65%.
- `hook_short_sentence` (default `8`): highest word count shown as a short chapter-closing sentence.
- `monotony_min_run` (default `3`): minimum consecutive sentences with identical start token.
- `sticky_min_words` and `sticky_glue_pct`: minimum sentence length and function-word percentage for a review cue. Open a matching sentence to see the counted words in context.

The three sentence limits must increase in order and the short turn limit must
stay below the long turn limit. These settings determine categories and review
cues. Consider the passage and its intended effect when reviewing a match.

#### Set chapter registers

The workspace **Apply** action
rebuilds and saves both tables together in the selected project's `lixity.toml`.
It requires the current project token and preserves newer browser drafts during
pending saves. Resetting detection thresholds does not reset registers.

```toml
[register_profiles.formal]
asl = [15, 35]
passive_density = { lower = 5 }

[chapter_registers]
"2" = "formal"
```

A range may be `[lower, upper]`, a scalar exact target, or a table with `lower`
and/or `upper`. Omit one table bound for an open interval (TOML has no `null`).
Empty profiles label intentional registers without targets. Names must be
nonempty single-line text of at most 100 characters; unknown profiles/features, invalid bounds
and unmatched chapter selectors fail explicitly. Numeric selectors match exactly
one chapter. Otherwise full titles take precedence, then the longest matching
partial title, with lexical order breaking equal-length ties. Number assignments
take precedence over title assignments.

The report lists each target's measured value and `below`, `within`, `above` or
`unavailable` position. The usual chapter measurement floors still apply.
Register assignment expresses author intent; it is not evidence of a stylistic
or factual defect. Scene registers remain separately configured through the
existing `scene_analysis` settings.

### Local repetition echoes

Since v0.7.4, human `lixity motifs FILE` output and the analysis overview also
show **Local phrase echoes**, including local count, chapter and inclusive
chapter-prose word bounds. These remain separate from whole-book repeated phrase
counts. The overview links to the chapter, not an invented exact line anchor.

`lixity motifs FILE --json` and `api.motifs` add `echoes` alongside repeated
phrases and content-word counts. Each echo contains `term`, `chapter`, `count`,
`first_word` and `last_word`. The detector retains the densest local cluster per
term/chapter (earliest tie); its default span is 300 words and its default minimum
is two occurrences. Word offsets are 1-based chapter-prose token positions,
including the final token of the last occurrence. Shifted n-grams are deduplicated
when their recorded occurrences overlap by at least two tokens in the same
repeated passage; independent phrases sharing words remain separate.

The default list shows up to 20 echoes. When eligible rows are omitted, the
terminal and analysis overview show how many results are displayed out of the
total. CLI JSON and the Python API report the exact omitted count in
`meta.echoes_omitted` only when the list is incomplete.

These are lexical review hints: punctuation is discarded during tokenization,
and deliberate repetition is not an error. `echo_window`, `echo_min_count` and
`top_echoes` are keyword arguments of `lixity.motifs.motif_report`; they are not
CLI flags or project configuration keys.

### Publication settings

In the native workspace, open **Project → Settings → A5 book PDF details**. The
disclosure is collapsed initially and disabled without an explicit project.
The inclusion checkbox controls the A5 `book` layout; sheets and analysis
reports omit the imprint. All text fields are optional and empty by default.
Only entered nonempty text is emitted: an enabled, entirely empty configuration
adds no blank imprint page. A single imprint section starts after the title
page; long addresses or credits can flow onto additional pages.

The same fields can be entered in the selected root's `lixity.toml`:

```toml
title = "Example manuscript"
author_name = "Example Writer"

[publication]
enabled = true
publisher_name = "Example Press"
publisher_address = "Example Street 1\nExample Town"
```

These example identities are synthetic. Enter confirmed information for your
own project; Lixity does not derive it from prose, a pen name or a project path.

**Since v0.6.0:** `configuration.publication_schema` in the
[installed configuration metadata](#configuration-corpusconfig) supplies keys,
defaults, text bounds and validation notes from the shared model/field registry.
Its extension annotations describe checks beyond ordinary JSON Schema.

Validation does not verify assigned ISBNs, addresses, rights ownership or legal
completeness. No copyright statement or Deutsche Nationalbibliothek catalog claim
is generated automatically.

#### Germany: print and digital publication

For printed works, imprint requirements depend on the applicable Bundesland.
For example, Bavaria and North Rhine-Westphalia require printer and publisher
names or registered business names and addresses; self-publishing identifies
the author or editor in the publisher role. Enter that identity explicitly,
independently of a display pen name. See [BayPrG Article 7](https://www.gesetze-bayern.de/Content/Document/BayPrG-7)
and [NRW Landespressegesetz § 8](https://recht.nrw.de/lrgv/gesetz/18052021-pressegesetz-fuer-das-land-nordrhein-westfalen-landespressegesetz-nrw/).

Digital provider/website duties are separate from a printed-book imprint.
[MStV § 18](https://www.gesetze-bayern.de/Content/Document/MStV-18) requires
provider name/address information for telemedia beyond purely personal or family
purposes. [DDG § 5](https://www.gesetze-im-internet.de/ddg/__5.html) adds contact
and applicable business disclosures for businesslike digital services normally
offered for payment. Check the actual provider and distribution channel; these
rules do not mean every ebook must contain every website-imprint field. Lixity's
entered publication data does not validate or publish a website imprint.

An ISBN is voluntary. When ISBNs are used, separately available formats such as
print, PDF and EPUB use distinct identifiers; a single digital field describes
only the selected digital edition. See the [German ISBN agency FAQ](https://german-isbn.de/faq/faq-isbn).
Copyright protection generally arises without registration or a notice; an
optional entered rights notice does not establish ownership. See [WIPO's copyright FAQ](https://www.wipo.int/en/web/copyright/faq-copyright).
Legal deposit of print and digital publications is a separate process; saving
metadata or generating a PDF performs no deposit. See [DNBG § 14](https://www.gesetze-im-internet.de/dnbg/__14.html).

The BFSG covers consumer e-book services provided after 28 June 2025. Scope and
exceptions matter, including the microenterprise exemption for services under
§ 3(3). See [BFSG § 1](https://www.gesetze-im-internet.de/bfsg/__1.html)
and [§ 3](https://www.gesetze-im-internet.de/bfsg/__3.html).
Lixity exports A4 document/editorial/sheet/report and A5 book PDFs. These
fixed layouts do not include EPUB, DOCX, custom trim sizes or certified PDF/UA/PDF/X files;
an imprint, searchable text or bookmarks do not establish BFSG compliance.

### Project NDA configuration (`[nda]`)

The [five-field generator](#nda-agreements) works without configuring a store.
Optional project settings select a document language or custom text model:

```toml
[nda]
# language = "de"                    # optional explicit language override
# template = "agreements/nda.txt"     # optional project-owned UTF-8 model
```

`language` takes precedence over the resolved server/project language, then
project configuration and English (`en`, `de`, `fr`, `es`, `it`, `pt`, `nl`).
`template` must identify a nonempty regular UTF-8 file inside the project.
The template and the filled-in UTF-8 text each have a 2 MiB limit. Supported
literal placeholders are
`{{recipient_name}}`, `{{recipient_address}}`, `{{project_title}}`, `{{date}}`,
`{{place}}` and optional `{{project_author}}` (from project-wide `author_name`).
Unknown placeholders are rejected.

## NDA agreements

Under **Project**, open **Confidentiality agreement**. You can do this before
importing a manuscript. Enter the recipient's name, optional **Address**,
**Project name**, **Date** (defaults to the browser's local date) and **Place**. Choose
**Preview** to inspect the plain-language one-page agreement, then **Download
PDF** or **Download text**.

The generated draft covers parties, manuscript title, purpose, ownership and
standard exceptions, term and return/deletion, text-form consent (e.g. email
reply, with no separate handwritten sender signature). The representative line
uses **Author name** from project settings. If blank, fill it in manually.

Generation is completely local and stateless: no server files, recipient
registry or signed-consent records are created, and form values are not saved
across reloads. Native PDF export uses Windows-1252; download UTF-8 text for
characters outside Western Latin. The language setting controls the wording of the template.

## Troubleshooting

This section owns CLI command, configuration and project-selection failures.
For install/service failures see [installation troubleshooting](INSTALLATION.md#troubleshooting);
for reading/review failures see [workspace troubleshooting](WORKSPACE.md#troubleshooting).

| Symptom | Check and next action |
| :--- | :--- |
| `lixity: command not found` | Follow [PATH setup](INSTALLATION.md#cli-current-release). For a checkout, use `.venv/bin/lixity`; for a tool install, confirm `uv tool list`, run `uv tool update-shell` and open a new terminal. |
| `No such file` or no selected manuscript | Check the current directory and quote paths with spaces. Run `lixity project --project PATH`; configure the root-local [default manuscript](#default-manuscript) or pass the file explicitly. |
| Configuration warning or unexpected language | Read the named configuration file and check `meta.language` and active thresholds. `--language en` is explicit; `auto` must be requested. Strict project selection can fail where legacy explicit-file mode warns; see [configuration](#configuration-corpusconfig). |
| All paragraphs are neutral or no tense flags appear | Confirm the analysis language and inspect `profile` evidence. Short text and incomplete heuristic patterns can have no recognized cues; neutral does not establish grammatical consistency. An optional [grammatical model](#grammatical-tense) must be installed and selected explicitly. |
| Appendix or front matter affects measurements unexpectedly | Check chapter headings, `chapter_regex` and `appendix_marker` against the [manuscript format](#manuscript-format--how-to-operate-lixity). |
| Style values show `–` or a layer has no notable rows | Inspect the stated sample size and MAD requirements. Unavailable comparisons differ from measured zero; see [empty and short manuscripts](#unavailable-consistency-and-empty-manuscripts). |
| Saved HTML does not reflect an edit | Re-run `dashboard` or `build` and open the exact output path. Static files are snapshots; live app recovery is described under [source availability](WORKSPACE.md#source-availability-and-saved-analysis). |
| The installed CLI and open app behave differently | Run `lixity doctor` and `lixity service status`. Package installation does not update an already running process; follow [updates and removal](INSTALLATION.md#updates-and-removal). |
| Website export refuses a destination or exceeds a limit | Choose a new output directory. Run [preflight](WORKSPACE.md#check-a-reading-website-before-exporting) and narrow the included publication scope when a disclosed budget is exceeded. |
| Audio or research action is unavailable | Use [audio troubleshooting](AUDIO.md#troubleshooting-and-limits) or [research prerequisites](research/USAGE.md). A static export cannot save local project changes. |

<a id="debug-logging-since-v1190"></a>

### Debug logging

Start with `lixity serve /absolute/path/to/project --debug` or `LIXITY_DEBUG=1`
(`true`/`yes` also work). This enables backend request logging and a browser
debug default. Browser-console `setLixityDebug(true)`/`false` saves an explicit
choice across reloads when local storage works; remove `lixity_debug` to restore
the server/window default. With blocked storage, the choice lasts for the page.
It does not change backend logging; restart with the intended server setting.

The browser logs warnings and errors in normal use. Search timings and API
diagnostics require debug mode. API diagnostics include the request method,
route, status and duration. Backend debug lines carry UTC timestamps. Review
logs before sharing them, since errors may mention local paths or source text.

## Browser workspace bookmarks

The [browser workspace manual](WORKSPACE.md) owns reading, review, project
controls and sharing. Earlier bookmarks lead to the corresponding sections.

<a id="dashboard-workflow"></a>

- <a id="a-connected-first-session"></a>[A connected first session](WORKSPACE.md#a-connected-first-session)
- <a id="inspect-project-structure"></a>[Inspect project structure](WORKSPACE.md#inspect-project-structure)
- <a id="download-a-manuscript-pdf-since-v240"></a><a id="download-a-manuscript-pdf"></a>[Download a manuscript PDF](WORKSPACE.md#download-a-manuscript-pdf)
- <a id="export-a-reading-website"></a>[Export a reading website](WORKSPACE.md#export-a-reading-website)
- <a id="include-existing-chapter-recordings-unreleased"></a><a id="include-existing-chapter-recordings"></a>[Include existing chapter recordings](WORKSPACE.md#include-existing-chapter-recordings)
- <a id="curate-a-reader-publication"></a>[Curate a reader publication](WORKSPACE.md#curate-a-reader-publication)
- <a id="sharing-limits-and-automation"></a>[Sharing limits and automation](WORKSPACE.md#sharing-limits-and-automation)
- <a id="check-a-reading-website-before-exporting"></a>[Check a reading website before exporting](WORKSPACE.md#check-a-reading-website-before-exporting)
- <a id="start-a-review-since-v230"></a><a id="start-a-review"></a>[Start a review](WORKSPACE.md#start-a-review)
- <a id="read-a-dossier-beside-the-manuscript-since-v240"></a><a id="read-a-dossier-beside-the-manuscript"></a>[Read a dossier beside the manuscript](WORKSPACE.md#read-a-dossier-beside-the-manuscript)
- <a id="link-a-manuscript-quote-to-a-claim-v030"></a><a id="link-a-manuscript-quote-to-a-claim"></a>[Link a manuscript quote to a claim](WORKSPACE.md#link-a-manuscript-quote-to-a-claim)
- <a id="reading-paragraphs-since-v230"></a><a id="reading-paragraphs"></a>[Reading paragraphs](WORKSPACE.md#reading-paragraphs)
- <a id="searching-the-manuscript"></a>[Searching the manuscript](WORKSPACE.md#searching-the-manuscript)
- <a id="source-availability-and-saved-analysis"></a>[Source availability and saved analysis](WORKSPACE.md#source-availability-and-saved-analysis)
- <a id="style-area-since-v230"></a><a id="style-area"></a>[Style area](WORKSPACE.md#style-area)
- <a id="settings-and-interpretation"></a>[Settings and interpretation](WORKSPACE.md#settings-and-interpretation)
- <a id="style-space-navigation"></a>[Style-space navigation](WORKSPACE.md#style-space-navigation)

## Audio bookmarks

The [audio manual](AUDIO.md#getting-started) owns recording, voice profiles,
direction, synthesis and playback. See the [project pronunciation
dictionary](AUDIO.md#project-pronunciations) for engine-specific routes.

<a id="audio-commands-and-workflows"></a>

- <a id="audio-export-and-external-providers-unreleased"></a><a id="audio-export-and-external-providers"></a>[Audio export and external providers](AUDIO.md#audio-export-and-external-providers)
- <a id="inspect-and-compare-externally-generated-audio-unreleased"></a><a id="inspect-and-compare-externally-generated-audio"></a>[Inspect and compare externally generated audio](AUDIO.md#inspect-and-compare-externally-generated-audio)
- <a id="audio-status"></a>[Audio status](AUDIO.md#audio-status)
- <a id="lixity-read-aloud"></a>[lixity read-aloud](AUDIO.md#lixity-read-aloud)
- <a id="author-voice-recording-and-listening"></a>[Author voice recording and listening](AUDIO.md#author-voice-recording-and-listening)
- <a id="experimental-qwen-voicedesign"></a>[Experimental Qwen VoiceDesign](AUDIO.md#experimental-qwen-voicedesign)
- <a id="experimental-coqui-and-openvoice-audio-unreleased"></a><a id="experimental-coqui-and-openvoice-audio"></a>[Experimental Coqui and OpenVoice audio](AUDIO.md#experimental-coqui-and-openvoice-audio)
- <a id="experimental-reference-voices"></a>[Experimental reference voices](AUDIO.md#experimental-reference-voices)
- <a id="microphone-settings-and-calibration-audio-microphone-audio-calibrate-audio-reference-record"></a>[Microphone settings and calibration (audio-microphone, audio-calibrate, audio-reference record)](AUDIO.md#microphone-settings-and-calibration-audio-microphone-audio-calibrate-audio-reference-record)
- <a id="manuscript-teleprompter-direction-cues-phonetics-and-synchronized-dossier-images"></a>[Manuscript Teleprompter: Direction cues, phonetics, and synchronized dossier images](AUDIO.md#manuscript-teleprompter-direction-cues-phonetics-and-synchronized-dossier-images)
- <a id="audio-and-video-playback"></a>[Audio and video playback](AUDIO.md#audio-and-video-playback)
- <a id="retained-f5-tts-profiles-unreleased"></a><a id="retained-f5-tts-profiles"></a>[Retained F5-TTS profiles](AUDIO.md#retained-f5-tts-profiles)
- <a id="ims-toucan-phonetics-and-structured-direction-unreleased"></a><a id="ims-toucan-phonetics-and-structured-direction"></a>[IMS-Toucan phonetics and structured direction](AUDIO.md#ims-toucan-phonetics-and-structured-direction)
- <a id="single-narrator-and-delivery-variation"></a>[Single narrator and delivery variation](AUDIO.md#single-narrator-and-delivery-variation)
- <a id="check-narration-continuity-before-a-chapter-render"></a>[Check narration continuity before a chapter render](AUDIO.md#check-narration-continuity-before-a-chapter-render)
- <a id="passage-direction"></a>[Passage direction](AUDIO.md#passage-direction)

## Development

Use [CONTRIBUTING.md](https://github.com/mfahsold/lixity/blob/main/CONTRIBUTING.md)
for checkout setup, supported checks, browser suites and documentation generation.
`make help` lists the maintained entrypoints.

## License

GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later) – see [`LICENSE`](https://github.com/mfahsold/lixity/blob/main/LICENSE).
Commercial licensing on request: mfahsold@googlemail.com.

<a id="verified-project-backup-unreleased"></a>
<a id="verified-project-backup"></a>

## Verified project backup

For a multilingual project, add `--include-manuscript-editions` to include
registered manuscript files, root project settings and saved chapter reviews.
Audio and recovery options still apply to the explicitly selected manuscript.
In development builds, add `--include-submissions` to retain that manuscript’s
private submission documents and correspondence in the backup.

Use `lixity project-backup --project ./book --manuscript manuscript.md --output ./book-backup`
and `lixity project-restore --from ./book-backup --to ./restored-book` for an
explicit saved-file backup with verified restoration. Stop project writers first.
Select project settings and attachments explicitly. The
`--include-recovery` option retains previous text versions and unresolved
server-side drafts for the selected manuscript. See [Project backup](PROJECT_BACKUP.md)
for supported bundle versions, inventory boundaries and failure behavior.

### Analysis of registered language editions

Choose a registered edition in `analyze`, `profile`, `style`, `motifs`,
`dialogue`, `pacing`, `scenes` or `showing` with `--edition ID` in place of
the file argument. Use the root selected by `--project` or the current directory.
The same settings apply when the input file matches the registered path.
An explicit `--language` overrides the language for that invocation.

```toml
language = "de"
appendix_marker = "## Anmerkungen und Literaturverzeichnis"

[manuscript_editions.en]
path = "translations/en.md"
title = "English edition"
language = "en"
appendix_marker = "## Notes and Bibliography"
```

Omit the edition's `appendix_marker` to inherit the project setting. Set it
to `""` to include content through the end of that edition. `analyze` warns
on stderr when an explicitly configured marker has no match. The reported
measurements then include text through the end. For a registered edition,
`analyze --json` records the edition ID, project-relative path and SHA-256 of
the input file bytes under `meta.manuscript`. `meta.language` records the
effective analysis language. The `--edition` flag requires a build that lists
it in `lixity analyze --help`.

#### Different reading rules for each edition

Does your narrator speak for a group? In project settings, open **Sentence
rhythm, dialogue and word-pattern thresholds**. Compare the counts for **I**
and **I, We** before applying a change. For “I wait. We leave. We’re home.”
the first option counts one of three sentences and the second counts all three.
The choice applies to the language of the displayed analysis. Projects with
a custom list keep it until you explicitly select a preset.
Top-level cue patterns and opening words apply to the root language. Named
editions in another language use their own table or the language defaults.
Revision comparisons track the selected rules. Hiding frequent words only
changes the displayed list.

To set the same choice for English and German by hand, add these tables to the project's
`lixity.toml` and reopen the manuscript.

```toml
[cue_patterns_by_language.en]
first_person_starters = ["I", "We"]

[cue_patterns_by_language.de]
first_person_starters = ["Ich", "Wir"]
```

The first-person opening rate now includes the plural in those editions.
Other languages keep their existing settings. Compare drafts using the same
lists. The default lists count singular forms.
In an editable project, open the analysis settings and expand the sentence
rhythm and dialogue thresholds. Choose **Custom list** for first-person
openings. Separate words with spaces, commas or line breaks. Save list edits
before switching to a different explicit language. Choose
**Apply** to save the list for the current analysis language and recalculate
the count. The count shown while editing belongs to the last analysis.
An empty list turns off matching. Choose a preset to restore its words.
Changing other settings leaves the saved list intact.

For advanced use, each table also accepts `dialogue_regex`,
`filter_verbs_regex`, `passive_regex`, `nominal_regex`, `adjective_regex`,
`sensory_regex`, `praesens_regex` and `praeteritum_regex`. Each expression
replaces that field completely. An empty expression disables its matches.
Leave a field out to inherit its project expression or language default.
Setting **either** tense expression switches **both** tenses to independent
pattern matching. Even copying the default past pattern can change the
present count because the analysis stops resolving compound forms. A
grammatical tense model cannot be combined with these expressions.

Preview the effect on the selected manuscript before editing the project.
This example tests a deliberately narrow English past pattern.

```sh
lixity profile --project ./novel --language en --preview-past-regex '\b(was|were)\b'
```

Use `--preview-present-regex` to test the present pattern alone or supply
both options together. An empty string disables matches for that tense.
Compare `current` and `proposed`, then read `chapters.by_field.dominant` for
the number of chapters whose dominant tense changes. The preview prints a
JSON summary and leaves your manuscript, settings and review decisions intact.

Lixity selects the table by analysis language, including after explicit
automatic detection. Use `generic` for inconclusive detection. An explicit
Python keyword argument takes precedence over that table. Lixity validates
all language tables so a typo in a translation can be fixed before switching
editions. The tables belong to the selected project root and can also live
under `[tool.lixity.cue_patterns_by_language.en]` in its `pyproject.toml`.

#### Signal keywords by language

Define project-specific thematic patterns for each analysis language. The
selected language's table replaces the flat signal rules in full.

```toml
[signal_keywords_by_language.de]
Port = '\bHafen\b'

[signal_keywords_by_language.en]
Port = '\bharbour\b'
```

In a project with an explicit language, the older `[signal_keywords]` table
applies to that language. When selecting a registered edition by ID or file path, Lixity retains
the original project language for these rules, with English as the
default if the root has no language setting. For named editions in an
auto-detected project, use the language-keyed tables. A standalone analysis
with unconstrained legacy patterns continues to use them on the supplied
text. An explicit Python `signal_keywords` argument takes precedence.

An empty result in `signal_counts` and the chapter's `signal_matches`
means no rules were active. A named zero means an active expression had
no matches. An explicitly empty language table disables the legacy rules
for that language.

#### Motifs across editions

Give a shared motif a language-specific search pattern in project settings.
Names without an override retain the shared pattern. The motif report includes
the expression actually used.

Lixity checks every language table when saving these settings or using
the project's motifs. For example, a mistyped `ed` instead of `de` or an
invalid French pattern also stops analysis of the English edition. Correct
the reported entry in the project file. An explicit set of replacement
motifs bypasses the project's motif tables for that run.

```toml
[motif_regexes]
Door = "Tür"

[motif_regexes_by_language.en]
Door = "door|doorway"
```


### Review changes and prepare an excerpt

`lixity diff BASE TARGET --language de` reports chapter movement, changes to the measured
values and changes to the parsed chapter title or body independently. Word replacements
are available for file comparisons when the differing spans fit the alignment budget.
Older snapshots carry a normalized word hash. Different word hashes establish a change;
equal word hashes alone leave the exact text status unknown.

For a line-sensitive dialogue or poem, enable **Keep source line breaks** in project settings or set `preserve_line_breaks = true` at the
top level of the project's `lixity.toml`. Reader paragraphs and book PDF paragraphs
then retain ordinary source line breaks. The default folds soft wraps.

For a reading, start with the first line you want the audience to hear.
Read the selection aloud without the preceding paragraph. If a listener
would have to guess who “she” is, try starting one sentence earlier.
Compare that opening with the shorter one before changing the manuscript.

The dedicated excerpt dialog and `lixity excerpt` command are available
in the development build. In 0.9.5, copy the passage into a separate
document and review it there.

Changing the context, marks, evidence or format clears the previous preview.
Wait for the new text before copying or saving. If the preview fails, adjust
the options and try again. If the project or manuscript version has changed,
reopen the passage and select it again.

Check the exported copy itself for surrounding paragraphs, marks and evidence
you meant to keep private. Keep a note of the version you reviewed so you
can check any later edits before reusing the passage. The
[excerpt contract](AGENTS.md#37-excerpt-contract-lixity-excerpt1) describes
how Lixity identifies the source and selected paragraph.

Before sharing a capped website, check the preflight list of complete dossiers.
A chapter gate determines which dossier entries are included. A complete entry can
contain material from later chapters. Select a reviewed section or a separate excerpt
profile to limit what readers receive. The preflight does not evaluate plot content.

Claim search and revision details pair the author assessment with counts of active
evidence links pinned to that claim revision. The project-wide claim matrix groups
links by claim identity across revisions. Contextual links provide background;
only the supports role contributes to the supporting-link count.

## Review quotations from the command line

Run the first command to inspect contexts, then substitute a passage ID and
revision from that result in the second command.

```sh
lixity analysis-review --project PATH --quotes --json
lixity analysis-review --project PATH --quotes --quote-id ID --classify book --revision HASH --json
```

Select a specific edition with `--manuscript`. Repeat `--quote-id` for a batch.
Choices are `speech`, `thought`, `written`, `book`, `music`, `lyrics`, `work`, `emphasis`,
`other`, `unclear`, `reset` and `undo`. Use the latest returned revision.
To replace the book cues for German in a project's lixity.toml, for example,
set `book = ["Roman", "Novelle", "Buch"]` under `[quotation_cues.de]`.
Each cue must be a single word unique across categories. An empty list
disables that category's cues. The [automation contract](AGENTS.md#quotation-review)
covers MCP and local HTTP.

Use an explicit work cue in a Markdown footnote or reference entry, such as
`[^1]: Duo Blue – “North Wind” (song)`. Under a heading matching a work
cue, such as `## Music` with a configured English `music` cue, an entry
like `- Duo Blue – North Wind` also works. The reviewer looks for the same
title in quotation marks or single Markdown emphasis. A nearby artist name
can resolve competing references. Only the selected manuscript is scanned.

Confirming a work title can suggest the same category for other quoted
occurrences without a local cue. Check each context before saving.
Use `lyrics` for quoted lines of a song and `music` for its title.

## Literary traces in the local workspace

This section describes the editable workspace in the development checkout.
The [v0.9.8 release](https://github.com/mfahsold/lixity/releases/tag/v0.9.8)
predates these tools. The public workshop and example reports offer
standalone reading and revision exercises.

In the analysis overview, expand **Revisions** in the chapter matrix.
Under **Explore patterns**, open **Rhythm** in sentence rhythm, **Language cues**
in surface signals, **Phrase patterns** and **Motifs** in motifs and repetitions,
or **Ending echoes** in scenes. The tool reads the saved edition on demand. Save edits
and refresh the analysis first. No upload or language model is required.

- **Revisions** compares the current full text with an earlier editor snapshot.
  Choose a date and digest, then a changed chapter. Select a changed scene
  position to compare its rhythm. The paragraph selector covers the whole
  chapter. It shows earlier and current paragraph ranges and word counts.
  Open the first current paragraph and step through its change with the arrows.
  Deletions have no current destination. Full-text values follow below.
  Each pair of bars shares a scale within its row.
  The lighter bar is the earlier version. A dash means no measurement.
- **Rhythm** switches between chapters, explicit scenes and chapter ranges.
  Compare two inclusive ranges using their total counted words per sentence
  and short sentences as a percentage of all counted sentences. A change in
  that share is given in percentage points. The ranges use the current short
  sentence limit. Choose a bar in the chapter or scene view to
  read the opening and closing sentences. Each has its own manuscript link.
  Use the arrows to step through the marked passages and close to return
  to the control you used. If a location cannot be verified it stays unavailable.
- **Phrase patterns** gathers repeated word pairs and two words separated
  by one to three variable words. Compare the first and last examples side by side.
- **Language cues** separates quotations from surrounding prose. Try a reading
  for each example. Choose **Save decision** to retain your reading in this project.
- **Motifs** includes configured terms, aliases and motif patterns. A term with
  a dossier link can open that dossier beside the manuscript in a research
  workspace. Type literal variants separated by `|` to explore a connection,
  for example `brass key | spare key`. Search for a project motif by name or by an
  alternative assigned to one term to see its nearby words and dossier first.
  When project terms share an alternative, the literal result appears first
  and you can choose a term explicitly. The selector identifies results with
  the same name by how they were found.
- **Ending echoes** finds phrases and words that return in the final chapter.
  Use the chapter buttons to focus examples. Read both contexts before
  deciding whether a detail has changed meaning or a question is resolved.

Open the status on a passage card to mark an example as reviewed, keep it
intentionally or leave it open. Save before changing the selection. The
counts describe the examples in this group. A unique unchanged paragraph
can keep its decision after a move. **Review again** means the location or
wording needs another look. Different editions have separate decisions.

Open **Saved reading decisions** from the analysis result or under
**Review passages**. Filter the saved decisions for this edition by status.
The list includes decisions from outside the current examples. Open the
status on a verified passage to update its decision in the list.
**Show in manuscript** opens its location. **Add to dossier** stages it
with its saved reading. For entries that need review, the list
shows the previous choice and why the passage needs another look. A different
paragraph occupying the old position is a candidate for review. A saved
identical paragraph can follow a move when it is unique in both versions.

The [author decision](WORKSPACE.md#review-literary-evidence-across-revisions)
action on selected text can also record intentional wording, meaning,
repetition, chronology and translation choices. Setting aside a recurrence
collapses examples with that exact span in the phrase, motif and ending views.
Counts remain unchanged. Withdraw the decision to show the example again.

With a verified passage highlighted in view, open **Write** from the
manuscript toolbar. After saving and closing Write, the reader returns to the
passage if it can verify its new location.

If another session saved a decision first, Lixity reloads the review state
when the analysis still matches. Check the refreshed status and your
current choices before saving again. If the review file cannot be read,
open passages in the analysis as usual and resolve the file issue before
recording a decision.

**Add to dossier** lets you choose an existing project dossier. Check the
preview, edit the dossier text to add your observation and save the revision.
The reference line records the project archive, edition, saved revision,
projected paragraph and character range. Keep it intact. The workspace
dossier reader verifies those fields before opening the passage. References
from older builds show **Review again**. Reopen the example and add it to
the dossier again to confirm a new reference. A cancelled draft leaves the
dossier unchanged. If the dossier changes while you choose it, reopen
**Add to dossier** to load the latest version for review.

In motifs and ending echoes, choose an earlier example to compare with
the return. When several examples come from the last chapter, you can
also select the ending passage. Nearby words describe the local vocabulary
in sampled chapters. For saved revisions, **Possible scene alignment**
compares earlier and current scene numbers connected by preserved text.
**Same scene position** compares slots by ordinal, including when their
content differs.
A plus sign groups scenes on one side of a split or merge.

Use the arrows beside the results list to move through filtered patterns,
language cues, motifs or ending echoes. The first and last sampled passages
appear together. Expand **Examples** for the passages in between, or choose
a chapter to reveal its example. Closing the manuscript highlight returns
you to the example with the filter and your current readings intact.

The arcs connect chapters represented in the examples. The bars show their
occurrence counts. A selection of examples can omit intermediate chapters.
See [methods](METHODS.md#literary-traces) and [limits](STABILITY.md#literary-traces).
