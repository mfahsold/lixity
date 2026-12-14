"""Measure English review behaviour across paired synthetic cases and unseen word choices.

Run from the checkout with PYTHONPATH=src. No files are modified. Structural
labels specify which transitions the review list should surface at cut 2.
They make no aesthetic judgement about the prose.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from lixity.models import CorpusConfig
from lixity.pipeline import profile_document
from lixity.style_fingerprint import FingerprintThresholds

AUDIT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "english_tense_audit.json"


class Case(NamedTuple):
    voice: str
    pattern: str
    text: str
    expected: bool


def review_cases() -> list[Case]:
    cases = []
    for voice, subject, suffix in (
        ("first_singular", "I", ""),
        ("third_singular", "She", "s"),
        ("second_person", "You", ""),
        ("first_plural", "We", ""),
    ):
        now = [f"{subject} {verb}{suffix}." for verb in ("walk", "wait", "look")]
        then = [f"{subject} {verb}." for verb in ("walked", "waited", "looked")]
        for a, b in ((now, then), (then, now)):
            first, second = " ".join(a), " ".join(b)
            for pattern, text, target in (
                ("same_frame", first + " " + first, False),
                ("sustained_switch", first + "\n\n" + second, True),
                ("short_alternation", " ".join([a[0], b[0], a[1], b[1]]), True),
                ("single_mixture", first + " " + second, True),
                ("quoted_contrast", first + " “" + second + "”", False),
                ("quoted_paragraph", first + "\n\n“" + second + "”", False),
                ("interrupted", first + "\n\nSilence.\n\n" + second, False),
                ("new_chapter", first + "\n\n## Two\n\n" + second, False),
            ):
                cases.append(Case(voice, pattern, text, target))
        for pattern, text in (
            ("embedded_report", f"{subject} know{suffix} what he said. " * 3),
            ("nonfinite", f"{subject} wanted to leave, to walk and to talk. " * 3),
            (
                "passive",
                f"{subject} wait{suffix}. The gate is locked. The bells are silenced. " * 3,
            ),
            ("noun", f"{subject} take{suffix} a walk. A thought. A thought. A thought. " * 3),
        ):
            cases.append(Case(voice, pattern, text, False))
    return cases


def _rates(counts: Counter[str]) -> dict[str, int | float | None]:
    tp, fp, fn, tn = (counts[k] for k in ("tp", "fp", "fn", "tn"))
    return {
        "n": tp + fp + fn + tn,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "false_alarm_rate": fp / (tn + fp) if tn + fp else None,
    }


def evaluate() -> dict[str, object]:
    cfg = CorpusConfig(language="en")
    thresholds = FingerprintThresholds()
    scores: dict[str, Counter[str]] = {}
    misses = []
    for index, case in enumerate(review_cases()):
        ps, _ = profile_document("## One\n\n" + case.text, cfg, thresholds)
        predicted = ps[-1].is_flagged
        outcome = ("t" if predicted == case.expected else "f") + ("p" if predicted else "n")
        for key in ("total", "voice/" + case.voice, "pattern/" + case.pattern):
            scores.setdefault(key, Counter())[outcome] += 1
        if predicted != case.expected:
            misses.append(index)

    # Count agreement is weaker than matching annotated spans. Keep it separate.
    audit: dict[str, Counter[str]] = {}
    for item in json.loads(AUDIT.read_text(encoding="utf-8")):
        (p,), _ = profile_document("## Audit\n\n" + item["text"], cfg, thresholds)
        errors = (abs(p.present_hits - item["present"]), abs(p.past_hits - item["past"]))
        for key in ("total", item["style"]):
            s = audit.setdefault(key, Counter())
            s.update(
                passages=1,
                exact_pairs=int(not any(errors)),
                present_absolute_error=errors[0],
                past_absolute_error=errors[1],
            )
    return {
        "review": {key: _rates(row) for key, row in scores.items()},
        "failed_indices": misses,
        "count_audit": audit,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, sort_keys=True))
