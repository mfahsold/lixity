"""Aggregate local revision evidence without returning historical prose."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from difflib import SequenceMatcher
from typing import Any

from .language import ResolvedLanguage, compile_word_pattern
from .manuscript_editing import _chapter_signature, _match_chapters
from .markdown_parser import split_chapters, split_scenes
from .models import CorpusConfig
from .quotation_projection import quoted_prose


def _units(text: str, config: CorpusConfig, language: ResolvedLanguage) -> list[dict[str, Any]]:
    word = compile_word_pattern(language.word_regex)
    units = []
    for num, title, body in split_chapters(text, config):
        prose = quoted_prose(body, config, language=language, chapter_body=True)
        signature, digest = _chapter_signature([w.lower() for w in word.findall(prose.text)])
        units.append({"num": num, "title": title, "body": body, "parts": prose.parts, "sig": signature, "text_hash": digest})
    return units


def _align_scenes(left: list[str], right: list[str], config: CorpusConfig,
                  language: ResolvedLanguage) -> list[tuple[list[int], list[int]]]:
    """Connect scene positions only through unambiguous preserved paragraphs."""
    def owners(parts: list[str]) -> dict[str, set[int]]:
        result: dict[str, set[int]] = defaultdict(set)
        for i, body in enumerate(parts, 1):
            for paragraph in quoted_prose(body, config, language=language, chapter_body=True).parts:
                if paragraph.strip():
                    result[paragraph].add(i)
        return result

    old, new = owners(left), owners(right)
    links: dict[int, set[int]] = defaultdict(set)
    reverse: dict[int, set[int]] = defaultdict(set)
    for paragraph, positions in old.items():
        destinations = new.get(paragraph, set())
        if len(positions) == len(destinations) == 1:
            i, j = next(iter(positions)), next(iter(destinations))
            links[i].add(j)
            reverse[j].add(i)
    pairs = []
    for i in sorted(links):
        targets = sorted(links[i])
        origins = sorted(reverse[targets[0]])
        if i != origins[0] or any(links[k] != links[i] for k in origins):
            continue
        if any(reverse[k] != reverse[targets[0]] for k in targets):
            continue
        if origins != targets and min(len(origins), len(targets)) == 1:
            pairs.append((origins, targets))
    return pairs


def _structural_rows(left: list[str], right: list[str], config: CorpusConfig,
                 language: ResolvedLanguage, measures: Callable[[str], list[int | float | None]]) -> list[list[Any]]:
    if max(len(left), len(right)) < 2:
        return []
    return [
        [origins, targets, measures("\n\n".join(left[i-1] for i in origins)),
         measures("\n\n".join(right[j-1] for j in targets))]
        for origins, targets in _align_scenes(left, right, config, language)
    ]


def revision_passages(before: str, after: str, config: CorpusConfig,
                      language: ResolvedLanguage) -> list[dict[str, Any]]:
    """Compare matched chapters, ordinal scene slots and contiguous paragraph edits."""
    old, new = (_units(t, config, language) for t in (before, after))
    word = compile_word_pattern(language.word_regex)

    def measures(body: str) -> list[int | float | None]:
        prose = quoted_prose(body, config, language=language, chapter_body=True)
        sizes = [len(word.findall(prose.text[a:b])) for a, b in prose.sentence_spans]
        lengths = [size for size in sizes if size]
        n = len(lengths)
        short = sum(size <= config.short_sentence_max for size in lengths)
        return [sum(lengths), n, sum(lengths) / n if n else None, 100 * short / n if n else None]

    rows = []
    for current, (prior, status) in zip(new, _match_chapters(old, new), strict=True):
        row: dict[str, Any] = {"n": current["num"], "status": status}
        rows.append(row)
        if prior is None:
            continue
        a, b = prior["parts"], current["parts"]
        row.update(previous=prior["num"], counts=[len(a), len(b)], edits=[], scenes=[])
        if a == b and prior["body"] == current["body"]:
            continue
        row["metrics"] = [measures(prior["body"]), measures(current["body"])]
        left, right = (split_scenes(unit["body"])[0] for unit in (prior, current))
        row["slots"] = [len(left), len(right)]
        row["alignments"] = _structural_rows(left, right, config, language, measures)
        if len(left) == len(right) > 1:
            row["scenes"] = [[i, measures(x), measures(y)]
                             for i, (x, y) in enumerate(zip(left, right, strict=True), 1) if x != y]
        for op, i, j, k, end in SequenceMatcher(None, a, b).get_opcodes():
            if op != "equal":
                row["edits"].append([i, j, k, end, len(word.findall(" ".join(a[i:j]))),
                                     len(word.findall(" ".join(b[k:end])))])
    return rows
