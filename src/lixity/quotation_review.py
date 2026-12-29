"""Review individual marked passages without modifying the counted prose."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any, Literal, cast, get_args

from pydantic import Field

from .config import read_explicit_project_config
from .io import FileUtils
from .language import compile_word_pattern
from .manuscript_editions import edition_settings
from .markdown_parser import parse_markdown_blocks, strip_inline_markup
from .pipeline import profile_document, resolve_document_config
from .quotation_projection import physical_projection
from .research.models import Digest, StrictModel
from .research.repository import Repository, ResearchConflictError
from .review_identity import review_digest as _hash
from .style_fingerprint import FingerprintThresholds
from .workspace import resolve_manuscript_target

Category = Literal[
    "speech", "thought", "written", "book", "music", "lyrics", "work", "emphasis", "other", "unclear"
]
CATEGORIES: tuple[str, ...] = get_args(Category)
LIMIT = 4 * 1024 * 1024


def decision_path(source: str) -> str:
    return f"quotation-reviews/{_hash(source)}.json"


# Only explicit nearby cues suggest a reading. No cue is a decision.
_CUES = {
    "de": (
        "buch roman las lese buchtitel",
        "lied song musiktitel album track musik songs lieder",
        "film serie kinofilm",
        "dachte überlegte",
        "brief schrieb nachricht beschriftung schild sms",
        "sagte fragte antwortete",
        "liedtext songtext liedzeile refrain",
    ),
    "en": (
        "book novel read",
        "song album track",
        "film movie series",
        "thought wondered",
        "letter wrote",
        "said asked replied",
        "lyrics lyric chorus",
    ),
    "es": (
        "libro novela leí",
        "canción álbum",
        "película serie",
        "pensé pensó",
        "carta escribió",
        "dijo preguntó",
    ),
    "fr": (
        "livre roman lu",
        "chanson album",
        "film série",
        "pensai pensa",
        "lettre écrivit",
        "dit demanda",
    ),
    "it": (
        "libro romanzo letto",
        "canzone album",
        "film serie",
        "pensai pensò",
        "lettera scrisse",
        "disse chiese",
    ),
    "pt": (
        "livro romance li",
        "canção música álbum",
        "filme série",
        "pensei pensou",
        "carta escreveu",
        "disse perguntou",
    ),
    "nl": (
        "boek roman las",
        "lied nummer album",
        "film serie",
        "dacht",
        "brief schreef",
        "zei vroeg",
    ),
}


class Decisions(StrictModel):
    schema_version: Literal["lixity-quotation-decisions/1"] = "lixity-quotation-decisions/1"
    sources: dict[Digest, dict[Digest, Category]]
    previous: dict[Digest, Category | None] = Field(default_factory=dict)


def read_decisions(repo: Repository, relative: str) -> Decisions:
    try:
        raw = repo.read(repo.safe(repo.root / decision_path(relative)), maximum=LIMIT)
    except FileNotFoundError:
        return Decisions(sources={})
    try:
        state = Decisions.model_validate_json(raw)
        if set(state.sources) - {_hash(relative)}:
            raise ValueError("Unexpected edition")
        return state
    except ValueError:
        raise ValueError("Invalid quotation review state") from None


def _rules(language: str, settings: dict[str, Any]) -> dict[str, str]:
    cues = {
        key: words.split()
        for key, words in zip(
            ("book", "music", "work", "thought", "written", "speech", "lyrics"),
            _CUES.get(language, ()),
            strict=False,
        )
    }
    custom = settings.get("quotation_cues", {})
    if not isinstance(custom, dict) or not isinstance(custom.get(language, {}), dict):
        raise ValueError("Invalid project quotation cues")
    cues.update(custom.get(language, {}))
    result: dict[str, str] = {}
    for kind, terms in cues.items():
        if kind not in CATEGORIES or not isinstance(terms, list):
            raise ValueError("Expected a list of quotation cues for a known category")
        for term in terms:
            if not isinstance(term, str) or not term.isalpha() or term.casefold() in result:
                raise ValueError("Quotation cues must be unique individual words")
            result[term.casefold()] = kind
    return result


_ITALIC = re.compile(r"(?<![\w*_])([*_])([^*_]+?)\1(?![\w*_])")
_TITLE = re.compile(r'[„“«»"]([^„“”«»"]+)[“”«»"]|(?<![*_])([*_])([^*_]+)\2(?![*_])')
_WORKS = {"music", "book", "work"}


def _key(value: str) -> str:
    return " ".join(value.casefold().split())


def _references(blocks: list[dict[str, Any]], rules: dict[str, str]) -> dict[str, set[tuple[str, str, str]]]:
    """Index labelled references within this edition, retaining the actual cue."""
    index: dict[str, set[tuple[str, str, str]]] = {}
    heading = ""
    for block in blocks:
        kind, raw = block["type"], block.get("text", "")
        if kind.startswith("h") and kind[1:].isdigit():
            heading = raw if rules.get(_key(raw)) in _WORKS else ""
            continue
        if kind not in {"footnote_def", "p", "list_item"}:
            continue
        match = _TITLE.search(raw)
        pair = re.split(r"\s+[–—-]\s+|:\s+", raw, maxsplit=1)
        if not match and len(pair) != 2:
            continue
        outside = _TITLE.sub(" ", raw)
        cues = [word for word in re.findall(r"[^\W\d_]+", outside) if rules.get(_key(word)) in _WORKS]
        if not cues and heading:
            cues = [heading]
        if not cues or (not heading and kind == "p" and len(pair) != 2):
            continue
        title = (match[1] or match[3]) if match else re.split(r"\s*[(,;]", pair[1])[0].rstrip(".")
        artist = pair[0].strip() if len(pair) == 2 and (not match or match.start() >= len(pair[0])) else ""
        for cue in cues:
            index.setdefault(_key(title), set()).add((rules[_key(cue)], cue, artist))
    return index


def _suggest(
    quote: str, before: str, after: str, rules: dict[str, str],
    references: dict[str, set[tuple[str, str, str]]],
) -> tuple[str | None, str]:
    left = re.findall(r"[^\W\d_]+", before)
    cue = left[-1] if left and left[-1].casefold() in rules else ""
    suggestion = rules.get(cue.casefold())
    if not suggestion:
        right = re.match(r'^[”’“»«"\u203a\u2039,\s]+([^\W\d_]+)', after)
        if right and rules.get(right[1].casefold()) in ("thought", "speech", "written"):
            cue, suggestion = right[1], rules[right[1].casefold()]
    refs = references.get(_key(quote), set())
    context = _key(before + " " + after)
    matches = {ref for ref in refs if ref[2] and _key(ref[2]) in context}
    candidates = matches or refs
    if not suggestion and len({ref[0] for ref in candidates}) == 1:
        suggestion, cue, artist = min(candidates)
        if artist:
            cue = f"{artist} · {cue}"
    return suggestion, cue


def _report(root: Path, source: Path, language: str | None) -> dict[str, Any]:
    relative = source.relative_to(root).as_posix()
    settings = read_explicit_project_config(root)
    edition = edition_settings(source, settings, root=root)
    text, digest = FileUtils.read_source_snapshot(str(source))
    config, resolved = resolve_document_config(
        text, language or edition.get("language", "en"), project_config=edition
    )
    rules = _rules(resolved.key, settings)
    blocks = parse_markdown_blocks(text, config, _quote_lines=True)
    references = _references(blocks, rules)
    by_line = {b["start_line"]: b for b in blocks if b["type"] in {"p", "list_item"}}
    word_pattern = compile_word_pattern(resolved.word_regex)
    evidence: dict[int, Any] = {}
    paragraphs, _ = profile_document(
        text, config, FingerprintThresholds(), evidence=evidence, include_reader_details=True, _blocks=blocks
    )
    signatures = [_hash([p.chapter_title, p.text]) for p in paragraphs]
    repeated = Counter(signatures)
    rows: list[dict[str, Any]] = []
    words = marked = 0
    for i, p in enumerate(paragraphs):
        layer = evidence[i]["layers"]["dialogue"]
        if layer["count"] is None:
            raise ValueError("Quotation measurement unavailable for this profile")
        words += p.words
        marked += layer["count"]
        # Never silently transfer an ambiguous duplicate to a different occurrence.
        anchor = signatures[i] if repeated[signatures[i]] == 1 else _hash([digest, i])
        spans = list(layer["spans"])
        block = by_line[p.start_line]
        raw = block["text"]
        physical = physical_projection(raw, p.text, block["quote_breaks"][0], strip_inline_markup)
        for match in _ITALIC.finditer(raw):
            title = match[2].strip()
            if not title:
                continue
            start = len(strip_inline_markup(raw[:match.start()] + "|")) - 1
            end = start + len(title)
            if p.text[start:end] != title or any(s["start"] < end and start < s["end"] for s in spans):
                continue
            count = len(word_pattern.findall(title))
            if count:
                spans.append({"start": start, "end": end, "count": count, "italic": True})
        for span in sorted(spans, key=lambda s: s["start"]):
            start, end = span["start"], span["end"]
            quote = p.text[start:end]
            before = p.text[max(0, start - 80) : start]
            after = p.text[end : end + 80]
            suggestion, cue = _suggest(quote, before, after, rules, references)
            italic = span.get("italic", False)
            if italic and suggestion not in _WORKS:
                continue
            identity = _hash([relative, resolved.key, anchor, start, end, quote, span["count"]])
            rows.append(
                {
                    "id": identity,
                    "chapter": p.chapter_num,
                    "paragraph": i,
                    "line": p.start_line + physical.count("\n", 0, start),
                    "italic": italic,
                    "start": start,
                    "end": end,
                    "quote": quote,
                    "before": before,
                    "after": after,
                    "words": span["count"],
                    "suggestion": suggestion,
                    "cue": cue,
                }
            )
    return {
        "schema_version": "lixity-quotation-review/1",
        "source_sha256": digest,
        "source_key": _hash(relative),
        "settings_sha256": _hash(settings),
        "language": resolved.key,
        "categories": CATEGORIES,
        "words": words,
        "marked_words": marked,
        "passages": rows,
    }


def _summarize(report: dict[str, Any], state: Decisions) -> dict[str, Any]:
    decisions = state.sources.get(report["source_key"], {})
    by_kind = dict.fromkeys(CATEGORIES, 0)
    confirmed: dict[str, set[str]] = {}
    for row in report["passages"]:
        choice = decisions.get(row["id"])
        if choice:
            confirmed.setdefault(_key(row["quote"]), set()).add(choice)
    completed = 0
    pending = 0
    for row in report["passages"]:
        row["category"] = decisions.get(row["id"])
        row["can_undo"] = row["id"] in state.previous
        if row.pop("confirmed_elsewhere", False):
            row["suggestion"] = None
            row["cue"] = ""
        known = confirmed.get(_key(row["quote"]), set())
        if not row["suggestion"] and not row["category"] and len(known) == 1 and known <= _WORKS:
            row["suggestion"] = next(iter(known))
            row["cue"] = row["quote"]
            row["confirmed_elsewhere"] = True
        if not row["category"]:
            pending += row["words"]
        if row["category"]:
            by_kind[row["category"]] += row["words"]
            completed += 1
    report["revision"] = _hash(
        [
            report["source_sha256"],
            report["settings_sha256"],
            report["source_key"],
            report["language"],
            state.model_dump(),
            [row["id"] for row in report["passages"]],
        ]
    )
    report["marked_pct"] = (
        100 * report["marked_words"] / report["words"] if report["words"] else None
    )
    report["categorized_pct"] = {
        key: 100 * n / report["words"] if report["words"] else None for key, n in by_kind.items()
    }
    report.update(
        completed=completed,
        unmatched=len(decisions) - completed,
        categorized_words=by_kind,
        unclassified_words=pending,
        italic_words=sum(r["words"] for r in report["passages"] if r["italic"]),
    )
    return report


def _apply_selection(state: Decisions, report: dict[str, Any], ids: list[str] | None,
                     category: str | None, revision: str | None) -> Decisions:
    if (
        not ids
        or not revision
        or category not in (*CATEGORIES, "reset", "undo")
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("Select distinct passages, a category and the reviewed revision")
    if revision != report["revision"]:
        raise ResearchConflictError("Quotation review changed. Reload before saving")
    if not set(ids) <= {row["id"] for row in report["passages"]}:
        raise ValueError("Unknown quotation selection")
    updated = state.model_copy(deep=True)
    decisions = updated.sources.setdefault(report["source_key"], {})
    for key in ids:
        if category == "undo":
            if key not in updated.previous:
                raise ValueError("No previous classification for this passage")
            value = updated.previous.pop(key)
        else:
            value = None if category == "reset" else cast(Category, category)
            if value == decisions.get(key):
                continue
            updated.previous[key] = decisions.get(key)
        if value is None:
            decisions.pop(key, None)
        else:
            decisions[key] = value
    return updated


def review_quotes(
    project: str | Path,
    *,
    manuscript: str | Path | None = None,
    language: str | None = None,
    ids: list[str] | None = None,
    category: str | None = None,
    revision: str | None = None,
    displayed_source: str | None = None,
) -> dict[str, Any]:
    """Read or atomically apply one author decision to an explicit selection."""
    workspace = resolve_manuscript_target(str(manuscript) if manuscript else None, project=project)
    repo = Repository(Path(workspace.root).resolve())
    source = repo.safe(Path(workspace.manuscript).resolve())
    relative = source.relative_to(repo.root).as_posix()
    if relative.startswith("quotation-reviews/"):
        raise ValueError("Invalid manuscript path")
    state = read_decisions(repo, relative)
    report = _summarize(_report(repo.root, source, language), state)
    if displayed_source is not None and report["source_sha256"] != displayed_source:
        raise ResearchConflictError("Refresh the manuscript before reviewing quotations")
    if ids is None and category is None and revision is None:
        return report
    updated = _apply_selection(state, report, ids, category, revision)
    raw = updated.model_dump_json().encode()
    if len(raw) > LIMIT:
        raise ValueError("Quotation review state is too large")

    def check() -> None:
        if (
            FileUtils.read_source_snapshot(str(source))[1] != report["source_sha256"]
            or _hash(read_explicit_project_config(repo.root)) != report["settings_sha256"]
            or read_decisions(repo, relative) != state
        ):
            raise ResearchConflictError("Quotation review changed. Reload before saving")

    with repo.locked():
        check()
        FileUtils.atomic_write_bytes_if_changed(
            str(repo.safe(repo.root / decision_path(relative))), raw, before_replace=check
        )
    return _summarize(report, updated)
