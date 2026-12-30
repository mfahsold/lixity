"""Explicit author-chosen terms and props with source-bound manuscript occurrences.

Lexical occurrences in displayed manuscript paragraphs are derived candidate
views. They never create archive revisions, establish physical presence, or
assert semantic contradictions without explicit author review.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator

from .markdown_parser import inline_counting_view
from .pipeline import paragraph_identity
from .project_metadata import validate_metadata_text
from .research.models import Digest, Identifier
from .style_profile import ParagraphProfile, ParagraphText

TERMS_SCOPE = (
    "Lexical occurrences in displayed manuscript paragraphs are derived candidate hits, "
    "not accepted claim associations, physical presence, or semantic contradictions."
)


def _normalize_term_text(value: str, label: str, max_length: int = 100) -> str:
    cleaned = validate_metadata_text(value, label, max_length)
    normalized = unicodedata.normalize("NFC", cleaned)
    if not normalized or normalized != cleaned.strip():
        raise ValueError(f"{label} must be nonempty and have no surrounding whitespace")
    return normalized


class ScopedTermAlternative(BaseModel):
    """An author-declared alternative term form scoped to explicit 1-based chapters."""

    model_config = ConfigDict(extra="forbid", strict=True)

    term: Annotated[str, Field(min_length=1, max_length=100)]
    chapters: list[Annotated[int, Field(strict=True, ge=1)]] = Field(
        min_length=1,
        description="Explicit 1-based chapter numbers where this alternative is intended.",
    )
    note: Annotated[str, Field(max_length=240)] | None = None

    @field_validator("term")
    @classmethod
    def _valid_term(cls, value: str) -> str:
        return _normalize_term_text(value, "Scoped alternative term", 100)

    @field_validator("chapters")
    @classmethod
    def _unique_chapters(cls, values: list[int]) -> list[int]:
        if len(values) != len(set(values)):
            raise ValueError("Scoped alternative chapter numbers must not repeat")
        return sorted(values)

    @field_validator("note")
    @classmethod
    def _valid_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = validate_metadata_text(value, "Scoped alternative note", 240)
        return cleaned or None


class TermExclusion(BaseModel):
    """Suppress one exact hit without retaining the manuscript quote."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    source_path: Annotated[str, Field(min_length=1, max_length=2000)]
    source_sha256: Digest | None = None
    paragraph_sha256: Digest
    start_line: Annotated[int, Field(ge=1)]
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(gt=0)]

    @model_validator(mode="after")
    def valid_location(self) -> TermExclusion:
        path = PurePosixPath(self.source_path)
        if (not path.parts or path.is_absolute() or ".." in path.parts or "\\" in self.source_path
                or path.as_posix() != self.source_path or any(ord(char) < 32 for char in self.source_path)
                or self.end <= self.start):
            raise ValueError("Term exclusion must identify a project-relative manuscript and a valid span")
        return self


class TermProfile(BaseModel):
    """Explicit author-chosen term or prop profile with aliases and chapter-scoped forms."""

    model_config = ConfigDict(extra="forbid", strict=True)

    aliases: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(
        default_factory=list,
        description="Unscoped literal aliases accepted across all chapters.",
    )
    scoped_alternatives: list[ScopedTermAlternative] = Field(
        default_factory=list,
        description="Chapter-scoped alternative forms; hits outside their chapters are flagged for review.",
    )
    exclusions: list[TermExclusion] = Field(default_factory=list, max_length=100)
    case_sensitive: bool = False
    # When true, hyphens (and other intra-word connectors) are treated as part
    # of a word for boundary checks, so a short term such as "RM" no longer
    # matches inside a hyphenated code like "RM-CURIA-084". Defaults to the
    # value of case_sensitive for backwards-compatible strictness; authors can
    # override it independently in either direction.
    strict_boundaries: bool | None = None
    match_compounds: bool = False
    dossier_id: Identifier | None = None
    claim_id: Identifier | None = None

    @field_validator("aliases")
    @classmethod
    def _valid_aliases(cls, values: list[str]) -> list[str]:
        result: list[str] = []
        for raw in values:
            cleaned = _normalize_term_text(raw, "Term alias", 100)
            if cleaned in result:
                raise ValueError(f"Duplicate term alias: {cleaned!r}")
            result.append(cleaned)
        return result

    @model_validator(mode="after")
    def _disjoint_variants(self) -> TermProfile:
        seen: dict[str, str] = {}
        for alias in self.aliases:
            key = alias if self.case_sensitive else alias.casefold()
            if key in seen:
                raise ValueError(f"Term aliases collide under matching rules: {alias!r}")
            seen[key] = alias
        scoped_seen: dict[str, str] = {}
        for alt in self.scoped_alternatives:
            key = alt.term if self.case_sensitive else alt.term.casefold()
            if key in seen:
                raise ValueError(f"Scoped alternative {alt.term!r} duplicates an unscoped alias")
            if key in scoped_seen:
                raise ValueError(f"Scoped alternative {alt.term!r} is declared more than once")
            scoped_seen[key] = alt.term
        return self


_TERMS_MAP: TypeAdapter[dict[str, TermProfile]] = TypeAdapter(
    dict[Annotated[str, Field(min_length=1, max_length=100)], TermProfile]
)


def parse_terms(raw: object) -> dict[str, TermProfile]:
    """Validate and normalize project-configured terms and props."""
    if raw is None:
        return {}
    if isinstance(raw, list):
        converted: dict[str, Any] = {}
        for item in raw:
            if not isinstance(item, Mapping) or "term" not in item:
                raise ValueError("Term list entries must be objects with a 'term' key")
            key = str(item["term"])
            if key in converted:
                raise ValueError(f"Duplicate term profile: {key!r}")
            converted[key] = {k: v for k, v in item.items() if k != "term"}
        raw = converted
    if not isinstance(raw, Mapping) or len(raw) > 200:
        raise ValueError("terms must be a table of at most 200 named term/prop profiles")
    validated = _TERMS_MAP.validate_python(dict(raw))
    normalized: dict[str, TermProfile] = {}
    for label, profile in validated.items():
        clean_label = _normalize_term_text(label, "Term name", 100)
        if clean_label != label:
            raise ValueError(
                "Term names must be normalized NFC text without surrounding whitespace"
            )
        canon_key = clean_label if profile.case_sensitive else clean_label.casefold()
        for variant in [
            *profile.aliases,
            *(alt.term for alt in profile.scoped_alternatives),
        ]:
            v_key = variant if profile.case_sensitive else variant.casefold()
            if v_key == canon_key:
                raise ValueError(
                    f"Term profile {clean_label!r} repeats its canonical name in aliases or alternatives"
                )
        normalized[clean_label] = profile
    return normalized


def terms_configuration_schema() -> dict[str, Any]:
    """Export the JSON Schema for [tool.lixity.terms]."""
    schema = _TERMS_MAP.json_schema()
    schema["$comment"] = (
        "Project-only author-chosen terms and props mapped to aliases and "
        "chapter-scoped alternatives."
    )
    return schema


def _is_word_char(ch: str, *, strict: bool = False) -> bool:
    # In strict mode, hyphens count as intra-word characters so that a term
    # does not match as a prefix/suffix inside a hyphenated code such as
    # "RM-CURIA-084".
    if ch.isalnum() or ch == "_":
        return True
    return bool(strict and ch == "-")


def _boundary_class(strict: bool) -> str:
    # Character class used for negative lookbehind/lookahead. Mirrors
    # _is_word_char so regex boundaries stay consistent with the manual scan.
    if strict:
        return r"[\w-]"
    return r"\w"


def _variant_pattern(form: str, *, case_sensitive: bool, strict: bool = False) -> re.Pattern[str]:
    escaped = re.escape(form)
    prefix = rf"(?<!{_boundary_class(strict)})" if _is_word_char(form[0], strict=strict) else ""
    suffix = rf"(?!{_boundary_class(strict)})" if _is_word_char(form[-1], strict=strict) else ""
    flags = re.UNICODE | (0 if case_sensitive else re.IGNORECASE)
    return re.compile(f"{prefix}(?:{escaped}){suffix}", flags)


def _find_variant_spans(
    text: str,
    form: str,
    *,
    case_sensitive: bool,
    strict: bool = False,
    match_compounds: bool = False,
) -> list[tuple[int, int, list[str]]]:
    """Find token-bounded occurrences of `form` in `text`, noting Unicode ambiguities."""
    results: list[tuple[int, int, list[str]]] = []
    pattern = _variant_pattern(form, case_sensitive=case_sensitive, strict=strict)
    seen_spans: set[tuple[int, int]] = set()
    for match in pattern.finditer(text):
        start, end = match.span()
        slice_text = text[start:end]
        reasons: list[str] = []
        if unicodedata.normalize("NFC", slice_text) != slice_text:
            reasons.append("unicode_non_nfc")
        if not case_sensitive and len(slice_text) != len(form):
            reasons.append("unicode_casefold_length")
        seen_spans.add((start, end))
        results.append((start, end, reasons))

    if match_compounds and len(form) >= 3:
        # Match compound words where form is a head noun or modifier (e.g. Kupferkompass, Kompassnadel).
        escaped = re.escape(form)
        compound_re = re.compile(
            rf"\b([a-zA-ZäöüÄÖÜß]+{escaped}|{escaped}[a-zA-ZäöüÄÖÜß]+)\b",
            re.UNICODE | (0 if case_sensitive else re.IGNORECASE),
        )
        for match in compound_re.finditer(text):
            c_start, c_end = match.span()
            if any(s < c_end and c_start < e for s, e in seen_spans):
                continue
            seen_spans.add((c_start, c_end))
            results.append((c_start, c_end, ["compound_match"]))

    # Substrings of NFC text are still NFC. A casefolded target absent from
    # the casefolded paragraph cannot have an additional source span there.
    if not unicodedata.is_normalized("NFC", text) or (
        not case_sensitive and "ß" in (text + form).lower() and form.casefold() in text.casefold()
    ):
        target = form if case_sensitive else form.casefold()
        n = len(text)
        for i in range(n):
            if (
                _is_word_char(form[0], strict=strict)
                and i > 0
                and _is_word_char(text[i - 1], strict=strict)
            ):
                continue
            for j in range(i + 1, min(n, i + len(form) * 2 + 4) + 1):
                if (i, j) in seen_spans:
                    continue
                if (
                    _is_word_char(form[-1], strict=strict)
                    and j < n
                    and _is_word_char(text[j], strict=strict)
                ):
                    continue
                candidate = unicodedata.normalize("NFC", text[i:j])
                comparable = candidate if case_sensitive else candidate.casefold()
                if comparable == target:
                    reasons = ["unicode_normalization"]
                    if not case_sensitive and len(text[i:j]) != len(form):
                        reasons.append("unicode_casefold_length")
                    seen_spans.add((i, j))
                    results.append((i, j, reasons))
                    break
    results.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    return results


def _match_annotations(unicode_reasons: list[str], overlapping_same: list[str], in_scope: bool
                       ) -> tuple[list[str], list[str]]:
    reasons = list(unicode_reasons)
    if overlapping_same:
        reasons.append(f"same_term_partial_overlap:{','.join(overlapping_same)}")
    flags = []
    if not in_scope:
        flags.append("out_of_scope_alternative")
    if unicode_reasons:
        flags.append("unicode_ambiguity")
    if "compound_match" in unicode_reasons:
        flags.append("compound_match")
    if overlapping_same:
        flags.append("overlapping_term")
    return reasons, flags


def _annotate_overlapping_terms(shown_hits: list[dict[str, Any]], candidates: list[dict[str, Any]]) -> None:
    for first in shown_hits:
        for second in candidates:
            if first["term"] == second["term"] or first["start"] >= second["end"] or first["end"] <= second["start"]:
                continue
            if second["term"] not in first["overlapping_terms"]:
                first["overlapping_terms"].append(second["term"])
                first["ambiguity_reasons"].append(f"overlapping_term:{second['term']}")
            if "overlapping_term" not in first["flags"]:
                first["flags"].append("overlapping_term")
            first["ambiguous"] = True


def _paragraph_occurrences(
    paragraph: ParagraphProfile | ParagraphText,
    p_idx: int,
    terms_config: Mapping[str, TermProfile],
    variants_by_term: dict[str, list[tuple[str, str, list[int] | None, str | None]]],
    excluded: dict[str, set[tuple[str, int, int, int]]],
    source_path: str,
    source_sha256: str | None,
) -> list[dict[str, Any]]:
    """Match and locate lexical candidates in one displayed paragraph."""
    text = paragraph.text
    view = inline_counting_view(text, preserve_unicode=True)
    paragraph_hash: str | None = None
    chapter = paragraph.chapter_num if paragraph.chapter_num > 0 else None
    p_hits: list[dict[str, Any]] = []
    for term_name, profile in terms_config.items():
        term_spans: list[tuple[int, int, str]] = []
        for form, kind, scoped_chapters, scoped_note in variants_by_term[term_name]:
            for left, right, unicode_reasons in _find_variant_spans(
                view.text,
                form,
                case_sensitive=profile.case_sensitive,
                strict=(
                    profile.strict_boundaries
                    if profile.strict_boundaries is not None
                    else profile.case_sensitive
                ),
                match_compounds=profile.match_compounds,
            ):
                span = view.source_span(left, right)
                if span is None:
                    continue
                start, end = span
                if paragraph_hash is None:
                    paragraph_hash = paragraph_identity(paragraph)["paragraph_sha256"]
                if (paragraph_hash, paragraph.start_line, start, end) in excluded[term_name]:
                    continue
                overlapping_same = [
                    existing_form for s, e, existing_form in term_spans if start < e and end > s
                ]
                if overlapping_same and any(s <= start and end <= e for s, e, _ in term_spans):
                    # If enclosed in an already-matched longer variant of the same term, skip.
                    continue
                term_spans.append((start, end, form))
                in_scope = scoped_chapters is None or chapter in scoped_chapters
                reasons, flags = _match_annotations(unicode_reasons, overlapping_same, in_scope)
                quote_text = text[start:end]
                p_hits.append(
                    {
                        "term": term_name,
                        "matched_form": form,
                        "quote": quote_text,
                        "variant_kind": kind if in_scope else "out_of_scope_alternative",
                        "expected_in_chapter": in_scope,
                        "allowed_chapters": scoped_chapters,
                        "scoped_note": scoped_note,
                        "flags": flags,
                        "ambiguous": bool(reasons),
                        "ambiguity_reasons": reasons,
                        "overlapping_terms": [],
                        "source_path": source_path,
                        "source_sha256": source_sha256,
                        "chapter": chapter,
                        "chapter_num": paragraph.chapter_num,
                        "chapter_title": paragraph.chapter_title,
                        "paragraph_index": p_idx,
                        "paragraph_sha256": paragraph_hash,
                        "start_line": paragraph.start_line,
                        "end_line": paragraph.end_line,
                        "start": start,
                        "end": end,
                        "anchor": {
                            "start_line": paragraph.start_line,
                            "end_line": paragraph.end_line,
                            "paragraph_sha256": paragraph_hash,
                            "start": start,
                            "end": end,
                            "quote": quote_text,
                        },
                        "dossier_id": profile.dossier_id,
                        "claim_id": profile.claim_id,
                    }
                )
    return p_hits


def _resolve_exclusions(
    paragraphs: Sequence[ParagraphProfile | ParagraphText],
    terms: Mapping[str, TermProfile],
    source_path: str,
    source_sha256: str | None,
) -> tuple[dict[str, set[tuple[str, int, int, int]]], dict[str, list[int | None]]]:
    """Follow exact, unique text. A line disambiguates copies only in the confirmed revision."""
    locations: dict[str, list[int]] = {
        item.paragraph_sha256: [] for profile in terms.values()
        for item in profile.exclusions if item.source_path == source_path
    }
    if locations:
        for paragraph in paragraphs:
            lines = locations.get(paragraph_identity(paragraph)["paragraph_sha256"])
            if lines is not None:
                lines.append(paragraph.start_line)
    excluded: dict[str, set[tuple[str, int, int, int]]] = {name: set() for name in terms}
    resolved: dict[str, list[int | None]] = {}
    for name, profile in terms.items():
        resolved[name] = [item.start_line for item in profile.exclusions]
        for index, item in enumerate(profile.exclusions):
            if item.source_path != source_path:
                continue
            lines = locations[item.paragraph_sha256]
            if item.source_sha256 is None and len(lines) == 1:
                line = lines[0]
            elif source_sha256 and item.source_sha256 == source_sha256 and item.start_line in lines:
                line = item.start_line
            else:
                resolved[name][index] = None
                continue
            resolved[name][index] = line
            excluded[name].add((item.paragraph_sha256, line, item.start, item.end))
    return excluded, resolved


def derive_manuscript_term_occurrences(
    paragraphs: Sequence[ParagraphProfile | ParagraphText],
    terms_config: Mapping[str, TermProfile],
    *,
    source_path: str,
    source_sha256: str | None,
    source_state: str = "available",
    selected_term: str | None = None,
    selected_dossier: str | None = None,
    include_exclusions: bool = False,
) -> dict[str, Any]:
    """Derive source-bound candidate occurrences of configured terms across displayed paragraphs."""
    if selected_term is not None and selected_dossier is not None:
        raise ValueError("Choose a term or a dossier to scope the report")
    if selected_term is not None and selected_term not in terms_config:
        raise ValueError(f"Unknown configured term: {selected_term!r}")

    active_terms: Mapping[str, TermProfile]
    if selected_term is not None:
        active_terms = {selected_term: terms_config[selected_term]}
    elif selected_dossier is not None:
        active_terms = {name: profile for name, profile in terms_config.items() if profile.dossier_id == selected_dossier}
    else:
        active_terms = terms_config
    if source_state != "available" or not active_terms:
        paragraphs = ()
    variants_by_term = {}
    for term_name, profile in terms_config.items() if paragraphs else ():
        variants: list[tuple[str, str, list[int] | None, str | None]] = [
            (term_name, "preferred", None, None),
            *((alias, "alias", None, None) for alias in profile.aliases),
            *((alt.term, "scoped_alternative", alt.chapters, alt.note) for alt in profile.scoped_alternatives),
        ]
        # The longest form wins over an enclosed match for the same term.
        variants_by_term[term_name] = sorted(variants, key=lambda item: (-len(item[0]), item[0]))

    excluded, resolved = _resolve_exclusions(paragraphs, terms_config, source_path, source_sha256)
    # Cross-term overlap detection uses every configured profile even for a scoped response.
    occurrences: list[dict[str, Any]] = []
    for p_idx, paragraph in enumerate(paragraphs):
        if not paragraph.text:
            continue
        p_hits = _paragraph_occurrences(paragraph, p_idx, terms_config, variants_by_term, excluded,
                                        source_path, source_sha256)
        shown_hits = [hit for hit in p_hits if hit["term"] in active_terms]
        _annotate_overlapping_terms(shown_hits, p_hits)
        shown_hits.sort(key=lambda hit: (hit["start"], hit["end"], hit["term"], hit["matched_form"]))
        occurrences.extend(shown_hits)

    return _term_report(occurrences, active_terms, source_path, source_sha256, source_state,
                        include_exclusions, resolved)


def _exclusion_details(profile: TermProfile, lines: list[int | None], state: str) -> dict[str, Any]:
    """Keep the saved coordinates intact, even when the displayed location has moved."""
    details: dict[str, Any] = {"exclusions": [item.model_dump(exclude_none=True) for item in profile.exclusions]}
    if state == "available":
        details["exclusion_lines"] = lines
        review = [index for index, line in enumerate(lines) if line is None]
        if review:
            details["exclusion_review"] = review
    return details


def _term_report(occurrences: list[dict[str, Any]], active_terms: Mapping[str, TermProfile],
                 source_path: str, source_sha256: str | None, source_state: str,
                 include_exclusions: bool, resolved: dict[str, list[int | None]]) -> dict[str, Any]:
    """Group matched spans for the report without re-running lexical analysis."""
    hits_by_term: dict[str, list[dict[str, Any]]] = {name: [] for name in active_terms}
    for hit in occurrences:
        hits_by_term[hit["term"]].append(hit)
    term_summaries: list[dict[str, Any]] = []
    for term_name, profile in active_terms.items():
        term_hits = hits_by_term[term_name]
        chapters_present = sorted(
            {int(h["chapter"]) for h in term_hits if isinstance(h["chapter"], int)}
        )
        term_summaries.append(
            {
                "term": term_name,
                "aliases": list(profile.aliases),
                "scoped_alternatives": [
                    alt.model_dump(mode="json") for alt in profile.scoped_alternatives
                ],
                **(_exclusion_details(profile, resolved[term_name], source_state)
                   if include_exclusions and profile.exclusions else {}),
                "case_sensitive": profile.case_sensitive,
                "strict_boundaries": profile.strict_boundaries,
                "match_compounds": profile.match_compounds,
                "dossier_id": profile.dossier_id,
                "claim_id": profile.claim_id,
                "occurrence_count": len(term_hits),
                "out_of_scope_count": sum(1 for h in term_hits if not h["expected_in_chapter"]),
                "ambiguous_count": sum(1 for h in term_hits if h["ambiguous"]),
                "chapters_present": chapters_present,
            }
        )

    chapter_groups: dict[int | None, dict[str, Any]] = {}
    for hit in occurrences:
        ch = hit["chapter"]
        group = chapter_groups.get(ch)
        if group is None:
            group = {
                "chapter": ch,
                "chapter_title": hit["chapter_title"],
                "occurrences": [],
            }
            chapter_groups[ch] = group
        group["occurrences"].append(hit)

    summary = {
        "term_count": len(active_terms),
        "occurrence_count": len(occurrences),
        "out_of_scope_count": sum(1 for h in occurrences if not h["expected_in_chapter"]),
        "ambiguous_count": sum(1 for h in occurrences if h["ambiguous"]),
    }
    return {
        "source_path": source_path,
        "source_sha256": source_sha256,
        "source_state": source_state,
        "scope": TERMS_SCOPE,
        **summary,
        "terms": term_summaries,
        "occurrences": occurrences,
        "chapters": list(chapter_groups.values()),
        "summary": summary,
    }
