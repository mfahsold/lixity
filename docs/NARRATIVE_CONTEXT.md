# Narrative time, speech, recollection and thought

Evidence review and implementation options, 14 December 2026.
The [offline audit](STABILITY.md#narrative-context-audit) measures the lexical
pipeline at `c43727cd`. The [bounds](METHODS.md#quotation-membership-bounds)
are experimental. The application still uses its existing review policy.

## What can a deterministic reader establish?

Consider *She stopped at the door. Tomorrow she would be free.* The past
form of *stopped* is observable. *Tomorrow* requires a reference day. The
second sentence could convey her expectation, a narrator's forecast or
both. Without more context, a single correct speaker and date cannot be
recovered from those tokens.

**Start by explaining where the counted forms occur.** Keep a passage
selectable even if all its cues are inside quotation marks. In particular,
a sustained change within one character's speech may be exactly what the
author wants to check. Leave the existing review queue intact while testing
how much context helps readers.

Keep the following questions independent. Several answers can apply to the
same words.

| Question | Observable evidence | What remains open |
| --- | --- | --- |
| Which form was counted? | Lexical span or selected finite group, tense bucket, available mood and aspect | A perfect can have a present auxiliary. The event's place in the story needs a reference point. |
| Where is the span? | Inside, outside, crossing or uncertain at a recognized quotation boundary | Quotation marks can enclose a term, a letter or a thought. Unquoted text can present speech. |
| How is discourse presented? | Delimiters, reporting frame, complementizer, explicit attribution | Direct, indirect, free indirect and summarized presentation can overlap or alternate. |
| Whose words or thoughts? | A local name, reporting predicate or explicit source | The speaker, thinker, writer and narrator may differ. The source may be unknown. |
| What time is in view? | Relative expression, dated event, temporal connective, reference to an earlier scene | An earlier event need not start a flashback. The order of telling can differ from event order. |
| Is someone remembering? | A memory predicate, its polarity, experiencer and complement if recoverable | Remembering a fact or a future obligation need not re-enact a past scene. |

This distinction also separates **narrating time**, **story time** and the
time a reader spends reading. A paragraph's tense distribution estimates
none of their durations.

## Research that changes the design

This is a targeted review of primary papers, annotation guidelines and
corpus descriptions through December 2026. Selection focused on written
narrative, directly relevant linguistic analyses and reproducible evaluation
units. It is not a systematic review. Model comparisons below identify
difficult distinctions. The studies do not calibrate Lixity's thresholds.

### Time and recollection

- [Basseler and Birke (2022), pp. 218–221](https://doi.org/10.1515/jlt-2022-2023)
  distinguish the representation of remembering from the ordering of
  narrated events. [Kearns (2020)](https://aclanthology.org/2020.nuse-1.9/)
  annotates temporal disruptions separately from stream of consciousness,
  free indirect discourse and changes of narrative level.
  [Heyns and Van Zaanen (2024), §2](https://aclanthology.org/2024.wnu-1.9.pdf#page=2)
  distinguish an embedded retrospective account from a shift that replaces
  the current scene. Record the act of remembering, the remembered material
  and a possible return to the prior scene as separate spans.
- [Van der Klis, Le Bruyn and de Swart (2022)](https://doi.org/10.1017/S0022226721000244)
  show how perfect and past forms compete in a French novel and translations
  into Italian, German, Dutch, European Spanish, British English and Greek.
  Portuguese was outside that comparison. For European Portuguese,
  [Oliveira and Leal](https://ojs.letras.up.pt/index.php/EL/article/view/2722)
  discuss the often iterative interpretation of the compound perfect.
  Preserve the surface construction when testing equivalent passages.
  A shared event relation can have different morphology in each language.
- [Silvano et al. (2026), Fables-DTR](https://aclanthology.org/2026.lrec-1.145/)
  link discourse relations with temporal relations and event attributes
  in 15 fables in three languages. The [local comparison](STABILITY.md#a-separate-narrative-check)
  used only the available curated Portuguese annotations. Event overlap
  gives no reference labels for memories, flashback boundaries or useful
  editing decisions. [Strötgen and Gertz (2012)](https://aclanthology.org/L12-1219/)
  motivate domain-specific temporal normalization. Keep *yesterday* relative
  when its anchor is unknown. A document timestamp is unsafe in fiction.

### Speech, thought and writing

- [Brunner et al. (2020), §§4.1–4.2 and Table 3](https://aclanthology.org/2020.lrec-1.100.pdf#page=5)
  separate form and medium. On 834 German samples, human token-level
  Fleiss' κ for presentation type was 0.92 for direct, 0.73 for indirect
  and 0.49 for reported presentation. Rare free indirect cases lacked
  a representative separate score. [GermAnProse (Hatzel et al., 2026)](https://aclanthology.org/2026.latechclfl-1.25/)
  links mentions, speech and character agency across four German short texts.
  Both resources have narrower coverage than contemporary multilingual fiction.
- [Di Polo, Ocal and Finlayson (2026), Tables 2–3](https://aclanthology.org/2026.codi-1.3.pdf#page=6)
  evaluate English clauses in five categories. Fine-tuned BERT scored
  0.880 micro-F1 overall and 0.603 F1 on indirect speech and writing.
  Free indirect forms were pooled into indirect categories. This does
  not measure finding clause boundaries or identifying free indirect
  thought on its own. Score each operation separately.
- [Ikeo, Shigematsu and Nakao (2024)](https://benjamins.com/catalog/lal.43)
  compare thought presentation across present- and past-tense fiction.
  [Ikeo (2026), Table 1](https://doi.org/10.1515/jls-2026-3004)
  finds 181 of 412 occurrences of *you* in thought in one present-tense
  novel. [Sæbø (2025)](https://edoc.hu-berlin.de/items/148f743c-ad94-4dc3-a637-20b05599f746)
  discusses self-address, vocatives and imperatives in interior monologue.
  In *Keep going, Lou!* the vocative leaves open whether Lou is addressing
  herself or someone is speaking to her. A single tagged thought cannot establish
  the extent of an interior monologue.
- [Charnavel (2025)](https://doi.org/10.1007/s10988-025-09441-z)
  argues that even temporal and spatial expressions in free indirect
  discourse may refer back or use the speaker's perspective. Keep multiple
  readings available when person, tense and deixis point in different
  directions. An unframed question alone warrants no attribution.

### How the seven language profiles differ

The patterns in the middle column are starting points for controlled
experiments. They deliberately do not define sufficient conditions.

| Profile | Contrast to test | Evidence and consequence |
| --- | --- | --- |
| German | *Sie sagte, er sei hier.* / *Es sei denn …* / *Sie erinnerte sich daran, dass …* | In [REDEWIEDERGABE](https://aclanthology.org/2020.lrec-1.100/), form and medium can diverge. Test verb-final complements, reported subjunctives and reflexive memory predicates. An isolated *sei* cannot identify a speaker. |
| English | *She said he was there.* / *She thought he was there.* / *She remembered to call.* | The [English clause study](https://aclanthology.org/2026.codi-1.3/) shows the difficulty of indirect forms. Test omitted *that*, tense backshift, contractions, and remembering to act versus remembering an event. |
| Spanish | *—Voy —dijo— mañana.* / *Llegó —tarde— en tren.* / *Se acordó de que …* | [Henny-Krahmer, §§391–406](https://side17.i-d-e.de/ch3.html) includes direct thought in direct presentation. [CEILE](https://journals.bilpubgroup.com/index.php/fls/article/view/6630) describes overlapping deictic perspectives. Test turn-initial dashes separately from parentheticals and allow an omitted subject. |
| French | *« Je pars », dit-elle.* / *Elle pensa qu’il partirait.* / *Elle se souvint de …* | [Durandard et al. (2023), Table 2](https://aclanthology.org/2023.acl-long.393.pdf#page=7) report regex token F1 of 90 versus 47 on clean versus noisy texts, and strict sequence F1 of 45 versus 5.5 on the same 0–100 scale. Test incises, apostrophes, elision, spaces and broken typography at span level. |
| Italian | *Disse che sarebbe partita.* / *Domani sarebbe partita!* / *Si ricordò di …* | [Ciotti, Corradino and Argenzio (2026), pp. 8–13](https://umanisticadigitale.unibo.it/article/download/25846/22340/118023#page=8) used 1,000 balanced three-sentence blocks from 34 novels. In the few-shot condition, three commercial models reached Cohen’s κ of 0.556–0.570 against expert labels. Block presence leaves precise boundaries open. Keep future-in-the-past separate from recollection. |
| Dutch | *‘Ik ga,’ zei ze.* / *Ze dacht dat …* / *’s Morgens …* | [Van Cranenburgh and Van Den Berg (2023)](https://aclanthology.org/2023.latechclfl-1.6/) studied 3,056 quotes across 42 novel fragments. Implicit speakers accounted for 57% versus 32% in the contemporary and classic test material. Keep speaker unknown when needed and test elision separately from single quotes. |
| Portuguese | *— Vou — disse.* / *Lembrou-se de que …* / *Tenho voltado lá.* | [Bick (2023), Tables 1–2](https://aclanthology.org/2023.nodalida-cgmta.1.pdf#page=7) reports quote F1 of 98.9 and speaker F1 of 92.0 on part of one historical novel with a full Constraint Grammar analysis. Test clitic position, omitted subjects and iterative readings separately for European and Brazilian usage. |

These are different tasks, populations and scoring units. Human agreement,
model agreement and F1 have different denominators. They cannot be ranked
as a league table of languages.

## What the current implementation can reuse

The [controlled contrasts and two novels](STABILITY.md#narrative-context-audit)
isolate four different sources of disagreement.

1. **The same counts can yield different priorities.** With three present
   and three past cues, putting only the past cues in quotes changes the
   default English level from 2 to 1. The other six stay at 2.
   In `style_profile.py`, `_english_sequence` and `_english_priority` check
   support outside quotations and discount some embedded clauses. The
   [English rule](METHODS.md#english-tense-evidence-and-reader-priority)
   depends on English clause markers. Translating its word list would miss
   unmarked complements, verb order, clitics and inflection.
2. **Evidence boundaries differ.** `quotation_projection.project_quotations`
   uses the prose blocks from `markdown_parser` and the shared
   `quotation.scan_quotations` rules. Its regions stop at scene and chapter
   breaks. A raw tense switch can cross a scene break within one chapter.
   The optional `grammatical_tense.grammatical_observation` checks each
   component of a verb group. All components inside imply quotation, any
   remaining intersection with a known or unclear range implies unresolved.
   The rest qualify for `tense_scope=narration`. That name denotes a
   selection rule. It cannot establish a narrative voice.
3. **A reporting pattern loses information.** `dialogue.py` groups speech
   and thought together in `find_indirect_speech_spans`. The reader excludes
   recognized and unclear quote ranges. A match such as *dachte, dass*
   covers the introductory words. It gives no end for the thought.
   `find_dialogue_tag_spans` is separate. `_attribute_turn_speaker` looks
   for a unique configured character within up to 60 adjacent characters,
   after the turn first, bounded by the paragraph and other turns. This
   cannot resolve pronouns. Filter words and scene hooks supply no
   independent evidence that a memory is being narrated.
4. **A single construction can determine the outcome.** Add *She has
   arrived* to nine present and two past cues. The English matcher counts
   the group once as past. Three out of twelve is exactly 25%, so the
   paragraph reaches the review cut. The German, Spanish, French, Italian
   and Dutch examples behave the same way. In *Ela tem chegado cedo* only
   *tem* counts, as present. The lexical auxiliary tables in
   `lexical_context.py` have no Portuguese perfect pair. This is a
   difference in implementation. The Portuguese example also allows
   repeated arrivals. Compare the forms without assuming equivalent event
   descriptions. Preserve the auxiliary, construction and assigned
   bucket separately so a reader can see why a single cue matters.

## Proposed deterministic procedure

This design can run offline with the standard library. The audit implements
the quotation partition and the count bounds only. The remaining operations
are proposals for testing.

1. **Preserve coordinates.** Use the resolved profile and the existing
   projection onto `counting_inline_text`. Keep half-open Unicode code point
   ranges, chapter, region, paragraph and original cue identity. Match
   normalized forms through a map to the original offsets. Keep nested
   quotation spans for inspection. Use their union for counting. Reuse
   `ReaderEvidenceSource` from `ParagraphProfiler.profile_blocks` for lexical
   evidence and retain the component rule for grammatical evidence. Respect
   custom patterns. Report an unavailable requested model explicitly.
2. **Partition each cue once.** Use `quotation_context` and retain the
   reason for uncertainty, distinguishing a crossing span from an
   unresolved delimiter. Check that the three subtotals reconstruct each
   raw count. Apply the [bounds](METHODS.md#quotation-membership-bounds)
   before testing any discourse interpretation. In the 3 + 3 example,
   the complete quote leaves 3 + 0 outside. Removing its closing mark
   leaves three uncertain past cues. The outside result becomes unknown.
3. **Keep the reporting frame separate from its content.** Give each
   profile versioned patterns for inflected predicates, possible particles,
   complementizers, inversion and negation. Keep spans and rule identifiers.
   Within a rule family prefer the longest match at the same start, then
   stable rule ID. Merge identical evidence, retaining all reasons. Keep
   conflicting readings across families. Record speech, thought, writing
   and recollection as possible readings. Record quoted frames at their
   own nesting depth. Bound the search at the sentence and region ends.
   Only mark content when local delimiters or an available parse support
   both endpoints. Otherwise expose the frame alone.
4. **Anchor time locally.** Keep temporal expression, event, reference
   event and relation (earlier, simultaneous, later or unknown) distinct.
   Enter a separate reference frame for a quotation. Do not silently use
   the narrator's calendar inside it. *She didn't remember the trip* and
   *If she remembered to call* need polarity and modality. Neither licenses
   a remembered scene. *Years earlier the door opened* can move backwards
   without a tense change. *She said he was ill* can describe illness
   simultaneous with the saying. In *Why now?* leave time and voice open.
5. **Compare like contexts.** Preserve the raw adjacent switch. For a
   separate comparison check the same region and compatible frames first.
   At a scene break report a boundary. With a missing or competing frame
   report insufficient evidence. Never join across an unresolved turn.
   Test the first eligible cues of successive sentences and their actual
   order within each frame. Keep the hypotheses of a flashback, free
   indirect discourse or inner monologue open for the reader.

### Reader and review decisions

In paragraph details, retain the two raw totals and the existing priority
reason. Under **Counts and comparison**, offer the inside, outside and
uncertain counts for each tense. Label them as positions relative to
recognized quotation marks or dashes. Let the reader open each cue,
inspect the reporting words and compare the adjacent sentences. A missing
closing mark should lead directly to its opener. A scene boundary should
explain why the adjacent comparison stops. Keep the original cue list
reachable even when the outside counts alone cannot meet the threshold.

The present `paragraph_evidence.py` quotation annotations for other layers
do not automatically reach lexical tense spans. Extend the same source
mapping via `view.source_span`. In `analysis-evidence.js`, `tenseEvidence`
currently passes the matched text and index to `manuscript-reader.js`.
Carry the verified context alongside it and use the existing `revealTense`
range check. On a stale or unmappable span, show the reason and withhold
navigation. Test keyboard, narrow screens and repeated identical words.
Keep research actions opt-in. No excerpt needs to leave the machine.

Version any changed evidence contract and include the rule set, profile,
scope and relevant context in the comparison identity. Recheck affected
saved decisions only if their basis changes. The audit writes no decisions.

## How to measure whether this helps

- Split by work and author, keeping editions and translations together.
  Include original works in each language, multiple periods, regional
  variants, first- and third-person, present and past narration, letters,
  dialogue-heavy scenes, internal speech and damaged typography. Keep
  constructed minimal pairs separate from estimates on naturally sampled prose.
- Have two readers independently mark spans, form, medium, source, temporal
  anchor and transitions, allowing unresolved and overlapping readings.
  Report agreement before adjudication, prevalence and disagreements.
  Use κ for fixed categorical units and exact and token overlap for spans.
  Preserve genuinely unresolved cases after adjudication.
- Report precision, recall and F1 for exact spans and separately for tokens.
  Score role and time relations on supplied boundaries and end to end.
  Publish support, confusion counts, coverage (decided / eligible) and
  error among decided cases by profile and stratum. Show missing denominators
  as unavailable. Estimate uncertainty by resampling whole works only with
  enough independent books. A pooled score can hide a failing profile.
- Compare raw counts, quotation bounds, typed frames and temporal anchors
  on the same passages. Include unflagged controls. Ask authors separately
  which transitions they wanted to inspect. Measure useful cues found,
  missed within-turn changes, time to reach the source and review load.
  Until those outcomes exist, the evidence supports showing context.
  It does not justify automatically lowering review priority.
