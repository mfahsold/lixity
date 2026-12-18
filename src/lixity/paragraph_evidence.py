"""Configured paragraph counters and literal evidence for human review.

Offsets address exact displayed profile text, never Markdown source bytes.
An unavailable mapping preserves the measured count without inventing a span.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from typing import TYPE_CHECKING, Any, Literal, TypedDict
from unicodedata import is_normalized, normalize

from .dialogue import (
    dialogue_tag_pattern,
    find_dialogue_tag_spans,
    find_indirect_speech_spans,
    indirect_speech_available,
)
from .filter_cues import FilterMatcher
from .language import (
    CUE_WORD_RE,
    ResolvedLanguage,
    compile_pattern,
    compile_word_pattern,
    count_nominal_matches,
    resolve_language,
)
from .markdown_parser import counting_inline_text, parse_markdown_blocks, strip_inline_markup
from .models import CorpusConfig
from .quotation import (
    QuotationAnalysis,
    QuotationContext,
    Range,
    quotation_context,
    quoted_word_counts,
    scan_quotations,
)
from .quotation_projection import project_quotations
from .sentences import split_sentence_spans
from .sticky import measure_function_words
from .tense import TenseMatcher
from .tense_context import Constructions, EvidenceLocations, TenseLinks, annotate_tense
from .text_normalization import CountingText, counting_view

if TYPE_CHECKING:
    from .style_profile import ParagraphProfile


class _EvidenceSpan(TypedDict):
    start: int
    end: int
    count: int


class EvidenceSpan(_EvidenceSpan, total=False):
    ordinal: int
    construction: str
    context_reason: str
    words: int
    function_words: int
    function_spans: list[tuple[int, int]]
    quotation_context: QuotationContext
    quotation_marker: str
    echo_group: int  # Internal until the displayed spans have been mapped.


class _LayerEvidence(TypedDict):
    status: Literal["available", "partial", "unavailable"]
    kind: str
    count: int | None
    mapped_count: int
    spans: list[EvidenceSpan]


class LayerEvidence(_LayerEvidence, total=False):
    reason: str
    sticky_rule: tuple[int, float]
    denominator: int
    quotation_ranges: list[tuple[int, int]]
    echo_groups: list[tuple[int, list[int]]]  # Group count and indices of mapped spans.


class _TenseEvidence(TypedDict):
    present: LayerEvidence
    past: LayerEvidence


class TenseEvidence(_TenseEvidence, total=False):
    trigger: str
    grammar: dict[str, Any]
    context: dict[str, Any]


class _ParagraphEvidence(TypedDict):
    schema_version: str
    paragraph_sha256: str
    offset_unit: str
    layers: dict[str, LayerEvidence]


class ParagraphEvidence(_ParagraphEvidence, total=False):
    tense: TenseEvidence


_KINDS = {
    "asl": "sentence",
    "function": "word",
    "dialogue": "dialogue",
    "filter": "pattern",
    "sensory": "pattern",
    "modal": "word",
    "nominal": "pattern",
    "passive": "pattern",
    "sticky": "sentence",
    "dialogue_tag": "pattern",
    "echo": "word",
    "indirect_speech": "pattern",
}


def available_paragraph_layers(
    language: ResolvedLanguage, *, config: CorpusConfig | None = None,
) -> frozenset[str]:
    """Return the layers with a counting rule in the effective language profile."""
    def has_cue(field: str, pattern: str) -> bool:
        # An explicitly empty configured pattern intentionally counts zero.
        return bool(pattern) or (config is not None and getattr(config, field) == "")

    dialogue = has_cue("dialogue_regex", language.dialogue_regex)
    return frozenset(key for key, available in (
        ("asl", True),
        ("function", bool(language.function_words)),
        ("dialogue", dialogue),
        ("filter", has_cue("filter_verbs_regex", language.filter_verbs_regex)),
        ("sensory", has_cue("sensory_regex", language.sensory_regex)),
        ("modal", bool(language.lexicon.get("modals"))),
        ("nominal", has_cue("nominal_regex", language.nominal_regex)),
        ("passive", has_cue("passive_regex", language.passive_regex)),
        ("sticky", bool(language.function_words)),
        ("dialogue_tag", dialogue and dialogue_tag_pattern(language.key) is not None),
        ("echo", True),
        ("indirect_speech", indirect_speech_available(language.key)),
    ) if available)


@dataclass(frozen=True)
class ParagraphCounts:
    words: int
    sentences: list[str]
    sentence_words: int
    dialogue: int
    function: int
    filter: int
    sensory: int
    modal: int
    nominal: int
    passive: int
    sticky: int = 0
    dialogue_tag: int = 0
    echo: int = 0
    indirect_speech: int = 0

    def layers(self) -> dict[str, int]:
        """Sentence units for ASL, quoted-word contributions for dialogue."""
        return {
            "asl": len(self.sentences),
            "function": self.function,
            "dialogue": self.dialogue,
            "filter": self.filter,
            "sensory": self.sensory,
            "modal": self.modal,
            "nominal": self.nominal,
            "passive": self.passive,
            "sticky": self.sticky,
            "dialogue_tag": self.dialogue_tag,
            "echo": self.echo,
            "indirect_speech": self.indirect_speech,
        }


def _evidence_layers(
    kinds: dict[str, str], values: dict[str, int], unavailable: set[str],
    matches: dict[str, list[EvidenceSpan]] | None = None, unmapped: set[str] | None = None,
) -> dict[str, LayerEvidence]:
    layers: dict[str, LayerEvidence] = {}
    for key, count in values.items():
        if key in unavailable:
            layers[key] = _unavailable_layer(kinds[key], "language_unavailable")
        elif matches is None:
            layers[key] = _layer(kinds[key], count, [], reason="inline_mapping_unavailable")
        else:
            reason = "unicode_mapping_unavailable" if unmapped and key in unmapped else "zero_width_matches"
            layers[key] = _layer(kinds[key], count, matches[key], reason=reason)
    return layers


def _layer(kind: str, count: int, spans: list[EvidenceSpan], *,
           reason: str = "zero_width_matches") -> LayerEvidence:
    drawable = [span for span in spans if span["end"] > span["start"] and span["count"] > 0]
    mapped = sum(span["count"] for span in drawable)
    if mapped > count:
        drawable, mapped, reason = [], 0, "count_mismatch"
    result: LayerEvidence = {
        "status": "available" if mapped == count else "partial" if mapped else "unavailable",
        "kind": kind, "count": count, "mapped_count": mapped, "spans": drawable,
    }
    if mapped != count:
        result["reason"] = reason
    return result


def _unavailable_layer(kind: str, reason: str) -> LayerEvidence:
    return {"status": "unavailable", "kind": kind, "count": None, "mapped_count": 0, "spans": [], "reason": reason}


def _envelope(text: str, layers: dict[str, LayerEvidence]) -> ParagraphEvidence:
    result: ParagraphEvidence = {"schema_version": "paragraph-evidence/1",
                                "paragraph_sha256": sha256(text.encode("utf-8")).hexdigest(),
                                "offset_unit": "unicode_codepoint",
                                "layers": {key: value for key, value in layers.items() if key in _KINDS}}
    if "present" in layers:
        result["tense"] = {"present": layers["present"], "past": layers["past"]}
    return result


@dataclass(frozen=True, slots=True)
class ReaderEvidenceSource:
    """Inputs captured from the published paragraph projection."""

    clean: str
    quotation: QuotationAnalysis
    tense_spans: tuple[list[Range], list[Range]]
    constructions: Constructions | None = None
    links: TenseLinks | None = None


def reader_evidence_metadata(evidence: ParagraphEvidence) -> dict[str, Any]:
    layers = evidence["layers"]
    metadata: dict[str, Any] = {
        "counts": {key: len(layer["spans"]) for key, layer in layers.items() if layer["spans"]},
    }
    dialogue = layers.get("dialogue")
    if dialogue is not None:
        metadata["dialogue"] = {
            "count": dialogue["count"], "denominator": dialogue.get("denominator"),
            "reason": dialogue.get("reason"), "has_ranges": bool(dialogue.get("quotation_ranges")),
        }
    if evidence.get("tense", {}).get("grammar"):
        metadata["grammar"] = True
    if context := evidence.get("tense", {}).get("context"):
        # The queue is available before a chapter is opened. Do not retain spans or links here.
        metadata["review_context"] = {key: context.get(key) for key in ("outside_mix", "adjacency")}
    return metadata


@dataclass(frozen=True, slots=True)
class _WordScan:
    count: int
    function: list[Range]
    modal: list[Range]
    echo_groups: list[list[Range]]


@dataclass(frozen=True, slots=True)
class _ParagraphScan:
    text: str
    asl_spans: list[EvidenceSpan]
    sticky_spans: list[EvidenceSpan]
    words: _WordScan
    filter_spans: list[Range]
    quote_ranges: tuple[Range, ...]
    unclear_ranges: tuple[Range, ...]
    dialogue_tags: list[Range]
    indirect_speech: list[Range]
    quote_counts: tuple[int, ...]


class ParagraphMatcher:
    """Single counting path shared by paragraph profiles and their evidence."""

    def __init__(self, config: CorpusConfig, language: ResolvedLanguage) -> None:
        self.language = language
        self.available_layers = available_paragraph_layers(language, config=config)
        custom = config.praesens_regex is not None or config.praeteritum_regex is not None
        self.tense_basis = "grammar" if config.tense_model else "custom" if custom else "lexical"
        self.tense_scope = config.tense_scope
        self.context_available = "dialogue" in self.available_layers and bool(
            (language.praesens_regex or config.praesens_regex == "")
            and (language.praeteritum_regex or config.praeteritum_regex == "")
        )
        self.word = compile_word_pattern(language.word_regex)
        self.dialogue = compile_pattern(config.dialogue_regex) if config.dialogue_regex is not None else None
        self.filter = FilterMatcher(config, language)
        self.sensory = compile_pattern(language.sensory_regex)
        self.passive = compile_pattern(language.passive_regex)
        self.nominal = compile_pattern(language.nominal_regex)
        self._trend_starters = frozenset(normalize("NFC", w).lower() for w in language.first_person_starters)
        self._trend_exclusions = frozenset(w.lower() for w in config.frequent_word_exclusions.get(language.key, ()))
        self._trend_bounds = config.short_sentence_max, config.medium_sentence_max
        self.nominal_exclusions = language.function_words if config.nominal_regex is None else frozenset()
        self.modals = frozenset(word.lower() for word in language.lexicon.get("modals", ()))
        self.sticky_min_words = config.sticky_min_words
        self.sticky_glue_pct = config.sticky_glue_pct
        self.sticky_available = "sticky" in self.available_layers
        self.dialogue_tag = dialogue_tag_pattern(language.key)
        self.dialogue_tag_available = "dialogue_tag" in self.available_layers
        self.indirect_speech_available = "indirect_speech" in self.available_layers
        self._fast_cues = config.sensory_regex is None and config.nominal_regex is None
        self._cue_cache: dict[str, tuple[bool, bool]] = {}
        self._last_scan: _ParagraphScan | None = None

    def _classify_cue(self, token: str) -> tuple[bool, bool]:
        hit = self._cue_cache.get(token)
        if hit is None:
            hit = (
                self.sensory.fullmatch(token) is not None,
                self.nominal.fullmatch(token) is not None and token.lower() not in self.nominal_exclusions,
            )
            self._cue_cache[token] = hit
        return hit

    def _is_sticky_sentence(self, tokens: Sequence[str]) -> bool:
        return self.sticky_available and measure_function_words(
            tokens,
            self.language.function_words,
            min_words=self.sticky_min_words,
            min_pct=self.sticky_glue_pct,
        ).sticky

    def _sticky_details(self, sentence: str, start: int, end: int) -> tuple[int, list[tuple[int, int]]]:
        group = 1 if self.word.groups == 1 else 0
        hits = [match.span(group) for match in self.word.finditer(sentence)
                if (match.group(group) or "").lower() in self.language.function_words]
        # Word patterns may capture text outside their consuming range.
        return len(hits), [(start + left, start + right) for left, right in hits
                           if 0 <= left < right <= end - start]

    def _sentence_quotation_context(
        self, clean: str, sentence: EvidenceSpan, ranges: Sequence[tuple[int, int]],
        unclear: Sequence[tuple[int, int]],
    ) -> QuotationContext | None:
        start, end = sentence["start"], sentence["end"]
        context = quotation_context(start, end, ranges, unclear)
        if context != "overlaps_quotation":
            return context
        # Sentence spans can include quote marks and punctuation outside the
        # recognized capture. Classify the actual counted words at its edges.
        group = 1 if self.word.groups == 1 else 0
        token_spans = [match.span(group) for match in self.word.finditer(clean[start:end])]
        if not token_spans or any(not 0 <= left < right <= end - start for left, right in token_spans):
            return None
        locations = {
            quotation_context(start + left, start + right, ranges, unclear)
            for left, right in token_spans
        }
        if len(locations) == 1:
            return locations.pop()
        return "overlaps_quotation"

    def _scan_words(self, clean: str) -> _WordScan:
        positions: dict[str, list[Range]] = defaultdict(list)
        function: list[Range] = []
        modal: list[Range] = []
        count = 0
        group = 1 if self.word.groups == 1 else 0
        function_words = self.language.function_words
        for match in self.word.finditer(clean):
            count += 1
            token = (match.group(group) or "").lower()
            is_function = token in function_words
            if is_function:
                function.append(match.span(group))
            elif len(token) >= 4:
                positions[token].append(match.span(group))
            if token in self.modals:
                modal.append(match.span(group))
        return _WordScan(count, function, modal, [matches for matches in positions.values() if len(matches) >= 2])

    def _quotation_cues(self, clean: str, context: QuotationAnalysis) -> tuple[list[Range], list[Range]]:
        tags = find_dialogue_tag_spans(
            clean, context.quote_ranges, self.dialogue_tag, unclear_spans=context.unclear,
        ) if self.dialogue_tag_available else []
        indirect = find_indirect_speech_spans(
            clean, sorted((*context.quote_ranges, *context.unclear)), self.language.key,
        ) if self.indirect_speech_available else []
        return tags, indirect

    def count(self, clean: str, *, quotation: QuotationAnalysis | None = None) -> ParagraphCounts:
        """Count canonical NFC prose with the configured token/capture rules."""
        if not is_normalized("NFC", clean):
            clean = normalize("NFC", clean)
        words = self._scan_words(clean)
        sentences: list[str] = []
        sentence_words = 0
        asl_spans: list[EvidenceSpan] = []
        sticky_spans: list[EvidenceSpan] = []
        for s_start, s_end in split_sentence_spans(clean, self.language.key):
            sentence = clean[s_start:s_end]
            s_tokens = [tok.lower() for tok in self.word.findall(sentence)]
            w_count = len(s_tokens)
            if w_count:
                sentences.append(sentence)
                sentence_words += w_count
                asl_spans.append({"start": s_start, "end": s_end, "count": 1, "words": w_count})
                if self._is_sticky_sentence(s_tokens):
                    sticky_spans.append({"start": s_start, "end": s_end, "count": 1, "words": w_count})
        filter_spans = [match.span() for match in self.filter.finditer(clean)]
        if self._fast_cues:
            s_cnt = n_cnt = 0
            for word in CUE_WORD_RE.findall(clean):
                is_s, is_n = self._classify_cue(word)
                if is_s:
                    s_cnt += 1
                if is_n:
                    n_cnt += 1
        else:
            s_cnt = len(self.sensory.findall(clean))
            n_cnt = count_nominal_matches(clean, self.nominal, self.nominal_exclusions)

        context = quotation or scan_quotations(clean, self.language.key, pattern=self.dialogue)
        quoted_spans = context.quote_ranges
        tags, indirect = self._quotation_cues(clean, context)
        quote_counts = quoted_word_counts(clean, self.word, quoted_spans)
        self._last_scan = _ParagraphScan(
            clean, asl_spans, sticky_spans, words, filter_spans, quoted_spans,
            tuple(context.unclear), tags, indirect, quote_counts,
        )
        return ParagraphCounts(
            words=words.count, sentences=sentences, sentence_words=sentence_words,
            dialogue=sum(quote_counts),
            function=len(words.function),
            filter=len(filter_spans),
            sensory=s_cnt,
            modal=len(words.modal),
            nominal=n_cnt,
            passive=len(self.passive.findall(clean)),
            sticky=len(sticky_spans),
            dialogue_tag=len(tags),
            echo=sum(map(len, words.echo_groups)),
            indirect_speech=len(indirect),
        )

    def trend_counts(self, counts: ParagraphCounts, previous: set[str]) -> tuple[dict[str, int], set[str]]:
        """Keep exact numerators before rounding and before lazy evidence drops spans."""
        short, medium = self._trend_bounds
        starts = brief = long = 0
        current: set[str] = set()
        for sentence in counts.sentences:
            tokens = [word.lower() for word in self.word.findall(sentence)]
            if not tokens:
                continue
            first = tokens[0]
            stem = first.replace("’", "'").split("'", 1)[0]
            starts += first in self._trend_starters or stem in self._trend_starters
            brief += len(tokens) <= short
            long += len(tokens) > medium
            current.update(w for w in tokens if len(w) >= 4 and w not in self.language.function_words
                           and w not in self._trend_exclusions)
        return dict(counts.layers(), words=counts.words, sentenceWords=counts.sentence_words,
                    starts=starts, short=brief, long=long, adjacent=len(current & previous)), current

    def _sentence_evidence(
        self, clean: str, spans: dict[str, list[EvidenceSpan]], last_scan: _ParagraphScan | None,
    ) -> None:
        if last_scan is not None:
            spans["asl"] = [dict(sp) for sp in last_scan.asl_spans]  # type: ignore[misc]
            spans["sticky"] = [dict(sp) for sp in last_scan.sticky_spans]  # type: ignore[misc]
        else:
            for start, end in split_sentence_spans(clean, self.language.key):
                s_tokens = [tok.lower() for tok in self.word.findall(clean[start:end])]
                words = len(s_tokens)
                if words:
                    spans["asl"].append({"start": start, "end": end, "count": 1, "words": words})
                    if self._is_sticky_sentence(s_tokens):
                        spans["sticky"].append({"start": start, "end": end, "count": 1, "words": words})

    def _word_evidence(
        self, clean: str, spans: dict[str, list[EvidenceSpan]], last_scan: _ParagraphScan | None,
        *, group_echoes: bool,
    ) -> _WordScan:
        # A capture owns its range, including the absent-group behavior of findall.
        word_scan = last_scan.words if last_scan is not None else self._scan_words(clean)
        spans["function"] = [{"start": start, "end": end, "count": 1} for start, end in word_scan.function]
        spans["modal"] = [{"start": start, "end": end, "count": 1} for start, end in word_scan.modal]
        for index, positions in enumerate(word_scan.echo_groups):
            for start, end in positions:
                echo_span: EvidenceSpan = {"start": start, "end": end, "count": 1}
                if group_echoes:
                    echo_span["echo_group"] = index
                spans["echo"].append(echo_span)
        spans["echo"].sort(key=lambda span: (span["start"], span["end"]))
        filter_spans = (last_scan.filter_spans if last_scan is not None
                        else [match.span() for match in self.filter.finditer(clean)])
        spans["filter"] = [{"start": start, "end": end, "count": 1} for start, end in filter_spans]
        return word_scan

    def _pattern_evidence(self, clean: str, spans: dict[str, list[EvidenceSpan]]) -> None:
        if self._fast_cues:
            for match in CUE_WORD_RE.finditer(clean):
                is_s, is_n = self._classify_cue(match.group())
                if is_s:
                    spans["sensory"].append({"start": match.start(), "end": match.end(), "count": 1})
                if is_n:
                    spans["nominal"].append({"start": match.start(), "end": match.end(), "count": 1})
            for match in self.passive.finditer(clean):
                spans["passive"].append({"start": match.start(), "end": match.end(), "count": 1})
        else:
            for key, pattern in (("sensory", self.sensory), ("passive", self.passive), ("nominal", self.nominal)):
                for match in pattern.finditer(clean):
                    if key == "nominal" and match.group().lower() in self.nominal_exclusions:
                        continue
                    spans[key].append({"start": match.start(), "end": match.end(), "count": 1})

    def _quotation_evidence(
        self, clean: str, spans: dict[str, list[EvidenceSpan]], last_scan: _ParagraphScan | None,
        context: QuotationAnalysis, *, include_reader_details: bool,
    ) -> None:
        quoted_spans_for_tags = context.quote_ranges
        quote_counts = (last_scan.quote_counts if last_scan is not None and last_scan.quote_ranges == quoted_spans_for_tags
                        else quoted_word_counts(clean, self.word, quoted_spans_for_tags))
        for (start, end), count in zip(quoted_spans_for_tags, quote_counts, strict=True):
            if count:
                source_span: EvidenceSpan = {"start": start, "end": end, "count": count}
                if include_reader_details:
                    marker = next((part.marker for part in context.spans
                                   if part.start == start and part.end == end), "")
                    if marker:
                        source_span["quotation_marker"] = marker
                spans["dialogue"].append(source_span)
        if (last_scan is not None and last_scan.quote_ranges == context.quote_ranges
                and last_scan.unclear_ranges == tuple(context.unclear)):
            tags, indirect = last_scan.dialogue_tags, last_scan.indirect_speech
        else:
            tags, indirect = self._quotation_cues(clean, context)
        spans["dialogue_tag"] = [{"start": s, "end": e, "count": 1} for s, e in tags]
        spans["indirect_speech"] = [{"start": s, "end": e, "count": 1} for s, e in indirect]

    def _annotate_evidence(
        self, clean: str, spans: dict[str, list[EvidenceSpan]], context: QuotationAnalysis,
        *, include_reader_details: bool, summaries_only: bool,
    ) -> None:
        quoted_spans_for_tags = context.quote_ranges
        if include_reader_details and not summaries_only:
            for span in spans["dialogue"]:
                span["quotation_context"] = "in_quotation"
            for key in ("asl", "sticky"):
                for span in spans[key]:
                    location = self._sentence_quotation_context(clean, span, quoted_spans_for_tags, context.unclear)
                    if location is not None:
                        span["quotation_context"] = location
            for span in spans["sticky"]:
                start, end = span["start"], span["end"]
                count, hits = self._sticky_details(clean[start:end], start, end)
                span["function_words"] = count
                span["function_spans"] = hits
        if include_reader_details and summaries_only:
            for span in spans["sticky"]:
                start, end = span["start"], span["end"]
                span["function_words"] = self._sticky_details(clean[start:end], start, end)[0]
        if "dialogue" in self.available_layers and not summaries_only:
            for key in _KINDS.keys() - {"dialogue", "asl", "sticky"}:
                for span in spans[key]:
                    location = quotation_context(span["start"], span["end"], quoted_spans_for_tags, context.unclear)
                    if location is not None:
                        span["quotation_context"] = location

    @staticmethod
    def _map_evidence(view: CountingText, spans: dict[str, list[EvidenceSpan]]) -> set[str]:
        """Restore display offsets and flag layers that lost any spans."""
        unmapped: set[str] = set()
        for key, matches in spans.items():
            mapped: list[EvidenceSpan] = []
            for span in matches:
                source = view.source_span(span["start"], span["end"])
                if source is None:
                    unmapped.add(key)
                    continue
                mapped_span: EvidenceSpan = {**span, "start": source[0], "end": source[1]}
                if "function_spans" in span:
                    mapped_span["function_spans"] = [
                        hit for start, end in span["function_spans"]
                        if (hit := view.source_span(start, end)) is not None
                    ]
                mapped.append(mapped_span)
            spans[key] = mapped
        return unmapped

    def _reader_details(
        self, result_layers: dict[str, LayerEvidence], word_scan: _WordScan,
        view: CountingText, context: QuotationAnalysis, words: int, *, summaries_only: bool,
    ) -> None:
        if result_layers["sticky"]["spans"]:
            result_layers["sticky"]["sticky_rule"] = (self.sticky_min_words, self.sticky_glue_pct)
        if not summaries_only and result_layers["echo"]["spans"]:
            mapped_groups: dict[int, list[int]] = defaultdict(list)
            for index, echo_span in enumerate(result_layers["echo"]["spans"]):
                mapped_groups[echo_span.pop("echo_group")].append(index)
            result_layers["echo"]["echo_groups"] = [
                (len(word_scan.echo_groups[group]), indices) for group, indices in mapped_groups.items()
            ]
        if "dialogue" in self.available_layers:
            dialogue = result_layers["dialogue"]
            dialogue["denominator"] = words
            ranges = [view.source_span(left, right) for left, right in context.quote_ranges]
            if all(item is not None for item in ranges):
                dialogue["quotation_ranges"] = [item for item in ranges if item is not None]

    def evidence(self, clean: str, display: str, counts: ParagraphCounts, *,
                 tense_spans: tuple[list[tuple[int, int]], list[tuple[int, int]]] | None = None,
                 grammar: dict[str, Any] | None = None, constructions: Constructions | None = None,
                 links: TenseLinks | None = None,
                 include_reader_details: bool = False,
                 quotation: QuotationAnalysis | None = None,
                 summaries_only: bool = False, review_context: bool = False) -> ParagraphEvidence:
        values = counts.layers()
        kinds = dict(_KINDS)
        unavailable = _KINDS.keys() - self.available_layers
        if tense_spans is not None:
            kinds.update(present="pattern", past="pattern")
            values.update(present=len(tense_spans[0]), past=len(tense_spans[1]))
        if not is_normalized("NFC", clean):
            clean = normalize("NFC", clean)
        context = quotation or scan_quotations(clean, self.language.key, pattern=self.dialogue)
        spans: dict[str, list[EvidenceSpan]] = {key: [] for key in kinds}
        tense_context = None
        if tense_spans is not None:
            for key, cues in zip(("present", "past"), tense_spans, strict=True):
                spans[key] = [{"start": start, "end": end, "count": 1} for start, end in cues]
            if not summaries_only or review_context:
                tense_context = annotate_tense(
                    spans, len(clean), context, basis=self.tense_basis, scope=self.tense_scope,
                    available=self.context_available, links=links or TenseLinks(), grammar=grammar, constructions=constructions,
                )

        def finish(layers: dict[str, LayerEvidence]) -> ParagraphEvidence:
            report = _envelope(display, layers)
            if tense_context is not None:
                report["tense"]["context"] = tense_context
            return report

        view = counting_view(display)
        if clean != view.text:
            # The parser's count projection may remove code or destinations
            # still present in ParagraphProfile.text. Do not relocate matches.
            layers = _evidence_layers(kinds, values, unavailable)
            if include_reader_details and "dialogue" not in unavailable:
                layers["dialogue"]["denominator"] = counts.words
            return finish(layers)

        last_scan = self._last_scan if self._last_scan is not None and self._last_scan.text == clean else None
        self._sentence_evidence(clean, spans, last_scan)
        word_scan = self._word_evidence(
            clean, spans, last_scan, group_echoes=include_reader_details and not summaries_only,
        )
        self._pattern_evidence(clean, spans)
        self._quotation_evidence(clean, spans, last_scan, context, include_reader_details=include_reader_details)
        self._annotate_evidence(
            clean, spans, context, include_reader_details=include_reader_details, summaries_only=summaries_only,
        )
        unmapped = self._map_evidence(view, spans) if view.text != display else set()
        result_layers = _evidence_layers(kinds, values, unavailable, spans, unmapped)
        if context.unclear and "dialogue" not in unavailable and "reason" not in result_layers["dialogue"]:
            result_layers["dialogue"]["reason"] = "quotation_context_unresolved"
        if include_reader_details:
            self._reader_details(result_layers, word_scan, view, context, counts.words, summaries_only=summaries_only)
        return finish(result_layers)


def paragraph_evidence(text: str, config: CorpusConfig,
                       paragraphs: Sequence["ParagraphProfile"]) -> dict[int, ParagraphEvidence]:
    """Build optional evidence for profiles from the same text/configuration.

    Existing anchors and exact display text must agree. This does not profile
    again, change paragraph identities, or retain another copy of the prose.
    """
    language = resolve_language(config, sample_text=text)
    matcher = ParagraphMatcher(config, language)
    tense = TenseMatcher(config, language)
    blocks: dict[tuple[int, int], list[dict[str, Any]]] = {}
    source_blocks = parse_markdown_blocks(text, config, _quote_lines=True)
    quotation_prose = project_quotations(source_blocks, config, language)
    locations = EvidenceLocations(source_blocks, quotation_prose)
    for block in source_blocks:
        if block.get("type") in ("p", "list_item"):
            blocks.setdefault((block.get("start_line", 0), block.get("end_line", 0)), []).append(block)
    result: dict[int, ParagraphEvidence] = {}
    for index, paragraph in enumerate(paragraphs):
        candidates = [block for block in blocks.get((paragraph.start_line, paragraph.end_line), [])
                      if strip_inline_markup(block.get("text", "")) == paragraph.text]
        if len(candidates) != 1:
            layers: dict[str, LayerEvidence] = {
                key: _unavailable_layer(kind, "source_mismatch") for key, kind in _KINDS.items()
            }
            result[index] = _envelope(paragraph.text, layers)
            continue
        clean = counting_inline_text(candidates[0].get("text", ""))
        quotation = quotation_prose.paragraph_analysis(paragraph.start_line)
        constructions: Constructions = {}
        cues = tense.spans(clean, observation=paragraph.tense_analysis, constructions=constructions)
        result[index] = matcher.evidence(
            clean, paragraph.text, matcher.count(clean, quotation=quotation), quotation=quotation,
            tense_spans=cues, grammar=paragraph.tense_analysis, constructions=constructions,
            links=locations.links(paragraph.start_line, paragraph.switch,
                                  default_criterion=paragraph.default_mix_criterion),
        )
        result[index]["tense"]["trigger"] = paragraph.tense_trigger
        grammar = paragraph.tense_analysis
        if grammar is not None:
            result[index]["tense"]["grammar"] = grammar
    return result
