"""Compare the reviewed tense baseline with this checkout on fixed local inputs.

Run .venv/bin/python scripts/compare_tense_evidence.py from the checkout.
Requires the baseline Git object locally. The two workers use the same Python
and separate import roots. Only generated material goes under .artifacts.
Exit nonzero on observation drift. Compare summary.json and the two detailed
JSON snapshots in .artifacts/tense-evidence for producer latency and sizes.
Cold means a fresh batch in a new reader cache. Reopen is the next get on
the same cache. Gzip level 9 is an offline size estimate, excluding HTTP framing.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BASE = "34cdcdd1ae1a339bcf7ced4261ef8f7df11507da"
BOOKS = {"de": "effi-briest.md", "en": "pride-and-prejudice.md"}
SYNTHETIC = (
    "## A\n\n😀 The **lantern** was opened by the keeper. The lantern fell.\n\n"
    "She walks. She waits. She watches. She walked. She waited. She watched.\n"
)
CLAUSE = "I wait. I watch. I walk. “I waited. I watched.” He has arrived."
PARTIAL = '## A\n\n“q\u0315\u0323abc” q\u0323\u0315abc q\u0323\u0315abc'


def _review(project: Path, create: bool) -> list:
    """Save with the baseline, then reopen the same bytes with both workers."""
    from lixity.analysis_review import PassageReviewScope, record_analysis_review, review_analysis
    from lixity.pipeline import (
        document_paragraph_texts,
        paragraph_identity,
        resolve_document_config,
    )

    config, _ = resolve_document_config(SYNTHETIC)
    first = document_paragraph_texts(SYNTHETIC, config)[0]
    passage = PassageReviewScope(
        layer="echo", start_line=3, paragraph_sha256=paragraph_identity(first)["paragraph_sha256"],
    )
    inputs = {"manuscript.md": SYNTHETIC, "lixity.toml": 'manuscript = "manuscript.md"\nlanguage = "en"\n'}
    if create:
        project.mkdir()
        for name, value in inputs.items():
            (project / name).write_bytes(value.encode())
        for scope, status in ((None, "kept"), (passage, "later")):
            current = review_analysis(project, scope=scope)
            record_analysis_review(
                project, current["observations"][0]["id"], status, scope=scope,
                expected_source_sha256=current["source_sha256"],
                expected_analysis_sha256=current["analysis_sha256"],
                expected_review_sha256=current["review_sha256"],
            )

    def files() -> dict:
        return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in project.rglob("*") if p.is_file()}

    if any((project / name).read_bytes() != value.encode() for name, value in inputs.items()):
        raise ValueError("Expected the synthetic review project")
    prior = files()
    reports = [review_analysis(project, scope=scope) for scope in (None, passage)]
    if files() != prior:
        raise ValueError("Opening the synthetic project wrote files")
    if [r["observations"][0]["status"] for r in reports] != ["kept", "later"]:
        raise ValueError("Saved tense or echo decision was lost")
    return reports


def _anchors(detail: dict) -> dict:
    """Keep ordered positions and mapping failures, excluding new optional annotations."""
    result = {"sha256": detail["paragraph_sha256"], "trigger": detail["tense"]["trigger"]}
    for key in ("present", "past"):
        layer = detail["tense"][key]
        result[key] = {field: layer.get(field) for field in ("count", "mapped_count", "status", "reason")}
        result[key]["spans"] = [[s["start"], s["end"], s["count"]] for s in layer["spans"]]
    return result


def _latency(times: list[int]) -> dict:
    """Milliseconds with nearest-rank p95. Times come from the server batch producer."""
    if not times:
        return {"n": 0}
    return {"n": len(times), "p50_ms": median(times) / 1e6,
            "p95_ms": sorted(times)[(95 * len(times) - 1) // 100] / 1e6}


def _observe(text: str, language: str, runs: int = 1, **options) -> tuple[dict, dict]:
    from lixity.pipeline import profile_document, resolve_document_config
    from lixity.server.reader_evidence import _CACHE_BYTES, ReaderEvidenceBatches
    from lixity.style_fingerprint import FingerprintThresholds

    config, resolved = resolve_document_config(text, language, **options)
    thresholds = FingerprintThresholds()
    cold, warm, uncached, profiles = [], [], [], []
    sizes, locations, digests = [], {}, {}
    peak = 0
    for run in range(runs):
        sources = {}
        started = perf_counter_ns()
        paragraphs, chapters = profile_document(
            text, config, thresholds, evidence={}, include_reader_details=True,
            _reader_sources=sources, _reader_metadata={},
        )
        batches = ReaderEvidenceBatches(paragraphs, sources, config, resolved)
        profiles.append(perf_counter_ns() - started)
        for key in batches:
            started = perf_counter_ns()
            body = batches.get(key)
            cold.append(perf_counter_ns() - started)
            cached = key in batches._cache
            started = perf_counter_ns()
            reopened = batches.get(key)
            (warm if cached else uncached).append(perf_counter_ns() - started)
            if not body or body != reopened or batches._bytes > _CACHE_BYTES:
                raise ValueError("Missing or inconsistent reader batch, or cache over budget")
            peak = max(peak, batches._bytes)
            digest = sha256(body).digest()
            if run and digests.get(key) != digest:
                raise ValueError("The same reader inputs produced different batches across runs")
            if run == 0:
                digests[key] = digest
                rows = json.loads(body)["paragraphs"]
                if len(rows) > 64:
                    raise ValueError("Reader batch exceeds 64 paragraphs")
                sizes.append({"key": key, "bytes": len(body),
                              "gzip_bytes": len(gzip.compress(body, compresslevel=9, mtime=0)),
                              "cached": cached, "paragraphs": len(rows)})
                locations.update({k: _anchors(v) for k, v in rows.items()})
    observations = []
    for index, paragraph in enumerate(paragraphs):
        observations.append({
            **paragraph.public_fields(), "tense_priority": paragraph.tense_priority,
            "trigger": paragraph.tense_trigger, "flagged": paragraph.is_flagged,
            "ranges": sources[index].tense_spans, "mapped": locations[f"p-{index}"],
        })
    data = {"sha256": sha256(text.encode()).hexdigest(), "settings": config.model_dump(mode="json"),
            "thresholds": asdict(thresholds), "chapters": [asdict(c) for c in chapters],
            "paragraphs": observations}
    metrics = {"first_profile_ms": profiles[0] / 1e6, "repeat_profile": _latency(profiles[1:]),
               "cold": _latency(cold),
               "reopen_hit": _latency(warm), "reopen_miss": _latency(uncached),
               "batches": sizes, "cache_limit": _CACHE_BYTES, "cache_peak": peak,
               "oversize": sum(row["bytes"] > _CACHE_BYTES for row in sizes),
               "bytes": sum(row["bytes"] for row in sizes), "gzip_bytes": sum(row["gzip_bytes"] for row in sizes)}
    return data, metrics


def _grammar(text: str, model: str) -> tuple:
    from lixity.grammatical_tense import VerbGroup

    components = tuple((text.index(w), text.index(w) + len(w)) for w in ("hat", "gesagt"))
    return (VerbGroup(components, "perfect", "indicative", "active"),)


def _capture(project: Path, create: bool, repeat: int) -> dict:
    import lixity
    from lixity import grammatical_tense
    from scripts import evaluate_narrative_context as audit

    root = Path.cwd()
    if (Path(lixity.__file__).resolve().parent != root / "src/lixity"
            or Path(audit.__file__).resolve().parent != root / "scripts"):
        raise ValueError("Worker imported the wrong checkout")

    documents, measurements = {}, {}
    for lang, name in BOOKS.items():
        path = root / "samples" / name
        documents[name], measurements[name] = _observe(path.read_bytes().decode("utf-8-sig"), lang, repeat)
    long = "## A\n\n" + "\n\n".join(f"{i}. " + " ".join([CLAUSE] * n)
                                    for i, n in enumerate([1] * 64 + [4] * 64 + [12] * 64 + [2]))
    documents["long"], measurements["long"] = _observe(long, "en", repeat)
    for lang, prompts in audit.CONTROLS.items():
        for key, prompt in audit.cases(prompts).items():
            documents[f"{lang}/{key}"] = _observe("## A\n\n" + prompt, lang)[0]
    documents["repeat"] = _observe(f"## A\n\n{CLAUSE}\n\n{CLAUSE}", "en")[0]
    documents["zero_width"] = _observe("## A\n\n😀 e\u0301 was here.\n\nI was `was` here.", "en",
                                       praesens_regex=r"(?=é)|é", praeteritum_regex="was")[0]
    documents["partial"] = _observe(PARTIAL, "en", praesens_regex=r"\u0315abc")[0]
    documents["shared"] = _observe("## A\n\n[wait] wait", "en", dialogue_regex=r"\[(.*?)\]",
                                   praesens_regex="wait", praeteritum_regex="wait")[0]
    grammar = '## A\n\nEr hat „ja“ gesagt.\n\nEr hat „gesagt“.\n\n„Er hat gesagt.“'
    with (patch.object(grammatical_tense, "analyze_verbs", _grammar),
          patch.object(grammatical_tense, "model_identity", return_value={"model": "de_test"})):
        for scope in ("all", "narration"):
            documents[scope] = _observe(grammar, "de", tense_model="de_test", tense_scope=scope)[0]
    return {"documents": documents, "measurements": measurements, "reviews": _review(project, create),
            "controls": {k: audit.controls(k) for k in audit.CONTROLS},
            "samples": {k: audit.sample(root / "samples" / name, k) for k, name in BOOKS.items()}}


def _compare(before: dict, after: dict) -> list[str]:
    """Compare every ordered observation. Never compare the performance values."""
    changed = []
    for section in ("documents", "controls", "samples"):
        old, new = before[section], after[section]
        changed.extend(f"{section}/{k}" for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k))
    if before["reviews"] != after["reviews"]:
        changed.append("reviews")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=3, help="Producer timing passes per large document")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--baseline", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    if args.worker:
        print(json.dumps(_capture(args.worker, args.baseline, args.repeat), sort_keys=True))
        return 0
    git = shutil.which("git")
    if not git:
        parser.error("Git is required to read the baseline")
    output = ROOT / ".artifacts" / "tense-evidence"
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        base = Path(tmp).resolve() / "baseline"
        project = base.parent / "review"
        archive = subprocess.check_output(  # noqa: S603 - fixed paths at a reviewed commit.
            [git, "archive", "--format=zip", BASE, "src", "samples", "scripts/evaluate_narrative_context.py"],
            cwd=ROOT,
        )
        with ZipFile(BytesIO(archive)) as files:
            files.extractall(base)
        captures = {}
        for label, root in (("before", base), ("after", ROOT)):
            command = [sys.executable, str(Path(__file__).resolve()), "--worker", str(project),
                       "--repeat", str(args.repeat)]
            if root == base:
                command.append("--baseline")
            body = subprocess.check_output(  # noqa: S603 - local interpreter and the fixed comparison inputs.
                command, cwd=root, env={**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (root / "src", root))),
                                      "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "1"},
            )
            (output / f"{label}.json.gz").write_bytes(gzip.compress(body, mtime=0))
            captures[label] = json.loads(body)
    changed = _compare(captures["before"], captures["after"])
    documents = captures["after"]["documents"]
    summary = {
        "baseline": BASE, "changed": changed, "documents": len(documents), "repeat": args.repeat,
        "paragraphs": sum(len(doc["paragraphs"]) for doc in documents.values()),
        "measurements": {
            label: {k: {field: val for field, val in m.items() if field != "batches"}
                    for k, m in result["measurements"].items()}
            for label, result in captures.items()
        },
    }
    report = json.dumps(summary, indent=2, sort_keys=True)
    (output / "summary.json").write_text(report + "\n", encoding="utf-8")
    print(report)
    return int(bool(changed))


if __name__ == "__main__":
    sys.exit(main())
