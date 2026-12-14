"""Default surface cues count licensed perfects once."""

import pytest

from lixity.language import resolve_language
from lixity.markdown_parser import parse_markdown_blocks
from lixity.models import CorpusConfig
from lixity.style_profile import ParagraphProfiler
from lixity.tense import TenseMatcher


@pytest.mark.parametrize("text", [
    "Ella ha llegado. Él ha comido.",
    "Yo he hablado. Tú has trabajado. Nosotros hemos vivido.",
    "ELLA HA LLEGADO. ÉL HA COMIDO.",
])
def test_spanish_haber_perfect_counts_once_as_past(text):
    config = CorpusConfig(language="es")
    matcher = TenseMatcher(config, resolve_language(config))
    assert matcher.count(text) == (0, text.count("."))
    paragraphs, chapters = ParagraphProfiler(config).profile_blocks(
        parse_markdown_blocks("## Reference\n\n" + text)
    )
    assert not paragraphs[0].mixed
    assert paragraphs[0].present_hits == chapters[0].present_hits == 0
    assert paragraphs[0].past_hits == chapters[0].past_hits == text.count(".")


def test_spanish_independent_present_and_perfect_remain_distinct():
    config = CorpusConfig(language="es")
    matcher = TenseMatcher(config, resolve_language(config))
    assert matcher.count("Ella ha llegado. Él tiene tiempo.") == (1, 1)


@pytest.mark.parametrize(("language", "text"), [
    ("fr", "Il est arrivé."),
    ("it", "Lei è arrivata."),
    ("nl", "Hij is gekomen."),
    ("fr", "Elle a dit."),
    ("es", "Ella ha escrito."),
    ("nl", "Wij hebben gesproken."),
    ("fr", "NOUS AVONS PARLÉ."),
])
def test_default_compounds_have_one_past_span(language, text):
    config = CorpusConfig(language=language)
    matcher = TenseMatcher(config, resolve_language(config))
    assert matcher.spans(text) == ([], [(text.index(" ") + 1, len(text) - 1)])


@pytest.mark.parametrize("override", [
    {"praesens_regex": r"\bha\b"},
    {"praeteritum_regex": r"\bha llegado\b"},
])
def test_custom_patterns_retain_independent_counting(override):
    config = CorpusConfig(language="es", **override)
    matcher = TenseMatcher(config, resolve_language(config))
    assert matcher.count("Ella ha llegado.") == (1, 1)



@pytest.mark.parametrize("text", ["Ha de salir.", "Ha ya llegado.", "Ha, llegado."])
def test_nonadjacent_or_nonparticipial_haber_stays_present(text):
    config = CorpusConfig(language="es")
    matcher = TenseMatcher(config, resolve_language(config))
    assert matcher.count(text) == (1, 0)


def test_paragraph_break_does_not_bind_spanish_perfect_auxiliary():
    config = CorpusConfig(language="es")
    matcher = TenseMatcher(config, resolve_language(config))
    assert matcher.count("Ha\n\nllegado.") == (1, 0)


@pytest.mark.parametrize(("language", "text", "present", "past"), [
    ("en", "I am here at 10:15 AM.", ["am"], []),
    ("en", "Please look at me. Please don’t look.", [], []),
    ("en", "Mara’s spoken English is excellent.", ["is"], []),
    ("en", "Mara’s spoken to them. Mara’s been waiting.", [], ["Mara’s spoken", "Mara’s been waiting"]),
    ("de", "Zu gehen ist schwer. Das Lesen.", ["ist"], []),
    ("de", "Wir lesen. Er versucht zu lesen.", ["lesen"], []),
    ("de", "Die Tür ist geschlossen. Die Tür ist geschlossen worden.", ["ist"], ["ist geschlossen worden"]),
    ("de", "Die Tür war geschlossen.", [], ["war"]),
    ("fr", "Les avions. Les élections. Nous chantions.", [], ["chantions"]),
    ("fr", "Le livre a été écrit.", [], ["a été écrit"]),
    ("fr", "Le livre est écrit en français.", ["est"], []),
    ("fr", "Il est parti. Il avait écrit.", [], ["est parti", "avait écrit"]),
    ("fr", "Elle a aussi du pain.", ["a"], []),
    ("fr", "Il dit. Elle a dit.", [], ["a dit"]),
    ("it", "Una decisione positiva. La nuova iniziativa.", [], []),
    ("it", "Ho ospiti. Ha debiti.", ["Ho", "Ha"], []),
    ("it", "Sono uscita. Le ho sentite. È tornato.", [], ["Sono uscita", "ho sentite", "È tornato"]),
    ("nl", "Hij heeft gezond verstand. Hij heeft gebreken.", ["heeft", "heeft"], []),
    ("nl", "Te hebben geholpen. Te zijn gekomen.", [], []),
    ("nl", "Ik heb gelachen. Hij is geweest.", [], ["heb gelachen", "is geweest"]),
    ("es", "Hablamos. Como tú. Yo no como pan.", ["como"], []),
    ("es", "El trabajo. Hay pan. Volvía a casa.", ["Hay"], ["Volvía"]),
    ("pt", "Nós falamos. Como tu. Eu não como pão.", ["como"], []),
    ("pt", "O trabalho. Há pão. Ele caiu. Eles falaram.", ["Há"], ["caiu", "falaram"]),
    ("pt", "O museu. Romeu. A família.", [], []),
])
def test_local_evidence_and_offsets_across_scopes(language, text, present, past):
    config = CorpusConfig(language=language)
    matcher = TenseMatcher(config, resolve_language(config))
    spans = matcher.spans(text)
    assert [[text[a:b] for a, b in group] for group in spans] == [present, past]
    paragraphs, chapters = ParagraphProfiler(config).profile_blocks(
        parse_markdown_blocks("## Reference\n\n" + text)
    )
    for unit in (paragraphs[0], chapters[0]):
        assert (unit.present_hits, unit.past_hits) == (len(present), len(past))


@pytest.mark.parametrize(("language", "words"), [
    ("fr", ("avons", "parlé")),
    ("it", ("abbiamo", "parlato")),
    ("nl", ("hebben", "gesproken")),
    ("es", ("hemos", "hablado")),
])
def test_no_compound_ownership_across_punctuation_or_blank_lines(language, words):
    config = CorpusConfig(language=language)
    matcher = TenseMatcher(config, resolve_language(config))
    for separator in [", ", " — ", "\n \n"]:
        assert matcher.count(separator.join(words)) == (1, 0)
    assert matcher.count("\n".join(words)) == (0, 1)
    custom = CorpusConfig(language=language, praesens_regex=words[0])
    assert TenseMatcher(custom, resolve_language(custom)).count(" ".join(words)) == (1, 1)
