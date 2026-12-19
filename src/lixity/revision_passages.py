"""Aggregate local revision evidence without returning historical prose."""

from __future__ import annotations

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
        if len(left) == len(right) > 1:
            row["scenes"] = [[i, measures(x), measures(y)]
                             for i, (x, y) in enumerate(zip(left, right, strict=True), 1) if x != y]
        for op, i, j, k, end in SequenceMatcher(None, a, b).get_opcodes():
            if op != "equal":
                row["edits"].append([i, j, k, end, len(word.findall(" ".join(a[i:j]))),
                                     len(word.findall(" ".join(b[k:end])))])
    return rows
