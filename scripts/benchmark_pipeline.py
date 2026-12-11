#!/usr/bin/env python3
"""Benchmark pipeline stages on book-scale sample manuscripts.

Measures wall-clock per stage, peak RSS, and deterministic result SHA-256
in support of docs/RUST_EVALUATION_RFC.md.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from lixity._json import dumps_bytes
from lixity.analyzer import CorpusAnalyzer
from lixity.dialogue import dialogue_report
from lixity.motifs import motif_report
from lixity.pacing import pacing_report
from lixity.pipeline import (
    analyze_document,
    fingerprint_document,
    profile_document,
    resolve_document_config,
    supplementary_reports,
)
from lixity.scenes import scene_report_for_display
from lixity.showing import showing_report
from lixity.style_fingerprint import FingerprintThresholds

DEFAULT_CORPUS = (
    ("samples/first-look.md", "en"),
    ("samples/pride-and-prejudice.md", "en"),
    ("samples/effi-briest.md", "de"),
)


def _digest(payload: Any) -> str:
    try:
        raw = dumps_bytes(payload, sort_keys=True)
    except TypeError:
        raw = json.dumps(payload, default=str, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def synthetic_varying_chapter_manuscript(chapters: int = 120) -> str:
    """Build a deterministic synthetic manuscript with varying chapter regimes.

    Produces distinct stylistic phases and gradual drift across chapters so
    chapter-level diagnostics (``pelt_changepoints``, ``mann_kendall``, and
    ``qn_estimator``) are genuinely exercised on non-constant series.
    """
    short_words = ("walk", "stop", "look", "wait", "turn", "hear", "note", "hold")
    mid_words = ("window", "morning", "lantern", "harbor", "shadow", "corridor", "letter")
    long_words = (
        "deliberation",
        "circumstance",
        "observation",
        "architecture",
        "recollection",
        "conversation",
    )
    sections: list[str] = []
    for idx in range(chapters):
        phase = (idx * 3) // max(1, chapters)
        sentences_per_para = 3 + phase + (idx % 2)
        words_per_sentence = 4 + phase * 10 + (idx % 2)
        dialogue_mod = 2 if phase == 1 else (3 if phase == 2 else 6)
        paragraphs: list[str] = [f"## Chapter {idx + 1}"]
        for p_idx in range(10):
            sents: list[str] = []
            for s_idx in range(sentences_per_para):
                vocab = short_words if phase == 0 else (mid_words if phase == 1 else long_words)
                tokens = [
                    vocab[(idx + p_idx + s_idx + w_idx) % len(vocab)]
                    for w_idx in range(words_per_sentence)
                ]
                tokens[0] = tokens[0].capitalize()
                if phase >= 1 and len(tokens) >= 6:
                    tokens[2] = f"{tokens[2]},"
                if phase == 2 and len(tokens) >= 10:
                    tokens[5] = f"{tokens[5]};"
                punct = "?" if (s_idx + idx) % 7 == 0 else "."
                sentence = " ".join(tokens) + punct
                if (p_idx + s_idx) % dialogue_mod == 0:
                    sentence = f'"{sentence}"'
                sents.append(sentence)
            paragraphs.append(" ".join(sents))
        sections.append("\n\n".join(paragraphs))
    return "\n\n".join(sections)


def benchmark_text(label: str, text: str, language: str, iterations: int) -> dict[str, Any]:
    config, _ = resolve_document_config(text, language=language)
    thresholds = FingerprintThresholds()

    stage_names = (
        "analyzer",
        "profile",
        "fingerprint",
        "dialogue",
        "pacing",
        "motifs",
        "showing",
        "scenes",
        "total",
    )
    timings: dict[str, list[float]] = {name: [] for name in stage_names}
    digests: dict[str, str] = {}
    word_count = 0

    for _ in range(iterations):
        t0 = time.perf_counter()
        metrics = CorpusAnalyzer(config, sample_text=text).analyze_text(text)
        t1 = time.perf_counter()

        evidence: dict[int, Any] = {}
        paragraphs, chapters = profile_document(text, config, thresholds, evidence=evidence)
        t2 = time.perf_counter()

        fp = fingerprint_document(text, config, thresholds, metrics)
        t3 = time.perf_counter()

        dlg = dialogue_report(text, config).to_dict()
        t4 = time.perf_counter()

        pac = pacing_report(text, config).to_dict()
        t5 = time.perf_counter()

        mot = motif_report(text, config=config).to_dict()
        t6 = time.perf_counter()

        shw = showing_report(text, config, metrics=metrics).to_dict()
        t7 = time.perf_counter()

        scn = scene_report_for_display(text, config, None, premeasured_chapters=metrics.chapters)
        t8 = time.perf_counter()

        timings["analyzer"].append((t1 - t0) * 1000.0)
        timings["profile"].append((t2 - t1) * 1000.0)
        timings["fingerprint"].append((t3 - t2) * 1000.0)
        timings["dialogue"].append((t4 - t3) * 1000.0)
        timings["pacing"].append((t5 - t4) * 1000.0)
        timings["motifs"].append((t6 - t5) * 1000.0)
        timings["showing"].append((t7 - t6) * 1000.0)
        timings["scenes"].append((t8 - t7) * 1000.0)
        timings["total"].append((t8 - t0) * 1000.0)

        word_count = metrics.raw_words
        if not digests:
            digests = {
                "metrics": _digest(metrics.model_dump()),
                "paragraphs": _digest([dataclasses.asdict(p) for p in paragraphs]),
                "chapters": _digest([dataclasses.asdict(c) for c in chapters]),
                "fingerprint": _digest(dataclasses.asdict(fp)),
                "evidence": _digest(evidence),
                "dialogue": _digest(dlg),
                "pacing": _digest(pac),
                "motifs": _digest(mot),
                "showing": _digest(shw),
                "scenes": _digest(scn),
            }

    return {
        "file": label,
        "language": language,
        "source_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "chars": len(text),
        "words": word_count,
        "median_ms": {name: round(statistics.median(vals), 2) for name, vals in timings.items()},
        "digests": digests,
    }


def benchmark_workspace(label: str, text: str, language: str, iterations: int) -> dict[str, Any]:
    """Measure shared workspace computation without the server or renderer."""
    config, _ = resolve_document_config(text, language)
    thresholds = FingerprintThresholds()
    timings: dict[str, list[float]] = {key: [] for key in ("analysis", "reports", "total")}
    for _ in range(iterations):
        start = time.perf_counter()
        analysis = analyze_document(text, config, thresholds, include_evidence=True)
        measured = time.perf_counter()
        reports = supplementary_reports(text, config, analysis)
        finished = time.perf_counter()
        timings["analysis"].append((measured - start) * 1000)
        timings["reports"].append((finished - measured) * 1000)
        timings["total"].append((finished - start) * 1000)
    return {
        "file": label, "language": language, "chars": len(text), "words": analysis.metrics.raw_words,
        "source_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "median_ms": {name: round(statistics.median(values), 2) for name, values in timings.items()},
        "digests": {"workspace": _digest((analysis.metrics.model_dump(), analysis.paragraphs,
                                          analysis.chapters, analysis.evidence, reports))},
    }


def _peak_rss_mib() -> float | None:
    """Normalize the process peak on platforms with known getrusage units."""
    if sys.platform not in ("darwin", "linux"):
        return None
    import resource

    divisor = 1024 ** 2 if sys.platform == "darwin" else 1024
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / divisor, 2)


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark Lixity pipeline stages.")
    parser.add_argument("--iterations", type=int, default=3, help="Runs per manuscript")
    parser.add_argument(
        "--synthetic-chapters",
        type=int,
        default=120,
        help="Chapters for synthetic varying-chapter fixture (0 to skip)",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--workspace", action="store_true",
                        help="Measure shared analysis with evidence and supplementary reports")
    args = parser.parse_args()

    iters = max(1, args.iterations)
    benchmark = benchmark_workspace if args.workspace else benchmark_text
    results = [
        benchmark(rel_path, Path(rel_path).read_text(encoding="utf-8"), lang, iters)
        for rel_path, lang in DEFAULT_CORPUS
        if Path(rel_path).exists()
    ]
    if args.synthetic_chapters > 0:
        synthetic_text = synthetic_varying_chapter_manuscript(args.synthetic_chapters)
        results.append(
            benchmark(
                f"synthetic://varying-chapters-{args.synthetic_chapters}",
                synthetic_text,
                "en",
                iters,
            )
        )
    peak_rss = _peak_rss_mib()
    payload = {
        "python": platform.python_version(),
        "machine": platform.machine(),
        "platform": platform.system(),
        "mode": "workspace" if args.workspace else "stages",
        "peak_rss_mb": peak_rss,
        "iterations": iters,
        "results": results,
    }
    if args.json:
        print(dumps_bytes(payload, indent=True).decode("utf-8"))
        return 0

    rss_label = f"{peak_rss:.2f} MiB" if peak_rss is not None else "unavailable"
    print(f"Python {payload['python']} ({payload['machine']}), peak RSS {rss_label}")
    for item in results:
        print(f"\n=== {item['file']} ({item['chars']} chars, {item['words']} words) ===")
        for stage, ms in item["median_ms"].items():
            print(f"  {stage:<12} {ms:7.2f} ms")
        print("  digests:", " ".join(f"{k}={v}" for k, v in item["digests"].items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
