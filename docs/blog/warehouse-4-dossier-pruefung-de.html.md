# Warehouse 4 im Lektorat: Manuskript und Dossier mit Lixity prüfen

Lixity · Veröffentlicht am 30. November 2026 · 6 Minuten

Eine Kiste steht am Hafentor. Ein Zeuge sieht zwei Menschen weglaufen. Mara hört einen Motor, nachdem das Licht auf dem Wasser verschwunden ist. Was lässt sich aus diesen Beobachtungen in der Handlung machen? Die folgende Prüfung verbindet Textmessung, dramaturgisches Lesen und Recherche am fiktiven Beispiel *The Crate at Warehouse 4*. Sie bespricht auch das Ende. [Belegprüfung im Film](#belegfilm) · [Zwei Fassungen des Finales vergleichen](#vorher-nachher).

## Vom Kapitelvergleich zur Textstelle

Der Lauf mit Lixity 0.9.3 und englischem Sprachprofil erfasst 1.854 Wörter, 207 Sätze und 72 Absätze. Der Median liegt bei sieben Wörtern pro Satz. Die Kapitelwerte geben unterschiedliche Leseaufgaben vor.

| Kapitel | Wörter pro Satz, Mittelwert | Dialoganteil |
| --- | --- | --- |
| 1 · The Eastern Gate | 11,94 | 0,0 % |
| 2 · The Loose Board | 5,68 | 1,7 % |
| 3 · Questions on the Quay | 8,35 | 64,6 % |
| 4 · The Customs Note | 10,82 | 0,0 % |
| 5 · The Blank Line | 9,65 | 3,6 % |
| 6 · Morning Handover | 10,14 | 11,7 % |

Wieder am Text wird der Unterschied konkret. In Zeile 22 erfasst Lixity acht Sätze mit zusammen 35 Wörtern. „A board moved. Mara turned.“ Danach kippt die Kiste, der Stiefel rutscht und Wasser dringt ein. Die kurzen Einheiten halten die Reihenfolge der Handgriffe klar. Im Verhör (Zeile 48) verteilen sich 119 Wörter auf drei Sätze. Die lange Äußerung zeigt, wie Mara vom gesehenen Licht zum gehörten Motor kommt. Ich würde den Rhythmuswechsel stehen lassen und prüfen, ob eine Zäsur zwischen Sehen und Hören die Aussage verständlicher macht.

An Zeile 116 markiert die Filterwortsuche die gezählten Stellen bei *noticed* und *felt*. Ein direkter formulierter Satz könnte das Raspen des Papiers stärker hörbar machen. Die nasse Schuhspitze bindet die Szene an Maras Körper und trägt die Nacht ins Büro. Das sind zwei gesonderte Entscheidungen am Absatz.

Die Passivsuche markiert in Kapitel vier sieben Konstruktionen. Formulierungen wie „was first opened“ und „were counted“ richten den Blick auf Vorgang und Ergebnis. Das passt zum Aktenstil. Für die Handlung bleibt trotzdem wichtig, wer die frühere Meldung korrigiert hat. Das lässt sich im Dossier und im Quellenbeleg nachlesen.

## Tempus prüfen, Rede und Erzählertext unterscheiden

Die lexikalische Prüfung hebt drei Absätze hervor (Zeilen 40, 48 und 140). Mit dem lokal installierten Grammatikmodell `en_core_web_sm` (3.8.0) und dem Geltungsbereich `narration` bleiben die ersten beiden Absätze ohne Tempusmarkierung. In beiden Fällen sitzt der auffällige Wechsel in wörtlicher Rede. Zeile 140 bleibt im Erzählertext gemischt: Auf Vergangenheitsformen folgen „She is standing there now“ und weitere Präsensformen, danach „Then she drew the book closer.“ Hier würde ich das Tempus angleichen, sofern der Wechsel keine bewusst gesetzte Vergegenwärtigung ist. Die Demo bewahrt die Stelle als Übung für die Passageprüfung.

## Spannung im Finale prüfen

Lixity erkennt sieben Einheiten. Kapitel fünf enthält einen expliziten Szenenwechsel. Seine zweite Szene hat 84 Wörter und liegt unter der Schwelle für die ausgewiesene lexikalische Vielfalt. Für Kapitel sechs zeigt das erzeugte Szenendossier 446 Wörter und 44 Sätze. Die Heuristik klassifiziert den Verlauf als „steady“ und den Schluss als Handlung. Diese Beschreibung lässt offen, was auf dem Spiel steht.

Bei der dramaturgischen Lektüre entsteht der Druck aus zwei gleichzeitigen Vorgängen. Am Tisch soll Mara eine Annahme unterschreiben, die sie nicht gesehen hat. Draußen kann der Fahrer nach dem Abzweig außer Rufweite geraten. Maras Entscheidung ist abgeschlossen, als sie ihren eigenen Bericht unterschreibt. Die Frage nach dem Fahrer bleibt offen. Diese Kombination gibt dem Kapitel einen Abschluss und der Recherche eine nächste Frage.

Der nächste Überarbeitungsschritt wäre klein: Die Gabelung früher sichtbar machen. In der vorliegenden Fassung erklärt Zeile 146 ihre Geografie in dem Moment, in dem eine schnelle Entscheidung nötig ist. Ein früher Hinweis könnte dort den erklärenden Satz verkürzen. Auch die drei „Mara …“-Anfänge in Zeile 122 verdienen einen Lautlesetest. Das Warten kann als rhythmische Wiederholung funktionieren, bevor Mara vom Warten zum Überprüfen übergeht.

<a id="belegfilm"></a>

## Was belegt der Brief über den Fahrer?

[Video walkthrough](../videos/warehouse-4-evidence.mp4)

*16 Sekunden aus dem englischen Beispielprojekt mit deutschen Untertiteln. Das erzeugte Szenendossier und das von Hand geschriebene Dossier führen zur These und ihren zwei einschränkenden Belegen.*

Öffne im [Recherchebereich der Demo](../demo/report.html#research-manager) das Dossier *The road or the weighbridge?*. Es ist als **Manuell geschrieben** gekennzeichnet. Das Dossier *Chapter: Morning Handover* öffnet dieselbe Szene aus einer anderen Perspektive. **Von Lixity aus dem Manuskript erzeugt** bezeichnet dort den Ausgangspunkt des Dossiers. So ist auch bei späteren Überarbeitungen erkennbar, wie ein Dossier begonnen hat.

Öffne anschließend den Claim *The driver may have left by the road* und seine zwei Belege. Der fiktive Privatbrief beschreibt einen Mann und ein Pferd auf der Straße. Seine Identität bleibt offen. Das fiktive Schichtprotokoll erfasst gewogene Fahrzeuge. Ein leeres Zeitfenster darin sagt nichts darüber aus, ob ein Pferd vorbeiging. Beide Belege sind deshalb als *Qualifies* verknüpft. Für die Handlung heißt das: Den Verdacht sichtbar machen und die Identität des Fahrers offenhalten. Der [Lesebegleiter](../demo/companion/index.html) zeigt die Hinweise passend zum Lesefortschritt.

<a id="vorher-nachher"></a>

## Morning Handover im Vorher-nachher-Vergleich

Die Überarbeitung setzt die beiden Vorschläge in Kapitel 6 um. Am Anfang des Kapitels führen die Spuren des Zollkarrens an der Gabelung nach links zur Waage. Die Straße zweigt rechts ab. Wenn später ein Rad auf den Gullydeckel trifft, kennt man beide Wege bereits.

Vorher, beim Geräusch“It meant the driver had reached the fork: left for the weighbridge, right for the road.” Nachher, beim Geräusch“The driver had reached the fork. If he took the road, he would soon be out of earshot.” Vorher, im Büro“She is standing there now, she has the receipt in her hand, and she looks down at the return time.” Nachher, im Büro“She was standing there with the receipt in her hand, looking down at the return time.”

| Messwert | Vorher | Nachher |
| --- | --- | --- |
| Wörter | 446 | 430 |
| Sätze | 44 | 45 |
| Wörter je Satz, Mittelwert | 10,14 | 9,56 |
| Markierte Tempusabsätze in der Erzählung | 1 | 0 |
| Dynamik der Szene, heuristisch | gleichmäßig | gleichmäßig |

Im bearbeiteten Absatz sinkt die Zahl der Präsensgruppen im Grammatiklauf von drei auf null. Beide Fassungen erhalten dieselbe Einstufung für die Szenendynamik. Ob die frühere Orientierung die Entscheidung am Ende leichter verständlich macht, ist eine Frage für das Lesen.

[Ausgangsfassung herunterladen](https://lixity.de/research/examples/harbour-manuscript.md) · [Überarbeitete Fassung herunterladen](../research/examples/warehouse-4-revised.txt)

Öffne im Offline-Beispiel **Schreiben → Fassungen → Fassungen vergleichen**. Kopiere die überarbeitete Markdown-Datei in das Feld „Entwurf zur Prüfung“. Lass die Ausgangsfassung im gespeicherten Manuskript stehen, solange du die Änderungen prüfst. Über die CLI kannst du die beiden vollständigen Dateien auch direkt vergleichen.

```
lixity diff harbour-manuscript.md warehouse-4-revised.md --language en --json
```

## Die Prüfung im Offline-Beispiel wiederholen

Öffne in der installierten App **Beispiel offline ausprobieren**. Gehe vom Kapitelvergleich zur Passage und über **Recherche → Dossiers** zum Szenendossier. Mit der CLI lässt sich dieselbe Prüfung für die unveränderte Beispielkopie wiederholen. Der Grammatiklauf setzt das lokal installierte englische Modell voraus.

```
lixity analyze --project ~/Lixity/warehouse-4 --json
lixity profile --project ~/Lixity/warehouse-4 --layer asl --evidence --json
lixity profile --project ~/Lixity/warehouse-4 --tense-model en_core_web_sm --tense-scope narration --json
lixity scenes --project ~/Lixity/warehouse-4 --json
lixity research dossier-drafts --project ~/Lixity/warehouse-4 --kind scene --json
```

Im Bereich **Dossiervorschläge** lässt sich eine Szene vor dem Anlegen prüfen. In der Beispielkopie ist das Dossier des Finales bereits gespeichert. Für einen eigenen Entwurf wählst du die passende Szene, liest die Vorschau und speicherst sie als Dossier.

Die Zahlen beziehen sich auf das englische Beispielmanuskript. Für die Überarbeitung zählen die Entscheidungen, die sich an einer konkreten Passage prüfen lassen. In diesem Fall: den kurzen Takt der Bergung beibehalten, den Tempuswechsel im Erzählertext prüfen und die Gabelung früher vorbereiten.

[Alle Anleitungen](../index-de.html#guides) [Artikel](index.html) [Quellcode](https://github.com/mfahsold/lixity) [Lizenz](https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md) [Website-Messung](../index-de.html#website-measurement) [Impressum](../index-de.html#impressum)
