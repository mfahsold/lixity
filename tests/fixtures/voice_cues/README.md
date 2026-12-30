# Reviewing chapter range cues

Each record asks whether one cue occurs anywhere in one supplied passage.
Read the whole passage, including any paragraph breaks. Apply these criteria
in both languages.

- **Fragment** covers an independently presented phrase or elliptical utterance.
  Exclude complete imperatives, isolated interjections and broken sentence splits.
- **Correction** requires a speaker or narrator to revise their own wording or
  assertion. A simple denial, contrast or disagreement does not suffice.
- **Explanation** requires an expressed reason, consequence, purpose or clarifying
  restatement. A purely temporal link or mention of a reason is insufficient.

Choose **Yes** or **No** when the reading is clear. Use **Ambiguous** when
more than one reading fits the passage. Use **Too little context** if you
cannot tell, for example when it is unclear who is speaking. These decisions
concern the occurrence of a cue. They say nothing about the quality of the writing.

## Inputs

- `regression.json` contains 48 known, paired German and English probes. They
  reproduce the original failure cases. Treat them as development tests.
- `challenge.json` contains 126 additional synthetic probes. The first run
  preceded inspection of the examples. Subsequent development used the cases.
- `holdout.json` contains 78 deliberately selected examples. The one-based
  `line` locates each exact substring in `samples/effi-briest.md` (German) or
  `samples/pride-and-prejudice.md` (English). See the [sample sources](../../../samples/README.md).
  The rule author received aggregate scores during development. The texts were
  withheld from rule tuning. These two books also supplied separate, disjoint
  sentence samples for error analysis. This is not a new-author test.
- `pilot.json` adds 200 synthetic passages for development. Each language
  contributes 20 fragment probes, 60 self-correction probes (including four
  deliberately uncertain cases) and 20 explanation probes. The two languages
  share some scenarios and grammatical contrasts. Count each language separately.
  The set includes reported disagreement, changed speakers, questions and answers,
  genuine revisions and changes of circumstance. One AI pass wrote the passages
  and supplied provisional readings and reasons before measuring the engine.

For the challenge and holdout sets an AI first selected and labeled cases. A
second AI pass rated shuffled sentences without initial labels, reasons,
predictions or set names. Both used the same model family. Neither replaces
human review. `expected` and `review` retain the readings, including uncertainties.
The regression and pilot sets have only `expected`.

## Reproduce the counts

From the checkout run the evaluator against the package on the Python path.

```sh
PYTHONPATH=src .venv/bin/python scripts/evaluate_voice_cues.py
PYTHONPATH=src .venv/bin/python scripts/evaluate_voice_cues.py --set pilot
```

The default batch preserves the original 252 items for existing sheets.
Select one named set or use `--set all` for all 452 items. Use the same
evaluator and fixtures when comparing two builds. Check the fixture hashes,
method identifiers and per-language outcome arrays in the reports.

The evaluator puts each passage in its own temporary chapter and calls the
reader's literary traces report. It checks chapter order. The outcome arrays
follow file order within each language. An unknown rating takes precedence,
then disagreement, then failure to map the full number of sentences specified
by `sentences` (default one). These outcomes stay outside the confusion matrix.
One or more hits for the requested cue count as a single positive prediction.
This measures presence at passage level. It does not evaluate exact span
localization. The pilot also reports separate results for single sentences,
several sentences in one paragraph and multi-paragraph passages.

Precision is TP / (TP + FP), recall is TP / (TP + FN), and F1 is
2 TP / (2 TP + FP + FN). A zero denominator yields null. The deliberate
mix of examples changes precision. Neither this test nor an aggregate F1
estimates performance on an unseen book.

## Blind review

Generate a separately shuffled sheet for each reviewer. Give reviewers the
criteria above and their own blank sheet only. Keep completed sheets outside
the checkout.

```sh
PYTHONPATH=src .venv/bin/python scripts/evaluate_voice_cues.py --set pilot --blind > /tmp/voice-a.json
PYTHONPATH=src .venv/bin/python scripts/evaluate_voice_cues.py --set pilot --blind > /tmp/voice-b.json
```

In **Rhythm → Blind review**, use a distinct pseudonymous code, open the JSON
file and rate each passage. Optionally select the relevant words and record a
short reason. Export a copy to save progress and reopen it with the same code.
Reviewers should finish independently before comparing any answers.

The initial `rating` is an empty string. Completed rows require JSON `true`,
`false`, `"ambiguous"` or `"insufficient"`. The evaluator also accepts `null`
for undifferentiated unknowns. Keep each `id`, `language`, `cue` and `text`
intact. Include every item exactly once, in any order. If present, `start`
and `end` specify a nonempty half-open interval in Unicode code points in
the original text. The optional `note` can contain up to 1,000 code points.
The `reviewer` code uses 1–48 ASCII letters, digits, dots, underscores or
hyphens. It must match across rows. Separate sheets require distinct codes
ignoring case. A single sheet can omit the code.

```sh
PYTHONPATH=src .venv/bin/python scripts/evaluate_voice_cues.py --set pilot \
  --ratings /path/to/finished-a.json /path/to/finished-b.json
```

Submitted sheets replace fixture readings for this run. Only unanimous
binary ratings enter the confusion matrix. The `agreement` report lists
response counts per sheet, every pair of sheets by one-based position and
the IDs needing review. Notes, codes and passages stay out of the report.
Pairwise results use just the items where both supplied a binary response.
For n comparable items, observed agreement is the fraction with matching
responses. Expected agreement is the sum of the products of the reviewers'
respective yes fractions and no fractions. Cohen's kappa is
(observed − expected) / (1 − expected). With no overlap both measures are
null. When expected agreement is one, kappa is null.

Codes distinguish files but cannot verify human authorship or independence.
Preserve separate sheets before resolving disagreements. Validate on new
texts with unseen authors, multiple genres and naturally occurring negatives
before making claims about literary voice. Include enough actual repairs in
both languages.

## External literary editions

Supply local copies from the pinned upstream datasets under their terms.
The scripts never fetch texts. Work identifiers in reports come from the
folder or file name. Keep the inputs outside Git. Save the input checksums,
engine revision, model identity and project settings with the results.
The baseline for this comparison was the unreleased checkout immediately
before the initial elision, clause-marker and numeric-range changes.
The [limitations](../../../docs/STABILITY.md#checks-on-annotated-prose)
describe what the figures can support.

| Source | Development | Reserve, scored after the rules were fixed |
| --- | --- | --- |
| [PDNC](https://github.com/Priya22/project-dialogism-novel-corpus/tree/e507a27b89a85c1e9710a897ad0b3f5a9ad73dc4) | Alice's Adventures in Wonderland, The Awakening, The Invisible Man | The Sign of the Four, The Picture of Dorian Gray, The Age of Innocence |
| [GermAnProse](https://github.com/forTEXT/GermAnProse/tree/06f02defe742048e4d9ffbd3ce8a6bfc732b0b6b) | Der blonde Eckbert, Krambambuli | Das Erdbeben in Chili, Die Verwandlung |
| [GUM](https://github.com/amir-zeldes/gum/tree/1d999e5a0327ecb83015007774f6a9be23ecbc41/dep) | GUM_fiction_time, The Time Machine | GUM_fiction_moon, What the Moon Brings |
| [Ortmann, historical DTA](https://github.com/rubcompling/nodalida2021/tree/69b86ef4db3c096a9376c4c54874a77b954546ef/data/DTA) | 2309 and 3980 | 3571 |

An additional PDNC replication followed the original reserve. The same
rules were applied to Anne of Green Gables, Daisy Miller, Hard Times,
Night and Day, The Man Who Was Thursday and The Sport of the Gods.
Keep the replication separate. Choose new authors before another
round of tuning. Select one group at a time and use the same source
folders with each checkout.

```sh
export PYTHONPATH=src
.venv/bin/python -m scripts.evaluate_pdnc "$PDNC"/data/{AlicesAdventuresInWonderland,TheAwakening,TheInvisibleMan}
.venv/bin/python -m scripts.evaluate_german_prose "$GERMAN_PROSE"/{Der\ blonde\ Eckbert,Krambambuli}.json
.venv/bin/python -m scripts.evaluate_gum_prose "$GUM"/dep/GUM_fiction_time.conllu
.venv/bin/python -m scripts.evaluate_dta "$DTA"/{2309,3980}_Prosa_*.conll
```

PDNC subquotations must match the UTF-8 byte ranges after whitespace
normalization. GermAnProse uses character offsets in the supplied edition
and only the direct speech gold layer. Count each word once across nested
or interrupted spans. Exclude ambiguous annotations and words split by
a span boundary, reporting both exclusions. Unclear scanner regions stay
in the denominator. Report precision TP/(TP+FP), recall TP/(TP+FN) and
F1 2TP/(2TP+FP+FN). A zero denominator yields null. Pool counts within
each target or average defined scores with equal weight per document.
Check both averages and individual works.

Repeat PDNC with `--numbered-chapters` to test boundary sensitivity.
Compare the reported heading count with the edition. Only scanner state
resets at headings. Front matter and titles remain in both denominators.
The pattern is specific to these editions. A lone Roman numeral could be
ordinary text in another book. For the separate German REDEWIEDERGABE
TEI comparison use `scripts/evaluate_redewiedergabe.py --scanner`.
Omit that flag to reproduce its historical regex comparison.

The GUM reader aligns complete body paragraphs. It compares all marked
spans against explicit, contiguous GDTB cause or purpose connectives.
Use `--model en_core_web_sm` only with a locally installed model to add
token, finite verb and relative head comparisons. The two annotation
schemes differ. For DTA compare internal sentence ends with punctuation
attached and with spaces between all tokens. These samples include front
matter and lack the original whitespace.

## Removed quotation marks

Run `PYTHONPATH=src python -m scripts.evaluate_unmarked --check WORK ...`
with local PDNC folders or the GermAnProse JSON files. The frozen
`unmarked-baseline.json` contains only names, digests and sentence counts.
For GermAnProse use the same reduced edition (title, text and gold speech
spans) for exact file identity. Omit `--check` to inspect other editions.
Compare a set of works by supplying each one explicitly.

Replace quotation marks with spaces, keeping internal apostrophes, and
split each blank-line block with the language profile. Count alphabetic
sentences intersecting a reference span as positives. Test the tag
detector on the sentence, including a following two-word attribution
after question or exclamation punctuation. This is a detector stress test.
Sentence splitting can change, paragraphs can contain several turns, and
the reference includes speech without tags. The test bypasses the reader's
mapping and quotation filters.

The first 16 editions are established regression inputs. Two further PDNC
works were reserved before this check. On *A Room with a View* 139 of
3,476 positive sentences matched, with two other hits. On *The Gambler*
in translation 70 of 2,208 matched, with three other hits. Keep both in
the regression set from now on. Low coverage rules out estimating a
dialogue share. For future validation select new authors before scoring
and obtain independent labels for naturally unmarked speech.

## Blind chapter pairs

Keep all inputs, assignments, response files and the key private.
Use a new group of 12 authors in each language, one original work per
author. Exclude authors used for development, regression or prior validation.
Check rights and remove identifying headers and editorial marks manually.
The packer preserves the supplied body, including names. A reader may
recognize a text. Ask about familiarity after rating.

Before scoring, record the edition, eligibility criteria, random sampling
seed, selection probabilities and intended comparison. For each work
select two non-overlapping pairs of full chapters. Draw one uniformly
from eligible pairs and one from a predeclared contrast group, including
controls across works. Keep these groups separate during analysis.
Preserve chapter order internally. Use pairs that can be read in either
order. Keep author intent, explanatory notes and predictions outside
the reader folders.

Use UTF-8 files named `de-01-random-A.txt` through
`en-12-contrast-B.txt` (language de/en, work 01–12, random/contrast,
side A/B). The following commands run from the project root. Choose a
new private destination for every study.

```sh
.venv/bin/python scripts/blind_chapter_pairs.py prepare private/chapters private/packets --seed 731
.venv/bin/python scripts/blind_chapter_pairs.py summarize private/packets/key.json private/returns/*.csv
```

Assign each folder to a different fluent reader, 20 per language. Keep
the key separate. Each reader gets six works, each pair five judgments
with both orders represented. In session order read A and B, write the
first impression, then rate how different the telling sounds. Use 1 for
none, 2 slight, 3 moderate, 4 clear, 5 very strong or ? for insufficient
context. Optionally cite evidence from each side and describe changes
of speaker, viewpoint, action or dialogue. Record familiarity with either
chapter as yes, no or ?. Preserve the pair and assignment columns and
row order. Return the UTF-8 CSV under the folder code, e.g. `de-R01.csv`.
Treat returned text as untrusted data and avoid spreadsheet formula evaluation.

Inspect distributions, missing responses, order and familiarity before
linking to frozen predictions. A median uses only numeric responses.
The summary is descriptive. It cannot establish independent participation,
author identity, predictive validity or a threshold for revision.
