"""Language-specific project spellings and non-destructive proofreading review."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from typing import Any

from .status import LANGUAGE_CODES

MAX_FORMS = 5000
MAX_LENGTH = 100
JOINERS = frozenset("-\u2010\u2011'’")
LANGUAGES = tuple(key for key in LANGUAGE_CODES if key != "generic")


def _part(char: str) -> bool:
    return char.isalnum() or unicodedata.category(char).startswith("M")


def _valid_form(form: str) -> bool:
    if not 0 < len(form) <= MAX_LENGTH or not any(c.isalpha() for c in form):
        return False
    return form[0].isalnum() and all(
        _part(c) or (c in JOINERS and i + 1 < len(form) and form[i + 1].isalnum())
        for i, c in enumerate(form)
    )


def parse_word_bank(raw: object) -> dict[str, list[str]]:
    """Retain exact forms in entry order. Never expand a form into a term search."""
    if not isinstance(raw, Mapping):
        raise ValueError("word_bank must be a language table")
    result: dict[str, list[str]] = {}
    for language, forms in raw.items():
        if language not in LANGUAGES or not isinstance(forms, list) or len(forms) > MAX_FORMS:
            raise ValueError(f"word_bank requires up to {MAX_FORMS} forms per supported language")
        unique: dict[str, None] = {}
        for index, value in enumerate(forms, 1):
            form = unicodedata.normalize("NFC", value) if isinstance(value, str) else ""
            if not _valid_form(form):
                raise ValueError(f"word_bank.{language} entry {index} must be one word of up to {MAX_LENGTH} characters")
            unique[form] = None
        result[language] = list(unique)
    return result


def word_bank_schema() -> dict[str, Any]:
    return {
        "type": "object", "propertyNames": {"enum": list(LANGUAGES)},
        "additionalProperties": {"type": "array", "maxItems": MAX_FORMS, "items": {"type": "string", "minLength": 1}},
        "description": "Exact NFC spellings (one word, up to 100 characters), including explicit inflections.",
    }


def _attached(side: str) -> bool:
    """Check the nearest neighbour first, including internal apostrophes and hyphens."""
    return bool(side) and (
        _part(side[0]) or side[0] == "_" or (side[0] in JOINERS and len(side) > 1 and _part(side[1]))
    )


def _approved(context: object, accepted: frozenset[str]) -> bool:
    if not isinstance(context, dict) or not isinstance(context.get("text"), str):
        return False
    start, length = context.get("offset"), context.get("length")
    if type(start) is not int or type(length) is not int or start < 0 or length <= 0:
        return False
    # LanguageTool Java offsets count UTF-16 units. Split before normalization.
    try:
        data = context["text"].encode("utf-16-le")
        end = 2 * (start + length)
        if end > len(data):
            return False
        word = data[start * 2:end].decode("utf-16-le")
        if unicodedata.normalize("NFC", word) not in accepted:
            return False
        before = data[:start * 2].decode("utf-16-le")
        after = data[end:].decode("utf-16-le")
    except UnicodeError:
        return False
    return not _attached(before[-2:][::-1]) and not _attached(after)


def review_word_bank(bank: object, language: str, report: object) -> dict[str, Any]:
    """Partition an imported check by index. Never modify the report or manuscript."""
    if language not in LANGUAGES or not isinstance(report, dict):
        raise ValueError("Select a supported language and a check report")
    metadata = report.get("language")
    code = metadata.get("code") if isinstance(metadata, dict) else None
    if not isinstance(code, str) or code.split("-")[0] != language:
        raise ValueError("Check report language does not match the word bank")
    matches = report.get("matches")
    if not isinstance(matches, list) or any(not isinstance(item, dict) for item in matches):
        raise ValueError("Expected a check report with a matches array")
    accepted = frozenset(parse_word_bank(bank).get(language, ()))
    approved = []
    for index, match in enumerate(matches):
        rule = match.get("rule")
        if not isinstance(rule, dict) or rule.get("issueType") != "misspelling":
            continue
        category = rule.get("category")
        if not isinstance(category, dict) or category.get("id") != "TYPOS":
            continue
        context = match.get("context")
        if (isinstance(context, dict) and type(match.get("length")) is int
                and match["length"] == context.get("length") and _approved(context, accepted)):
            approved.append(index)
    return {"schema_version": "word-bank-review/1", "approved_indices": approved, "total": len(matches)}
