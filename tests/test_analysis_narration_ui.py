"""Narration overviews preserve coverage and provide reversible measurement access."""

from xml.etree import ElementTree

import pytest

from lixity.analyzer import CorpusAnalyzer
from lixity.dialogue import dialogue_report
from lixity.diversity import DEFAULT_STRATIFIED_WINDOW
from lixity.format import num, pct
from lixity.language import get_language_profile
from lixity.models import CorpusConfig, CorpusMetrics
from lixity.pacing import pacing_report
from lixity.scenes import scene_report
from lixity.showing import showing_report
from lixity.style_fingerprint import FEATURE_UNITS
from lixity.ui.narration import (
    render_dialogue_panel,
    render_motifs_panel,
    render_pacing_panel,
    render_scenes_panel,
    render_sentence_dist_panel,
    render_showing_panel,
)
from tests.locales import LOCALES


def test_dialogue_review_respects_chapter_boundaries_and_project_thresholds():
    from lixity.pipeline import analyze_document
    from lixity.style_fingerprint import FingerprintThresholds

    text = '## One\n\n"Stay."\n\n## Two\n\n"Why?"\n\n"Come here," she said.\n\nThe gate closed.'
    cfg = CorpusConfig(short_turn_max_words=2)
    analysis = analyze_document(text, cfg, FingerprintThresholds(), include_evidence=True)
    report = dialogue_report(text, cfg).to_display_dict(cfg)
    labels = get_language_profile("en").labels
    html = render_dialogue_panel(report, labels, "en", paragraphs=analysis.paragraphs, paragraph_share=0.5)
    assert 'href="#p-1"' in html
    assert 'data-count="2"' in html
    assert labels["dlg_run_summary"].format(chapter=2, paragraphs=2, short=1, count=2) in html
    one = render_dialogue_panel({**report, "short_turn_max_words": 1}, labels, "en", paragraphs=analysis.paragraphs)
    assert "up to 1 word)" in one
    stricter = render_dialogue_panel(report, labels, "en", paragraphs=analysis.paragraphs, paragraph_share=0.6)
    assert "dialogue-run" not in stricter


def synthetic_scenes():
    text = "\n\n".join(
        f"## Synthetic chapter {chapter}\n\n"
        + "\n\n---\n\n".join("A quiet garden waits. " * 30 for _ in range(2 if chapter <= 5 else 1))
        for chapter in range(1, 15)
    )
    return scene_report(text, CorpusConfig(language="en"), {
        "assignments": {"1:1": "voice", "1:2": "voice", "15:1": "voice"},
        "groups": {"voice": {"targets": {"asl": [2, 8]}}}, "planned": ["15:1"],
    })


@pytest.mark.parametrize("locale", LOCALES)
def test_scene_overview_links_reach_all_measurements_inside_one_closed_disclosure(locale):
    labels = get_language_profile(locale).labels
    panel = ElementTree.fromstring(render_scenes_panel(synthetic_scenes(), labels, locale))  # noqa: S314
    measurements = panel.find("./details[@class='panel-disclosure scene-measurements']")
    assert measurements is not None, "One disclosure keeps the repeated measurement catalogue out of the overview"
    assert "open" not in measurements.attrib
    assert measurements.findtext("summary") == labels["scene_measurements"] + " (19)"
    overview = panel.find("./div[@class='table-wrap scene-overview']/table/tbody")
    details = measurements.findall("./details[@class='scene-detail']")
    assert len(overview) == len(details) == 19
    for row, detail in zip(overview, details, strict=True):
        identifier = detail.attrib["data-scene"].replace(":", "-")
        link = row.find("th/a")
        target = f"scene-evidence-{identifier}"
        assert link.attrib["href"] == link.attrib["data-jump"] == "#" + target
        assert detail.find(f"./div[@id='{target}'][@tabindex='-1']") is not None
        assert detail.find(f"./div[@id='scene-metrics-{identifier}']/table") is not None
        assert "open" not in detail.attrib and "name" not in detail.attrib
        assert len(detail.findall(".//tbody/tr")) == 16
    # Plans stay outside the measured catalogue and never acquire fabricated values.
    planned = panel.find("./details[@class='scene-planned']")
    assert planned is not None and planned.find(".//table") is None
    assert "15:1" in "".join(planned.itertext())


def test_scene_panel_explains_chapter_fallback_when_no_separators_are_present():
    config = CorpusConfig()
    labels = get_language_profile("en").labels
    text = "## Chapter\n\nThe door opens.\n\nThe wind rises."
    with_chapters = scene_report(text, config)
    with_scenes = scene_report(text.replace("\n\nThe wind", "\n\n---\n\nThe wind"), config)
    assert labels["pacing_units_note"] in render_scenes_panel(with_chapters, labels)
    assert labels["pacing_units_note"] not in render_scenes_panel(with_scenes, labels)


@pytest.mark.parametrize("count", (16, 17))
def test_dialogue_keeps_every_chapter_in_manuscript_order_including_zero_turns(count):
    text = "\n\n".join(
        f"## Synthetic chapter {number}\n\n"
        + ('"Come here." ' * number if number < count else "The garden was silent.")
        for number in range(1, count + 1)
    )
    report = dialogue_report(text, CorpusConfig(language="en")).to_dict()
    panel = ElementTree.fromstring(render_dialogue_panel(report))  # noqa: S314
    chart = panel.find("./div[@class='dist scrollable']")
    assert chart is not None, "Complete chapter coverage uses the existing bounded chart"
    assert "Counted text" not in "".join(panel.itertext())
    assert [row.attrib["data-jump"] for row in chart] == [f"#ch-{number}" for number in range(1, count + 1)]
    for row in chart:
        assert row.attrib["data-layer"] == "dialogue"
        link = row.find("a")
        assert link.attrib["href"] == row.attrib["data-jump"]
        assert link.attrib["data-layer"] == "dialogue"
    assert chart[0].findtext("./span[@class='val']").endswith(" · 1 Recognized span")
    assert chart[-1].findtext("./span[@class='val']") == "0.0% · 0 Recognized spans"
    details = panel.find("./details[@class='panel-disclosure dialogue-measurements']")
    assert details is not None and "open" not in details.attrib
    rows = details.findall(".//tbody/tr")
    assert len(rows) == count
    assert rows[0].findall("td")[1].text == "1 (100.0%)"
    assert rows[-1].findall("td")[1].text == "0 (—)"


@pytest.mark.parametrize("locale", LOCALES)
def test_dialogue_without_spans_keeps_measured_zeros_and_omits_undefined_ratios(locale):
    labels = get_language_profile(locale).labels
    config = CorpusConfig(language="en")
    report = dialogue_report("The garden was silent.", config).to_display_dict(config)
    panel = ElementTree.fromstring(render_dialogue_panel(report, labels, locale))  # noqa: S314
    summary = panel.findall("./div[@class='kpi-row']/div")
    assert [tile.findtext("b") for tile in summary] == ["0", "0", pct(0, locale)]
    tiles = {
        "".join(tile.find("span").itertext()): tile.findtext("b")
        for tile in panel.findall("./details[@id='dialogue-corpus-details']/div/div")
    }
    assert tiles[labels["dlg_avg_turn"]] == "—"
    assert tiles[labels["dlg_short_turns"].format(max_words=config.short_turn_max_words)] == "—"
    assert tiles[labels["dlg_turns_per_1000"]] == tiles[labels["dlg_tags_per_1000"]] == num(0, locale)
    assert tiles[labels["dlg_tags"]] == tiles[labels["dlg_adverbial_tags"]] == "0 (—)"
    assert [cell.text for cell in panel.findall(".//tbody/tr/td")[:4]] == ["0", "0 (—)", "0", "—"]


@pytest.mark.parametrize(("text", "summary", "avg", "rate", "short", "tags", "adverbial"), [
    ("", ["0", "0", "—"], "—", "—", "—", "0 (—)", "0 (—)"),
    ('"?" She paused.', ["1", "0", "0.0%"], "0.0", "500.0", "0.0%", "0 (0.0%)", "0 (—)"),
    ('"Come closer. Look."', ["1", "3", "100.0%"], "3.0", "333.3", "0.0%", "0 (0.0%)", "0 (—)"),
    ('"Try again," he said.', ["1", "2", "50.0%"], "2.0", "250.0", "100.0%", "1 (100.0%)", "0 (0.0%)"),
])
def test_dialogue_rates_use_independent_word_span_and_tag_counts(text, summary, avg, rate, short, tags, adverbial):
    config = CorpusConfig(language="en", short_turn_max_words=2)
    report = dialogue_report(text, config).to_display_dict(config)
    panel = ElementTree.fromstring(render_dialogue_panel(report))  # noqa: S314
    assert [tile.findtext("b") for tile in panel.findall("./div[@class='kpi-row']/div")] == summary
    tiles = panel.findall("./details[@id='dialogue-corpus-details']/div/div")
    assert [tile.findtext("b") for tile in tiles[:3]] == [avg, rate, short]
    tag_tiles = [tile for tile in tiles if tile.findtext("span") in ("Dialogue tags", "Adverbial tags")]
    assert [tile.findtext("b") for tile in tag_tiles] == [tags, adverbial]
    if report["chapters"]:
        cells = panel.findall(".//tbody/tr/td")
        assert cells[1].text == f'{report["short_turns"]} ({short})'
        assert cells[3].text == (num(report["dialogue_asl"]) if report["dialogue_words"] else "—")


@pytest.mark.parametrize("locale", LOCALES)
def test_dialogue_summary_names_and_counts_the_words_in_marked_speech(locale):
    labels = get_language_profile(locale).labels
    report = dialogue_report("—Ven aquí.\nLa puerta se cerró.", CorpusConfig(language="es")).to_dict()
    panel = ElementTree.fromstring(render_dialogue_panel(report, labels, locale))  # noqa: S314
    summary = panel.findall("./div[@class='kpi-row']/div")
    assert summary[1].findtext("b") == "2"
    assert summary[1].findtext("span") == labels["measurement_quoted_words"] == labels["dialogue"]
    assert summary[2].findtext("span/span") == labels["analysis_dialogue_share"]


@pytest.mark.parametrize("locale", LOCALES)
def test_pacing_names_the_bar_measurement_and_explains_the_existing_hook_heuristic(locale):
    labels = get_language_profile(locale).labels
    report = pacing_report('## Synthetic chapter\n\nThe garden was still.\n\n"Why?"', CorpusConfig(language="en")).to_dict()
    assert report["chapter_list"][0]["hook_score"] == 3
    panel = ElementTree.fromstring(render_pacing_panel(report, labels, locale))  # noqa: S314
    help_texts = [span.attrib["data-help"] for span in panel.findall(".//span[@class='help']")]
    assert labels.get("help_pacing_hook") and labels["help_pacing_hook"].replace("{max_words}", "8") in help_texts
    assert labels.get("help_pacing_cohesion") in help_texts
    assert labels["help_pacing_monotony"].replace("{min_run}", "3") in help_texts
    details = panel.find("./details[@class='panel-disclosure pacing-measurements']")
    assert details is not None and "open" not in details.attrib
    assert len(details.findall(".//tbody/tr")) == 1
    guide = panel.find("./p[@class='panel-guide']")
    assert guide is not None
    assert labels["pacing_scale"] in "".join(guide.itertext())
    value = panel.find("./div[@class='dist scrollable']/div/span[@class='val']")
    assert FEATURE_UNITS[locale]["asl"] in "".join(value.itertext())
    assert panel.find("./div[@class='kpi-row']") is None
    assert details.find("./div[@class='kpi-row']") is not None
    assert details.find(".//tbody/tr").findall("td")[2].text == "3"
    sparkline = details.find(".//span[@class='sparkline']")
    assert sparkline is not None and sparkline.text


def test_narration_explains_the_configured_quotation_and_closing_lengths():
    from lixity.pipeline import analyze_document, supplementary_reports
    from lixity.style_fingerprint import FingerprintThresholds

    text = '## Chapter\n\n"Stay here." She watched the room. She felt cold. She waited. "I will return when the rain stops."'
    config = CorpusConfig(short_turn_max_words=3, long_turn_min_words=7, hook_short_sentence=5, monotony_min_run=4)
    analysis = analyze_document(text, config, FingerprintThresholds())
    reports = supplementary_reports(text, config, analysis)
    assert reports["dialogue"]["short_turns"] == reports["dialogue"]["long_turns"] == 1
    assert reports["pacing"]["chapter_list"][0]["hook_score"] == 1
    assert reports["pacing"]["repeated_start_runs"] == 0
    labels = get_language_profile("en").labels
    dialogue = render_dialogue_panel(reports["dialogue"], labels, "en")
    pacing = render_pacing_panel(reports["pacing"], labels, "en")
    assert "Short spans (≤ 3 words)" in dialogue
    assert "Long spans (≥ 7 words)" in dialogue
    assert "1–3 words" in dialogue
    assert "1–5 words" in pacing
    assert "4 or more consecutive sentences" in pacing
    assert "≥ 3" not in pacing
    assert "≤ 12 words" not in dialogue
    assert "1–8 words" not in pacing


def test_pacing_sticky_examples_explain_measured_counts_without_guessing_a_rule():
    sentence = "In the garden she said that it was in the way and that it would be there."
    config = CorpusConfig(language="en", sticky_min_words=9, sticky_glue_pct=55.125)
    report = pacing_report("## Synthetic chapter\n\n" + (sentence + " ") * 24, config).to_dict()
    assert "sticky_rule" not in report
    report["sticky_rule"] = {"min_words": config.sticky_min_words, "min_pct": config.sticky_glue_pct}
    panel = ElementTree.fromstring(render_pacing_panel(report, language_key="en"))  # noqa: S314
    detail = panel.find("./details[@class='panel-disclosure pacing-sticky-items']")
    assert detail is not None and "open" not in detail.attrib
    assert "at least 9 words and at least 55.125% function words" in "".join(detail.itertext())
    assert "Showing 20 of 24 matching sentences." in "".join(detail.itertext())
    assert len(detail.findall("./ul/li")) == 20
    first = detail.find("./ul/li")
    assert first.findtext("p") == sentence
    assert "13 of 17 words are function words (76.47%)" in "".join(first.itertext())
    assert first.find("./p/a").attrib["href"] == "#ch-1"

    del report["sticky_rule"]
    legacy = render_pacing_panel(report, language_key="en")
    assert "The thresholds are unavailable in this report." in legacy
    assert "13 of 17 words are function words (76.47%)" in legacy


@pytest.mark.parametrize("locale", LOCALES)
def test_stratified_mattr_help_uses_windows_of_matching_tokens(locale):
    labels = get_language_profile(locale).labels
    metrics = CorpusAnalyzer(CorpusConfig(language="en")).analyze_text(
        "She walked under a colorful sky. " * DEFAULT_STRATIFIED_WINDOW
    )
    panel = ElementTree.fromstring(render_sentence_dist_panel(metrics, labels, locale))  # noqa: S314
    tips = panel.findall("./details//span[@class='help']")
    assert [tip.text for tip in tips] == [labels["lex_action_mattr"], labels["lex_desc_mattr"]]
    for tip, key in zip(tips, ("help_lex_action", "help_lex_desc"), strict=True):
        assert "{window}" in labels[key]
        assert tip.attrib["data-help"] == labels[key].format(window=DEFAULT_STRATIFIED_WINDOW)


def test_stratified_mattr_keeps_each_minimum_and_resolves_partial_labels():
    analyzer = CorpusAnalyzer(CorpusConfig(language="en"))
    text = "She walked home. "
    short = analyzer.analyze_text(text * (DEFAULT_STRATIFIED_WINDOW - 1))
    assert "MATTR" not in render_sentence_dist_panel(short)
    metrics = analyzer.analyze_text(text * DEFAULT_STRATIFIED_WINDOW)
    labels = {"lex_action_mattr": "Verb matches"}
    panel = ElementTree.fromstring(render_sentence_dist_panel(metrics, labels))  # noqa: S314
    tip, = panel.findall("./details//span[@class='help']")
    assert tip.text == "Verb matches"
    assert f"{DEFAULT_STRATIFIED_WINDOW} words matching verb patterns" in tip.attrib["data-help"]


def test_sentence_distribution_names_the_effective_word_ranges():
    config = CorpusConfig(language="en", short_sentence_max=3, medium_sentence_max=5, long_sentence_max=7)
    metrics = CorpusAnalyzer(config).analyze_text("This is short. These sentences now differ. How many words are there now? This sentence has more words than the others.")
    panel = ElementTree.fromstring(render_sentence_dist_panel(metrics))  # noqa: S314
    assert [node.text for node in panel.findall(".//div[@class='row']/span[@class='label']")] == [
        "Short (≤ 3 words)", "Medium (4–5 words)", "Long (6–7 words)", "Very long (> 7 words)",
    ]
    assert [node.text for node in panel.findall(".//div[@class='row']/span[@class='val']")] == ["1 · 25.0%"] * 4
    assert "_word_bounds" not in metrics.sentence_dist.model_dump()
    restored = CorpusMetrics.model_validate(metrics.model_dump())
    legacy = ElementTree.fromstring(render_sentence_dist_panel(restored))  # noqa: S314
    assert "The word limits for these groups are unavailable in this report." in "".join(legacy.itertext())
    assert [node.text for node in legacy.findall(".//div[@class='row']/span[@class='label']")] == [
        "Short", "Medium", "Long", "Very long",
    ]
    assert [node.text for node in legacy.findall(".//div[@class='row']/span[@class='val']")] == ["1 · 25.0%"] * 4


@pytest.mark.parametrize("locale", LOCALES)
def test_showing_panel_renders_immersion_pills_in_all_locales(locale):
    labels = get_language_profile(locale).labels
    text = (
        "## Chapter 1\n\n"
        + "He felt the bitter cold smoke and heard the whisper in the dark night. " * 20
        + "\n\n## Chapter 2\n\n"
        + '"Stop!" she shouted in fear. ' * 20
        + "\n\n## Chapter 3\n\n"
        + "He sensed the sweet fragrance and saw the flash. " * 20
    )
    report = showing_report(text, CorpusConfig(language="en")).to_dict()
    panel = ElementTree.fromstring(render_showing_panel(report, labels, locale))  # noqa: S314
    pills = panel.findall(".//span[@class='immersion-pill']")
    assert len(pills) == 2
    assert any(labels["show_sensory"] in "".join(p.itertext()) for p in pills)
    assert any(labels["show_immersion"] in "".join(p.itertext()) for p in pills)


def test_word_patterns_keep_supported_examples_when_comparison_is_unavailable():
    labels = get_language_profile("de").labels
    report = {"chapter_list": [{"chapter_num": 1, "title": "Ankunft", "comparable": False}]}
    panel = ElementTree.fromstring(render_showing_panel(  # noqa: S314
        report, labels, "de", available_layers=frozenset({"asl", "dialogue", "echo"}),
    ))
    assert labels["layer_language_unavailable"] in "".join(panel.itertext())
    assert [button.attrib["data-layer"] for button in panel.findall(".//button[@data-pattern-jump]")] == ["dialogue"]


@pytest.mark.parametrize("locale", LOCALES)
def test_dialogue_panel_surfaces_voice_separation_and_adverbial_tags(locale):
    labels = get_language_profile(locale).labels
    report = {
        "turns": 4,
        "dialogue_pct": 35.0,
        "avg_turn_words": 8.5,
        "turns_per_1000": 40.0,
        "dialogue_tag_available": True,
        "dialogue_tags": 3,
        "dialogue_tag_pct": 75.0,
        "dialogue_tags_per_1000": 30.0,
        "adverbial_tag_available": True,
        "adverbial_tags": 2,
        "adverbial_tag_pct": 66.7,
        "voice_separation": {
            "available": True,
            "dialogue_words": 40,
            "narrative_words": 80,
            "dialogue_asl": 6.5,
            "narrative_asl": 14.2,
            "asl_delta": -7.7,
            "cosine_similarity": 0.42,
            "separation_label": "distinct",
        },
        "chapters": [],
    }
    html = render_dialogue_panel(report, labels, locale)
    panel = ElementTree.fromstring(html)  # noqa: S314
    headline = panel.find("./div[@class='kpi-row']")
    assert headline is not None
    assert [node.findtext("b") for node in headline] == ["4", pct(35, locale)]
    assert labels["analysis_dialogue_share"] in "".join(headline.itertext())
    extra = panel.find("./details[@id='dialogue-corpus-details']")
    assert extra is not None and "open" not in extra.attrib
    assert extra.findtext("summary") == labels["analysis_dialogue_corpus_details"]
    text = "".join(extra.itertext())
    assert labels["dlg_adverbial_tags"] in text
    assert labels["dlg_voice_separation"] in text
    assert labels["dlg_voice_sep_distinct"] in text
    assert "6" in text and "14" in text


@pytest.mark.parametrize("locale", LOCALES)
def test_scenes_panel_surfaces_evidence_with_no_legacy_dynamic_verdict(locale):
    from lixity.ui.narration import FEATURES

    labels = get_language_profile(locale).labels
    features = {field: 0.0 for field, _, _ in FEATURES}
    features.update({"asl": 12.5, "dialog_pct": 20.0})
    scenes = {
        "items": [
            {
                "id": "1:1",
                "chapter": 1,
                "scene": 1,
                "chapter_title": "Chapter 1",
                "group": "",
                "words": 150,
                "sentences": 12,
                "features": features,
                "standard_errors": {},
                "targets": {},
                "scene_dynamic": "accelerating",
                "asl_shift": -2.5,
                "dialogue_shift": 4,
                "within_scene": {
                    "first": {"words": 82, "sentences": 6, "quote_words": 14},
                    "second": {"words": 68, "sentences": 6, "quote_words": 16},
                },
                "quote_blocks": {"short": 2, "medium": 1, "long": 0, "words": 30, "unresolved_ranges": 0},
                "filter_per_1000": 6.67,
                "sensory_per_1000": 13.33,
            }
        ],
        "baselines": {},
        "quote_block_limits": {"short_max_words": 12, "long_min_words": 80},
        "within_scene_limits": {"min_words": 120, "min_sentences": 2},
        "pacing_plateaus": [
            {
                "start_id": "1:1",
                "end_id": "1:3",
                "scene_count": 3,
                "mean_asl": 12.5,
                "reason": "low_exit_hooks",
            }
        ],
    }
    html = render_scenes_panel(scenes, labels, locale)
    panel = ElementTree.fromstring(html)  # noqa: S314
    text = "".join(panel.itertext())
    assert labels["scene_dynamic_accelerating"] not in text
    assert labels["scene_quote_lengths"] in text
    assert labels["scene_voice_question"] in text
    assert {node.get("data-claim-level") for node in panel.findall(".//*[@data-claim-level]")} == {
        "L0", "L1", "L2", "L3",
    }
    assert labels["scene_filter_per_1000"] in text
    assert labels["scene_sensory_per_1000"] in text
    assert labels["scene_pacing_plateaus"] in text
    assert labels["scene_plateau_low_exit_hooks"] in text


@pytest.mark.parametrize("locale", LOCALES)
def test_scenes_panel_surfaces_implicit_breaks(locale):
    from lixity.ui.narration import FEATURES

    labels = get_language_profile(locale).labels
    features = {field: 0.0 for field, _, _ in FEATURES}
    scenes = {
        "items": [
            {
                "id": "1:1",
                "chapter": 1,
                "scene": 1,
                "chapter_title": "Chapter 1",
                "group": "",
                "words": 150,
                "sentences": 12,
                "features": features,
                "standard_errors": {},
                "targets": {},
            }
        ],
        "baselines": {},
        "implicit_breaks": [
            {
                "chapter": 1,
                "scene": 1,
                "paragraph_index": 4,
                "cue_type": "time+place+cohesion_drop",
                "cohesion_similarity": 0.03,
                "snippet": "Am nächsten Morgen am Bahnhof...",
            }
        ],
    }
    html = render_scenes_panel(scenes, labels, locale)
    panel = ElementTree.fromstring(html)  # noqa: S314
    text = "".join(panel.itertext())
    assert labels["scene_implicit_breaks"] in text
    assert labels["scene_implicit_breaks_hint"] in text
    assert labels["scene_cue_time"] in text
    assert labels["scene_cue_place"] in text
    assert labels["scene_cue_cohesion_drop"] in text
    assert labels["scene_cohesion_similarity"] in text
    assert "Am nächsten Morgen am Bahnhof..." in text


@pytest.mark.parametrize("locale", LOCALES)
def test_pacing_panel_surfaces_rhythm_profile(locale):
    labels = get_language_profile(locale).labels
    report = {
        "scenes": 2,
        "avg_scene_words": 200.0,
        "hook_score_mean": 1.5,
        "rhythm_profile": {
            "available": True,
            "sentences": 24,
            "asl_cv": 0.45,
            "asl_iqr": 8.5,
            "length_entropy": 1.42,
            "normalized_entropy": 0.90,
            "bucket_shares": {"short": 0.25, "medium": 0.50, "long": 0.25},
        },
        "chapter_list": [
            {"chapter_num": 1, "title": "Kapitel 1", "asl": 12.0, "hook_score": 2}
        ],
    }
    html = render_pacing_panel(report, labels, locale)
    panel = ElementTree.fromstring(html)  # noqa: S314
    text = "".join(panel.itertext())
    assert labels["pac_asl_cv"] in text
    assert labels["pac_asl_iqr"] in text
    assert labels["pac_length_entropy"] in text
    assert labels["pac_rhythm_profile"] in text
    assert labels["pac_rhythm_hint"] in text
    assert labels["sentence_group_bounds_unavailable"] in text
    assert [
        node.text for node in panel.findall(".//div[@id='pacing-rhythm-buckets']/div/span")
    ] == [labels["sentence_group_" + key] for key in ("short", "medium", "long")]


def test_pacing_uses_effective_ranges_when_the_middle_group_is_empty():
    report = pacing_report(
        "## Synthetic\n\nA quiet morning. The river crossed the field beside the trees, "
        "passed the old gate and ran towards the village along a narrow muddy path.",
        CorpusConfig(short_sentence_max=21, medium_sentence_max=24, long_sentence_max=30),
    ).to_dict()
    assert "rhythm_word_bounds" not in report
    report["rhythm_word_bounds"] = (21, 20)
    panel = ElementTree.fromstring(render_pacing_panel(report))  # noqa: S314
    groups = panel.findall(".//div[@id='pacing-rhythm-buckets']/div")
    assert [group.findtext("span") for group in groups] == [
        "Short (≤ 21 words)", "Medium (empty range)", "Long (> 21 words)",
    ]
    assert [group.findtext("b") for group in groups] == ["50.0%", "0.0%", "50.0%"]


@pytest.mark.parametrize("locale", LOCALES)
def test_dialogue_panel_surfaces_indirect_speech(locale):
    labels = get_language_profile(locale).labels
    report = {
        "turns": 4,
        "dialogue_pct": 15.0,
        "avg_turn_words": 8.0,
        "turns_per_1000": 10.0,
        "indirect_speech_available": True,
        "indirect_speech": 7,
        "indirect_speech_per_1000": 17.5,
        "chapters": [
            {
                "chapter_num": 1,
                "title": "Kapitel 1",
                "turns": 4,
                "dialogue_pct": 15.0,
                "short_turns": 2,
                "short_turn_pct": 50.0,
                "long_turns": 0,
                "dialogue_asl": 8.0,
                "narration_asl": 14.0,
                "asl_contrast": -6.0,
                "indirect_speech_per_1000": 17.5,
            }
        ],
    }
    html = render_dialogue_panel(report, labels, locale)
    panel = ElementTree.fromstring(html)  # noqa: S314
    text = "".join(panel.itertext())
    assert labels["dlg_indirect_speech"] in text
    assert labels["dlg_indirect_speech_per_1000"] in text
    assert "7" in text


@pytest.mark.parametrize("locale", LOCALES)
def test_characters_panel_surfaces_character_voices(locale):
    from lixity.ui.narration import render_characters_panel

    labels = get_language_profile(locale).labels
    report = {
        "chapters": 2,
        "figures": [
            {
                "name": "Effi",
                "mentions": 12,
                "chapters_present": [1, 2],
                "first_chapter": 1,
                "last_chapter": 2,
                "longest_gap": 0,
                "presence_ratio": 1.0,
            }
        ],
        "character_voices": {
            "min_turns": 3,
            "narrator": {
                "words": 500,
                "asl": 16.0,
                "question_excl_rate": 4.0,
                "function_word_share": 48.0,
            },
            "characters": [
                {
                    "name": "Effi",
                    "status": "available",
                    "turns": 5,
                    "min_turns": 3,
                    "words": 60,
                    "dialogue_asl": 7.5,
                    "question_excl_rate": 40.0,
                    "function_word_share": 52.0,
                    "narrator_asl_delta": -8.5,
                    "narrator_question_excl_delta": 36.0,
                    "narrator_function_word_delta": 4.0,
                },
                {
                    "name": "Innstetten",
                    "status": "insufficient_turns",
                    "turns": 1,
                    "min_turns": 3,
                    "words": 10,
                    "dialogue_asl": None,
                    "question_excl_rate": None,
                    "function_word_share": None,
                    "narrator_asl_delta": None,
                    "narrator_question_excl_delta": None,
                    "narrator_function_word_delta": None,
                },
            ],
        },
    }
    html = render_characters_panel(report, [], labels, locale)
    panel = ElementTree.fromstring(html)  # noqa: S314
    text = "".join(panel.itertext())
    assert labels["chr_voices_title"] in text
    assert labels["chr_voices_hint"] in text
    assert labels["chr_voice_narrator"] in text
    assert labels["chr_voice_insufficient"] in text
    assert "Effi" in text
    assert "Innstetten" in text


@pytest.mark.parametrize("locale", LOCALES)
def test_reader_metric_options_match_available_measurements_and_reference(locale):
    from lixity.style_fingerprint import LAYER_FEATURES
    from lixity.ui.manuscript_reader import reading_metric_control
    from lixity.ui.metric_reference import METRIC_REFERENCE_ENTRIES

    labels = get_language_profile(locale).labels
    control = reading_metric_control(labels, locale, {}, include_evidence=True, report=False)
    wrapper = ElementTree.fromstring(control).find("span[@class='ctl-select']")  # noqa: S314
    select = wrapper.find("select")
    assert select.attrib["aria-label"] == labels["analysis_measure"]
    assert wrapper.find("svg").attrib["aria-hidden"] == "true"
    options = {item.attrib["value"]: item for item in select.findall(".//option")}
    assert list(options) == ["asl", "function", "sticky", "dialogue", "dialogue_tag", "indirect_speech",
                             "filter", "sensory", "echo", "passive", "modal", "nominal"]
    for key, item in options.items():
        if key:
            assert item.attrib["data-reference"] == f"measure-{key}"
            assert item.attrib["data-reference"] in METRIC_REFERENCE_ENTRIES
            inline = item.attrib.get("data-inline-evidence") == "1"
            assert inline == (key == "dialogue" or key not in LAYER_FEATURES)
            assert item.text == labels[("layer_" if key in LAYER_FEATURES else "evidence_layer_") + key]
            assert item.attrib["data-hint"] == labels[("layer_hint_" if key in LAYER_FEATURES else "reading_help_evidence_") + key]
            if inline:
                assert item.attrib["data-comparable"] == "0"
                assert item.attrib["data-unit"] == ""

    report = reading_metric_control(labels, locale, {}, include_evidence=False, report=True)
    assert 'data-inline-evidence="1"' not in report
    assert 'value="dialogue"' not in report


@pytest.mark.parametrize("locale", LOCALES)
def test_characters_panel_surfaces_character_interactions(locale):
    from lixity.ui.narration import render_characters_panel

    labels = get_language_profile(locale).labels
    report = {
        "chapters": 2,
        "figures": [
            {
                "name": "Alice",
                "mentions": 10,
                "chapters_present": [1, 2],
                "first_chapter": 1,
                "last_chapter": 2,
                "longest_gap": 0,
                "presence_ratio": 1.0,
            }
        ],
        "character_interactions": {
            "pairs": [
                {"a": "Alice", "b": "Bob", "turn_exchanges": 4, "co_chapters": 2}
            ],
            "turn_dominance": [
                {"name": "Alice", "turns": 5, "words": 40, "word_share": 66.7, "turn_share": 62.5},
                {"name": "Bob", "turns": 3, "words": 20, "word_share": 33.3, "turn_share": 37.5},
            ],
        },
    }
    html = render_characters_panel(report, [], labels, locale)
    panel = ElementTree.fromstring(html)  # noqa: S314
    text = "".join(panel.itertext())
    assert labels["chr_interactions_title"] in text
    assert labels["chr_interactions_hint"] in text
    assert labels["chr_interaction_pair"] in text
    assert labels["chr_turn_exchanges"] in text
    assert labels["chr_co_chapters"] in text
    assert labels["chr_turn_share"] in text
    assert labels["chr_word_share"] in text
    assert "Alice ↔ Bob" in text


def test_manuscript_editor_js_has_phase2_enriched_diff_and_write_nudge():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    editor_js = (root / "src" / "lixity" / "ui" / "assets" / "manuscript-editor.js").read_text(encoding="utf-8")
    reader_css = (root / "src" / "lixity" / "ui" / "assets" / "manuscript-reader.css").read_text(encoding="utf-8")
    for field in ("length_entropy", "sticky_pct", "indirect_speech_per_1000"):
        assert field in editor_js
    assert "write-nudge" in editor_js
    assert "write-nudge" in reader_css
    assert "prefers-reduced-motion: reduce" in reader_css


def test_pacing_merges_sentence_distribution_with_jump_intervals():
    import json

    text = "## Chapter 1\n\nShort one. Another short sentence here. The quiet river ran slowly across the wide stony meadow.\n"
    cfg = CorpusConfig(language="en", short_sentence_max=3, medium_sentence_max=6, long_sentence_max=10)
    metrics = CorpusAnalyzer(cfg).analyze_text(text)
    report = pacing_report(text, cfg).to_dict()
    report["sentence_group_matches"] = {
        "rhythm": {"short": [{"paragraph_id": "p-0", "span_index": 0}], "medium": [], "long": []},
        "distribution": {"short": [{"paragraph_id": "p-0", "span_index": 0}], "medium": [], "long": [], "very_long": []},
    }
    panel = ElementTree.fromstring(render_pacing_panel(report, metrics=metrics))  # noqa: S314
    assert json.loads(panel.attrib["data-sentence-group-matches"]) == report["sentence_group_matches"]
    dist = panel.find(".//div[@class='rhythm-sentence-dist']")
    assert dist is not None
    rows = dist.findall(".//div[@class='dist']/div[@class='row']")
    assert len(rows) == 4
    assert rows[0].attrib.get("data-rhythm-min-words") == "1"
    assert rows[0].attrib.get("data-rhythm-max-words") == "3"
    assert rows[0].attrib.get("data-rhythm-group") == "short"
    jump_buttons = dist.findall(".//button[@data-rhythm-min-words]")
    assert len(jump_buttons) == 3
    assert rows[3].find(".//button") is None


def test_motifs_panel_forwards_codepoint_unit_and_quotation_context():
    import json


    motifs = {
        "chapters": 1,
        "repeated_phrases": [
            {
                "phrase": "es ist so, dass",
                "count": 1,
                "chapters": [1],
                "mapped_occurrence_count": 1,
                "occurrences": [
                    {
                        "paragraph_id": "p-0",
                        "chapter": 1,
                        "start_line": 3,
                        "start": 1,
                        "end": 16,
                        "offset_unit": "unicode_codepoint",
                        "quote": "es ist so, dass",
                        "excerpt": "„es ist so, dass…“",
                        "quotation_context": "in_quotation",
                    }
                ],
            }
        ],
    }
    panel = ElementTree.fromstring(render_motifs_panel(motifs))  # noqa: S314
    group = panel.find(".//div[@data-motif-group]")
    assert group is not None and group.find(".//button[@data-motif-select]") is not None
    payload = json.loads(group.attrib["data-motif-occurrences"])
    assert payload[0]["offset_unit"] == "unicode_codepoint"
    assert payload[0]["quotation_context"] == "in_quotation"






@pytest.mark.parametrize("locale", LOCALES)
def test_metric_deep_links_include_interpretation_and_counting_floors(locale):
    from lixity.diversity import DEFAULT_MATTR_WINDOW, MIN_TOKENS_LD
    from lixity.ui.metric_reference import metric_reference_document

    document = metric_reference_document(locale)
    reviews = {
        key: document.split(f'<div id="measure-{key}">', 1)[1].split("</div>", 1)[0].split("<p>")[2]
        for key in ("hd_d", "flesch", "lix", "sentence_cv", "chapter_deviation")
    }
    assert f"{MIN_TOKENS_LD}" in reviews["hd_d"]
    assert f"{DEFAULT_MATTR_WINDOW}" in reviews["hd_d"]
    assert reviews["flesch"] != reviews["lix"]


def test_unavailable_generic_dialogue_patterns_do_not_read_as_measured_zero():
    config = CorpusConfig(language="generic")
    report = dialogue_report("The garden was silent.", config).to_display_dict(config)
    panel = ElementTree.fromstring(render_dialogue_panel(report))  # noqa: S314
    cells = panel.findall(".//tbody/tr/td")
    assert [cell.text for cell in cells[-2:]] == ["—", "—"]
    assert cells[0].text == "0"


@pytest.mark.parametrize("locale", LOCALES)
def test_character_review_uses_measured_mentions_and_keeps_aliases_together(locale):
    from lixity.characters import presence_report
    from lixity.ui.narration import render_characters_panel

    labels = get_language_profile(locale).labels
    report = presence_report(
        "## One\n\nMara and Maria.\n\n## Two\n\nNothing.\n\n## Three\n\nMai.",
        {"Mara|Mai": "Mara", "Maria": "Maria", "Absent": "Marx"},
        CorpusConfig(language=locale),
    )
    panel = ElementTree.fromstring(render_characters_panel(report, [], labels, locale))  # noqa: S314 - synthetic fixture
    review = panel.findall(".//details[@class='character-review']")
    assert [item.findtext("summary") for item in review] == [
        labels[key] for key in ("chr_similar", "chr_arrivals", "chr_returns")
    ]
    assert [a.text for a in review[0].iter("a")] == ["Mara", "Maria"]
    assert [a.get("href") for a in review[1].iter("a")] == ["#ch-1"]
    assert [a.get("href") for a in review[2].iter("a")] == ["#ch-1", "#ch-3"]


def test_character_review_normalizes_names_without_matching_short_or_identical_labels():
    from lixity.ui.narration import _similar_names

    assert _similar_names(["Léa", "LE\u0301A", "Lea", "Le", "Mara", "Mark"]) == [
        ("Léa", "Lea"), ("Mara", "Mark")
    ]
    assert not _similar_names(["Mara", "Arma"])
    assert not _similar_names(["x" * 1000, "x" * 1001])


@pytest.mark.parametrize("locale", LOCALES)
def test_sensory_transition_links_first_largest_change_in_reading_order(locale):
    labels = get_language_profile(locale).labels
    chapters = [
        {"chapter_num": i, "comparable": True, "sensory_density": value}
        for i, value in enumerate((2.3, 2.4, 0, 2.4), 1)
    ]
    report = {"chapter_list": chapters, "sensory_density_mean": 1.775}
    panel = ElementTree.fromstring(render_showing_panel(report, labels, locale))  # noqa: S314
    review = panel.find(".//p[@class='ctl-note sensory-transition']")
    assert review is not None
    assert labels["sensory_question"] in "".join(review.itertext())
    assert [a.get("href") for a in review.findall("a[@data-layer='sensory']")] == ["#ch-2", "#ch-3"]


def test_sensory_transition_respects_gaps_missing_layers_and_uniform_chapters():
    chapters = [
        {"chapter_num": i, "comparable": i != 2, "sensory_density": value}
        for i, value in enumerate((9, 0, 1, 1), 1)
    ]
    report = {"chapter_list": chapters, "sensory_density_mean": 3.67}
    assert "sensory-transition" not in render_showing_panel(report)
    chapters[1]["comparable"] = True
    assert "sensory-transition" not in render_showing_panel(report, available_layers=frozenset({"filter"}))
    del chapters[1]["sensory_density"]
    assert "sensory-transition" not in render_showing_panel(report)


def test_pacing_keeps_corpus_scope_period_and_caveats_together():
    report = {
        "chapter_list": [{"chapter_num": 1}],
        "genre_corridor": {
            "metrics": {"asl": {"observed": 12, "low": 10, "high": 15}},
            "provenance": {
                "corpus_scope": " Fiction & memoir ",
                "period_scope": "1900–1950",
                "caveats": ["Small sample", "Translations < 5%"],
            },
        },
    }
    assert "Fiction &amp; memoir · 1900–1950 · Small sample · Translations &lt; 5%" in render_pacing_panel(report)


def test_repeated_phrase_without_chapter_locations_has_no_jump():
    report = {"repeated_phrases": [{"phrase": "Here & there", "count": 3, "chapters": []}]}
    html = render_motifs_panel(report)
    assert '<tr><td class="name">Here &amp; there</td><td class="num">3</td>' in html
    assert "data-jump" not in html


def test_character_reader_links_follow_aliases_and_fall_back_for_unaligned_prose():
    from dataclasses import replace

    from lixity.characters import ResolvedCharacters, presence_report, reader_character_report
    from lixity.config import resolve_thresholds
    from lixity.pipeline import analyze_document
    from lixity.ui.narration import render_characters_panel

    text = (
        "## Start\n\nMarathon.\n\n**Mai** called Mara.\n\nMara left.\n\n"
        "## Gap\n\nShe waited.\n\n## Return\n\nRain.\n\n“Where is MAI?”\n\nMara smiled."
    )
    config = CorpusConfig(language="en")
    selection = ResolvedCharacters({"Mara|Mai": "Mara"})
    paragraphs = list(analyze_document(text, config, resolve_thresholds(project_config={})).paragraphs)
    report = reader_character_report(text, selection, config, paragraphs)
    assert report is not None
    figure, = report["figures"]
    assert figure["mentions"] == 5
    assert figure["reader_paragraphs"] == {1: [1, 2], 3: [5, 6]}
    assert "reader_paragraphs" not in presence_report(text, selection.names, config)["figures"][0]
    labels = get_language_profile("en").labels

    def links(data):
        panel = ElementTree.fromstring(render_characters_panel(data, [], labels, "en"))  # noqa: S314
        return [[a.get("href") for a in group.iter("a")] for group in panel.findall(".//details[@class='character-review']")]

    assert links(report) == [["#p-1", "#p-2"], ["#p-2", "#p-5"]]
    paragraphs[5] = replace(paragraphs[5], text="A different version.")
    assert links(reader_character_report(text, selection, config, paragraphs)) == [["#p-2", "#ch-3"]]
    crossing = reader_character_report(text, ResolvedCharacters({r"Mara\.\s+Mara": "Mai"}), config, paragraphs)
    assert crossing["figures"][0]["mentions"] == 1
    assert "reader_paragraphs" not in crossing["figures"][0]


def test_sensory_links_use_first_measured_paragraph_or_keep_the_chapter():
    from dataclasses import replace

    from lixity.config import resolve_thresholds
    from lixity.pipeline import analyze_document

    analysis = analyze_document(
        "## A\n\nOne.\n\nTwo.\n\nThree.\n\n## B\n\nFour.",
        CorpusConfig(language="en"), resolve_thresholds(project_config={}),
    )
    paragraphs = [replace(p, sensory_density=value) for p, value in zip(
        analysis.paragraphs, [0, 1, 2, 0], strict=True,
    )]
    report = {"chapter_list": [
        {"chapter_num": 1, "comparable": True, "sensory_density": 1},
        {"chapter_num": 2, "comparable": True, "sensory_density": 0},
    ], "sensory_density_mean": 0.5}
    html = render_showing_panel(report, get_language_profile("en").labels, "en", paragraphs=paragraphs)
    panel = ElementTree.fromstring(html)  # noqa: S314
    links = panel.findall(".//p[@class='ctl-note sensory-transition']/a")
    assert [a.get("href") for a in links] == ["#p-1", "#ch-2"]
    assert all(a.get("data-layer") == "sensory" for a in links)


@pytest.mark.parametrize("locale", LOCALES)
def test_scenes_panel_renders_four_arc_quarters_without_b_or_svg(locale):
    labels = get_language_profile(locale).labels
    report = synthetic_scenes()
    html = render_scenes_panel(report, labels, locale)
    panel = ElementTree.fromstring(html)  # noqa: S314
    assert panel.find(".//b") is None and panel.find(".//svg") is None
    cards = panel.findall(".//article[@class]")
    assert len([c for c in cards if "scene-arc-card" in c.attrib.get("class", "")]) == 4
    prompts = panel.find(".//details[@class='panel-disclosure scene-arc-questions']")
    assert prompts is not None
    assert "open" in prompts.attrib
    text = "".join(panel.itertext())
    assert labels["scene_arc_title"] in text
    assert labels["scene_transition"] in text
