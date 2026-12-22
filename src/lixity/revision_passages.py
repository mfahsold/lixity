"""Aggregate local revision evidence without returning historical prose."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from difflib import SequenceMatcher
from hashlib import sha256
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


def _align_scenes(left: list[tuple[str, ...]], right: list[tuple[str, ...]],
                  ) -> list[tuple[list[int], list[int], list[int]]]:
    """Connect scenes and retain the first supporting current paragraph per destination."""
    def owners(scenes: list[tuple[str, ...]]) -> dict[str, dict[int, int]]:
        result: dict[str, dict[int, int]] = defaultdict(dict)
        ordinal = 0
        for scene, paragraphs in enumerate(scenes, 1):
            for paragraph in paragraphs:
                if paragraph.strip():
                    result[paragraph].setdefault(scene, ordinal)
                ordinal += 1
        return result

    old, new = owners(left), owners(right)
    links: dict[int, set[int]] = defaultdict(set)
    reverse: dict[int, set[int]] = defaultdict(set)
    witnesses: dict[int, int] = {}
    for paragraph, positions in old.items():
        destinations = new.get(paragraph, {})
        if len(positions) == len(destinations) == 1:
            i = next(iter(positions))
            j, ordinal = next(iter(destinations.items()))
            links[i].add(j)
            reverse[j].add(i)
            witnesses[j] = min(witnesses.get(j, ordinal), ordinal)
    pairs = []
    for i in sorted(links):
        targets = sorted(links[i])
        origins = sorted(reverse[targets[0]])
        if i != origins[0] or any(links[k] != links[i] for k in origins):
            continue
        if any(reverse[k] != reverse[targets[0]] for k in targets):
            continue
        if origins != targets and min(len(origins), len(targets)) == 1:
            pairs.append((origins, targets, [witnesses[j] for j in targets]))
    return pairs


def _structural_rows(left: list[str], right: list[str], current: tuple[str, ...],
                     config: CorpusConfig, language: ResolvedLanguage,
                     measures: Callable[[str], list[int | float | None]],
                     ) -> tuple[list[list[Any]], list[list[tuple[int, str]]]]:
    if max(len(left), len(right)) < 2:
        return [], []
    old, new = ([quoted_prose(body, config, language=language, chapter_body=True).parts
                 for body in scenes] for scenes in (left, right))
    # The scene-local projection need not have the same paragraph boundaries.
    addressable = tuple(p for scene in new for p in scene) == current
    alignments: list[list[Any]] = []
    witnesses: list[list[tuple[int, str]]] = []
    for origins, targets, ordinals in _align_scenes(old, new):
        alignments.append([origins, targets, measures("\n\n".join(left[i-1] for i in origins)),
                           measures("\n\n".join(right[j-1] for j in targets))])
        witnesses.append([(i, sha256(current[i].encode("utf-8")).hexdigest()) for i in ordinals]
                         if addressable else [])
    return alignments, witnesses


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
        alignments, witnesses = _structural_rows(left, right, b, config, language, measures)
        row["alignments"] = alignments
        if any(witnesses):
            row["alignment_witnesses"] = witnesses
        if len(left) == len(right) > 1:
            row["scenes"] = [[i, measures(x), measures(y)]
                             for i, (x, y) in enumerate(zip(left, right, strict=True), 1) if x != y]
        for op, i, j, k, end in SequenceMatcher(None, a, b).get_opcodes():
            if op != "equal":
                row["edits"].append([i, j, k, end, len(word.findall(" ".join(a[i:j]))),
                                     len(word.findall(" ".join(b[k:end])))])
    return rows
