"""Literal paragraph evidence uses the same configured counters and exact text."""

import importlib
import importlib.util
from dataclasses import replace
from hashlib import sha256

import pytest

from lixity.manuscript_editing import analyze_manuscript_snapshot
from lixity.models import CorpusConfig
from lixity.pipeline import analyze_document, profile_document
from lixity.style_fingerprint import FingerprintThresholds


def build(text, **settings):
    config = CorpusConfig(language="en", **settings)
    paragraphs, _ = profile_document(text, config, FingerprintThresholds())
    spec = importlib.util.find_spec("lixity.paragraph_evidence")
    assert spec is not None, "Shared literal evidence builder is missing"
    module = importlib.import_module("lixity.paragraph_evidence")
    return paragraphs, module.paragraph_evidence(text, config, paragraphs)


def slices(paragraph, layer):
    return [(paragraph.text[span["start"]:span["end"]], span["count"])
            for span in layer["spans"]]


def test_tense_evidence_reuses_counts_and_keeps_metric_contract():
    text = "## Example\n\n😀 Ich halte das Seil. Wir haben gesprochen. Ich halte das Seil.\n"
    config = CorpusConfig(language="de")
    analysis = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    paragraph = analysis.paragraphs[0]
    assert analysis.evidence is not None
    evidence = analysis.evidence[0]
    assert evidence["tense"]["trigger"] == paragraph.tense_trigger
    assert set(evidence["layers"]) == {
        "asl", "function", "dialogue", "filter", "sensory", "modal", "nominal", "passive",
        "sticky", "dialogue_tag", "echo", "indirect_speech",
    }
    assert evidence["tense"]["present"]["count"] == paragraph.present_hits == 2
    assert evidence["tense"]["past"]["count"] == paragraph.past_hits == 1
    assert slices(paragraph, evidence["tense"]["present"]) == [("halte", 1), ("halte", 1)]
    assert slices(paragraph, evidence["tense"]["past"]) == [("haben gesprochen", 1)]
    module = importlib.import_module("lixity.paragraph_evidence")
    public = module.paragraph_evidence(text, config, analysis.paragraphs)[0]
    assert public["tense"] == evidence["tense"]


def test_tense_mapping_preserves_unicode_and_fails_closed_for_inline_code():
    config = CorpusConfig(language="en", praesens_regex=r"(?=é)|é", praeteritum_regex=r"was")
    result = analyze_document("## Example\n\n😀 e\u0301 was here.\n", config, FingerprintThresholds(), include_evidence=True)
    assert result.evidence is not None
    layer = result.evidence[0]["tense"]["present"]
    assert (layer["count"], layer["mapped_count"], layer["status"]) == (2, 1, "partial")
    assert slices(result.paragraphs[0], layer) == [("e\u0301", 1)]
    result = analyze_document("## Example\n\nI was `was` here.\n", config, FingerprintThresholds(), include_evidence=True)
    assert result.evidence is not None
    layer = result.evidence[0]["tense"]["past"]
    assert layer["count"] == result.paragraphs[0].past_hits == 1
    assert layer["status"] == "unavailable" and layer["spans"] == []


def test_repeated_unicode_tokens_and_sentences_keep_their_exact_occurrences():
    paragraphs, evidence = build('## Example\n\n🧭 I think I can. I think I can.\n')
    paragraph, result = paragraphs[0], evidence[0]
    assert result["schema_version"] == "paragraph-evidence/1"
    assert result["offset_unit"] == "unicode_codepoint"
    assert result["paragraph_sha256"] == sha256(paragraph.text.encode()).hexdigest()
    layers = result["layers"]
    assert set(layers) == {
        "asl", "function", "dialogue", "filter", "sensory", "modal", "nominal", "passive",
        "sticky", "dialogue_tag", "echo", "indirect_speech",
    }
    assert slices(paragraph, layers["asl"]) == [("🧭 I think I can.", 1), ("I think I can.", 1)]
    assert [span["words"] for span in layers["asl"]["spans"]] == [4, 4]
    assert slices(paragraph, layers["filter"]) == [("think", 1), ("think", 1)]
    assert [s["start"] for s in layers["filter"]["spans"]] == [4, 19]
    assert slices(paragraph, layers["modal"]) == [("can", 1), ("can", 1)]
    assert layers["dialogue"] == {
        "status": "available", "kind": "dialogue", "count": 0, "mapped_count": 0, "spans": [],
    }


def test_reader_sticky_details_use_sentence_local_captures_without_changing_cli_evidence():
    text = "# Example\n\nA quiet morning. It waits.\n"
    config = CorpusConfig(language="en", word_regex=r"^(\w+)", sticky_min_words=1, sticky_glue_pct=100)
    thresholds = FingerprintThresholds()
    analysis = analyze_document(text, config, thresholds, include_evidence=True)
    assert analysis.evidence is not None
    evidence = analysis.evidence[0]["layers"]
    sticky = evidence["sticky"]
    paragraph = analysis.paragraphs[0]
    assert slices(paragraph, evidence["function"]) == [("A", 1)]
    assert sticky["sticky_rule"] == (1, 100)
    assert [span["function_words"] for span in sticky["spans"]] == [1, 1]
    assert [[paragraph.text[start:end] for start, end in span["function_spans"]]
            for span in sticky["spans"]] == [["A"], ["It"]]

    public = {}
    profile_document(text, config, thresholds, evidence=public)
    layer = public[0]["layers"]["sticky"]
    assert "sticky_rule" not in layer
    assert [set(span) for span in layer["spans"]] == [{"start", "end", "count", "words"}] * 2


def test_profile_asl_averages_the_same_sentence_local_words_as_literal_evidence():
    text = "## Example\n\nA quiet morning. It waits.\n\nIt waits again.\n\n## Next\n\nA fox runs.\n"
    config = CorpusConfig(language="en", word_regex=r"(?m)(^\w+|\bwaits\b)")
    analysis = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    assert analysis.evidence is not None
    assert [p.words for p in analysis.paragraphs] == [2, 2, 1]
    assert [p.asl for p in analysis.paragraphs] == [1.5, 2.0, 1.0]
    assert [span["words"] for span in analysis.evidence[0]["layers"]["asl"]["spans"]] == [1, 2]
    assert [chapter.asl for chapter in analysis.chapters] == [1.67, 1.0]
    assert [chapter.asl for chapter in analysis.metrics.chapters] == pytest.approx([5 / 3, 1.0])
    snapshot = analyze_manuscript_snapshot(text, config=config)
    assert [chapter["asl"] for chapter in snapshot["chapter_metrics"]] == [1.67, 1.0]


def test_capturing_custom_patterns_keep_full_matches_and_nominal_exclusions():
    paragraphs, evidence = build(
        '## Example\n\nI THINK I was seen. "You can go."\n',
        filter_verbs_regex=r"\b(think)\b", passive_regex=r"\b(was) seen\b",
        nominal_regex=r"\b(I)\b",
    )
    paragraph, layers = paragraphs[0], evidence[0]["layers"]
    assert slices(paragraph, layers["filter"]) == [("THINK", 1)]
    assert slices(paragraph, layers["passive"]) == [("was seen", 1)]
    assert slices(paragraph, layers["nominal"]) == [("I", 1), ("I", 1)]
    assert slices(paragraph, layers["dialogue"]) == [("You can go.", 3)]
    assert layers["dialogue"]["count"] == 3
    assert layers["dialogue"]["kind"] == "dialogue"


@pytest.mark.parametrize("overrides", ({}, {"adjective_regex": ""}, {"nominal_regex": r"\bI can\b"}))
def test_default_cues_keep_matches_when_word_denominator_or_other_cues_change(overrides):
    text = "## Example\n\nI THINK and THİNK. I can hear a whİsper.\n"
    config = CorpusConfig(language="en", word_regex=r"\b[a-z]+\b", **overrides)
    analysis = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    assert analysis.evidence is not None
    paragraph = analysis.paragraphs[0]
    chapter = analysis.metrics.chapters[0]
    layers = analysis.evidence[0]["layers"]
    assert paragraph.words == chapter.words == analysis.metrics.tokens == 4
    assert analysis.metrics.filter_count == 3
    assert paragraph.filter_density == chapter.filter_density == 750.0
    assert paragraph.sensory_density == chapter.sensory_density == 250.0
    assert slices(paragraph, layers["filter"]) == [("THINK", 1), ("THİNK", 1), ("hear", 1)]
    assert slices(paragraph, layers["sensory"]) == [("whİsper", 1)]
    if "nominal_regex" in overrides:
        assert slices(paragraph, layers["nominal"]) == [("I can", 1)]


def test_inline_code_and_link_destinations_are_not_silently_counted_or_guessed():
    paragraphs, evidence = build('## Example\n\nI think `think` [think](https://think.example).\n')
    layer = evidence[0]["layers"]["filter"]
    assert paragraphs[0].filter_density == 666.7
    assert layer == {"status": "unavailable", "kind": "pattern", "count": 2,
                     "mapped_count": 0, "spans": [], "reason": "inline_mapping_unavailable"}
    assert evidence[0]["layers"]["passive"]["status"] == "available"
    assert evidence[0]["layers"]["passive"]["count"] == 0


def test_zero_width_matches_preserve_counts_but_never_invent_highlights():
    paragraphs, evidence = build('## Example\n\nI think twice.\n',
                                filter_verbs_regex=r"(?=think)|twice")
    layer = evidence[0]["layers"]["filter"]
    assert layer["status"] == "partial" and layer["reason"] == "zero_width_matches"
    assert (layer["count"], layer["mapped_count"]) == (2, 1)
    assert slices(paragraphs[0], layer) == [("twice", 1)]


def test_default_nominal_function_word_exclusions_and_empty_patterns():
    paragraphs, evidence = build('## Example\n\nThis station can wait.\n',
                                filter_verbs_regex="", passive_regex="")
    layers = evidence[0]["layers"]
    assert slices(paragraphs[0], layers["nominal"]) == [("station", 1)]
    assert layers["filter"]["status"] == "available" and layers["filter"]["count"] == 0
    assert layers["passive"]["status"] == "available" and layers["passive"]["count"] == 0


def test_counted_word_capture_uses_the_capture_range_not_its_prefix():
    paragraphs, evidence = build('## Example\n\nx-can I x-can.\n',
                                word_regex=r"\b(?:x-)?(can|I)\b")
    assert paragraphs[0].words == 3
    assert slices(paragraphs[0], evidence[0]["layers"]["modal"]) == [("can", 1), ("can", 1)]
    assert [span["start"] for span in evidence[0]["layers"]["modal"]["spans"]] == [2, 10]
    assert evidence[0]["layers"]["asl"]["spans"][0]["words"] == 3


def test_default_nominal_exclusions_apply_to_literal_spans_too():
    text = '## Beispiel\n\nZUR Untersuchung, zur Kultur. NUR, nur. Entscheidung.\n'
    config = CorpusConfig(language="de")
    paragraphs, _ = profile_document(text, config, FingerprintThresholds())
    module = importlib.import_module("lixity.paragraph_evidence")
    evidence = module.paragraph_evidence(text, config, paragraphs)
    assert slices(paragraphs[0], evidence[0]["layers"]["nominal"]) == [
        ("Untersuchung", 1), ("Kultur", 1), ("Entscheidung", 1),
    ]
    assert ("ZUR", 1) in slices(paragraphs[0], evidence[0]["layers"]["function"])
    assert ("zur", 1) in slices(paragraphs[0], evidence[0]["layers"]["function"])


def test_all_zero_width_pattern_matches_are_unavailable_not_measured_zero():
    _, evidence = build('## Example\n\nI think twice.\n', filter_verbs_regex=r"(?=think)")
    assert evidence[0]["layers"]["filter"] == {
        "status": "unavailable", "kind": "pattern", "count": 1,
        "mapped_count": 0, "spans": [], "reason": "zero_width_matches",
    }


def test_multiple_captures_count_whole_pattern_occurrences_without_tuple_offsets():
    paragraphs, evidence = build('## Example\n\nI think I felt movement.\n',
                                filter_verbs_regex=r"(think)|(felt)",
                                nominal_regex=r"(think)|(movement)")
    assert slices(paragraphs[0], evidence[0]["layers"]["filter"]) == [("think", 1), ("felt", 1)]
    assert slices(paragraphs[0], evidence[0]["layers"]["nominal"]) == [
        ("think", 1), ("movement", 1),
    ]


def test_sentence_splitter_keeps_abbreviations_and_quoted_closers():
    paragraphs, evidence = build('## Example\n\nDr. May said "Go!" Then I left.\n')
    assert slices(paragraphs[0], evidence[0]["layers"]["asl"]) == [
        ('Dr. May said "Go!"', 1), ("Then I left.", 1),
    ]


def test_stale_source_profiles_are_unavailable_instead_of_relocated():
    text = '## Example\n\nI think twice.\n'
    paragraphs, _ = build(text)
    module = importlib.import_module("lixity.paragraph_evidence")
    changed = [replace(paragraphs[0], text="Other source.")]
    evidence = module.paragraph_evidence(text, CorpusConfig(language="en"), changed)[0]
    assert evidence["paragraph_sha256"] == sha256(b"Other source.").hexdigest()
    assert all(layer["status"] == "unavailable" and layer["reason"] == "source_mismatch"
               and layer["spans"] == [] and layer["count"] is None
               for layer in evidence["layers"].values())


def test_pipeline_collects_evidence_only_when_requested_from_the_profile_pass():
    text = '## Example\n\nI think twice.\n'
    config = CorpusConfig(language="en", filter_verbs_regex=r"twice")
    thresholds = FingerprintThresholds()
    ordinary = analyze_document(text, config, thresholds)
    assert ordinary.evidence is None
    result = analyze_document(text, config, thresholds, include_evidence=True)
    assert result.evidence is not None
    assert slices(result.paragraphs[0], result.evidence[0]["layers"]["filter"]) == [("twice", 1)]
    assert ordinary.paragraphs == result.paragraphs
    assert "text" not in result.evidence[0]


@pytest.mark.parametrize("language", ["de", "en", "fr", "es", "it", "pt", "nl", "generic"])
def test_all_resolved_languages_keep_count_coverage_invariants(language):
    text = '## Example\n\n"The station can wait." I think the door was opened.\n'
    config = CorpusConfig(language=language)
    paragraphs, _ = profile_document(text, config, FingerprintThresholds())
    module = importlib.import_module("lixity.paragraph_evidence")
    evidence = module.paragraph_evidence(text, config, paragraphs)[0]
    for name, layer in evidence["layers"].items():
        if language == "generic" and name not in {"asl", "dialogue", "echo"}:
            assert layer["status"] == "unavailable" and layer["reason"] == "language_unavailable"
            assert layer["count"] is None and layer["mapped_count"] == 0 and layer["spans"] == []
            continue
        assert layer["mapped_count"] == sum(span["count"] for span in layer["spans"])
        assert layer["status"] == "available" and layer["mapped_count"] == layer["count"]
        assert all(0 <= span["start"] < span["end"] <= len(paragraphs[0].text)
                   for span in layer["spans"])


def test_sticky_dialogue_tag_and_echo_evidence_layers():
    text = (
        '## Example\n\n'
        'It was in the back of the house where we had to go. '
        '"Wait here," she whispered softly. '
        'The lantern glowed beside the lantern.\n'
    )
    paragraphs, evidence = build(text)
    paragraph, layers = paragraphs[0], evidence[0]["layers"]

    assert layers["sticky"]["status"] == "available"
    assert layers["sticky"]["count"] == 1
    assert slices(paragraph, layers["sticky"]) == [
        ("It was in the back of the house where we had to go.", 1),
    ]

    assert layers["dialogue_tag"]["status"] == "available"
    assert layers["dialogue_tag"]["count"] == 1
    assert slices(paragraph, layers["dialogue_tag"]) == [("whispered", 1)]

    assert layers["echo"]["status"] == "available"
    assert slices(paragraph, layers["echo"]) == [("lantern", 1), ("lantern", 1)]
    # Stop words ("the") and short words (< 4 chars) are excluded from echo.
    echo_words = {paragraph.text[s["start"]:s["end"]].lower() for s in layers["echo"]["spans"]}
    assert "the" not in echo_words
    assert all(len(w) >= 4 for w in echo_words)


def test_reader_echo_groups_keep_counts_when_unicode_mapping_is_partial():
    text = "## Example\n\nq\u0315\u0323abc q\u0323\u0315abc q\u0323\u0315abc"
    pattern = r"q\u0323(\u0315abc)"
    config = CorpusConfig(language="en", word_regex=pattern)
    result = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    assert result.evidence is not None
    reader = result.evidence[0]["layers"]["echo"]
    assert (reader["status"], reader["count"], reader["mapped_count"]) == ("partial", 3, 2)
    assert reader["echo_groups"] == [(3, [0, 1])]
    assert all("echo_group" not in span for span in reader["spans"])
    _, evidence = build(text, word_regex=pattern)
    public = evidence[0]["layers"]["echo"]
    assert (public["status"], public["count"], public["mapped_count"]) == ("partial", 3, 2)
    assert "echo_groups" not in public


@pytest.mark.parametrize("suffix", ["", " `inline example`"])
def test_generic_evidence_preserves_unknown_capabilities_and_measured_counts(suffix):
    text = f'## Example\n\n"Wait here." Lantern and lantern.{suffix}\n'
    config = CorpusConfig(language="generic")
    analysis = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    assert analysis.paragraph_available_layers == {"asl", "dialogue", "echo"}
    assert analysis.paragraph_layers.keys() == {"asl", "dialogue"}
    assert analysis.evidence is not None
    for key, layer in analysis.evidence[0]["layers"].items():
        if key in analysis.paragraph_available_layers:
            assert layer["count"] == 2
            assert layer["status"] == ("unavailable" if suffix else "available")
            if suffix:
                assert layer["reason"] == "inline_mapping_unavailable"
        else:
            assert (layer["status"], layer["count"], layer["reason"]) == ("unavailable", None, "language_unavailable")


def test_generic_paragraph_capabilities_use_configured_rules():
    text = "## Example\n\nA lantern glows.\n"
    config = CorpusConfig(language="generic", filter_verbs_regex=r"\bglows\b", passive_regex="")
    analysis = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    assert analysis.paragraph_available_layers == {"asl", "dialogue", "echo", "filter", "passive"}
    assert analysis.paragraph_layers.keys() == {"asl", "dialogue", "filter", "passive"}
    assert analysis.evidence is not None
    layers = analysis.evidence[0]["layers"]
    assert slices(analysis.paragraphs[0], layers["filter"]) == [("glows", 1)]
    assert layers["passive"]["status"] == "available" and layers["passive"]["count"] == 0
    assert layers["sensory"]["status"] == "unavailable" and layers["sensory"]["count"] is None


def test_precomputed_quotation_context_on_non_sentence_non_dialogue_spans():
    text = (
        '## Example\n\n'
        'I think calmly. "I feel sure you can wait," she said.\n'
    )
    _paragraphs, evidence = build(text)
    layers = evidence[0]["layers"]
    # Filter verbs: "think" is outside_quotation, "feel" is in_quotation.
    assert [s["quotation_context"] for s in layers["filter"]["spans"]] == [
        "outside_quotation",
        "in_quotation",
    ]
    # Modal: "can" is inside the quotation.
    assert [s["quotation_context"] for s in layers["modal"]["spans"]] == ["in_quotation"]
    # Sentence & dialogue layers do not carry quotation_context.
    assert all("quotation_context" not in s for s in layers["asl"]["spans"])
    assert all("quotation_context" not in s for s in layers["dialogue"]["spans"])

    # Overlapping span: passive pattern spanning across closing quote boundary.
    overlap_text = '## Example\n\n"The gate was" opened quietly.\n'
    _, overlap_ev = build(overlap_text, passive_regex=r'was"\s+opened')
    passive_spans = overlap_ev[0]["layers"]["passive"]["spans"]
    assert [s["quotation_context"] for s in passive_spans] == ["overlaps_quotation"]

    # Partial dialogue mapping preserves in_quotation when matched, omits uncertain outside_quotation.
    partial_text = '## Example\n\nI think "e\u0301" wait.\n'
    _, partial_ev = build(partial_text, dialogue_regex=r'"((?=e\u0301)|[^"]+)"')
    # If dialogue is partial/unavailable, outside_quotation is not asserted.
    if partial_ev[0]["layers"]["dialogue"]["status"] != "available":
        assert all("quotation_context" not in s for s in partial_ev[0]["layers"]["filter"]["spans"])


def test_reader_evidence_classifies_counted_sentence_words_around_quotes():
    text = '## Example\n\nI wait here. "Come here." I stopped. "I saw it," she said.\n'
    analysis = analyze_document(text, CorpusConfig(language="en"), FingerprintThresholds(), include_evidence=True)
    assert analysis.evidence is not None
    layers = analysis.evidence[0]["layers"]
    assert [span["quotation_context"] for span in layers["asl"]["spans"]] == [
        "outside_quotation", "in_quotation", "outside_quotation", "overlaps_quotation",
    ]
    assert [span["words"] for span in layers["asl"]["spans"]] == [3, 2, 2, 5]
    assert [span["quotation_context"] for span in layers["dialogue"]["spans"]] == [
        "in_quotation", "in_quotation",
    ]


@pytest.mark.parametrize(("language", "prose", "expected"), [
    ("en", "Human humour has many sources. The humble man hummed. A hum. It smells sour.",
     ["hummed", "hum", "smells", "sour"]),
    ("en", "Humming, she hums. The milk soured. A source of humility.", ["Humming", "hums", "soured"]),
    ("nl", "De natuur is nat. Natte handen. Natuurlijk moet ik het natrekken.", ["nat", "Natte"]),
    ("nl", "Het wordt natter. Het natste deel van de nationale route.", ["natter", "natste"]),
])
def test_sensory_cues_exclude_unrelated_prefixes(language, prose, expected):
    config = CorpusConfig(language=language)
    result = analyze_document("## One\n\n" + prose, config, FingerprintThresholds(), include_evidence=True)
    assert result.evidence is not None
    layer = result.evidence[0]["layers"]["sensory"]
    assert slices(result.paragraphs[0], layer) == [(word, 1) for word in expected]
    assert result.metrics.sensory_count == result.metrics.chapters[0].sensory_count == len(expected)


@pytest.mark.parametrize(("language", "prose", "phrases"), [
    ("de", "Der Hörtest war kurz. Hörtest du den Regen? Nach dem zweiten Hörtest ging er.", ["Hörtest du"]),
    ("fr", "Remarque : cela a du sens. Je le sens ici. Tu les sens aussi.", ["sens ici", "sens aussi"]),
    ("fr", "Elle court dans tous les sens. Je remarque : il manque un mot.", ["remarque :"]),
    ("pt", "Eu a via da janela. A única via estava fechada. Ela via o mar.", ["via da", "via o"]),
    ("pt", "A carta chegou por via postal. Eu via a estrada.", ["via a"]),
])
def test_filter_guards_preserve_verb_occurrences(language, prose, phrases):
    config = CorpusConfig(language=language)
    result = analyze_document("## One\n\n" + prose, config, FingerprintThresholds(), include_evidence=True)
    assert result.evidence is not None
    layer = result.evidence[0]["layers"]["filter"]
    assert [s["start"] for s in layer["spans"]] == [prose.index(phrase) for phrase in phrases]
    assert slices(result.paragraphs[0], layer) == [(phrase.split()[0], 1) for phrase in phrases]
    assert result.metrics.filter_count == result.metrics.chapters[0].filter_verbs == len(phrases)


@pytest.mark.parametrize(("language", "prose", "word"), [
    ("de", "Der Hörtest war kurz. Hörtest du ihn?", "Hörtest"),
    ("fr", "Cela a du sens. Je le sens.", "sens"),
    ("pt", "A carta chegou por via postal. Eu a via.", "via"),
])
def test_filter_overrides_reach_scene_hooks_and_showing(language, prose, word):
    from lixity.scenes import scene_report
    from lixity.showing import showing_report

    text = "## One\n\n" + prose
    for pattern, count, entry in [(None, 1, "action"), (word, 2, "reflection"), ("", 0, "action")]:
        config = CorpusConfig(language=language, filter_verbs_regex=pattern)
        result = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
        assert result.evidence is not None
        assert result.metrics.filter_count == result.evidence[0]["layers"]["filter"]["mapped_count"] == count
        scene = scene_report(text, config)["items"][0]
        assert scene["entry_hook_type"] == entry
        assert scene["features"]["filter_density"] == result.metrics.filter_density
        assert showing_report(text, config).chapter_list[0].filter_density == result.metrics.filter_density
