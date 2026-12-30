"""Synthetic English minimal pairs for the default lexical matcher."""

from itertools import product
from unittest.mock import patch

import pytest

from lixity.analyzer import CorpusAnalyzer
from lixity.english_tense import english_spans
from lixity.language import resolve_language
from lixity.models import CorpusConfig
from lixity.pipeline import analyze_document
from lixity.style_fingerprint import FingerprintThresholds
from lixity.tense import TenseMatcher


@pytest.fixture
def english():
    config = CorpusConfig(language="en")
    return TenseMatcher(config, resolve_language(config))


def test_chapter_hits_match_whole_text_across_blank_lines(english):
    left = ("To walk", "I want to sleep", "She'd", "They were", "Have they", "I waited", "“I am”")
    right = ("wait.", "and walk.", "gone?", "been here.", "asked.", "I am.", "He left.")
    joins = ("\n\n", ",\n\n", "\n\n,", "  , \n\n ", "\n\n,\n\n", "\n\n \n\n", "?\n\n", ".\n\n“")
    for before, join, after in product(left, joins, right):
        text = before + join + after
        parts = {s: english.count(s) for s in text.split("\n\n")}
        assert english.count(text, _paragraph_hits=parts) == english.count(text), text
    # A comma really can change the count, even across a blank line.
    assert english.count("wait.") == (1, 0)
    assert english.count("To walk,\n\nwait.") == (0, 0)


def test_document_reuses_exact_english_counting_text_only():
    config = CorpusConfig(language="en")
    text = (
        "## One\n\n[She walked.](https://example.org)\n\nHe waits.\n\nHe waits.\n\n"
        "## Two\n\nTo walk,\n\nwait.\n\n"
        "## Three\n\nI am here.\n\n> He left."
    )
    expected = CorpusAnalyzer(config).analyze_text(text)
    with patch("lixity.tense.english_spans", wraps=english_spans) as scan:
        analysis = analyze_document(text, config, FingerprintThresholds(), include_evidence=True)
    assert analysis.metrics == expected
    chapters_scanned = [call.args[0] for call in scan.call_args_list if "\n\n" in call.args[0]]
    assert chapters_scanned == ["To walk,\n\nwait.", "I am here.\n\nHe left."]


@pytest.mark.parametrize(("config", "reusable"), [
    (CorpusConfig(language="en"), True),
    (CorpusConfig(language="en", tense_model="en_test"), False),
    (CorpusConfig(language="en", praeteritum_regex="moved"), False),
    (CorpusConfig(language="auto"), False),
    (CorpusConfig(language="de"), False),
])
def test_only_collect_composable_tense_counts(config, reusable):
    assert CorpusAnalyzer(config).reusable_paragraph_tense is reusable


def test_custom_patterns_may_match_across_paragraphs():
    config = CorpusConfig(language="en", praesens_regex=r"red\s+door", praeteritum_regex=r"never")
    matcher = TenseMatcher(config, resolve_language(config))
    assert matcher.count("red\n\ndoor", _paragraph_hits={"red": (0, 0), "door": (0, 0)}) == (1, 0)


@pytest.mark.parametrize(("expanded", "contracted", "expected"), [
    ("I am ready.", "I'm ready.", (1, 0)),
    ("We are waiting.", "We’re waiting.", (1, 0)),
    ("It is closed.", "It’s closed.", (1, 0)),
    ("She is loved by all.", "She's loved by all.", (1, 0)),
    ("She is not here.", "She isn’t here.", (1, 0)),
    ("They were not invited.", "They weren't invited.", (0, 1)),
    ("You do not know.", "You don’t know.", (1, 0)),
    ("He did not leave.", "He didn't leave.", (0, 1)),
    ("They have hardly slept.", "They’ve hardly slept.", (0, 1)),
    ("He has already gone.", "He's already gone.", (0, 1)),
    ("She has not left.", "She hasn’t left.", (0, 1)),
    ("I had been waiting.", "I’d been waiting.", (0, 1)),
    ("I would go.", "I'd go.", (0, 0)),
    ("They will try.", "They’ll try.", (0, 0)),
    ("I will not go.", "I won't go.", (0, 0)),
    ("You cannot see.", "You can’t see.", (0, 0)),
    ("She would have helped.", "She would've helped.", (0, 0)),
    ("We should have been asked.", "We should’ve been asked.", (0, 0)),
])
def test_contraction_preserves_bucket_and_cardinality(english, expanded, contracted, expected):
    assert english.count(expanded) == english.count(contracted) == expected


@pytest.mark.parametrize(("text", "present", "past"), [
    ("I have a hundred coins. He has a striped hat.", ["have", "has"], []),
    ("She had a locked suitcase. She had locked the suitcase.", [], ["had", "had locked"]),
    ("We have never actually seen it. He has put it away.", [], ["have never actually seen", "has put"]),
    ("I have had a chance. They had been told.", [], ["have had", "had been told"]),
    ("I’ve seen it. I've seen it.", [], ["I’ve seen", "I've seen"]),
    ("Did she know? Has he gone?", [], ["Did she know", "Has he gone"]),
    ("She was looking at the sea. She is looking at it.", ["is looking"], ["was looking"]),
    ("The gate is closed. The gate was closed.", ["is closed"], ["was closed"]),
    ("Very impressed. So tired that we stopped.", [], ["stopped"]),
    ("I am very pleased. She's so excited. They are so worried.", ["am", "She's", "are"], []),
    ("I so wanted that job. I really enjoyed it.", [], ["wanted", "enjoyed"]),
    ("I needed help. They need work. I need to work.", ["need", "need"], ["needed"]),
    ("She needs help. They help.", ["needs", "help"], []),
    ("It is being painted. It has been painted.", ["is being painted"], ["has been painted"]),
    ("I will have been asked. She would write a note.", [], []),
    ("They may be told. They might have been told. I can see.", [], []),
    ("I would go and sleep. I do go and sleep.", ["do go"], []),
    ("I wanted to sit by the fire and sleep. I tried to speak.", [], ["wanted", "tried"]),
    ("I wanted to go home. I took a walk and had a drink. I could see that she had left.",
     [], ["wanted", "took", "had", "had left"]),
    ("She heard me speak. She made the child laugh. She let the water run.",
     [], ["heard", "made", "let"]),
    ("I see and hear. We watch the child and she smiles.", ["see", "hear", "watch", "smiles"], []),
    ("He was invited and left early. He left the room.", [], ["was invited", "left", "left"]),
    ("I was walking and stopped.", [], ["was walking", "stopped"]),
    ("The doors are opened and closed every day.", ["are opened"], []),
    ("The lights are checked and tested by staff.", ["are checked"], []),
    ("The damaged frame is covered in chipped paint and faded stickers.", ["is covered"], []),
    ("He passed a closed door and checked his watch.", [], ["passed", "checked"]),
    ("A bad thought. A kind thought. A silly thought. My father's watch.", [], []),
    ("No one noticed. Her mother thought of him. The child saw a wooden saw.",
     [], ["noticed", "thought", "saw"]),
    ("She looks like me. They look at her.", ["looks", "look"], []),
    ("I read. I put it away. They hit the ball.", [], []),
    ("I read every day. She reads the paper.", ["read", "reads"], []),
    ("He put the key down. Yesterday they hit the target.", [], ["put", "hit"]),
    ("I read the file yesterday. He shut the lid and let go.", [], ["read", "shut", "let"]),
    ("I have. She walked. I have, he said. I have\n\nwaited.", ["have", "have", "have"],
     ["walked", "said", "waited"]),
    ("I said, “I am here.” She said, “I'll go.”", ["am"], ["said", "said"]),
    ("“I’m waiting,” she murmured. “I’ve been waiting all morning.”",
     ["I’m waiting"], ["murmured", "I’ve been waiting"]),
    ("He is not being followed. Has the package been delivered?",
     ["is not being followed"], ["Has the package been delivered"]),
    ("I wanted to eat, drink, and sleep. I helped her to sit.", [], ["wanted", "helped"]),
    ("She had the lock changed. She held the door open.", [], ["had", "held"]),
    ("They are at work. We work at night. He fell in love.", ["are", "work"], ["fell"]),
    ("This old watch belonged to a red-haired man.", [], ["belonged"]),
    ("I took notice. It made sense. I notice the noise. I sense a change.",
     ["notice", "sense"], ["took", "made"]),
    ("They take turns. We're taking turns. Common sense helps. She turns back.",
     ["take", "We're taking", "helps", "turns"], []),
])
def test_effective_english_ranges(english, text, present, past):
    groups = english.spans(text)
    assert [[text[a:b] for a, b in spans] for spans in groups] == [present, past]
    assert english.count(text) == (len(present), len(past))
    spans = sorted(groups[0] + groups[1])
    assert all(0 <= start < end <= len(text) for start, end in spans)
    assert all(spans[i - 1][1] <= spans[i][0] for i in range(1, len(spans)))


def test_offset_mapping_for_repeated_contracted_forms():
    text = "## Test\n\n🦉 I’m here. I’ve seen it. I’m here. I’ve seen it.\n"
    analysis = analyze_document(text, CorpusConfig(language="en"), FingerprintThresholds(),
                                include_evidence=True)
    paragraph = analysis.paragraphs[0]
    assert (paragraph.present_hits, paragraph.past_hits) == (2, 2)
    for bucket, cue in (("present", "I’m"), ("past", "I’ve seen")):
        evidence = analysis.evidence[0]["tense"][bucket]
        assert evidence["count"] == evidence["mapped_count"] == 2
        assert [item["start"] for item in evidence["spans"]] == [
            paragraph.text.index(cue), paragraph.text.rindex(cue),
        ]
        for item in evidence["spans"]:
            assert paragraph.text[item["start"]:item["end"]] == cue


@pytest.mark.parametrize("override", [
    {"praesens_regex": r"\b(go|will)\b"},
    {"praeteritum_regex": r"\b(asked)\b"},
])
def test_one_regex_override_keeps_both_patterns_literal(override):
    config = CorpusConfig(language="en", **override)
    matcher = TenseMatcher(config, resolve_language(config))
    assert matcher.count("I will go. She asked.") == (2, 1)
