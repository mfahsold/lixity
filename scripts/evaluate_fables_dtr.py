"""Measure Portuguese lexical cue overlap with Fables-DTR event annotations.

Supply the local source ZIP for LIAAD/fables at REVISION (Silvano et al., 2026,
https://aclanthology.org/2026.lrec-1.145/). Only the curated Portuguese XMI
layer is used. Each event counts once, by any positive-length intersection
with present and/or past cues on the full, unmodified Sofa text. Same-only
coverage divides events touching only the matching bucket by all events with
that tense. Future and missing labels have no corresponding bucket.

Events need not be verbs. This cannot measure morphological accuracy, cue
precision or the usefulness of manuscript warnings. Output is aggregate only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zlib
from collections import Counter
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from lixity.language import resolve_language
from lixity.models import CorpusConfig
from lixity.tense import TenseMatcher

REVISION = "3f0f8d73b0f637decbae297f33cb397281eef640"
CURATED_PATH = f"fables-{REVISION}/data/curated-fables_pt.zip"
# GitHub may repack the outer ZIP. Pin the versioned annotation asset itself.
CURATED_SHA256 = "6ce39c2af23a860631df87309a166fb8c8baed674e80e7f94e31d905c51b718f"
_DOCUMENT = re.compile(r"curation/(pt-[^/]+)/inception-document[0-9]+\.zip")
_XMI = "{http://www.omg.org/XMI}"
_CAS = "{http:///uima/cas.ecore}"
_SPAN = "{http:///custom.ecore}Span"
_LABELS = ("past", "present", "future", "missing")
_MAX_ARCHIVE = 4 * 1024 * 1024
_MAX_DOCUMENT = 256 * 1024


def _member(archive: ZipFile, name: str, limit: int) -> bytes:
    entries = archive.infolist()
    if len(entries) > 64 or sum(entry.filename == name for entry in entries) != 1:
        raise ValueError("Missing or duplicate member, or oversized archive directory")
    info = archive.getinfo(name)
    if info.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or info.flag_bits & 1:
        raise ValueError("Unsupported ZIP compression or encryption")
    if info.file_size > limit:
        raise ValueError("Archive member exceeds size limit")
    with archive.open(info) as stream:
        raw = stream.read(limit + 1)
    if len(raw) != info.file_size:
        raise ValueError("Inconsistent archive member length")
    return raw


def _parse_xmi(raw: bytes) -> tuple[str, list[tuple[int, int, str]]]:
    xml = raw.decode("utf-8-sig")
    if "<!doctype" in xml.casefold():
        raise ValueError("XMI must not contain a DTD")
    root = ElementTree.fromstring(xml)  # noqa: S314 - bounded UTF-8 input, DTD rejected
    sofas = root.findall(_CAS + "Sofa")
    if root.tag != _XMI + "XMI" or len(sofas) != 1:
        raise ValueError("Expected one XMI Sofa")
    sofa_id = sofas[0].get(_XMI + "id")
    text = sofas[0].get("sofaString")
    if not sofa_id or not text:
        raise ValueError("Missing XMI Sofa identity or text")

    # UIMA counts UTF-16 code units. A surrogate-pair midpoint has no valid
    # Python string boundary, so it must never be rounded to an adjacent one.
    offsets = {0: 0}
    units = 0
    for position, char in enumerate(text, 1):
        units += 2 if ord(char) > 0xFFFF else 1
        offsets[units] = position

    events = []
    for span in root.findall(_SPAN):
        if span.get("label") != "events":
            continue
        if span.get("sofa") != sofa_id:
            raise ValueError("Event refers to the wrong Sofa")
        begin, end = span.get("begin", ""), span.get("end", "")
        if not (re.fullmatch(r"[0-9]{1,9}", begin) and re.fullmatch(r"[0-9]{1,9}", end)):
            raise ValueError("Missing or malformed event offset")
        a, b = offsets.get(int(begin)), offsets.get(int(end))
        if a is None or b is None or a >= b:
            raise ValueError("Invalid UTF-16 event range")
        tense = span.get("tense") or "missing"
        if tense not in _LABELS:
            raise ValueError("Unexpected event tense label")
        events.append((a, b, tense))
    if not events:
        raise ValueError("No event annotations in a curated document")
    return text, events


def evaluate(path: Path) -> dict[str, object]:
    with path.open("rb") as stream:
        source = stream.read(_MAX_ARCHIVE + 1)
    if len(source) > _MAX_ARCHIVE:
        raise ValueError("Source ZIP exceeds size limit")
    with ZipFile(BytesIO(source)) as outer:
        curated = _member(outer, CURATED_PATH, 512 * 1024)
    if hashlib.sha256(curated).hexdigest() != CURATED_SHA256:
        raise ValueError("Unexpected SHA-256 for the Portuguese annotation archive")

    config = CorpusConfig(language="pt")
    matcher = TenseMatcher(config, resolve_language(config))
    rows: dict[str, Counter[str]] = {label: Counter() for label in _LABELS}
    with ZipFile(BytesIO(curated)) as corpus:
        docs = [m for name in corpus.namelist() if (m := _DOCUMENT.fullmatch(name))]
        if len(docs) != 15 or len({m[1] for m in docs}) != 15:
            raise ValueError("Expected 15 distinct Portuguese document archives")
        for doc in docs:
            with ZipFile(BytesIO(_member(corpus, doc[0], _MAX_DOCUMENT))) as document:
                text, events = _parse_xmi(_member(document, "CURATION_USER.xmi", _MAX_DOCUMENT))
            present, past = matcher.spans(text)
            for a, b, label in events:
                has_present = any(i < b and j > a for i, j in present)
                has_past = any(i < b and j > a for i, j in past)
                if has_present:
                    bucket = "both" if has_past else "present_only"
                else:
                    bucket = "past_only" if has_past else "none"
                rows[label][bucket] += 1

    results = {}
    for label, counts in rows.items():
        total = counts.total()
        results[label] = {
            "events": total,
            **{key: counts[key] for key in ("past_only", "present_only", "both", "none")},
            "same_only_coverage": (
                counts[label + "_only"] / total if label in ("past", "present") and total else None
            ),
        }
    return {
        "source_revision": REVISION,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "curated_sha256": CURATED_SHA256,
        "language": "pt",
        "documents": len(docs),
        "events": sum(c.total() for c in rows.values()),
        "by_event_tense": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Local Fables-DTR source ZIP")
    args = parser.parse_args()
    try:
        report = evaluate(args.archive)
    except (OSError, ValueError, BadZipFile, ElementTree.ParseError, zlib.error):
        parser.error("Expected the pinned Fables-DTR source ZIP with valid Portuguese XMI")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
