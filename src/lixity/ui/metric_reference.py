"""Localized, self-contained reference for the app and the public guides."""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import NamedTuple

from ..diversity import DEFAULT_MATTR_WINDOW, MIN_TOKENS_LD
from ..format import pct
from ..language import LANGUAGE_PROFILES, ResolvedLanguage, resolve_language
from ..models import CorpusConfig
from ..site import docs_url
from ..status import DEFAULT_MIN_CHAPTERS
from ..style_fingerprint import MIN_COMPARABLE_SENTENCES, MIN_COMPARABLE_WORDS

METRIC_REFERENCE_PATH = "/guides/metrics/"


class Entry(NamedTuple):
    key: str
    title: str
    explanation: str
    review: str = ""


class Section(NamedTuple):
    key: str
    title: str
    notes: tuple[str, ...] = ()
    entries: tuple[Entry, ...] = ()


_SECTIONS = (
    Section("analysis-review", "analysis_guide_title", ("review", "analysis_guide_compare")),
    Section("measurements", "analysis_measurements", (
        "measurement_vocabulary_guide",
    ), (
        Entry("words", "readability_tokens", "help_corpus_words"),
        Entry("asl", "measurement_words_per_sentence", "help_asl", "asl_example"),
        Entry("ttr", "TTR", "help_ttr"),
        Entry("yules", "Yule’s K", "help_yules"),
        Entry("hd_d", "feat_hd_d", "help_hd_d", "vocabulary_availability"),
        Entry("guiraud_r", "feat_guiraud", "help_guiraud"),
        Entry("mtld", "feat_mtld", "help_mtld"),
        Entry("mattr", "feat_mattr", "help_mattr"),
        Entry("maas_a2", "feat_maas", "help_maas"),
        Entry("flesch", "Flesch", "help_flesch", "flesch_review"),
        Entry("lix", "LIX", "help_lix", "lix_review"),
        Entry("long_word_pct", "feat_long_words", "help_long_words"),
    )),
    Section("flags", "panel_flags", ("help_flagged", "flags"), (
        Entry("tense_cue", "reading_tense_counts", "tense_cue_example"),
        Entry("chapter_tense", "tense_dominant_title", "help_chapter_tense", "help_neutral"),
        Entry("tense_mix", "tense_mix_title", "help_mixed", "tense_mix_example"),
        Entry("tense_quotes", "reading_tense_position", "tense_quotes_note", "reading_tense_scope_help"),
        Entry("tense_switch", "reading_tense_previous", "tense_switch_note"),
        Entry("severity", "tense_priority_title", "help_severity", "help_flag_min_severity"),
        Entry("tense_chapters", "filter_flags", "reading_help_tense_filter"),
        Entry("tense_reason", "triage_signal", "triage_filter_help"),
        Entry("tense_position", "reading_tense_filter", "reading_tense_filter_help"),
        Entry("tense_decision", "triage_open", "tense_decision_note"),
    )),
    Section("pacing", "analysis_nav_pacing", ("pacing_scale",), (
        Entry("sentence_cv", "heatmap_sentence_variation", "help_cv", "rhythm_review"),
        Entry("pacing_cohesion", "pac_cohesion", "help_pacing_cohesion"),
        Entry("pacing_monotony", "pac_monotony", "help_pacing_monotony"),
        Entry("pacing_hook", "pac_hook", "help_pacing_hook"),
        Entry("start_entropy", "feat_start_entropy", "help_start_entropy"),
        Entry("first_person_start_rate", "feat_ich_start", "help_first_start"),
    )),
    Section("dist", "sentence_dist", ("analysis_sentence_dist_guide", "sentence_bins"), (
        Entry("staccato_pct", "measurement_short_sentences", "help_staccato"),
        Entry("kaskade_pct", "feat_kaskade", "help_kaskade"),
    )),
    Section("sticky", "pac_sticky_items", ("sticky_share", "pac_sticky_read"), (
        Entry("sticky", "pac_sticky_pct", "pac_sticky_rule", "sticky_example"),
        Entry("function", "feat_function", "help_function_words", "evidence_review_function"),
    )),
    Section("dialogue", "panel_dialogue", (
        "analysis_dialogue_guide", "measurement_language_guide",
    ), (
        Entry("dialogue", "feat_dialog", "help_dialogue", "evidence_review_dialogue"),
        Entry("dlg_short_turns", "dlg_short_turns", "help_dlg_short_turns"),
        Entry("dlg_long_turns", "dlg_long_turns", "help_dlg_long_turns"),
        Entry("dlg_voice_contrast", "dlg_voice_contrast", "help_dlg_voice_contrast"),
        Entry("dialogue_tag", "evidence_layer_dialogue_tag", "evidence_reason_dialogue_tag", "evidence_review_dialogue_tag"),
        Entry("indirect_speech", "evidence_layer_indirect_speech", "evidence_reason_indirect_speech", "evidence_review_indirect_speech"),
    )),
    Section("showing", "analysis_nav_showing", ("showing",), (
        Entry("filter", "feat_filter", "help_perception", "evidence_review_filter"),
        Entry("sensory", "show_sensory", "help_sensory", "evidence_review_sensory"),
        Entry("modal", "feat_modal", "help_modal", "evidence_review_modal"),
        Entry("nominal", "feat_nominal", "help_nominal", "evidence_review_nominal"),
        Entry("passive", "feat_passive", "help_passive", "evidence_review_passive"),
        Entry("adjective_density", "feat_adjective", "help_adjective"),
    )),
    Section("motifs", "panel_motifs", ("motifs",), (
        Entry("echo", "evidence_layer_echo", "evidence_reason_echo", "evidence_review_echo"),
    )),
    Section("characters", "panel_characters", ("chr_hint", "characters"), (
        Entry("chr_gap", "chr_gap", "help_chr_gap"),
        Entry("chr_share", "chr_share", "help_chr_share"),
        Entry("chr_voices", "chr_voices_title", "chr_voices_hint"),
        Entry("chr_interactions", "chr_interactions_title", "chr_interactions_hint"),
    )),
    Section("scenes", "panel_scenes", ("scene_guidance", "scene_support", "scene_implicit_breaks_hint")),
    Section("style", "group_style", ("style", "style_support", "heatmap_author_guide"), (
        Entry("heatmap", "cockpit_switch_heatmap", "help_heatmap"),
        Entry("fingerprint", "style_fingerprint", "help_fingerprint"),
        Entry("passport", "style_passport", "help_passport"),
        Entry("consistency", "consistency", "help_consistency"),
        Entry("dimensions", "style_dimensions", "help_dimensions"),
        Entry("structural", "panel_structural", "help_structural"),
        Entry("fdr", "fdr_flagged", "help_fdr"),
    )),
    Section("matrix", "chapter_table", ("matrix",), (
        Entry("chapter_flags", "panel_flags", "help_chapter_flags"),
        Entry("chapter_deviation", "deviation", "help_chapter_deviation", "deviation_review"),
        Entry("layer", "layer_guide", "help_layer"),
    )),
    Section("register-targets", "register_title", ("register_hint", "register_scope_hint")),
    Section("revisions", "editor_compare_versions", ("revisions", "editor_compare_chapters_unclear")),
)

# Feature IDs in chapter tables and paragraph readers can identify the same measure.
_ENTRY_ALIASES = {
    "function": ("function_word_pct", "function_words"),
    "dialogue": ("dialog_pct",),
    "filter": ("filter_density", "perception"),
    "sensory": ("sensory_density",),
    "modal": ("modal_density", "modals"),
    "nominal": ("nominalization_density",),
    "passive": ("passive_density",),
    "staccato_pct": ("staccato",),
    "kaskade_pct": ("kaskade",),
    "sentence_cv": ("cv",),
    "first_person_start_rate": ("first_start",),
    "long_word_pct": ("long_words",),
    "guiraud_r": ("guiraud",),
    "maas_a2": ("maas",),
}

PANEL_REFERENCES = {
    "flags": "flags", "pacing": "pacing", "dist": "dist", "dialogue": "dialogue",
    "characters": "characters", "showing": "showing", "motifs": "motifs", "scenes": "scenes",
    "matrix": "matrix", "heatmap": "matrix", "style": "style", "bands": "style",
    "dimensions": "dimensions", "structural": "structural", "register-targets": "register-targets",
}

METRIC_REFERENCE_SECTIONS = frozenset(section.key for section in _SECTIONS)
METRIC_REFERENCE_ENTRIES = frozenset(
    f"measure-{key}"
    for section in _SECTIONS for entry in section.entries
    for key in (entry.key, *_ENTRY_ALIASES.get(entry.key, ()))
)

# Some panel links name an entry inside a wider topic. Keep both the
# panel fragment and the reader's measure-prefixed fragment addressable.
_PANEL_ENTRIES = frozenset(PANEL_REFERENCES.values()) - METRIC_REFERENCE_SECTIONS

_INVARIANT_TITLES = frozenset({"Flesch", "LIX", "TTR", "Yule’s K"})

_NOTES: dict[str, dict[str, str]] = {
    "de": {
        "vocabulary_availability": "HD-D, MTLD und Maas brauchen mindestens {min_tokens} gezählte Wörter. MATTR braucht ein vollständiges Fenster mit {window} Wörtern. Fehlt ein Wert, bleibt der Vergleich offen. Lies zuerst eine vergleichbare Stelle.",
        "flesch_review": "Sinkt der Flesch-Wert, prüfe, ob die Sätze länger geworden sind oder die Wörter mehr Silben haben. Auch Eigennamen und Fachwörter können den Schätzwert verschieben.",
        "lix_review": "Steigt der LIX-Wert, vergleiche die Satzlänge und den Anteil langer Wörter. Lies die Stelle und prüfe, welche langen Wörter dort nötig sind.",
        "rhythm_review": "Zwei Stellen mit gleicher mittlerer Satzlänge können unterschiedlich klingen. Prüfe in der Verteilung, wie häufig kurze Sätze sind. Lies die Stelle in ihrer Reihenfolge, um Häufungen und Übergänge zu hören.",
        "deviation_review": "Lies das Vorzeichen zusammen mit dem Rohwert und der Referenz. Ein höherer Wert kann zu einer anderen Erzählstimme oder Szenenfunktion passen. Vergleiche mit einem Kapitel, das eine ähnliche Aufgabe erfüllt.",
        "title": "Was Lixity in deinem Manuskript zählt",
        "defaults": "Die Zahlen in dieser Übersicht sind Voreinstellungen. Im Projekt können andere Grenzen, Wortlisten oder Erkennungsmuster gelten.",
        "review": "Wähle einen Messwert. Du siehst, welche Wörter oder Sätze einfließen, wie Lixity den Wert berechnet und wo die Zählung an Grenzen stößt.",
        "asl_example": "Ein Satz mit 8 und einer mit 16 Wörtern ergeben 12 Wörter pro Satz im Schnitt. Die Verteilung zeigt zusätzlich, wie oft kurze und lange Sätze vorkommen.",
        "topics": "Alle Themen",
        "flags": "Lies den Satz, in dem der Beleg steht. Wechselt hier die Stimme, erinnert sich jemand oder springt die Handlung in eine andere Zeit?",
        "tense_cue_example": "Ein Beleg kann mehrere Wörter umfassen. So zählt das englische Standardmuster „has arrived“ einmal als Vergangenheit, auch wenn die Ankunft für die Gegenwart wichtig ist. Je nach Methode kann die Zuordnung anders ausfallen.",
        "tense_dominant_title": "Welche Zeitform überwiegt?",
        "tense_mix_title": "Wann ist die Mischschwelle nach der Standardregel erreicht?",
        "tense_mix_example": "Bei 9 Belegen für Präsens und 3 für Vergangenheit überwiegt das Präsens. Die Vergangenheit erreicht mit 25 % genau die Mischschwelle. Bei 9 und 2 wäre sie unterschritten. Das ist eine Rechenprobe am aktuellen Text.",
        "tense_quotes_note": "Erreicht der Absatz die Schwelle auch außerhalb erkannter Zitate? Bei unklaren Grenzen bleibt die Antwort offen, wenn die möglichen Zählwerte zu unterschiedlichen Ergebnissen führen. Fehlen die nötigen Daten oder passt die Regel nicht, ist der Vergleich nicht verfügbar.",
        "tense_switch_note": "Lies den letzten Satz des vorigen Absatzes und den ersten des nächsten zusammen. Wechselt die Erzählzeit, weil jemand sich erinnert oder zu sprechen beginnt? Ein Wechsel liegt vor, wenn in zwei aufeinanderfolgenden Absätzen desselben Kapitels erst Präsens und dann Vergangenheit überwiegt oder umgekehrt. Ein Szenentrenner, ein Blockzitat oder ein anderer Textblock unterbricht den direkten Sprung. Der Wechsel kann trotzdem zählen. Am Kapitelanfang beginnt der Vergleich neu.",
        "tense_priority_title": "Welche Hinweise erscheinen?",
        "tense_decision_note": "Mit „{kept}“ hältst du eine bewusste Wahl fest. „{changed}“ dokumentiert deine eigene Überarbeitung. Beide Entscheidungen lassen den Text unverändert. „{later}“ lässt die Stelle offen.",
        "sentence_bins": "Die vier Gruppen zählen bis {short}, von {medium_start} bis {medium}, von {long_start} bis {long} sowie mehr als {long} Wörter je Satz.",
        "sticky_share": "Der Überblick zeigt, wie viele der erkannten Sätze zum Filter passen. Der Wert am einzelnen Satz zeigt den Anteil der Funktionswörter in diesem Satz.",
        "sticky_example": "Fünf von acht Wörtern ergeben 62,5 %. So kann auch ein einfacher Hauptsatz markiert sein: «In der Stadt haben wir ihn gestern gesehen.» Lies ihn im Absatz und achte auf den Gedankengang und die Bezüge.",
        "showing": "Die Listen zählen Treffer von Wortmustern je 1.000 Wörter. Das macht Kapitel unterschiedlicher Länge leichter vergleichbar. Lies die Fundstelle, um zu erkennen, was das Wort dort leistet.",
        "motifs": "Ein Projektmotiv zählt Treffer eines hinterlegten Suchmusters. Die Wiederholungssuche findet wiederkehrende Wortfolgen. Beim Lesen zeigt sich, ob etwa «am Fenster» als Leitmotiv, Ortsangabe oder unbeabsichtigte Wiederholung wirkt.",
        "characters": "Hinterlege die Namen oder Namensmuster der Figuren im Projekt. Bei einer längeren Lücke in den Namensnennungen kannst du im Text prüfen, ob die Figur weiter über Pronomen auftaucht.",
        "style": "Vergleiche ein Kapitel mit den typischen Werten messbarer Kapitel desselben Manuskripts. Prüfe zunächst den Rohwert und die Textmenge. Ein Briefkapitel darf sich bewusst vom Erzähltext abheben.",
        "style_support": "Für den Vergleich braucht ein Merkmal mindestens {min_chapters} messbare Kapitel. Sind ihre Werte gleich, fehlt die Streuung für den Vergleich.",
        "matrix": "Jede Zeile fasst ein Kapitel zusammen. Ein Strich steht für einen fehlenden Vergleichswert. Öffne eine markierte Stelle und prüfe, ob das Muster zur Funktion des Kapitels passt.",
        "revisions": "Im Fassungsvergleich werden bestätigter Text, aktuelle Datei und Entwurf mit denselben Einstellungen gemessen. Sinkt die mittlere Satzlänge von 12 auf 8 Wörter, beträgt die Änderung −4 Wörter pro Satz. Schau im Textvergleich, ob beispielsweise lange Sätze gestrichen oder kurze ergänzt wurden. Lücken im gespeicherten Verlauf bedeuten fehlende vergleichbare Messwerte.",
        "methods": "Formeln, Bezugsgrößen und statistische Grenzen",
    },
    "en": {
        "vocabulary_availability": "HD-D, MTLD and Maas need at least {min_tokens} counted words. MATTR needs a full {window}-word window. A missing value leaves the comparison open. Reread a comparable passage before drawing a conclusion.",
        "flesch_review": "When Flesch falls, check whether sentences grew longer or words gained syllables. Names and technical terms can shift the estimate.",
        "lix_review": "When LIX rises, compare sentence length and the share of long words. Read the passage and check which long words are doing useful work.",
        "rhythm_review": "Two passages can have the same average sentence length but different rhythms. Use the distribution to see how common short sentences are. Read the passage in order to hear clusters and transitions.",
        "deviation_review": "Read the sign together with the raw value and the reference. A higher value can fit a different narrator or scene function. Compare with a chapter that serves a similar purpose.",
        "title": "What Lixity counts in your manuscript",
        "defaults": "The thresholds in this reference are defaults. Your project may use different cutoffs, word lists or detection patterns.",
        "review": "Choose a measure. See which words or sentences enter the count, how Lixity calculates the value and where the count reaches its limits.",
        "asl_example": "One 8-word sentence and one 16-word sentence average 12 words per sentence. The distribution also shows how often short and long sentences occur.",
        "topics": "All topics",
        "flags": "Read the sentence around the cue. Does the voice change, is someone remembering, or does the action move to another time?",
        "tense_cue_example": "One cue can span several words. The default English pattern counts “has arrived” once as past, even when the arrival matters now. Other methods may group or classify the words differently.",
        "tense_dominant_title": "Which tense dominates?",
        "tense_mix_title": "What is the default mix threshold?",
        "tense_mix_example": "With 9 present and 3 past cues, present dominates. Past accounts for exactly 25%, so the mix qualifies. At 9 and 2 it falls below the threshold. This check uses the current counts.",
        "tense_quotes_note": "Does the mix still qualify outside recognized quotes? If a boundary is unclear and the possible counts give different answers, the result stays open. The comparison is unavailable if the evidence is missing or the rule does not support this check.",
        "tense_switch_note": "A switch means opposite tenses dominate consecutive paragraphs in the same chapter. A scene break, block quote or other intervening block interrupts the direct link. The switch can still count. Each chapter starts a new comparison.",
        "tense_priority_title": "Which findings appear?",
        "tense_decision_note": "Choose “{kept}” to record an intentional choice or “{changed}” to record an edit you made yourself. Both leave the manuscript untouched. “{later}” keeps the passage open for review.",
        "sentence_bins": "The four groups contain up to {short}, {medium_start} to {medium}, {long_start} to {long}, and more than {long} words per sentence.",
        "sticky_share": "The overview shows the fraction of detected sentences that match the filter. An individual sentence shows its own share of function words.",
        "sticky_example": "Five out of eight words is 62.5%. Even a simple sentence can match, as in “In the city, we had seen him yesterday.” Read it in context and check whether the train of thought and references are clear.",
        "showing": "Pattern counts are scaled to 1,000 words to make chapters of different lengths easier to compare. Read the passage to see what the matched word does there.",
        "motifs": "A project motif counts matches to a saved search pattern. The repeat search finds recurring word sequences. Read each passage to see whether a phrase such as “at the window” acts as a motif, sets the scene or repeats unintentionally.",
        "characters": "Enter the names or name patterns in the project. When a name drops out for several chapters, check whether the character is still referred to with pronouns.",
        "style": "Compare a chapter with typical values from measurable chapters of the same manuscript. Start with the raw value and the amount of text measured. A chapter written as a letter may deliberately sound different from the surrounding narrative.",
        "style_support": "Each measure needs at least {min_chapters} measurable chapters. If every value is identical, there is no spread to use for comparison.",
        "matrix": "Each row summarizes one chapter. A dash indicates that a comparison value is unavailable. Open a marked passage and check whether the pattern fits what the chapter is doing.",
        "revisions": "The comparison measures the confirmed text, current file and draft with the same settings. If the average falls from 12 to 8, the change is −4 words per sentence. Read the text changes to see whether long sentences were removed or short ones were added. Gaps in saved history indicate unavailable comparable measurements.",
        "methods": "Formulas, reference groups and statistical limits",
    },
    "fr": {
        "vocabulary_availability": "HD-D, MTLD et Maas demandent au moins {min_tokens} mots comptés. MATTR demande une fenêtre complète de {window} mots. Une valeur manquante laisse la comparaison ouverte. Relisez un passage comparable avant de conclure.",
        "flesch_review": "Si le score Flesch baisse, vérifiez si les phrases sont plus longues ou si les mots ont plus de syllabes. Les noms propres et termes techniques peuvent modifier l’estimation.",
        "lix_review": "Si le LIX augmente, comparez la longueur des phrases et la proportion de mots longs. Relisez le passage pour voir quels mots longs y sont utiles.",
        "rhythm_review": "Deux passages peuvent avoir la même longueur moyenne de phrase et des rythmes différents. Vérifiez la fréquence des phrases courtes dans la répartition. Relisez le passage dans l’ordre pour entendre les séries et les transitions.",
        "deviation_review": "Lisez le signe avec la valeur brute et la référence. Une valeur plus élevée peut convenir à une autre voix narrative ou à une scène de fonction différente. Comparez avec un chapitre qui remplit un rôle similaire.",
        "title": "Ce que Lixity compte dans votre manuscrit",
        "defaults": "Les seuils indiqués ici sont les valeurs par défaut. Votre projet peut utiliser d’autres seuils, listes de mots ou règles de détection.",
        "review": "Choisissez une mesure. Vous verrez quels mots ou quelles phrases entrent dans le calcul, comment Lixity obtient la valeur et où le comptage atteint ses limites.",
        "asl_example": "Une phrase de 8 mots et une de 16 mots donnent une moyenne de 12 mots par phrase. La répartition indique aussi la fréquence des phrases courtes et longues.",
        "topics": "Tous les sujets",
        "flags": "Relisez la phrase qui contient l’indice. La voix change-t-elle ? Quelqu’un évoque-t-il un souvenir ou l’action se déplace-t-elle dans le temps ?",
        "tense_cue_example": "Un indice peut couvrir plusieurs mots. La règle anglaise par défaut compte « has arrived » une fois au passé, même si l’arrivée a un effet sur le présent. Le regroupement et le classement peuvent varier selon la méthode.",
        "tense_dominant_title": "Quel temps domine ?",
        "tense_mix_title": "Quel est le seuil de mélange par défaut ?",
        "tense_mix_example": "Avec 9 indices de présent et 3 de passé, le présent domine. Le passé atteint tout juste le seuil de 25 %. Avec 9 et 2, il reste en dessous. Ce calcul repose sur le texte actuel.",
        "tense_quotes_note": "Le seuil est-il aussi atteint hors des citations reconnues ? Si les limites sont incertaines et que les décomptes possibles donnent des réponses différentes, la question reste ouverte. La comparaison est indisponible si les données manquent ou si la règle ne le permet pas.",
        "tense_switch_note": "Il y a changement quand le temps dominant passe du présent au passé ou inversement entre deux paragraphes consécutifs du même chapitre. Un séparateur de scènes, une citation en bloc ou un autre bloc coupe le lien direct. Le changement peut rester compté. La comparaison reprend à chaque chapitre.",
        "tense_priority_title": "Quels passages sont signalés ?",
        "tense_decision_note": "« {kept} » enregistre un choix délibéré et « {changed} » une retouche que vous avez faite. Ces décisions laissent le manuscrit intact. Avec « {later} », le passage reste à examiner.",
        "sentence_bins": "Les quatre groupes comptent jusqu’à {short}, de {medium_start} à {medium}, de {long_start} à {long}, puis plus de {long} mots par phrase.",
        "sticky_share": "La vue d’ensemble montre la part des phrases reconnues qui correspondent au filtre. Pour une phrase, la valeur indique sa propre part de mots-outils.",
        "sticky_example": "Cinq mots sur huit représentent 62,5 %. Une phrase simple peut donc être marquée. Relisez le paragraphe pour vérifier si le fil du récit et les renvois sont clairs.",
        "showing": "Les occurrences sont rapportées à 1 000 mots pour comparer des chapitres de longueurs différentes. Lisez le passage pour comprendre le rôle du mot repéré.",
        "motifs": "Un motif du projet compte les correspondances avec une règle de recherche enregistrée. La recherche de répétitions repère des suites de mots récurrentes. Relisez chaque passage pour voir si « à la fenêtre » forme un motif, situe la scène ou se répète par hasard.",
        "characters": "Saisissez les noms ou les formes de noms dans le projet. Si un nom disparaît pendant plusieurs chapitres, vérifiez si des pronoms désignent encore le personnage.",
        "style": "Comparez un chapitre aux valeurs typiques des chapitres mesurables du même manuscrit. Regardez d’abord la valeur brute et la quantité de texte. Un chapitre épistolaire peut avoir une voix voulue distincte.",
        "style_support": "Chaque mesure demande au moins {min_chapters} chapitres mesurables. Si toutes les valeurs sont identiques, la dispersion nécessaire à la comparaison est absente.",
        "matrix": "Chaque ligne résume un chapitre. Un tiret indique une valeur de comparaison indisponible. Ouvrez un passage signalé et vérifiez l’effet de ce motif dans le chapitre.",
        "revisions": "La comparaison applique les mêmes réglages au texte confirmé, au fichier actuel et au brouillon. Si la moyenne passe de 12 à 8, l’écart est de −4 mots par phrase. Lisez les modifications pour voir si des phrases longues ont disparu ou si des phrases courtes ont été ajoutées. Une lacune dans l’historique indique l’absence de mesures comparables.",
        "methods": "Formules, groupes de référence et limites statistiques",
    },
    "es": {
        "vocabulary_availability": "HD-D, MTLD y Maas requieren al menos {min_tokens} palabras contadas. MATTR necesita una ventana completa de {window} palabras. Si falta un valor, la comparación queda abierta. Relee un pasaje comparable antes de concluir.",
        "flesch_review": "Si baja Flesch, comprueba si las oraciones son más largas o si las palabras tienen más sílabas. Los nombres propios y los tecnicismos pueden cambiar la estimación.",
        "lix_review": "Si sube LIX, compara la longitud de las oraciones y la proporción de palabras largas. Relee el pasaje para ver qué palabras largas resultan útiles.",
        "rhythm_review": "Dos pasajes con la misma longitud media de oración pueden tener ritmos distintos. Comprueba la frecuencia de las oraciones cortas en la distribución. Lee el pasaje en orden para oír las series y transiciones.",
        "deviation_review": "Lee el signo junto con el valor original y la referencia. Un valor más alto puede encajar con otra voz narrativa o con una escena de distinta función. Compara con un capítulo que cumpla una función similar.",
        "title": "Lo que Lixity cuenta en tu manuscrito",
        "defaults": "Los umbrales de esta guía son valores predeterminados. Tu proyecto puede usar otros límites, listas de palabras o patrones de detección.",
        "review": "Elige una medida. Verás qué palabras u oraciones entran en el recuento, cómo calcula Lixity el valor y dónde llegan los límites del recuento.",
        "asl_example": "Una oración de 8 palabras y otra de 16 dan un promedio de 12 palabras por oración. La distribución también muestra la frecuencia de oraciones cortas y largas.",
        "topics": "Todos los temas",
        "flags": "Lee la oración que contiene el indicio. ¿Cambia la voz, alguien recuerda algo o la acción se desplaza a otro momento?",
        "tense_cue_example": "Un indicio puede abarcar varias palabras. La regla predeterminada del inglés cuenta «has arrived» una vez como pasado, aunque la llegada tenga efecto en el presente. La agrupación y la clasificación pueden variar según el método.",
        "tense_dominant_title": "¿Qué tiempo predomina?",
        "tense_mix_title": "¿Cuál es el umbral de mezcla predeterminado?",
        "tense_mix_example": "Con 9 indicios de presente y 3 de pasado, predomina el presente. El pasado alcanza justo el 25 % necesario. Con 9 y 2 queda por debajo del umbral. Este cálculo se basa en los recuentos actuales.",
        "tense_quotes_note": "¿Se alcanza el umbral también fuera de las citas reconocidas? Si los límites son inciertos y los recuentos posibles dan respuestas distintas, la cuestión queda abierta. La comparación no está disponible si faltan datos o la regla no lo permite.",
        "tense_switch_note": "Hay un cambio cuando el tiempo predominante pasa de presente a pasado o viceversa entre dos párrafos consecutivos del mismo capítulo. Un separador de escenas, una cita en bloque u otro bloque intermedio interrumpe el enlace directo. El cambio aún puede contar. La comparación se reinicia en cada capítulo.",
        "tense_priority_title": "¿Qué pasajes se señalan?",
        "tense_decision_note": "Con «{kept}» registras una elección deliberada y con «{changed}», una edición que has hecho tú. Ambas decisiones dejan el manuscrito intacto. «{later}» mantiene el pasaje pendiente.",
        "sentence_bins": "Los cuatro grupos abarcan hasta {short}, de {medium_start} a {medium}, de {long_start} a {long} y más de {long} palabras por oración.",
        "sticky_share": "El resumen muestra la proporción de oraciones detectadas que cumplen el filtro. En una oración, el valor indica su propia proporción de palabras funcionales.",
        "sticky_example": "Cinco de ocho palabras equivalen al 62,5 %. Hasta una oración simple puede quedar marcada. Lee el párrafo y comprueba si el hilo de la idea y las referencias se entienden.",
        "showing": "Las coincidencias se expresan por cada 1.000 palabras para comparar capítulos de distinta extensión. Lee el pasaje para ver qué función cumple la palabra marcada.",
        "motifs": "Un motivo del proyecto cuenta las coincidencias con un patrón de búsqueda guardado. La búsqueda de repeticiones localiza secuencias recurrentes. Lee los pasajes para ver si «en la ventana» funciona como motivo, sitúa la escena o se repite sin querer.",
        "characters": "Introduce los nombres o patrones de nombres en el proyecto. Si un nombre desaparece varios capítulos, comprueba si el personaje todavía aparece mediante pronombres.",
        "style": "Compara un capítulo con los valores típicos de los capítulos medibles del mismo manuscrito. Empieza por el valor original y la cantidad de texto. Un capítulo en forma de carta puede sonar distinto a propósito.",
        "style_support": "Cada medida requiere al menos {min_chapters} capítulos medibles. Si todos los valores son idénticos, falta la dispersión necesaria para la comparación.",
        "matrix": "Cada fila resume un capítulo. Un guion indica que no hay un valor de comparación disponible. Abre el pasaje marcado y comprueba el efecto del patrón en ese capítulo.",
        "revisions": "La comparación mide el texto confirmado, el archivo actual y el borrador con los mismos ajustes. Si el promedio pasa de 12 a 8, la diferencia es de −4 palabras por oración. Lee los cambios para ver si se eliminaron oraciones largas o se añadieron cortas. Los huecos del historial indican que faltan mediciones comparables.",
        "methods": "Fórmulas, grupos de referencia y límites estadísticos",
    },
    "it": {
        "vocabulary_availability": "HD-D, MTLD e Maas richiedono almeno {min_tokens} parole conteggiate. MATTR richiede una finestra completa di {window} parole. Se manca un valore, il confronto resta aperto. Rileggi un passaggio comparabile prima di trarre conclusioni.",
        "flesch_review": "Se il punteggio Flesch scende, verifica se le frasi sono più lunghe o se le parole hanno più sillabe. Nomi propri e termini tecnici possono modificare la stima.",
        "lix_review": "Se LIX sale, confronta la lunghezza delle frasi e la quota di parole lunghe. Rileggi il passaggio per capire quali parole lunghe sono utili.",
        "rhythm_review": "Due passaggi con la stessa lunghezza media delle frasi possono avere ritmi diversi. Controlla nella distribuzione quanto sono frequenti le frasi brevi. Leggi il passaggio in ordine per sentire le sequenze e le transizioni.",
        "deviation_review": "Leggi il segno insieme al valore originale e al riferimento. Un valore più alto può adattarsi a un’altra voce narrativa o a una scena con una funzione diversa. Confrontalo con un capitolo che abbia una funzione simile.",
        "title": "Cosa conta Lixity nel tuo manoscritto",
        "defaults": "Le soglie riportate qui sono quelle predefinite. Il progetto può usare soglie, elenchi di parole o criteri di rilevamento diversi.",
        "review": "Scegli una misura. Vedrai quali parole o frasi entrano nel conteggio, come Lixity calcola il valore e dove il conteggio raggiunge i suoi limiti.",
        "asl_example": "Una frase di 8 parole e una di 16 danno una media di 12 parole per frase. La distribuzione mostra anche la frequenza delle frasi brevi e lunghe.",
        "topics": "Tutti gli argomenti",
        "flags": "Rileggi la frase che contiene l’indizio. Cambia la voce, qualcuno ricorda qualcosa o l’azione si sposta in un altro momento?",
        "tense_cue_example": "Un indizio può comprendere più parole. La regola predefinita per l’inglese conta «has arrived» una volta come passato, anche se l’arrivo ha conseguenze sul presente. Il raggruppamento e la classificazione possono variare a seconda del metodo.",
        "tense_dominant_title": "Quale tempo prevale?",
        "tense_mix_title": "Qual è la soglia predefinita per i tempi misti?",
        "tense_mix_example": "Con 9 indizi di presente e 3 di passato prevale il presente. Il passato raggiunge esattamente il 25 % richiesto. Con 9 e 2 resta sotto la soglia. Il calcolo si basa sui conteggi attuali.",
        "tense_quotes_note": "La soglia è raggiunta anche fuori dalle citazioni riconosciute? Se i confini sono incerti e i conteggi possibili danno risposte diverse, la questione resta aperta. Il confronto non è disponibile se mancano i dati o se la regola non lo consente.",
        "tense_switch_note": "Si ha un cambio quando il tempo prevalente passa dal presente al passato o viceversa tra due paragrafi consecutivi dello stesso capitolo. Un separatore di scene, una citazione in blocco o un altro blocco interposto interrompe il collegamento diretto. Il cambio può comunque essere conteggiato. Il confronto ricomincia a ogni capitolo.",
        "tense_priority_title": "Quali passaggi vengono segnalati?",
        "tense_decision_note": "Con «{kept}» registri una scelta intenzionale e con «{changed}» una modifica che hai già apportato. Entrambe le decisioni lasciano intatto il manoscritto. «{later}» mantiene il passaggio in attesa di revisione.",
        "sentence_bins": "I quattro gruppi contano fino a {short}, da {medium_start} a {medium}, da {long_start} a {long} e oltre {long} parole per frase.",
        "sticky_share": "Il riepilogo mostra la quota di frasi rilevate che rientrano nel filtro. Il valore di una frase indica la sua quota di parole funzionali.",
        "sticky_example": "Cinque parole su otto sono il 62,5%. Anche una frase semplice può essere segnalata. Rileggi il paragrafo e verifica che siano chiari il filo del discorso e i riferimenti.",
        "showing": "Le occorrenze sono riportate per 1.000 parole per confrontare capitoli di lunghezze diverse. Leggi il passaggio per capire il ruolo della parola segnalata.",
        "motifs": "Un motivo di progetto conta le corrispondenze con un criterio di ricerca salvato. La ricerca di ripetizioni trova sequenze di parole ricorrenti. Rileggi i passaggi per capire se «alla finestra» è un motivo, un riferimento al luogo o una ripetizione involontaria.",
        "characters": "Inserisci i nomi o le loro forme nel progetto. Se un nome non compare per diversi capitoli, verifica se il personaggio viene ancora indicato con pronomi.",
        "style": "Confronta un capitolo con i valori tipici dei capitoli misurabili dello stesso manoscritto. Parti dal dato originale e dalla quantità di testo. Un capitolo in forma di lettera può avere volutamente una voce diversa.",
        "style_support": "Servono almeno {min_chapters} capitoli misurabili per ogni misura. Se tutti i valori coincidono, manca la dispersione necessaria per il confronto.",
        "matrix": "Ogni riga riassume un capitolo. Un trattino indica che manca il dato di confronto. Apri un passaggio segnalato e verifica l’effetto del motivo nel capitolo.",
        "revisions": "Il confronto misura con le stesse impostazioni il testo confermato, il file attuale e la bozza. Se la media passa da 12 a 8, la variazione è di −4 parole per frase. Leggi le modifiche per vedere se sono state tolte frasi lunghe o aggiunte frasi brevi. Le lacune nella cronologia indicano che mancano misure comparabili.",
        "methods": "Formule, gruppi di riferimento e limiti statistici",
    },
    "pt": {
        "vocabulary_availability": "HD-D, MTLD e Maas precisam de pelo menos {min_tokens} palavras contadas. MATTR precisa de uma janela completa de {window} palavras. Se faltar um valor, a comparação fica em aberto. Relê um trecho comparável antes de tirar conclusões.",
        "flesch_review": "Se o valor de Flesch baixar, verifica se as frases ficaram mais longas ou se as palavras têm mais sílabas. Nomes próprios e termos técnicos podem alterar a estimativa.",
        "lix_review": "Se o LIX subir, compara o comprimento das frases e a proporção de palavras longas. Relê o trecho para perceber que palavras longas são úteis.",
        "rhythm_review": "Dois trechos com o mesmo comprimento médio de frase podem ter ritmos diferentes. Vê na distribuição a frequência das frases curtas. Lê o trecho pela ordem do texto para ouvir as sequências e transições.",
        "deviation_review": "Lê o sinal junto com o valor original e a referência. Um valor mais alto pode adequar-se a outra voz narrativa ou a uma cena com outra função. Compara com um capítulo que cumpra uma função semelhante.",
        "title": "O que o Lixity conta no teu manuscrito",
        "defaults": "Os limiares deste guia são valores predefinidos. O teu projeto pode usar outros limites, listas de palavras ou padrões de deteção.",
        "review": "Escolhe uma medida. Verás que palavras ou frases entram na contagem, como o Lixity calcula o valor e onde a contagem atinge os seus limites.",
        "asl_example": "Uma frase com 8 palavras e outra com 16 dão uma média de 12 palavras por frase. A distribuição também mostra com que frequência aparecem frases curtas e longas.",
        "topics": "Todos os temas",
        "flags": "Relê a frase que contém o indício. Muda a voz, alguém se lembra de algo ou a ação passa para outro momento?",
        "tense_cue_example": "Um indício pode abranger várias palavras. A regra predefinida do inglês conta «has arrived» uma vez como passado, mesmo que a chegada tenha efeitos no presente. O agrupamento e a classificação podem variar com o método.",
        "tense_dominant_title": "Que tempo predomina?",
        "tense_mix_title": "Qual é o limiar de mistura predefinido?",
        "tense_mix_example": "Com 9 indícios de presente e 3 de passado, predomina o presente. O passado atinge exatamente os 25 % necessários. Com 9 e 2, fica abaixo do limiar. Este cálculo usa as contagens atuais.",
        "tense_quotes_note": "O limiar também é atingido fora das citações reconhecidas? Se os limites forem incertos e as contagens possíveis derem respostas diferentes, a questão fica em aberto. A comparação fica indisponível se faltarem dados ou se a regra não a permitir.",
        "tense_switch_note": "Há uma mudança quando o tempo predominante passa do presente ao passado ou vice-versa entre dois parágrafos consecutivos do mesmo capítulo. Um separador de cenas, uma citação em bloco ou outro bloco intermédio interrompe a ligação direta. A mudança pode continuar a contar. A comparação recomeça em cada capítulo.",
        "tense_priority_title": "Que trechos são assinalados?",
        "tense_decision_note": "Com «{kept}» registas uma escolha deliberada e com «{changed}» uma alteração que já fizeste. Ambas as decisões deixam o manuscrito intacto. «{later}» mantém o trecho por rever.",
        "sentence_bins": "Os quatro grupos abrangem até {short}, de {medium_start} a {medium}, de {long_start} a {long} e mais de {long} palavras por frase.",
        "sticky_share": "O resumo mostra a proporção de frases detetadas que passam no filtro. Numa frase, o valor indica a sua própria proporção de palavras funcionais.",
        "sticky_example": "Cinco em oito palavras correspondem a 62,5%. Uma frase simples também pode ficar marcada. Lê o parágrafo e verifica se o fio do pensamento e as referências estão claros.",
        "showing": "As ocorrências são expressas por 1.000 palavras para comparar capítulos de extensões diferentes. Lê o trecho para ver a função da palavra marcada.",
        "motifs": "Um motivo do projeto conta as correspondências com um padrão de pesquisa guardado. A procura de repetições encontra sequências de palavras recorrentes. Lê os trechos para ver se «à janela» funciona como motivo, situa a cena ou se repete sem intenção.",
        "characters": "Regista nomes ou padrões de nomes no projeto. Se um nome desaparecer durante vários capítulos, verifica se a personagem continua a aparecer através de pronomes.",
        "style": "Compara um capítulo com os valores típicos dos capítulos mensuráveis do mesmo manuscrito. Começa pelo valor original e pela quantidade de texto. Um capítulo em forma de carta pode ter de propósito uma voz diferente.",
        "style_support": "Cada medida precisa de pelo menos {min_chapters} capítulos mensuráveis. Se todos os valores forem iguais, falta a dispersão necessária para comparar.",
        "matrix": "Cada linha resume um capítulo. Um travessão indica que falta um valor para a comparação. Abre um trecho marcado e verifica o efeito do padrão no capítulo.",
        "revisions": "A comparação mede o texto confirmado, o ficheiro atual e o rascunho com as mesmas definições. Se a média passar de 12 para 8, a variação é de −4 palavras por frase. Lê as alterações para ver se desapareceram frases longas ou se foram acrescentadas curtas. As lacunas no histórico indicam que faltam medições comparáveis.",
        "methods": "Fórmulas, grupos de referência e limites estatísticos",
    },
    "nl": {
        "vocabulary_availability": "HD-D, MTLD en Maas vereisen minstens {min_tokens} getelde woorden. MATTR vereist een volledig venster van {window} woorden. Bij een ontbrekende waarde blijft de vergelijking open. Herlees een vergelijkbare passage voordat je een conclusie trekt.",
        "flesch_review": "Daalt de Flesch-score, controleer dan of de zinnen langer zijn of de woorden meer lettergrepen hebben. Eigennamen en vaktermen kunnen de schatting beïnvloeden.",
        "lix_review": "Stijgt LIX, vergelijk dan de zinslengte en het aandeel lange woorden. Herlees de passage om te zien welke lange woorden daar nuttig zijn.",
        "rhythm_review": "Twee passages met dezelfde gemiddelde zinslengte kunnen een verschillend ritme hebben. Controleer in de verdeling hoe vaak korte zinnen voorkomen. Lees de passage in volgorde om reeksen en overgangen te horen.",
        "deviation_review": "Lees het teken samen met de oorspronkelijke waarde en de referentie. Een hogere waarde kan passen bij een andere vertelstem of een scène met een andere functie. Vergelijk met een hoofdstuk dat een vergelijkbare functie heeft.",
        "title": "Wat Lixity in je manuscript telt",
        "defaults": "De drempels in dit overzicht zijn standaardwaarden. Je project kan andere grenzen, woordenlijsten of herkenningspatronen gebruiken.",
        "review": "Kies een meting. Je ziet welke woorden of zinnen meetellen, hoe Lixity de waarde berekent en waar de grenzen van de telling liggen.",
        "asl_example": "Een zin van 8 woorden en een van 16 woorden geven gemiddeld 12 woorden per zin. De verdeling laat ook zien hoe vaak korte en lange zinnen voorkomen.",
        "topics": "Alle onderwerpen",
        "flags": "Lees de zin rond de aanwijzing. Verandert de stem, haalt iemand een herinnering op of speelt de handeling zich op een ander moment af?",
        "tense_cue_example": "Eén aanwijzing kan uit meerdere woorden bestaan. De standaardregel voor Engels telt “has arrived” één keer als verleden tijd, ook als de aankomst nu nog van belang is. De methode bepaalt hoe woorden worden gegroepeerd en ingedeeld.",
        "tense_dominant_title": "Welke tijd overheerst?",
        "tense_mix_title": "Wat is de standaarddrempel voor gemengd tijdgebruik?",
        "tense_mix_example": "Bij 9 aanwijzingen voor de tegenwoordige en 3 voor de verleden tijd overheerst de tegenwoordige tijd. De verleden tijd haalt precies de vereiste 25%. Bij 9 en 2 blijft het aandeel onder de drempel. Deze berekening gebruikt de huidige tellingen.",
        "tense_quotes_note": "Wordt de drempel ook buiten herkende citaten gehaald? Als de grenzen onduidelijk zijn en de mogelijke tellingen verschillende antwoorden geven, blijft de vraag open. De vergelijking is niet beschikbaar als gegevens ontbreken of de regel dit niet toelaat.",
        "tense_switch_note": "Er is een wisseling als de overheersende tijd in opeenvolgende alinea’s van hetzelfde hoofdstuk van heden naar verleden gaat of omgekeerd. Een scènescheiding, blokcitaat of ander tussenliggend blok onderbreekt de directe link. De wisseling kan wel meetellen. De vergelijking begint bij elk hoofdstuk opnieuw.",
        "tense_priority_title": "Welke passages krijgen een markering?",
        "tense_decision_note": "Met “{kept}” leg je een bewuste keuze vast en met “{changed}” een bewerking die je zelf hebt gedaan. Beide beslissingen laten het manuscript ongemoeid. Met “{later}” blijft de passage openstaan.",
        "sentence_bins": "De vier groepen lopen tot en met {short}, van {medium_start} tot {medium}, van {long_start} tot {long} en boven {long} woorden per zin.",
        "sticky_share": "Het overzicht geeft het aandeel herkende zinnen dat bij het filter past. Bij één zin staat het aandeel functiewoorden in die zin.",
        "sticky_example": "Vijf van de acht woorden is 62,5%. Ook een eenvoudige zin kan dus gemarkeerd zijn. Lees de alinea en kijk of de gedachtegang en de verwijzingen duidelijk zijn.",
        "showing": "De aantallen zijn omgerekend naar 1.000 woorden, zodat je hoofdstukken van verschillende lengtes kunt vergelijken. Lees de passage om te zien wat het gemarkeerde woord daar doet.",
        "motifs": "Een projectmotief telt treffers van een opgeslagen zoekpatroon. De zoekfunctie voor herhalingen zoekt terugkerende woordreeksen. Lees de passages om te zien of «bij het raam» als motief werkt, de plaats aangeeft of onbedoeld terugkomt.",
        "characters": "Voer namen of naampatronen in het project in. Als een naam een paar hoofdstukken wegvalt, kijk dan of de figuur via voornaamwoorden nog aanwezig is.",
        "style": "Vergelijk een hoofdstuk met de kenmerkende waarden van meetbare hoofdstukken uit hetzelfde manuscript. Begin bij de ruwe waarde en de hoeveelheid tekst. Een briefhoofdstuk kan bewust anders klinken.",
        "style_support": "Elke meting vereist minstens {min_chapters} meetbare hoofdstukken. Bij gelijke waarden ontbreekt de spreiding die nodig is voor de vergelijking.",
        "matrix": "Elke rij vat één hoofdstuk samen. Een streepje geeft aan dat een vergelijkingswaarde ontbreekt. Open een gemarkeerde passage en kijk welk effect het patroon in het hoofdstuk heeft.",
        "revisions": "De vergelijking meet de bevestigde tekst, het huidige bestand en het concept met dezelfde instellingen. Daalt het gemiddelde van 12 naar 8, dan is het verschil −4 woorden per zin. Lees de wijzigingen om te zien of lange zinnen zijn geschrapt of korte zinnen zijn toegevoegd. Gaten in de bewaarde geschiedenis wijzen op ontbrekende vergelijkbare metingen.",
        "methods": "Formules, referentiegroepen en statistische grenzen",
    },
}

_STYLE = """
body { margin: 0; background: var(--bg); color: var(--fg); font: var(--text-body)/var(--line-body) var(--font); }
main { max-inline-size: 70ch; margin-inline: auto; padding: var(--space-5); overflow-wrap: anywhere; }
header, section, footer { margin-block: 0 var(--section-gap); }
section { padding: var(--panel-padding); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); }
h1, h2 { margin-block: 0 var(--space-3); line-height: var(--line-tight); }
h1 { font: var(--weight-bold) var(--text-display)/var(--line-tight) var(--font-title); }
h2 { font-size: var(--text-heading); }
p { margin-block: 0 var(--space-3); }
a { color: var(--accent); text-underline-offset: 0.15em; }
a:hover { color: var(--accent-hover); }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
nav ul { display: flex; flex-wrap: wrap; gap: var(--space-2) var(--space-4); list-style: none; padding: 0; }
nav a, .topics { display: inline-block; padding-block: var(--space-1); }
.section-title { display: flex; flex-wrap: wrap; align-items: baseline; gap: var(--space-1) var(--space-3); margin-block-end: var(--space-3); }
.section-title h2 { margin: 0; flex: auto; }
.topics { font-size: var(--text-small); }
dl { margin-block: var(--space-3) 0; }
dl > div { border-block-start: 1px solid var(--line); padding-block: var(--space-3); }
dl > div:last-child { padding-block-end: 0; }
dt { font-weight: var(--weight-bold); }
dd { margin: 0; }
section > :last-child, dd > :last-child { margin-block-end: 0; }
[id] { scroll-margin-block-start: var(--space-4); }
section:target, dl > div:target, dl > div:has([id]:target) { border-color: var(--accent); }
"""


def rule_labels(labels: Mapping[str, str], resolved: ResolvedLanguage) -> Mapping[str, str]:
    """Explain the active rule in the interface language without exporting its expression."""
    if not resolved.custom_cues:
        return labels
    result = dict(labels)
    for layer, field, help_key in (
        ("passive", "passive_regex", "help_passive"), ("filter", "filter_verbs_regex", "help_perception"),
        ("sensory", "sensory_regex", "help_sensory"), ("nominal", "nominal_regex", "help_nominal"),
    ):
        if field in resolved.custom_cues:
            enabled = bool(getattr(resolved, field))
            result["evidence_reason_" + layer] = labels["evidence_reason_custom" if enabled else "evidence_reason_disabled"]
            result["layer_hint_" + layer] = labels["evidence_hint_custom" if enabled else "evidence_hint_disabled"]
            result[help_key] = result["evidence_reason_" + layer]
            if not enabled:
                result["evidence_review_" + layer] = ""
    if "first_person_starters" in resolved.custom_cues:
        result["feat_ich_start"] = labels["starter_custom_title"]
        result["help_first_start"] = labels[
            "starter_custom_help" if resolved.first_person_starters else "evidence_reason_disabled"
        ]
    return result


def _placeholders(language: str, config: CorpusConfig, min_chapters: int) -> dict[str, dict[str, str | int]]:
    return {
        "sentence_bins": {
            "short": config.short_sentence_max,
            "medium_start": config.short_sentence_max + 1,
            "medium": config.medium_sentence_max,
            "long_start": config.medium_sentence_max + 1,
            "long": config.long_sentence_max,
        },
        "pac_sticky_rule": {
            "min_words": config.sticky_min_words,
            "min_pct": pct(config.sticky_glue_pct, language, 0, precise=config.sticky_glue_pct % 1 != 0),
        },
        "dlg_short_turns": {"max_words": config.short_turn_max_words},
        "help_dlg_short_turns": {"max_words": config.short_turn_max_words},
        "dlg_long_turns": {"min_words": config.long_turn_min_words},
        "help_dlg_long_turns": {"min_words": config.long_turn_min_words},
        "help_pacing_hook": {"max_words": config.hook_short_sentence},
        "help_pacing_monotony": {"min_run": config.monotony_min_run},
        "style_support": {"min_chapters": min_chapters},
        "help_heatmap": {"min_words": MIN_COMPARABLE_WORDS, "min_sentences": MIN_COMPARABLE_SENTENCES},
        "scene_support": {"min_tokens": MIN_TOKENS_LD},
        "vocabulary_availability": {"min_tokens": MIN_TOKENS_LD, "window": DEFAULT_MATTR_WINDOW},
    }


def _metric_section(section: Section, labels: Mapping[str, str]) -> str:
    paragraphs = [f"<p>{labels[key]}</p>" for key in section.notes]
    entries = []
    for entry in section.entries:
        panel_id = f' id="{entry.key}"' if entry.key in _PANEL_ENTRIES else ""
        aliases = "".join(f'<span id="measure-{alias}"></span>' for alias in _ENTRY_ALIASES.get(entry.key, ()))
        review = f"<p>{labels[entry.review]}</p>" if entry.review and labels[entry.review] else ""
        title = entry.title if entry.title in _INVARIANT_TITLES else labels[entry.title]
        entries.append(
            f'<div id="measure-{entry.key}"><dt{panel_id}>{aliases}{title}</dt>'
            f"<dd><p>{labels[entry.explanation]}</p>{review}</dd></div>"
        )
    if entries:
        paragraphs.append("<dl>\n" + "\n".join(entries) + "\n</dl>")
    return (
        f'<section id="{section.key}" aria-labelledby="heading-{section.key}" tabindex="-1">\n'
        f'<div class="section-title"><h2 id="heading-{section.key}">{labels[section.title]}</h2>'
        f'<a class="topics" href="#topics">{labels["topics"]}</a></div>\n'
        + "\n".join(paragraphs) + "\n</section>"
    )


def _render(language: str, config: CorpusConfig | None = None, min_chapters: int = DEFAULT_MIN_CHAPTERS) -> str:
    interface = LANGUAGE_PROFILES[language].labels
    if config is not None:
        interface = rule_labels(interface, resolve_language(config))
    raw_labels = {**interface, **_NOTES[language]}
    raw_labels["tense_decision_note"] = raw_labels["tense_decision_note"].format(
        kept=raw_labels["triage_kept"], changed=raw_labels["triage_changed"], later=raw_labels["triage_later"],
    )
    for key, fields in _placeholders(language, config or CorpusConfig(), min_chapters).items():
        raw_labels[key] = raw_labels[key].format(**fields)
    labels = {key: escape(text) for key, text in raw_labels.items()}
    title = labels["title"]
    navigation = "\n".join(
        f'<li><a href="#{section.key}">{labels[section.title]}</a></li>' for section in _SECTIONS
    )
    sections = "\n".join(_metric_section(section, labels) for section in _SECTIONS)
    foundation = Path(__file__).with_name("assets").joinpath("design-tokens.css").read_text(encoding="utf-8")
    canonical = docs_url(f"{METRIC_REFERENCE_PATH}{language}.html")
    methods = docs_url("METHODS.md")
    return f"""<!doctype html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,follow">
<meta name="description" content="{title}. {labels['defaults']}">
<link rel="canonical" href="{canonical}">
<title>{title}</title>
<style>
{foundation}{_STYLE}</style>
</head>
<body>
<main>
<header>
<h1>{title}</h1>
<p>{labels["metric_reference_project_limits" if config is not None else "defaults"]}</p>
<nav id="topics" tabindex="-1" aria-label="{labels['topics']}">
<ul>
{navigation}
</ul>
</nav>
</header>
{sections}
<footer><a href="{methods}" hreflang="en">{labels["methods"]}</a></footer>
</main>
</body>
</html>
"""


@lru_cache(maxsize=len(_NOTES))
def _render_defaults(language: str) -> str:
    return _render(language)


def metric_reference_document(
    language: str, config: CorpusConfig | None = None, *, min_chapters: int = DEFAULT_MIN_CHAPTERS,
) -> str:
    """Render the metric reference in a supported UI locale, defaulting to English."""
    locale = language.strip().lower()
    locale = locale if locale in _NOTES else "en"
    return _render_defaults(locale) if config is None else _render(locale, config, min_chapters)
