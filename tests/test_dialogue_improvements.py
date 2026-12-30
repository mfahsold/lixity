"""Tests for dialogue tag clamping, Romance dialogue dashes, DE indirect speech, and FR -ment exclusions."""

from __future__ import annotations

import pytest

from lixity.dialogue import (
    _count_adverbial_tags,
    character_voice_profiles,
    dialogue_report,
    dialogue_tag_pattern,
    find_dialogue_tag_spans,
    find_indirect_speech_spans,
)
from lixity.models import CorpusConfig


def test_find_dialogue_tag_spans_clamps_at_sentence_terminators_and_quotes() -> None:
    tag_re = dialogue_tag_pattern("en")
    assert tag_re is not None

    # Sentence terminator in after-window prevents bleeding into next sentence.
    text_after = '"Hello." He walked away. She said nothing.'
    spans_after = find_dialogue_tag_spans(text_after, [(0, 8)], tag_re)
    assert spans_after == []

    # Sentence terminator in before-window prevents bleeding from previous sentence.
    text_before = 'He said nothing. "Hello."'
    spans_before = find_dialogue_tag_spans(text_before, [(18, 26)], tag_re)
    assert spans_before == []

    # Same-sentence tag still matches.
    text_valid = '"Hello," she said.'
    spans_valid = find_dialogue_tag_spans(text_valid, [(0, 8)], tag_re)
    assert len(spans_valid) == 1
    assert text_valid[spans_valid[0][0]:spans_valid[0][1]] == "said"

    # Adjacent quoted span clamps window so verb inside next quote is not attributed.
    text_adj = '"First" "Second said"'
    spans_adj = find_dialogue_tag_spans(text_adj, [(0, 7), (8, 21)], tag_re)
    assert spans_adj == []


@pytest.mark.parametrize(
    ("lang", "dash_text", "parenthetical_text"),
    [
        ("fr", "## Un\n\n— Bonjour, dit-il.\n\n– Salut !\n", "## Un\n\nIl partit — sans un mot — vers la porte.\n"),
        ("es", "## Uno\n\n— Hola, dijo ella.\n\n– ¿Qué tal?\n", "## Uno\n\nElla salió — sin mirar atrás — de la casa.\n"),
        ("it", "## Uno\n\n— Ciao, disse lui.\n\n– Come stai?\n", "## Uno\n\nLui uscì — senza parole — dalla stanza.\n"),
        ("pt", "## Um\n\n— Olá, disse ele.\n\n– Tudo bem?\n", "## Um\n\nEle saiu — sem dizer nada — da sala.\n"),
    ],
)
def test_romance_line_initial_dialogue_dash_and_parenthetical_exclusion(
    lang: str,
    dash_text: str,
    parenthetical_text: str,
) -> None:
    config = CorpusConfig(language=lang)
    dash_report = dialogue_report(dash_text, config)
    assert dash_report.turns == 2
    assert dash_report.dialogue_words > 0

    paren_report = dialogue_report(parenthetical_text, config)
    assert paren_report.turns == 0
    assert paren_report.dialogue_words == 0


def test_german_indirect_speech_konjunktiv_ii_vs_konjunktiv_i() -> None:
    # Counterfactual Konjunktiv II without reporting verb must not trigger.
    counterfactual = "Wenn er Zeit hätte, würde er kommen. Es wäre schön, und man könnte lachen."
    assert find_indirect_speech_spans(counterfactual, [], "de") == []

    # Konjunktiv I stays high-recall.
    konj_i = "Er sagte nichts. Sie sei müde, und er habe keine Zeit."
    spans_i = find_indirect_speech_spans(konj_i, [], "de")
    assert len(spans_i) == 2

    # Konjunktiv II with reporting verb + subordinator or comma+pronoun still matches.
    reported_ii = "Er sagte, dass er kommen würde. Sie meinte, er hätte recht."
    spans_ii = find_indirect_speech_spans(reported_ii, [], "de")
    assert len(spans_ii) == 2


def test_french_ment_nouns_excluded_from_adverbial_tags() -> None:
    clean_nouns = "« Bonjour », dit-il avec sentiment, un moment après le mouvement du gouvernement."
    # Find the tag span for "dit"
    tag_re = dialogue_tag_pattern("fr")
    assert tag_re is not None
    quoted = [(0, 11)]
    tag_spans = find_dialogue_tag_spans(clean_nouns, quoted, tag_re)
    assert len(tag_spans) == 1
    assert _count_adverbial_tags(clean_nouns, tag_spans, quoted, "fr") == 0

    clean_adverb = "« Bonjour », dit-il doucement."
    tag_spans_adv = find_dialogue_tag_spans(clean_adverb, [(0, 11)], tag_re)
    assert _count_adverbial_tags(clean_adverb, tag_spans_adv, [(0, 11)], "fr") == 1


def test_tag_windows_respect_unsorted_nested_quotes_and_unclear_ranges() -> None:
    text = '"A said B" "C" asked'
    spans = [(11, 14), (3, 7), (0, 10)]
    tag_re = dialogue_tag_pattern("en")
    assert find_dialogue_tag_spans(text, spans, tag_re) == [(15, 20)]
    assert find_dialogue_tag_spans(text, spans, tag_re, unclear_spans=[(17, 18)]) == []


def test_corpus_weights_sentences_and_resets_exchanges_between_chapters() -> None:
    text = '## First\n\n“Wait!” Mara said.\n\n## Second\n\n“Can we leave now?” Jonas asked.\n\n“I am ready.” Mara said.'
    report = dialogue_report(text)
    assert [chapter.dialogue_asl for chapter in report.chapters] == [1, 3.5]
    assert report.dialogue_asl == report.voice_separation.dialogue_asl == 8 / 3
    assert report.voice_separation.dialogue_question_excl_pct == pytest.approx(200 / 3)
    profiles = character_voice_profiles(text, ["Mara", "Jonas"], min_turns=2)
    mara, jonas = profiles["characters"]
    assert mara["narrator_question_excl_delta"] == 50
    assert jonas["status"] == "insufficient_turns"
    assert jonas["dialogue_asl"] is None
    assert profiles["character_interactions"]["pairs"] == [
        {"a": "Jonas", "b": "Mara", "turn_exchanges": 1, "co_chapters": 1}
    ]


@pytest.mark.parametrize(
    ("lang", "body"),
    [
        ("de", "Mara sagte: „Hier ist der Schlüssel.“ Jonas nickte."),
        ("en", "Mara said, “Here is the key.” Jonas nodded."),
    ],
)
def test_voice_profiles_do_not_assign_speech_to_a_listener(lang: str, body: str) -> None:
    for gap in (" ", "\n\n"):
        text = "## Start\n\n" + "\n\n".join([body.replace(" Jonas", gap + "Jonas")] * 3)
        profile = character_voice_profiles(text, ["Mara", "Jonas"], CorpusConfig(language=lang))
        assert [(row["name"], row["turns"], row["status"]) for row in profile["characters"]] == [
            ("Mara", 3, "available"), ("Jonas", 0, "insufficient_turns"),
        ]


@pytest.mark.parametrize(
    ("passage", "speaker"),
    [
        ("Mara nodded. “Here is the key,” Jonas said.", "Jonas"),
        ("Mara said, “Here is the key,” Jonas added.", None),
        ("Mara: “Here is the key.”", "Mara"),
        ("“Here is the key.” Jonas nodded.", None),
        ("Mara said nothing. “Here is the key.”", None),
        ("“Here is the key,” Mara said to Jonas.", None),
        ("“Here is the key,” she said to Jonas.", None),
        ("“Here is the key,” said Mara.", "Mara"),
        ("“Here is the key,” said a friend of Jonas.", None),
    ],
)
def test_attribution_requires_unambiguous_local_evidence(passage: str, speaker: str | None) -> None:
    profile = character_voice_profiles("## Start\n\n" + passage, ["Mara", "Jonas"])
    assert [row["name"] for row in profile["characters"] if row["turns"]] == ([speaker] if speaker else [])


@pytest.mark.parametrize(
    ("lang", "passage"),
    [
        ("en", "Mara said, “Here is the key.” Jonas said, “It is broken.”"),
        ("de", "Mara sagte: „Hier ist der Schlüssel.“ Jonas antwortete: „Er ist kaputt.“"),
    ],
)
def test_new_speech_introduction_in_one_paragraph_starts_a_new_turn(lang: str, passage: str) -> None:
    config = CorpusConfig(language=lang)
    text = "## Start\n\n" + passage
    profile = character_voice_profiles(text, ["Mara", "Jonas"], config)
    assert profile["character_interactions"]["pairs"][0]["turn_exchanges"] == 1
    assert dialogue_report(text, config).dialogue_tags == 2


@pytest.mark.parametrize(
    ("ending", "tag", "line"),
    [
        ("I am cold,” she added.", "added", 5),
        ("I am cold.”", "said", 3),
    ],
)
def test_multiblock_turn_tags_are_selected_once_before_projection(ending: str, tag: str, line: int) -> None:
    from lixity.pipeline import analyze_document, document_passage_evidence
    from lixity.style_fingerprint import FingerprintThresholds

    text = "## Start\n\nMara said, “Here is the key.\n\n" + ending
    config = CorpusConfig(language="en")
    analysis = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    assert dialogue_report(text, config).dialogue_tags == 1
    for i, paragraph in enumerate(analysis.paragraphs):
        expected = [tag] if paragraph.start_line == line else []
        report = document_passage_evidence(text, config, paragraph.start_line)[0][1]
        for evidence in (analysis.evidence[i], report):
            layer = evidence["layers"]["dialogue_tag"]
            assert layer["count"] == len(expected)
            assert [paragraph.text[s["start"]:s["end"]] for s in layer["spans"]] == expected
