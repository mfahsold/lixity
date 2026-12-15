"""Accepted lexical groups keep their original counting-text ranges."""

import pytest

from lixity.language import resolve_language
from lixity.models import CorpusConfig
from lixity.tense import TenseMatcher


def matcher(language, **settings):
    config = CorpusConfig(language=language, **settings)
    return TenseMatcher(config, resolve_language(config))


@pytest.mark.parametrize(("language", "text", "cue", "bucket", "construction"), [
    ("en", "He has arrived.", "has arrived", "past", "present_perfect"),
    ("en", "I’ve barely slept.", "I’ve barely slept", "past", "present_perfect"),
    ("en", "He's already gone.", "He's already gone", "past", "present_perfect"),
    ("en", "Has the parcel been delivered?", "Has the parcel been delivered", "past", "present_perfect"),
    ("en", "She’d been waiting.", "She’d been waiting", "past", "past_perfect"),
    ("en", "They had left.", "had left", "past", "past_perfect"),
    ("en", "It is being painted.", "is being painted", "present", "passive"),
    ("en", "They weren't invited.", "weren't invited", "past", "passive"),
    ("en", "She’s loved by all.", "She’s loved", "present", "passive"),
    ("en", "We’re waiting.", "We’re waiting", "present", "progressive"),
    ("en", "I was waiting.", "was waiting", "past", "progressive"),
    ("de", "Sie ist gekommen.", "ist gekommen", "past", "perfect"),
    ("de", "Die Tür ist geschlossen worden.", "ist geschlossen worden", "past", "perfect"),
    ("de", "Weil sie gekommen ist.", "gekommen ist", "past", "perfect"),
    ("es", "Ella ha llegado.", "ha llegado", "past", "perfect"),
    ("fr", "Le livre a été écrit.", "a été écrit", "past", "perfect"),
    ("it", "Lei è arrivata.", "è arrivata", "past", "perfect"),
    ("nl", "Zij is gekomen.", "is gekomen", "past", "perfect"),
])
def test_lexical_group_is_recorded_once_at_the_counted_range(language, text, cue, bucket, construction):
    analyzer = matcher(language)
    start = text.index(cue)
    end = start + len(cue)
    labels = {}
    spans = analyzer.spans(text, constructions=labels)
    assert spans == analyzer.spans(text)
    expected = ([(start, end)], []) if bucket == "present" else ([], [(start, end)])
    assert spans == expected
    assert labels == {(bucket, start, end): construction}


def test_repeated_groups_and_single_tokens_preserve_exact_offsets_and_order():
    text = "🦉 I’ve seen. I have a book. I’ve seen. She had a thought. I think."
    analyzer = matcher("en")
    labels = {}
    spans = analyzer.spans(text, constructions=labels)
    assert spans == analyzer.spans(text)
    assert [[text[a:b] for a, b in group] for group in spans] == [
        ["have", "think"], ["I’ve seen", "I’ve seen", "had"],
    ]
    assert labels == {("past", start, start + len("I’ve seen")): "present_perfect"
                      for start in (text.index("I’ve"), text.rindex("I’ve"))}


@pytest.mark.parametrize(("language", "text"), [
    ("en", "She would've helped. He might have gone. I wanted to have finished."),
    ("en", "I had the lock changed. He did see. A silly thought."),
    ("en", "I have, he said. I have\n\nwaited."),
    ("de", "Die Tür ist geschlossen."),
    ("es", "Ha, llegado."),
    ("fr", "Le livre est écrit en français."),
    ("it", "Ho ospiti."),
    ("nl", "Hij heeft gezond verstand."),
    ("pt", "Ela tem chegado cedo."),
])
def test_no_construction_for_unlicensed_or_uncounted_groups(language, text):
    analyzer = matcher(language)
    labels = {}
    assert analyzer.spans(text, constructions=labels) == analyzer.spans(text)
    assert labels == {}


def test_custom_and_model_results_cannot_inherit_lexical_provenance():
    text = "She has arrived."
    labels = {}
    spans = matcher("en").spans(text, constructions=labels)
    assert labels == {("past", 4, 15): "present_perfect"}
    custom = matcher("en", praesens_regex="has arrived", praeteritum_regex="has arrived")
    assert custom.spans(text, constructions=labels) == ([(4, 15)], [(4, 15)])
    assert labels == {}
    model = matcher("en", tense_model="en_test")
    observation = {"groups": [{"selected": True, "bucket": "past", "components": [(4, 7), (8, 15)]}]}
    assert model.spans(text, observation=observation, constructions=labels) == spans
    assert labels == {}
