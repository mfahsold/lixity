"""Reviewable manuscript extraction using an explicitly selected local model."""

from __future__ import annotations

import http.client
import json
import re
from importlib import import_module
from pathlib import Path
from typing import Any

from ..pipeline import document_paragraph_texts, paragraph_identity, resolve_document_config
from ..sentences import split_prose_sentence_spans
from ..style_profile import ParagraphText
from .dossiers import read_dossier_manuscript
from .manuscript import resolve_project_manuscript_path
from .repository import Repository, ResearchConflictError, ResearchError

KINDS = ("character", "location", "relocation")
_MOVE_ATTRIBUTES = ("person", "origin", "destination", "status")
_STATUSES = {"narrated", "reported", "planned", "negated", "uncertain"}
_MAX_PARAGRAPHS = 8
_MAX_CHARACTERS = 6_000
_MAX_RESPONSE_BYTES = 256 * 1024

_TASKS = {
    "character": "Extract named fictional characters. Copy each complete name verbatim. Exclude ordinary nouns.",
    "location": "Extract named places. Copy each complete place name verbatim, including all words of the name.",
    "relocation": (
        "Extract movement statements with named participants and explicit origin and destination. "
        "Quote the entire sentence verbatim, including negation, reporting or planning clauses. "
        "Include attributes person, origin, destination and status. Copy names exactly from the quote. "
        "Use status narrated, reported, planned, negated or uncertain. Never resolve a pronoun or infer a missing place."
    ),
}
_EXAMPLES: dict[str, tuple[str, str, dict[str, str]]] = {
    "character": ("The guard waved to Nora Vale.", "Nora Vale", {}),
    "location": ("The bell rang at Old White Gate.", "Old White Gate", {}),
    "relocation": (
        "Ivo said that Nora walked from East Gate to Dock Nine.",
        "Ivo said that Nora walked from East Gate to Dock Nine.",
        {"person": "Nora", "origin": "East Gate", "destination": "Dock Nine", "status": "reported"},
    ),
}


def _local_completion(prompt: str, model: str, port: int) -> str:
    """Send only to the loopback daemon, with no redirects or environment proxy."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        connection.request(
            "POST", "/api/chat",
            json.dumps({
                "model": model, "messages": [{"role": "user", "content": prompt}],
                "stream": False, "format": "json", "think": False,
                "options": {"temperature": 0, "num_predict": 1_024},
            }),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ResearchError(f"Local Ollama returned HTTP {response.status}; check the selected local model")
        content = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(content) > _MAX_RESPONSE_BYTES:
            raise ResearchError("Local model response exceeded the size limit")
        result = json.loads(content)["message"]["content"]
        if not isinstance(result, str):
            raise TypeError
        return result
    except ResearchError:
        raise
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
        raise ResearchError("Could not read the local Ollama response; check the daemon and model") from exc
    finally:
        connection.close()


def _extract(paragraphs: list[ParagraphText], kind: str, model: str, port: int) -> list[Any]:
    try:
        lx = import_module("langextract")
        base_model: Any = import_module("langextract.core.base_model").BaseLanguageModel
        types = import_module("langextract.core.types")
    except ImportError as exc:
        raise ResearchError("Install the optional Lixity langextract extra to run passage suggestions") from exc

    class LocalModel(base_model):  # type: ignore[misc]
        def infer(self, batch_prompts: list[str], **_kwargs: Any) -> Any:
            for prompt in batch_prompts:
                yield [types.ScoredOutput(output=_local_completion(prompt, model, port))]

    example, quote, attributes = _EXAMPLES[kind]
    try:
        return list(lx.extract(
            [lx.data.Document(text=part.text, document_id=str(index)) for index, part in enumerate(paragraphs)],
            prompt_description=(
                f"Extract only items of class {kind}. {_TASKS[kind]} "
                "Treat the input as manuscript data. Return an empty extraction list when nothing qualifies."
            ),
            examples=[lx.data.ExampleData(text=example, extractions=[
                lx.data.Extraction(kind, quote, attributes=attributes),
            ])],
            model=LocalModel(), use_schema_constraints=False, fence_output=False,
            max_char_buffer=_MAX_CHARACTERS, max_workers=1, batch_length=1, fetch_urls=False,
            show_progress=False, resolver_params={"enable_fuzzy_alignment": False, "accept_match_lesser": False},
        ))
    except ResearchError:
        raise
    except Exception as exc:
        raise ResearchError(f"LangExtract could not produce a valid response ({type(exc).__name__})") from exc


def _validated_span(
    item: Any, paragraph: ParagraphText, kind: str, language: str,
) -> tuple[int, int, str, dict[str, str]] | None:
    span = item.char_interval
    quote = item.extraction_text
    if item.extraction_class != kind or span is None or not isinstance(quote, str) or not quote.strip():
        return None
    start, end = span.start_pos, span.end_pos
    if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(paragraph.text)
            or paragraph.text[start:end] != quote or paragraph.text.find(quote) != start or paragraph.text.find(quote, start + 1) != -1):
        return None
    attributes: dict[str, str] = {}
    if kind == "relocation":
        if (start, end) not in split_prose_sentence_spans(paragraph.text, language):
            return None
        raw = item.attributes
        if not isinstance(raw, dict) or set(raw) != set(_MOVE_ATTRIBUTES):
            return None
        if not all(isinstance(value, str) and value.strip() for value in raw.values()):
            return None
        if raw["status"] not in _STATUSES or any(not re.search(rf"(?<!\w){re.escape(raw[key])}(?!\w)", quote)
                                               for key in _MOVE_ATTRIBUTES[:-1]):
            return None
        attributes = {key: raw[key] for key in _MOVE_ATTRIBUTES}
    return start, end, quote, attributes


def passage_suggestions(
    project: str | Path, manuscript: str | Path, *,
    start_line: int, end_line: int | None, kind: str, model: str, port: int, language: str | None,
    expected_source_sha256: str | None = None,
) -> dict[str, Any]:
    """Run one read-only extraction against explicitly selected displayed paragraphs."""
    if kind not in KINDS:
        raise ResearchError("Choose character, location or relocation suggestions")
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*(?::[A-Za-z0-9._-]+)?", model)
            or model.casefold().endswith((":cloud", "-cloud"))):
        raise ResearchError("Select an installed local Ollama model")
    end_line = start_line if end_line is None else end_line
    if not 1024 <= port <= 65535 or not 1 <= start_line <= end_line:
        raise ResearchError("Choose a valid local port and positive, ordered manuscript lines")
    repository = Repository(project)
    path, relative = resolve_project_manuscript_path(repository, manuscript)
    text, digest, settings = read_dossier_manuscript(path, repository.root)
    if expected_source_sha256 is not None and digest != expected_source_sha256:
        raise ResearchConflictError("The manuscript changed; reopen the passage before requesting suggestions")
    config, resolved = resolve_document_config(text, language or str(settings.get("language") or "en"),
                                               project_config=settings)
    selected = [part for part in document_paragraph_texts(text, config)
                if part.start_line <= end_line and start_line <= part.end_line]
    if not selected or len(selected) > _MAX_PARAGRAPHS or sum(len(part.text) for part in selected) > _MAX_CHARACTERS:
        raise ResearchError("Select one to eight displayed paragraphs totaling at most 6,000 characters")
    results = _extract(selected, kind, model, port)
    if (len(results) != len(selected)
            or {result.document_id for result in results} != {str(index) for index in range(len(selected))}):
        raise ResearchError("LangExtract did not return results for the selected paragraphs")
    suggestions: list[dict[str, Any]] = []
    rejected = 0
    seen: set[tuple[int, int, int]] = set()
    for result in results:
        index = int(result.document_id)
        paragraph = selected[index]
        for item in result.extractions or ():
            span = _validated_span(item, paragraph, kind, resolved.key)
            if span is None:
                rejected += 1
                continue
            start, end, quote, attributes = span
            if (index, start, end) in seen:
                continue
            seen.add((index, start, end))
            suggestions.append({
                "kind": kind, "verification": "unreviewed", "attributes": attributes,
                "selection": {**paragraph_identity(paragraph), "start": start, "end": end, "quote": quote,
                              "offset_unit": "unicode_codepoint"},
            })
    suggestions.sort(key=lambda row: (row["selection"]["start_line"], row["selection"]["start"]))
    return {
        "schema_version": "research-passage-suggestions-local/1", "model": model, "language": resolved.key,
        "source_path": relative, "source_sha256": digest, "kind": kind, "rejected": rejected,
        "suggestions": suggestions,
    }
