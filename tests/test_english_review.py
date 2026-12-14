"""Structural controls for English review priority, independent of literary quality."""

import json

import pytest

from lixity.api import profile
from lixity.models import CorpusConfig
from lixity.pipeline import analyze_document
from lixity.style_fingerprint import FingerprintThresholds
from scripts.evaluate_english_review import AUDIT, evaluate, review_cases


def test_order_contrasts_and_voice_matrix():
    report = evaluate()
    cases = review_cases()
    assert [cases[i] for i in report["failed_indices"]] == []
    total = report["review"]["total"]
    assert (total["tp"], total["tn"]) == (24, 56)
    assert total["precision"] == total["recall"] == 1
    assert total["false_alarm_rate"] == 0
    assert report["review"]["pattern/passive"]["recall"] is None
    assert report["review"]["pattern/sustained_switch"]["false_alarm_rate"] is None


def test_count_audit_preserves_both_classes_and_reports_each_style():
    data = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert sum(row["present"] for row in data) == 29
    assert sum(row["past"] for row in data) == 36
    audit = evaluate()["count_audit"]
    assert len(audit) == 5
    assert all(v["passages"] == 6 for k, v in audit.items() if k != "total")
    assert audit["total"]["exact_pairs"] >= 14
    assert audit["total"]["present_absolute_error"] <= 12
    assert audit["total"]["past_absolute_error"] <= 3


@pytest.mark.parametrize(("prose", "expected"), [
    ("I know what she said. " * 3, (3, 3, 1, "context")),
    ("I walk. I wait. I watch. “She went. She spoke. She left.”", (3, 3, 1, "context")),
    ("I walk. I wait. I went. I left.", (2, 2, 1, "counts")),
    ("I walk. I went. I wait. I left.", (2, 2, 2, "alternation")),
    ("I walk. I wait.\n\nI went. I left.", (0, 2, 2, "boundary")),
    ("I walk. I wait.\n\n## Next\n\nI went. I left.", (0, 2, 0, "counts")),
    ("I walk. I wait.\n\n“ I went. I left.”", (0, 2, 1, "counts")),
])
def test_explanation_and_threshold_are_consistent_with_raw_evidence(prose, expected):
    text = "## Test\n\n" + prose
    for cut in (1, 2, 3):
        data = analyze_document(text, CorpusConfig(language="en"),
                                FingerprintThresholds(flag_min_severity=cut), include_evidence=True)
        p = data.paragraphs[-1]
        assert (p.present_hits, p.past_hits, p.severity, p.tense_priority) == expected
        assert p.is_flagged == (expected[2] >= cut)
        evidence = data.evidence[len(data.paragraphs) - 1]["tense"]
        for key, n in zip(("present", "past"), expected[:2], strict=True):
            assert evidence[key]["count"] == evidence[key]["mapped_count"] == n
        row = profile(text, language="en", flag_min_severity=cut)["paragraphs"][-1]
        assert row == p.public_fields()
        assert "tense_priority" not in row and "text" not in row


def test_explicit_cues_preserve_count_only_policy():
    text = "## Input\n\n" + "I know what she said. " * 3
    result = profile(text, language="en", praesens_regex=r"\bknow\b", praeteritum_regex=r"\bsaid\b")
    assert result["paragraphs"][0]["severity"] == 2
