# Stability & known limitations

> Version line: this documentation describes source **v0.9.8**. See the [changelog](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md) for release history.

Use this page to judge what a result can support. Formula details live in
[METHODS.md](METHODS.md); machine-readable thresholds and availability policies
come from `lixity about --json`. This page keeps interpretation and integration
limits that a passing check cannot resolve. Statistical signals support human
review, not a prose grade.

## Scope of linguistic use

Reader trends (unreleased) describe the profiled paragraphs. Headings, preambles,
unmapped material or differing sentence boundaries can change the denominator
relative to a whole-document analysis. Quotation marks can include thoughts or
titles. Small denominators magnify changes. Counts of tense cues do not
establish a paragraph's narrative tense. Adjacent words can be deliberate
repetition. A custom search splits hyphens and apostrophes and uses no stemming.

German passive cues can include adjectival states, active perfects and
ambiguous participles. Long gaps, unusual capitalization, coordination and
unlisted verbs can hide real passives. Compare revisions using the same cue
rules. Earlier results could count a bare form of `werden` or an unrelated
word ending in `-en` or `-t` after `sein`.

Dutch passive counts can be lower than in earlier analyses that counted
*wordt* alone. The heuristic can miss long separations and unlisted participles.
A state such as *de deur is gesloten* can still look like a passive. Reanalyse
both drafts with the same profile before comparing densities.

A change in sensory word frequency can reflect a change of setting or topic.
Even the largest change between adjacent chapters can be small. Read both
passages before deciding whether a detail adds to the scene.

The chapter baseline comes from the supplied manuscript. Compare drafts using
the same language profile, settings, segmentation and software version.
See the [verification questions](METHODS.md#what-the-checks-establish) for the distinction
between implementation, annotated-language accuracy and editorial usefulness.

<a id="1-research-findings-state-of-the-art"></a>
## Validation and research context

Recompute genre observations before comparing them to older reports.
Word-weighted chapter means could overweight chapters with long sentences.
A genre reference uses six words even if the project's rhythm limit differs.
Unmeasurable style features are excluded from baselines and register
comparisons. A numeric zero in a compatibility field can still represent an
unavailable feature. Check the corresponding support and comparison status.
Context-sensitive token patterns can change chapter-to-rest divergence
because the reference is now partitioned consistently.

Customizing either tense expression changes how both are counted. Preview
the effect on the current edition before saving a project override.
Chapter and paragraph comparisons can change near ellipses, paragraph
breaks, and quotations between components of an English verb group.

### Release verification and limits

The maintained suite checks English defaults, language resource-key coverage,
readability-coefficient dispatch and locale formatting. These are software
contracts, not empirical validation of linguistic accuracy across seven
languages. No language-wide accuracy percentage is established by this suite.

The 3D chapter view is exploratory: its dimensions are corpus-specific, signs
are fixed by convention, and per-axis thresholds are not simultaneous confidence
regions. Native rotation/zoom buttons and a chapter-score table provide keyboard and touch access to the displayed scores,
flag status and chapter navigation. Individual canvas points remain pointer-operated.
These targeted checks do not establish full assistive-technology coverage.
The same raw-score cutoff represents different multiples of the sample
standard deviation on axes with different spreads. The dashboard reports those
multiples to aid interpretation; this is not a calibrated significance test.
The relative threshold is withheld for numerically negligible axis spreads.

Engine tests use synthetic/public samples. Project adapters and optional local
servers have separate trust boundaries and need their own tests; core test
success is not a security certification for an arbitrary adapter.

### Default tense cues on external data

This development comparison uses the full test files of [Universal Dependencies
2.19](https://universaldependencies.org/), one sentence at a time. The baseline
is `b7459c7f`. Both runs use the same evaluator with the respective engine on
`PYTHONPATH`. Development files from HDT, AnCora, GSD, Alpino, Bosque and EWT
informed the rules. Some test prefixes had already been used for the separate
parser evaluations below. This is a fixed comparison, with no claim of a blind
benchmark or representative coverage of fiction.

**Cue support** is the number of unique finite words found divided by the
number of predicted spans. A span must cover whole surface tokens and
contain exactly one annotated finite verb or auxiliary (`VerbForm=Fin`).
Repeated use of that carrier receives credit only once. Uncertain morphology,
partial-token matches, multiple finite words and unsupported spans stay in
the denominator. Imperatives can have finite support. **Indicative coverage**
restricts both matched words and gold words to finite `Mood=Ind` with
`Tense=Pres, Past, Imp` or `Pqp`. Unaligned sentences retain gold words
but yield no predictions. There were none in these eight files.

| Treebank | Sentences | Supported cues before | Supported cues now | Indicatives before | Indicatives now |
| --- | ---: | ---: | ---: | ---: | ---: |
| [German-HDT](https://universaldependencies.org/treebanks/de_hdt/index.html) | 18459 | 14426/17102 (84.35%) | 14426/16345 (88.26%) | 13867/24742 (56.05%) | 13867/24742 (56.05%) |
| [Spanish-AnCora](https://universaldependencies.org/treebanks/es_ancora/index.html) | 1721 | 1694/2049 (82.67%) | 1732/1795 (96.49%) | 1627/3494 (46.57%) | 1666/3494 (47.68%) |
| [French-GSD](https://universaldependencies.org/treebanks/fr_gsd/index.html) | 416 | 418/602 (69.44%) | 415/447 (92.84%) | 406/591 (68.70%) | 403/591 (68.19%) |
| [Italian-MarkIT](https://universaldependencies.org/treebanks/it_markit/index.html) | 340 | 611/695 (87.91%) | 611/634 (96.37%) | 610/873 (69.87%) | 610/873 (69.87%) |
| [Dutch-Alpino](https://universaldependencies.org/treebanks/nl_alpino/index.html) | 596 | 592/822 (72.02%) | 591/753 (78.49%) | 587/898 (65.37%) | 586/898 (65.26%) |
| [Portuguese-Bosque](https://universaldependencies.org/treebanks/pt_bosque/index.html) | 1167 | 1030/1508 (68.30%) | 1218/1416 (86.02%) | 979/1682 (58.20%) | 1139/1682 (67.72%) |
| [English-EWT](https://universaldependencies.org/treebanks/en_ewt/index.html) | 2077 | 1698/2008 (84.56%) | 1688/1981 (85.21%) | 1608/1828 (87.96%) | 1608/1828 (87.96%) |
| [English-PUD](https://universaldependencies.org/treebanks/en_pud/index.html) | 1000 | 1366/1548 (88.24%) | 1366/1545 (88.41%) | 1362/1573 (86.59%) | 1362/1573 (86.59%) |

Across these files, duplicated finite carriers fell from 354 extra spans
to zero. Cues covering no verb fell from 1,510 to 720 and cues covering
only nonfinite verbs from 2,531 to 2,048. French and Dutch lost three and
one indicative matches respectively. English EWT lost ten imperative matches.
Of the 2,048 remaining nonfinite cases, 1,590 occur in German HDT. A pooled
rate would give this treebank disproportionate weight.

A cue can have a finite carrier yet select the wrong tense. For example,
the auxiliary of a perfect can be morphologically present. The separate
`single_verb_agreement` result compares buckets only for uniquely matched
single-word indicative lexical verbs. It excludes auxiliaries, multiword
groups, unmatched words and conflicting duplicates. Empty ratios are null.
Neither measure estimates how many paragraph warnings a human editor would
keep. See the [UD verb-form distinction](https://universaldependencies.org/u/feat/VerbForm.html)
and the [lexical rules](METHODS.md#default-lexical-groups-and-ambiguous-word-forms).

The caller supplies each local CoNLL-U file from tag `r2.19` in the
corresponding `UniversalDependencies/UD_<treebank>` repository. The report
includes the byte SHA-256 and caller-supplied provenance. The treebanks
list CC BY-SA 4.0 except for AnCora and MarkIT (CC BY 4.0) and English PUD
(CC BY-SA 3.0). Run the evaluator from the checkout, for example

```sh
PYTHONPATH=src python -m scripts.evaluate_lexical_anchors \
  --conllu en_ewt-ud-test.conllu --language en --corpus UD_English-EWT \
  --release r2.19 --license 'CC BY-SA 4.0' \
  --source https://github.com/UniversalDependencies/UD_English-EWT/tree/r2.19
```

Add `--passive` to check auxiliary constructions. The `passive-cue-audit/1`
report counts a UD `aux:pass` link as covered when a single match contains
both the auxiliary and its annotated head. It reports links and matches
separately. Missing heads, endpoints sharing one surface and alignment
failures remain in the link denominator. A match with no such link can
still express passive voice. Treebanks differ in annotation practice.

On German HDT, compared with `436cfa2b`, coverage rose from 1,738 to
2,027 of 3,356 links in development and from 1,353 to 1,616 of 2,854 in
test. The test comparison gained 279 links and lost 16. Lost examples
include *ist eingegangen* and *ist ausgefallen* forms that can express
active perfects. Matches without a complete pair increased from 137 to
149 in test. Both files informed development. The comparison measures
annotation overlap, not the accuracy of editorial decisions.

On the EWT and PUD English test files, the previous default (`c2a00a09`)
covered 70 of 123 and 168 of 277 links respectively. Requiring a participle
and sharing irregular forms raised these counts to 102 and 246. All previously
covered links remained covered. Matches containing the auxiliary alone fell
from 62 to zero. Matches without a passive auxiliary fell from 81 to 31.
These checks informed development. They do not measure editorial usefulness
or coverage of every passive construction. Reanalyse both drafts before
comparing English passive densities across versions.

For a separate word-class check, add `--filter-verbs` to the same command.
The `filter-cue-audit/1` report partitions all default filter candidates
into retained and removed matches. Only an exact, unique word alignment
supports a part-of-speech comparison. VERB and AUX include nonfinite forms.
Unknown tags, ambiguous spans and unaligned sentences remain visible.
No corpus sentences or individual matches are written to the report.

On the eight test files above and their six development files (all except
MarkIT and PUD), the default patterns found 1,087 candidates in 51,231
sentences. Compared with `e74cee96`, retained matches tagged as nonverbs
fell from 33 to 19. German HDT accounted for one change, French GSD for
nine and Portuguese Bosque for four. The 1,040 verb matches and three
ambiguous spans were unchanged. Eleven of the fourteen changes occurred
in development files. These files informed the rules. This check cannot
measure missing vocabulary or decide whether a verb distances a reader
from a scene.

Relative to `e779da15`, the additional English object and degree-modifier
guards removed seven unsupported EWT test spans and three PUD test spans.
On the 12,544 sentences in the EWT training file, spans without a verb
fell from 765 to 743. The number of supported spans stayed at 14,013 and
indicative matches at 13,467. This additional check used the same rules.
The files are development evidence. Web genres and translations have
different distributions from novels.

#### Paired tense direction audit

Run the command above with `scripts.evaluate_tense_dominance` in place
of `scripts.evaluate_lexical_anchors`. Both arms use the current default
matcher. Only the [direction rule](METHODS.md#tense-direction-and-sensitivity)
varies, comparing the frozen rule from `e779da15` with the symmetric rule.
Following the behavioral testing approach of [Ribeiro et al. (2020)](https://aclanthology.org/2020.acl-main.442/),
swap the two counts and check that present and past exchange labels while
mixed and neutral stay fixed. A failure in the reversed case need not
change the observed label.

| Unit | All | At least two cues | Changed labels | Swap failures before → after | Sensitive mixtures / mixtures |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sentences in the eight test files | 25,776 | 5,836 | 12 | 18 → 0 | 51/54 |
| Explicit EWT paragraphs | 854 | 369 | 8 | 16 → 0 | 36/75 |

Only EWT supplied explicit paragraph starts in these files. The audit
joins sentences within [CoNLL-U](https://universaldependencies.org/format.html)
`# newpar` boundaries with one space and never crosses a document boundary.
Sensitivity concerns one fewer cue from a smaller or tied group. It says
nothing about whether that cue is wrong or whether a switch survives.

For a separate comparison, take units with at least two annotated indicative
finite lexical verbs (`VERB`, with the tenses above). Count present versus
all other eligible tenses. Compare two reference conventions, a strict
share above 60% and a simple majority, classifying ties as mixed. Project
only unambiguous single-word matches with exactly the annotated boundaries
onto these verbs. Units with fewer than two projected matches stay in the
denominator as missing. Spurious spans outside those words are assessed
separately in the cue support audit.

| Unit | Eligible | Missing | Agreement above 60% before → after | Simple majority before → after |
| --- | ---: | ---: | ---: | ---: |
| Sentences | 3,663 | 2,851 | 734 → 735 | 738 → 737 |
| EWT paragraphs | 200 | 35 | 144 → 145 | 145 → 142 |

For the strict paragraph reference two agreements were gained and one
lost. For simple majority three were lost and none gained. These reference
labels are derived from morphology. The strict one shares the new policy's
cutoff. Neither provides independent human labels of narrative direction,
paragraph transitions or editorial usefulness. In particular, symmetry
alone does not demonstrate improved accuracy.

#### From counts to review in two novels

The shipped Markdown samples give a separate check of the full default
pipeline. Run `lixity profile samples/effi-briest.md --language de --json`
and `lixity profile samples/pride-and-prejudice.md --language en --json`
at `e779da15` and with the current code. Count paragraphs at severity 2
or above and compare chapter labels in manuscript order.

| Sample | Paragraphs | Mixed before → after | Switches before → after | Review before → after | Chapter labels changed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Effi Briest | 1,765 | 301 → 301 | 211 → 203 | 219 → 216 | 1/36 |
| Pride and Prejudice | 2,071 | 299 → 296 | 290 → 288 | 6 → 6 | 0/61 |

The small English queue merits scrutiny. Recompute the count-only level
with `classify_severity(switch, mixed, min(present_hits, past_hits))`.
Of 178 paragraphs reaching level 2 by counts in the current English run,
160 have a reported `dialogue_pct` of at least 50. None of those 160
reaches level 2 after checking narrative support. Six of the remaining
18 do. This could hide transitions inside a speaker's turn. The German
default uses count-based levels. Differences between these two books
mix language policy, cue coverage, dialogue patterns and style. Queue
lengths cannot establish which manuscript needs more editing.

#### Narrative context audit

The [research review](NARRATIVE_CONTEXT.md) describes the language-specific
limits. Reproduce the offline audit from a development checkout with
`PYTHONPATH=src python -m scripts.evaluate_narrative_context`. It prints
JSON with the synthetic observations, public sample hashes and aggregates.
Run `python -m pytest tests/test_narrative_context.py` in the same environment.
The tests compare the [quotation bounds](METHODS.md#quotation-membership-bounds)
to exhaustive calls of the default mixture rule for all 4,096 combinations
of four counts from 0 to 7. With Lean 4 on PATH or its executable in `LEAN`,
the tests also compile the proofs and compare their executable predicates
with Python on those inputs.

The 126 constructed cases use 18 inputs per profile at `c43727cd`. The
repeated sentences control the two counts. They do not sample literary style.

| Contrast | Observed default lexical behavior |
| --- | --- |
| Nine present and two past cues, then add a present auxiliary with a participle | All start below the threshold. DE, EN, ES, FR, IT and NL reach 9 + 3 and priority 2. PT reaches 10 + 2 and stays below the cut. |
| Three present and three past cues, unmarked | All seven profiles give priority 2 and a mixture outside quotations. |
| Only the past half in a complete quotation | All report 50% quoted words. No mixture remains outside. English gives priority 1, the other six give 2. |
| Same opener without a closer | All report 0% quoted words. All three past cues have uncertain membership. The outside result is undetermined. |
| Paragraph starts with an em dash | With a following space, ES, FR, IT and PT recognize the turn. Without a space only ES does. |
| Quote continues across a blank line | Both paragraphs are fully quoted. A scene break interrupts the quote. The opener's tail is uncertain. Only the orphan closing glyph is marked unclear on the other side, except for Dutch U+2019, also a possible apostrophe. |
| Dominant tense changes across paragraphs | The raw switch survives a scene break in all seven tests. A chapter break resets it. |
| Speech, thought and recollection with a complement | Each speech and thought example produces one indirect pattern. Quoting the thought removes that match. Only the English recollection fixture matches. The isolated time adverb and question examples yield no such matches. |

On the shipped novels, `all` means every assignment in the bounds meets
the default mixture test outside recognized quotations. `none` means no
assignment does. Each row partitions its own population. The review subset
requires both a raw mixture and the default review cut of 2. Switch-only
reviews are excluded from that subset.

| Sample | Population | Paragraphs | All | None | Undetermined |
| --- | --- | ---: | ---: | ---: | ---: |
| Effi Briest | All analyzed | 1,765 | 34 | 1,730 | 1 |
| Effi Briest | Raw mixtures | 301 | 32 | 269 | 0 |
| Effi Briest | Flagged mixtures | 206 | 24 | 182 | 0 |
| Pride and Prejudice | All analyzed | 2,071 | 11 | 2,056 | 4 |
| Pride and Prejudice | Raw mixtures | 296 | 11 | 281 | 4 |
| Pride and Prejudice | Flagged mixtures | 6 | 5 | 0 | 1 |

At least one tense cue has uncertain membership in 39 German and 9 English
paragraphs. Only 1 and 4 respectively have an undetermined mixture.
Two German paragraphs meet the outside test in every assignment despite
failing the raw mixture test. The experiment keeps embedded clauses and
does not recompute reader priority. There are no human labels for desirable
transitions here. Neither a false alarm rate nor an improvement in recall
can be derived from these counts.

#### Tense explanation regression checks

Run `python scripts/compare_tense_evidence.py --repeat 3` from a checkout
with the Git object for `34cdcdd1`. It compares that baseline with the
working tree using separate import roots. The 135 inputs cover 4,202
paragraphs, including both novels, the controls above, synthetic Unicode,
custom patterns, grammatical fixtures and a long chapter. The comparison
checks raw profiles, chapter labels, triggers, priorities, flags and
ordered ranges, including mapped positions. A synthetic project also
checks a saved tense decision and an unrelated passage decision on reopen.

The first comparison found no differences in these observations. The
two books retained 46 and 66 batches respectively, each small enough to
cache individually. Uncompressed evidence grew by about 13% in both.
One oversized synthetic batch remained uncached in both versions.
The script records byte counts and cold and repeat latency under
`.artifacts/tense-evidence/`. The timings cover the local producer.
Gzip sizes are estimates. Neither measures browser rendering time.

`tests/test_tense_context.py` compares full, reconstructed and deferred
evidence with the audit in all seven profiles. `tests/test_grammatical_tense.py`
includes controlled groups with known component spans. These fixtures
exercise the data path and leave parser accuracy open. Browser checks use
synthetic interactions. They do not measure whether real authors find
the explanation useful.

#### A separate narrative check

[Silvano et al. (2026)](https://aclanthology.org/2026.lrec-1.145/) provide
discourse and event annotations for fables. Run
`PYTHONPATH=src python scripts/evaluate_fables_dtr.py fables.zip` with
the local source ZIP of [this revision](https://github.com/LIAAD/fables/tree/3f0f8d73b0f637decbae297f33cb397281eef640).
The evaluator checks the inner archive hash, reads only the 15 curated
Portuguese documents and intersects each event with full-document lexical
spans. Every positive-length intersection counts. Each event receives one
of four labels, past only, present only, both or neither.

Of 181 past-labelled events, 83 (45.86%) previously overlapped only a past
cue and 133 (73.48%) do now. One overlapped only a present cue in each run,
none overlapped both and 47 now have no match. There were 228 events in all,
with one future, 46 missing tense labels and **no present-labelled events**.
Present coverage is therefore unavailable. This is a small, asymmetric
transfer check. Events can be nonverbal and span boundaries can differ.
The overlap does not establish cue precision or narrative-time accuracy.

<a id="grammatical-german-tense"></a>

### Grammatical tense

The optional local model path covers all seven supported analysis languages and
is a contextual grammatical measurement, not a
linguistic correctness guarantee. The standard installation uses incomplete
lexical patterns. In v0.7.6 German unknown adjectives ending in `-ten` can match
past cues. Version 0.7.7 removes that unrestricted German suffix rule and adds
selected forms such as `übt`; unlisted regular past forms such as `flatterten`
can now be missed. The development matcher excludes selected German adjectives
from past-tense matches after an auxiliary, including `gelben` in
`Ich habe gelben Stoff`. Other auxiliary and participle matches can still be
ambiguous. These changes can affect counts and dependent results. Regenerate
analyses and review previous decisions when updating the matcher. The default
matcher skips some capitalized German nominal forms after fused articles, such
as `beim Lesen`. Other noun–verb ambiguities still require context. To use the contextual path, explicitly
select an installed model as described in
[Usage](USAGE.md#grammatical-tense).

The initial construction comparison used 40 newly written German sentences with
manually assigned verb-group tense/mood labels, available in
`tests/fixtures/german_verb_groups.json`. All systems used the same Lixity
composition rules. It is a development construction set, not an independent,
representative or held-out literary benchmark. Final matching-sentence counts:

| Installed parser | Fully matching cases / 40 |
| --- | --- |
| spaCy `de_core_news_md` 3.8.0 | 39 |
| spaCy `de_core_news_sm` 3.8.0 | 36 |
| ZDL `de_zdl_lg` 4.0.0 | 33 |
| Stanza 1.15.0, German HDT resources | 31 |

The original comparison used a single subjunctive category. The current German fixture distinguishes Konjunktiv I and II and treats the *würde* construction as conditional. On that fixture, `de_core_news_md` 3.8.0 matches 39 of 40 sentences. The remaining mismatch is the imperative *Übe jeden Tag!*. The other rows above retain their original comparison scope.

These numbers evaluate complete sentence label sequences on this set, not token
accuracy or editorial-warning precision. Stanza was compared through a temporary
UD adapter; the shipped runtime uses spaCy. The small model sometimes mistakes
modal/coordinate forms; the tested HDT models supplied incorrect mood features
for several subjunctives. This supports selecting `de_core_news_md` as the initial
CPU option, not declaring it universally superior. Model load/memory and
long-manuscript throughput were not established by the short construction score.
Reproduce the spaCy comparison from a development checkout with installed models:

```sh
python scripts/check_grammatical_tense.py de_core_news_sm de_core_news_md de_zdl_lg
```

The remaining md error is `Übe jeden Tag!`, tagged as indicative present rather
than imperative. In the separate existing public-domain *Effi Briest* excerpt,
the model correctly tags seven preterite predicates but misreads adjectival
`weiß` in `blau und weiß gestreiftes …` as a present verb. That is a real false
positive, not an accepted gold label. Ambiguous `sein` constructions may be
reported unresolved. Indirect/free indirect discourse and semantic narrative
time are not recognized automatically. Selecting `narration` only excludes spans
recognized by the configured quotation pattern, including its capture convention;
it must not be presented as reliable speaker attribution.

Future, subjunctive and unresolved groups stay inspectable rather than being
silently turned into past/present evidence. A zero count is the number of
resolved selected indicative groups, not proof that the paragraph contains no
verbs or tense changes. Model absence or failure is an explicit error. Optional
model execution was checked on Linux ARM/Python 3.12; core portability checks do
not establish optional spaCy model compatibility on every supported platform.

#### Additional language construction checks

The manually labeled synthetic cases in `tests/fixtures/multilingual_verb_groups.json`
check whole finite-group **tense sequences**, separately from the German
**tense-plus-mood** score above. These are development regression cases, not
independent or representative literary evaluation sets:

| Language / selected model | Matching tense sequences |
| --- | --- |
| English / spaCy medium 3.8.0 | 13 / 14 |
| French / Stanza GSD nocharlm 1.15.0 | 14 / 15 |
| Spanish / spaCy medium 3.8.0 | 14 / 14 |
| Italian / Stanza MarkIT nocharlm 1.15.0 | 17 / 17 |
| Portuguese / spaCy medium 3.8.0 | 15 / 16 |
| Dutch / spaCy medium 3.8.0 | 15 / 15 |

The English model misses a coordinated predicate, French treats `partie` as a
noun in an anterior-perfect example, and Portuguese mistakes synthetic
pluperfect `escrevera` for present. The French spaCy medium baseline matched
10/15 on the same cases, including future/conditional mistakes, motivating the
explicit Stanza option. No model is declared universally best. English/Dutch
missing Mood stays `unmarked`; conditionals and modal forms are separate, not
ordinary past. Unknown morphology, ambiguous `zijn` state/perfect-passive
readings and incompatible finite carriers stay unresolved. Analytic prospective
constructions and indirect/free indirect discourse are not comprehensively
classified. A matching tense sequence does not validate mood, voice, aspect,
quotation interpretation or warning usefulness.

#### Official scientific corpus feature checks

[Universal Dependencies 2.18](https://universaldependencies.org/) (15 May 2026)
provides the official token-annotation reference. The first 100 sentences in file
order from each tagged test partition were checked locally, 700 total. Selected
models parsed all 700 after unknown word morphology was retained explicitly.
This is a bounded **token-feature agreement** check, not a compound verb-group
tense benchmark or a representative accuracy estimate:

| Treebank, r2.18 test | Indicative token Tense matches / eligible |
| --- | --- |
| [German HDT](https://universaldependencies.org/treebanks/de_hdt/index.html) | 49 / 55 |
| [English EWT](https://universaldependencies.org/treebanks/en_ewt/index.html) | 141 / 169 |
| [French GSD](https://universaldependencies.org/treebanks/fr_gsd/index.html), selected Stanza | 149 / 149 |
| [Spanish AnCora](https://universaldependencies.org/treebanks/es_ancora/index.html) | 195 / 201 |
| [Italian MarkIT](https://universaldependencies.org/treebanks/it_markit/index.html) | 265 / 269 |
| [Portuguese Bosque](https://universaldependencies.org/treebanks/pt_bosque/index.html) | 109 / 111 |
| [Dutch Alpino](https://universaldependencies.org/treebanks/nl_alpino/index.html) | 154 / 162 |

Eligible gold features enter the denominator before prediction/alignment checks.
English had 28 eligible finite-word alignment misses; Portuguese had two.
English omitted Mood for 90 aligned eligible words and Dutch for all 162.
Missing gold features are reported separately; they are not invented as gold
labels. Many-to-many expanded word spans are not guessed. HDT has converted
manual morphology; GSD German features have different annotation provenance.
MarkIT includes partially corrected automatic morphology. Training overlap,
annotation conversion, domains and the small ordered prefixes limit interpretation.
Raw external corpus bytes are not bundled; reproducible tools accept explicit
local files and report their SHA256 and caller-supplied provenance:

```sh
python scripts/check_linguistic_corpus.py --conllu de_hdt-ud-test.conllu --language de --model de_core_news_md --limit 100 --corpus UD_German-HDT --release 2.18 --license "CC BY-SA4.0" --source https://raw.githubusercontent.com/UniversalDependencies/UD_German-HDT/r2.18/de_hdt-ud-test.conllu
```

#### Finite-verb detection, separately from feature agreement

The evaluator additionally reports `finite_verb_detection` over **all uniquely
aligned gold words**, including nonverbs. A positive requires `VERB` or `AUX`
and `VerbForm=Fin`. This exposes false-positive finite verbs on gold adjectives
or nouns that the gold-verb-conditioned feature table above cannot measure.
The [CoNLL-U format](https://universaldependencies.org/format.html) distinguishes
syntactic words, surface tokens and morphology; expanded many-to-many spans
remain unscored rather than being guessed into alignment.

The independent 28 October 2026 rerun used the same official r2.18 test files,
first 100 sentences per language and local model versions listed above. French
was rerun with both the earlier spaCy medium baseline and selected Stanza GSD.
All original feature metrics, including eligible Tense denominators, matched
the retained previous reports exactly. No sentence failed source reconstruction
or parsing in these eight runs. Counts below are **conditional on unique exact
alignment**, not end-to-end detection across excluded words:

| Test partition / parser | Aligned / all gold words | TP / FP / FN | Precision / recall |
| --- | ---: | ---: | ---: |
| German HDT / spaCy md | 1656 / 1700 | 119 / 5 / 4 | 0.960 / 0.967 |
| English EWT / spaCy md | 2110 / 2202 | 166 / 4 / 12 | 0.976 / 0.933 |
| French GSD / spaCy md baseline | 2395 / 2584 | 149 / 1 / 9 | 0.993 / 0.943 |
| Spanish AnCora / spaCy md | 2944 / 3076 | 220 / 2 / 2 | 0.991 / 0.991 |
| Italian MarkIT / Stanza | 2868 / 3224 | 292 / 2 / 4 | 0.993 / 0.986 |
| Portuguese Bosque / spaCy md | 1563 / 1797 | 128 / 0 / 0 | 1.000 / 1.000 |
| Dutch Alpino / spaCy md | 2049 / 2049 | 157 / 5 / 5 | 0.969 / 0.969 |
| French GSD / Stanza | 2414 / 2584 | 158 / 0 / 0 | 1.000 / 1.000 |

The JSON separately reports gold/predicted alignment misses and unscored words
from source/parse failures. A gold verb without unambiguous finiteness is not
invented as a negative: one aligned French word per run and one Portuguese word
were excluded from detection labels. Missing predicted verb finiteness is
counted explicitly; it misses a known gold finite verb rather than manufacturing
a resolved prediction. Undefined precision/recall denominators produce `null`.
Italian MarkIT, Portuguese and French Stanza each had one aligned prediction
without verb finiteness in this bounded rerun.

These are token-detection and token-feature checks. They do not validate composed
verb-group tense, narration attribution, editorial warnings or literary quality.
The ordered sample, alignment exclusions, corpus annotation provenance and
possible training overlap prevent representative accuracy or a general parser
ranking. In particular, perfect scores on the selected aligned subset do not
establish perfect detection in excluded spans or unseen literary text.

### Core validation status

**Since v0.7.6:** seven short original-language public-domain literary excerpts
have manually transcribed sentence boundaries and orthographic tokens in
[`tests/fixtures/literary_reference.json`](https://github.com/mfahsold/lixity/blob/main/tests/fixtures/literary_reference.json)
(375 tokens, 14 sentences, with edition URLs, extraction locators and
public-domain provenance).

**Extended 7-language verified regression set (`[Unreleased]`):**
[`tests/fixtures/literary_reference_extended.json`](https://github.com/mfahsold/lixity/blob/main/tests/fixtures/literary_reference_extended.json)
adds 105 manually verified sentences (15 per language, 1,162 orthographic
tokens) of calibrated synthetic literary prose across all seven languages
(`de`, `en`, `es`, `fr`, `it`, `nl`, `pt`), bringing the combined manually
verified sentence-and-token reference set to **119 sentences and 1,537
tokens**. Alongside exact sentence boundaries and orthographic tokens, the
extended set verifies language-specific abbreviations (`z. B.`, `Mr.`, `Sr.`,
`M.`, `éd.`, `dott.`, `dhr.`, `p.ex.`), native quotation pairs with zero
unclear spans, passive voice (including Romance irregular participles),
third-person filter verbs, and indirect speech.

The same expectations check corpus, chapter and paragraph counts and the real
CLI. Native browser checks compare displayed sentence counts, paragraph means,
localized units and exact highlights with the public-domain annotations in all
seven languages, NFC/NFD spellings and desktop/mobile. Neither fixture is a
representative corpus or a reader-response (L4) validation; passing them
verifies deterministic counting and cue conventions on those passages.

| Measurement | Evidence so far | What it does not establish |
| --- | --- | --- |
| Words and sentences | Manual literary boundaries/tokens agree across backend, CLI and UI on the reference excerpts. | Representative per-language segmentation accuracy. |
| Unicode and literal evidence | Canonical-equivalent counting, original hashes/offsets and complete-cluster mappings have positive and negative fixtures. | Full grapheme-aware tokenization or guessed mappings across excluded Markdown regions. |
| Nominal, passive and other lexical cues | Controlled positive/negative examples check listed patterns, agreement variants and overrides. | Contextual part-of-speech, voice, tense or nominal-style classification. |
| Syllables and readability | Selected dictionary divisions and named coefficient arithmetic are checked. | Language-wide pronunciation accuracy, comprehension or novel-quality prediction. |
| Statistical comparisons | Controlled formula/edge cases check robust spread, adjusted deviations, lexical estimators and rank-space computations. | Calibrated chapter p-values, independent sentences or genre-wide inference. |
| Presentation | Real localized values, units, source ranges, scope distinctions and mobile visibility are exercised. | A measured author/editor comprehension or usability-study result. |

The works are Fontane's *Effi Briest*, Austen's *Pride and Prejudice*, Flaubert's
*Madame Bovary*, Cervantes's *Don Quijote*, Collodi's *Pinocchio*, Queirós's
*Os Maias* and Multatuli's *Max Havelaar*. Per-excerpt counts and provenance
remain in the reference fixture, rather than being duplicated here.

These are regression examples, not a representative literary corpus or a
held-out evaluation of grammar, syllables, readability or literary quality.
Historical spelling and deliberately short selections limit generalization.
Passing them establishes the stated counting conventions on those passages.

Reference units must agree before comparing systems. Lixity's orthographic
tokens differ from UD's syntactic words: contractions and clitics can be one
written token but several syntactic words. An annotated-corpus evaluation must
reconstruct the surface tokens and compare character boundaries, rather than
label every token-total difference a bug. See the
[UD evaluation protocol](https://universaldependencies.org/conll18/evaluation.html)
and [tokenization conventions](https://universaldependencies.org/u/overview/tokenization.html).
Similarly, [UD tense features](https://universaldependencies.org/u/feat/Tense.html)
describe words, which need not have the tense of an entire compound construction.

External sentence-boundary audits must record the treebank release, test
partition, source/license hashes, sample rule and reconstruction protocol.
Exact sentence-end precision/recall can be measured against UD `# text` units
without treating syntactic word counts as orthographic gold. Joining units into
artificial paragraphs tests boundary stress cases, but loses natural paragraph
context: unpunctuated headings and colon-separated units can then appear as
missed boundaries. Such scores describe agreement under that protocol, not
language-wide or novel-specific accuracy. Exclude forced batch-final boundaries
from scoring and keep undefined rates unknown rather than reporting zero.

Bounded corrections have separate positive and negative fixtures: regular
plural passive participles in Spanish, Italian and Portuguese, French
`fut`/`furent`, nominal ending number variants and German `zur`. The
[Italian](https://universaldependencies.org/it/dep/aux-pass.html) and
[French](https://universaldependencies.org/fr/dep/aux-pass.html) UD examples
provide grammatical references, not measured precision/recall for these regexes.
Portuguese marked hiatus is checked against dictionary syllabifications such as
[saída](https://dicionario.priberam.org/sa%C3%ADda) and
[saúde](https://dicionario.priberam.org/sa%C3%BAde); Dutch trema boundaries follow
[official language advice](https://www.vlaanderen.be/team-taaladvies/taaladviezen/idee-ideeen-ideeen-ideen).
Dutch `ij` is counted separately from adjacent vowels, following dictionary
divisions such as [bij.en](https://anw.ivdnt.org/article/bij) and
[bij.een](https://anw.ivdnt.org/article/bijeen). Paired closing quotation marks
separated from terminal punctuation by spaces remain in their original sentence;
negative fixtures distinguish a following opening quote and blank-line boundaries.
Their effects reach syllables-per-word and the declared readability formula.

The Italian counter was compared post hoc against the `word` and `SumSylls`
fields in [PhonItalia 1.10](https://github.com/stefanocoretta/phonItaliaR/tree/main/data-raw/phonItalia-1.10)
(source TSV SHA-256 `22d22409c1fc3ad2844f47543f3017c50ef9d3f95f5196093ff2203d7f071b17`).
Run `PYTHONPATH=src python scripts/evaluate_phonitalia.py PATH_TO_WORDFORMS_TSV`
to reproduce aggregate agreement without copying the lexicon into Lixity.
Of 120,000 rows, 4,170 were excluded by the alphabetic-word/positive-count
filter; 90,134 of 115,830 remaining rows agreed exactly (77.82%), with mean
absolute difference 0.230 syllables. The sample contains 90,681 distinct
spellings, so repeated forms retain row weight. These are lexicon agreements,
not a language-wide accuracy estimate: pronunciation, dialect, token frequency,
syllabification conventions and literary usage vary. No separate literary
holdout or human listening evaluation was used.

The same command also compares the production estimator with an **experimental,
unshipped** rising-diphthong rule. It groups case-normalized NFC spellings,
excludes the 16 spellings with differing source counts and partitions the 90,665
remaining word types by SHA-256 modulo five. On the 18,156-type comparison
partition, exact agreement rises from 13,944 to 17,248 and mean absolute
difference falls from 0.2405 to 0.0505; nevertheless, 469 forms become worse
while 3,771 improve. This partition was inspected during development and is
not an untouched holdout; these figures do not measure performance on novels
or token-weighted text. The candidate incorrectly merges common hiatuses such
as `io` and `mio`, because unmarked stress cannot reliably be inferred from the
letters alone. It was therefore not enabled. Italian phonology distinguishes
[rising diphthongs](https://www.treccani.it/enciclopedia/dittongo_%28Enciclopedia-dell%27Italiano%29/)
from [hiatuses](https://www.treccani.it/enciclopedia/iato_%28Enciclopedia-dell%27Italiano%29/);
pronunciation varies with lexical and linguistic context. A larger independent
literary evaluation and a suitable stress-aware pronunciation resource remain
necessary before changing this counter.

For French, `PYTHONPATH=src python scripts/evaluate_lexique.py PATH_TO_TSV`
compares an experimental removal of the final `-ent` deduction with the
`1_Mot` and `26_SyllNb` fields of [Lexique 4.10](https://www.lexique.org/databases/Lexique410/Lexique4.1.zip)
(New et al., 2026; CC BY-SA 4.0; extracted TSV SHA-256
`f112ad487334c8ab702e6b95cf08110b2ac534d1896e1643f9c669f91a139a84`).
Among 12,705 unique alphabetic `-ent` spellings with one agreed count, 7,011
improve but 5,594 become worse; 26 ambiguous spellings are excluded. This is
type-weighted agreement with the lexicon, not accuracy on literary text. Its
syllable counts are algorithmically derived from phonological forms with final
schwas removed; real speakers can pronounce those schwas in some contexts.
The French counter remains unchanged: distinguishing spoken endings from
silent verb inflections requires additional contextual evidence.

The audit also reproduces unresolved weaknesses:

| Area | Observed limitation and interpretation |
| --- | --- |
| Unicode | NFC equivalence is corrected, preserving source bytes and offsets. Combining sequences without a precomposed letter can still exceed the word patterns' coverage; the mapper does not claim full grapheme segmentation. See [Unicode UAX #29](https://www.unicode.org/reports/tr29/). |
| Tense | The default lexical path counts recognized perfect groups once. Unlisted constructions, homographs, names, omitted subjects and intervening words still cause errors. A mixed count cannot establish a narrative switch. See the [external checks](#default-tense-cues-on-external-data). |
| Compound cues | Selected forms of *be* plus participle count as perfects. Others can leave only the finite auxiliary. The broad past bucket covers different constructions and cannot determine the time of an event. Custom patterns and optional grammatical models retain their separate behavior. |
| Dialogue passage link | Adjacent profiled paragraphs may include quotations from one speaker or cross a scene break. Paragraph length cannot establish turn length, speaker changes or whether a line is expendable. Rounding can affect inclusion near the configured share. |
| Dialogue | Romance language profiles (`fr`, `es`, `it`, `pt`) recognize line-initial dialogue dashes (`^[—–]`), but inline mid-paragraph dashes and unclosed quotes remain outside default patterns. Zero detected quotation words does not establish absence of speech. Overlapping custom matches can count the same words in more than one turn. Counts and shares of quoted words use the union of recognized ranges. |
| Syllables | Italian `count_it()` strips silent `qu`/`gu` and merges rising `[iu]`+vowel diphthongs; unmarked hiatuses (`paura`, `mio` vs. `fiore`) and stress-dependent splits remain heuristic. French `count_fr()` adds exceptions for `-ment` mute verbs, `souvent`, and `-éC+ent`, while remaining orthographic rather than phonological. The corrected Dutch `ij` rule is not a complete pronunciation model. Generic `count_generic()` retains only ASCII `a–z` letters (`[aeiouy]+` nuclei); non-Latin tokens yield zero syllables (causing Flesch/ASW to report unavailable when `asw == 0.0` while LIX remains measured), and non-ASCII Latin diacritics outside the seven language profiles are stripped. |
| Sentence spans | Sentence-final abbreviations can merge sentences. Paired spaced closers and German single `‚…‘` closers have direct boundary/evidence controls, but quotation pairing and abbreviation tables are incomplete; a matching total does not guarantee correct boundaries. |
| Nominal/passive cues | Word endings and auxiliary patterns do not resolve lexical category, adjectival participles or syntactic voice. Short regular and selected irregular passive forms have positive/negative controls; German `ist geöffnet` state passive remains outside the event-passive cue pattern. Coverage is improved, not complete. |

Readability research evaluates defined tasks and datasets, often combining
lexical, syntactic and discourse features. It does not make a syllable/length
formula a comprehension test for these novels; see
[Lee et al. (2021)](https://aclanthology.org/2021.emnlp-main.834/).
Future corpus evaluation must report per-language boundary precision/recall,
cue precision/recall against appropriate annotations and the dataset/genre;
arithmetic tests, UI localization and highlighted count agreement are separate
checks. No novel-wide accuracy percentage is claimed here.

Potential external references include [Corpus REDEWIEDERGABE](https://aclanthology.org/2020.lrec-1.100/),
whose historical German material distinguishes direct, indirect and other
speech or thought representation, and [GermAnProse](https://aclanthology.org/2026.latechclfl-1.25/),
which provides narrative annotations for four German short prose texts. Neither
is a representative contemporary multilingual benchmark; annotation schemes,
text editions, permitted uses and span/token conventions must be checked before
comparison. GermAnProse has not been evaluated in this project.

An exploratory comparison against the fictional subset of the
[REDEWIEDERGABE consensus corpus](https://github.com/redewiedergabe/corpus)
(commit `45abfcf5f9c2a3d9a903f5c68f8f5b36bbce5563`, CC BY-NC-SA 4.0)
can be reproduced with `PYTHONPATH=src python scripts/evaluate_redewiedergabe.py
PATH_TO_DATA_MAIN_XML`. The script retains and outputs only aggregate counts;
the corpus remains a separately supplied resource. It flattens the TEI body,
preserving Unicode codepoint offsets and nested spans, and compares the German
production quotation and word regexes with `direct`/`speech` annotations at
word-token level. Mixed-medium, borderline direct spans and tokens crossing
annotation or match boundaries are excluded. This matches the exact patterns,
not the full Markdown manuscript preprocessing pipeline.

For 395 fictional samples (aggregate source SHA-256
`4cd63654a362794be47effe6856ac1526660fbd13a6a31c817c4c95266c9fd3f`),
the comparison has 39,455 true positives, 1,681 positive disagreements,
17,501 negative disagreements and 143,202 true negatives; 527 ambiguous and
zero boundary-crossing tokens were excluded. The resulting token precision is
95.9% and recall 69.3%. These are disagreements between quotation-mark cues
and direct-speech annotations: quoted thoughts or writing may be positive
disagreements even when the quotation cue is correct. Excerpt boundaries,
historical conventions, tokenization and annotation scope matter, and the
inspected corpus is not a held-out or representative contemporary evaluation.

#### Synthetic contemporary-style prose calibration (EN & DE)

To evaluate default heuristics on contemporary-style literary prose (distinct
from the 19th-century public-domain excerpts and development fixtures),
`PYTHONPATH=src python scripts/evaluate_contemporary_prose.py` (with optional
`--json`) runs an offline, deterministic, stdlib-only benchmark over freshly
authored English and German passages covering sentence boundaries (abbreviations
such as `Dr.`, `z. B.`, `Dept.`, `Tel.`, ellipses, dialogue punctuation,
staccato sentences, numbers/initials), dialogue cues (standard quotation marks,
non-speech quotes such as signs/scare quotes, dash-introduced speech, unquoted
interior thoughts, and free indirect speech), and finite tense cues (past,
present, compound perfect, mixed narration/dialogue, and lexically ambiguous
verbs). Internal sentence boundaries exclude forced passage-final ends.

| Language | Task | Sample | TP / FP / FN | Precision (95% Wilson CI) | Recall (95% Wilson CI) | F1 |
| --- | --- | --- | ---: | --- | --- | ---: |
| EN | Sentence boundaries | 15 passages / 39 sents / 24 bounds | 22 / 1 / 2 | 95.7% [79.0%, 99.2%] | 91.7% [74.2%, 97.7%] | 93.6% |
| EN | Dialogue cues (all) | 16 passages / 217 tokens | 49 / 5 / 77 | 90.7% [80.1%, 96.0%] | 38.9% [30.8%, 47.6%] | 54.4% |
| EN | Tense cues (combined) | 32 passages / 64 cues | 64 / 0 / 0 | 100.0% [94.3%, 100.0%] | 100.0% [94.3%, 100.0%] | 100.0% |
| EN | Tense cues (past) | 39 gold cues | 39 / 0 / 0 | 100.0% [91.0%, 100.0%] | 100.0% [91.0%, 100.0%] | 100.0% |
| EN | Tense cues (present) | 25 gold cues | 25 / 0 / 0 | 100.0% [86.7%, 100.0%] | 100.0% [86.7%, 100.0%] | 100.0% |
| DE | Sentence boundaries | 15 passages / 40 sents / 25 bounds | 23 / 1 / 2 | 95.8% [79.8%, 99.3%] | 92.0% [75.0%, 97.8%] | 93.9% |
| DE | Dialogue cues (all) | 16 passages / 199 tokens | 44 / 3 / 71 | 93.6% [82.8%, 97.8%] | 38.3% [29.9%, 47.4%] | 54.3% |
| DE | Tense cues (combined) | 32 passages / 61 cues | 35 / 4 / 26 | 89.7% [76.4%, 95.9%] | 57.4% [44.9%, 69.0%] | 70.0% |
| DE | Tense cues (past) | 34 gold cues | 22 / 0 / 12 | 100.0% [85.1%, 100.0%] | 64.7% [47.9%, 78.5%] | 78.6% |
| DE | Tense cues (present) | 27 gold cues | 13 / 4 / 14 | 76.5% [52.7%, 90.4%] | 48.1% [30.7%, 66.0%] | 59.1% |

Dialogue breakdown by category shows why aggregate dialogue recall is low on
contemporary prose: on `standard_quoted` passages, default quotation scanning
achieves 100.0% precision and recall (EN: 49/49, 95% Wilson CI [92.7%, 100.0%];
DE: 44/44, [92.0%, 100.0%]), while `non_speech_quote` (signs and scare quotes)
produces false positives (EN: 5 FP; DE: 3 FP), and contemporary unmarked forms
all record 0.0% recall under default EN/DE rules (`dash_speech` EN 0/19
[0.0%, 16.8%], DE 0/23 [0.0%, 14.3%]; `interior_thought` EN 0/22 [0.0%, 14.9%],
DE 0/17 [0.0%, 18.4%]; `free_indirect` EN 0/36 [0.0%, 9.6%], DE 0/31
[0.0%, 11.0%]). Sentence-boundary misses come from unlisted abbreviations
(`Dept.`, `Tel.`), sentence-final protected abbreviations (`Ltd.`, `usw.`), and
sentence-ending Unicode ellipses (`…`). Tense-cue misses reflect Lixity's
incomplete default lexicons (no productive present-tense rule in either
language, and German's v0.7.7 removal of the unrestricted `-te/-ten` suffix
rule so unlisted regular preterites are missed) plus ambiguous verb forms.

The synthetic cases were inspected during development and now serve as
calibration data. The historical JSON identifier is retained for compatibility.
Wilson intervals describe the annotated sample only. The English matcher
covered all 64 tense cues here after tuning. No case in this set can test a
default mixture with its annotations alone. Unknown verbs, short clauses and
homographs remain difficult. Dialogue recall depends on the chosen mixture of
speech and thought. These runs exercise the offline default.

#### English review controls and separate count audit

Run `PYTHONPATH=src python scripts/evaluate_english_review.py` from the checkout.
The script measures the final paragraph at the default cut of 2. A positive
case requires review by the specified structural rule, without judging prose.
For each pattern and grammatical person, precision is TP/(TP+FP), recall is
TP/(TP+FN) and false alarm rate is FP/(FP+TN). Zero denominators yield null.

| Paired synthetic controls | TP | FP | FN | TN |
| --- | ---: | ---: | ---: | ---: |
| Baseline 6d0e50a1 | 8 | 24 | 16 | 32 |
| Context and order | 24 | 0 | 0 | 56 |

The 80 cases repeat a small vocabulary across four voices, two directions
and explicit controls. They check policy consistency. Real editorial
precision cannot be inferred from them. A speaker change can be unmarked,
a subordinator can have another function and temporal contrast can be
intentional. The sensitivity notice covers one specific change to the zero
count. Other perturbations may also affect a chapter comparison.

A separate AI-authored set of 24 passages was written without seeing the
matcher, development cases or diagnostic results. The table counts passages
where **both** present and past totals match the annotations. A correct pair
can conceal wrong offsets or compensating errors. The samples are tiny and
have no independent human annotation. They are retained for regression checks.

| Synthetic style | Baseline 6d0e50a1 | Revised English rules |
| --- | ---: | ---: |
| Domestic realism | 3/6 | 5/6 |
| Travel diary | 3/6 | 4/6 |
| Dialogue | 0/6 | 4/6 |
| Lyrical prose | 1/6 | 2/6 |
| Total | 7/24 | 15/24 |

Summing absolute differences per passage, present count error fell from
24 to 11 and past count error from 8 to 3. The audit includes 29 present and
36 past groups. It says nothing about other languages or the accuracy of
optional language models.

### Voice-reference diagnostics limits

`audio-reference inspect` measures level, noise floor, clipping and spectral
bandwidth of a saved reference. Its notes use fixed engineering thresholds
without corpus calibration. Listen to the reference and a rendered passage to
assess suitability, including transcript accuracy, accent and resemblance to
the speaker. These qualities are outside the diagnostic's measurements.
Activity separation is a heuristic: sparse digital pauses use the low-frame floor,
while continuous speech returns an unknown noise floor rather than inventing a
pause measurement. Quiet speech, breath, sustained background sound and strongly
compressed recordings can still change the active-frame share and notes.
A prior local OpenVoice V2 check used one target reference and one converter.
The render retained content up to about 11 kHz with a wideband reference and
lost content above about 8 kHz with a reference lacking those frequencies.
See the [voice-reference methods](METHODS.md#12-voice-reference-signal-diagnostics-audio-reference-inspect).

<a id="voice-probe-and-reference-set-limits"></a>

### Voice probe and reference-set limits

The project voice probe is deterministic within
`lixity-voice-probe-method/2` for the same manuscript text, resolved language,
project settings and target duration. Its source, settings and probe SHA-256
hashes detect changed inputs and bind a saved set to the reviewed script; they do
not establish authenticity, lock editors or prove that a transcript matches the
audio. A method, tokenizer, sentence-boundary, term-selection or pronunciation
change can produce a different script and hash. Compare probes only under the
same method version and settings. Existing method 1 recordings retain
their original scripts. Regenerating a script can remove markup destinations,
merge previously distinct sentences and change dialogue coverage.

The 120–180 second target and 130 WPM conversion are planning heuristics. The
estimate is not measured speech duration, a quality score or a guarantee that a
take will pass the set's actual PCM-duration check. Term priority, frequent-form
counts, special-form detection and dialogue balance are coverage heuristics;
they do not establish literary importance, pronunciation difficulty or speaker
identity. Sentence splitting and configured term/character matching retain their
existing limitations. `ready` means structurally savable, not acoustically
validated. `insufficient_source` and `invalid_configuration` are explicit,
unsavable outcomes; short previews are not padded or duplicated to appear ready.

Every part transcript is authored and confirmed by a human. The workflow runs no
automatic ASR and does not verify the recording against either the script or the
transcript. WAV and transcript format checks, per-part signal notes and successful
set creation cannot establish word fidelity, accent, naturalness or permission to
use the voice. A set with a missing, altered or corrupt member is unavailable;
do not interpret that state as an empty library or reuse it for synthesis.

The [record and validation contract](AGENTS.md#project-voice-probes-and-reference-sets)
defines the set's membership, duration and deletion rules.

### Multi-part speaker embedding limits

The [aggregation method](METHODS.md#146-multi-part-reference-set-aggregation)
is reproducible for fixed model/runtime outputs and ordered inputs. Model
extraction, checkpoint changes, recording conditions and numerical backends can
change the vectors.

Averaging embeddings does not verify that every part contains the same speaker.
Longer references are not automatically better: additional parts can introduce
noise, different pronunciation or a different speaker. No blinded listening study
or validated similarity improvement is claimed for multi-part aggregation.

See [audio privacy and compatibility](AUDIO.md#privacy-and-compatibility)
and [private audio backup](PROJECT_BACKUP.md#back-up-private-audio-separately)
for storage and provider boundaries.

<a id="chapter-audio-comparison-limits-unreleased"></a>
<a id="chapter-audio-comparison-limits"></a>

### Chapter audio comparison limits

`audio-inspect` and `audio-verify` add local chapter-level observations and
optional plan/transcript comparison; [METHODS](METHODS.md#13-chapter-audio-audit)
defines their formulas. Synthetic fixtures test PCM arithmetic, stereo handling,
silence boundaries, malformed input and transcript identity. They do not establish
perceptual quality, natural rhythm, recognition accuracy or speaker consistency.
Full-scale samples indicate possible clipping, not proven audible distortion.
The 20 ms/−50 dBFS/0.1 second silence rule is uncalibrated: quiet speech can fall
below it, and breath or room noise can remain above it. Bandwidth and noise floor
are explicitly unknown for this audit. Zero-amplitude dBFS is negative infinity,
represented as null, not a finite noise-floor estimate.

The audit takes supplied word timestamps as evidence. They may come from manual
annotation or a separate recognizer, including the optional `audio-transcribe`
workflow. The SHA-256 binding checks file identity. Transcript correctness and
timing accuracy still depend on how the evidence was produced.
Comparison misses may be recognizer errors, tokenization differences or actual
speech differences. Coverage is alignment coverage, not an accuracy probability.
Repeated wording can create alternative alignments. Missing expected words have
no known timestamp; neighboring timestamps only bracket a possible location.
Pause differences are available only at fully aligned boundaries and use external
word timing. A time gap may contain breath or noise. Absence of a discrepancy is
not proof that every spoken word or pause matches the plan. Missing transcript,
unanchored boundaries and exhausted measurement scope remain unknown.

### Speech control evidence

Pronunciation and delivery support describe the inputs an adapter can take.
A respelling changes the text passed to the model. An IPA-capable adapter routes
the author's validated phone sequence into the model. Structured prosody routes
numeric controls into the acoustic model. Listen for the target pronunciation,
prosody and continuity of the author's voice in the rendered passage. A valid
sequence or a successful request leaves those outcomes unmeasured.

Model-predicted phrasing, intonation and energy are not deterministic dramatic
direction. A reference can stabilize identity without stabilizing delivery, and
separate short subranges can introduce continuity changes. Exact silent pause
spans are engineering controls; they do not prove a natural breath or dramatic
beat. No configured adapter currently synthesizes authored breath, so breath
intent fails rendering rather than receiving a silent substitute.

Official ZONOS3 hidden steering uses measured direction vectors, not calibrated
percentages or guaranteed emotions. Conservative doses can still alter timbre,
pitch or loudness; constant request-level steering can drift over long utterances.
Rate-placed spans are approximate around normalization, numbers and dates. The
current installation lacks reading-follow alignment, model pause tokens, speaker
CFG and a steer-release schedule. Raw project references require separate encoder
companions and never fall back to embedding mode.

External synthesis uses an explicitly configured provider. The operator declares
whether its adapter accepts free-text delivery instructions. How a model follows
them depends on the runtime, checkpoint, language and passage. JSON retains the
authored instructions. SSML projects the controls it can represent and warns
when a control needs a separate handoff. A receiving engine may interpret voice,
rate and delivery differently. Local analysis and audio inspection stay local.

Explicit pauses and edge fades can be verified at the PCM sample level. The
pause audible between words also depends on synthesized silence and breath.
The taper smooths the waveform at a join over a short fixed window. It has no
perceptual calibration or validation for long-form speaker consistency. Browser
and synthetic fixture checks verify operation and contract behavior. They supply
no blinded listening evidence about model or recording quality.
See the [pronunciation, delivery and PCM methods](METHODS.md#143-pronunciation-and-delivery-planning).

### Continuous Flow-Matching diffusion synthesis limits (`f5-tts`)

The current bundled F5 loader is unavailable. Existing profiles and retained
artifacts remain readable; transport, cache or export support does not establish
a working local inference runtime. Do not select an F5 profile expecting model
installation or a worker switch. See [retained F5 profiles](AUDIO.md#retained-f5-tts-profiles)
for the explicit external-worker boundary and current alternatives.

No model architecture guarantees repetition-free, intelligible or speaker-matched
output. A compatible external runtime, its checkpoint and reference recording
need their own listening and resource checks; previous synthesis descriptions
are not validation of a currently installed runtime.

### Manual manuscript association limits

Manually selected quotes require explicit retention and exact source/paragraph/claim
pins. Anchor review detects structural changes, not semantic contradictions or
factual support. Moved or ambiguous quotes require review; claim pins change only
through an explicit revision. Zero saved links do not prove a claim is unused.
The source recheck is optimistic and does not lock manuscript editors. Backups
include retained private quotes; this workflow creates no full manuscript blob.
See [retention and compatibility](research/USAGE.md#associate-a-manuscript-quote-with-a-claim).

### Research and external-library limits

Zotero owns bibliography and reading; Lixity retains selected evidence and authored
records. Their backup requirements are separate. An integrity audit verifies
retained bytes, references and citations; it cannot verify historical truth,
chronology or the completeness of an external library. Native integration checks
are bounded synthetic tests, not certification of every platform or collection.

Source analysis uses its own `source_internal` reference and unverified supplied
context. Retaining a historical source does not make it a manuscript style norm;
lexical overlap does not establish factual support or appropriate context.
Search does not resolve contradictory prose or accept a hypothesis for the author.

PNG/JPEG images retain exact source versions and stay outside text analysis.
Header validation and browser preview do not establish complete codec validity or
historical authenticity. Geographic coordinates and routes are authored data;
rendering a map does not verify a journey or sightline. An unavailable image
never silently resolves to a different version.

RIS migration is additive; verify attachment identities, retained citations and
restoration before retiring a workflow. Automatic background/cloud synchronization,
audio/video transcription, image OCR and visual AI are not implemented. PDF
extraction or an external OCR worker does not establish recognition accuracy.
Current media, provider and schema boundaries live in [Research usage](research/USAGE.md).

### Robust comparisons and statistical claims

Median/MAD and the noise-adjusted $z^*$ describe contrast within the supplied
manuscript. A normal-consistency multiplier does not make arbitrary chapter
features normally distributed; `split_mad()`, `medcouple()`, `adjusted_boxplot_fences()`,
and `huber_location()` expose skew-aware and M-estimator primitives without
replacing the chapter-baseline assumptions. When `MAD = 0` on a varying series,
`StyleFingerprint` falls back to `sn_estimator()` / `qn_estimator()`, marking
`zero_mad_varying` only if both are non-positive or non-finite. Jeffreys
continuity-adjusted binomial/Poisson SEs and the sample-SD `asl` SE prevent
zero-SE collapse on 0%/100% or zero-hit chapters without establishing population
certainty; missing SE still means no estimated measurement error.

BH/BY are established selection procedures **given valid null probabilities**
and their dependence conditions. Lixity's normal-tail probabilities suffer from
**self-calibration circularity**: each chapter contributes to the manuscript's
own median and MAD against which it is then scored, inducing in-sample
dependence and finite-sample ratio distortions whose null calibration is not
established. Applying BH or BY to these same-manuscript scores—or inspecting
exploratory runs/lag diagnostics—does not repair that circularity.
`fdr_flagged` is therefore an **uncalibrated descriptive selection** under the
implemented model, and `expected_false_positives` is a standard-normal reference
expectation, not an observed error count. Establishing calibrated inferential
thresholds remains an open boundary for future work (for example, via
leave-one-out chapter baselines or constrained block/chapter-order permutation
tests under explicit exchangeability strata; naive chapter-label permutation
alone preserves unordered values and cannot calibrate same-sample outlier
scores). Cliff's delta describes ordinal contrast, not quality.
Definitions and active thresholds: [METHODS §§1–4](METHODS.md#1-robust-house-style-baseline).

The additive `meta.interpretation` legend identifies model selection explicitly.
With two distinct observations per feature, z* is available but its ideal
exact-arithmetic magnitude is bounded by 1/1.4826. The default cutoff cannot
flag ordinary such pairs; numerical midpoint rounding can exceed the ideal
bound. Per-feature zero-SE bounds guard unreachable-cutoff claims and a
rounding-sensitive status discloses material differences. The UI/text
warn per feature about unreachable cutoffs. Neither five observations nor any
other fixed minimum establishes inferential validity; no general n≥3 MAD ceiling
is assumed. Paragraph marks, chapter bands, deviation flags and FDR have different
reference populations/rules and must not be treated as one decision threshold.

Paragraph comparisons use a chapter-local reference. Short paragraphs, fewer
than three eligible paragraphs or a zero scale can leave the comparison
unknown even when the value is measured. Many zero pattern counts can yield
a zero scale even after the Sn and Qn fallbacks.
Measured values remain available for passage review.
[Paragraph comparison method](METHODS.md#9-paragraph-layers-within-chapter-colouring)

Style axes now use PCA of standardized tied midranks on one common complete
chapter set, with ridge shrinkage $(1-\lambda)C + \lambda I$ when $n \le p$ or
$\lambda_{\min} \le 10^{-6}\lambda_{\max}$ and regularized Mahalanobis distances
($D_M$) per complete chapter. **Since v0.9.1:** the distance uses the same
standardized midrank rows as the covariance. Earlier builds could instead use
noise-adjusted z* cells, yielding an incoherent distance; historical values must
be recomputed. Synthetic tests check a closed-form collinear solution, the
production `from_metrics()` path, ties, incomplete chapters and invariance to
optional z* fields. These establish coordinate correctness, not calibration.
The reported eigenvalue shares belong to the regularized matrix and need not
match empirical score-variance shares. Covariance and scores share the rank space;
missing measurements are not imputed. At least three complete chapters and
three varying baseline-usable features are required, with constant columns
dropped on that set. Incomplete chapters have no dimension scores. Complete-case selection, small samples, and shrinkage regularization still limit interpretation. Score flags and Mahalanobis distances are
descriptive and do not validate prose quality or simultaneous confidence.
See [METHODS §5](METHODS.md#5-exploratory-style-dimensions).

#### Sensitivity of chapter selection to estimating the reference

Run `PYTHONPATH=src python scripts/check_null_selection.py`. The control
uses one feature, independent standard normal chapter values, zero measurement
SE and nominal $q=0.05$. In each trial the same draws supply two tests, one
with known centre and scale (0 and 1), one with the sample median and
$1.4826$ times the sample MAD. The production tail and step-up functions
are identical. Every null is true, so the false discovery proportion is
one if anything is selected and zero otherwise.

| Chapters | Known BH | Same-sample BH | Known BY | Same-sample BY |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 475 | 3331 | 204 | 2876 |
| 10 | 525 | 2468 | 175 | 1808 |
| 26 | 516 | 1814 | 146 | 990 |
| 100 | 524 | 1107 | 99 | 333 |

Each cell counts trials with at least one selection out of 10,000 per
row (Python 3.12.16, `random.Random(20261214 + n).gauss(0, 1)`).
At 26 chapters the same-sample rates are 18.14% for BH and 9.90% for BY,
with 95% Wilson intervals of 17.40–18.91% and 9.33–10.50% respectively.
The intervals quantify Monte Carlo variation in the specified experiment.
These are neither per-chapter probabilities nor estimates for a particular
book. Actual manuscripts can have nonzero SE, dependent features, repeated
values, missing measurements and register exclusions. A correct
[step-up implementation](METHODS.md#step-up-selection)
cannot by itself justify a calibrated interpretation of its inputs.

### Lexical diversity

Length, word distribution and estimator parameters can each affect comparisons.
Bestgen's learner essays and monologues separate sensitivity to sample length
from sensitivity to draw or window size. The main 50-token setting differs
from Lixity's 42-token HD-D draw. MATTR also gives boundary tokens fewer
windows than tokens in the middle. Reordering the same vocabulary can change
MATTR while preserving HD-D. [Bestgen (2024)](https://doi.org/10.1111/lang.12630) ·
[Bestgen (2025)](https://doi.org/10.1016/j.rmal.2024.100168)

Minimum lengths depend on the index, population and task. Studies of spoken
and written learner samples help explain Lixity's decision to withhold short
results. The local 100-token floor follows the implementation's display
policy. Its reliability in manuscripts remains unmeasured. [Koizumi and In'nami (2012)](https://doi.org/10.1016/j.system.2012.10.012) ·
[Zenker and Kyle (2021)](https://doi.org/10.1016/j.asw.2020.100505) ·
[Kyle et al. (2024)](https://doi.org/10.1017/S0272263123000402)

Brown, Hashimoto and Brown (2026) evaluated lexical diversity measures from
1,225 written responses by learners of Spanish against a receptive
lexico-grammar test. A composite performed best in their data. Assessing
readers' experience of an edited passage would require a study of that task.
[Study](https://doi.org/10.1017/S0272263126101715)

Lixity computes HD-D without simulated draws. The exact expectation still
describes the supplied sample. Compare like parameters and regenerate older
reports if those parameters or segmentation have changed.
[Formula and guard details](METHODS.md#6-lexical-diversity-indices)

### Linguistic proxies and literary interpretation

Source offsets, Markdown exclusions and counted units follow the
[analysis method](METHODS.md). A displayed paragraph can include material
excluded from its denominator.

German filter counts and German, English and Dutch sensory counts can
change after the noun and word stem corrections. The narrower patterns can
miss compounds, and metaphorical uses such as *a bitter defeat* still count. Reanalyse both drafts with the same settings before comparing
them. The noun check depends on capitalization and the preceding word.
It can miss *sein fester Glaube* or a noun written in all capitals.

Passive, tense, adjective, nominalization and modality fields count lexical
markers or suffixes. For example, German `werden` also marks future tense or
becoming. English *was tired* can describe a state. These
counts do not identify syntactic voice or distinguish epistemic uncertainty
from obligation. Sentence segmentation and syllables are also heuristic;
utterance abbreviations (`no.`, `co.`) split sentences and tokenless
fragments do not count as sentences.
Suffix cues over-include on purpose-ambiguous words: English nominal `-th`
counts *month/health/truth*, German adjective `-ig`/`-al` count
*König/Saal*, German nominal `-ik`/`-ur` count *Musik/Natur*. Modal lexicons
have unequal morphology coverage (German and Dutch include preterite forms,
the other five language profiles cover present forms only, and `generic` has no
modal lexicon), so `modal_density` is **not comparable across languages**.

The [readability formulas](METHODS.md#7-language-specific-readability) use
estimated syllables and measured sentence length. Compare scores within one
profile and inspect both inputs. A language change or a translation can change
the formula, tokenization and syllable estimate. Amstad's original calibration
protocol remains unverified here. LIX can still be available when estimated
syllables are unavailable.

Readability research evaluates specific tasks against defined outcomes.
Loefflad et al. tested German grammatical feature extractors on controlled
examples, then evaluated their usefulness on CEFR-graded readers. Lixity's
length-based scores describe the manuscript and can guide the next close
reading. A study of readers would be needed to assess the effect of a revision.
[Loefflad et al. (2026)](https://aclanthology.org/2026.bea-1.6/)

Showing/telling is a composite of those visible signals. Empty rankings and
zero fallback scores do not establish equal artistic effect. Without explicit
dividers, pacing scenes are chapter placeholders. Short sentences, perception
verbs and vocabulary contrast do not establish immersion, tension or a reason
to rewrite. Repeated sentence-start runs (`repeated_start_runs`) do not
distinguish rhetorical anaphora from unintentional repetition, and adjacent
sentence content-word overlap (`sentence_overlap_pct`) measures exact
lowercased surface-token sharing within paragraphs rather than semantic
coherence, coreference or inflected lemmas. Similarly, dialogue cadence
(`short_turns`, `long_turns`) and quoted-versus-narration sentence length
contrast (`dialogue_asl`, `narration_asl`, `asl_contrast`) operate on
recognized quotation spans rather than speaker turns: a single utterance
interrupted by an unquoted reporting clause counts as two shorter quoted spans
and leaves the reporting clause in unquoted narration. Scene/register targets are explicit author preferences, never
hardcoded genre norms. [Underwood's expert discussion](https://tedunderwood.com/2024/01/05/can-language-models-predict-the-next-twist-in-a-story/)
illustrates why surface predictability and narrative experience differ.

Dialogue turns are quotation segments without speaker attribution. Character
mentions depend on supplied names or literal project aliases; declared viewpoint
chapters are separate metadata, not inferred first-person presence. There is no
NER or coreference. Hook and repetition scores also locate surface patterns;
deliberate calm endings and repeated motifs can be appropriate author choices.

#### Scene evidence and author intent

The [scene method cards](METHODS.md#scene-evidence-and-dramaturgical-rehearsal)
specify the unit and dialogue and length measures. Letters and quoted terms
can affect the recognized share, and indirect speech can fall outside it.
A chapter stands in for a scene when the manuscript supplies no explicit
divider. Zehe et al. evaluated segmentation against annotated narrative
boundaries with varying results across subcorpora. That is a different task
from measuring an author-defined unit. [Zehe et al. (2025)](https://aclanthology.org/2025.naacl-long.500/)

The floor for differences between the two halves is a display guard. The
wire value `steady` means the legacy cutoffs were not crossed. Equal halves
can still contain substantial variation. Reordering author-intent cards
changes the rehearsal only. Changed source or analysis context calls for
reviewing the anchor.

### Structural diagnostics

These diagnostics preserve their declared numerical definitions; an exact
implementation does not validate the underlying model:

- `pelt_changepoints` uses exact unpruned dynamic programming on
  global-SD-standardized series with mBIC-inspired default penalty $3\ln n$: $O(n^2)$
  time and $O(n)$ storage. The retained singleton/zero-variance guard violates
  the PELT pruning premise, so no pruning or linear-time claim is made.
  Anchored variance updates reduce cancellation; exact optimization of this
  guarded objective does not validate its Gaussian model or a narrative break.
  [Killick et al., Theorem 3.1](https://arxiv.org/abs/1101.1438v3).
- Sn uses the original low outer/high inner medians and factor 1.1926. Qn
  preserves its pairwise-distance rank with modern factor 2.21914; neither
  applies finite-sample correction. Normal-consistency factors, finite bias
  corrections and robustness remain distinct. [Original paper](https://wis.kuleuven.be/stat/robust/papers/publications-1993/rousseeuwcroux-alternativestomedianad-jasa-1993.pdf),
  [maintained reference](https://cran.r-project.org/web/packages/robustbase/robustbase.pdf).
- Early/late Wasserstein integrates the exact empirical-CDF difference;
  merged CDFs also give KS $D$, with $D=0$ returning $p=1$ and stable survival
  evaluation. The same asymptotic probability model remains: ties, short
  samples, serial dependence and fitted distributions are not calibrated by
  this numerical correction. Mann–Kendall `tau` remains tau-a, with a
  tie-corrected approximate normal probability for $S$ (and Hamed–Rao 1998
  autocorrelation variance correction for $n \ge 8$), not tau-b. `trending_features`
  and `shifted_features` apply Benjamini–Hochberg FDR (`q = fdr_q`) across
  tested features, which still depends on the uncalibrated underlying $p$-values.
- The graph exponent follows the approximate discrete estimator in
  [Clauset–Shalizi–Newman Eq. 3.7](https://arxiv.org/abs/0706.1062v2).
  The current continuous fitted CDF and ordinary KS probability do not implement
  its refitted goodness-of-fit procedure. Graph degrees are dependent too;
  neither a fit distance nor a small sample certifies a scale-free graph.

Early/late splits are chapter-count midpoints, not learned narrative boundaries.
Signed Dunning keyness ranks token contrast; it has no multiplicity adjustment.
Chapter-to-rest JSD is raw divergence in nats, not its square-root distance or
an external Delta authorship test. Inspect driver words in context. Formula
details and unchanged field contracts: [METHODS §4c](METHODS.md#4c-structural-diagnostics-structural_diagnostics).

**Accessibility / data visualisation (WCAG 2.2).**
- Colour must never be the only channel (SC 1.4.1, 1.3.3): the heatmap
  prints the numeric z* values, the band chart encodes band/median/outliers
  by position and shape, every chip reveals tense + value as text on click.
- Contrast targets are 3:1 for relevant non-text UI and 4.5:1 for normal text.
  Lixity chooses heatmap text from each cell’s luminance and
  tests the full blue/orange scale. This does not certify every canvas mark or
  every color-vision condition; numeric labels remain essential.
- WCAG 2.5.8 has a 24×24 CSS-pixel minimum with defined exceptions. Paragraph
  chips and dimension controls use at least 24×24,
  increasing to 44×44 for coarse pointers. Pressed chips retain their target
  size, and long strips scroll horizontally. These checks do not establish
  conformance for the entire interface or every canvas mark.
- Diverging scales have a meaningful midpoint: zero deviation from the
  within-manuscript reference (median in the robust style calculation).
- See [visual design rationale](ARCHITECTURE.md#visual-consistency-and-evidence)
  for evidence, typography choices and the limits of automated UI checks.

## 2. Stability register

The current cross-cutting limits below replace the completed-bug checklist.
Historical fixes and release-specific evidence remain in [CHANGELOG](https://github.com/mfahsold/lixity/blob/main/CHANGELOG.md),
[release notes](https://github.com/mfahsold/lixity/tree/main/docs/releases) and the
[archived register and verification snapshot](https://github.com/mfahsold/lixity/blob/123b198db2b3d276b4bba71664e4e6b989377247/docs/STABILITY.md#2-stability-register).

> Recheck these limits when methods change or before a minor release. Use the
> changelog and pinned snapshots for release-specific verification evidence.

| Surface | Remaining boundary | Maintained reference |
| :--- | :--- | :--- |
| Numerical reproducibility | Floating-point last bits can differ across interpreters/platforms. | [Methods](METHODS.md) |
| Large dashboards | Bundled assets and full offline text increase document size; opening paragraph details lazily does not remove the retained text payload. | [Architecture](ARCHITECTURE.md) |
| Workspace status | File-derived status is advisory; timestamps and restored files can be misleading. Unknown is not success. | [Workspace interfaces](AGENTS.md) |
| Optional project adapters | Core checks do not verify a project's launcher, export tools or local runtime. | [Installation](INSTALLATION.md) |
| Publication formats | Font coverage and layout limits remain; no EPUB, PDF/UA or PDF/X certification is claimed. | [PDF export](WORKSPACE.md#download-a-manuscript-pdf) |
| Agreement drafts | Built-in PDF fonts do not cover every script; download text for external rendering and retain reviewed documents in project storage. | [Project interface](AGENTS.md) |

Empty optional signal fields, unavailable small-sample metrics and missing
rankings must be interpreted using their configuration/availability metadata.
They are not evidence of no signal or equal literary effect.

## Sensory and micro-pacing descriptors (v0.8.0)

Sensory lexicon matches can be figurative, negated or ambiguous and can miss
implicit description. Cue density and the cue/filter ratio are not validated
immersion measures; a higher value is not better writing. A zero denominator
makes the ratio unavailable. Language-specific lexical coverage differs, so
raw values should not be used to rank translations or languages.

Stratified MATTR uses morphology-based categories rather than contextual POS
tagging. Category membership can be wrong and sparse subsets return unknown.
Compare only equivalent category/window settings; the statistic describes
word-form repetition, not semantic depth or action quality.

Sentence-length CV and rolling means depend on tokenization and sentence
boundaries. Short chapters offer little evidence, and smoothing hides local
variation. Each sparkline has its own scale: equal bar heights across chapters
do not imply equal sentence lengths or narrative speed. No sentences means
no measured rhythm, even though the current CV field uses a zero sentinel.

<a id="revision-time-series-and-sparse-history-unreleased"></a>
<a id="revision-time-series-and-sparse-history"></a>

## Revision time-series and sparse history

Revision snapshots depend on explicit editor saves (`ManuscriptStore.save()`).
External edits outside the native editor are not recorded until the next editor
save, and missing intermediate intervals are never interpolated. When a draft
contains zero sentences or zero tokens, `asl` and `dialogue_ratio` are stored
and returned as `null` rather than `0.0`. Single-revision manuscripts report
`has_baseline: false` with `deltas: null` until a second revision is saved.

<a id="dramaturgical-heuristics--genre-corridors-unreleased"></a>
<a id="dramaturgical-heuristics--genre-corridors"></a>

## Dramaturgical heuristics & genre corridors

- **Sticky sentences:** glue-word density depends on curated `function_words`
  lexicons and sentence splitting; `generic` sets `sticky_available: false`.
  A high glue-word share often reflects explanatory clauses, dialogue cadence,
  or complex syntax rather than a writing defect.
- **Dialogue tag density:** relies on curated per-language speech-attribution
  verb lists (`generic` sets `dialogue_tag_available: false`), clamping tag
  searches at sentence terminators (`.`, `!`, `?`) and adjacent quote
  boundaries. Action-beat attributions and unlisted verbs are missed, while
  narrative uses of listed verbs can match. `dialogue_tag_pct` is capped at
  `100.0` and is a surface density proxy, not speaker-attribution parsing.
- **Scene entry/exit hooks:** `classify_scene_hook` inspects only the first and
  last sentence of a scene using surface cues. `"action"` is the fallback for
  any non-empty sentence that is neither dialogue, question, nor reflection; it
  does not verify semantic plot action.
- **POV chapter-absence gaps:** computed strictly from explicit author-declared
  `declared_pov_chapters` in character profiles, never inferred via NER or
  narrative focalization.
- **Genre reference corridors:** The four built-in presets are
  literature-grounded heuristic orientation bands (`basis: "literature_grounded_heuristic"`),
  not calibrated population norms, and are subject to five structural limits:
  (1) **Within-genre variance:** stylistic dispersion inside any broad fiction
  category routinely exceeds between-genre differences (Hettinger et al. 2016;
  Piper 2018); dialogue-driven literary novels of manners (e.g., Austen,
  Fontane) legitimately exceed the `literary` `dialogue_pct` upper bound.
  (2) **Language shift:** primary empirical grounding reflects English fiction
  with German cross-checks; German subordinate-clause syntax and nominal
  compounding shift raw word-per-sentence counts, and other languages (`fr`,
  `es`, `it`, `pt`, `nl`, `generic`) are uncalibrated.
  (3) **Historical period shift:** sentence length has declined steadily from
  the 19th to the 21st century (Underwood 2019), so historical prose sits
  systematically higher on `asl` than modern presets.
  (4) **Surface-proxy coupling:** `dialogue_pct` counts typographically marked
  direct speech only, omitting indirect speech and free indirect discourse
  (Brunner 2013), and high dialogue share mechanically elevates `staccato_pct`.
  (5) **Scene-boundary mismatch:** `avg_scene_words` (`basis: "structural_heuristic"`)
  measures explicit typographical dividers and falls back to chapter word
  counts when none exist, which does not match narratological scenes
  (Zehe et al. 2021). For high-precision editorial review, compare chapters
  within the draft, compare saved revisions, or derive a project-specific
  empirical quantile corridor via `derive_empirical_corridor`.
  [Derivation, citations and provenance](METHODS.md#dramaturgical--structural-heuristics)
- **Paragraph inline evidence layers (`sticky`, `dialogue_tag`, `echo`):**
  `sticky` and `dialogue_tag` return `status: "unavailable"`
  (`reason: "language_unavailable"`) for `generic` or languages without
  curated `function_words` / dialogue-tag verb lists. `echo` highlights
  same-paragraph repetitions (`>= 2` occurrences, length `>= 4` excluding
  function words) regardless of whether repetition is intentional
  rhetorical cadence (anaphora/epizeuxis) or accidental echo.
- **Voice separation & adverbial dialogue tags:** `voice_separation` compares
  surface lexical cosine similarity, ASL, and `?!` density between quoted
  spans and narrative prose; it reports `"unavailable"` when either partition
  lacks sufficient words and does not model character-specific voices or
  unquoted/free indirect speech. `adverbial_tags` relies on curated per-language
  manner-adverb and attribution-verb patterns; non-adverbial modifiers or
  adverbs separated from the attribution verb are not counted.
- **Within-scene changes & pacing plateaus:** scenes under the sample floor
  report `scene_dynamic: "insufficient_length"` with `null` shifts and no
  per-half observations. `pacing_plateaus` (`"low_exit_hooks"` or
  `"flat_pacing"`) flags uniform runs across `>= 3` consecutive scenes as
  descriptive review prompts, not structural defects (deliberate meditative
  passages or epistolary sequences can legitimately exhibit steady pacing).
- **Implicit scene breaks & lexical cohesion drops (`implicit_breaks`):**
  heuristic paragraph-boundary cues (`time`, `place`, `character`,
  `cohesion_drop`) detect surface transition markers within explicit scenes.
  `cohesion_similarity` (Jaccard overlap of lowercase content tokens `>= 3`
  chars across adjacent 2-paragraph windows, requiring `>= 10` content words per
  window and triggering `cohesion_drop` at `<= 0.05`) is a lexical surface
  signal: rapid dialogue exchanges or figurative shifts can trigger low overlap
  without a plot break, and short scenes can lack enough content words.
- **Character review questions.** Similar spellings are a heuristic for review.
  A spelling match does not establish confusion or pronunciation. The first
  mention and the gap between mentions depend on configured name patterns,
  which can overlap. A character can appear throughout a gap under a pronoun.
  The examples are selective, with no recommended cast size or gap length.
- **Character voice separation & interaction matrix (`character_voices`,
  `character_interactions`):** deterministic single-speaker adjacent-window
  attribution skips ambiguous multi-speaker or unattributed turns and marks
  characters below `min_turns` (`3`) as `"insufficient_turns"` with `null`
  metrics. `character_interactions` counts `turn_exchanges` only across adjacent
  attributed turns (reset on unattributed turns and chapter boundaries) and
  `co_chapters` across chapters where both figures are mentioned or speak;
  unattributed rapid banter or missing aliases reduce exchange counts. Short
  turns or dialectal contractions can skew `function_word_share` and `asl`; this
  is not coreference resolution or stylometric authorship attribution.
- **Rhythm profile (`rhythm_profile`):** `asl_cv`, `asl_iqr`, `burstiness`,
  `length_entropy`, and `normalized_entropy` require `sentences >= 2`
  (`available: false` otherwise; `burstiness` also requires `mean > 0`).
  Three-bucket Shannon entropy (by default `short <= 6`, `medium 7..20`,
  `long > 20`) depends on sentence splitting and bucket thresholds; high or low
  entropy or burstiness is a descriptive dispersion signal, not an aesthetic or "AI-ness"
  verdict.
- **Indirect speech (`indirect_speech`):** relies on curated reporting/reflection
  verb + complementizer patterns and German *Konjunktiv I* surface cues
  (`language_unavailable` for `generic`); German *Konjunktiv II* matches require
  a curated reporting/cognitive verb + comma before the pronoun. It misses unmarked free indirect
  discourse (*erlebte Rede*) and can match non-speech cognitive verbs or
  archaic subjunctive forms.
- **Enriched revision diff (`length_entropy`, `sticky_pct`,
  `indirect_speech_per_1000`):** revision snapshots report `null` when a
  revision has too few sentences or words for a metric. Deltas in
  `lixity-timeline/1` and `lixity-diff/1` are descriptive differences between
  two snapshots, never an editorial quality verdict.
- **Opening discourse connectors & narrative-arc quarters (`transition_cue`,
  `transition_summary`, `arc_quarters`, `arc_questions`):** `classify_opening_connector()`
  relies on sentence-initial surface connectives in non-quoted opening sentences and
  returns `"unavailable"` for `"generic"` or empty scenes; implicit causal links inside
  parataxis or mid-sentence subordinators are counted as `"direct"`, and dialogue-first
  openings always classify as `"direct"`. `arc_quarters` requires at least 4 measurable
  scenes (`[]` otherwise), partitioning scenes by cumulative words rather than plot acts.
  `arc_questions` are structured review prompts grounded solely in measured runs and
  contrasts — steady middle chapters or temporal sequences can be intentional in episodic,
  slice-of-life, or atmospheric narratives.

## Quotation review limits

A nearby term can suggest several readings. Suggestions use local cue words
and carry no calibrated probability. Direct speech shares describe confirmed
spans only. Consider the unreviewed share before comparing chapters. The
review inherits the quotation scanner's boundaries, including its limitations
for nested or interrupted speech. Decisions bind to the relative manuscript
path, language, chapter heading, paragraph and span. Unique unchanged passages
survive line shifts. Repeated identical paragraphs require the same source
digest and position. Changed or missing anchors are excluded from totals.

Speaker attribution is a separate task with its own annotations. The
Project Dialogism Novel Corpus records quote types, speakers and listeners.
A 2026 preprint evaluates automated assignment of quotes to characters on
classical English novels in that corpus. Lixity's decisions classify how a
passage is used, and attribution to a character remains an editorial task.
[PDNC](https://aclanthology.org/2022.lrec-1.628/) ·
[Michel, Attali and Epure (2026), December revision](https://arxiv.org/abs/2608.02359v2)

Title matching folds case and whitespace. It can miss variant titles and
confuse unrelated works. Reference cues, artist names and earlier decisions
are heuristic evidence. Only simple Markdown italics with title evidence
enter review outside marked quotations. Formatting alone cannot identify
lyrics. German leading elisions such as ’ne can resemble single quotes.

### Checks on annotated prose

The [offline evaluation protocol](https://github.com/mfahsold/lixity/blob/main/tests/fixtures/voice_cues/README.md#external-literary-editions)
compares fixed editions before and after the English opening-apostrophe,
clause-marker and German numeric-range changes. No manuscript model was
trained. Each row has its own annotation target.

| Comparison | Development | Other authors or texts |
| --- | --- | --- |
| [PDNC](https://aclanthology.org/2022.lrec-1.628/) quotation words, whole files, pooled F1 | Three novels, 96.25% → 96.42%. The change comes from Chopin. | Three reserved novels unchanged at 96.03%. Six further novels, 91.236% → 91.240%. |
| [GermAnProse](https://aclanthology.org/2026.latechclfl-1.25/) direct speech words | Tieck 99.96% and Ebner-Eschenbach 89.78% F1, unchanged. | Kafka 99.42% and Kleist 44.62%, unchanged. Only five of 44 annotated segments in the Kleist edition have recognized quote marks at both edges. |
| [GUM](https://gucorpling.org/gum/) and [GDTB](https://aclanthology.org/2024.emnlp-main.684/) explicit cause or purpose markers, exact span overlap | Wells excerpt, 2/5 → 4/5. | Lovecraft, 0/8 in both runs. These discourse labels partly derive from automatic conversion. |
| [DTA samples](https://github.com/rubcompling/nodalida2021) with attached punctuation | Two fewer extra breaks in one numeric range. 31 of 36 internal sentence ends found in both runs. | The 1830 sample retained 37 of 39 internal ends with 12 extra breaks. |

Quotation membership differs from direct speech. Unmarked speech and
quoted titles can disagree with the reference even when punctuation is
read correctly. A missed closing mark can affect many consecutive words.
The whole-file scan stresses this failure mode. Keeping the same words and
resetting the scanner at numbered headings in all twelve English editions
changed pooled F1 from 93.34% to 93.50% with the revised scanner. The
gain was confined to Dunbar. Lixity already bounds manuscript scans by
chapter. Check heading detection before interpreting a chapter comparison.

Both GUM passages are in the upstream training split. Neither contains a
body token labelled `reparandum`. The overlap measurements cannot validate
self-corrections, fragments or changes of narrative voice. A few correlated
examples in historical editions give no population error estimate.

## Literary traces

Repeated language can be incidental. Short chapters, dialogue, point of
view and explicit scene boundaries affect comparisons. Lexical echoes cannot
establish a character's motivation, narrative resolution or literary merit.
Quoted text can include titles and thoughts. A marker can also be a homograph.
Literal variant searches may match inside longer words. Automatic lists and
sample excerpts are bounded. Open the full passage to check context.

Chapter range cues are reading prompts. German and English candidate
phrases exclude one-word imperatives like “Wait.” and one-word ellipses
alike. An unrecognized verb can make a sentence look incomplete. Unfamiliar
names, coordinated verbs, relative clauses and sentence boundaries affect
the result. The current checks use the default verb patterns or the selected
local grammar model. Changing only the tense marker expressions or the
quotation scope for tense counts should leave fragment matches unchanged.
An optional parser can miss a finite form or attach a predicate to the
wrong clause. A missing relative-clause label can hide a genuine fragment.
A common noun misclassified as the root can also yield a false positive
under `context/7`. The rule deliberately misses many coordinated, longer
and unmodified phrases. Keep human decisions separate from these cues.
A speaker saying “I mean” can be insisting on a claim.
An unmarked correction can be missed entirely. “Since” can refer to time.
A purpose clause need not explain a narrator's reasoning. Both dialogue
and narration contribute. Compare results only under the same
`range_cue_method`, language profile and settings.

Unmarked speech is a separate reading cue. No quotation boundary,
speaker attribution, tense count or dialogue share changes. A report or
a list after a colon can look like speech. Untagged turns and longer
attributions often go undetected. A zero in a quotation-only group
follows from the outside-only rule. The heuristic label beside cue
percentages signals classification uncertainty. It supplies no calibrated
probability. Comma pairs are an approximation of clause structure and
temporal and causal readings can coexist.

The previous-sentence check in `context/6` and `context/7` can miss a
correction that changes several words or follows a longer aside. Similar
sentence structures can reflect changed circumstances. Adjacent unquoted
paragraphs can belong to different speakers. Check the original passage.

The [evaluation protocol](https://github.com/mfahsold/lixity/blob/main/tests/fixtures/voice_cues/README.md)
separates known regression examples, synthetic challenges, a 200-passage
synthetic pilot and selected passages from two novels. The pilot has
one provisional AI reading per case. AI judgments and deliberately balanced cases
cannot establish how often an author will encounter a false alarm.
English literary self-corrections lack agreed positive cases in this
selection. Independent human annotations across authors and genres
are still needed.

Reviewers may agree on an interpretation for the wrong reason. Pairwise
agreement excludes abstentions, so a high value can coexist with many
unresolved passages. A reviewer code identifies a sheet, without proving
independence. Passage ratings alone cannot validate a change of narrative
voice between chapters.

Use ranges within the same edition and inspect the counts, especially when
one range is short or coverage differs. Filtering changes the evidence
available on each side. Quotation boundaries cannot establish who is speaking
or thinking. Viewpoint declarations apply to whole chapters. Recheck their
chapter numbers after moving text. A larger share alone cannot
establish a change of voice. The first, middle and last examples describe
locations in reading order and have no statistical rank.

An author’s decision to keep a repetition can cover several word matches.
Setting a recurrence aside applies only to its exact span. Both decisions
are local to an edition and require verified text. They leave the measured
counts and the separate passage review status intact.

Revision details list current chapters. Removed chapters affect full totals.
Matching scene positions do not establish narrative identity. Moves and splits
can appear as insertions and deletions. A paragraph block is a reported change
in prose, not a count of individual edits or an attribution to an editor.

The latest 200 local snapshot positions are eligible, excluding the current
digest. Missing retained text leaves a gap. External Git history and unsaved
drafts are outside the comparison. Repeated saves of identical bytes share
a revision identity. An unchanged paragraph must be unique in both
versions for a decision to follow it automatically. Changed wording at the
same location and ambiguous repeats can require another review. Replacement
text at an old paragraph position is only a candidate. The saved decision
list can retain entries when examples are resampled or removed. It offers
a jump when the stored range maps to a verified paragraph. A dossier
reference remains pinned to the original digest. The current reader can show
a separate link when the whole paragraph is unchanged and unique among the
rendered passages of the same edition. Nearby words are a sample
and shared paragraphs can suggest a scene link even when the action has
changed. Fully rewritten scenes and cross-chapter moves can escape matching.
