"""Positions of counted tense cues in the existing quotation projection.

Only this module computes the outside-mixture bounds. The diagnostic has no
role in ranking or selecting paragraphs for review.
"""
from __future__ import annotations

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from itertools import pairwise
from typing import TYPE_CHECKING, Any

from .markdown_parser import strip_inline_markup
from .quotation import QuotationAnalysis, QuotationContext, quotation_context
from .quotation_projection import QuotedProse
from .text_normalization import counting_view

if TYPE_CHECKING:
    from .paragraph_evidence import EvidenceSpan

SCHEMA = "tense-context/1"
Constructions = dict[tuple[str, int, int], str]


def mixture_bounds(p: int, a: int, u: int, v: int) -> tuple[bool, bool]:
    """All and some assignments of uncertain cues meet the default criterion."""
    if min(p, a, u, v) < 0:
        raise ValueError("Counts must be nonnegative")
    all_mixed = min(p, a) >= 2 and a + v <= 3 * p and p + u <= 3 * a
    some_mixed = min(p + u, a + v) >= 2 and a <= 3 * (p + u) and p <= 3 * (a + v)
    return all_mixed, some_mixed


def default_mix_sensitive(present: int, past: int) -> bool:
    """Would removing one cue from a smaller or tied bucket undo a default mixture?"""
    minority = min(present, past)
    total = present + past
    # Exact one-cue boundary for the standard 2 and 25% cut (proofs/Dominance.lean).
    return minority >= 2 and total <= 4 * minority and (minority == 2 or 4 * minority < total + 3)


@dataclass(frozen=True, slots=True)
class TenseLinks:
    adjacency: str = "unavailable"
    previous: dict[str, Any] | None = None
    opener: dict[str, Any] | None = None
    default_criterion: bool = True


class EvidenceLocations:
    """Resolve sparse links while the display blocks and global offsets still exist."""

    def __init__(self, blocks: Sequence[Mapping[str, Any]], projection: QuotedProse) -> None:
        self.projection = projection
        self.blocks = {b["start_line"]: b for b in blocks if b["type"] in ("p", "list_item")}
        self.lines = tuple(projection.blocks)
        self._openers: dict[int, dict[str, Any] | None] = {}

    def _anchor(self, line: int, offset: int | None = None) -> dict[str, Any] | None:
        block = self.blocks.get(line)
        if block is None:
            return None
        display = strip_inline_markup(block["text"])
        result = {"start_line": line, "end_line": block["end_line"],
                  "paragraph_sha256": sha256(display.encode()).hexdigest()}
        if offset is not None:
            start, end = self.projection.blocks[line]
            view = counting_view(display)
            if view.text != self.projection.text[start:end]:
                return None
            span = view.source_span(offset - start, offset - start + 1)
            if span is None or display[span[0]:span[1]] != self.projection.text[offset]:
                return None
            result.update(start=span[0], end=span[1])
        return result

    def links(self, line: int, switch: bool, *, default_criterion: bool = True) -> TenseLinks:
        projection = self.projection
        if line not in projection.blocks:
            return TenseLinks(default_criterion=default_criterion)
        boundary = projection.boundary_before.get(line, "same_region")
        prior = opener = None
        if switch and boundary == "same_region":
            i = bisect_right(self.lines, line) - 2
            if i >= 0:
                prior = self._anchor(self.lines[i])
            if prior is None:
                boundary = "unavailable"
        opening = projection.unclosed_start(line)
        if opening is not None:
            # One long unclosed quotation may affect every paragraph in the chapter.
            if opening not in self._openers:
                index = bisect_right(self.lines, opening, key=lambda n: projection.blocks[n][0]) - 1
                self._openers[opening] = self._anchor(self.lines[index], opening) if index >= 0 else None
            opener = self._openers[opening]
        return TenseLinks(boundary, prior, opener, default_criterion)


def _grammar_positions(
    observation: dict[str, Any], bucket: str, spans: list[EvidenceSpan], length: int,
    quotation: QuotationAnalysis,
) -> bool:
    """Match components to the original bucket order before any unmappable span is dropped."""
    raw = observation.get("groups")
    if not isinstance(raw, (list, tuple)) or any(not isinstance(g, dict) for g in raw):
        return False
    groups = [g for g in raw if g.get("selected") is True and g.get("bucket") == bucket]
    if len(groups) != len(spans):
        return False
    positions: dict[str, QuotationContext] = {
        "quotation": "in_quotation", "narration": "outside_quotation", "unresolved": "overlaps_quotation",
    }
    for span, group in zip(spans, groups, strict=True):
        parts = group.get("components")
        if (not isinstance(parts, (tuple, list)) or not parts
                or any(not isinstance(pair, (list, tuple)) or len(pair) != 2 or
                       any(type(n) is not int for n in pair) for pair in parts)
                or any(not 0 <= a < b <= length for a, b in parts)
                or parts[0][0] != span["start"] or parts[-1][1] != span["end"]
                or any(left[1] > right[0] for left, right in pairwise(parts))
                or not isinstance(group.get("scope"), str) or group["scope"] not in positions
                or not isinstance(group.get("tense"), str)):
            return False
        span["quotation_context"] = positions[group["scope"]]
        if group["scope"] == "unresolved":
            unclear = any(quotation_context(a, b, quotation.quote_ranges, quotation.unclear) is None
                          for a, b in parts)
            if unclear:
                del span["quotation_context"]
            span["context_reason"] = "unclear_boundary" if unclear else "mixed_components"
        if group["tense"] in ("perfect", "pluperfect"):
            span["construction"] = "perfect" if group["tense"] == "perfect" else "past_perfect"
    return True


def annotate_tense(
    spans: dict[str, list[EvidenceSpan]], length: int, quotation: QuotationAnalysis, *,
    basis: str, scope: str, available: bool, links: TenseLinks, grammar: dict[str, Any] | None,
    constructions: Constructions | None,
) -> dict[str, Any]:
    """Classify original contributions once. Source mapping is a separate operation."""
    result: dict[str, Any] = {
        "schema_version": SCHEMA, "status": "available", "basis": basis, "scope": scope,
        "criterion": "minimum-2-share-1-of-4" if links.default_criterion else None,
        "outside_mix": None, "adjacency": links.adjacency, "sensitive": None,
    }
    if links.previous:
        result["previous"] = links.previous
    p, a = len(spans["present"]), len(spans["past"])
    if links.default_criterion and default_mix_sensitive(p, a):
        result["sensitive"] = "both" if p == a else "present" if p < a else "past"
    reason = None
    for bucket in ("present", "past"):
        cues = spans[bucket]
        for i, span in enumerate(cues):
            span["ordinal"] = i
        if not available:
            reason = "language_unavailable"
            continue
        if basis == "grammar" and (
            grammar is None or not _grammar_positions(grammar, bucket, cues, length, quotation)
        ):
            reason = "invalid_group"
            for span in cues:
                span.pop("quotation_context", None)
                span.pop("context_reason", None)
                span.pop("construction", None)
            continue
        totals = {"outside": 0, "inside": 0, "uncertain": 0}
        for span in cues:
            if basis != "grammar":
                start, end = span["start"], span["end"]
                if start >= end:
                    reason = "zero_width_matches"
                    continue
                if not 0 <= start < end <= length:
                    reason = "source_mismatch"
                    continue
                location = quotation_context(start, end, quotation.quote_ranges, quotation.unclear)
                if location is not None:
                    span["quotation_context"] = location
                if location == "overlaps_quotation":
                    span["context_reason"] = "crossing"
                elif location is None:
                    span["context_reason"] = "unclear_boundary"
                if constructions and (name := constructions.get((bucket, start, end))):
                    span["construction"] = name
            position = span.get("quotation_context")
            totals["outside" if position == "outside_quotation" else
                   "inside" if position == "in_quotation" else "uncertain"] += 1
        if sum(totals.values()) == len(cues):
            result[bucket] = totals
        else:
            reason = reason or "count_mismatch"
    if reason or not links.default_criterion:
        result.update(status="unavailable", reason=reason or "unsupported_criterion")
        return result
    present, past = result["present"], result["past"]
    always, possible = mixture_bounds(present["outside"], past["outside"], present["uncertain"], past["uncertain"])
    result["outside_mix"] = "all" if always else "undetermined" if possible else "none"
    if links.opener and any(span.get("context_reason") == "unclear_boundary"
                            for key in ("present", "past") for span in spans[key]):
        result["opener"] = links.opener.copy()
    return result
