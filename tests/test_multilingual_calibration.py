"""Regression tests for 7-language calibration fixes (P0 & P1).

Covers:
- IT & PT articulated prepositions/contractions and ES contractions in function_words
- 3rd-person narrative filter verbs across DE, ES, FR, IT, NL, PT (and EN baseline)
- Romance irregular past participles in passive_regex (ES, FR, IT, PT)
- French elided qu'/qu’ indirect speech detection
- Accented abbreviation initials (e.g. FR éd. / Éd.) in sentence segmentation
"""

from __future__ import annotations

import re

import pytest

from lixity.dialogue import find_indirect_speech_spans
from lixity.language import LANGUAGE_PROFILES, compile_pattern, resolve_language
from lixity.models import CorpusConfig
from lixity.quotation import scan_quotations
from lixity.sentences import split_sentences
from lixity.tense import TenseMatcher


class TestArticulatedPrepositionsInLexicon:
    @pytest.mark.parametrize(
        ("lang", "expected_words"),
        [
            ("it", ("nel", "nella", "del", "della", "dalle", "al", "alla", "sul", "sulla", "dal", "col", "coi")),
            (
                "pt",
                (
                    "no",
                    "na",
                    "nos",
                    "nas",
                    "do",
                    "da",
                    "dos",
                    "das",
                    "ao",
                    "à",
                    "pelo",
                    "pela",
                    "num",
                    "dum",
                    "deste",
                    "nesse",
                    "naquele",
                ),
            ),
            ("es", ("al", "del", "ante")),
        ],
    )
    def test_contractions_present_in_function_words(
        self, lang: str, expected_words: tuple[str, ...]
    ) -> None:
        fw = LANGUAGE_PROFILES[lang].function_words
        missing = [word for word in expected_words if word not in fw]
        assert missing == []


class TestThirdPersonFilterVerbs:
    @pytest.mark.parametrize(
        ("lang", "text", "expected_matches"),
        [
            ("de", "Sie bemerkte den Spalt, hörte ein Geräusch und dachte an Jonas.", ["bemerkte", "hörte", "dachte"]),
            ("en", "She noticed the gap and felt the draft.", ["noticed", "felt"]),
            ("es", "Ella notó la rendija, sintió el frío y pensó en volver.", ["notó", "sintió", "pensó"]),
            ("fr", "Elle remarqua la fente, sentit le froid et aperçut une ombre.", ["remarqua", "sentit", "aperçut"]),
            ("it", "Lei notò la fessura, sentì il freddo e si accorse dell'ombra.", ["notò", "sentì", "accorse"]),
            ("nl", "Ze merkte de kier op, hoorde iets en dacht aan Jonas.", ["merkte", "hoorde", "dacht"]),
            ("pt", "Ela notou a fresta, sentiu o frio e percebeu o vulto.", ["notou", "sentiu", "percebeu"]),
        ],
    )
    def test_third_person_narrative_filter_verbs_match(
        self, lang: str, text: str, expected_matches: list[str]
    ) -> None:
        pattern = compile_pattern(LANGUAGE_PROFILES[lang].filter_verbs_regex)
        found = [m.group(0).lower() for m in pattern.finditer(text)]
        assert found == expected_matches

    @pytest.mark.parametrize(
        ("lang", "noun_sentence"),
        [
            ("es", "La nota fue breve."),
            ("it", "La nota era breve."),
            ("pt", "A nota era breve."),
        ],
    )
    def test_romance_noun_nota_not_flagged_as_filter_verb(
        self, lang: str, noun_sentence: str
    ) -> None:
        pattern = compile_pattern(LANGUAGE_PROFILES[lang].filter_verbs_regex)
        assert pattern.findall(noun_sentence) == []


class TestRomanceIrregularPassives:
    @pytest.mark.parametrize(
        ("lang", "clauses"),
        [
            ("es", ("La nota fue escrita ayer.", "La puerta fue abierta.", "El trato fue hecho.")),
            ("fr", ("La note fut écrite hier.", "La porte est ouverte.", "La décision fut prise.")),
            ("it", ("La nota fu scritta ieri.", "La porta era aperta.", "La scelta fu fatta.")),
            ("pt", ("A nota foi escrita ontem.", "A porta foi aberta.", "A carta foi entregue.")),
        ],
    )
    def test_irregular_participle_passives_match(
        self, lang: str, clauses: tuple[str, ...]
    ) -> None:
        pattern = compile_pattern(LANGUAGE_PROFILES[lang].passive_regex)
        for clause in clauses:
            assert pattern.search(clause) is not None, f"{lang}: missed passive in {clause!r}"


class TestFrenchElidedIndirectSpeech:
    @pytest.mark.parametrize(
        "sentence",
        [
            "Il dit qu’il avait entendu le vent.",
            "Il dit qu'elle était partie.",
            "Elle pensa qu’on les observait.",
            "Il répondit que tout allait bien.",
        ],
    )
    def test_french_elided_and_full_indirect_speech(self, sentence: str) -> None:
        spans = find_indirect_speech_spans(sentence, (), "fr")
        assert len(spans) >= 1


class TestAccentedAbbreviationInitials:
    @pytest.mark.parametrize(
        ("text", "expected_count"),
        [
            ("— Bonjour, M. Bovary, dit-il à l’éd. suivante. Est-ce c.-à-d. prêt ?", 2),
            ("Voir l'Éd. critique de 1857. Le texte reste identique.", 2),
        ],
    )
    def test_french_accented_abbreviation_does_not_split_sentence(
        self, text: str, expected_count: int
    ) -> None:
        sentences = split_sentences(text, "fr")
        assert len(sentences) == expected_count
        assert any(re.search(r"[Éé]d\.", s) for s in sentences)


class TestSpacedInciseDashPunctuation:
    @pytest.mark.parametrize(
        ("lang", "line", "expected_spans"),
        [
            (
                "it",
                "— Buon giorno, dott. Rossi — disse lui —. Un po’ di pazienza, ecc. basta.",
                ["Buon giorno, dott. Rossi", "Un po’ di pazienza, ecc. basta."],
            ),
            (
                "pt",
                "— Bom dia, Sr. Silva — disse-lhe ela —. Sentou-se logo, p.ex. ali.",
                ["Bom dia, Sr. Silva", "Sentou-se logo, p.ex. ali."],
            ),
        ],
    )
    def test_trailing_period_after_closing_dash_is_clean(
        self, lang: str, line: str, expected_spans: list[str]
    ) -> None:
        analysis = scan_quotations(line, lang)
        assert analysis.unclear == ()
        assert [line[s.start:s.end] for s in analysis.spans] == expected_spans


class TestDutchDialogueParity:
    def test_dutch_legacy_dialogue_regex_matches_curly_double_quotes(self) -> None:
        matches = re.findall(
            LANGUAGE_PROFILES["nl"].dialogue_regex,
            "“Kom binnen,” zei hij. „Tot straks.”",
        )
        assert matches == ["Kom binnen,", "Tot straks."]


class TestItalianTenseNounHomographs:
    def test_determiner_plus_homograph_not_counted_as_present(self) -> None:
        cfg = CorpusConfig(language="it")
        matcher = TenseMatcher(cfg, resolve_language(cfg))
        past_paragraph = (
            "Mara aveva messo la chiave nel cappotto prima di attraversare il corridoio, "
            "ma quando arrivò davanti alla porta notò una fessura stretta. "
            "Qualcosa graffiò piano dietro la porta. "
            "Il lavoro era finito e l’aspetto del porto rimase calmo."
        )
        present_hits, past_hits = matcher.count(past_paragraph)
        assert present_hits == 0
        assert past_hits >= 2

    def test_genuine_present_verb_porta_still_counted(self) -> None:
        cfg = CorpusConfig(language="it")
        matcher = TenseMatcher(cfg, resolve_language(cfg))
        present_hits, _ = matcher.count("Mara porta la chiave nel corridoio.")
        assert present_hits == 1


class TestGermanGeAdjectiveTenseGuard:
    @pytest.mark.parametrize(
        "sentence",
        [
            "Ich habe gelben Stoff.",
            "Sie hat genauen Überblick.",
            "Wir haben geringen Abstand.",
            "Er hat geheimen Zugang.",
        ],
    )
    def test_inflected_ge_adjectives_not_counted_as_past(self, sentence: str) -> None:
        cfg = CorpusConfig(language="de")
        matcher = TenseMatcher(cfg, resolve_language(cfg))
        present_hits, past_hits = matcher.count(sentence)
        assert present_hits == 1
        assert past_hits == 0

    @pytest.mark.parametrize(
        "sentence",
        [
            "Ich habe das Buch gelesen.",
            "Er hat den Brief geschrieben.",
            "Sie hat ihm das Geld gegeben.",
            "Wir haben den Turm gesehen.",
            "Du hast den Schlüssel genommen.",
        ],
    )
    def test_true_past_participles_still_counted_as_past(self, sentence: str) -> None:
        cfg = CorpusConfig(language="de")
        matcher = TenseMatcher(cfg, resolve_language(cfg))
        present_hits, past_hits = matcher.count(sentence)
        assert present_hits == 0
        assert past_hits == 1
