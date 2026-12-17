"""Structural controls for English review priority, independent of literary quality."""

import json
import re
from html import unescape

import pytest

from lixity.api import profile
from lixity.format import pct
from lixity.language import get_language_profile
from lixity.markdown_parser import parse_markdown_blocks
from lixity.models import CorpusConfig
from lixity.pipeline import analyze_document, resolve_document_config
from lixity.style_fingerprint import FingerprintThresholds
from lixity.style_profile import ParagraphProfiler, ProfileThresholds
from lixity.ui.components import label
from lixity.ui.dashboard import render_analysis
from lixity.ui.render_contracts import DashboardOptions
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
    ("I say “why” and he nodded. " * 3, (3, 3, 2, "counts")),
    ("I say “yes” and he nodded. " * 3, (3, 3, 2, "counts")),
    ("I know why “yes,” he waited. " * 3, (3, 3, 1, "context")),
    ("I wait. I waited. I sit. I stood. “I am. I was.”", (3, 3, 2, "alternation")),
    ("I wait. I watch. I walk.\n\n" + "I waited. " * 7 + "“I am. I wait.”", (2, 7, 2, "boundary")),
    ("I wait. I watch. I walk.\n\n" + "I waited. " * 7 + "“I am. I wait. I watch.”", (3, 7, 2, "context")),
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


@pytest.mark.parametrize("locale", ["en", "de", "es", "fr", "it", "nl", "pt"])
def test_localized_mixture_shares_and_sensitivity(locale):
    prose = ["I wait. " * 9 + "I waited. " * 3, "I wait. " * 3 + "I waited. " * 9,
             "I wait. I waited. " * 2, "I wait. I waited. " * 4]
    text = "## Test\n\n" + "\n\n".join(prose)
    config, resolved = resolve_document_config(text)
    data = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    html = render_analysis(data, resolved, title="Test", flag_min_severity=2,
                           options=DashboardOptions(interface_language=locale, corpus_config=config))
    labels = get_language_profile(locale).labels
    reasons = {int(i): unescape(value) for i, value in re.findall(r'<p id="tense-reason-p-(\d+)">([^<]+)</p>', html)}
    signals = {int(i): value.split() for i, value in re.findall(
        r'<tr class="flag-row"[^>]*data-target="p-(\d+)"[^>]*data-triage-signals="([^"]*)"', html
    )}
    assert set(signals) == set(reasons) == {0, 1, 2, 3}
    assert {i for i, values in signals.items() if "sensitive" in values} == {0, 1, 2}
    for i, smaller in enumerate(("past", "present")):
        reason = reasons[i]
        assert pct(25, locale) in reason and pct(75, locale) in reason
        assert label(labels, "triage_mix_sensitive").format(tense=label(labels, smaller)) in reason
    assert label(labels, "triage_mix_tie") in reasons[2]
    assert reasons[3].endswith(label(labels, "help_mixed"))


@pytest.mark.parametrize("thresholds", [ProfileThresholds(neutral_max_hits=4), ProfileThresholds(switch_min_hits=4)])
def test_context_must_meet_the_same_direction_and_switch_thresholds(thresholds):
    text = "## Q\n\nI wait. I watch. I walk. I sit. I wait.\n\nI waited. I watched. “I waited. I walked. I sat.”"
    config = CorpusConfig(language="en")
    paragraphs, _ = ParagraphProfiler(config, thresholds).profile_blocks(parse_markdown_blocks(text))
    assert paragraphs[-1].switch and paragraphs[-1].past_hits == 5
    assert paragraphs[-1].severity == 1


def test_custom_ceiling_can_retain_one_supported_cue_from_the_previous_paragraph():
    text = "## Q\n\nI wait.\n\nI waited. I walked. I sat. I stood. I wait. I watch."
    config = CorpusConfig(language="en")
    profiler = ParagraphProfiler(config, ProfileThresholds(neutral_max_hits=0))
    paragraphs, _ = profiler.profile_blocks(parse_markdown_blocks(text))
    assert paragraphs[-1].switch and paragraphs[-1].severity == 2
