"""English perception cues share one occurrence decision across analysis surfaces."""

import pytest

from lixity.filter_cues import FilterMatcher
from lixity.language import resolve_language
from lixity.models import CorpusConfig
from lixity.pacing import pacing_report
from lixity.pipeline import analyze_document
from lixity.scenes import scene_report
from lixity.showing import showing_report
from lixity.style_fingerprint import FingerprintThresholds


@pytest.mark.parametrize(("text", "expected"), [
    ("She thinks, feels, senses, notices, sees and hears.", "thinks feels senses notices sees hears"),
    ("They think, feel, sense, notice, see and hear.", "think feel sense notice see hear"),
    ("He thought, felt, sensed, noticed, saw and heard.", "thought felt sensed noticed saw heard"),
    ("She’s been thinking and feeling. She has seen it.", "thinking feeling seen"),
    ("Seeing him, hearing him, sensing and noticing the change.", "Seeing hearing sensing noticing"),
    ("Her sense of duty. A notice on the wall. A thought. A felt hat.", ""),
    ("A bad thought. A kind thought. A silly thought. A sudden feeling.", ""),
    ("Mara’s hearing. A court hearing. A thought-provoking note.", ""),
    ("It makes sense. They took notice. Until further notice.", ""),
    ("Give it some thought. Not much thought. Too little notice. Enough feeling.", ""),
    ("In the broadest possible sense. In a purely figurative sense. I sense rain.", "sense"),
    ("She saw the saw. He felt the felt. I notice a notice.", "saw felt notice"),
    ("The child thinks. Her friend thought of leaving. No one heard.", "thinks thought heard"),
    ("On second thought, let her see it. She made her think.", "see think"),
    ("Mara’s seen the sea. Sam's heard the wind.", "seen heard"),
    ("Notice boards. Felt hats and hearing aids.", ""),
    ("The\n\nNotice the train. “See the door.”", "Notice See"),
])
def test_english_candidates_use_each_occurrence_in_context(text, expected):
    config = CorpusConfig(language="en")
    matcher = FilterMatcher(config, resolve_language(config))
    assert [match.group() for match in matcher.finditer(text)] == expected.split()


@pytest.mark.parametrize(("overrides", "first", "last", "expected"), [
    ({}, "reflection", "action", ["thinks", "saw", "heard"]),
    ({"nominal_regex": "", "sensory_regex": ""}, "reflection", "action", ["thinks", "saw", "heard"]),
    ({"filter_verbs_regex": r"\b(a) (thought)\b"}, "action", "reflection", ["A thought"]),
    ({"filter_verbs_regex": ""}, "action", "action", []),
])
def test_counts_ranges_showing_and_scene_hooks_share_the_filter_policy(overrides, first, last, expected):
    prose = 'She thinks of home. “I saw the light and heard a bell.” A thought.'
    text = "## Station\n\n" + prose
    config = CorpusConfig(language="en", **overrides)
    analysis = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    metrics = analysis.metrics
    chapter = metrics.chapters[0]
    paragraph = analysis.paragraphs[0]
    assert metrics.tokens == chapter.words == paragraph.words == 14
    assert metrics.filter_count == chapter.filter_verbs == len(expected)
    density = 1000 * len(expected) / 14
    assert metrics.filter_density == chapter.filter_density == pytest.approx(density)
    assert paragraph.filter_density == round(density, 1)
    assert analysis.evidence is not None
    layer = analysis.evidence[0]["layers"]["filter"]
    assert layer["count"] == layer["mapped_count"] == len(expected)
    assert [prose[s["start"]:s["end"]] for s in layer["spans"]] == expected
    if "filter_verbs_regex" not in overrides:
        assert [s["quotation_context"] for s in layer["spans"]] == [
            "outside_quotation", "in_quotation", "in_quotation",
        ]
    assert showing_report(text, config).chapter_list[0].filter_density == pytest.approx(density)
    scene = scene_report(text, config)["items"][0]
    assert scene["features"]["filter_density"] == pytest.approx(density)
    assert scene["filter_per_1000"] == round(density, 2)
    paced = pacing_report(text, config).chapter_list[0].scene_list[0]
    assert scene["entry_hook_type"] == paced.entry_hook_type == first
    assert scene["exit_hook_type"] == paced.exit_hook_type == last
