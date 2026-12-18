"""Regular passive agreement cues remain consistent across measured scopes.

UD's Italian aux:pass example includes plural ``sono determinate``;
its French example includes ``fut assassiné``. These fixtures use synthetic
sentences and test cue coverage, not syntactic voice classification.
"""

import pytest

from lixity.analyzer import CorpusAnalyzer
from lixity.markdown_parser import parse_markdown_blocks
from lixity.models import CorpusConfig
from lixity.paragraph_evidence import paragraph_evidence
from lixity.scenes import scene_report
from lixity.style_profile import ParagraphProfiler


@pytest.mark.parametrize(("language", "text", "words", "cue"), [
    ("es", "Los libros fueron enviados.", 4, "fueron enviados"),
    ("es", "Los libros fueron vendidos.", 4, "fueron vendidos"),
    ("es", "Las cartas fueron enviadas.", 4, "fueron enviadas"),
    ("es", "Las cartas fueron vendidas.", 4, "fueron vendidas"),
    ("pt", "Os livros foram enviados.", 4, "foram enviados"),
    ("pt", "Os livros foram vendidos.", 4, "foram vendidos"),
    ("pt", "As cartas foram enviadas.", 4, "foram enviadas"),
    ("pt", "As cartas foram vendidas.", 4, "foram vendidas"),
    ("it", "I libri sono inviati.", 4, "sono inviati"),
    ("it", "I beni sono venduti.", 4, "sono venduti"),
    ("it", "I beni sono restituiti.", 4, "sono restituiti"),
    ("it", "Le lettere sono inviate.", 4, "sono inviate"),
    ("it", "Le case sono vendute.", 4, "sono vendute"),
    ("it", "Le lettere sono restituite.", 4, "sono restituite"),
    ("fr", "La lettre fut envoyée.", 4, "fut envoyée"),
    ("fr", "Les lettres furent envoyées.", 4, "furent envoyées"),
    ("es", "La carta fue enviada.", 4, "fue enviada"),
    ("pt", "A carta foi enviada.", 4, "foi enviada"),
    ("it", "La lettera è inviata.", 4, "è inviata"),
    ("fr", "La lettre est envoyée.", 4, "est envoyée"),
    ("es", "Las cartas enviadas llegaron.", 4, None),
    ("pt", "As cartas enviadas chegaram.", 4, None),
    ("it", "Le lettere inviate arrivarono.", 4, None),
    ("fr", "Les lettres envoyées arrivent.", 4, None),
    ("fr", "La lettre fut longue.", 4, None),
    ("es", "Las cartas fueron usadas.", 4, "fueron usadas"),
    ("es", "Las cartas fueron rotas.", 4, "fueron rotas"),
    ("es", "Las cartas fueron leídas.", 4, "fueron leídas"),
    ("pt", "As cartas foram usadas.", 4, "foram usadas"),
    ("pt", "As cartas foram rotas.", 4, "foram rotas"),
    ("pt", "As cartas foram lidas.", 4, "foram lidas"),
    ("it", "Le lettere furono usate.", 4, "furono usate"),
    ("it", "Le lettere furono rotte.", 4, "furono rotte"),
    ("it", "Le lettere furono lette.", 4, "furono lette"),
    ("fr", "Les lettres furent usées.", 4, "furent usées"),
    ("fr", "Les lettres furent brisées.", 4, "furent brisées"),
    ("fr", "Les lettres furent lues.", 4, "furent lues"),
    ("en", "She has been waiting.", 4, None),
    ("en", "He has been here.", 4, None),
    ("en", "A human being laughed.", 4, None),
    ("en", "The room was indeed quiet.", 5, None),
    ("en", "The letter has been sent.", 5, "been sent"),
    ("en", "The gate is being closed.", 5, "being closed"),
    ("en", "It was not yet known.", 5, "was not yet known"),
    ("en", "The keys were stolen.", 4, "were stolen"),
    ("en", "The news was read.", 4, "was read"),
    ("en", "His name was said.", 4, "was said"),
    ("en", "The tools were used.", 4, "were used"),
    ("en", "The letter was written.", 4, "was written"),
    ("de", "Weil die Tür verschlossen war.", 5, "verschlossen war"),
    ("de", "Als der Fehler behoben war.", 5, "behoben war"),
    ("de", "Ob die Akten freigegeben seien.", 5, "freigegeben seien"),
    ("de", "Die Sitzung wurde gestern verschoben.", 5, "wurde gestern verschoben"),
    ("de", "Der Brief wurde von ihr am nächsten Morgen entdeckt.", 9,
     "wurde von ihr am nächsten Morgen entdeckt"),
    ("de", "Das Paket soll überprüft werden.", 5, "überprüft werden"),
    ("de", "Sie ist gestern zurückgekommen.", 4, None),
    ("de", "Weil sie zurückgekommen war.", 4, None),
    ("de", "Als die Sonne aufgegangen war.", 5, None),
    ("de", "Es ist mir aufgefallen.", 4, None),
    ("de", "Ob er gescheitert sei.", 4, None),
    ("de", "Die angebotenen Waren fehlen.", 4, None),
    ("de", "Weil die Regeln kompliziert sind.", 5, None),
    ("de", "Er würde das gewährleisten.", 4, None),
    ("de", "Die Lieferung ist gestern versandt worden.", 6, "ist gestern versandt worden"),
    ("de", "Als die Lieferung versandt worden war.", 6, "versandt worden war"),
    ("de", "Das Signal ist längst übertragen worden.", 6, "ist längst übertragen worden"),
    ("de", "Die Bescheide sind zugestellt worden.", 5, "sind zugestellt worden"),
    ("de", "Das ist ein anderes Wort geworden.", 6, None),
    ("de", "Die Tür wurde von den geladenen Gästen geöffnet.", 8, "wurde von den geladenen Gästen geöffnet"),
    ("de", "Sie wurde blass und konnte das Geheimnis nicht vergessen.", 9, None),
    ("de", "Er war müde und musste die Gäste begrüßen.", 8, None),
    ("de", "Sie ist müde und kann es nicht vergessen.", 8, None),
    ("de", "Als der Gast empfangen wurde.", 5, "empfangen wurde"),
    ("de", "Er wurde an der Tür empfangen.", 6, "wurde an der Tür empfangen"),
    ("de", "Die Karte wurde zerrissen.", 4, "wurde zerrissen"),
    ("de", "Er wurde bleich und die Kinder zerrissen das Blatt.", 9, None),
    ("de", "Die Karte ist gestern zerrissen.", 5, None),
    ("de", "Sie wurde still und die Gastgeber empfangen den Besuch.", 9, None),
    ("de", "Der Antrag wurde gestern und heute geprüft.", 7, "wurde gestern und heute geprüft"),
    ("de", "Das Kind wurde vor dem Gewitter gerettet.", 7, "wurde vor dem Gewitter gerettet"),
    ("de", "Er wird das Rennen gewinnen.", 5, None),
    ("de", "Sie wird Post bekommen.", 4, None),
    ("de", "Sie wird ihn gesehen haben.", 5, None),
    ("de", "Sie wird ihn gesehen haben müssen.", 6, None),
    ("de", "Das Eis ist geschmolzen.", 4, None),
    ("de", "Als das Eis geschmolzen war.", 5, None),
    ("de", "Das Erz ist geschmolzen worden.", 5, "ist geschmolzen worden"),
    ("de", "Er ist müde und hätte geschlafen.", 6, None),
    ("de", "Der Brief wurde gestern und heute gelesen.", 7, "wurde gestern und heute gelesen"),
    ("de", "Das Amt ist übergeben worden.", 5, "ist übergeben worden"),
    ("de", "Als das Amt übergeben worden war.", 6, "übergeben worden war"),
    ("de", "Sie wurde blass und musste sich übergeben.", 7, None),
    ("de", "Das Seil ist zerrissen.", 4, None),
    ("de", "Die Karte ist zerrissen worden.", 5, "ist zerrissen worden"),
    ("de", "Er wird Gäste empfangen.", 4, None),
    ("de", "Er ist an der Tür empfangen worden.", 7, "ist an der Tür empfangen worden"),
    ("de", "Die Tür wird geöffnet.", 4, "wird geöffnet"),
    ("de", "Die Tür war verschlossen worden.", 5, "war verschlossen worden"),
    ("de", "Als das Kontor abgeschlossen worden war.", 6, "abgeschlossen worden war"),
    ("de", "Das Buch wurde von ihr abgeholt.", 6, "wurde von ihr abgeholt"),
    ("de", "Der Text wurde unterschrieben.", 4, "wurde unterschrieben"),
    ("de", "Das Paket soll abgegeben werden.", 5, "abgegeben werden"),
    ("de", "Weil er bezahlt wurde.", 4, "bezahlt wurde"),
    ("de", "Der Eintrag war eng an den äußeren Rand gequetscht.", 9, "war eng an den äußeren Rand gequetscht"),
    ("de", "Seine Tinte war entlang einer kleinen Papierfalte leicht verlaufen.", 9, None),
    ("de", "Sie hatte den Versand eingetragen.", 5, None),
    ("de", "Er ist gestern zurückgekehrt.", 4, None),
    ("de", "Er war schon gegangen.", 4, None),
    ("de", "Es war im kalten Zimmer still.", 6, None),
    ("de", "Sie wird morgen kommen.", 4, None),
    ("de", "Die Nacht wurde kalt.", 4, None),
    ("de", "Er ist alt geworden.", 4, None),
    ("de", "Die Tür ist geöffnet.", 4, "ist geöffnet"),
    ("de", "Er ist bei der Gelegenheit dabei.", 6, None),
    ("de", "Er war schon dort gewesen.", 5, None),
    ("de", "Das wird teuer werden.", 4, None),
    ("de", "Geöffnet wurde erst später.", 4, "Geöffnet wurde"),
    ("de", "Er ist schön.", 3, None),
    ("nl", "De brief wordt gelezen.", 4, "wordt gelezen"),
    ("nl", "De brief werd door haar geschreven.", 6, "werd door haar geschreven"),
    ("nl", "De brieven zijn gisteren verstuurd.", 5, "zijn gisteren verstuurd"),
    ("nl", "Omdat de brief gelezen werd.", 5, "gelezen werd"),
    ("nl", "De brief moet verstuurd worden.", 5, "verstuurd worden"),
    ("nl", "De brief werd door de nieuwe eigenaar zelf verstuurd.", 9,
     "werd door de nieuwe eigenaar zelf verstuurd"),
    ("nl", "De brief werd door de nieuwe eigenaar zelf nog verstuurd.", 10, None),
    ("nl", "Ik word gebeld.", 3, "word gebeld"),
    ("nl", "De deur werd opengemaakt.", 4, "werd opengemaakt"),
    ("nl", "Hij is thuisgekomen.", 3, None),
    ("nl", "Dit is een gelegenheid.", 4, None),
    ("nl", "Het wordt koud.", 3, None),
    ("nl", "Ze werd arts.", 3, None),
    ("nl", "Hij is gezond.", 3, None),
    ("nl", "Ze is thuis gekomen.", 4, None),
    ("nl", "Hij is oud geworden.", 4, None),
    ("nl", "Het werd stil. Gelezen had hij niets.", 7, None),
    ("nl", "Het werd stil en hij heeft gebeld.", 7, None),
    ("es", "Estas palabras son vida.", 4, None),
    ("pt", "Estas palavras são vida.", 4, None),
    ("fr", "La lettre est si longue.", 5, None),
    ("en", "The wall was red.", 4, None),
    ("fr", "Il est ici.", 3, None),
    ("fr", "Il est plus grand.", 4, None),
    ("it", "Sono stati a casa.", 4, None),
    ("it", "È stato a casa.", 4, None),
    ("it", "Le lettere sono state inviate.", 5, "state inviate"),
    ("it", "I libri sono stati letti.", 5, "stati letti"),
])
def test_passive_agreement_cues_across_scopes(language, text, words, cue):
    config = CorpusConfig(language=language)
    markdown = "## Example\n\n" + text
    metrics = CorpusAnalyzer(config).analyze_text(markdown)
    paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(markdown))
    scenes = scene_report(markdown, config)
    count = 0 if cue is None else 1
    expected_density = 1000 * count / words
    assert metrics.passive_density == pytest.approx(expected_density)
    assert metrics.chapters[0].passive_density == pytest.approx(expected_density)
    assert paragraphs[0].passive_density == round(expected_density, 1)
    assert scenes["items"][0]["features"]["passive_density"] == pytest.approx(expected_density)
    layer = paragraph_evidence(markdown, config, paragraphs)[0]["layers"]["passive"]
    assert layer["count"] == layer["mapped_count"] == count
    assert layer["status"] == "available"
    assert [paragraphs[0].text[s["start"]:s["end"]] for s in layer["spans"]] == (
        [] if cue is None else [cue]
    )


@pytest.mark.parametrize("pattern", ["", r"\bMARK\b"])
@pytest.mark.parametrize(("language", "text"), [
    ("de", "Weil die Tür verschlossen war."),
    ("en", "The keys have been stolen."),
    ("es", "Las cartas fueron enviadas."),
    ("nl", "De brief wordt gelezen."),
])
def test_explicit_passive_override_replaces_extended_default(pattern, language, text):
    config = CorpusConfig(language=language, passive_regex=pattern)
    markdown = "## Example\n\n" + text
    metrics = CorpusAnalyzer(config).analyze_text(markdown)
    paragraphs, _ = ParagraphProfiler(config).profile_blocks(parse_markdown_blocks(markdown))
    assert metrics.passive_density == metrics.chapters[0].passive_density == 0
    assert paragraphs[0].passive_density == 0
