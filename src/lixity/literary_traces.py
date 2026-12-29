"""Read-only chapter, revision and recurrence evidence for the local reader."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any, TypeVar

from . import _json
from .analyzer import CorpusAnalyzer
from .config import read_explicit_project_config
from .io import FileUtils
from .language import ResolvedLanguage, compile_pattern, compile_word_pattern
from .manuscript_editing import ManuscriptStore
from .models import CorpusConfig
from .paragraph_evidence import LayerEvidence, ParagraphEvidence
from .pipeline import profile_document, resolve_document_config
from .research.repository import ResearchConflictError
from .revision_passages import revision_passages
from .scenes import scene_report
from .style_fingerprint import FingerprintThresholds
from .style_profile import ChapterProfile, ParagraphProfile
from .terms import derive_manuscript_term_occurrences, parse_terms
from .text_normalization import counting_view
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

# Literal lists are also the legend shown for the manuscript's resolved language.
_RANGE_FORMS = {
    "de": (("über", "unter", "ohne", "mit", "vor", "nach", "hinter", "zwischen"),
           ("besser gesagt", "genauer gesagt", "ich meine", "ich meinte", "stimmt so nicht",
            "stimmt so auch nicht", "ich korrigiere mich"),
           ("weil", "nämlich", "deshalb", "deswegen", "das heißt", "mit anderen Worten")),
    "en": (("about", "under", "without", "with", "before", "after", "behind", "between"),
           ("or rather", "more precisely", "I mean", "I meant", "let me rephrase", "I take that back"),
           ("because", "that is why", "the reason is", "in other words", "therefore")),
    "fr": (("sous", "sans", "avec", "avant", "après", "derrière", "entre"),
           ("ou plutôt", "plus précisément", "je veux dire", "je me corrige"),
           ("parce que", "puisque", "autrement dit", "c’est pourquoi", "c'est pourquoi")),
    "es": (("sobre", "bajo", "sin", "con", "antes", "después", "detrás", "entre"),
           ("o mejor dicho", "mejor dicho", "más precisamente", "quiero decir", "me corrijo"),
           ("porque", "puesto que", "por eso", "es decir", "en otras palabras")),
    "it": (("sotto", "senza", "con", "prima", "dopo", "dietro", "tra", "fra"),
           ("o meglio", "più precisamente", "voglio dire", "mi correggo"),
           ("perché", "poiché", "per questo motivo", "in altre parole", "cioè")),
    "pt": (("sobre", "sob", "sem", "com", "antes", "depois", "atrás", "entre"),
           ("ou melhor", "mais precisamente", "quero dizer", "retifico"),
           ("porque", "por isso", "pois", "ou seja", "em outras palavras")),
    "nl": (("over", "onder", "zonder", "met", "voor", "na", "achter", "tussen"),
           ("of liever", "beter gezegd", "ik bedoel", "ik bedoelde"),
           ("omdat", "daarom", "namelijk", "met andere woorden", "dat wil zeggen")),
}
_RANGE_KEYS = ("fragment", "correction", "explanation")
_SINGLE_WORD = re.compile(r"""^\W*?([^\W\d_]+)\.[”’"'»«“)\]]*\s*$""")


def _range_patterns(forms: dict[str, tuple[str, ...]]) -> dict[str, re.Pattern[str]]:
    patterns = {}
    for key, phrases in forms.items():
        alternatives = "|".join(r"\s+".join(map(re.escape, phrase.split())) for phrase in phrases)
        prefix = r"^\W*" if key == "fragment" else ""
        patterns[key] = compile_pattern(prefix + rf"\b({alternatives})\b")
    return patterns


def _metrics(text: str, config: CorpusConfig) -> dict[str, Any]:
    metrics = CorpusAnalyzer(config, sample_text=text).analyze_text(text)
    return {key: getattr(metrics, key) for key in METRICS}


def _sample(hits: list[_Example], limit: int = MAX_EXAMPLES) -> list[_Example]:
    if len(hits) <= limit:
        return hits
    return [hits[round(i * (len(hits) - 1) / (limit - 1))] for i in range(limit)]


def _group(name: str, hits: list[Hit], paragraphs: list[ParagraphProfile]) -> dict[str, Any]:
    counts = Counter(paragraphs[i].chapter_num for i, _, _ in hits)
    return {"name": name, "count": len(hits), "chapters": counts, "hits": _sample(hits)}


def _lexical(paragraphs: list[ParagraphProfile], language: ResolvedLanguage) -> tuple[Index, Index]:
    """Collect content words and repeated frames without crossing punctuation."""
    word = compile_word_pattern(language.word_regex)
    stop = language.function_words | language.stopwords
    motifs: Index = defaultdict(list)
    frames: Index = defaultdict(list)
    first_fills: dict[str, tuple[str, ...] | None] = {}
    for i, paragraph in enumerate(paragraphs):
        text = paragraph.text
        tokens = list(word.finditer(text))
        keys = [token[0].lower() for token in tokens]
        for j, token in enumerate(tokens):
            key = keys[j]
            if key not in stop and key.isalpha():
                motifs[key].append((i, token.start(), token.end()))
            if j < 1 or not text[tokens[j-1].end():token.start()].isspace():
                continue
            first = keys[j-1]
            if first not in stop or key not in stop:
                frames[first + " " + key].append((i, tokens[j-1].start(), token.end()))
            if key in stop:
                continue
            for distance in range(2, min(j, MAX_GAP_WORDS + 1) + 1):
                start = j - distance
                if not text[tokens[start].end():tokens[start + 1].start()].isspace():
                    break
                left = keys[start]
                if left not in stop:
                    name = left + " … " + key
                    frames[name].append((i, tokens[start].start(), token.end()))
                    fill = tuple(keys[start+1:j])
                    first_fill = first_fills.setdefault(name, fill)
                    if first_fill is not None and fill != first_fill:
                        first_fills[name] = None  # The frame has at least two distinct fills.
    for name, first_fill in first_fills.items():
        if first_fill is not None:
            del frames[name]
    return frames, motifs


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
              language: ResolvedLanguage) -> None:
    """Compare local vocabulary at the sampled positions in each chapter."""
    word = compile_word_pattern(language.word_regex)
    stop = language.function_words | language.stopwords
    cache: dict[int, list[tuple[int, int, str]]] = {}
    for group in groups:
        nearby: dict[int, Counter[str]] = defaultdict(Counter)
        for i, a, b in group["hits"]:
            p = paragraphs[i]
            if i not in cache:
                cache[i] = [(m.start(), m.end(), m[0].lower()) for m in word.finditer(p.text)]
            tokens = cache[i]
            before = [w for _, end, w in tokens if end <= a][-CONTEXT_RADIUS:]
            after = [w for start, _, w in tokens if start >= b][:CONTEXT_RADIUS]
            nearby[p.chapter_num].update(w for w in before + after if w.isalpha() and w not in stop)
        group["nearby"] = {n: counts.most_common(CONTEXT_TERMS) for n, counts in nearby.items()}


def _configured(store: ManuscriptStore, config: CorpusConfig, paragraphs: list[ParagraphProfile],
                digest: str) -> list[dict[str, Any]]:
    terms = parse_terms(store.project_config.get("terms"))
    configured_hits: Index = defaultdict(list)
    if terms:
        report = derive_manuscript_term_occurrences(
            paragraphs, terms, source_path=store.source.relative_to(store.root).as_posix(), source_sha256=digest)
        for hit in report["occurrences"]:
            configured_hits[hit["term"]].append((hit["paragraph_index"], hit["start"], hit["end"]))
    for name, expression in config.motif_regexes.items():
        pattern = compile_pattern(expression)
        hits = [(i, m.start(), m.end()) for i, p in enumerate(paragraphs)
                for m in pattern.finditer(p.text) if m.end() > m.start()]
        if hits:
            existing = configured_hits.get(name)
            configured_hits[name] = sorted(set(existing).union(hits)) if existing else hits

    forms_by_term = {name: [*profile.aliases, *(alt.term for alt in profile.scoped_alternatives)]
                     for name, profile in terms.items()}
    owners: dict[str, set[str]] = defaultdict(set)
    for name, forms in forms_by_term.items():
        for form in (name, *forms):
            owners[form.casefold()].add(name)
    groups = []
    for name, hits in configured_hits.items():
        group = dict(_group(name, hits, paragraphs), configured=True)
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


def _rhythm_chapters(
    paragraphs: list[ParagraphProfile], chapters: list[ChapterProfile], trends: list[dict[str, int]],
    evidence: dict[int, ParagraphEvidence], short_limit: int, forms: dict[str, tuple[str, ...]],
) -> list[dict[str, Any]]:
    """Keep exact counts for pooling and a bounded sample of mapped sentence spans."""
    patterns = _range_patterns(forms)
    totals: dict[int, Counter[str]] = defaultdict(Counter)
    examples: dict[int, dict[str, list[tuple[int, ...]]]] = defaultdict(lambda: defaultdict(list))
    for index, (paragraph, row) in enumerate(zip(paragraphs, trends, strict=True)):
        totals[paragraph.chapter_num].update(row)
        samples = examples[paragraph.chapter_num]
        for span in evidence[index]["layers"]["asl"]["spans"]:
            if not (words := span.get("words")):
                continue
            start, end = span["start"], span["end"]
            hit = (index, start, end, words)
            samples["asl"].append(hit)
            if words <= short_limit:
                samples["short"].append(hit)
            sentence = counting_view(paragraph.text[start:end])
            for key, pattern in patterns.items():
                if key == "fragment" and words > 4:
                    continue
                rule = _SINGLE_WORD if key == "fragment" and words == 1 else pattern
                match = rule.search(sentence.text)
                if match is not None and (cue := sentence.source_span(*match.span(1))) is not None:
                    samples[key].append((*hit, start + cue[0], start + cue[1]))
    result = []
    for chapter in chapters:
        counts = totals[chapter.num]
        sentences = counts["asl"]
        samples = examples[chapter.num]
        result.append({
            "n": chapter.num, "title": chapter.title, "words": chapter.words,
            "asl": chapter.asl if sentences else None,
            "short": 100 * counts["short"] / sentences if sentences else None,
            "sentences": sentences, "sentence_words": counts["sentenceWords"], "short_sentences": counts["short"],
            "mapped_sentences": len(samples["asl"]),
            "cue_counts": {key: len(samples[key]) for key in patterns},
            "examples": {key: _sample(samples[key], 3) for key in ("asl", "short", *patterns)},
        })
    return result


def _scene_rows(text: str, config: CorpusConfig, settings: Any,
                paragraphs: list[ParagraphProfile]) -> list[dict[str, Any]]:
    edges: dict[str, list[tuple[int, int, int, str]]] = {}
    scenes = scene_report(text, config, settings,
                          _include_draft_evidence=True, _passage_edges=edges)
    indices: dict[int, list[int]] = defaultdict(list)
    for i, paragraph in enumerate(paragraphs):
        indices[paragraph.chapter_num].append(i)

    def anchors(scene: dict[str, Any]) -> list[list[int]]:
        chapter = indices[scene["chapter"]]
        result = []
        for ordinal, start, end, prose in edges.get(scene["id"], []):
            if not 0 <= ordinal < len(chapter) or paragraphs[chapter[ordinal]].text != prose:
                return []
            result.append([chapter[ordinal], start, end])
        return result

    return [{"id": s["id"], "name": s["scene_title"], "words": s["words"], "asl": s["features"]["asl"],
             "short": s["features"]["staccato_pct"], "opening": s["opening"][:210],
             "anchors": anchors(s), "closing": s["closing"][-210:]} for s in scenes["items"]]


def _catalogue(store: ManuscriptStore, config: CorpusConfig, language: ResolvedLanguage,
               paragraphs: list[ParagraphProfile], evidence: dict[int, ParagraphEvidence], digest: str,
               last: int | None) -> dict[str, list[dict[str, Any]]]:
    frames, words = _lexical(paragraphs, language)
    configured = _configured(store, config, paragraphs, digest)
    final = [g for g in configured if last in g["chapters"] and len(g["chapters"]) > 1]
    return {
        "patterns": _returns(frames, paragraphs),
        "markers": _markers(paragraphs, evidence),
        "motifs": configured + _returns(words, paragraphs),
        "ending": final + _returns(frames, paragraphs, ending=True) + _returns(words, paragraphs, ending=True),
    }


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
        groups = _catalogue(store, config, language, paragraphs, evidence, expected, last)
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
        result.update(base=base, previous=_metrics(prior, config) if prior is not None else None)
        if prior is not None:
            result["passages"] = revision_passages(prior, text, config, language)
        return result
    evidence: dict[int, ParagraphEvidence] = {}
    trends: list[dict[str, int]] = []
    paragraphs, chapters = profile_document(
        text, config, FingerprintThresholds(), evidence=evidence, include_reader_details=True, _reader_trends=trends)
    last = chapters[-1].num if chapters else None
    forms = dict(zip(_RANGE_KEYS, _RANGE_FORMS[language.key], strict=True)) if language.key in _RANGE_FORMS else {}
    result.update(
        metrics=_metrics(text, config),
        reviews=review_data(store, paragraphs, digest, matches_scope=_saved_marker_matcher(paragraphs, evidence)),
        revisions=[row for row in reversed(revisions) if row["revision"] != digest],
        chapters=_rhythm_chapters(paragraphs, chapters, trends, evidence, config.short_sentence_max, forms),
        range_cues=forms,
        short_sentence_max=config.short_sentence_max,
        positions=[p.chapter_num for p in paragraphs],
        scenes=_scene_rows(text, config, store.project_config.get("scene_analysis"), paragraphs),
        **_catalogue(store, config, language, paragraphs, evidence, digest, last),
    )
    _contexts(result["motifs"], paragraphs, language)
    _contexts(result["ending"], paragraphs, language)
    return result
