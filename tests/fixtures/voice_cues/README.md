# Reviewing chapter range cues

Each record concerns **one** reading of one supplied sentence. Rate the
specified cue from that sentence alone. Use these criteria for both languages.

- **Fragment** covers an independently presented phrase or elliptical utterance.
  Exclude complete imperatives, isolated interjections and broken sentence splits.
- **Correction** requires a speaker or narrator to revise their own wording or
  assertion. A simple denial, contrast or disagreement does not suffice.
- **Explanation** requires an expressed reason, consequence, purpose or clarifying
  restatement. A purely temporal link or mention of a reason is insufficient.

Mark genuine ambiguity, inadequate context or unreliable boundaries as unknown.
These decisions concern the occurrence of a cue. They say nothing about the
quality of the writing.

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

For the latter two sets an AI first selected and labeled cases. A second
AI pass rated shuffled sentences without initial labels, reasons, predictions
or set names. Both used the same model family. Neither replaces human review.
`expected` and `review` retain the readings, including uncertainties. The
older regression set has only `expected`.

## Reproduce the counts

From the checkout run the evaluator against the package on the Python path.

```sh
PYTHONPATH=src .venv/bin/python scripts/evaluate_voice_cues.py
```

The evaluator puts each sentence in its own temporary chapter and calls the
reader's literary traces report. It checks chapter order and records fixture
digests. The outcome arrays follow file order within each language. An unknown
rating takes precedence, then disagreement, then failure to map exactly one
sentence. These outcomes stay outside the confusion matrix. Only the requested
cue is scored. Read each cue and language separately before pooling.

Precision is TP / (TP + FP), recall is TP / (TP + FN), and F1 is
2 TP / (2 TP + FP + FN). A zero denominator yields null. The deliberate
mix of examples changes precision. Neither this test nor an aggregate F1
estimates performance on an unseen book.

## Blind review

Generate a separate sheet for each reviewer. Give reviewers the criteria above
and their sheet only. Keep completed sheets outside the checkout.

```sh
PYTHONPATH=src .venv/bin/python scripts/evaluate_voice_cues.py --blind > /tmp/voice-sheet.json
PYTHONPATH=src .venv/bin/python scripts/evaluate_voice_cues.py --ratings /tmp/voice-sheet.json
```

Between commands replace every blank `rating` with JSON `true`, `false` or
`null` (unknown). Leave IDs and probes intact. Order is unrestricted. A
supplied sheet replaces both stored judgments for that run. Preserve independent
ratings before adjudicating differences. Validate on new texts with unseen
authors, multiple genres and naturally occurring negatives before making
claims about literary voice. Include enough actual repairs in both languages.
