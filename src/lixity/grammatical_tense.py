"""Offline language-specific verb complexes over contextual syntax annotations.

Composition follows the separation of morphology and verbal periphrases in IDS
Grammis and Dönicke (2020, https://aclanthology.org/2020.tlt-1.1/). This is an
independent implementation, not that paper's evaluated system. Parser errors,
ambiguous sein-participles and unrecognized quotation formats remain explicit.
"""

from __future__ import annotations

import re
from collections import OrderedDict
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field, replace
from threading import RLock
from typing import Any

from .linguistic_models import SyntaxToken, parse_tokens, parser_language, validate_tokens
from .linguistic_models import model_identity as _parser_identity
from .quotation import QuotationAnalysis, scan_quotations
from .verb_grammar import SUPPORTED_LANGUAGES, VerbGroup, classify_german, classify_other, is_finite

POLICY = "multilingual-verb-groups/2"
_MAX_CACHE_CHARS = 1_000_000
_MAX_TEXT_CHARS = 250_000


@dataclass(frozen=True, slots=True)
class _Syntax:
    groups: tuple[VerbGroup, ...]
    # Counting offsets of modifier onset, nominal head and head end.
    nominals: tuple[tuple[int, int, int], ...]


@dataclass(slots=True)
class _DocumentSyntax:
    paragraphs: dict[tuple[str, str], _Syntax] = field(default_factory=dict)
    remaining: int = _MAX_CACHE_CHARS


_LOCK = RLock()
_CACHE: OrderedDict[tuple[str, str], _Syntax] = OrderedDict()
_document: ContextVar[_DocumentSyntax | None] = ContextVar("document_syntax", default=None)


@contextmanager
def reuse_paragraph_syntax() -> Iterator[None]:
    """Keep immutable parses across sequential passes without retaining quotation decisions."""
    if _document.get() is not None:
        yield
        return
    token = _document.set(_DocumentSyntax())
    try:
        yield
    finally:
        _document.reset(token)


def _modified_nouns(tokens: tuple[SyntaxToken, ...]) -> Iterator[tuple[int, int, int]]:
    """Require a sentence-root common noun with directly attached, preceding modifiers."""
    for index, noun in enumerate(tokens):
        if noun.pos != "NOUN" or noun.head != noun.i:
            continue
        first = index
        while first and tokens[first - 1].head == noun.i and tokens[first - 1].pos in ("DET", "ADJ", "NUM"):
            first -= 1
        if first < index:
            yield tokens[first].start, noun.start, noun.end


def _relative_clause_tokens(tokens: tuple[SyntaxToken, ...]) -> set[int]:
    """Include complements and coordinated predicates under each relative-clause head."""
    relative = {t.i for t in tokens if t.dep in ("rc", "relcl", "acl:relcl") and t.head != t.i}
    if not relative:
        return relative
    children: dict[int, list[int]] = {}
    for token in tokens:
        children.setdefault(token.head, []).append(token.i)
    pending = list(relative)
    while pending:
        for child in children.get(pending.pop(), []):
            if child not in relative:
                relative.add(child)
                pending.append(child)
    return relative


def compose_verbs(text: str, tokens: tuple[SyntaxToken, ...], language: str) -> tuple[VerbGroup, ...]:
    """Compose parser-linked auxiliaries; never join verbs by word distance."""
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported grammatical tense language: {language}")
    validate_tokens(text, tokens)
    indexed = {t.i: t for t in tokens}
    verbs = {t.i: t for t in tokens if t.pos in ("VERB", "AUX")}
    parents = {i: i for i in verbs}
    nonverbal_heads: dict[int, int] = {}
    reflexive_heads = {t.head for t in tokens if t.pos == "PRON" and t.lemma in ("se", "si", "soi")}

    def root(i: int) -> int:
        while parents[i] != i:
            i = parents[i]
        return i

    for token in verbs.values():
        parent = verbs.get(token.head)
        if parent is None:
            if token.dep.split(":", 1)[0] in ("aux", "auxpass", "cop"):
                peer = nonverbal_heads.setdefault(token.head, token.i)
                parents[root(token.i)] = root(peer)
            continue
        if parent.i == token.i:
            continue
        if (token.dep.split(":", 1)[0] in ("aux", "auxpass", "cop")
                or (language == "es" and parent.pos == "AUX" and parent.lemma == "haber"
                    and token.form == "Part" and token.dep == "obj")
                or (token.dep in ("oc", "pd") and parent.pos == "AUX")):
            parents[root(token.i)] = root(parent.i)
    groups: dict[int, list[SyntaxToken]] = {}
    for token in verbs.values():
        groups.setdefault(root(token.i), []).append(token)

    def coordination_anchor(members: list[SyntaxToken]) -> SyntaxToken | None:
        indices = {token.i for token in members}
        return min((token for token in members if token.dep in ("conj", "cj")
                    and token.head not in indices), key=lambda token: token.start, default=None)

    relative = _relative_clause_tokens(tokens)
    result: list[VerbGroup] = []
    for members in groups.values():
        effective = members
        # Coordinated participles can share an auxiliary, but finite conjuncts
        # own their own tense. TIGER uses a conjunction node between conjuncts.
        if not any(is_finite(t) for t in members):
            first = coordination_anchor(members)
            # Nested coordination A,(B,C) links C to B, whose own component
            # need not contain the shared auxiliary. Follow only coordination
            # links and stop at any finite component, including lexical ones.
            visited: set[int] = set()
            while first is not None and first.i not in visited:
                visited.add(first.i)
                governor = indexed.get(first.head)
                if first.dep == "cj" and governor and governor.pos == "CCONJ":
                    governor = indexed.get(governor.head)
                if governor is None or governor.i not in verbs:
                    break
                inherited_group = groups[root(governor.i)]
                if any(is_finite(t) for t in inherited_group):
                    effective = [*members, *(t for t in inherited_group if t.pos == "AUX")]
                    break
                first = coordination_anchor(inherited_group)
        indices = {t.i for t in effective}
        reflexive = bool(indices & reflexive_heads)
        group = classify_german(effective) if language == "de" else classify_other(effective, language, reflexive=reflexive)
        result.append(replace(group, in_relative_clause=indices <= relative))
    return tuple(sorted(result, key=lambda g: g.span))


def compose_german(text: str, tokens: tuple[SyntaxToken, ...]) -> tuple[VerbGroup, ...]:
    """German specialization of the shared dependency-component traversal."""
    return compose_verbs(text, tokens, "de")


def model_identity(name: str) -> dict[str, str]:
    return {"policy": POLICY, **_parser_identity(name)}


def _syntax(text: str, model: str) -> _Syntax:
    if len(text) > _MAX_TEXT_CHARS:
        raise ValueError("Grammatical tense input exceeds 250000 characters; split the chapter explicitly")
    key = model, text
    document = _document.get()
    if document is not None and key in document.paragraphs:
        return document.paragraphs[key]
    with _LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            result = _CACHE[key]
        else:
            language = parser_language(model)
            try:
                tokens = parse_tokens(text, model)
                groups = compose_verbs(text, tokens, language)
                result = _Syntax(groups, tuple(_modified_nouns(tokens)) if language in ("de", "en") else ())
            except Exception as exc:
                raise ValueError(f"Grammatical tense analysis failed for {model!r}; no pattern fallback was used") from exc
            while _CACHE and (sum(len(k[1]) for k in _CACHE) + len(text) > _MAX_CACHE_CHARS or len(_CACHE) >= 256):
                _CACHE.popitem(last=False)
            _CACHE[key] = result
    # Keep the first pass stable. LRU eviction here would repeat the full
    # inference pass as soon as the chapter exceeded the cache capacity.
    if document is not None and len(text) <= document.remaining and len(document.paragraphs) < 8192:
        document.paragraphs[key] = result
        document.remaining -= len(text)
    return result


def analyze_verbs(text: str, model: str) -> tuple[VerbGroup, ...]:
    """Bounded private in-memory reuse of exact input, shared by all adapters."""
    return _syntax(text, model).groups


def nominal_roots(text: str, model: str) -> tuple[tuple[int, int, int], ...]:
    """Return possible modified noun phrases from the same parse as the verb groups."""
    return _syntax(text, model).nominals


def grammatical_observation(text: str, model: str, scope: str, quotation_regex: re.Pattern[str] | None, *,
                            quotation_spans: Sequence[tuple[int, int]] | None = None,
                            unclear_spans: Sequence[tuple[int, int]] = ()) -> dict[str, Any]:
    """Keep all verb groups, scope exclusions and unresolved analyses inspectable."""
    if quotation_spans is None:
        analysis = scan_quotations(text, "generic" if quotation_regex is not None else parser_language(model),
                                   pattern=quotation_regex)
        quotation_spans, unclear_spans = analysis.quote_ranges, analysis.unclear
    groups = []
    for group in analyze_verbs(text, model):
        quoted = [any(start <= a and b <= end for start, end in quotation_spans) for a, b in group.components]
        intersects = any(a < end and b > start for a, b in group.components
                         for start, end in (*quotation_spans, *unclear_spans))
        context = "quotation" if all(quoted) else "unresolved" if intersects else "narration"
        selected = scope == "all" or context == "narration"
        bucket = ("present" if group.tense == "present" else "past" if group.tense in
                  ("preterite", "imperfect", "perfect", "pluperfect", "anterior_perfect") else None) if group.mood in ("indicative", "unmarked") else None
        groups.append({**asdict(group), "scope": context, "selected": selected, "bucket": bucket})
    return {"schema_version": "grammatical-tense/1", **model_identity(model), "scope": scope,
            "offset_unit": "counting_text_unicode_codepoint", "groups": groups}


def grammatical_parts(parts: Sequence[str], model: str, scope: str,
                      quotation_regex: re.Pattern[str] | None, *,
                      quotation: QuotationAnalysis | None = None) -> list[dict[str, Any]]:
    """Parse paragraphs consistently, resolving quotation scope across them first."""
    analysis = quotation or scan_quotations("\n\n".join(parts),
                                            "generic" if quotation_regex is not None else parser_language(model),
                                            pattern=quotation_regex)
    quotes = analysis.quote_ranges
    observations = []
    offset = 0
    for part in parts:
        local = [(max(0, start - offset), min(len(part), end - offset)) for start, end in quotes
                 if start < offset + len(part) and end > offset]
        unclear = [(max(0, start - offset), min(len(part), end - offset)) for start, end in analysis.unclear
                   if start < offset + len(part) and end > offset]
        observations.append(grammatical_observation(part, model, scope, quotation_regex,
                                                   quotation_spans=local, unclear_spans=unclear))
        offset += len(part) + 2
    return observations
