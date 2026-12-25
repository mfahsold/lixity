"""Navigation explanations remain localized descriptions of native links."""

from html.parser import HTMLParser
from xml.etree import ElementTree

import pytest

from lixity.language import get_language_profile
from lixity.models import CorpusConfig
from lixity.ui.components import ANALYSIS_SECTIONS, analysis_outline_nav, section_nav
from lixity.ui.metric_reference import (
    METRIC_REFERENCE_SECTIONS,
    PANEL_REFERENCES,
    metric_reference_document,
)
from lixity.workspace_labels import WORKSPACE_LABELS


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs))


@pytest.mark.parametrize("language", ["en", "de", "fr", "es", "it", "pt", "nl"])
def test_analysis_navigation_links_have_localized_descriptions(language):
    labels = WORKSPACE_LABELS[language]
    parsed = _Links()
    parsed.feed(section_nav(ANALYSIS_SECTIONS, labels))
    assert len(parsed.links) == len(ANALYSIS_SECTIONS)
    for link, (target, _) in zip(parsed.links, ANALYSIS_SECTIONS, strict=True):
        assert link["href"] == f"#{target}"
        assert link["data-jump"] == f"#{target}"
        assert link["data-help"] == labels[f"analysis_nav_help_{target}"]
        assert link["data-help"].strip()
        assert "tabindex" not in link


def test_analysis_navigation_escapes_description_in_attribute():
    parsed = _Links()
    parsed.feed(section_nav([("flags", "panel_flags")], {
        "panel_flags": "Flags",
        "analysis_nav_help_flags": 'Read "this" <safely> & return.',
    }))
    assert parsed.links[0]["data-help"] == 'Read "this" <safely> & return.'


def test_unknown_section_does_not_show_a_missing_translation_key():
    parsed = _Links()
    parsed.feed(section_nav([("future", "future_section")], {"future_section": "Future"}))
    assert "data-help" not in parsed.links[0]


@pytest.mark.parametrize("language", ["en", "de", "fr", "es", "it", "pt", "nl"])
def test_outline_reuses_the_same_descriptions_and_describes_review(language):
    labels = WORKSPACE_LABELS[language]
    parsed = _Links()
    parsed.feed(analysis_outline_nav([("analysis-review", "review_title"), *ANALYSIS_SECTIONS], labels))
    assert parsed.links[0]["data-help"] == labels["analysis_nav_help_analysis-review"]
    for link, (target, _) in zip(parsed.links[1:], ANALYSIS_SECTIONS, strict=True):
        assert link["data-help"] == labels[f"analysis_nav_help_{target}"]
        assert "tabindex" not in link


@pytest.mark.parametrize("language", ["en", "de", "fr", "es", "it", "pt", "nl"])
def test_audio_help_describes_the_available_capability(language):
    labels = WORKSPACE_LABELS[language]
    assert labels["speech_reader_help"].strip()
    assert labels["speech_reader_help_plan"].strip()
    assert labels["speech_reader_help"] != labels["speech_reader_help_plan"]


@pytest.mark.parametrize("language", ["en", "de", "fr", "es", "it", "pt", "nl"])
@pytest.mark.parametrize("config", [None, CorpusConfig(language="en", praesens_regex=r"\bstays\b")])
def test_reference_explains_tense_evidence_and_links_back_to_all_topics(language, config):
    labels = get_language_profile(language).labels
    rendered = metric_reference_document(language, config)
    body = rendered.split("<body>", 1)[1].split("</body>", 1)[0]
    root = ElementTree.fromstring(body)  # noqa: S314
    ids = {node.get("id") for node in root.iter()}
    assert set(PANEL_REFERENCES.values()) <= ids
    for target in ("dimensions", "structural"):
        assert root.find(f".//div[@id='measure-{target}']/dt[@id='{target}']") is not None
    nav = root.find("./header/nav[@id='topics']")
    assert {link.attrib["href"][1:] for link in nav.iter("a")} == METRIC_REFERENCE_SECTIONS
    for section in root.findall("section"):
        assert section.findtext(".//a[@href='#topics']") == nav.attrib["aria-label"]
    flags = root.find("./section[@id='flags']")
    entries = {item.attrib["id"]: "".join(item.itertext()) for item in flags.findall("./dl/div")}
    assert "has arrived" in entries["measure-tense_cue"]
    assert labels["help_chapter_tense"] in entries["measure-chapter_tense"]
    assert labels["help_neutral"] in entries["measure-chapter_tense"]
    assert labels["help_mixed"] in entries["measure-tense_mix"]
    assert all(value in entries["measure-tense_mix"] for value in ("9", "3", "25", "2"))
    assert labels["reading_tense_scope_help"] in entries["measure-tense_quotes"]
    assert labels["reading_tense_previous"] in entries["measure-tense_switch"]
    assert labels["help_flag_min_severity"] in entries["measure-severity"]
    assert labels["reading_help_tense_filter"] in entries["measure-tense_chapters"]
    assert labels["triage_filter_help"] in entries["measure-tense_reason"]
    assert labels["reading_tense_filter_help"] in entries["measure-tense_position"]
    for key in ("triage_kept", "triage_changed", "triage_later"):
        assert labels[key] in entries["measure-tense_decision"]


@pytest.mark.parametrize("language", ["en", "de", "fr", "es", "it", "pt", "nl"])
@pytest.mark.parametrize("enabled", [True, False])
def test_rule_help_matches_project_cues_without_disclosing_patterns(language, enabled):
    from lixity.language import resolve_language
    from lixity.ui.metric_reference import rule_labels

    config = CorpusConfig(language="de", passive_regex="privateRule" if enabled else "",
                          first_person_starters=["privateName"] if enabled else [])
    labels = get_language_profile(language).labels
    active = rule_labels(labels, resolve_language(config))
    assert active["help_passive"] == labels["evidence_reason_custom" if enabled else "evidence_reason_disabled"]
    assert active["help_first_start"] == labels["starter_custom_help" if enabled else "evidence_reason_disabled"]
    rendered = metric_reference_document(language, config)
    assert "privateName" not in rendered and "privateRule" not in rendered
    body = ElementTree.fromstring(rendered.split("<body>", 1)[1].split("</body>", 1)[0])  # noqa: S314
    for name, key in (("passive", "help_passive"), ("first_person_start_rate", "help_first_start")):
        assert body.findtext(f".//div[@id='measure-{name}']/dd/p") == active[key]
    assert labels["help_first_start"] != active["help_first_start"]


def test_sentence_tiles_use_measured_limits_counts_and_custom_rules():
    from dashboard_fixtures import full_dashboard

    from lixity.analyzer import CorpusAnalyzer
    from lixity.language import resolve_language
    from lixity.ui.metric_reference import rule_labels

    interface = get_language_profile("de").labels
    for starters in (["du"], []):
        config = CorpusConfig(language="de", short_sentence_max=3, first_person_starters=starters)
        metrics = CorpusAnalyzer(config).analyze_text("Ich gehe. Ich komme morgen wieder. Du gehst.")
        labels = rule_labels(interface, resolve_language(config))
        page = full_dashboard(language_key="de", labels=labels, metrics=metrics)
        assert 'data-help="Als kurz zählen hier Sätze mit bis zu 3 Wörtern. 2 von 3 Sätzen.' in page
        if starters:
            assert 'data-help="1 von 3 Sätzen. ' + labels["starter_custom_help"] in page
        else:
            assert 'data-help="0 von 3 Sätzen.' not in page
        metrics._starter_hits = None
        metrics.sentence_dist._word_bounds = None
        fallback = full_dashboard(language_key="de", labels=labels, metrics=metrics)
        assert 'data-help="Als kurz zählen hier' not in fallback
        assert 'data-help="1 von 3 Sätzen.' not in fallback


@pytest.mark.parametrize("language", ["en", "de", "fr", "es", "it", "pt", "nl"])
def test_tense_summary_names_both_tenses_only_for_a_switch(language):
    from lixity.style_profile import ParagraphProfile
    from lixity.ui.tense_review import tense_summary

    labels = get_language_profile(language).labels
    for before, after in (("past", "present"), ("present", "past")):
        paragraph = ParagraphProfile(
            chapter_num=1, chapter_title="A", start_line=4, end_line=4, words=10, sentences=2,
            present_hits=3 if after == "present" else 0, past_hits=3 if after == "past" else 0,
            dominant=after, minority_ratio=0, mixed=False, switch=True, severity=2,
            asl=5, dialogue_pct=0, function_word_pct=0,
        )
        expected = labels["tense_shift_help"].format(before=labels[before], after=labels[after])
        assert tense_summary(paragraph, labels) == expected
        paragraph.mixed = True
        assert expected in tense_summary(paragraph, labels)
        paragraph.switch = False
        assert tense_summary(paragraph, labels) == labels["reading_tense_mixed"]


@pytest.mark.parametrize("language", ["en", "de", "fr", "es", "it", "pt", "nl"])
def test_metric_reference_explains_dramaturgical_scene_concepts(language):
    labels = get_language_profile(language).labels
    rendered = metric_reference_document(language)
    body = rendered.split("<body>", 1)[1].split("</body>", 1)[0]
    root = ElementTree.fromstring(body)  # noqa: S314
    scenes = root.find("./section[@id='scenes']")
    assert scenes is not None
    entries = {item.attrib["id"]: "".join(item.itertext()) for item in scenes.findall("./dl/div")}
    for key in (
        "measure-scene_transition",
        "measure-scene_hooks",
        "measure-scene_dynamic",
        "measure-pacing_plateaus",
        "measure-implicit_breaks",
        "measure-scene_arc",
    ):
        assert key in entries
        assert entries[key].strip()
    assert labels["scene_arc_hint"] in "".join(scenes.itertext())
