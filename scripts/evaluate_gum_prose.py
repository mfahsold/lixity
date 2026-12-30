"""Measure exact structural overlap on one explicitly selected English GUM work.

Use a local dep/GUM_fiction_{time,moon}.conllu from amir-zeldes/gum at REVISION.
GUM annotations credit https://gucorpling.org/gum/ (Zeldes 2017, CC BY 4.0).
Text terms are separate. No texts or annotations are bundled or downloaded.
Use Wells (time) for development. Reserve Lovecraft (moon) for an independent
run after decisions are fixed. Both belong to GUM's upstream training split.

Run with PYTHONPATH=src. Optionally add --model en_core_web_sm to compare an
installed local parser on the same passages. The reader cues, UD dependencies
and GDTB explicit markers use distinct definitions. These span overlaps cannot
establish semantic accuracy, self-repair recognition or a change in voice.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from lixity.linguistic_models import model_identity, parse_tokens
from lixity.literary_traces import literary_traces
from lixity.manuscript_editing import ManuscriptStore
from lixity.paragraph_evidence import ParagraphEvidence
from lixity.pipeline import profile_document, resolve_document_config
from lixity.range_cues import RangeCues
from lixity.style_fingerprint import FingerprintThresholds
from lixity.verb_grammar import is_finite

REVISION = "1d999e5a0327ecb83015007774f6a9be23ecbc41"
ASSETS = {
    "GUM_fiction_time": "a3ff8e37dedcb2a8e6befb146c560428f337d38a95c2c072bfd3c6492b8e089c",
    "GUM_fiction_moon": "49d249872865f15b7ec98712c504943c3f8beba6839e071140cfabf8fcae68ab",
}

# Body paragraph index and half-open Unicode offsets in the original paragraph.
Span = tuple[int, int, int]


@dataclass
class _Reference:
    paragraphs: list[str] = field(default_factory=list)
    sentences: set[Span] = field(default_factory=set)
    tokens: set[Span] = field(default_factory=set)
    finite: set[Span] = field(default_factory=set)
    relative: set[Span] = field(default_factory=set)
    types: Counter[str] = field(default_factory=Counter)
    features: Counter[str] = field(default_factory=Counter)
    markers: dict[Span, tuple[str, str]] = field(default_factory=dict)


def _annotations(ref: _Reference, span: Span, cols: list[str], number: int,
                 sentence: str, sent_id: str) -> None:
    if cols[3] in ("VERB", "AUX") and "VerbForm=Fin" in cols[5].split("|"):
        ref.finite.add(span)
    if cols[7] == "acl:relcl":
        ref.relative.add(span)
    if cols[7] in ("reparandum", "orphan"):
        ref.features[cols[7]] += 1
    for feature in cols[9].split("|"):
        kind, _, values = feature.partition("=")
        for value in values.split(";"):
            if kind == "Discourse" and value.startswith(("causal-", "purpose-", "explanation-")):
                ref.features[value.partition(":")[0]] += 1
            if kind != "PDTB" or not value.startswith(("Explicit:Contingency.Cause.",
                                                       "Explicit:Contingency.Purpose.")):
                continue
            # Explicit, contiguous connectives only. Check both document token
            # indices and surface text to prevent silent offset shifts.
            parts = value.split(":")
            if len(parts) != 6 or not parts[2]:
                raise ValueError("Malformed GDTB connective")
            label, marker, indices = parts[1:4]
            last = number + len(marker.split()) - 1
            expected = str(number) if last == number else f"{number}-{last}"
            if indices != expected or sentence[:len(marker)].casefold() != marker.casefold():
                raise ValueError("Unaligned or discontinuous GDTB connective")
            key = (span[0], span[1], span[1] + len(marker))
            if key in ref.markers:
                raise ValueError("Ambiguous GDTB marker")
            ref.markers[key] = (sent_id, label)


def _parse(raw: bytes) -> _Reference:
    ref = _Reference()
    number = 0
    body = False
    for block in raw.decode("utf-8").strip().split("\n\n"):
        lines = block.splitlines()
        meta = dict(line[2:].split(" = ", 1) for line in lines if line.startswith("# ") and " = " in line)
        if "newpar_block" in meta:
            body = meta["newpar_block"].startswith("p ")
            if body:
                ref.paragraphs.append("")
        rows = [line.split("\t") for line in lines if not line.startswith("#")]
        # GUM indices include headings, exclude empty nodes and count the
        # component words of a multiword token once.
        words = [cols for cols in rows if cols[0].isdigit()]
        if not body:
            number += len(words)
            continue
        if not words or not all(meta.get(key) for key in ("text", "sent_id", "s_type")):
            raise ValueError("Incomplete GUM sentence")
        text = meta["text"]
        ref.types[meta["s_type"]] += 1
        index = len(ref.paragraphs) - 1
        if ref.paragraphs[index]:
            ref.paragraphs[index] += " "
        start = len(ref.paragraphs[index])
        ref.paragraphs[index] += text
        ref.sentences.add((index, start, start + len(text)))
        cursor = 0
        for cols in words:
            number += 1
            while cursor < len(text) and text[cursor].isspace():
                cursor += 1
            if len(cols) != 10 or not cols[1] or not text.startswith(cols[1], cursor):
                raise ValueError("GUM token does not match the sentence")
            span = (index, start + cursor, start + cursor + len(cols[1]))
            ref.tokens.add(span)
            _annotations(ref, span, cols, number, text[cursor:], meta["sent_id"])
            cursor += len(cols[1])
        if cursor != len(text):
            raise ValueError("Trailing text outside GUM token coverage")
    if not ref.sentences:
        raise ValueError("No body sentences in the GUM file")
    ends = {(index, end) for index, _, end in ref.tokens}
    if any((index, end) not in ends for index, _, end in ref.markers):
        raise ValueError("GDTB connective splits a token")
    return ref


def _overlap(reference: set[Span], measured: set[Span]) -> dict[str, int]:
    return {
        "reference": len(reference), "measured": len(measured),
        "exact_overlap": len(reference & measured),
        "reference_only": len(reference - measured), "measured_only": len(measured - reference),
    }


def _parser(ref: _Reference, model: str) -> dict[str, Any]:
    parsed = {
        (index, token.start, token.end): token for index, text in enumerate(ref.paragraphs)
        for token in parse_tokens(text, model)
    }
    finite = {key for key, token in parsed.items() if token.pos in ("AUX", "VERB") and is_finite(token)}
    relative = {key for key, token in parsed.items() if token.dep in ("relcl", "acl:relcl")}
    return {
        "model": model_identity(model), "tokens": _overlap(ref.tokens, set(parsed)),
        "finite_token_spans": _overlap(ref.finite, finite),
        "relative_heads": _overlap(ref.relative, relative),
    }


def _check(ref: _Reference, model: str | None = None) -> dict[str, Any]:
    settings = {"tense_model": model} if model else {}
    text = "## Passage\n\n" + "\n\n".join(ref.paragraphs) + "\n"
    with TemporaryDirectory() as temp:
        root = Path(temp)
        source = root / "probe.md"
        source.write_text(text, encoding="utf-8")
        store = ManuscriptStore(root, source, language="en", project_config=settings)
        report = literary_traces(store, sha256(source.read_bytes()).hexdigest())

    config, language = resolve_document_config(text, "en", project_config=settings)
    evidence: dict[int, ParagraphEvidence] = {}
    projected, _ = profile_document(
        text, config, FingerprintThresholds(), evidence=evidence, include_reader_details=True,
    )
    if [p.text for p in projected] != ref.paragraphs:
        raise ValueError("Reader projection changed the GUM body")
    chapter, = report["chapters"]
    # The reader returns up to three examples per cue. Collect every
    # explanation from its matcher. Only self-corrections use prior context.
    cues = RangeCues.for_language(language, model=model)
    sentences, markers = set(), set()
    for i, paragraph in enumerate(ref.paragraphs):
        verbs = cues.predicate_positions(evidence[i])
        quotes = cues.quoted_terms(paragraph, evidence[i])
        for span in evidence[i]["layers"]["asl"]["spans"]:
            if not (words := span.get("words")):
                continue
            start, end = span["start"], span["end"]
            sentences.add((i, start, end))
            for key, left, right in cues.find(paragraph, start, end, words, verbs, quotes):
                if key == "explanation":
                    markers.add((i, left, right))
    examples = {(i, left, right) for i, _, _, _, left, right in chapter["examples"]["explanation"]}
    if (len(sentences) != chapter["mapped_sentences"] or cues.method != report["range_cue_method"]
            or len(markers) != chapter["cue_counts"]["explanation"] or not examples <= markers):
        raise ValueError("Incomplete agreement with the reader path")
    result = {
        "method": cues.method, "sentence_spans": _overlap(ref.sentences, sentences),
        "cue_counts": chapter["cue_counts"],
        "explicit_gdtb_cause_or_purpose": _overlap(set(ref.markers), markers),
        "marker_checks": [
            {"sentence_id": sid, "relation": label, "exact_overlap": span in markers}
            for span, (sid, label) in ref.markers.items()
        ],
    }
    if model:
        result.update(_parser(ref, model))
    return result


def evaluate(path: Path, model: str | None = None) -> dict[str, Any]:
    """Accept only the named, byte-identical upstream source file."""
    if model is not None and not model.strip():
        raise ValueError("Provide the name of an installed English parser")
    with path.open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    digest = sha256(raw).hexdigest()
    if ASSETS.get(path.stem) != digest:
        raise ValueError("Unexpected GUM source name or SHA-256")
    ref = _parse(raw)
    result = {
        "revision": REVISION, "work": path.stem, "sha256": digest,
        "body_paragraphs": len(ref.paragraphs), "sentence_types": dict(ref.types),
        "surface_tokens": len(ref.tokens), "reparandum": ref.features["reparandum"],
        "structural_features": dict(ref.features), "default": _check(ref),
    }
    if model:
        result["optional"] = _check(ref, model)
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local byte-identical English GUM CoNLL-U file")
    parser.add_argument("--model", help="Optional installed English parser, e.g. en_core_web_sm")
    args = parser.parse_args(argv)
    try:
        report = evaluate(args.source, args.model)
    except OSError:
        parser.error("Cannot read the local GUM file")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
