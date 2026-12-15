"""Verify the offline context audit against production evidence and Lean."""

import os
import shutil
import subprocess
from itertools import product
from pathlib import Path

import pytest

from lixity.paragraph_evidence import ReaderEvidenceSource
from lixity.quotation import QuotationAnalysis, QuotationSpan
from lixity.style_profile import ProfileThresholds, mixed_tense
from lixity.tense_context import mixture_bounds
from scripts.evaluate_narrative_context import (
    CONTROLS,
    controls,
    measure,
    partition,
    sample,
)


@pytest.mark.parametrize("language", ["de", "en", "es", "fr", "it", "nl", "pt"])
def test_current_lexical_profiles_in_matched_contexts(language):
    rows = controls(language)
    assert len(rows) == 18
    baseline, compound = rows["below_cut"][0], rows["compound_at_cut"][0]
    assert baseline["counts"] == [9, 2] and not baseline["raw_mix"]
    assert compound["counts"] == ([10, 2] if language == "pt" else [9, 3])
    assert compound["raw_mix"] == compound["flagged"] == (language != "pt")
    unmarked, paired, unclosed = (rows[name][0] for name in ("unmarked", "paired", "unclosed"))
    assert all(r["counts"] == [3, 3] and r["raw_mix"] for r in (unmarked, paired, unclosed))
    assert unmarked["outside_mix"] == "all" and unmarked["priority"] == 2
    assert paired["quoted_pct"] == 50 and unclosed["quoted_pct"] == 0
    assert paired["inside"] == [0, 3] and paired["outside_mix"] == "none"
    assert paired["priority"] == (1 if language == "en" else 2)
    assert unclosed["uncertain"] == [0, 3] and unclosed["outside_mix"] == "undetermined"
    assert rows["dash"][0]["quoted_pct"] == (100 if language in {"fr", "es", "it", "pt"} else 0)
    assert rows["tight_dash"][0]["quoted_pct"] == (100 if language == "es" else 0)
    assert rows["adjacent"][-1]["switch"] and rows["scene"][-1]["switch"]
    assert not rows["chapter"][-1]["switch"]
    assert all(r["quoted_pct"] == 100 for r in rows["continued"])
    before, after = rows["interrupted"]
    assert before["uncertain"] == [3, 0] and after["outside"] == [0, 3]
    # An orphan closer marks just the glyph. The Dutch control ends in
    # U+2019, which can also be an apostrophe and is exempt from that rule.
    assert after["unclear_boundary"] == (language != "nl")
    assert rows["speech"][0]["indirect_patterns"] == rows["thought"][0]["indirect_patterns"] == 1
    assert rows["quoted_thought"][0]["indirect_patterns"] == 0
    assert rows["recollection"][0]["indirect_patterns"] == int(language == "en")
    assert rows["earlier"][0]["indirect_patterns"] == rows["question"][0]["indirect_patterns"] == 0


def test_nested_ranges_count_once_and_crossing_cues_remain_uncertain():
    quotation = QuotationAnalysis((QuotationSpan(2, 8, "quotation"), QuotationSpan(4, 6, "quotation")),
                                  unclear=((9, 10),))
    source = ReaderEvidenceSource("0123456789", quotation, ([(0, 1), (4, 5)], [(7, 9), (9, 10)]))
    assert partition(source) == {"outside": [1, 0], "inside": [1, 0], "uncertain": [0, 2]}


def test_outside_mixture_can_emerge_after_removing_a_quoted_majority(tmp_path):
    path = tmp_path / "example.md"
    path.write_text('## A\n\n' + "I wait. I waited. " * 2 + '“' + "I wait. " * 5 + '”', encoding="utf-8")
    result = sample(path, "en")
    assert result["by_outside_mix"] == {"all": 1, "none": 0, "undetermined": 0}
    assert sum(result["raw_mixtures_by_outside_mix"].values()) == 0
    assert "wait" not in str(result) and str(path) not in str(result)


def test_audit_has_no_fallback_to_another_language():
    assert len(CONTROLS) == 7
    with pytest.raises(ValueError, match="explicitly"):
        list(measure("Hello", "auto"))
    with pytest.raises(ValueError, match="nonnegative"):
        mixture_bounds(1, 0, -1, 3)


def test_bounds_against_exhaustive_default_mixture_checks():
    thresholds = ProfileThresholds()
    for p, a, u, v in product(range(8), repeat=4):
        labels = [mixed_tense(x, y, thresholds)[0]
                  for x in range(p, p + u + 1) for y in range(a, a + v + 1)]
        assert mixture_bounds(p, a, u, v) == (all(labels), any(labels))
        assert mixture_bounds(p, a, u, v) == mixture_bounds(a, p, v, u)


def test_lean_context_bounds_match_python():
    lean = os.environ.get("LEAN") or shutil.which("lean")
    if not lean:
        pytest.skip("Optional Lean 4 toolchain unavailable")
    path = Path(__file__).resolve().parents[1] / "proofs" / "Context.lean"
    out = subprocess.run(  # noqa: S603 - local compiler and the checked-in specification only.
        [lean, "--run", str(path)], text=True, capture_output=True, timeout=60, check=False,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    for args, row in zip(product(range(8), repeat=4), out.stdout.splitlines(), strict=True):
        always, possible = mixture_bounds(*args)
        assert row == f"{always} {possible}".lower()
