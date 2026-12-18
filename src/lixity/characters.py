"""Curated character name mentions across manuscript chapters.

Matching is whole-word and case-insensitive on author-supplied patterns;
mentions do not establish a character's presence or point of view.

Deliberately deterministic and offline; the patterns are regular expressions,
so aliases can be combined ("Matthias|Matze").
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import TYPE_CHECKING, Annotated, Any
from unicodedata import normalize

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .dialogue import character_voice_profiles
from .markdown_parser import prose_text, split_chapters
from .models import CorpusConfig
from .project_metadata import validate_metadata_text

if TYPE_CHECKING:
    from .style_profile import ParagraphProfile

Names = Mapping[str, str] | Sequence[str]
MAX_CHARACTER_NAME_CHARS = 100
MAX_CHARACTER_ALIAS_CHARS = 100


class CharacterProfile(BaseModel):
    """Explicit literal aliases and author-declared chapter perspective."""

    model_config = ConfigDict(extra="forbid", strict=True)
    aliases: list[Annotated[str, Field(min_length=1, max_length=MAX_CHARACTER_ALIAS_CHARS)]] = Field(
        default_factory=list, description="Literal name variants; the profile name is also matched.")
    pov_in_chapters: list[Annotated[int, Field(strict=True, ge=1)]] = Field(
        default_factory=list,
        description="Author-declared 1-based manuscript chapter numbers, never inferred from pronouns.")

    @field_validator("aliases")
    @classmethod
    def valid_aliases(cls, values: list[str]) -> list[str]:
        result = []
        for value in values:
            name = validate_metadata_text(value, "Character alias", MAX_CHARACTER_ALIAS_CHARS)
            if not name:
                raise ValueError("Character aliases must not be empty")
            if name not in result:
                result.append(name)
        return result

    @field_validator("pov_in_chapters")
    @classmethod
    def unique_chapters(cls, values: list[int]) -> list[int]:
        if len(values) != len(set(values)):
            raise ValueError("Declared POV chapter numbers must not repeat")
        return sorted(values)


@dataclass(frozen=True)
class ResolvedCharacters:
    """One explicit selection, keeping declared POV separate from measurements."""

    names: Names
    declared_pov: Mapping[str, tuple[int, ...]] = field(default_factory=dict)
    literal_names: tuple[str, ...] = ()

    def frequent_names(self, motifs: Mapping[str, Any] | None) -> tuple[str, ...]:
        """Match whole profile names in ranking order without interpreting legacy patterns."""
        if not self.literal_names or not motifs:
            return ()
        names = {normalize("NFC", name).lower(): name for name in self.literal_names}
        return tuple(names[word] for row in motifs.get("top_words", ())
                     if row["count"] > 1 and (word := normalize("NFC", row["word"]).lower()) in names)


def character_configuration_schema() -> dict[str, Any]:
    """Describe the same profile model used by the configuration resolver."""
    return {"type": "object", "propertyNames": {"minLength": 1, "maxLength": MAX_CHARACTER_NAME_CHARS},
            "additionalProperties": CharacterProfile.model_json_schema(),
            "description": "Project-local display names mapped to literal aliases and declared POV chapters."}


def resolve_character_settings(explicit: Names | None, settings: Mapping[str, Any]) -> ResolvedCharacters:
    """Explicit names win; an existing profiles key, even empty, replaces legacy names."""
    if explicit is None and "characters" in settings:
        profiles = settings["characters"]
        if not isinstance(profiles, Mapping):
            raise ValueError("characters must be a table of named profiles")
        literals: list[str] = []
        patterns: dict[str, str] = {}
        declared: dict[str, tuple[int, ...]] = {}
        for label, values in profiles.items():
            name = validate_metadata_text(label, "Character name", MAX_CHARACTER_NAME_CHARS)
            if not name or name != label:
                raise ValueError("Character names must be nonempty and have no surrounding whitespace")
            profile = CharacterProfile.model_validate(values)
            aliases = sorted({name, *profile.aliases}, key=lambda value: (-len(value), value))
            pattern = "|".join(re.escape(alias) for alias in aliases)
            if pattern in patterns:
                raise ValueError("Character profiles have indistinguishable alias groups")
            literals.extend(aliases)
            patterns[pattern] = name
            declared[name] = tuple(profile.pov_in_chapters)
        return ResolvedCharacters(patterns, declared, tuple(literals))
    names = explicit if explicit is not None else settings.get("names", [])
    if not isinstance(names, Mapping | Sequence) or isinstance(names, str | bytes):
        raise ValueError("Character names must be a list or a pattern-to-label mapping")
    entries = names.items() if isinstance(names, Mapping) else ((name, name) for name in names)
    for pattern, label in entries:
        if not isinstance(pattern, str) or not pattern.strip() or not isinstance(label, str) or not label.strip():
            raise ValueError("Character patterns and display names must be nonempty strings")
        try:
            _name_pattern(pattern)
        except re.error as exc:
            raise ValueError(f"Invalid character name pattern: {exc}") from exc
    return ResolvedCharacters(names)


@dataclass(frozen=True)
class CharacterPresence:
    """Name mentions, retaining the legacy presence-key JSON contract."""

    name: str
    mentions: int
    chapters_present: list[int]
    first_chapter: int | None
    last_chapter: int | None
    longest_gap: int
    per_chapter: dict[int, int] = field(default_factory=dict)

    def to_dict(self, total_chapters: int) -> dict[str, Any]:
        return {
            "name": self.name,
            "mentions": self.mentions,
            "chapters_present": self.chapters_present,
            "first_chapter": self.first_chapter,
            "last_chapter": self.last_chapter,
            "longest_gap": self.longest_gap,
            "presence_ratio": round(len(self.chapters_present) / total_chapters, 4)
            if total_chapters
            else 0.0,
            "per_chapter": {str(k): v for k, v in sorted(self.per_chapter.items())},
        }


def _name_pattern(name: str, *, case_sensitive: bool = False) -> re.Pattern[str]:
    """Whole-word pattern for one name or alias group (case-insensitive by default)."""
    flags = re.UNICODE if case_sensitive else re.IGNORECASE | re.UNICODE
    return re.compile(rf"(?<!\w)(?:{name})(?!\w)", flags)


def _mention_spans(prose: str, aliases: Sequence[re.Pattern[str]]) -> list[tuple[int, int]]:
    """Resolve overlap consistently for counts and readable evidence."""
    spans = sorted({match.span() for pattern in aliases for match in pattern.finditer(prose)})
    matches: list[tuple[int, int]] = []
    right = -1
    for start, end in spans:
        if start >= right:
            matches.append((start, end))
        right = max(right, end)
    return matches


def character_presence(
    text: str,
    names: Mapping[str, str] | Sequence[str],
    config: CorpusConfig | None = None,
    *,
    case_sensitive: bool = False,
) -> list[CharacterPresence]:
    """Name mentions per chapter, sorted by count (descending).

    ``names`` is either a sequence of display names (used as pattern) or a
    mapping ``pattern -> display name`` for aliases, e.g.
    ``{"Matthias|Matze": "Matthias"}``.
    """
    config = config or CorpusConfig()
    return _measure_presence(split_chapters(text, config), names, case_sensitive, (), {})


def _paragraph_starts(
    paragraphs: Sequence[ParagraphProfile], chapters: Sequence[tuple[int, str]],
) -> dict[int, tuple[list[int], list[int]]]:
    """Only align chapters whose complete measured prose matches the reader."""
    groups: dict[int, list[int]] = {}
    for index, paragraph in enumerate(paragraphs):
        groups.setdefault(paragraph.chapter_num, []).append(index)
    result = {}
    for number, prose in chapters:
        indices = groups.get(number)
        if not indices or "\n\n".join(paragraphs[i].text for i in indices) != prose:
            continue
        starts = []
        offset = 0
        for index in indices:
            starts.append(offset)
            offset += len(paragraphs[index].text) + 2
        result[number] = starts, indices
    return result


def _mention_paragraphs(
    spans: Sequence[tuple[int, int]], starts: list[int], indices: list[int],
    paragraphs: Sequence[ParagraphProfile],
) -> list[int]:
    """Keep distinct paragraphs in reading order. Never guess across a boundary."""
    hits: list[int] = []
    for start, end in spans:
        slot = bisect_right(starts, start) - 1
        index = indices[slot]
        if start == end or end > starts[slot] + len(paragraphs[index].text):
            return []
        if not hits or index != hits[-1]:
            hits.append(index)
    return hits


def _measure_presence(
    chapters: Sequence[tuple[int, str, str]], names: Names, case_sensitive: bool,
    paragraphs: Sequence[ParagraphProfile], locations: dict[str, dict[int, list[int]]],
) -> list[CharacterPresence]:
    names = resolve_character_settings(names, {}).names
    patterns: dict[str, list[re.Pattern[str]]] = {}
    entries = names.items() if isinstance(names, Mapping) else ((name, name) for name in names)
    for pattern, label in entries:
        patterns.setdefault(label, []).append(_name_pattern(pattern, case_sensitive=case_sensitive))
    if not patterns:
        raise ValueError(
            "characters requires at least one name or alias pattern "
            "(no NER — the caller supplies the names)"
        )

    results: list[CharacterPresence] = []
    chapter_prose = [(number, prose_text(body, _front_matter=False)) for number, _title, body in chapters]
    aligned = _paragraph_starts(paragraphs, chapter_prose) if paragraphs else {}
    for label, aliases in patterns.items():
        per_chapter: dict[int, int] = {}
        for number, clean in chapter_prose:
            spans = _mention_spans(clean, aliases)
            if not spans:
                continue
            per_chapter[number] = len(spans)
            if number in aligned:
                starts, indices = aligned[number]
                hits = _mention_paragraphs(spans, starts, indices, paragraphs)
                if hits:
                    locations.setdefault(label, {})[number] = hits
        present = sorted(per_chapter)
        first = present[0] if present else None
        last = present[-1] if present else None
        longest_gap = 0
        if present:
            for left, right in pairwise(present):
                longest_gap = max(longest_gap, right - left - 1)
        results.append(
            CharacterPresence(
                name=label,
                mentions=sum(per_chapter.values()),
                chapters_present=present,
                first_chapter=first,
                last_chapter=last,
                longest_gap=longest_gap,
                per_chapter=per_chapter,
            )
        )
    results.sort(key=lambda item: (-item.mentions, item.name))
    return results


def _pov_gap_metrics(pov_chapters: list[int], total_chapters: int) -> dict[str, Any]:
    """Compute chapter-absence gaps for one character's declared POV chapters."""
    gaps: list[dict[str, Any]] = []
    for left, right in pairwise(pov_chapters):
        span = right - left - 1
        if span > 0:
            gaps.append({
                "from_chapter": left,
                "to_chapter": right,
                "gap_chapters": span,
                "missing_chapters": list(range(left + 1, right)),
            })
    return {
        "pov_gaps": gaps,
        "pov_longest_gap": max((g["gap_chapters"] for g in gaps), default=0),
        "pov_leading_gap": (pov_chapters[0] - 1) if pov_chapters else 0,
        "pov_trailing_gap": (total_chapters - pov_chapters[-1]) if (pov_chapters and total_chapters) else 0,
        "pov_share": round(len(pov_chapters) / total_chapters, 4) if total_chapters else 0.0,
    }


def pov_chapters_map(declared_pov: Mapping[str, Sequence[int]]) -> dict[int, list[str]]:
    """Invert character -> declared POV chapters into chapter -> sorted character names."""
    by_chapter: dict[int, list[str]] = {}
    for name in sorted(declared_pov):
        for chapter_num in declared_pov[name]:
            by_chapter.setdefault(chapter_num, []).append(name)
    return by_chapter


def reader_character_report(
    text: str, selection: ResolvedCharacters, config: CorpusConfig, paragraphs: Sequence[ParagraphProfile],
) -> dict[str, Any] | None:
    """Supply private paragraph positions only to the reader, never to report exports."""
    if not selection.names:
        return None
    return presence_report(
        text, selection.names, config, declared_pov=selection.declared_pov, _reader_paragraphs=paragraphs,
    )


def presence_report(
    text: str,
    names: Mapping[str, str] | Sequence[str],
    config: CorpusConfig | None = None, *,
    declared_pov: Mapping[str, Sequence[int]] | None = None,
    case_sensitive: bool = False,
    _include_narrator_and_interactions: bool = True,
    _reader_paragraphs: Sequence[ParagraphProfile] = (),
) -> dict[str, Any]:
    """Name-mention report preserving legacy presence keys and separate POV metadata.

    Raises ``ValueError`` when ``names`` is empty — there is no NER.
    """
    config = config or CorpusConfig()
    chapters = split_chapters(text, config)
    locations: dict[str, dict[int, list[int]]] = {}
    figures = _measure_presence(chapters, names, case_sensitive, _reader_paragraphs, locations)
    declared = declared_pov or {}
    if set(declared) - {figure.name for figure in figures}:
        raise ValueError("Declared POV must identify a selected character")
    numbers = {number for number, _title, _body in chapters}
    total_chapters = len(chapters)
    result = []
    covered_pov_chapters: set[int] = set()
    declared_figures = 0
    for figure in figures:
        item = figure.to_dict(total_chapters)
        if figure.name in locations:
            item["reader_paragraphs"] = locations[figure.name]
        if figure.name in declared:
            values = list(declared[figure.name])
            if any(type(number) is not int or number not in numbers for number in values):
                raise ValueError(f"Declared POV chapters no longer match this manuscript: {figure.name}")
            if len(values) != len(set(values)):
                raise ValueError("Declared POV chapter numbers must not repeat")
            sorted_pov = sorted(values)
            item["declared_pov_chapters"] = sorted_pov
            item.update(_pov_gap_metrics(sorted_pov, total_chapters))
            covered_pov_chapters.update(sorted_pov)
            declared_figures += 1
        result.append(item)
    voices = character_voice_profiles(
        text, names, config, case_sensitive=case_sensitive,
        _include_narrator_and_interactions=_include_narrator_and_interactions,
    )
    return {
        "chapters": total_chapters,
        "figures": result,
        "character_voices": voices,
        **({"character_interactions": voices["character_interactions"]}
           if _include_narrator_and_interactions else {}),
        "pov_summary": {
            "declared_figures": declared_figures,
            "pov_coverage_chapters": sorted(covered_pov_chapters),
            "chapters_without_declared_pov": (
                sorted(numbers - covered_pov_chapters) if declared_figures > 0 else []
            ),
        },
    }
