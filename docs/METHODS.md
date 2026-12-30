# Mathematical methods

> Version line: this documentation describes source **v0.9.8** on the pre-1.0 **0.x** line.
> [Release history and numbering](https://github.com/mfahsold/lixity/blob/main/README.md#release-citation-and-license).

These definitions, defaults and implementation limits serve manuscript revision
and exploratory linguistics. The [linguistic workflow](USAGE.md#linguistic-text-analysis)
covers reproducible inputs, settings and outputs. See [Stability](STABILITY.md)
for research context and limits and [Usage](USAGE.md) for flags.

## What the checks establish

| Question | Evidence | Limit |
| --- | --- | --- |
| Does the rule satisfy its mathematical specification? | Lean 4 proofs for [tense dominance](https://github.com/mfahsold/lixity/blob/main/proofs/Dominance.lean), [review thresholds](https://github.com/mfahsold/lixity/blob/main/proofs/Review.lean), [uncertain context](https://github.com/mfahsold/lixity/blob/main/proofs/Context.lean) and [multiple testing](https://github.com/mfahsold/lixity/blob/main/proofs/StepUp.lean) | The proofs assume the stated inputs and conditions. |
| Does Python produce the specified result? | Compare Python and executable Lean results on shared cases, especially at boundaries. | Agreement covers the tested inputs. |
| Does the language rule identify the intended words? | Check marked spans against annotated passages and counterexamples. | Coverage depends on the language and corpus. |
| Does this help a writer revise? | Observe a writer locating a passage, judging the result and returning to the draft. | A corpus run cannot establish editorial usefulness. |

Lean is a development tool. A writer can run the built-in analysis offline
without installing a theorem prover.

Review thresholds are configurable heuristics, not universal laws. Read their
active values from passport `meta`; formula constants and estimator conventions
are separate from author preferences.

The corrections in the legacy v1.25.0 release changed measurements and derived results, and passport
schema 5 changes ordered-baseline diagnostics. Before comparing older outputs,
regenerate chapter metrics, passports and reports with the corrected prose
scope, MTLD, robust scale, segmentation, distribution and dimensions. Updating
the source alone leaves stored outputs unchanged.

## 1. Robust house-style baseline

The reference population is the supplied manuscript's measurable chapters.
Retained research sources, including travel accounts and monographs, are not
added to that population. Source analysis uses the same engine on one archived
source version and labels its interpretation `source_internal`; an explicit
source–manuscript comparison produces a separate report, not a new baseline.

### Language and presentation boundary

Language selects tokenization, linguistic features and readability. Median/MAD,
FDR and eigendecomposition use shared definitions. Reports localize decimal
separators at rendering time. JSON values remain numeric. See
[Localization](LOCALIZATION.md) for profiles and limits.

Token, syllable, dialogue and sentence measures share the supported prose scope:
body paragraphs, list items and blockquote paragraphs with `>` delimiters
removed. YAML front matter, code, headings, comments and footnote definitions
are omitted; inline emphasis and footnote anchors are stripped. Sentence
boundaries never cross a blank line: each semantic block is split on its own,
and a block without terminal punctuation stays one fragment unit. This bounded
Markdown policy is not a complete CommonMark parser. Visible prose beneath a
leading document title (`# …`) before the first chapter contributes to global
metrics but not chapter-only reports.
When no document title precedes the chapters, opening prose is measured as
part of the opening chapter. Sentence punctuation and soft wraps help
distinguish prose from a bare title line, which retains its title role.
Paragraph profiles intentionally cover body paragraphs and list items only,
retaining their source line anchors; they omit blockquotes.

The global function-word share is `100 × matching function-word tokens / all
counted tokens` in that same corpus prose scope. Its overview tile uses the
corpus measurement, rather than an unweighted mean of paragraph percentages.
The `CorpusMetrics.function_word_pct` field is `null` when the language profile
has no function-word list, the corpus has no counted tokens, or an older payload
omits the field. The UI reports the missing measurement explicitly.

Configured `word_regex` flags are respected across analysis surfaces; cue
patterns retain their separate case-insensitive contract. The cue pattern
selects the hits and the word pattern supplies the density denominator. A word
pattern may have zero capturing groups (each whole match is a token) or one (its capture
is the token). Multiple capturing groups are rejected with a configuration
error; use noncapturing `(?:...)` groups for additional regex structure.
English and German
default word patterns include Unicode accented letters. LF and CRLF share
semantic paragraph boundaries. Short-paragraph counting uses paragraph
whitespace words and the inclusive configured threshold, including eight-word
paragraphs. Legacy whitespace counts remain distinct from regex token counts.

**Since v0.7.6:** the shared Markdown counting projection uses Unicode NFC for
token, vocabulary, cue and syllable measurements. Configured word/cue patterns
operate on that canonical counting text; their flags are unchanged. Document
boundary patterns and appendix markers still address the original source. Manuscript
bytes, displayed quotations, line anchors and source hashes are not normalized.
Appendix examples inside fenced code or within a longer HTML comment leave
the following prose in scope. A whole comment configured as the marker can
still end the analysis.
Literal evidence maps complete canonical clusters back to original codepoint
ranges; ambiguous inner-cluster cuts retain counts with unavailable mapping.
Legacy raw/clean character counts still describe original codepoints, not
grapheme clusters. This is canonical equivalence, not general linguistic word
segmentation; see [Unicode UAX #29](https://www.unicode.org/reports/tr29/).

Sentence-length measurements apply the word pattern to each recognized sentence
and average the resulting nonempty lengths. Paragraph totals apply the pattern
to the paragraph. Boundary-sensitive custom patterns can yield different totals
at those scopes.

The global UI word count uses the corpus token measurement, matching its sentence
and ASL values. Paragraph/chapter profile views remain narrower: pre-chapter
prose and blockquotes can contribute to corpus counts without paragraph profiles.
The two scope explanations are separate; a missing profile is not missing prose.

v0.7.2 corrects internal straight (`'`) and curly (`’`) apostrophes in the French,
Spanish, Italian, Portuguese and Dutch default word patterns. These orthographic
tokens follow the existing profile convention, not grammatical clitic analysis.
First-person starter matching (`first_person_start_rate` in `analyzer.py`)
extracts each sentence's first `word_regex` token match (lowercased; sentences
without a word-token match are excluded from the denominator), checks both the
full token and its pre-apostrophe stem (`first.replace("’", "'").split("'", 1)[0]`,
e.g. `j'aime -> j`, `i'm -> i`) against the language profile's
`first_person_starters`, and reports `100 × matching_sentences / token_bearing_sentences`
(`0.0` when no sentence contains a word token, or for `generic` which has an
empty starter set). Sentence-start Shannon entropy (`start_entropy`) retains the
exact unstemmed lowercased starter frequencies over the same denominator.
Recompute affected token counts, derived measurements and first-person start
rates before comparing older outputs.

Chapter labels remain available for navigation; changing a title does not
change its prose readability. For even sentence counts, `median_sl_exact`
averages the two middle lengths. The older integer `median_sl` retains its upper
middle value for JSON compatibility; reports use the exact median.

Corpus `dialog_words` and chapter dialogue counts use the configured
`word_regex`, as do their denominators (`tokens` and chapter `words`). Thus
`dialog_ratio` and chapter `dialog_pct` count the same token unit inside and
outside detected quotations. The legacy whitespace count `clean_words` is
unchanged and is not the dialogue-ratio denominator. Recompute older dialogue
reports and dependent style results before comparing across this correction.

The manuscript reader shows the recognized words and the paragraph word count.
A paragraph containing just one marked reply can contribute all of its words.
Chapter bars use the chapter's full analyzed word count to show how much of its
prose falls within recognized marks.

### Perception/filter word cues

Density features (`filter_density`, modal, passive, nominalisation) are counts
over the whole prose scope including detected quotations: a perception verb in
direct speech contributes like one in the narrating voice. The reports do not
attribute speakers. Treat a high density together with the chapter's
`dialog_pct` — a value carried by dialogue is characterisation, not narration.
A narrative-only variant of these densities is a documented candidate for a
future schema, not part of the current contract.

The English default tests each occurrence of 25 forms from the families
*feel*, *hear*, *notice*, *see*, *sense* and *think*. Local noun, compound and
idiom checks suppress candidates such as *a notice* and *common sense*. A
nonfinite perception verb can contribute. Counts, evidence, scene measurements
and the filter component of entry and exit labels share this decision. The
labels also have independent dialogue, question and reflective cues. A custom
filter expression takes precedence, including an empty expression.

The German default skips title-case filter candidates ending in *-en* and
*Glaube* immediately after listed articles, possessives or contractions.
For example, *sein Glaube* and *beim Hören* contribute zero, while *ich glaube*
and *wir hören* each contribute one. An intervening adjective can defeat this
local check. Project expressions bypass it.

The German noun check also covers *der Hörtest* and *dem zweiten Hörtest*.
French distinguishes selected noun phrases such as *du sens* from *je le sens*
and skips the label *Remarque :*. Portuguese skips selected uses of *via*
such as *por via postal*. An isolated *a* is insufficient to exclude it
because *eu a via* can refer to seeing someone. These local checks can miss
other constructions. An explicit project pattern replaces the default checks.

Since v0.7.2 the German cue list includes the indicative present and simple-past
forms of **hören** and **riechen**, alongside the existing listed forms. Their
spellings follow Duden's [hören](https://www.duden.de/konjugation/hoeren) and
[riechen](https://www.duden.de/konjugation/riechen) tables. This is a bounded lexical
extension, not a lemmatizer or a test of narrative distance. For example, a room
that *riecht nach Farbe* contributes a match even without a perceiving narrator;
a somatic description without a listed verb can contribute none. Compounds,
all tenses, subjunctives and participles are not exhaustively covered; ambiguous
*gehört* is not added as a standalone cue. Project `filter_verbs_regex` replaces
the list, including an explicitly empty pattern. Zero means no listed matches,
not an ideal style. Regenerate German filter densities and dependent comparisons
before comparing reports across this change.

### Dimension cutoffs and robust baselines

The 3D dashboard displays up to three derived dimension scores. A point is
flagged when a completed dimension score reaches the configured absolute
cutoff on any displayed axis. All feature contributions must be summed before
testing that cutoff: intermediate partial sums are not dimension scores.
The visual boundary is therefore a box of per-axis cutoffs, not a sphere or
a joint confidence region. Camera rotation and zoom do not change scores.

Per feature $f$ over $n$ measurable chapters with values $x_1,\dots,x_n$:

| Quantity | Definition | Notes |
| :--- | :--- | :--- |
| Centre | $\tilde{x} = \mathrm{median}(x_i)$ | The chapter fingerprint uses the median for every feature. |
| Spread | $\mathrm{MAD} = \mathrm{median}(\lvert x_i - \tilde{x}\rvert)$ | 0 for $n < 2$; `split_mad()` gives asymmetric lower/upper $\sigma_{\mathrm{MAD}}$ around the median |
| Sigma | $\sigma = 1.4826 \cdot \mathrm{MAD}$ | rounded normal-consistency factor $1/\Phi^{-1}(0.75)$; `mad_finite_sample_factor(n)` provides Croux & Rousseeuw (1992) small-sample $b_n$ |
| Skew & fences | $\mathrm{MC} \in [-1, 1]$ (`medcouple()`) | Brys et al. (2004) non-parametric skewness; `adjusted_boxplot_fences()` uses Hubert & Vandervieren (2008) fences ($Q_1 - 1.5 e^{-4\mathrm{MC}}\mathrm{IQR}$, $Q_3 + 1.5 e^{3\mathrm{MC}}\mathrm{IQR}$ for $\mathrm{MC} \ge 0$, swapped exponents for $\mathrm{MC} < 0$) |

The shared median sorts once and retains the ordinary midpoint arithmetic. If
two finite middle values overflow their floating sum, the midpoint uses the
standard library's exact-ratio mean instead. The shared mean applies the same
fallback only when a finite input sequence overflows its ordinary sum; this
also preserves cancellation residuals that could disappear if each observation
were scaled first. MAD reuses the shared median. Ordinary finite rounding,
signed-zero and empty-input conventions are unchanged; this is not a claim of
exact arithmetic throughout every downstream statistic.

The separate `huber_location()` helper uses the clipped score from
[Huber's location estimator (1964)](https://doi.org/10.1214/aoms/1177703732).
Lixity starts at the median and fixes $s=1.4826\cdot\mathrm{MAD}$ there.
For $s>0$ the iteratively reweighted least-squares update uses
$r_i=(x_i-\mu)/s$, $\psi_k(r)=\max(-k,\min(k,r))$ and
$w_i=\psi_k(r_i)/r_i$ with $w_i=1$ at zero.

$$
\Delta=\frac{\sum_i\psi_k(r_i)}{\sum_i w_i},\qquad \mu\gets\mu+s\Delta.
$$

Clipping residuals directly preserves a remote outlier's bounded contribution
even if its weight rounds to zero. Lixity uses $k=1.345$ and stops at
$|\Delta|\le10^{-6}$ in scale units, an unchanged floating-point estimate
or 50 iterations by default. A zero scale returns the median. These are local
numerical choices. The helper requires finite observations, finite $k>0$ and
a finite nonnegative tolerance.

A standardized chapter–feature comparison requires at least
`FingerprintThresholds.min_chapters` observations and a nonzero scale $\sigma$.
When `MAD = 0` on a varying series, `StyleFingerprint` falls back to
`sn_estimator()` and then `qn_estimator()`; only if both are non-positive or
non-finite is the series marked `zero_mad_varying`. Schema 5 marks insufficient
references and both constant and remaining zero-MAD series explicitly,
excluding those cells from $z^*$, nominal FDR and consistency. Raw values and
separately calculated Cliff's delta remain available where supported. Ranked
dimensions and structural measurements can still use varying zero-MAD series.
In `StyleFingerprint.passport()`, non-negative features (`NON_NEGATIVE_FEATURES`)
clamp their lower reference band $\tilde{x} - 2\sigma$ at `0.0`.

Text passports show unavailable reference bands and their reason. JSON uses
`null` for the band when the usable scale is zero and for median, sigma and band when there
are too few observations. The legacy numeric consistency sentinel is qualified
by `measured_cells` and is not a measurement when that count is zero.

## 2. Noise-adjusted deviation (z*)

With a positive MAD the plain robust score is

$$
z_{\text{raw}} = \frac{1}{1.4826} \cdot \frac{x - \tilde{x}}{\mathrm{MAD}}
\quad (0.6745 \approx 1/1.4826\text{; implemented as the exact inverse})
$$

In general, $z_{\text{raw}}=(x-\tilde{x})/\sigma$, using the applicable
positive scale from section 1. Lixity combines that scale with an estimated
measurement error in the chapter score

$$
z^* = \frac{x - \tilde{x}}{\sqrt{\sigma^2 + \mathrm{SE}^2}}
$$

Standard errors per feature (plug-in estimators, fixed constants, see
`style_se` in the analyze schema):

| Feature family | Estimator |
| :--- | :--- |
| Count densities (per 1 000 words) | Continuity-adjusted Poisson (`poisson_se_per_mille`): $\mathrm{SE} = 1000\sqrt{k_{\mathrm{eff}}}/W$, where $k_{\mathrm{eff}} = 0.5$ when $k = 0$ and $W > 0$, else $\max(k, 0)$ |
| Shares (%) | Jeffreys continuity-adjusted binomial (`binomial_se_percent`): $\mathrm{SE} = 100\sqrt{p_{\mathrm{eff}}(1-p_{\mathrm{eff}})/N}$ percentage points, using $p_{\mathrm{eff}} = 0.5/(N+1)$ when $p \le 0$ and $(N+0.5)/(N+1)$ when $p \ge 1$ |
| ASL | Sample-SD standard error of the mean: $\mathrm{SE} = \sigma_s/\sqrt{N_s - 1} = s/\sqrt{N_s}$ for $N_s > 1$ (0 for $N_s \le 1$), where $\sigma_s^2 = \sum_i (l_i-\bar l)^2/N_s$ |
| Sentence-length CV | delta method: $\mathrm{SE} = \frac{\mathrm{CV}}{\sqrt{2N_s}}\sqrt{1+2\,\mathrm{CV}^2}$ |
| Start entropy | plug-in variance $(H_2 - H^2)/N$ with $H_2=\sum p\log_2^2 p$; negative values clamp to 0 |
| Guiraud R | relative-error approximation $\mathrm{SE} = 0.5\,R/\sqrt{N}$ over $N$ counted words |

Larger standard errors reduce the magnitude of $z^*$, limiting noise-driven
flags. Exact HD-D has no independent window-sampling SE: its `style_se` entry
is omitted. The fingerprint's missing-SE fallback of zero denotes no estimated
measurement SE for this feature, **not** certainty about a larger population.
These plug-ins do not establish independence of words/sentences or calibrated
null probabilities for chapter features. Zero observed events can give zero
plug-in error without establishing population certainty.

The ASL standard error uses the conventional sample-SD denominator
($\mathrm{SE} = \sigma_s/\sqrt{N_s - 1} = s/\sqrt{N_s}$) for $N_s > 1$, avoiding
the slight downward bias of the $N_s$ divisor on short chapters. An empty or
one-sentence unit currently has zero plug-in error, not evidence of certainty.
Jeffreys continuity adjustments on binomial shares and `count = 0.5` on
zero-hit Poisson densities prevent `SE = 0.0` collapse on zero-hit or 100%-hit
chapters without establishing population certainty. The manuscript's sentences
are not an IID sample; neither estimator alone establishes a confidence interval
for narrative style.

The $z^*$ denominator is evaluated with a scaled Euclidean norm (`math.hypot`)
to avoid overflow and underflow from squaring extreme finite spread/SE values.
Finite operands whose difference overflows are divided before subtraction;
overflowing or subnormal spread/SE norms are evaluated in normalized units.
The raw robust score also preserves the scale factor when its intermediate
numerator is subnormal.
The binomial SE calculation retains the small Jeffreys tail at both percentage
endpoints and keeps the count divisor outside the square root of the
endpoint adjustment. Scaled ratios, including Poisson standard errors, use
exact division when an intermediate quotient or a count conversion would
lose a representable result.
This preserves the formula and zero-spread rule; it does not calibrate the
underlying normal-tail probabilities.

Since v0.7.2, the library's `StyleFingerprint.from_metrics` boundary rejects
non-finite numeric feature values and supplied standard errors that are
nonnumeric, boolean, negative or non-finite, naming the chapter and feature in a
`ValueError`. Validation precedes comparability floors. A `None` feature remains
unavailable; an absent or `None` standard error keeps the documented zero
fallback. Invalid measurements do not become measured zero deviations.

### Comparability floors

Local minimum sizes keep tiny samples out of comparisons. They are policies,
not reliability guarantees; below a floor the affected value is unavailable
(a dash in the dashboard, `null` in JSON) and is excluded from medians, MAD,
dimensions and FDR calculations.

| Floor | Value | Applies to |
| :--- | :--- | :--- |
| Words per chapter | `MIN_COMPARABLE_WORDS` = 100 (the `MIN_TOKENS_LD` diversity floor) | every per-chapter feature comparison in the style fingerprint: z*, effect sizes, FDR sets and the reference baseline; showing/telling z-scores, means and rankings. Chapters below it keep their word counts in the matrix but receive no comparison values. Scenes stay descriptive: they show measured values with standard errors, and HD-D remains unavailable below the same word count. |
| Sentences | `MIN_COMPARABLE_SENTENCES` = 5 | sentence-distribution features: staccato share, cascade share, sentence-length CV, start entropy and first-person starts; shares, variance and entropy from fewer sentences are bound to the sample size. The sentence-length mean (`asl`) stays measurable above the word floor. |
| Sentences for variation (scenes) | 2 | scene-table sentence CV; a single-sentence unit has no variation. |

Open a heatmap cell to see the chapter's word and sentence counts, the number
of eligible chapters **for this feature** and the configured minimum. A chapter
below a floor has a gap for that comparison. If too few chapters qualify, a
measured value can still appear without a reference median. A supported median
can also appear without a score when the reference lacks spread. A measured
zero remains visible in both cases.

## 3. Thresholds (`FingerprintThresholds`)

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `z_mild` | 2.5 | notable deviation: enters `deviations`, drives expected FP count |
| `z_strong` | 3.5 | strong deviation (reported, not a second cut on `deviations`) |
| `fdr_q` | 0.05 | nominal selection level; prose FDR is not established |
| `fdr_method` | `bh` | BH or BY step-up rule; both require valid input null probabilities |
| `min_chapters` | 2 | below this, no baseline for a feature |
| `dim_score_threshold` | 2.5 | \|dimension score\| from here: chapter flagged on that axis |
| `flag_min_severity` | 2 | paragraph severity floor for the flags panel (1–3) |

- A cell counts **in band** iff |z\*| < `z_mild`.
- `expected_false_positives` = m · P(|Z| ≥ z_mild) with
  m = measured cells and P the two-sided normal tail (`erfc`). At the
  default 2.5 this is ≈ 1.24 % of $m$ under a standard-normal null. It is
  a model reference, not a measured count of false findings in the manuscript.
- Injectability: CLI `--preset {balanced,developmental,line_editing,conservative_by}`
  (on `analyze`, `profile`, `style`, `dashboard`, `pdf`, `build`) and explicit
  `--z-mild/--z-strong/--fdr-q/--fdr-method/--dim-threshold/--flag-min-severity`
  overrides on `style`, `dashboard`, `build`; API kwargs of the same names (plus
  `CorpusConfig.apply_preset()`); the
  control-server settings form applies `z_mild`, `z_strong`, `fdr_q`,
  `flag_min_severity`, `dim_score_threshold` to the current server session.
  It preserves the existing `fdr_method`; configure that through the CLI,
  Python API or project configuration. Explicit-project operations read only
  the selected root's `lixity.toml` or `[tool.lixity]` in `pyproject.toml`;
  CLI/API overrides and native session settings are separate invocation contexts.
  See [configuration precedence](USAGE.md#configuration-corpusconfig) for the
  explicit-file lookup and the optional project save.
- Every passport reports the **active** values under `meta.*` — never
  re-hardcode the defaults.

<a id="step-up-selection"></a>

## 4. Multiple testing (Benjamini–Hochberg / Benjamini–Yekutieli)

For each eligible cell Lixity computes a two-sided standard-normal tail
$p=P(\lvert Z\rvert\ge\lvert z^*\rvert)$. Sort the $m$ values in ascending
order, breaking ties by chapter and feature. The step-up rule takes the
largest $k$ satisfying $m\,c\,p_{(k)}\le qk$. It selects **all** ranks
through $k$, including any earlier ranks that failed their own inequality.
If no rank passes, the selection is empty. The result is `fdr_flagged`.

The theoretical false discovery rate is the expected fraction of false
discoveries among the selected items, counting an empty selection as zero.
Its control requires valid null probabilities
($P(p\le t)\le t$ under each true null). With $c=1$, BH applies under
independence or suitable positive regression dependence on the true nulls
(PRDS). BY uses $c=H_m=\sum_{i=1}^{m}1/i$ to allow arbitrary dependence.
See [Benjamini & Yekutieli (2001), Theorems 1.2–1.3](https://www.math.tau.ac.il/~ybenja/MyPapers/benjamini_yekutieli_ANNSTAT2001.pdf)
and [Wang (2025), sections 1–3 and 5](https://arxiv.org/pdf/2201.09350).

**Numerical boundary.** Lixity cross-multiplies the exact integer ratios
of the supplied numbers. For example, with 43 equal inputs $p=q=0.05$, BH
selects all 43. Evaluating `(q * 43) / 43` in binary floating point can
round below $q$ and drop the entire selection. For BY the implementation
uses $D=2^{128}$ and $L=\sum_{i=1}^{m}\lfloor D/i\rfloor$. Each floor
loses less than one unit, giving $L\le D H_m\le L+m$. Only an undecided
comparison needs the full rational harmonic sum. This arithmetic preserves
the boundary for the supplied numbers. The normal tails themselves are still
floating-point estimates. The direct selectors reject nonfinite probabilities
and values outside $[0,1]$. Project settings require $0<q<1$ and a recognized
method.

The optional Lean 4 specification in `proofs/StepUp.lean` checks the
cross-multiplication, harmonic bounds and largest-rank rule. For sorted
inputs in common integer units it also shows that increasing $q$ cannot
shrink the selection, BY selects a subset of BH at the same $q$, and the
cutoff never splits equal values. `tests/test_step_up_proofs.py` compares
the Lean and Python selections on finite fixtures, including numbers just
above and below a cutoff. This comparison tests the Python implementation
on those cases. The proofs concern the mathematical rule for supplied
inputs and establish no calibration of manuscript features.

**Since v0.5.0:** chapters explicitly assigned through
`chapter_registers` retain their measured values, z-scores and membership in
the manuscript baseline, but are excluded from `deviations` and the FDR input
family. Here $m$ is the number of eligible cells after that exclusion.
`measured_cells`, descriptive consistency and the nominal
`expected_false_positives` reference still count all measured cells. Author
`register_profiles` ranges produce separate `register_targets` comparisons;
they supply neither a sampling distribution nor statistical significance.
See [Chapter register settings](USAGE.md#chapter-register-settings).

**Limit of self-comparison.** Each chapter influences the median and scale
used to score it. Lixity has no calibrated finite-sample null distribution
for $z^*$ and no evidence that these tails satisfy the validity condition
above. Both methods therefore provide an **exploratory shortlist**.
Future calibration would need an appropriate null model. Leave-one-out
baselines or constrained block permutations are possible research designs.
Merely reordering chapter labels preserves the unordered outlier scores.

<a id="decision-legend-and-small-chapter-sets-unreleased"></a>
<a id="decision-legend-and-small-chapter-sets"></a>

### Decision legend and small chapter sets

The reference panel, text passport and additive
`passport.meta.interpretation` contract (`style-interpretation/1`) distinguish:

| Output | Rule and reference | Interpretation |
| --- | --- | --- |
| Passport band | Median ± 2σ of usable chapter values, no chapter SE; nonnegative JSON bounds are clipped at zero | Descriptive spread, not a confidence interval |
| `deviations` | \|z*\| ≥ active `z_mild`, including the available chapter SE | Descriptive chapter contrast |
| `consistency` | Share of measurable cells with \|z*\| < `z_mild` | Not the share within the ±2σ band and not a quality score |
| `fdr_flagged` | Nominal BH/BY selection of standard-normal tails of same-sample z* | Model selection; calibrated error control is not established |
| `expected_false_positives` | Measured-cell count × standard-normal tail at `z_mild` | Model reference expectation, not an observed or calibrated false-positive count |
| Paragraph layer | \|z\| ≥ 1.5 against eligible paragraphs within each chapter, after rounding z to two decimals | Separate population and cutoff; not chapter FDR |
| Projection flags | Absolute unrounded rank-axis score ≥ active `dim_score_threshold` | Descriptive coordinate cutoff, not a probability |

Register-assigned chapters remain in the manuscript reference and consistency
ratio but are excluded from deviation/FDR shortlists; the contract lists them
in `register_excluded_chapters`.

The links below the heatmap combine **directional** entries in `deviations`.
They show longer mean sentences with a lower quoted-word share, the reverse
pair, higher perception-cue density with higher passive or nominal pattern
density, or a higher function-word share with higher modal density. Each
component must reach the configured absolute deviation cutoff and lie on
the indicated side of its median. Exact ties have no direction even at a
zero cutoff. These four combinations are local reading aids across the whole
manuscript. Table filters and BH/BY marks leave them unchanged. They make
no claim about narrative voice, causation or joint significance.

These rules intentionally remain distinct. Changing a label or raising a minimum
sample count cannot supply their missing statistical calibration.

For two distinct usable chapter values, exact-arithmetic median/MAD gives
σ = 1.4826 · |x₁−x₂| / 2. Thus \|z*\| ≤ 1/1.4826 ≈ 0.67449076;
nonnegative SE can only decrease the magnitude. z* cells are still calculated,
but the default cutoff 2.5 cannot be reached. The contract identifies such
features individually in `two_chapter_features` and
`unreachable_deviation_features`; unavailable/constant features are not included.
Floating-point midpoint rounding can violate that ideal bound: `[1.0,
math.nextafter(1.0, 2.0)]` rounds its median to an endpoint and can produce an
implemented magnitude near 1.34898. The contract labels the ideal bound's
`two_chapter_bound_assumption` as `exact_arithmetic`, additionally computes
`two_chapter_abs_z_star_upper_bounds` with zero SE in the implemented coordinates,
and guards unreachable-cutoff claims against these numerical bounds.
`two_chapter_rounding_sensitive_features` identifies material disagreement
(relative tolerance 1e-12); UI/text report the comparison as rounding-sensitive.
The underlying z*/selection algorithm is not silently changed.

A configured cutoff at or below this bound is not declared unreachable, although
SE can still prevent an actual flag. The minimum of two is a computational
availability policy, not an inferential reliability guarantee.

There is no corresponding universal MAD ceiling at three, four or five values:
`[0, 1, M]`, for example, has median 1 and MAD 1 for sufficiently large M,
so its largest unadjusted score grows with M. No normal-tail calibration is
inferred from these examples. Permuting chapter labels alone preserves the
unordered values and their same-sample outlier scores; it does not calibrate
this selection procedure.

A candidate to evaluate is a conditional test of a **complete null** for
additive features, initially long-word share. Divide prose into nonoverlapping
blocks and specify strata before looking at contrasts. Blocks within a stratum
must be jointly exchangeable across their chapter slots under the null, for
example in synthetic corpora generated with equally long blocks of the same
register. Permute whole blocks only among slots with the same stratum and token
count, keeping chapter positions, chapter sizes and within-block dependence.
Recompute a prespecified statistic such as the maximum absolute studentized
chapter contrast against the pooled share. Keep ties in the upper tail and
enumerate small assignment spaces. For $B$ independent uniform draws from the
permutation group, use $(1 + \#\{T_b \ge T_\mathrm{obs}\})/(B+1)$.
[Hemerik and Goeman (2018)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6405018/).

Before using such a test, specify the inference target, eligible features,
block construction, nuisance strata and minimum attainable tail probability.
At a nominal 5% rejection threshold, for example, 9,999 draws yield 0.0001
tail-probability resolution and about 0.0022 Monte Carlo standard error near
5%. Enumerate toy cases to check ties and tail probabilities. Use at least
10,000 independently generated corpora per validation scenario if the target
is about half a percentage point of 95% binomial precision near 5%. Report
empirical rejection rates with intervals, power against prespecified shifts,
and the proportion of cases too sparse to test. Include short and uneven
chapters, ties, shared feature dependence, missing measurements, and ordered
drift or cross-block serial dependence as assumption-violation stress tests.
A complete-null maximum test addresses the rate of any false rejection under
that null. Cell-level FDR or strong family-wise control would require their
own justification and validation under partial nulls.
[Rempala and Yang (2013)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3873102/).

## 4a. Effect sizes (magnitude, not just significance)

For every FDR-selected cell, passport `effect_magnitudes` carries a band label
derived from Cliff's $\delta$, using Romano et al.'s bands. The implied
Vargha–Delaney $\hat{A}_{12} = (\delta + 1)/2$ restates the same contrast;
neither numerical value is emitted in that field:

| $\lvert\delta\rvert$ | Label |
| :--- | :--- |
| < 0.147 | negligible |
| < 0.33 | small |
| < 0.474 | medium |
| ≥ 0.474 | large |

Sign: positive = the chapter exceeds more other chapters than it falls below;
ties contribute zero. The bands describe ordinal contrast, not literary merit.

<a id="4b-exchangeability-diagnostics-baseline-quality"></a>
## 4b. Exploratory chapter-order indicators

Schema 5 replaces schema 4's `exchangeable`, `mean_lag1_rho`, `acf_critical`
and global `low_power` fields. They could imply a positive result without any
measurements and opposite feature correlations could cancel. Each entry in
`baseline_diagnostics.features` instead records `observed_chapters` and
`missing_chapters`, plus `runs_z`, `lag1_rho` and `lag1_critical` as numbers or
null. A feature with no observations has no entry. A missing chapter makes its
order statistics unavailable: observations on either side are not treated as
adjacent. A constant series or fewer than three chapters has no lag statistic;
the runs statistic additionally requires at least eight chapters.

For a complete measured series, `lag1_flagged` uses the local descriptive
cutoff $|\rho_1| \ge 1/\sqrt{n}$, with that feature's own $n$;
`runs_flagged` uses $|z| \ge 1.96$. `measured_features` counts features with
at least one available statistic. These cutoffs are exploratory heuristics,
not validated tests for literary chapter series. For example, the conventional
normal approximation for the runs test has stronger sample requirements
([NIST](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35d.htm)).
Neither a flag nor its absence establishes exchangeability, independence,
calibrated probabilities or an artistic judgment.

## 4c. Structural diagnostics (`structural_diagnostics`)

Pure-stdlib structural and distributional diagnostics over the ordered
per-feature series (chapters in order) plus token-level lexical diagnostics
when the passport is built from source text (`api.fingerprint`, `lixity style`,
`lixity build`, `lixity dashboard`). They add exploratory ordered-series and
lexical contrasts alongside the per-cell z\*/FDR layer; calculation and model
limits are listed below.

| Key | Estimator | Guard / notes |
| :--- | :--- | :--- |
| `changepoints` | exact unpruned dynamic programming on global-SD-standardized series for guarded cost $n\ln\max(\sigma^2, 10^{-9})$ and mBIC-inspired default penalty $3\ln n$ | singleton segment cost is zero before the penalty. Longer segments use the variance floor, including flat segments. Anchored centred moments use $O(n^2)$ time and $O(n)$ storage. Features with missing chapters or $n<3$ appear in `segmentation_unavailable`. Complete series use 0-based indices of the first chapter after a break |
| `trends` | Mann–Kendall $S$ with tie-corrected normal $p$, continuity correction, and Hamed & Rao (1998) autocorrelation variance correction for $n \ge 8$ ($\mathrm{Var}(S)\cdot n/n^*$ over significant lags $|\rho_k|>1.96/\sqrt{n}$ of midranks after detrending by the Theil–Sen median pairwise slope); $\tau=S/\binom n2$ is tau-a | uses the available observations in chapter order; $n<3$ → unavailable; partial series are listed in `trend_incomplete`, with observed and missing chapter IDs in `baseline_diagnostics.features`; not tie-normalized tau-b |
| `robust_scales` | Sn: low outer median of high inner medians, including self-distances, ×1.1926; Qn: sorted pairwise distance at rank $\binom{\lfloor n/2\rfloor+1}{2}$, ×2.21914 | Gaussian asymptotic factors; no finite-sample correction; $n<2$ → 0 |
| `tail_index` | **Hill** estimator $\hat\alpha = \bigl[\tfrac1k\sum\ln\frac{x_{(n-i+1)}}{x_{(n-k)}}\bigr]^{-1}$ over the $k$ largest values | $n \ge 5$, $k=\lfloor\sqrt n\rfloor$ (or user $k\ge 2$); non-positive threshold → `None`; $k \ge n$ → `None` |
| `distribution_shift` | exact empirical-CDF Wasserstein $W_1$ and two-sample KS $D$; stable asymptotic KS $p$ | the chapter sequence is split before dropping unavailable values; both original halves need $\ge2$ observations or the feature is listed in `distribution_unavailable`; computed but partial comparisons appear in `distribution_incomplete`. Coverage is in `baseline_diagnostics.features`. $D=0$ → $p=1$; $p$ is not calibrated for tied/fitted distributions |
| `trending_features` | feature names selected by Benjamini–Hochberg FDR (`q = fdr_q`) across Mann–Kendall $p$-values | summary list |
| `segmented_features` | feature names with at least one guarded-objective changepoint | summary list |
| `shifted_features` | feature names selected by Benjamini–Hochberg FDR (`q = fdr_q`) across early/late KS $p$-values | summary list |
| `cooccurrence` *(token-level)* | content-word graph (window 2; single-character tokens excluded); approximate discrete exponent $\hat\alpha=1+n/\sum\ln(k_i/(k_{\min}-0.5))$ and fitted-CDF comparison | estimator follows Clauset–Shalizi–Newman Eq. 3.7; current truncated continuous CDF and ordinary KS $p$ do not establish discrete power-law goodness of fit; ≥50 content tokens, ≥5 positive nonconstant degrees |

The direct structural sample functions reject nonfinite observations.
Changepoints require a finite penalty, and Spearman correlation requires
equal-length pairs and stays within $[-1,1]$. Extreme finite changepoint
penalties use a rescaled objective, and extreme-scale Mann–Kendall inputs
use exact residual arithmetic for the Hamed–Rao ranks. Hill log ratios
remain in range when an intermediate ratio would overflow. These arithmetic
guards preserve the estimators and their exploratory interpretation.
| `keyness` *(token-level)* | **Dunning $G^2$** (log-likelihood ratio) of first-half chapters vs second half, content words only (single-character tokens excluded); signed so positive = over in the early half | both halves ≥ 20 content tokens; single-chapter texts omit `keyness` |

The legacy Python name `pelt_changepoints` is retained, but the implementation
does not prune or claim linear time. Its guarded singleton/constant cost does
not satisfy the PELT pruning premise in
[Killick et al., Theorem 3.1](https://arxiv.org/abs/1101.1438v3). Considering
every predecessor corrects optimization of this declared objective; the guard
is still a modelling choice, not a nondegenerate Gaussian likelihood. Anchoring
before centred variance updates limits cancellation from large offsets without
recovering precision already lost in input floats. Power-of-two rescaling
keeps the global standardization within floating-point range before squaring
the deviations. At the floor a longer constant segment has cost
$n\ln(10^{-9})$ before the penalty. This favors flat runs relative to noisier
segments of the same length and can affect proposed boundaries in quantized
measurements. An entirely constant series has no boundary at a nonnegative
penalty.

Sn's low/high medians follow the
[original definition](https://wis.kuleuven.be/stat/robust/papers/publications-1993/rousseeuwcroux-alternativestomedianad-jasa-1993.pdf).
Qn uses the modern rounded Gaussian factor 2.21914 instead of historical
2.2219, preserving its order-statistic rank. These normalizations remain
separate from finite-sample bias correction; neither estimator applies it.
`qn_estimator()` rejects nonfinite observations before selecting the ranked
distance. A NaN would break the ordering required by that selection.

Wasserstein distance integrates $|F_{\mathrm{early}}-F_{\mathrm{late}}|$ over
the distinct empirical-CDF knots. KS $D$ is the maximum CDF difference on the
same merged support. Stable evaluation of the asymptotic survival function
corrects the identical-distribution boundary and small-argument cancellation;
it does not turn the approximate $p$ into an exact, fitted-null or tied-data
calibration. Short samples and serially dependent chapters need care.

Token-level blocks (`cooccurrence`, `keyness`) are computed by
`lexical_structural_diagnostics(text, config)` and merged into
`structural_diagnostics` on the text-bearing surfaces (`api.fingerprint`,
CLI `style` / `build` / `dashboard`). `StyleFingerprint.from_metrics`
alone still yields the metric-derived keys only.

Keyness uses the full term/non-term × corpus A/B contingency table. Expected
counts are row-total × column-total / grand-total, and
$G^2 = 2\sum O\ln(O/E)$, with zero observed cells contributing zero. Lixity adds
a direction sign for over-representation in A. This follows the binomial
likelihood-ratio formulation in [Dunning (1993), §5.3](https://aclanthology.org/J93-1003.pdf).
Legacy v1.16.0 includes the non-term cells previously omitted from this calculation;
recompute older keyness values before comparison. A signed ranking is not a
multiple-testing-adjusted significance claim.

Since v0.7.6, near-null keyness uses exact integer table residuals and a centered
deviance series for small relative residuals, avoiding cancellation of a small
positive divergence into zero. Lag-1 sample autocorrelation uses anchored,
scaled centered moments and accurate summation to avoid avoidable overflow,
underflow and constant-sample roundoff. Constant samples remain unavailable.
These are numerical corrections to the existing estimators, not new statistical
calibrations; independent high-precision Decimal calculations cover their
extreme-scale and near-null regression cases.

The structural diagnostics retain their field names in schema 5. The structural summary
uses the implemented thresholds; it does not certify a narrative boundary,
trend or fitted distribution. See [STABILITY.md](STABILITY.md#structural-diagnostics)
for the model assumptions and current calculation limits.

### Track B / research extensions (not implemented)

Documented research directions, **not** current product features:

- **Textometry / Burrows’ Delta** (and 2026 generalisations to Jensen–
  Shannon / Rank-Turbulence Delta): authorship-attribution baselines.
  Lixity’s chapter↔rest JSD with driver words is *inspired by* this line
  but deliberately **not** an attribution instrument (see STABILITY §1).
  There is **no external Delta stylometry** against a reference corpus;
  a future Delta panel would rank chapters against such a corpus — out of
  scope while the product stays manuscript-intrinsic. Structure-module
  caveats (empty `signal_counts`, filter-list definitions, pacing without
  dividers, no NER/speaker attribution) are registered in STABILITY §2
  and summarised in AGENTS §3.5.
- **OHCO / TEI**: OHCO means [Ordered Hierarchy of Content Objects](https://experts.illinois.edu/en/publications/what-is-text-really/),
  a document-model thesis; TEI supplies scholarly text-encoding guidelines. Lixity’s input contract
  is UTF-8 Markdown with `## ` chapter headings (configurable
  `chapter_regex` / `appendix_marker`); a TEI→Markdown ingest path would be
  the natural bridge, not a second analysis core.
- **Hermeneutic loop / Foregrounding (Mukařovský)**: deviation from a
  text’s *own* norm is the literary signal — already the design principle
  of the self-calibrating house style. A deeper hermeneutic layer (quotes,
  interpretive commentary tied to flagged cells) is UI/agent territory, not
  a new estimator.

### Track C / pedagogy (not implemented)

- Worked examples that walk one chapter from KPI → heatmap → paragraph →
  marker, suitable as a tutorial on the project page.
- Glossary of every passport key for non-statisticians (beyond `llms.txt`).
- Exportable method cards for every metric in replication packages. The
  [scene method cards](#scene-evidence-and-dramaturgical-rehearsal) are documented
  here.

## 5. Exploratory style dimensions

The dimensions are PCA of standardized tied midranks on one common complete
chapter set. Covariance, loadings, explained variance and scores use that same
rank space:

1. Start with baseline-usable features and select chapters measured on every
   candidate feature. At least three complete chapters are required.
2. Give tied values their average rank within this set. Centre each rank column
   and divide by its sample standard deviation ($n-1$ denominator). Drop
   columns constant on this set; at least three varying features must remain.
3. Form $C=X^\mathsf{T}X/(n-1)$ and use cyclic Jacobi eigendecomposition
   (standard library only). When $n \le p$ ($\lambda = \min(0.5, \max(0.1, (p-n+1)/(p+n)))$)
   or $\lambda_{\min} \le 10^{-6}\lambda_{\max}$ ($\lambda = 0.05$), ridge shrinkage
   $(1-\lambda)C + \lambda I$ is applied before re-running Jacobi
   eigendecomposition. Eigenvalues are sorted descending; the largest-absolute
   loading fixes each axis sign. `StyleFingerprint` also computes regularized
   Mahalanobis distances $D_M(c) = \sqrt{\sum_k (v_k^\mathsf{T} r_c)^2 / \max(\mu_k, 10^{-6})}$
   per complete chapter (`mahalanobis_distances`, `top_deviants(..., metric="mahalanobis")`).
   Here $r_c$ is the standardized midrank row and $\mu_k$ is an eigenvalue
   of the regularized matrix.
   **Since v0.9.1:** the vector in this distance is the same centered,
   standardized midrank row used to construct C. Chapter z* cells are never
   substituted. `dimension_diagnostics.mahalanobis_space` identifies the space
   as `standardized_midranks`; earlier builds could mix coordinates when z*
   cells were present. Recompute distances before comparing those builds.
4. Project the same standardized ranks: $s_k=Xv_k$. Only the common complete
   chapters receive `scores`; missing measurements are not imputed. The
   reported `variance` is $\mu_k/p$ for $p$ unit-variance columns, the
   eigenvalue share of the regularized rank matrix. When shrinkage is active,
   this is not the empirical fraction of variance of the projected scores.
   Ridge toward the identity changes eigenvalues, not the matrix's eigenvectors
   (apart from numerical choices within degenerate eigenspaces). The UI exposes
   lambda and the complete-chapter/feature counts; axes are exploratory
   projections, not established literary registers.
5. A completed, unrounded score with |score| ≥ `dim_score_threshold` (default
   2.5) puts a chapter in `flagged` on that axis. Scores are stored rounded to
   two decimals; the cutoff remains descriptive, not a calibrated probability.

The dashboard also reports each axis's sample standard deviation, calculated
from the unrounded chapter scores with an $n-1$ denominator, and expresses the
same raw-score cutoff as a multiple of that deviation. This exposes that a
common raw cutoff is not equally selective on axes with different variances;
it does not change the scores, flags or configured cutoff. An axis with score
standard deviation at most $10^{-6}$ times that of the leading axis is treated
as numerically too small for this conversion, so its relative cutoff is
unavailable. Neither the scale nor the cutoff is a confidence interval or a
test of literary quality.

Fewer than three complete chapters or varying features yields no dimensions.
Incomplete chapters remain available in the other measured-feature views but
do not receive dimension scores. The complete-case subset can be small or
unrepresentative, and ranks depend on the supplied manuscript. Explained
variance does not mean literary importance or a simultaneous confidence region.

The separate redundancy list still compares each pair's available chapters:
|Spearman $\rho$| ≥ `REDUNDANCY_RHO` (0.8). Pairwise availability in that list
does not define the PCA matrix or its scoring population. The list is capped
at the ten strongest pairs.

## 6. Lexical diversity indices

Let $N$ be the number of counted tokens, $V$ the number of distinct
lowercased forms and $V_m$ the number of forms occurring exactly $m$ times.
For $N>0$, the type-token ratio is $\mathrm{TTR}=V/N$. A text can keep
adding distinct words while its TTR falls. Compare similar kinds of prose
and check the sample lengths and parameter settings.

| Index | Definition sketch | Guard |
| :--- | :--- | :--- |
| Guiraud $R$ | $\mathrm{TTR} \sqrt{N}$ | remains length-dependent |
| HD-D | hypergeometric expected TTR of one 42-token draw without replacement from whole-text type frequencies | $\ge 100$ tokens else `null` |
| MTLD | arithmetic mean $\tfrac12(N/F_{\mathrm{forward}}+N/F_{\mathrm{reverse}})$ of two directional scores | At least 100 tokens and a positive factor count in each direction. All-unique input gives `null`. |
| MATTR | mean TTR over sliding 50-token windows (`mattr()`) | returns `null` below window length |
| Maas $a^2$ | $a^2 = (\log_{10} N - \log_{10} V)/(\log_{10} N)^2$ | At least 100 tokens and one type. Lixity uses base 10. |
| Yule $K$, finite-sample variant | $10^4 \cdot (\sum m^2 V_m - N)/(N(N-1))$ | `0.0` for $N \le 1$ or all-unique tokens |

MATTR follows [Covington and McFall (2010)](https://doi.org/10.1080/09296171003643098).
For the origins of MTLD and HD-D, see [McCarthy and Jarvis (2010)](https://doi.org/10.3758/BRM.42.2.381).

**MTLD.** In each direction start a new run after a full factor. Lixity
counts a full factor when the run has at least five tokens and its TTR
reaches or falls below $\tau=0.72$. If $r>0$ tokens with $v$ different forms
remain, add the following weight to that direction's factor count $F$.

$$
F_{\mathrm{tail}}=\min\left(1,\frac{r-v}{r(1-\tau)}\right).
$$

The five-token guard prevents very early resets. It also lets a short final
run fall below the threshold. For example, two identical remaining tokens
would contribute $0.5/0.28\approx1.79$ factors without the cap. They count
as one. Computing $r-v$ directly avoids cancellation when few tokens repeat.

[TAALED's guide](https://lcr-ads-lab.github.io/TAALED/ld_indices/1.%20Revised_LD_indices/)
distinguishes `.mtldo` from `.mtld`. Lixity follows the arithmetic average
of directional ratios in the [`.mtldo` implementation](https://github.com/LCR-ADS-Lab/TAALED/blob/f3c39692b01efa84e39e4de69f8ac109ac1c4bcd/taaled/ld.py#L169-L217).
The five-token guard, inclusive comparison and cap are Lixity's rules.
Differences in segmentation can change results even at the same threshold.
Older Lixity outputs also averaged the factor counts before dividing,
yielding the harmonic mean of directional scores. Recompute both texts
with the same version before comparing them.

**Yule's K.** For $N>1$, dividing Lixity's value by 10,000 gives the
probability that two tokens drawn without replacement have the same form.
For comparison with the $N^2$ denominator convention, multiply the displayed
$K$ by $(N-1)/N$. For $N\le1$ the returned zero is a software convention
because a two-token draw is impossible.

**Sample size.** The 100-token floor is a local short-text policy. Reaching
it does not establish reliability. For Maas, $N=100$ and $V=1$ give $a^2=0.5$.
The direct API rejects negative or inconsistent counts. A zero type count or
an input below the token floor returns `null`. Guiraud $R=V/\sqrt{N}$ remains
length-dependent and does not make arbitrary texts directly comparable.
When $N$ and $V$ are close, the direct Maas calculation evaluates the
logarithm of the ratio with `log1p` to keep the difference resolvable.

**HD-D.** For $N$ tokens, type counts $f_t$, and draw size $d=42$, the implemented
expectation is

$$
\mathrm{HD\text{-}D} = \frac{1}{d}\sum_t
\left(1-\frac{\binom{N-f_t}{d}}{\binom{N}{d}}\right),
$$

where $\binom{N-f_t}{d}=0$ if fewer than $d$ non-$t$ tokens remain. Lixity
groups types by frequency and sums integer counts of draws containing
each type. Only the final division by $d\binom{N}{d}$ rounds to floating
point. Token order is irrelevant. An all-unique input meeting the floor gives
exactly 1. The second value of `hd_d_stats` is `0.0` for Monte Carlo error
because no simulation is involved. Population uncertainty remains unknown.
Both `hd_d` and `hd_d_stats` take the tokens alone. The removed sampling
arguments `seed` and `min_samples` raise `TypeError`.

Before the legacy v1.16.0 release, the `hd_d` key held mean Gini–Simpson diversity over
sampled, contiguous 35-token windows, with a window-based plug-in SE. Those
numbers are **not comparable** with corrected HD-D even though the JSON key is
unchanged. Reanalyze the original manuscript and regenerate chapter metrics,
style baselines, reports, and passports before comparing or publishing results
across that boundary. The new 100-token floor also makes values available for
100–174-token inputs that previously returned `null` by default.

## 7. Language-specific readability

Seven named formula variants, selected by profile; the implemented coefficients
are fixed and covered by hand-computed tests:

| Lang | Formula (name) | Implemented formula |
| :---: | :--- | :--- |
| de | Amstad / Flesch-De | $180 - 1.0\cdot\mathrm{ASL} - 58.5\cdot\mathrm{ASW}$ |
| en | Flesch | $206.835 - 1.015\cdot\mathrm{ASL} - 84.6\cdot\mathrm{ASW}$ |
| fr | Kandel-Moles | $207.0 - 1.015\cdot\mathrm{ASL} - 73.6\cdot\mathrm{ASW}$ |
| es | Szigriszt-Pazos | $206.835 - 1.0\cdot\mathrm{ASL} - 62.35\cdot\mathrm{ASW}$ |
| it | Franchina-Vacca | $217.0 - 1.3\cdot\mathrm{ASL} - 60.0\cdot\mathrm{ASW}$ |
| pt | Martins | $248.835 - 1.015\cdot\mathrm{ASL} - 84.6\cdot\mathrm{ASW}$ |
| nl | Douma | $206.84 - 0.93\cdot\mathrm{ASL} - 77.0\cdot\mathrm{ASW}$ |

$\mathrm{ASL}$ = words per sentence; $\mathrm{ASW}$ = syllables per word
(heuristic syllable counter), not syllables per 100 words. These scores are
not clipped to 0–100. Empty or fully unmeasurable input returns `0.0` as an
explicit unavailable sentinel, not a readability score. The coefficients above match `language_data.READABILITY`;
correct formula dispatch is not empirical validation on every manuscript, and
because the seven formulas use different intercepts and ASL/ASW weights, raw
readability scores are **not comparable across languages** (even across
translations of the same text). **LIX** uses the
standard Björnsson cut: words with **more than six characters**, for every
language: $\mathrm{LIX} = \mathrm{ASL} + 100 \cdot \frac{\text{long words}}{\text{tokens}}$.

Under Manuscript measurements, the report places both heuristic formulas beside
the analyzed word-token count, detected sentence count, and ASL. The Flesch
variant shows ASW and the estimated syllable total. LIX shows the long-word
count and its share of analyzed tokens. The analyzer retains the two raw totals
for live rendering. Serialized metrics omit those totals, so reports rendered
from serialized metrics can show the available formula values and counts only.

The Spanish syllable estimate counts orthographic vowel nuclei: standalone
closed vowels (`i`, `u`) count, open/unstressed-closed combinations and distinct
closed-vowel pairs can share a nucleus, and marked hiatus remains separate.
Triphthongs use the closed/open/closed pattern. Standard silent `u` in
`que`/`qui`/`gue`/`gui` is omitted; pronounced `ü` is retained, and interposed
`h` does not itself block grouping. These bounded spelling rules follow the
RAE/ASALE explanations of [diphthongs](https://www.rae.es/dpd/diptongo),
[hiatus](https://www.rae.es/dpd/hiato) and [the letter u](https://www.rae.es/dpd/u).
They are an orthographic proxy, not phonetic transcription: regional hiatus,
foreign names and loans, and poetic synaeresis remain outside the estimate.
Regression examples do not establish language-wide accuracy or reader comprehension.

The generic counter (`count_generic()`) retains only ASCII Latin `a–z` letters
and counts `[aeiouy]+` vowel groups; non-ASCII Latin diacritics outside the
seven named language profiles are stripped before counting. A token with no
retained ASCII letters contributes zero estimated syllables. When no token in a
manuscript has retained syllable letters (`asw == 0.0`, for example in
non-Latin scripts such as Cyrillic, Greek, Arabic, or CJK under `generic`),
Flesch returns the `0.0` unavailable sentinel and displays as
unavailable (`–`) across dashboard, CLI, Markdown and reading-site reports while
LIX remains available. Generic ASW and derived
syllable-based readability are unsuitable for non-Latin scripts and for
comparing texts across scripts or languages. The word tokenizer can still
recognize those tokens.

**Since v0.7.2:** the estimator corrects skipped closed-vowel nuclei in Spanish, for example
`vivir` from one estimated syllable to two and `dibujo` from one to three.
This changes Spanish ASW and its derived readability score without changing
the formula coefficients or JSON fields. Regenerate Spanish reports before
comparing results across this correction.

## 8. Jensen–Shannon divergence (chapter ↔ rest)

$JSD(P \| Q) = \tfrac12 D_{\mathrm{KL}}(P \| M) + \tfrac12 D_{\mathrm{KL}}(Q \| M)$
with $M = \tfrac12(P+Q)$. The implementation uses natural logarithms, so the
divergence is in $[0,\ln 2]$ nats. It is zero for identical distributions,
regardless of their token counts. This is the equal-weight form of
[Lin's Jensen–Shannon divergence (1991, §IV)](https://www.cise.ufl.edu/~anand/sp06/jensen-shannon.pdf).
Build the reference by summing the chapter token frequencies and adding
countable introductory prose as its own partition. Subtract the chapter's
frequencies from this pool to obtain the rest. A word pattern anchored to
a text boundary can count different words on a whole-document scan. The
whole-document vocabulary still uses that scan.
Driver words present in the chapter are ranked by their positive additive
contribution, excluding configured function words, stopwords and
single-character tokens. This display filter does not change the divergence.
Types absent from the chapter contribute half their rest-corpus probability
times $\ln 2$; their total probability is calculated from the observed rest
distribution. No square root or base-2 rescaling is applied.

The interface names the observable **Word distribution (JSD)** and explains the
divergence. It does not label this number a mathematical distance: the
[Jensen–Shannon distance](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.distance.jensenshannon.html)
is its square root. Topics and proper names can change word distributions without
establishing a change of writing style.

**Since v0.7.2:** absent-type mass is computed from remaining
integer token counts, and contributions are accumulated with `math.fsum`.
Near equal probabilities, the same per-type contribution is evaluated as
$m[d\mathrm{atanh}(d)+\tfrac12\ln(1-d^2)]$, where
$m=(p+q)/2$ and $d=(p-q)/(p+q)$; the contrast is derived from count cross-products
before probabilities are rounded. This avoids cancellation of first-order
logarithmic terms. No fixed epsilon suppresses small genuine divergence.
Unchanged-rate words are omitted from the driver list; identical distributions
return zero and an empty list. The definition, natural-log units and JSON fields
are unchanged.

Legacy v1.16.0 corrects the absent-type probability calculation, which could
previously produce negative divergence. Recompute older metrics before comparing
chapter profiles across this release. With no chapter tokens or no remaining
corpus tokens, `0.0` and an empty driver list mean unavailable, rather than
measured agreement. JSD uses empirical token frequencies and ignores word order
and narrative context. Its values and driver rankings are descriptive; they
provide no calibrated probability, significance test, quality assessment,
attribution or historical-accuracy judgment.

## 9. Paragraph layers (within-chapter colouring)

### Reader trends (unreleased)

The interactive reader sums the counted numerators and denominators across
profiled paragraphs before division. Quoted and function words use word totals.
Short sentences use the configured short maximum inclusively. Longer sentences
exceed the medium maximum. These shares, selected sentence openings and
high-function-word sentences use the count of sentences with tokens.
Mean length divides sentence words by sentence count. Pattern rates display
hits per 1,000 words alongside the underlying counts. Tense cues, speech tags,
indirect speech and repeated-word occurrences use counts. Percentages use a
fixed 0–100 scale. Other bars use the largest value across the book at the
same level (paragraph or chapter).

The adjacent-paragraph value counts distinct lowercased tokens of at least four
characters present in both paragraphs, excluding function words and the
language-specific frequent-word exclusions. Each chapter starts a new sequence.
Totals sum the pairwise counts. Custom words count exact matches in displayed
paragraph text after NFC normalization and lowercasing, with runs of letters,
combining marks and numbers as tokens. Repeated query terms count once.

Each chapter supplies its own reference from at least three eligible
paragraphs. The comparison subtracts the chapter's median and divides by
the chapter scale. The scale is $1.4826 \cdot \mathrm{MAD}$ when MAD is
positive. For varying values with zero MAD, the comparison tries Sn and
then Qn as defined in the [robust scale table](#4c-structural-diagnostics-structural_diagnostics).
When the scale remains zero, as it can for constant or heavily tied values,
the paragraph measurement remains available and its comparison score is
unknown. Fewer than three eligible paragraphs also leave the score unknown.
`layer_stats()` requires at least five words per paragraph for the function-word
share and pattern rates. Sentence length and quoted-word share need at least
one word. Color shows the direction and magnitude of the chapter-local score.
A paragraph is marked at $\lvert z \rvert \ge 1.5$ after rounding $z$ to two
decimal places.

Paragraph evidence draws on the same counting projection as the profile. A
known rule may find zero matches. A missing rule in the effective profile
leaves its evidence count unknown and its reader comparison unavailable.
Explicitly configured empty cue patterns count zero. If counted contributions
cannot map back to the displayed text, the count remains available and only the
mapped contributions yield highlights.

The **Signal-group comparison** (command `showing`, `showing.py`) standardizes each raw signal
against the manuscript's chapter median/MAD, then averages each group with equal
within-group feature weights: `tell_z` averages the four word-pattern densities
(`filter_density`, `modal_density`, `passive_density`, `nominalization_density`,
weight `1/4` each) and `show_z` averages the two share cues (`dialog_pct`,
`staccato_pct`, weight `1/2` each). The displayed difference is
`balance = show_z - tell_z` (second group minus first). Zero spread uses
the population standard deviation when available. This fallback translates and
normalizes finite offsets before computing the deviation to avoid intermediate
overflow or underflow; the median-centred population-deviation formula is unchanged.
The `tell_z`/`show_z` names are
machine identities, not evidence for a validated narrative-distance construct.
Fewer than three sufficiently long chapters leave component scores and means
unavailable. Both groups also require the counting rules for all of their
components. For example, a language-neutral profile with no word-pattern rules
has no group scores. With sufficient chapters, a constant component has zero relative
variation. `most_telling` and `most_showing` are empty when balances are
unavailable or identical; chapter-order ties are not evidence of a ranking.
These signals describe relative patterns, not prose quality.

## 10. Determinism contract

- No wall-clock in the analysis path; HD-D is an exact frequency calculation.
- Float operations in fixed order on the same interpreter → byte-identical
  HTML/JSON (platform last-bit differences are documented in STABILITY).

## 11. Linguistic analysis (tense, dialogue, sentences, scenes)

### Optional grammatical analysis

The optional `tense_model` setting selects contextual POS/morphology/dependency
analysis with an explicitly installed local spaCy or explicitly profiled Stanza
pipeline. Language-specific composition covers de/en/fr/es/it/pt/nl. `grammatical_tense.py`
composes auxiliary-linked German verbal complexes using TIGER `oc`/`pd` or UD
`aux`/`aux:tense`/`aux:pass`/`cop` relations (English also `auxpass`), with
coordinated auxiliary inheritance and shared nonverbal predicate heads. French/Italian
reflexives and positive intransitive auxiliary licensing distinguish some perfect
forms from simple be-passives; unlicensed ambiguous forms remain limited. This is an
independent implementation informed by [IDS Grammis](https://grammis.ids-mannheim.de/progr%40mm/1695)
and [Dönicke (2020)](https://aclanthology.org/2020.tlt-1.1/), not a reproduction of
that paper's evaluated system. The published 92.6% score does not apply to Lixity.

Nested coordination follows the [UD conjunct chain](https://universaldependencies.org/u/dep/conj.html),
stopping at a finite component instead of borrowing across a separate finite
clause. A shared token validator rejects duplicate/missing indices, cycles and
source-span mismatches; expanded words may share their original token span.

The finite carrier's tense and mood are composed with participles, infinitives,
replacement infinitives and passive auxiliaries. Resolved simple present maps
to present; preterite, imperfect, perfect, pluperfect and anterior perfect map to
past. Absent English/Dutch Mood features remain `unmarked`, not indicative.
In `verb_grammar.py`, German subjunctive splits Konjunktiv I (`mood="subjunctive_i"`,
`Mood=Sub` + `Tense=Pres`) from Konjunktiv II (`mood="subjunctive_ii"`,
`Mood=Sub` + `Tense=Past`), and `würde + Infinitiv` resolves to
`tense="conditional"` (or `conditional_perfect` with `haben`/`sein`) instead
of indicative `future`. Future and subjunctive
forms remain separate and do not enter the binary counts. Ambiguous unlicensed
`sein`/participle complexes remain unresolved. The existing curated `sein` inventory
provides positive licensing only, not a complete valency lexicon.

Each canonical prose paragraph is parsed consistently across corpus/profile calls;
quotation scope is resolved over chapter-bounded prose before counting. Exact
immutable parse results have a process-local LRU bounded to 256 entries and one
million input characters. Models are explicitly loaded and cached; changing a
model installation requires restart. The engine never sends text to a provider.
The grammatical record carries a versioned policy and runtime/model identity;
UI cue mapping still uses the existing NFC-to-original-source projection.

This resolves many suffix collisions without certifying grammatical accuracy.
See the [bounded evaluation and known errors](STABILITY.md#grammatical-tense).



These heuristics are transparent rules over curated resources, not a
grammatical parser. Their constants and guards live in the named modules.
Shared mathematical primitives (robust scale, significance z, normal tail,
ratio/share/density totalization, plug-in standard errors and published effect
bands) come from `lixity.math_core`; heuristics import them instead of
restating formulas.

| Heuristic | Rule | Limits |
| :--- | :--- | :--- |
| Sentence-length distribution | By default ≤ 6 / 7–15 / 16–25 / > 25 words (`analyzer.py`) | Project sentence boundaries control these four bins. Tokenless fragments are excluded. |
| Rhythm entropy | By default ≤ 6 / 7–20 / > 20 words (`pacing.py`, `rhythm_profile`) | The three-bin entropy uses its own medium/long threshold. Its buckets and entropy are comparable between reports with the same settings. |
| Hook | Closing sentence ≤ `HOOK_SHORT_SENTENCE` (8) words, ending in `?`, `!` or `…`, or containing detected dialogue (`pacing.py`) | Each condition adds one point; the displayed mean is over chapter endings, not scenes. This is not a validated suspense measure. Only the ellipsis character scores; `...` does not |
| <a id="sentence-repetition-and-overlap"></a>Sentence-start monotony & adjacent overlap | `repeated_start_runs`: count of runs of ≥ `MONOTONY_MIN_RUN` (3) consecutive sentences in the same paragraph starting with the identical lowercased word token; `sentence_overlap_pct`: percentage of within-paragraph adjacent pairs with a shared lowercased content word, among pairs with content words on both sides (0.0 when no pair qualifies) (tokens of length ≥ 2 not in `function_words`, or length ≥ `COHESION_FALLBACK_MIN_LEN` = 4 when `function_words` is empty) (`pacing.py`) | Repeated starts can be deliberate anaphora or unwitting monotony; lexical overlap ignores synonyms, pronouns, morphology and cross-paragraph links |
| Dialogue passage link | The overview selects the first longest run of at least two consecutive profiled paragraphs in one chapter whose displayed quotation share (one decimal place) reaches the project’s `dialogue_paragraph_share`. Within the run, short paragraphs have at most `short_turn_max_words` total words. | Zero-word paragraphs interrupt the run. The count covers whole paragraphs, including any narration. The reading preview takes up to three adjacent paragraphs from the start of the run and stops at intervening structural blocks. Hiding the first paragraph does not change counts. Chapter dialogue statistics use unrounded word counts. |
| Dialogue paragraph | ≥ 50 % of the paragraph's words inside chapter-wide recognized dialogue spans (`dialogue.py`); a span may cover multiple paragraphs | Quotation conventions differ per language; an unrecognized or unclosed quotation is not counted |
| Dialogue cadence & voice contrast | `short_turns` / `short_turn_pct`: quoted spans with 1–`SHORT_TURN_MAX_WORDS` (12) words; `long_turns`: quoted spans with ≥ `LONG_TURN_MIN_WORDS` (80) words; `dialogue_asl` vs. `narration_asl` and `asl_contrast = dialogue_asl - narration_asl` over recognized quoted spans vs. chapter prose outside unioned quoted spans (`dialogue.py`) | Split quotes around a reporting clause count as separate spans (`"Alpha," she said, "and beta."`); `asl_contrast` is `null` when either quoted speech or unquoted narration is absent |
| Tense mixed/switch | `mixed`: ≥ 2 present and ≥ 2 past markers and minority share ≥ 25 %; `switch`: the dominant tense changes between consecutive paragraphs (`style_profile.py`) | Lexical cues and language-specific patterns are incomplete and can be ambiguous; they are not grammatical parses. Since v0.7.7, an unknown German `-te/-ten/-test` ending alone is not a past cue; no productive present pattern |
| Sentence splitter | Language abbreviation tables, digit and initial guards; utterance `no.`/`co.` split; prose splits keep blank-line block boundaries (`split_prose_sentences`) | Tables are curated and incomplete; tokenless fragments are not sentences; an unterminated block stays one fragment unit with its token length |
| Count-based severity | `classify_severity` truth table; defaults: 3 = switch + mixed + minority ≥ 3, 2 = (switch + minority ≥ 2) or (mixed + minority ≥ 3), 1 = either, 0 = neither | Only `flag_min_severity` reaches CLI/API/config; other `ProfileThresholds` fields need direct `ParagraphProfiler` construction |
| Dominance | Neutral with at most one marker. Otherwise present when `2 × present > 3 × past`, past when `2 × past > 3 × present`, mixed otherwise (`style_profile.py`) | The strict 60% cutoff is a convention. A mixed dominance label and the paragraph mixture test have different criteria. |
| Nominal/adjective suffixes | Curated suffix cues; default nominal cues exclude curated function words (`language_data.py`) | Over-include (e.g. `month/health/truth`, `König/Saal`, `Musik/Natur`); adjective cues have no equivalent function-word exclusion |
| Modal lexicons | Curated forms per language (`modal_density`) | Unequal morphology coverage (German and Dutch include preterite forms; the other five profiles cover present forms only; `generic` has no modal lexicon) — strictly not comparable across languages |

**Since v0.7.6:** nominal ending lists include selected plural forms in each
language, including `Entscheidungen`, `decisions`, `décisions`, `decisiones`,
`decisioni`, `decisões` and `beslissingen`. German `zur` belongs to the curated
function words and is excluded from default nominal matches. This corrects
number-dependent undercounting and a suffix collision; it does not distinguish
nouns from homographic verbs or establish nominal writing style. Explicit
`nominal_regex` overrides still replace the default rule. Recompute affected
densities and derived comparisons before comparing older reports.

The UI calls this measurement **Noun endings**, rather than claiming to measure
nominal style. Nominal style can express an action as a noun phrase ("the
examination" rather than "we examine"); a suffix counter cannot establish that
syntactic choice. Localized examples explain the distinction before the
counted-text and statistical comparison instructions. Counts and numeric keys
are unchanged by this presentation.

The analogous **Adjective endings** measurement counts selected suffix matches,
not grammatical adjective tokens or attributive syntax. Untagged word patterns
can both miss adjectives and match other word classes. Participle-shaped words
also need context: the [Universal Dependencies annotation guidance](https://universaldependencies.org/u/dep/aux-pass.html)
explicitly distinguishes passive auxiliaries from copular uses of participles.
The lightweight passive measurement therefore remains a cue count; a match does
not resolve whether an ambiguous participle is adjectival or verbal.

The German default also recognises a participle immediately before a
lowercase form of *sein*, as in *weil die Tür verschlossen war*. Both word
orders exclude selected active perfects such as *ist zurückgekommen* and
*aufgegangen war*. A state can still resemble a passive. The forward search
keeps its limit of fourteen intervening words. Selected finite modal verbs
and forms of *hätte* stop the search. Time phrases such as *gestern und
heute* can still connect the auxiliary and participle. Before a capitalized
word, selected declined forms such as *geladenen* are skipped so that
*wurde von den geladenen Gästen geöffnet* reaches the predicate.

A following *worden* admits additional participle candidates ending in
*-t* or *-en*, including *versandt worden*. With *sein*, *geschmolzen*
requires *worden*. The past forms of *werden* also admit *empfangen*
and *zerrissen* without *worden*, with a narrower search that stops at
*und* and *oder*. This can miss a genuine coordinated passive. The default
excludes *gewinnen* and *bekommen* as heads and rejects forward candidates
followed directly by *haben* as in *wird ihn gesehen haben*. Project
patterns replace the default.

The English default pairs a form of *be* with a candidate participle,
including irregular forms shared with the tense rules. Up to two listed
modifiers or words ending in *-ly* may intervene on the same line.
*Has been waiting* contributes no match. *Has been sent* highlights
*been sent*, and *is being painted* highlights *being painted*. An isolated
*been* or *being* supplies no evidence. A project `passive_regex` replaces
this default.

The Dutch default pairs a form of *worden* or *zijn* with a candidate
participle. It allows up to five intervening words on the same line, stopping
at punctuation, selected conjunctions or another listed auxiliary. In reverse
order the two words must be adjacent. The whole match forms one evidence span.
The pattern excludes listed active perfects such as *is thuisgekomen*. A
project's `passive_regex` replaces this default, including when set to an
empty string.

Configured cue patterns override the profile patterns for direct Python calls.

#### Tense direction and sensitivity

The same integer comparison applies to both directions in all languages.
The former ratio used an offset of 0.001 and cutoffs of 1.5 and 0.67.
It classified three present and two past cues as mixed but two present
and three past as past. Both now give a mixed direction. Paragraph switches
require two opposite dominant directions in the same chapter and at least
two cues in the current leading group by default. Recheck saved tense
decisions, including those based on custom patterns or grammatical models.
The change preserves earlier decisions and the separate echo and passive
review context.

For a paragraph with `n = present + past` and `m = min(present, past)`,
the default mixture test requires `m ≥ 2` and `4m ≥ n`. The two displayed
shares are each group's count divided by n, expressed as percentages.
They are rounded for display only. For a mixture, removing one cue from
the smaller group (either group if tied) breaks the test exactly when
`m = 2` or `4m < n + 3`. This follows by testing `m − 1` against `n − 1`.
For example, 9 and 3 give a dominant direction and a mixture. At 9 and 2
the mixture disappears. A switch may still warrant review. This check
does not simulate editing, retokenization or moving a cue to another group.

#### Quotation membership bounds

The [narrative context audit](STABILITY.md#narrative-context-audit) asks
whether the default mixture criterion holds outside recognized quotations.
The reader and the audit use the same integer calculation. The result
leaves priority, raw switches and saved decisions unchanged.

Partition each lexical cue once via `quotation_context`. Full containment
in the union of recognized ranges takes precedence. Otherwise a cue
intersecting a known or unclear range is uncertain. All remaining cues
count as outside. Nesting cannot add a second copy of the same cue.
The partition precedes mapping to displayed text. A known contribution
may lack a safe click target. A zero-width match prevents a verdict.

For grammatical evidence, use each selected group with a counted bucket
once. All components inside recognized quotes give one inside cue. Any
remaining intersection with a known or unclear range is uncertain.
Otherwise the group is outside, even if its components surround a quote.
With narration scope, excluded groups stay excluded. The denominator is
the selected count. With a nonstandard mixture rule the comparison is
unavailable.

Construction names come from the accepting rule or the observed grammatical
group. For example, English *has arrived* contributes once to past. In
a 9 + 3 paragraph each of the three past cues has the same numerical
influence. The Portuguese lexical profile can count *tem* in *tem chegado*
as present without establishing a compound. Custom patterns supply no
construction label.

Let `p, a` be the outside present and past counts and `u, v` the respective
uncertain counts. Exclude the fully contained cues. Consider integer pairs
`p ≤ x ≤ p + u` and `a ≤ y ≤ a + v`. For the default rule a pair is mixed
when `min(x, y) ≥ 2` and `x + y ≤ 4 × min(x, y)`.

- **All** pairs are mixed exactly when `min(p, a) ≥ 2`, `a + v ≤ 3p`
  and `p + u ≤ 3a`.
- **At least one** pair is mixed exactly when `min(p + u, a + v) ≥ 2`,
  `a ≤ 3(p + u)` and `p ≤ 3(a + v)`.
- Return `all` if the first condition holds, `none` if the second fails
  and `undetermined` otherwise.

For example, (3, 0, 0, 3) allows both (3, 0) and (3, 3).
Removing a quoted majority can also reveal a mixture. Seven present and
two past cues fail the raw test, but excluding five quoted present cues
leaves two of each.

`Context.all_mixed_iff` and `Context.some_mixed_iff` in
[Context.lean](https://github.com/mfahsold/lixity/blob/main/proofs/Context.lean)
prove both equivalences for all nonnegative integer counts.
`Context.conserved` proves that assigning each contribution one position
preserves the total. `Context.narrower` proves that shrinking the count
rectangle preserves a definite positive or negative verdict. Several
ambiguous cues may move together. The rectangle then includes impossible
assignments. The universal and negative results still hold for every
feasible assignment, while `undetermined` can be conservative. The proof
assumes fixed cue buckets and recognized ranges. It establishes nothing
about [discourse interpretation](NARRATIVE_CONTEXT.md), the accuracy of
those ranges or a change of narrative time.

The adjacent comparison uses the Markdown quotation regions. Blank lines
alone allow continuity. A new chapter resets the raw switch. A scene
divider, block quotation or another non-body block stops navigation
between paragraphs while a raw switch can still be counted. When several
breaks coincide, chapter takes precedence, then scene, then block quotation.
The previous paragraph must be identifiable in the same region.

#### English tense evidence and reader priority

With default English rules, the lexical matcher keeps original Unicode offsets
and normalizes common contractions internally. A bounded clause scan groups
auxiliaries with participles or progressives and discounts common nominal,
infinitival and modal contexts. It allows up to three intervening modifiers.
A passive normally takes the auxiliary's time bucket. A recognized perfect
contributes one past cue under the existing two-bucket convention. Some
unchanged forms such as *read* are left uncounted without a local time cue.
After *need* and selected inflections the matcher skips likely objects
such as *help* and *sleep*. It also skips standalone *-ed* candidates
after *very*, *extremely* and selected uses of *so*. Compare *very tired*
and *I so wanted that job*. See [Cambridge on degree modification](https://dictionary.cambridge.org/us/grammar/british-grammar/very).
These local tests can miss a verbal reading.
The token-level verb diversity proxy still uses the word inventory separately.

For English profiles with both default tense patterns, including the optional
grammar path, reader priority also evaluates the selected spans in order.
The raw counts, mixed flag, adjacent switch flag and dominance stay visible.
The default mixture test uses the exact integer condition
`4 × min(present, past) ≥ present + past` with at least two of each.

1. Compute the count-based level R in the table above. Zero stays zero.
2. Build a support sequence outside recognized or uncertain quotation spans.
   Mask those spans when checking the gaps between cues, so a quoted
   *why* or comma cannot open or close an embedded clause. Sentence
   boundaries still come from the original text.
   Before selecting a lead, skip cues inside the first closed,
   comma-delimited relative or adverbial insertion, or a fronted
   adverbial clause with a listed opener and closing comma. A configured
   grammar model also excludes groups wholly attached to relative clauses
   from this support sequence. Raw counts stay unchanged.
   After the first eligible cue of a sentence, an explicit subordinator such
   as *what*, *whether* or *because* discounts following cues through the next
   comma, semicolon, colon, dash or sentence boundary. Count changes among
   first eligible cues of successive sentences with evidence.
3. Recompute the level S with supported counts. A mixture must also have
   been measured in the raw counts. An adjacent switch must keep both raw
   directions, with the previous paragraph in the same chapter.
4. For positive R, use `max(floor, min(R, S))`. The floor is normally 1.
   With positive S it is 2 if a supported mixture changes lead direction
   at least twice, or if a supported switch joins two paragraphs each
   with at least two supported sentence leads and only one supported tense.
   The reader explains when context lowers the level or the higher floor
   determines it. The configured
   review cut applies last. Custom tense patterns retain independent counting
   and count-based levels. Affected English review decisions require rechecking.

[Ikeo, Shigematsu and Nakao (2024)](https://benjamins.com/catalog/lal.43)
compare speech, writing and thought presentation in fiction. Quotation
spans cover only part of that distinction. Unmarked thought, changes in
viewpoint and deliberate temporal contrast remain open to interpretation.
The research does not establish either numerical cutoff.

For the filter layer, a chapter with a usable comparison and exactly
`floor(n/2)` zero densities among n eligible paragraphs displays a sensitivity
notice. Replacing one positive value by zero at fixed n would make a strict
zero majority. MAD then vanishes, at least that majority of rows in Sn has
a zero upper median distance, and the zero pairs meet the Qn rank. The current
measurements and flags remain available.

The optional Lean 4 specification in `proofs/Dominance.lean` checks direction
and switch symmetry, the strict boundary, scaling of eligible counts and
the exact single-cue sensitivity condition. `proofs/Review.lean` checks the
default mixture boundary, count-based review cut, priority bounds and the
zero-majority rank inequalities. At fixed reinforcement, priority cannot
decrease as either R or S increases with the other held fixed. An actual
text change can alter both inputs and reinforcement.

The earlier combiner gave a reinforced case with S = 1 a priority of
2 at R = 1 and 1 at R = 2. We chose to preserve the stronger priority.
For fixed support and reinforcement, the new rule is the least
nondecreasing function of R that never lowers the previous priority.
It raises that priority by exactly one only when R ≥ 2, S = 1 and the
evidence is reinforced. This minimality result applies to the combiner
alone. Changes to cue detection or reinforcement can move a paragraph
in either direction. Run
`python -m pytest tests/test_dominance_proofs.py tests/test_review_proofs.py`
with Lean on PATH or the test's LEAN variable set to the executable. This
requires only Lean's standard library. The proofs assume supplied counts and
roles. Python equivalence is tested on finite inputs. No proof covers word
sense, author intention, the end-to-end parser or floating-point accuracy.

#### Default lexical groups and ambiguous word forms

The unit of evidence can span more than one word. A participle, a finite
auxiliary and an event have different properties. [Ramm et al. (2017)](https://aclanthology.org/P17-4001/)
analyse verbal complexes for tense, mood and voice. [Coneglian, Nivre and
Croft (2026)](https://universaldependencies.org/udw26/papers/3_Paper.pdf)
discuss eventive and stative complex predicates. The following inventories,
windows and two-bucket decisions are Lixity heuristics. Neither paper
validates them.

The same `TenseMatcher` supplies paragraph, scene and chapter counts.
Setting either tense expression selects independent regex matching for
**both** counts, even when the expression copies the default. The other
expression retains its spelling. Compound resolution and English contextual
priority no longer apply. Empty patterns disable their matches.
German productive perfect matching stops at paragraph breaks and ellipses.
In grammatical English narration, priority checks the verb components
against quotation boundaries. Quoting an intervening adverb alone therefore
leaves the group eligible. The optional grammatical model has its own composition rules.
A new policy fingerprint marks previous default lexical tense decisions for
rechecking across the seven languages. It leaves the stored decisions intact.
The independent word-pattern inventory used by the vocabulary measures
does not inherit these group decisions.

- An isolated spelling in both finite lists, such as Spanish *hablamos*,
  Portuguese *falamos* or French *dit*, contributes to neither bucket.
  A preceding auxiliary can still license a participle in *a dit*.
  For a single productive past candidate or Dutch pronoun plus weak past,
  the curated present inventory takes precedence over an ending.
- In Spanish, French, Italian and Dutch a recognized adjacent perfect
  contributes **one** past span, covering the auxiliary and participle.
  The lexical rule uses selected auxiliary forms, regular endings and
  listed irregulars. It accepts a line wrap, stops at punctuation or a blank
  line and can include a third participle in a passive such as *a été écrit*.
  With forms of *be*, a motion or change-of-state list licenses perfects
  such as *è arrivata* and *is gekomen*. An unlisted reading can leave only
  the finite auxiliary, including in a genuine perfect. Intervening adverbs
  can defeat the rule. See the [RAE tables](https://www.rae.es/sites/default/files/biblioteca/pdf/23_VII_50/23_VII_50.pdf)
  and [Felíu Arquiola and Pato (2015), p. 69](https://revistas.rae.es/brae/article/view/37/113).
- Local exclusions cover selected German [infinitives with *zu*](https://grammis.ids-mannheim.de/fragen/3266),
  Dutch [infinitives with *te*](https://universaldependencies.org/nl/),
  German nominal capitalization after articles, French noun plurals in
  *-ions*, some Italian adjective endings and Spanish/Portuguese forms in
  *-ía/-ia*. Spanish and Portuguese *como* require a nearby subject or a
  listed modifier. This can miss subjectless first-person clauses. Spanish
  *hay* and Portuguese *há* enter the present list. Portuguese third-person
  past candidates include *-ou, -eu, -iu, -aram, -eram, -iram* with a
  two-letter stem and exclusions. Names and nouns can still match.
- German recognizes bounded pairs with *haben* and *sein* in both main
  and subordinate word order. It searches up to 12 following words and
  can look back up to 12 words from a clause-final auxiliary. Punctuation,
  blank lines and recognized intervening clause boundaries limit a scan.
  Listed pairs and productive candidates at a predicate edge with *haben*
  can supply one past span. The rule suppresses contained matches. It
  accepts selected separable prefixes and lowercase *ge-…-t*, *ge-…-en*
  and *-iert* spellings, subject to stem length and lexical exclusions.
  A following *worden* can license a passive perfect. Thus *ist geschlossen*
  gives one present cue and *ist geschlossen worden* one past cue. There
  is no second broad regex pass to assign a conflicting past to an
  unlicensed combination. Regional *bin gesessen* and transitive *habe
  die Strecke geflogen* are among the explicit lexical allowances.
  [IDS grammis](https://grammis.ids-mannheim.de/fragen/86) explains
  auxiliary variation. [Official spelling rules, §55](https://grammis.ids-mannheim.de/rechtschreibung/6193)
  motivate the capitalization guard. Productive weak preterites outside
  the inventory can still be missed.
- English also discounts *am* after a number, initial *please* with selected
  imperatives and certain false adverbs in *-ly*. A short participle list
  can license a contracted auxiliary after a name. Possessive forms and
  ellipses remain ambiguous.

[External evidence and limitations](STABILITY.md#default-tense-cues-on-external-data)
distinguish finite support, indicative coverage and narrative event overlap.

Passive patterns retain auxiliary context while allowing shorter regular stems
and selected irregular forms (`rotas`, `rotte`, `lette`, `lues`, `lidas`) and
Spanish accented `leídas`. Irregulars need lexical coverage; lowering a stem
length alone would not recognize them (see the
[RAE participle reference](https://www.rae.es/gramática/morfología/verbos-irregulares-iv-pretéritos-fuertes-y-participios-irregulares)).
Morphology-specific limits keep French `est ici` and `est plus grand` outside
the expanded short accented-participle pattern. Italian `stato/stati` can be
intermediate auxiliaries before a lexical participle, not passive heads by
themselves. Negative examples such as `son vida`, `est si`, `are red` and
`sono stati a casa` constrain broadening.
The German passive cue count includes both possible state constructions
(`ist geöffnet`) and event constructions (`wird geöffnet`, `geöffnet wurde`,
`geöffnet worden war`). A finite auxiliary can precede a candidate by up to
14 intervening words on the same line. Punctuation and selected auxiliaries
block the gap. A preceding participle must be adjacent to its auxiliary.
The default uses the tense participle inventory, productive patterns and
selected exceptions for active perfects. The reader highlights the entire
matched span, including intervening words. A zero means no cues matched.

Cue patterns (including `dialogue_regex`) use the case-insensitive cue
contract from §2 across the analysis core and the `dialogue`/`pacing` reports.
Quotation boundaries are recognized over chapter-bounded semantic prose. Blank
paragraphs can continue a paired quotation. Chapters, explicit scene breaks
and separate Markdown quote blocks bound recognition. Physical line starts
survive paragraph folding for language profiles that accept marked replies.
An open or mismatched delimiter marks an uncertain region. Recognized ranges
and uncertainty project to paragraph evidence through the same source map.
In English a straight apostrophe immediately inside an opening double
quote can start an elided word. A matched inner quotation takes priority.
If the apostrophe precedes a letter and remains unmatched at a punctuated
outer close followed by a word break or the end of the text, the scanner
treats it as an elision. Sentence splitting uses the same apostrophe test
to keep the next opening mark with the next sentence. An unmatched
directional inner opener remains uncertain. A project-supplied quotation
pattern changes quotation membership only.

German sentence splitting protects the first full stop in a dotted range
such as “2. bis 4.” with one to three digits per number, lowercase “bis”
and horizontal spacing. Protect the second stop only before a listed month,
calendar unit or chapter label. Otherwise it can still end a sentence.

For a configured quotation pattern, the full match selects the quotation when
there are no capture groups. Otherwise, the first group selects it. An unmatched
optional first group supplies an empty turn. The word share counts a subset of
the word matches from the current scope. The effective word range is the single
word capture if present, or the full match. A word contributes once if its
nonempty range is fully contained in the union of recognized passages.
Separate `turn_words` may count a word in each overlapping custom turn. Corpus,
chapter, scene and paragraph denominators follow their documented prose scopes.
The corpus metric tokenizes the full supported prose. The separate dialogue
report sums independently measured chapters. Custom word patterns anchored to
the start of a scope can produce different totals for these two measurements.
Classification and character attribution require additional evidence beyond
punctuation.

**Since v0.9.1 (prosody, segmentation, tense, dialogue & scene guards):**
- **Syllables (`syllables.py`):** `count_it()` strips silent `u` in `que/qui/gue/gui` and merges rising `[iu]` + vowel diphthongs; `count_de()` applies `DE_CLEAN` with an empty-word guard and normalizes `qu -> k`; `count_fr()` adds exceptions for `-ment` mute-verb forms (`FR_MENT_MUTE_VERBS`), `souvent` (`FR_NON_MUTE_ENT`), and `-éC+ent` endings (`FR_PENULTIMATE_E_ACUTE_ENT`); `count_en()` preserves `-Cle(d|s)` syllabic `l` endings (`table`/`bottled`/`handles`).
- **Sentences (`sentences.py`):** protects spaced multi-part abbreviations (`z. B.`, `d. h.`, `u. a.`, `o. ä.`, `p. ex.`, `d. w. z.`), accented single-letter initials (`É. Zola`), ellipses, and post-quote lowercase dialogue tags (`"Hello." she said`).
- **Tense spans (`tense.py`):** German `_german_perfect_spans()` extends the bounded clause window to `_PERFECT_MAX_CLAUSE_WORDS = 12` tokens and supports subordinate clause-final backward scans (`..., weil er das Buch gelesen hat`); English perfect grouping now runs in `english_tense.py` as described above.
- **Dialogue, indirect speech, scenes & characters (`dialogue.py`, `scenes.py`, `characters.py`):** Romance dialogue defaults (`fr`, `es`, `it`, `pt`) recognize line-initial dialogue dashes (`^[—–]`); `find_dialogue_tag_spans()` clamps tag searches at sentence terminators (`.`, `!`, `?`) and adjacent quote boundaries; German indirect-speech cues cover reporting/cognitive verbs with `dass`/`daß`/`ob`, third-person pronoun + *Konjunktiv I*, and reporting/cognitive verb + comma + pronoun + *Konjunktiv II*; French non-manner `-ment` nouns are excluded from `adverbial_tags`; unconfigured `scenes.py` character cues guard against German sentence-internal capitalized nouns; and `characters.py` supports optional `case_sensitive` matching.

- `python -W error` test run + `mypy --strict` + ruff gate every change.

## 12. Voice-reference signal diagnostics (`audio-reference inspect`)

Descriptive measurements of a saved mono 16-bit PCM reference, computed offline
with the standard library (schema `lixity-audio-reference-quality/1`,
`method = "heuristic-uncalibrated"`). They describe the recording; they are not
a quality score and say nothing about transcript accuracy or voice identity.

- Peak: `20·log10(max|x| / 32768)` dBFS; clipped ratio: share of samples with
  `|x| ≥ 32760`.
- Frame powers `P_f = mean(x²)/32768²` over 20 ms frames. Let `L` be the
  5th-percentile power over all frames and `M` the median positive frame power.
  The activity threshold is `0.5·L` when `L ≥ 0.1·M`, otherwise
  `max(10·L, 10⁻¹²)`. Frames at or above that threshold are active; at least
  three are required. Speech level is `10·log10(mean P_f)` over active frames,
  and `active_frame_share` is their count divided by all frame counts. Noise
  floor is `10·log10(L)`, floored at −120 dBFS, but is `null` when at least 90 %
  of frames are active because speech and background cannot be separated.
- Bandwidth: Hann-windowed 1024-sample frames (hop 512) near the active-frame
  positions, at most 64 evenly spaced, are averaged into a power spectrum.
  With `B₀` the mean power below 1 kHz, the bandwidth is the upper edge of the
  highest 500 Hz band whose mean power is at least `10⁻⁷·B₀` (−70 dB).
- Notes (`clipping`, `low_level`, `high_noise`, `digitally_silent_pauses`,
  `band_limited`, `silent`) apply fixed thresholds: clipped ratio > 0.1 %,
  speech level < −35 dBFS, speech-to-floor gap < 30 dB, floor ≤ −90 dBFS and
  bandwidth < 80 % of the Nyquist frequency. These thresholds are engineering
  guesses, not validated limits.
- A value that cannot be determined (for example for pure silence) is `null`
  with a note.

<a id="13-chapter-audio-audit-unreleased"></a>
<a id="13-chapter-audio-audit"></a>

## 13. Chapter audio audit

`audio-inspect` and `audio-verify` use `audio_audit.py` and emit
`lixity-audio-audit/1`. These are descriptive signal measurements and an optional
comparison against externally supplied word-timing evidence, not speech
recognition or a quality score. The separate voice-reference API above keeps its
existing schema and formulas.

For integer PCM of width $b$ bits, center unsigned 8-bit samples first and
normalize each sample as $x=s/2^{b-1}$. Duration is frame count divided by sample
rate. For each channel and across all channel samples:

- Peak is $20\log_{10}(\max |x|)$ dBFS.
- RMS level is $20\log_{10}(\sqrt{\frac{1}{N}\sum_{i=1}^{N}x_i^2})$ dBFS.
- DC offset is $\frac{1}{N}\sum_{i=1}^{N}x_i$ in full-scale units.
- Clipped-sample fraction counts samples at either integer endpoint,
  $-2^{b-1}$ or $2^{b-1}-1$, divided by the number of samples.

Aggregate RMS pools channel samples; channels are not averaged into a mono
waveform, so opposite-polarity stereo does not cancel. A zero level is negative
infinity dBFS, represented by `null` with an explicit limitation. Compressed or
floating-point inputs are measured after decoding to integer PCM. Bandwidth and
noise floor are unknown in this chapter audit, with reasons; it does not separate
speech from background noise or infer a long-recording bandwidth limit.

Silence is a level heuristic. Each approximately 20 ms window is silent only if
every channel's RMS is at or below −50 dBFS. Consecutive qualifying windows form
an interval when their duration is at least 0.1 seconds. Actual window duration
is reported. The first 10,000 intervals are returned; total interval count and
silent duration remain complete, and a truncation flag marks the omitted list.
These thresholds are uncalibrated and do not classify natural pauses.

Comparison requires a transcript tied by SHA-256 to the exact input audio bytes.
`lixity audio-import-transcript` converts word-timestamped ASR output (such as
Whisper segments and words) or a timestamped word list into a validated
`lixity-audio-transcript/1` document with that binding. `lixity audio-transcribe`
can prepare evidence separately with a configured transcription runtime. The
audit itself never starts a recognizer.
Plan and transcript words use the explicitly selected language's word tokenizer,
with NFC normalization and lowercase matching. `SequenceMatcher(autojunk=False)` compares
token sequences after equal prefix/suffix trimming; its alignment is not a
phonetic alignment or a minimum edit-distance guarantee. Coverage is matched
expected tokens divided by all expected tokens. A transcript replacement or
extra word uses its supplied timestamps; missing expected words have no measured
timestamp and retain only neighboring bounds. No comparable tokens or missing
transcript evidence yields unknown rather than a perfect score.

For fully matching adjacent spoken segments with no intervening transcript
words, observed pause is next first-word start minus preceding last-word end.
Planned pause is the preceding segment's `pause_after`, the following segment's
`pause_before`, and all pauses on intervening silence-only segments. Difference
is observed minus planned seconds. Detected silence overlap is a separate value;
when the interval list is truncated, overlap is unknown rather than understated.
Comparison status is `compared`, not a claim that recording or transcript is
correct.

## Where to plug new thresholds

| Surface | Hook |
| :--- | :--- |
| CLI | `--preset {balanced,developmental,line_editing,conservative_by}`, `--z-mild`, `--z-strong`, `--fdr-q`, `--fdr-method`, `--dim-threshold`, `--flag-min-severity` (explicit flags override `--preset`; see USAGE) |
| API | `api.fingerprint(..., z_mild=…, fdr_q=…, fdr_method=…, …)`, `CorpusConfig.apply_preset(...)` |
| Control UI | Settings group → POST `/api/settings` → `lixity.server.LixityServerHandler` |
| Embedders | `build_dashboard_html(..., z_mild=…, z_strong=…, fdr_q=…, flag_min_severity=…, dim_score_threshold=…)` |
| Config file | Explicit project root: `lixity.toml` or `[tool.lixity]` in `pyproject.toml` |
| Tests | `FingerprintThresholds(...)` + passport `meta` |

Explicit CLI/API options override settings resolved for that call; the native
workspace also has session settings. Root-local project loading and implicit
explicit-file lookup have different boundaries. Use the
[configuration reference](USAGE.md#configuration-corpusconfig) and
[default-manuscript rules](USAGE.md#default-manuscript), not a universal chain
that would mix a browser session with an unrelated CLI process.

## Method currency and recent literature

See [lexical diversity](STABILITY.md#lexical-diversity) for what studies of
sample length, estimator parameters and language proficiency support.

<a id="13-acoustic-staging-pacing-and-empirical-reading-rates"></a>
## 14. Audio timing and recording heuristics

Audio controls describe a planned or measured recording; they are not validated
literary pacing metrics. The [audio manual](AUDIO.md) owns operating instructions.

<a id="131-syntactic-pacing-and-target-reading-rates"></a>
### 14.1. Teleprompter speed

The teleprompter starts at 130 WPM and offers a manual 60–240 WPM control.
This value drives approximate scrolling; it is not inferred from chapter ASL,
syntactic complexity or dialogue share. There is no automatic ASL-to-WPM model
in the implemented prompter. It does not listen to the speaker, align speech to
words or set the speech model's speaking rate. Explicit planned pauses and
recording duration remain separate from this reading aid.

<a id="132-acoustic-crest-factor-and-microphone-gain-staging"></a>
### 14.2. Microphone calibration recommendation

The calibration path measures one recorded test window. Its current heuristic
peak band is −13 to −7 dBFS inclusive. Above that band it recommends reducing the
raw mixer setting by 10 steps (lower bound 0); below it, increasing by 6 steps
(upper bound 50). Within the band it keeps the current setting. These are mixer
steps, not a calibrated dB conversion, and the recommendation is not applied
automatically. The implementation uses 35 as a starting value when its gain read
is missing or zero, so the recommendation does not prove the actual hardware gain.

The reported floor is the quietest half-second RMS window, and the reported
peak-to-floor difference is a rough diagnostic, not a measured speech/noise
separation. The band is not a universal optimum, an inter-sample peak guarantee
or a certificate of recording quality. Review clipping, background noise and
intelligibility in the actual take. Browser permission and operating-system
capture access are separate from hardware gain.

### 14.3. Pronunciation and delivery planning

Project pronunciation entries match the spoken-text projection with literal,
case-sensitive whole-word matching. Longer terms take priority at the same
start position. Planning applies the selected form to the original matches
once, without looking for more terms in replacement text. Changes apply to the
speech plan and leave the manuscript wording intact. A passage direction that
splits a matched term must be corrected before planning can continue.

- **IPA.** With an IPA-capable profile, the planner takes the IPA entry over a
  respelling. The IMS-Toucan worker phonemizes the text between overrides and
  inserts the specified phones for the matched spans. It validates the phones
  and their modifier order against its frontend before sending them to the
  acoustic model. Adapter and model support constrain the usable inventory.
- **Spoken spelling.** With a text-input profile, the planner uses the author's
  explicit respelling when supplied. The model decides how to pronounce that
  text. An IPA-only entry requires an IPA-capable profile for synthesis. Export
  can retain that entry and disclose the unsupported control. The planner does
  not convert IPA to respelling automatically.
- **Delivery.** Supported structured prosody values are adapter inputs. Passage
  values override the corresponding profile values. Free-text instructions are
  model-interpreted on profiles that accept them. Plans can retain instructions
  for handoff when the selected renderer cannot use them. Capability metadata
  describes the adapter's available inputs and does not measure their effect on
  the output.
- **Passage spans.** Pause and breath positions and emphasis boundaries are
  validated in the pre-substitution spoken projection. Planning splits at those
  boundaries before pronunciation and transport segmentation. A pause becomes a
  silence-only segment with the same $\lfloor rp\rfloor$ rule as outer pauses.
  Supported emphasis becomes a separate controlled subrange; unsupported breath
  has no duration or renderer and fails explicitly. Official ZONOS3 emphasis uses
  a fixed moderate/strong dose of 2/4 on its hidden emphasis direction. These are
  authored control choices, not inferred measurements.

### 14.4. PCM assembly and explicit pauses

The local assembler writes mono 16-bit PCM at 24 kHz. For each explicit pause
of $p \ge 0$ seconds, it writes $\lfloor rp\rfloor$ zero-valued frames at sample
rate $r$. Before and after pauses are quantized separately. Rate adjustments
apply to the spoken segments, either as a model input for supported profiles or
as per-segment FFmpeg tempo processing. Explicit pauses retain their planned
length on the PCM sample grid. For example, 0.25 seconds inserts 6,000 frames.

At an internal boundary, the assembler tapers the adjoining segment edges in
place. For a segment of $N$ frames, the fade width is
$w = \min(\lfloor 0.005r\rfloor, \lfloor N/2\rfloor)$. If $w$ is at least two,
the gain for frame $k$ counted inward from the edge is
$(1 - \cos(\pi k/(w-1)))/2$ for $k$ from $0$ to $w-1$. Samples are rounded to
integers. At 24 kHz the width is at most 120 frames per edge. The taper does
not overlap segments, change the frame count or modify cached synthesis.
MP3 output encodes the assembled PCM separately.

Timeline exports contain planned pauses and set speech start, end and duration
to `null`. Measured timing comes from separate evidence. Model-generated
silence and breath can extend the observed gap between successive words.
[Chapter audio audit](#13-chapter-audio-audit) uses supplied word
timings for that gap and reports level-based silence separately.

### 14.5. Project-specific voice probe script

`audio-reference probe-script` and `POST /api/voice-probe` build
`lixity-voice-probe-script/1` under method version
`lixity-voice-probe-method/2`. The input is the selected manuscript's supported
prose projection plus the explicit project configuration. The script retains
whole recognized sentences; it does not generate new prose or rewrite the
manuscript. `source_sha256` binds the original retained source bytes when a
snapshot digest is supplied (CLI/HTTP), otherwise the exact UTF-8 input text.
`settings_sha256` hashes canonicalized probe-relevant project settings and
excludes the path-only `manuscript` selector. `probe_sha256` hashes the
canonical script payload without its own top-level self-hash.

#### Candidate terms and priority

Candidates are collected from the configured term occurrence report (including
aliases, scoped alternatives and compounds), configured character names and
aliases, the project pronunciation lexicon, the selected profile's pronunciation
and phoneme maps, and deterministic surface-form heuristics. Forms belonging only
to unselected audio profiles are suppressed as generic candidates.

| Candidate | Base score | Notes |
| --- | ---: | --- |
| Configured term occurrence | 1000 | Uses the existing term-profile occurrence and chapter-scope rules. |
| Character name or alias | 950 | Uses the configured character matcher; this is not NER. |
| Project lexicon entry | 875 | Retains available IPA and/or respelling metadata. |
| Selected-profile pronunciation or phoneme | 850 | Project literal replacements also use this score; selected-profile metadata wins overlapping project metadata. |
| Special form | 550–750 | Numbers 650; dotted/abbreviated or all-capital forms 750; hyphen/apostrophe forms 700; internal capitalization 600; initial capital 550. |
| Frequent content form | `min(count, 500)` | Alphabetic token of at least three characters, at least two occurrences, excluding configured function words and stopwords. |

When the same surface term is found by more than one rule, its provenance kind
uses the priority `configured_term > character > lexicon > special_form >
frequent`; its score is the maximum observed score and its count is the number of
distinct sentence/span occurrences. Ranking is by descending score, descending
count, casefolded term and exact term, with at most 24 selected terms. This is a
coverage heuristic, not a measure of literary importance or pronunciation
difficulty. Sentence-initial articles and a trailing period on an otherwise
ordinary sentence-final word are excluded from special-form candidates.

#### Sentence filters, deduplication and selection

Sentence boundaries and word counts use the existing language profile, configured
word pattern and Markdown prose scope. Both sentence selection and term
matching use NFC prose. Link labels remain, destinations, images and
closed inline code are excluded. Quote ranges come from the complete prose
projection, including quotes continuing across paragraphs and soft wraps.
Only sentences with 4–32 counted words are
eligible. A dialogue flag records overlap with the configured quotation scanner;
it is not speaker attribution. Exact duplicate sentence text is removed after NFC
normalization, retaining the earliest source occurrence. Source line spans in
sentence records identify the containing paragraph, not a newly inferred
sentence-level line range.

Selection first favors sentences that cover still-uncovered ranked terms, using
candidate score, number of newly covered terms, a narration/dialogue category
bonus, proximity to 14 words and earlier source order as tie-breaks. It then fills
remaining eligible sentences up to 390 words, favoring additional term coverage
and movement toward the eligible sentence pool's dialogue share. The
implementation evaluates eligible prefixes from this term-covering order and
from source order. A prefix
must contain 260–390 words and admit a valid 3–6-part partition. Choice minimizes
uncovered selected terms, difference from the requested estimated duration,
difference from the source dialogue share, word-count difference, preferred part
count difference and prefix length, in that order.

#### Duration and partitioning

With $W$ selected words, the estimate is

$$
\hat{t}=\mathrm{round}\left(\frac{60W}{130}\right)\text{ seconds}.
$$

The requested target is a strict integer from 120 through 180 seconds, default
150. At 130 WPM, the ready range is 260–390 words. The partitioner uses dynamic
programming over sentence boundaries to choose 3–6 contiguous parts of 43–87
words each, approximately 20–40 seconds at the same planning rate. For each
candidate partition, cost is the sum of squared part-size deviations from an
equal split plus a word-weighted squared dialogue-share deviation from the whole
selected script. Ties prefer the part count nearest
`max(3, min(6, round(target_words / 65)))`, then the smaller part count. Selected
sentences are restored to source order before parts are emitted.

The 130 WPM value is an estimate, not observed speech timing, a quality score or a
guarantee that a recording will qualify. If unique prose is below 260 words or no
valid partition exists, the response has `status: "insufficient_source"`, a
structured warning and a bounded short-part preview grouped only at the 87-word
ceiling. Such a preview can have fewer or more than 3–6 parts and cannot be saved.
Invalid configuration similarly returns `status: "invalid_configuration"` with an
unsavable diagnostic. No padding, duplication or invented manuscript text is
used. A ready response has no warnings.

#### Pronunciation spans

Each part retains `substitutions` and `phonemes` arrays. Their `start` and `end`
are Unicode-code-point offsets with an exclusive end in that part's `text`, after
sentences have been joined with spaces. They are not raw Markdown byte offsets or
browser UTF-16 positions. Each span records `source`, `replacement` and `kind`
(`substitution` or `phoneme`). The selected profile determines whether a lexicon
entry is represented as IPA or an explicit respelling where the adapter can use
it; retaining a span does not establish correct pronunciation in rendered audio.

### 14.6. Multi-part reference-set aggregation

A `lixity-audio-reference-set/1` contains 3–6 distinct, ordered existing
`lixity-audio-reference/1` parts. Each part keeps its exact reviewed transcript.
The set's actual duration is the sum of PCM frame counts divided by sample rate,
channel count and sample width, and must be within 120–180 seconds inclusive.
The script's word-count estimate is not used for this guard. The set identity
hashes a tagged, counted canonical document containing storage aggregation
`ordered-independent-parts` version `1`, ordered part IDs,
source/settings/probe hashes, language, terms, fallback index and complete probe
script.

ZONOS3 and IMS-Toucan use aggregation contract
`normalized-mean-speaker-embedding`, version `1`. For ordered part embeddings
$e_1,\ldots,e_n$, the combined vector is

$$
\bar{e}=\frac{\sum_{i=1}^{n}e_i/\lVert e_i\rVert_2}
{\left\lVert\sum_{i=1}^{n}e_i/\lVert e_i\rVert_2\right\rVert_2}.
$$

Parts therefore have equal weight after per-part L2 normalization; duration does
not reweight them. The adapters reject non-finite vectors, zero norms and
mismatched shapes rather than inventing a fallback embedding. Single-reference
extraction and reuse are unchanged. Qwen Base does not aggregate: it selects the
1-based `fallback_part_index` and sends only that part through the existing
singular reference protocol. Coqui/OpenVoice and retained F5-TTS reject sets.

Aggregation caches are keyed by the ordered audio hashes and aggregation version,
not by script, transcript, term or reference ID. They exist only in the loaded
worker/model process, are cleared when the reference changes and are never
persisted or logged. Segment-cache identity includes reference mode, aggregation
contract/version and the Qwen fallback index, so a method change cannot silently
reuse audio made under the old aggregation. `speaker_cfg_scale` remains
unsafe/non-default and is not enabled by this workflow.

This arithmetic defines reproducibility, not speaker identity verification or a
validated similarity improvement. More or longer parts can add noise, different
pronunciations or another speaker; listening review remains necessary.

## Sensory cues, stratified vocabulary and sentence-length dynamics

Introduced in v0.8.0. These deterministic descriptors support passage review;
they do not estimate literary quality or a reader's experienced immersion.

- `sensory_density = 1000 * sensory_count / token_count`, using the selected
  language's combined sensory regular expression on prose. The lexicons cover
  auditory, visual, haptic/thermal and olfactory/gustatory cues in seven languages.
  The German *Schrei* pattern skips *schreib-* and *schreite-* so that
  *Schreibtisch* and *schreiten* do not count as sounds.
  English counts *hum*, *hums*, *hummed* and *humming* and excludes *source*
  from *sour* matches. Dutch matches selected forms of *nat* (wet), avoiding
  words such as *natuur*.
  `immersion_ratio = sensory_density / filter_density`; a zero filter density
  returns `null`, not an infinite or ideal score. Showing-report means use the
  comparable chapters, omitting unavailable ratios. The word pattern panel links
  the first adjacent pair with the largest nonzero absolute difference in
  sensory density at two decimal places. Both chapters must be comparable.
  Missing or ineligible chapters break the sequence.
  Links use the first profiled paragraph with positive sensory density in
  each chapter, falling back to the chapter heading if none is available.
  The optional reading preview selects the sentence that fully contains the
  marked word using verified offsets in the same paragraph.
- `verb_mattr` and `desc_mattr` apply MATTR to ordered, lowercased token subsets.
  The first uses verb-form patterns. The second uses adjective or nominal
  patterns with the configured exclusions. Each window contains 25 matching
  tokens (`DEFAULT_STRATIFIED_WINDOW`), skipping intervening words. With
  $N\ge25$ matches, average `unique(window) / 25` over $N-24$ windows.
  Fewer matches give `null`. The patterns can miss or misclassify word forms.
  They provide no direct measure of narrative action or descriptive nuance.
- For sentence token lengths L, `sentence_cv = population_stddev(L) / mean(L)`.
  `compute_rhythm_profile()` (`pacing.py`) also computes `asl_iqr`, three-bucket
  Shannon entropy (`length_entropy`, `normalized_entropy`), and finite-sample
  Goh–Barabási `burstiness()` (Kim & Jo 2016):
  $B_n = \frac{\sqrt{n}(r - 1)}{(\sqrt{n} - 2)r + \sqrt{n}}$ clamped to $[-1, 1]$,
  using sample SD $s$ and $r = s / \bar{x}$. The direct API requires finite
  nonnegative observations and returns `null` for fewer than two observations
  or an all-zero sample. The implementation scales a positive sample by its
  maximum before forming the ratio to keep squared deviations in range.
  Rolling sentence length uses w=N for fewer than six sentences, otherwise
  `w=min(15,max(3,N//3))`. Sliding means are rounded to one decimal and, when
  longer than twelve points, averaged into twelve contiguous index bins.
  `pacing_curve` retains those means; `pacing_sparkline` rescales each chapter's
  own minimum and maximum to eight display levels. A constant curve uses one
  middle level. Empty sentence input has an empty curve and sparkline; its
  current numeric CV sentinel is zero and must not be read as measured regularity.

<a id="revision-time-series-and-session-deltas-unreleased"></a>
<a id="revision-time-series-and-session-deltas"></a>

## Revision time-series and session deltas

- On every saved edit in `ManuscriptStore.save()` (`manuscript_editing.py`), both
  the pre-edit baseline revision (if not yet recorded) and the resulting
  revision are stored in `manuscript_revisions` inside `recovery.sqlite3`.
- Each revision records deterministic `CorpusAnalyzer` measurements: `words`
  (`clean_words`), `sentences` (`total_sentences`), `asl` (when `sentences > 0`,
  else `null`), `asl_cv` (when `sentences > 0`, else `null`), `dialogue_ratio`
  (when `tokens > 0`, else `null`), `mattr` (when window-eligible, else `null`),
  and per-chapter `{num, title, words, asl, dialog_pct}` snapshots.
- `ManuscriptStore.delta(base_revision, target_revision)` subtracts the
  baseline from the target for comparable measurements. Count differences are
  integers. Decimal differences are rounded to the field's precision. An
  unavailable endpoint yields a `null` difference.
- A default comparison for the latest recorded revision considers the most
  recent 100 entries. It uses the earliest other entry at or before the target
  on the same UTC calendar day, or the preceding entry if none falls on that
  day. A current file outside the recorded history has no implicit baseline.
- When measurement rules or settings differ, Lixity remeasures verified
  retained text under the effective configuration. Automatic language selection
  uses the target to choose a common language. If a comparison cannot be
  established, `has_baseline` is `false` and `deltas` is `null`. The stored
  timeline remains available as recorded and gaps remain visible.

<a id="dramaturgical--structural-heuristics-unreleased"></a>
<a id="dramaturgical--structural-heuristics"></a>

## Dramaturgical & structural heuristics

- **Sticky sentences & glue-word density (`pacing.py`):** for each prose
  sentence with `N >= sticky_min_words` (default `8`) tokens, glue-word density
  is `glue_pct = 100 * glue_words / N`, where `glue_words` counts lowercased
  tokens present in the active language's `function_words` lexicon. A sentence
  is flagged sticky when `N >= sticky_min_words` and `glue_pct >= sticky_glue_pct`
  (default `45.0`, configurable in `CorpusConfig` on `(0, 100]`). Multiply the
  integer count by 100 before dividing so an intermediate rounding error
  cannot move an exact percentage below the inclusive cutoff. Corpus and
  chapter reports expose `sticky_sentences`, `sticky_sentence_pct`,
  `mean_glue_pct`, `sticky_available` (`false` when the language has no
  `function_words` lexicon, e.g. `generic`), and `sticky_items` (top 50 by
  descending `glue_pct`: `{chapter_num, scene_index, words, glue_words,
  glue_pct, preview}`).
- **Dialogue tag density (`dialogue.py`):** counts speech-attribution verbs
  matching curated per-language inventories (`en`, `de`, `fr`, `es`, `it`,
  `pt`, `nl`; `dialogue_tag_available = false` for `generic`). Per-chapter and
  corpus reports expose `dialogue_tags`,
  `dialogue_tag_pct = min(100.0, 100 * dialogue_tags / turns)` (when `turns > 0`),
  and `dialogue_tags_per_1000 = 1000 * dialogue_tags / words` (when `words > 0`).
  The dialogue panel checks each denominator separately. It displays a dash
  for an undefined ratio, retains measured zero counts and keeps zero rates
  when their denominator is positive. The JSON fields are unchanged.
- **Scene entry/exit hooks (`pacing.py`, `scenes.py`):** `classify_scene_hook`
  classifies the first (`entry_hook_type`) and last (`exit_hook_type`) non-empty
  prose sentence of each scene as `"dialogue"` (matches `dialogue_re` or begins
  with an opening quote/dash), `"question"` (ends with `?` ignoring trailing
  quotes/brackets), `"reflection"` (matches `filter_verbs_re` or curated
  cognitive/perception cue verbs), `"action"` (fallback for non-empty prose),
  or `"unknown"` (empty). Scenes also expose `exit_hook_score` (`0–3`) and
  `scenes.hook_distribution` (`{"entry": {...}, "exit": {...}}`).
- **POV chapter-absence gaps (`characters.py`, `scenes.py`):** when character
  profiles define `declared_pov_chapters`, `pov_chapters_map` attaches
  `pov_characters` to `scenes.items[]`, and `presence_report` computes per-figure
  `pov_gaps` (`{from_chapter, to_chapter, gap_chapters, missing_chapters}` for
  each contiguous gap between consecutive declared POV chapters),
  `pov_longest_gap`, `pov_leading_gap` (`first_pov - 1`), `pov_trailing_gap`
  (`total_chapters - last_pov`), and `pov_share` (`len(pov_chapters) / total_chapters`,
  rounded to 4 decimals), plus corpus-level `pov_summary`
  (`{declared_figures, pov_coverage_chapters, chapters_without_declared_pov}`).
- **Optional genre reference corridors (`corridors.py`):** `GENRE_CORRIDORS`
  (inspectable at runtime via `lixity.corridors.list_genre_corridors()`, with
  bibliography via `lixity.corridors.list_corridor_citations()`) supplies four
  literature-grounded, non-prescriptive orientation presets over `asl`,
  `dialogue_pct`, `staccato_pct`, and `avg_scene_words`. Each preset carries
  structured `provenance` (`basis`, `corpus_scope`, `language_scope`,
  `period_scope`, `methodology`, `citations`, `caveats`) and per-metric
  `metric_provenance` distinguishing three epistemic levels:

  1. **`literature_synthesis` (`asl`, `dialogue_pct`):** Synthesized from
     corpus-linguistics register variation and computational literary studies
     of modern (20th–21st-century) English and German fiction — Biber (1988,
     *Variation across Speech and Writing*; LOB/London-Lund fiction subgenres
     across Dimension 1 *Involved vs. Informational Production*), Biber &
     Conrad (2009, *Register, Genre, and Style*), Kelih et al. (2006), Jockers
     (2013, *Macroanalysis*), Brunner (2013, `doi:10.1093/llc/fqt024`),
     Hettinger et al. (2016), Piper (2018, *Enumerations*), and Underwood
     (2019, *Distant Horizons*). They are descriptive orientation ranges, not
     calibrated population norms.
  2. **`distributional_corollary` (`staccato_pct`):** Derived analytically
     from the lower tail $P(L \le 6)$ (`SHORT_SENTENCE_MAX = 6`) of a
     right-skewed Gamma sentence-length distribution (Sigurd, Eeg-Olofsson &
     van de Weijer 2004, `doi:10.1111/j.0039-3193.2004.00109.x`; Kelih et al.
     2006) with shape $k = 1 / \mathrm{CV}^2$ and scale $\theta = \mu / k$ at
     typical fiction dispersion ($\mathrm{CV} \approx 0.65\text{–}0.75$),
     reproducible via `gamma_staccato_tail_pct(mean_asl, cv)`. Because short
     conversational turns also enter the lower tail, `staccato_pct` is
     structurally coupled to both `asl` and `dialogue_pct`.
  3. **`structural_heuristic` (`avg_scene_words`):** Editorial-structural
     orientation band for explicit typographical scene dividers (`***`, `---`).
     Computational scene-segmentation research (Zehe et al. 2021, EACL 2021,
     `doi:10.18653/v1/2021.eacl-main.276`) shows that narratological scenes
     (unified time, place, action, character constellation) do not map 1:1 to
     explicit dividers, and manuscripts without explicit dividers fall back to
     chapter word counts.

  - `crime_thriller` (*Crime / Thriller*): `asl` `10.0–16.0`, `dialogue_pct` `25.0–50.0`, `staccato_pct` `15.0–35.0` (Gamma tail `~16.5%–34.7%`), `avg_scene_words` `800.0–2200.0`
  - `literary` (*Literary Fiction*): `asl` `14.0–24.0`, `dialogue_pct` `15.0–40.0`, `staccato_pct` `8.0–25.0` (Gamma tail `~7.8%–26.0%`), `avg_scene_words` `1200.0–3500.0`
  - `romance` (*Romance*): `asl` `11.0–18.0`, `dialogue_pct` `30.0–55.0`, `staccato_pct` `12.0–30.0` (Gamma tail `~13.4%–31.6%`), `avg_scene_words` `1000.0–2800.0`
  - `speculative` (*Speculative / Sci-Fi / Fantasy*): `asl` `13.0–20.0`, `dialogue_pct` `20.0–45.0`, `staccato_pct` `10.0–28.0` (Gamma tail `~11.0%–28.4%`), `avg_scene_words` `1200.0–3200.0`

  Compute the genre mean as the sum of sentence lengths divided by the
  number of token-bearing sentences in all included chapters. Compute the
  short share as 100 times the count with at most six words divided by the
  same denominator. The reference keeps its six-word limit even when the
  author chooses another limit for the pacing report. Dialogue share uses
  chapter word counts as weights. Mean scene length uses the scene count.
  A chapter ending uses the last sentence containing a counted word, so a
  following paragraph made of punctuation alone contributes no closing cue.

  Cross-checking Lixity's public-domain fixtures illustrates legitimate
  period and subgenre departures: Austen's *Pride and Prejudice* (1813, `en`)
  measures `asl = 20.44`, `dialogue_pct = 42.25%`, `staccato_pct = 14.33%`,
  `avg_scene_words = 1933.02` (chapter fallback); Fontane's *Effi Briest*
  (1895, `de`) measures `asl = 15.55`, `dialogue_pct = 55.15%`,
  `staccato_pct = 30.88%` (`asl_cv = 0.91`), `avg_scene_words = 2651.31`
  (chapter fallback). Both conversation-driven literary novels sit above the
  `literary` `dialogue_pct` upper bound (`40%`), demonstrating why corridors
  never act as quality grades.

  For corpus-specific baselines, `derive_empirical_corridor(observations, ...)`
  computes linear-interpolated empirical quantile bands (default IQR
  `[Q1, Q3]`, requiring `>= min_samples` finite observations and reporting
  `status: "insufficient_samples"` with `null` bounds below the floor), which
  can be evaluated via `evaluate_custom_corridor`. Both
  `evaluate_genre_corridor` and `evaluate_custom_corridor` set
  `non_prescriptive: true`, include `provenance`, and report each metric's
  `{observed, low, high, position, basis}` where `position` is `"below"`,
  `"within"`, `"above"`, or `"unavailable"`.
- **Paragraph inline evidence layers (`paragraph_evidence.py`):** each
  paragraph's `evidence[idx]["layers"]` includes four additional deterministic
  annotation layers:
  - `sticky` (`kind: "sentence"`): character spans (`{start, end, count: 1, words}`)
    for sentences with `words >= config.sticky_min_words` and
    `glue_pct >= config.sticky_glue_pct`; returns `status: "unavailable"`,
    `reason: "language_unavailable"` when the language lacks `function_words`.
  - `dialogue_tag` (`kind: "pattern"`): character spans (`{start, end, count: 1}`)
    for speech-attribution verbs adjacent to dialogue quotes; returns
    `status: "unavailable"`, `reason: "language_unavailable"` when the language
    has no dialogue tag verb list.
  - `echo` (`kind: "word"`): character spans (`{start, end, count: 1}`) for
    words of length `>= 4` repeated `>= 2` times in the same paragraph. The
    function-word list excludes matching words where the profile provides one.
  - `indirect_speech` (`kind: "pattern"`): character spans for language-specific
    language-profile cues for reported speech or thought outside detected quotations.
- **Deep dialogue analytics (`dialogue.py`):** `dialogue_report().to_dict()`
  adds:
  - `voice_separation`: compares Spoken Dialogue against Narrative Prose via
    `{available, dialogue_words, narrative_words, dialogue_asl, narrative_asl,
    asl_delta, dialogue_question_excl_pct, narrative_question_excl_pct,
    cosine_similarity, separation_label}` where `separation_label` is
    `"unavailable"` when `dialogue_words == 0` or `narrative_words == 0`,
    `"distinct"` when `cosine_similarity < 0.45` or (`asl_delta` is available
    with `|asl_delta| >= 6.0` and `cosine_similarity < 0.65`), `"moderate"`
    when `cosine_similarity < 0.72`, and `"blended"` otherwise (fixed heuristic
    cutoffs, not calibrated probabilities).
  - `adverbial_tags` (int), `adverbial_tag_pct` (float), and
    `adverbial_tag_available` (bool) at corpus level and per `chapters[]` entry,
    counting speech-attribution tags accompanied by manner adverbs. The
    per-language regex patterns and non-manner exclusion sets
    (`_MANNER_ADVERB_PATTERNS`, `_NON_MANNER_ADVERBS` in `dialogue.py`) are
    curated language-profile implementation details (`en`, `de`, `fr`, `es`,
    `it`, `pt`, `nl`; unavailable for `generic`).
- **Within-scene changes (`scenes.py`):** `scene_report()` keeps `asl_shift`
  and `dialogue_shift` (`float | null`) and the `scene_dynamic` wire values
  `"accelerating"`, `"decelerating"`, `"dialogue_surge"`, `"steady"`, and
  `"insufficient_length"`. The interface describes the measured changes in
  words per sentence and percentage points. See the
  [method cards](#scene-evidence-and-dramaturgical-rehearsal) for the minimum
  sample and the count fields that support the displayed comparisons. The
  scene report also includes `filter_per_1000` and `sensory_per_1000`. In
  `scene_report()`, a word-bearing scene unit with `sentences == 0` reports
  `features.asl = null` (with target position `"unavailable"` and exclusion from
  group baselines), while `CorpusMetrics.asl` and `ChapterMetrics.asl` retain
  their numeric `0.0` schema-2 sentinel. When `_include_draft_evidence=True`,
  `source_sha256` (`scene_source_sha256` in dossier drafts) hashes the scene's
  normalized prose projection (`scene.text`), not raw manuscript bytes. Corpus-level
  `pacing_plateaus` lists `[{start_id, end_id, scene_count, mean_asl, reason}]`
  where `reason` is `"low_exit_hooks"` (`>= 3` consecutive scenes with
  `exit_hook_score <= 1`; `mean_asl` is `null` if no scene in the plateau has a
  measured `features.asl`) or `"flat_pacing"` (`>= 3` `"steady"` scenes of
  `>= 120` words with ASL spread `<= 1.5`).
- **Implicit scene breaks & lexical cohesion drops (`scenes.py`):** `scene_report()`
  exposes top-level `implicit_breaks`: `[{chapter, scene, paragraph_index,
  cue_type, cohesion_similarity, snippet}]`, where `paragraph_index` is 1-based
  within the chapter's prose paragraphs (scanning adjacent paragraphs inside the
  same explicit scene), `cohesion_similarity` is the Jaccard similarity of
  lowercase non-function/non-stopword tokens (`>= 3` characters) across adjacent
  2-paragraph windows inside the scene, and `cue_type` is `"time"`, `"place"`,
  `"character"`, `"cohesion_drop"` (when both windows have `>= 10` content words
  and `cohesion_similarity <= 0.05`), or `+`-joined combinations (e.g.
  `"time+cohesion_drop"`). An implicit `"character"` cue compares disjoint sets
  of recurring capitalized tokens (appearing in `>= 2` paragraphs of the chapter
  outside `_NON_NAME_CAPS` and German article predecessors, or configured
  character names; disabled for unconfigured German prose) between the previous
  paragraph and the opening 60 characters of the current paragraph — it is a
  surface token heuristic, not NER or narrative POV. Descriptive shift markers
  relate to the distinct
  scene-segmentation task studied by [Zehe et al. (2021)](https://aclanthology.org/2021.eacl-main.276/)
  and [Zehe et al. (2025)](https://aclanthology.org/2025.naacl-long.500/).
- **Character review questions.** The character panel uses chapter numbers with
  measured name mentions, including configured aliases. It groups first mentions
  by chapter (at least two names), most new names first, and ranks consecutive
  mentions in chapters `a` and `b` by the positive gap `b - a - 1`. Ties use
  chapter order. The reader maps the same match spans to paragraphs only when
  their joined text equals the measured chapter prose and each match falls
  within one paragraph. Gap links use the last and first matching paragraphs
  on either side, with chapter links as a fallback. The agency question pairs
  the first two distinct matching paragraphs in manuscript order for figures
  with fully aligned chapters. No speaker or action is inferred. For similar spellings, it
  compares mentioned display names within the character profile length limit
  (100 code points), keeping distinct forms after case folding and NFC
  normalization. Names of at least three code points may differ by one insertion,
  deletion or substitution. For substitutions with the same omitted position
  and remaining string, each later name is paired with the first in report order.
  Each question shows up to five examples.
- **Character voice separation & interaction matrix (`dialogue.py`, `characters.py`):**
  `character_voice_profiles()` (and `presence_report()["character_voices"]`)
  computes `{min_turns: 3, narrator: {words, asl, question_excl_rate,
  function_word_share}, characters: [{name, status, turns, min_turns, words,
  dialogue_asl, question_excl_rate, function_word_share, narrator_asl_delta,
  narrator_question_excl_delta, narrator_function_word_delta}]}`. Rates and
  shares are percentages in `[0, 100]`, and deltas are `character - narrator`.
  Examine up to 50 characters before the turn and 60 after it, bounded
  by nearby turns, paragraphs and sentence punctuation. A speaker needs a
  supported reporting verb and name in context or an explicit name label
  before a colon. Skip conflicting assignments. Select a tag once per turn,
  preferring a following tag to a preceding one, then project its span to
  the paragraph. Below `min_turns = 3`, `status` is `"insufficient_turns"`
  with `null` metrics. Both `character_voice_profiles()`
  and `presence_report()` also expose `character_interactions`:
  `{pairs: [{a, b, turn_exchanges, co_chapters}], turn_dominance: [{name, turns,
  words, word_share, turn_share}]}`, where `turn_exchanges` counts adjacent
  attributed turns with different speakers (reset on unattributed turns and
  chapter boundaries) and `co_chapters` counts chapters where both characters
  are mentioned or speak. Motivated by character voice profiling in literary
  dialogue (Michel et al., EMNLP 2024).
- **Rhythm profile & sentence-length entropy (`pacing.py`):** `PacingReport` and
  `ChapterPacing` expose `rhythm_profile`: `{available, sentences, asl_cv,
  asl_iqr, length_entropy, normalized_entropy, bucket_shares}` with
  `bucket_shares: {short, medium, long}`. Short sentences have at most
  `short_sentence_max` words (default `6`). Medium sentences exceed that
  limit and have at most 20 words. Long sentences exceed both limits.
  `asl_cv = std / mean`,
  `asl_iqr = Q75 - Q25`, `length_entropy = -sum(p_b * log2(p_b))` in bits over
  non-empty buckets (max `log2(3) ≈ 1.585` bits), and
  `normalized_entropy = length_entropy / log2(3)`. When `sentences < 2`,
  `available: false` and all numeric metrics are `null`. Tracks sentence-length
  dispersion against narrative flattening (Li et al., 2026; CHR 2024/2025).
- **Indirect speech detection (`paragraph_evidence.py`, `dialogue.py`):**
  `paragraph_evidence.py` adds `layers["indirect_speech"]` (`kind: "pattern"`,
  `ParagraphCounts.indirect_speech`, `status: "available" | "unavailable"`,
  `reason: "language_unavailable"` for `generic`), and `DialogueReport` /
  `DialogueChapter` expose `indirect_speech`, `indirect_speech_per_1000`, and
  `indirect_speech_available`. Matches non-quoted reporting/reflection verbs
  followed by complementizers across all seven supported languages (`en`, `de`,
  `fr`, `es`, `it`, `pt`, `nl`) plus German third-person *Konjunktiv I* and
  reporting-verb-attributed *Konjunktiv II* speech forms (`_INDIRECT_SPEECH_PATTERNS`
  in `dialogue.py`, curated per-language implementation detail; GermAnProse,
  LaTeCH-CLfL 2026; CHR 2024/2025).
- **Enriched revision diff (`manuscript_editing.py`, `cli.py`, `mcp.py`):**
  `analyze_manuscript_snapshot()`, `ManuscriptStore.analyze_snapshot()`,
  `timeline()`, `delta()` (`schema_version: "lixity-timeline/1"`), and
  `compare_texts()` (`schema_version: "lixity-diff/1"`) include
  `length_entropy` (4 decimals), `sticky_pct` (2 decimals), and
  `indirect_speech_per_1000` (2 decimals) alongside `words`, `sentences`, `asl`,
  `asl_cv`, `dialogue_ratio`, `mattr`, `flags_count`, and `chapter_deltas`.
  Exposed via `lixity diff` and the read-only `revision_diff` MCP tool.
- **Opening discourse connectors & narrative-arc quarters (`dramaturgy.py`, `scenes.py`):**
  `classify_opening_connector()` inspects the first non-quoted narrative sentence
  of each scene (`sentence_spans[0]` not overlapping recognized `quote_spans`) across
  all seven curated languages (`de`, `en`, `fr`, `es`, `it`, `pt`, `nl`; returning
  `"unavailable"` for `"generic"` or empty units and `"direct"` for quotation-first
  openings). Clause-initial connectives classify each scene opening into
  `"causal_adversative"` (*because, therefore, but, yet, however, instead, despite,
  although* / *weil, deshalb, aber, doch, jedoch, trotzdem, stattdessen*, etc.),
  `"additive_temporal"` (*and then, then, next, later, afterwards, meanwhile, the
  next morning* / *und dann, dann, danach, später, unterdessen*, etc.), or `"direct"`.
  `summarize_transitions()` aggregates counts and detects `additive_runs` (`>= 3`
  consecutive `"additive_temporal"` openings). When at least 4 measurable scenes exist,
  `compute_story_arc()` partitions them into 4 contiguous word-balanced quarters
  (`q1..q4`), aggregating word-weighted `mean_asl`, `dialogue_pct`, `mean_exit_hook_score`,
  connector counts, dynamic turn counts (`accelerating`, `dialogue_surge`, `steady`),
  `plateau_scenes` (scenes in `pacing_plateaus` or `additive_runs`), and emitting up to 5
  non-prescriptive structured `arc_questions` (`plateau_run`, `additive_chain`,
  `mid_momentum_dip` when Q2/Q3 drops by `>= 0.5` closing-hook points below book edges with
  majority steady or plateau scenes, and `filter_heavy_scene` when `words >= 120` and
  `filter_per_1000 >= 15.0` exceeds `1.5 * sensory_per_1000`). Motivated by
  narrative-arc pacing curves (Boyd et al., *Science Advances* 2020) and discourse
  coherence frameworks.

### Scene evidence and dramaturgical rehearsal

The scene panel keeps measured text in manuscript order and identifies each
claim using the [evidence ladder](LOCALIZATION.md#evidence-levels-for-analysis-claims).
An explicit divider defines a scene unit. In its absence, the panel identifies
the chapter used as the unit. Counts use the configured word regex and the
shared quotation projection. The method cards below state how to reproduce
the two tracks and their details.

| Level and measure | Formula and scope | Guard and interpretation |
| --- | --- | --- |
| L0 · Quoted-word share | `100 × recognized quoted words / counted words` for the complete unit. The same token membership is used for `features.dialog_pct` and the block detail. | An empty denominator gives an unavailable share. Zero recognized words in a non-empty unit describes the output of the configured recognizer. The track has a fixed 0–100% scale. |
| L0 · Words per sentence | `counted sentence words / counted sentences`, the scene's `features.asl`. Both tracks follow manuscript order. | A zero sentence count in a word-bearing scene unit sets `features.asl` to `null` (target position `"unavailable"`, omitted from register baselines; `CorpusMetrics.asl` and `ChapterMetrics.asl` keep their numeric `0.0` schema-2 sentinel). The track uses a shared panel scale in words per sentence. The measurement describes text length. [Genette, Duration, pp. 86–88](https://utpdistribution.com/9780801410994/narrative-discourse/) |
| L1 · Within-scene change | Split the counted sentences at `floor(n / 2)` in manuscript order. Each half retains `words`, `sentences` and `quote_words` in `within_scene`. Changes are second minus first and are displayed to two decimal places in words per sentence (`asl_shift`) and percentage points (`dialogue_shift`). | A unit needs at least 120 words and two counted sentences. `within_scene_limits` reports the guard and the descriptive cutoffs for the compatibility class (2.5 words per sentence, 15 percentage points). The signed differences describe the two halves. Scene-level standard errors are separate from these descriptive half differences. |
| L2 · Quotation-block lengths | Count positive word lengths of the unioned recognized quotation ranges using the same word membership. `quote_blocks.short` counts lengths ≤ `short_max_words`, `long` counts lengths ≥ `long_min_words`, and `medium` counts lengths strictly between them. `words` totals the counted quoted words. | `quote_block_limits` reports the configured cutoffs, 12 and 80 words by default. `unresolved_ranges` counts unresolved ranges separately. Nested or overlapping recognized marks share a block. Any longer narrative or acoustic unit would need a separate annotation. [Genette, Duration, pp. 86–88](https://utpdistribution.com/9780801410994/narrative-discourse/) |
| L3 · Author intent | An authored card can place a question, delayed answer, turn, revelation or resolution against the text. The author supplies any voice note and effect hypothesis. The card sequence can be rehearsed independently of the measured text. | It is an explicit act of revision planning. **Who has the floor here?** is a reading question. The quote analysis supplies no speaker identity. [Bakhtin, Discourse in the Novel](https://utpress.utexas.edu/9780292715349/) |

Two units can each have 96 recognized quoted words among 192 counted words.
With the default cutoffs, twelve 8-word blocks and one 96-word block both
produce 50% quoted words. The block detail distinguishes them.

Reading in manuscript order and rehearsing a different disclosure order lets
authors revisit an interpretation with later information in mind. Experiments
on known outcomes and suspense motivate that design. These experiments and
Lixity's author-supplied hypotheses occupy different levels of the evidence
ladder. [Iser (1978)](https://www.press.jhu.edu/books/title/2456/act-reading) ·
[Gerrig (1989)](https://doi.org/10.1016/0749-596X%2889%2990001-6) ·
[Hoeken and van Vliet (2000)](https://research-portal.uu.nl/en/publications/suspense-curiosity-and-surprise-how-discourse-structure-influence/)

See [scene interpretation and external annotation studies](STABILITY.md#scene-evidence-and-author-intent).

## Manuscript evidence in dossier suggestions

The preview keeps the source and the reason for selection separately.
Character candidates come from configured names or capitalized names that
recur in separate paragraphs of a chapter. Place candidates come from a
configured list or a repeated capitalized expression near a spatial cue, with
at least one directional cue. The inferred place preview gives that
directional passage separately from the first counted name match. Scene
suggestions use explicit separators or the whole chapter and present the
measured opening and closing sentence. Implicit shift cues stay in scene
analysis.

Counts describe the matching rule. A name can refer to different people or
places, while a pronoun or description can refer to the same one. Literary
entity annotation and coreference are separate tasks. The current dossier
generator records the name evidence so authors can resolve such cases in
context. The cited datasets cover English literary text.
[Literary entities](https://aclanthology.org/N19-1220/) ·
[Coreference in English literature](https://aclanthology.org/2020.lrec-1.6/)

For examples and adjustable inference and report settings, see the
[manuscript dossier workflow](research/USAGE.md#manuscript-driven-dossier-drafts).

## Author-classified quotations

Within a paragraph, chapter or manuscript, sum the existing quotation word
counts for spans assigned to each category. Divide by the prose word count
in the same scope and multiply by 100. A zero denominator has no percentage.
Review includes non-overlapping italic title candidates with a work cue.
Unreviewed words equal marked words plus these italic words minus assigned counts,
including explicit unclear decisions. Suggestions contribute no assignments.
The original quotation share includes only scanner matches. Its overview
denominator covers all counted prose. Review and reader trends both use
profiled chapter paragraphs. A bare title before chapter one can therefore
affect the overview alone.

## Literary traces

The revision view recomputes both full texts with the current language and
project settings. Differences are current minus earlier, before display
rounding. Each bar width is its value divided by the greater value in its
pair, with zero width for two zeros. The measures reuse corpus word count,
mean sentence length, short-sentence percentage, filter and sensory hits per
thousand words, MATTR and sentence-start entropy in bits.

Revision details reuse editor chapter matching and compare explicit scene
positions only for equal scene counts. Words and sentences use the current
language profile on each body. Mean length divides words by nonempty sentence
count. Short share is 100 times the proportion at or below the configured
word threshold. Missing denominators leave gaps. SequenceMatcher groups
non-equal runs of projected prose paragraphs within matched chapters.
Each run shows one-based paragraph ranges and token totals on both sides.

Chapter short share is 100 times the sum of reader short-sentence counts
divided by the sum of reader sentence counts. Scene bars use the scene report.
Zero denominators leave gaps. Mean length bars use the highest displayed mean
as their scale. Short shares use 100 percent.

### Comparing two chapter ranges

Choose two non-overlapping, inclusive ranges in either order. For each
range pool the underlying reader counts before dividing. Mean sentence
length is total sentence words divided by total sentences. The short share
uses the project word limit and includes every counted sentence. Changes
are comparison minus reference, in words per sentence or percentage points.

Filter both ranges by the same author-declared viewpoint or register
before pooling. For a viewpoint shared with another character, choose
either the chapters with only that declaration or every chapter containing
it. Mixed and undeclared chapters are separate choices.
The name of a character in the prose does not supply a declaration.
These comparisons leave the whole-manuscript reference for style scores intact.

The quotation filter partitions mapped sentences into four groups using
the existing sentence evidence. A sentence can fall inside a recognized
quotation, outside quotations, across a boundary or in text with an
unclear boundary. A boundary-crossing sentence stays whole. In each group use only its
sentences for all numerators, denominators and samples. Sentences that
cannot be mapped still contribute to the unfiltered rhythm totals.

Additional cues use sentences that map back to reader text. For each
cue, divide the number of matching sentences by the number of mapped
sentences in the range and multiply by 100. Show coverage when some
sentences could not be located. A missing denominator leaves the comparison
unavailable. The same sentence can contribute once to each separate cue.

German and English use `context/6` for lexical checks and `context/7`
with an explicitly selected local grammar model. Both check these patterns. These are reading cues. A match does not establish a syntactic
analysis or the intent of a speaker.

| Cue | Evidence and limits |
| --- | --- |
| Possible unmarked speech | In German and English with default quotation settings, look outside quotations for a listed speech verb with a pronoun or capitalized word, in either order. Look for a colon followed by an uppercase opening, or a preceding utterance ending in a comma, dash, question mark or exclamation mark. The tag can also interrupt an utterance between commas. A two-word tag directly after a question or exclamation in the same paragraph can supply evidence for the preceding sentence. Count that sentence once and keep the original sentence denominator. |
| Possible fragment | A sentence of 2–16 counted words opens with a listed form, optionally after punctuation and up to three particles. Look for a phrase with no detected predicate in its main group. Check verb evidence, pronouns, modal forms and local word endings. A trailing relative clause can have its own verb. A second detected predicate can indicate that the main clause resumes. One-word utterances are excluded, including genuine ellipses. |
| Self-correction | An explicit reformulation such as “or rather”, or a context-dependent marker. For example, an isolated “no” or “nein” needs surrounding text and punctuation on both sides. Repeated denials are excluded. “I mean” can follow a break, precede punctuation or signal a contrast such as “the other”. |
| Explanation | Explicit reason, consequence, purpose or clarifying restatement. Check ambiguous forms in context. For example, “denn” needs a clause boundary and “since” needs a plausible following subject without certain temporal or perfect cues to its left. |

For a comma-delimited relative clause, check the text before and after
the insertion for predicates. A remaining prepositional phrase can
continue a fragment. A detected main predicate rules it out.
For explanation cues, exclude some prepositional uses of “darum”,
demonstrative “so that” before a copula or modal, and fronted “since”
with a following main clause showing selected perfect forms.

In English, “so as” needs a following “to” or “not to” and a word
beginning with a letter. After a clause break, causal “for” can introduce
a negative subject with “not a”, “not an” or “not one”, one or two words,
an optional short “of” group and a listed auxiliary or modal. These checks
operate within the following 96 characters. Neither confirms the function
of a clause. See [checks on annotated prose](STABILITY.md#checks-on-annotated-prose).

For fragment checks, use the language profile's original verb patterns even
when the author customizes the tense markers. With an explicit local grammar
model, consider the verb groups before filtering for tense, mood or quotation
scope. A verb chain counts as one group. Ignore groups with no detected
finite verb (`missing_finite`) and groups wholly inside a relative clause.
For the latter, follow each component's dependency path to a relative
clause attachment (`rc`, `relcl` or `acl:relcl`). This includes predicates
nested within the relative. A remaining predicate rules out a fragment
candidate. For example, “The train which he
saw went past.” has evidence of both “saw” and “went”. The shorter “The
train that he saw.” can still be a fragment candidate.

The model can also identify a self-contained modified noun phrase in the
same 2–16 word range when the listed opening or word endings do not match.
It requires a common noun as the root, with preceding direct dependents
such as determiners, adjectives or numerals and no other words in the
utterance. This route marks the noun, as in “The last **trains**.”
Reuse of the same model's paragraph analysis within a request is bounded.
Quotation scope is evaluated for each occurrence.

For correction and explanation cues, inspect at most 96 characters on
either side within the sentence. Use the project's quotation ranges to
skip an isolated quoted expression, including custom delimiters,
and common mentions such as “the word because”. A whole quoted sentence
can still contain a cue. The distinction between
[ellipses and other utterances](https://grammis.ids-mannheim.de/sgt/2257)
and the [causal use of since](https://dictionary.cambridge.org/grammar/british-grammar/as-because-or-since)
illustrate why a word count or connective alone can mislead.

For a marked restart, also consider the immediately preceding mapped
sentence, up to 96 code points. Require one quotation turn within a
paragraph, or unquoted prose in the same paragraph or across one blank
line. A question in the earlier sentence, a chapter break, a scene
separator or an unclear quotation boundary blocks the link.
“I wanted to go. No, I had to go.” illustrates the parallel construction.
Require the same eligible pronoun, a modal or auxiliary frame, a lexical
complement and one changed word at the same position. Compare English
contracted negatives in expanded form and allow a marked infinitive after
selected verbs corresponding to a bare infinitive after a modal.
An explicit retraction can have a different structure. For example,
“That's not quite right.” requires preceding context. Count only the
sentence with the cue. A displayed previous sentence provides context
and leaves the numerator and denominator unchanged.

French, Spanish, Italian, Portuguese and Dutch use `literal/1`. A possible
fragment is a single alphabetic word ending with a full stop or two to
four words starting with a listed form. The other cues require a listed
expression. The generic profile supplies no cues.

The interface shows the active expressions for the manuscript language.
Match them case-insensitively at Unicode word boundaries in NFC text
with whitespace between phrase words. Highlight the first qualifying
expression and link the original
sentence using its displayed code-point offsets. Keep up to three examples
per chapter at evenly spaced positions including the ends. For each range
show up to three from that ordered sample, taking the first, middle and
last when there are more. Sampling never changes the calculation.

### Blind passage review

The evaluation unit is one passage and one question. At least one cue
in the passage counts as a positive prediction. An unexpected sentence
count or incomplete mapping stays out of the confusion matrix. Separately
report uncertain and conflicting ratings. Only unanimous yes or no answers
enter the comparison with the engine. A selected span records evidence
for the reviewer and does not change passage-level scoring.

Each pair of readers contributes its own number of jointly binary answers
\(n\). For \(n>0\), observed agreement \(p_o\) is the fraction with equal
answers. Let \(a\) and \(b\) denote those readers' respective yes fractions
on the same items. Expected agreement is \(p_e=ab+(1-a)(1-b)\).
Cohen's \(\kappa=(p_o-p_e)/(1-p_e)\) is unavailable for \(p_e=1\).
With no comparable answers both agreement measures are unavailable.
Read the number of exclusions alongside each coefficient.

### Recurring language

Automatic traces use the motif report's NFC chapter prose, language word
pattern and lowercase forms. With one capture, the captured word supplies
the form and offsets. Bare link destinations, inline code and images never
supply tokens. Display offsets refer to the unchanged reader paragraph. Words
outside stop and function lists are motif candidates. Adjacent pairs need
at least one such word. A frame needs two such endpoints and at least two
distinct intervening forms of one to three tokens. Compare the lowercase
token sequences in the slot, so spaces and case do not create a distinct
form. Only whitespace may separate the tokens. Count
overlapping matches within each displayed paragraph. Keep cross-chapter
candidates, preferring chapter coverage, then frequency, then earlier onset.
Ending candidates require a final-chapter occurrence and prefer later last
paragraphs, fewer matching chapters and earlier onset. Each automatic list
retains up to 100 groups per kind. Project terms search the visible
paragraph prose, including link labels. The matcher keeps the original
Unicode spelling for ambiguity checks and only anchors contiguous matches
in the displayed paragraph. Configured motif expressions run on whole
chapters. An expression can
span paragraphs or match a block quotation. Such matches count even when
they lack an exact, contiguous reader span. Unmapped matches have no saved
passage action. In literary review, an expression and a project term with the same name share
one group. Count each distinct paragraph, start and end combination once.
Keep the term's dossier and declared search forms.

Marker groups combine layer, lowercase form and containment within a marked
quotation span. Up to 12 occurrences per group are sampled at evenly spaced
indices including both ends. Literal variant searches match case-insensitive
substrings, longer alternatives first, with one example per matching paragraph
before sampling. Heights on the recurrence strip indicate relative frequency
within a group. Arcs join successive sampled chapters in reading order.

For indexed motifs and ending echoes, take the nearest six full word tokens
on each side of each sampled span within the paragraph. Remove function
words, stop words and nonalphabetic tokens. Show the five most frequent
remaining lowercase forms per sampled chapter in first-seen tie order.
Overlapping windows can count a token twice. Review counts group sampled
occurrences by saved status within one selected result.

Within each matched chapter, connect explicit scene numbers through exact
projected paragraphs that occur in one scene per version. Report changed
one-to-one positions, one-to-many splits and many-to-one merges. Omit
ambiguous many-to-many components. Recompute the same rhythm measures on
each side in scene order with blank lines separating grouped bodies.
