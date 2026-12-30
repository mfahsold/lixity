"""Read-only chapter, revision and recurrence evidence for the local reader."""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any, TypeVar

from . import _json
from .analyzer import CorpusAnalyzer
from .characters import pov_chapters_map, resolve_character_settings
from .config import read_explicit_project_config
from .grammatical_tense import reuse_paragraph_syntax
from .io import FileUtils
from .language import CUE_WORD_RE, ResolvedLanguage, compile_word_pattern
from .manuscript_editing import ManuscriptStore
from .markdown_parser import reuse_chapter_spans
from .models import ChapterMetrics, CorpusConfig, CorpusMetrics
from .motifs import ReaderMotifs, reader_motifs
from .paragraph_evidence import EvidenceSpan, LayerEvidence, ParagraphEvidence
from .pipeline import profile_document, resolve_document_config
from .range_cues import RangeCues
from .registers import resolve_chapter_registers
from .research.repository import ResearchConflictError
from .revision_passages import revision_passages
from .scenes import scene_report
from .style_fingerprint import FingerprintThresholds
from .style_profile import ChapterProfile, ParagraphProfile
from .terms import derive_manuscript_term_occurrences, parse_terms
from .trace_reviews import (
    ApprovalChoice,
    Choice,
    Decision,
    Discard,
    SavedScopeMatcher,
    discard_outdated_choice,
    review_data,
    save_verified_choice,
)
from .unmarked_speech import speech_tag

# Presentation bounds, independent of the language profile's counting rules.
MAX_GAP_WORDS = 3
CONTEXT_RADIUS = 6
CONTEXT_TERMS = 5
MAX_GROUPS = 100
MAX_EXAMPLES = 12
METRICS = ("tokens", "asl", "staccato_pct", "filter_density", "sensory_density", "mattr", "start_entropy")
MARKER_KINDS = ("filter", "sensory", "modal")
Hit = tuple[int, int, int]
Index = dict[str, list[Hit]]
_Example = TypeVar("_Example")

def _metrics(metrics: CorpusMetrics) -> dict[str, Any]:
    return {key: getattr(metrics, key) for key in METRICS}


def _sample(hits: list[_Example], limit: int = MAX_EXAMPLES) -> list[_Example]:
    if len(hits) <= limit:
        return hits
    return [hits[round(i * (len(hits) - 1) / (limit - 1))] for i in range(limit)]


def _group(name: str, hits: list[Hit], paragraphs: list[ParagraphProfile]) -> dict[str, Any]:
    counts = Counter(paragraphs[i].chapter_num for i, _, _ in hits)
    return {"name": name, "count": len(hits), "chapters": counts, "hits": _sample(hits)}


def _repeated_frames(
    candidates: dict[tuple[str, str, bool], list[tuple[int, int, int]]],
    paragraphs: list[ParagraphProfile], index: ReaderMotifs,
) -> Index:
    """Resolve word indices to display spans only for frames shared across chapters."""
    frames: Index = {}
    for (left, right, variable), positions in candidates.items():
        if paragraphs[positions[0][0]].chapter_num == paragraphs[positions[-1][0]].chapter_num:
            continue
        if variable:
            fills = (tuple(t[2] for t in index.tokens[i][a+1:b]) for i, a, b in positions)
            first = next(fills)
            if all(fill == first for fill in fills):
                continue
        name = left + (" … " if variable else " ") + right
        frames[name] = [(i, index.tokens[i][a][0], index.tokens[i][b][1]) for i, a, b in positions]
    return frames


def _lexical(paragraphs: list[ParagraphProfile], language: ResolvedLanguage,
             index: ReaderMotifs) -> tuple[Index, Index]:
    """Collect content words and repeated frames without crossing punctuation."""
    stop = language.function_words | language.stopwords
    motifs: Index = defaultdict(list)
    candidates: dict[tuple[str, str, bool], list[tuple[int, int, int]]] = defaultdict(list)
    for i, paragraph in enumerate(paragraphs):
        text = paragraph.text
        tokens = index.tokens[i]
        for j, token in enumerate(tokens):
            key = token[2]
            if key not in stop and key.isalpha():
                motifs[key].append((i, token[0], token[1]))
            if j < 1 or not text[tokens[j-1][1]:token[0]].isspace():
                continue
            first = tokens[j-1][2]
            if first not in stop or key not in stop:
                candidates[first, key, False].append((i, j-1, j))
            if key in stop:
                continue
            for distance in range(2, min(j, MAX_GAP_WORDS + 1) + 1):
                start = j - distance
                if not text[tokens[start][1]:tokens[start + 1][0]].isspace():
                    break
                left = tokens[start][2]
                if left not in stop:
                    candidates[left, key, True].append((i, start, j))
    return _repeated_frames(candidates, paragraphs, index), motifs


def _returns(index: Index, paragraphs: list[ParagraphProfile], *, ending: bool = False) -> list[dict[str, Any]]:
    if not paragraphs:
        return []
    last = paragraphs[-1].chapter_num
    ranked = []
    for name, hits in index.items():
        first_ch = paragraphs[hits[0][0]].chapter_num
        last_ch = paragraphs[hits[-1][0]].chapter_num
        if first_ch == last_ch or (ending and last_ch != last):
            continue
        # Prefer specific echoes at the end and widely distributed frames elsewhere.
        breadth = len({paragraphs[i].chapter_num for i, _, _ in hits})
        rank = (hits[-1][0], -breadth, -first_ch) if ending else (breadth, len(hits), -first_ch)
        ranked.append((rank, name))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [_group(name, index[name], paragraphs) for _, name in ranked[:MAX_GROUPS]]


def _contexts(groups: list[dict[str, Any]], paragraphs: list[ParagraphProfile],
              language: ResolvedLanguage, index: ReaderMotifs) -> None:
    """Compare local vocabulary at the sampled positions in each chapter."""
    stop = language.function_words | language.stopwords
    for group in groups:
        nearby: dict[int, Counter[str]] = defaultdict(Counter)
        for i, a, b in group["hits"]:
            p = paragraphs[i]
            tokens = index.tokens[i]
            before = [w for _, end, w in tokens if end <= a][-CONTEXT_RADIUS:]
            after = [w for start, _, w in tokens if start >= b][:CONTEXT_RADIUS]
            nearby[p.chapter_num].update(w for w in before + after if w.isalpha() and w not in stop)
        group["nearby"] = {n: counts.most_common(CONTEXT_TERMS) for n, counts in nearby.items()}


def _configured(store: ManuscriptStore, index: ReaderMotifs, paragraphs: list[ParagraphProfile],
                digest: str) -> list[dict[str, Any]]:
    terms = parse_terms(store.project_config.get("terms"))
    configured_hits: Index = defaultdict(list)
    if terms:
        report = derive_manuscript_term_occurrences(
            paragraphs, terms, source_path=store.source.relative_to(store.root).as_posix(), source_sha256=digest)
        for hit in report["occurrences"]:
            configured_hits[hit["term"]].append((hit["paragraph_index"], hit["start"], hit["end"]))
    for name, hits in index.matches.items():
        configured_hits[name] = sorted(set(configured_hits[name]).union(hits))
    for name in index.unmapped:
        configured_hits.setdefault(name, [])

    forms_by_term = {name: [*profile.aliases, *(alt.term for alt in profile.scoped_alternatives)]
                     for name, profile in terms.items()}
    owners: dict[str, set[str]] = defaultdict(set)
    for name, forms in forms_by_term.items():
        for form in (name, *forms):
            owners[form.casefold()].add(name)
    groups = []
    for name, hits in configured_hits.items():
        group = dict(_group(name, hits, paragraphs), configured=True)
        if missing := index.unmapped.get(name):
            group["unmapped"] = missing.total()
            group["count"] += missing.total()
            group["chapters"].update(missing)
        if name in terms:
            group["dossier"] = terms[name].dossier_id
        if term_forms := forms_by_term.get(name):
            group["search_forms"] = {form: len(owners[form.casefold()]) == 1 for form in term_forms}
        groups.append(group)
    return groups


def _marker_context(dialogue: LayerEvidence, start: int, end: int) -> str:
    if any(q["start"] <= start and q["end"] >= end for q in dialogue["spans"]):
        return "inside"
    return "unknown" if dialogue["count"] is None else "outside"


def _saved_marker_matcher(paragraphs: list[ParagraphProfile], evidence: dict[int, ParagraphEvidence]) -> SavedScopeMatcher:
    """Recheck marker scopes against full evidence, including unsampled occurrences."""
    def matches(item: Decision, index: int) -> bool:
        try:
            scope = _json.loads(item.scope)
        except (ValueError, RecursionError):
            return True
        if not isinstance(scope, list) or len(scope) != 5 or scope[0] != "markers":
            return True
        _, kind, context, name, configured = scope
        if kind not in MARKER_KINDS or context not in ("inside", "outside", "unknown") or configured is not False:
            return True
        layers = evidence[index]["layers"]
        start, end = item.start, item.end
        return (
            name == paragraphs[index].text[start:end].lower()
            and _marker_context(layers["dialogue"], start, end) == context
            and any(span["start"] == start and span["end"] == end for span in layers[kind]["spans"])
        )

    return matches


def _markers(paragraphs: list[ParagraphProfile], evidence: dict[int, ParagraphEvidence]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[Hit]] = defaultdict(list)
    for i, p in enumerate(paragraphs):
        layers = evidence[i]["layers"]
        dialogue = layers["dialogue"]
        for kind in MARKER_KINDS:
            for span in layers[kind]["spans"]:
                a, b = span["start"], span["end"]
                context = _marker_context(dialogue, a, b)
                groups[kind, context, p.text[a:b].lower()].append((i, a, b))
    return [dict(_group(name, hits, paragraphs), context=context, kind=kind)
            for (kind, context, name), hits in sorted(groups.items(), key=lambda pair: -len(pair[1]))]


_CONTEXTS = ("in_quotation", "outside_quotation", "overlaps_quotation", "unresolved")
_RhythmHits = dict[str, list[tuple[int, ...]]]


def _range_declarations(
    settings: dict[str, Any], config: CorpusConfig, chapters: list[ChapterMetrics],
) -> tuple[dict[int, list[str]], dict[int, str], list[str]]:
    """Keep other comparisons available when a chapter assignment becomes stale."""
    unavailable = []
    try:
        characters = resolve_character_settings(None, settings)
        viewpoints = pov_chapters_map(characters.declared_pov)
        if viewpoints.keys() - {chapter.num for chapter in chapters}:
            raise ValueError("Declared POV chapters no longer match this manuscript")
    except ValueError:
        unavailable.append("pov")
        viewpoints = {}
    try:
        registers = resolve_chapter_registers(chapters, config.chapter_registers)
    except ValueError:
        unavailable.append("register")
        registers = {}
    return viewpoints, registers, unavailable


def _rhythm_samples(hits: _RhythmHits, cues: RangeCues) -> dict[str, Any]:
    result: dict[str, Any] = {
        "cue_counts": {key: len(hits[key]) for key in cues.forms},
        "examples": {key: _sample(hits[key], 3) for key in ("asl", "short", *cues.forms)},
    }
    contexts = _sample(hits.get("correction_context", []), 3)
    if any(contexts):
        result["correction_context"] = [hit or None for hit in contexts]
    return result


def _previous_sentence(
    paragraphs: list[ParagraphProfile], previous: tuple[int, EvidenceSpan] | None, index: int, span: EvidenceSpan,
    dialogue: LayerEvidence, blank_lines: list[bool],
) -> Hit | None:
    """Stay in a single turn or in adjacent, unquoted prose in the same chapter."""
    if previous is None:
        return None
    i, prior = previous
    context = span.get("quotation_context")
    if prior.get("quotation_context") != context:
        return None
    before, current = paragraphs[i], paragraphs[index]
    start, end = prior["start"], prior["end"]
    if context == "in_quotation":
        ranges = dialogue.get("quotation_ranges", [])
        turn = bisect_left(ranges, (end, 0)) - 1
        if i != index or turn < 0 or ranges[turn][1] <= span["start"]:
            return None
        # A custom delimiter can leave several turns in one mapped sentence.
        left, right = ranges[turn]
        if CUE_WORD_RE.search(before.text, start, left) or CUE_WORD_RE.search(current.text, right, span["end"]):
            return None
    elif context == "outside_quotation":
        # A skipped separator, heading or blockquote can occupy exactly one line.
        if before.chapter_num != current.chapter_num or (i != index and (
            current.start_line != before.end_line + 2 or not blank_lines[before.end_line]
        )):
            return None
        # A detached dash can signal a change of speaker without quotation marks.
        if before.text[start] in "–—-" or current.text[span["start"]] in "–—-":
            return None
    else:
        return None
    if end - start > 96 or "?" in before.text[start:end]:
        return None
    return i, start, end


def _context_counts(hits: _RhythmHits, cues: RangeCues) -> dict[str, Any] | None:
    if not hits:
        return None
    return {
        "sentences": len(hits["asl"]),
        "sentence_words": sum(hit[3] for hit in hits["asl"]),
        "short_sentences": len(hits["short"]),
        **_rhythm_samples(hits, cues),
    }


def _record_cue(
    destinations: tuple[_RhythmHits, _RhythmHits], key: str, marked: tuple[int, int, int, int, int, int],
    prior: Hit | None, text: str,
) -> None:
    """Align chapter and quotation samples, including gaps for standalone repairs."""
    _, start, _, _, left, _ = marked
    context = prior if key == "correction" and prior and not any(c.isalnum() for c in text[start:left]) else ()
    for hits in destinations:
        hits[key].append(marked)
        if key == "correction":
            hits["correction_context"].append(context)


def _speech_example(
    text: str, spans: list[EvidenceSpan], ordinal: int, hit: tuple[int, int, int, int], language: str,
) -> tuple[int, int, int, int, int, int] | None:
    if spans[ordinal].get("quotation_context") != "outside_quotation":
        return None
    index, start, end, words = hit
    unit = text[start:end]
    tag = speech_tag(unit, language)
    if not tag and unit.rstrip().endswith(("?", "!")) and ordinal + 1 < len(spans):
        following = spans[ordinal + 1]
        if following.get("quotation_context") == "outside_quotation" and following.get("words") == 2:
            end = following["end"]
            tag = speech_tag(text[start:end], language)
    if tag:
        return index, start, end, words, start + tag[0], start + tag[1]
    return None


def _rhythm_chapters(
    paragraphs: list[ParagraphProfile], chapters: list[ChapterProfile], trends: list[dict[str, int]],
    evidence: dict[int, ParagraphEvidence], short_limit: int, cues: RangeCues,
    *, source: str, viewpoints: dict[int, list[str]] | None = None, registers: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    """Keep exact counts for pooling and a bounded sample of mapped sentence spans."""
    totals: dict[int, Counter[str]] = defaultdict(Counter)
    examples: dict[int, dict[str, _RhythmHits]] = {
        chapter.num: {key: defaultdict(list) for key in ("all", *_CONTEXTS)} for chapter in chapters
    }
    previous: tuple[int, EvidenceSpan] | None = None
    contextual = cues.contextual
    blank_lines = [not line.strip() for line in source.splitlines()] if contextual else []
    for index, (paragraph, row) in enumerate(zip(paragraphs, trends, strict=True)):
        totals[paragraph.chapter_num].update(row)
        groups = examples[paragraph.chapter_num]
        samples = groups["all"]
        verbs = cues.predicate_positions(evidence[index])
        quotations = cues.quoted_terms(paragraph.text, evidence[index])
        layers = evidence[index]["layers"]
        sentence_layer = layers["asl"]
        linked = contextual and sentence_layer["status"] == "available"
        if not linked or not sentence_layer["spans"]:
            previous = None
        spans = sentence_layer["spans"]
        for ordinal, span in enumerate(spans):
            if not (words := span.get("words")):
                previous = None
                continue
            start, end = span["start"], span["end"]
            hit = (index, start, end, words)
            group = groups[span.get("quotation_context") or "unresolved"]
            samples["asl"].append(hit)
            group["asl"].append(hit)
            if words <= short_limit:
                samples["short"].append(hit)
                group["short"].append(hit)
            if "unmarked" in cues.forms:
                speech = _speech_example(paragraph.text, spans, ordinal, hit, cues.language)
                if speech:
                    _record_cue((samples, group), "unmarked", speech, None, paragraph.text)
            prior = _previous_sentence(paragraphs, previous, index, span, layers["dialogue"], blank_lines) if linked else None
            preceding = paragraphs[prior[0]].text[prior[1]:prior[2]] if prior else ""
            for key, left, right in cues.find(paragraph.text, start, end, words, verbs, quotations, previous=preceding):
                _record_cue((samples, group), key, (*hit, left, right), prior, paragraph.text)
            if linked:
                previous = index, span
    return [
        _rhythm_summary(chapter, totals[chapter.num], examples[chapter.num], cues,
                        (viewpoints or {}).get(chapter.num, []), (registers or {}).get(chapter.num))
        for chapter in chapters
    ]


def _rhythm_summary(
    chapter: ChapterProfile, counts: Counter[str], groups: dict[str, _RhythmHits], cues: RangeCues,
    viewpoint: list[str], register: str | None,
) -> dict[str, Any]:
    sentences = counts["asl"]
    samples = groups["all"]
    return {
        "n": chapter.num, "title": chapter.title, "words": chapter.words,
        "asl": chapter.asl if sentences else None,
        "short": 100 * counts["short"] / sentences if sentences else None,
        "sentences": sentences, "sentence_words": counts["sentenceWords"], "short_sentences": counts["short"],
        "mapped_sentences": len(samples["asl"]),
        **_rhythm_samples(samples, cues),
        "contexts": {key: _context_counts(groups[key], cues) for key in _CONTEXTS},
        "pov_characters": viewpoint, "register": register,
    }


def _scene_rows(text: str, config: CorpusConfig, settings: Any,
                index: ReaderMotifs, chapters: list[ChapterMetrics]) -> list[dict[str, Any]]:
    edges: dict[str, list[tuple[int, int, int, str]]] = {}
    scenes = scene_report(text, config, settings, _premeasured_chapters=chapters,
                          _include_draft_evidence=True, _passage_edges=edges)

    def anchors(scene: dict[str, Any]) -> list[list[int]]:
        result = []
        for edge in edges.get(scene["id"], []):
            anchor = index.scene_anchor(scene["chapter"], *edge)
            if anchor is None:
                return []
            result.append(anchor)
        return result

    return [{"id": s["id"], "name": s["scene_title"], "words": s["words"], "asl": s["features"]["asl"],
             "short": s["features"]["staccato_pct"], "opening": s["opening"][:210],
             "anchors": anchors(s), "closing": s["closing"][-210:]} for s in scenes["items"]]


def _catalogue(store: ManuscriptStore, index: ReaderMotifs, language: ResolvedLanguage,
               paragraphs: list[ParagraphProfile], evidence: dict[int, ParagraphEvidence], digest: str,
               last: int | None, *, include_context: bool = True) -> dict[str, list[dict[str, Any]]]:
    frames, words = _lexical(paragraphs, language, index)
    configured = _configured(store, index, paragraphs, digest)
    final = [g for g in configured if last in g["chapters"] and len(g["chapters"]) > 1]
    groups = {
        "patterns": _returns(frames, paragraphs),
        "markers": _markers(paragraphs, evidence),
        "motifs": configured + _returns(words, paragraphs),
        "ending": final + _returns(frames, paragraphs, ending=True) + _returns(words, paragraphs, ending=True),
    }
    if include_context:
        # Configured returns in the ending list share their motif dictionaries.
        _contexts(groups["motifs"] + groups["ending"][len(final):], paragraphs, language, index)
    return groups


def _contains_choice(choice: Choice, scope: list[Any], groups: list[dict[str, Any]]) -> bool:
    hit = (choice.index, choice.start, choice.end)
    return any(
        scope[1:] == [group.get("kind"), group.get("context"), group["name"], bool(group.get("configured"))]
        and hit in group["hits"]
        for group in groups
    )


def _review_source(store: ManuscriptStore, expected: str, source: str) -> str:
    text, digest = FileUtils.read_source_snapshot(str(store.source))
    if digest != expected or source != digest:
        raise ResearchConflictError("Refresh the selected manuscript")
    return text


@reuse_chapter_spans()
def record_trace_choice(store: ManuscriptStore, expected: str, choice: Choice | ApprovalChoice, *,
                        verify_context: Callable[[], None] | None = None) -> dict[str, Any]:
    """Resolve a displayed occurrence against the same source and analysis before saving."""
    settings = read_explicit_project_config(store.root)
    text = _review_source(store, expected, choice.source)
    config, language = resolve_document_config(text, store.language, project_config=store.project_config)
    evidence: dict[int, ParagraphEvidence] = {}
    paragraphs, chapters = profile_document(
        text, config, FingerprintThresholds(), evidence=evidence, include_reader_details=True)
    matches_scope = _saved_marker_matcher(paragraphs, evidence)
    if isinstance(choice, ApprovalChoice):
        return save_verified_choice(store, choice, paragraphs, settings=settings, verify_context=verify_context,
                                    matches_scope=matches_scope)
    scope = _json.loads(choice.scope)
    if not isinstance(scope, list) or len(scope) != 5 or scope[0] not in ("patterns", "markers", "motifs", "ending"):
        raise ValueError("Invalid literary review scope")
    current = review_data(store, paragraphs, expected, matches_scope=matches_scope)
    if not current["available"] or choice.analysis != current["analysis"]:
        raise ResearchConflictError("Refresh the literary evidence")
    if choice.revision != current["revision"]:
        raise ResearchConflictError("Reload literary decisions")
    if not (choice.index < len(paragraphs) and choice.start < choice.end <= len(paragraphs[choice.index].text)):
        raise ValueError("Invalid literary passage")
    if choice.literal:
        tab, kind, context, name, configured = scope
        if tab not in ("motifs", "ending") or kind is not None or context is not None or configured is not False:
            raise ValueError("Invalid literal literary review")
        quote = paragraphs[choice.index].text[choice.start:choice.end]
        if (not isinstance(name, str) or not quote.strip() or len(name) > 180
                or quote.casefold() not in {form.strip().casefold() for form in name.split("|")}):
            raise ValueError("Invalid literal literary passage")
    # A verified saved reading remains editable after it leaves the current sample.
    elif not any(
        entry["item"]["scope"] == choice.scope and entry["hit"] == [choice.index, choice.start, choice.end]
        for entry in current["queue"]
    ):
        last = chapters[-1].num if chapters else None
        index = reader_motifs(text, config, paragraphs, compile_word_pattern(language.word_regex))
        groups = _catalogue(store, index, language, paragraphs, evidence, expected, last,
                            include_context=False)
        if not _contains_choice(choice, scope, groups[scope[0]]):
            raise ValueError("Unlisted literary passage")
    return save_verified_choice(store, choice, paragraphs, settings=settings, verify_context=verify_context,
                                matches_scope=matches_scope)


def discard_trace_choice(store: ManuscriptStore, expected: str, discard: Discard, *,
                         verify_context: Callable[[], None] | None = None) -> dict[str, Any]:
    """Resolve the same analysis projection before discarding an outdated choice."""
    settings = read_explicit_project_config(store.root)
    text = _review_source(store, expected, discard.source)
    config, _ = resolve_document_config(text, store.language, project_config=store.project_config)
    evidence: dict[int, ParagraphEvidence] = {}
    paragraphs, _ = profile_document(text, config, FingerprintThresholds(), evidence=evidence, include_reader_details=True)
    return discard_outdated_choice(store, discard, paragraphs, settings=settings, verify_context=verify_context,
                                   matches_scope=_saved_marker_matcher(paragraphs, evidence))


@reuse_chapter_spans()
@reuse_paragraph_syntax()
def literary_traces(store: ManuscriptStore, expected: str, base: str | None = None) -> dict[str, Any]:
    text, digest = FileUtils.read_source_snapshot(str(store.source))
    if digest != expected:
        raise ResearchConflictError("Refresh the manuscript before comparing revisions")
    config, language = resolve_document_config(text, store.language, project_config=store.project_config)
    result: dict[str, Any] = {"schema_version": "lixity-literary-traces/1", "source_sha256": digest}
    revisions = store.review_positions()
    if base:
        if base == digest or not any(row["revision"] == base for row in revisions):
            raise ResearchConflictError("Unavailable manuscript revision")
        current, _, prior = store.read_review_texts(base)
        if current != digest:
            raise ResearchConflictError("Refresh the selected manuscript")
        result.update(base=base, previous=None)
        if prior is not None:
            result["previous"] = _metrics(CorpusAnalyzer(config, sample_text=prior).analyze_text(prior))
            result["passages"] = revision_passages(prior, text, config, language)
        return result
    evidence: dict[int, ParagraphEvidence] = {}
    trends: list[dict[str, int]] = []
    paragraphs, chapters = profile_document(
        text, config, FingerprintThresholds(), evidence=evidence, include_reader_details=True, _reader_trends=trends)
    last = chapters[-1].num if chapters else None
    cues = RangeCues.for_language(language, model=config.tense_model, custom_quotes=config.dialogue_regex is not None)
    cue_model = None
    if cues.model:
        from .grammatical_tense import model_identity
        cue_model = model_identity(cues.model)
    # A blockquote-only chapter can have declarations but no reader paragraphs.
    metrics = CorpusAnalyzer(config, sample_text=text).analyze_text(text)
    viewpoints, registers, unavailable = _range_declarations(store.project_config, config, metrics.chapters)
    index = reader_motifs(text, config, paragraphs, compile_word_pattern(language.word_regex))
    result.update(
        metrics=_metrics(metrics),
        reviews=review_data(store, paragraphs, digest, matches_scope=_saved_marker_matcher(paragraphs, evidence)),
        revisions=[row for row in reversed(revisions) if row["revision"] != digest],
        chapters=_rhythm_chapters(
            paragraphs, chapters, trends, evidence, config.short_sentence_max, cues,
            source=text, viewpoints=viewpoints, registers=registers),
        unavailable_range_filters=unavailable,
        range_cues=cues.forms,
        range_cue_method=cues.method,
        range_cue_language=language.key,
        range_cue_model=cue_model,
        short_sentence_max=config.short_sentence_max,
        positions=[p.chapter_num for p in paragraphs],
        scenes=_scene_rows(text, config, store.project_config.get("scene_analysis"), index, metrics.chapters),
        **_catalogue(store, index, language, paragraphs, evidence, digest, last),
    )
    return result
