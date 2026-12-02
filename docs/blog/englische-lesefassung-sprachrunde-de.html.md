# Welches Lixity-Feature wann? Ein Werkzeugrundgang an einer englischen Lesefassung

Lixity · Veröffentlicht am 2. Dezember 2026 · 8 Minuten

In einem Durchgang sind 14 Stellen in 13 Kapiteln einer englischen Lesefassung überarbeitet worden. Die Beobachtungen kamen aus drei unabhängigen Lesedurchgängen; Lixity übernimmt die zweite Hälfte der Arbeit: eine Irritation an eine bestimmte Stelle binden, prüfen, was gezählt wurde, und eine Entscheidung speichern. Dieser Artikel zeigt an dem echten Durchgang, welches Feature wann hilft – und was es nicht leisten kann.

Das Beispiel ist *I Never Really Get Angry*. Die deutsche Fassung liegt daneben, aber der erste Blick gilt immer dem Englischen. Das Sprachprofil der Analyse ist explizit `en`, nicht automatisch erraten. Das Projekt bleibt lokal; Lixity schickt keinen Manuskripttext an einen Dienst.

## Die Werkzeuge im Überblick

| Frage beim Lesen | Feature | Nutzen im Durchgang |
| --- | --- | --- |
| Was genau hat mich hier gestört? | Markierung und Passage öffnen | Die Beobachtung bleibt an Textstelle, Kapitel und Version hängen. |
| Was wurde eigentlich gezählt? | Messwerte mit Textbelegen | Die Zahl wird prüfbar, statt als Urteil über die Prosa zu gelten. |
| Ist diese Wiederholung Stil oder Versehen? | Motiv- und Phrasensuche | Alle Treffer in Folge lesen, bevor man glättet. |
| Warum wirkt die Stelle fremd? | Stilprofil mit markierten Wortstellen | Heuristische Hinweise ohne Qualitätsnote. |
| Wo beginnt die nächste Szene? | Szenen, Dialog, Figuren, Tempus | Struktur sichtbar machen, Grenzen der Heuristik erkennen. |
| Was habe ich entschieden? | Review-Status und Dossier | Entscheidung und Beleg bleiben auch nach einer Änderung nachvollziehbar. |

## 1. Irritation festhalten: Passage statt Eindruck

Der Auftrag für die Lesedurchgänge lautete: Halte den Augenblick fest, in dem du den Sprecher verlierst, zeitlich falsch abbiegst oder ein unfreiwilliges Bild vor dir siehst. Erst danach im Deutschen nachschlagen. Eine Irritation darf stehen bleiben, wenn sie zu Matthias gehört.

In Lixity wird ein solcher Moment nicht als Kommentar neben dem Text notiert, sondern an einer Passage geöffnet. Das ist der erste Produktvorteil: Der Hinweis hat eine Adresse. Ein Satz ist im Kapitel verankert, und die Ansicht zeigt ihn im Zusammenhang mit den Absätzen davor und danach.

Nach dem Training zum Beispiel schien im alten Englisch die Dose zu schwitzen, statt Matthias. Die überarbeitete Stelle lautet nun: “Sitting there sweating on the kerb outside the box, drinking warm beer from a can. That’s part of the memory too.” Der nächste Satz “Does that count as a date?” bekommt dadurch sein Gewicht zurück. Man musste nicht raten, welcher Satz gemeint war. Die Markierung führte direkt dorthin.

Bei der Therapeutensuche war die zeitliche Einordnung ähnlich: “That consultation years ago was in a lovely old building.” Zwei Wörter holen die Erinnerung zurück; die gegenwärtige Suche bleibt offen. Wieder ist die Frage nicht „Ist dieser Satz gut?“, sondern „Welche Zeit meint dieser Satz?“ – eine Frage, die man an der Passage beantwortet.

## 2. Messwerte prüfen: Was zählt Lixity wirklich?

Wenn eine Stelle auffällt, ist der nächste Schritt nicht, sie sofort zu ändern. In der Analyseübersicht und in den Details zur Passage siehst du, welche Wörter oder Sätze in eine Zählung eingegangen sind. Ein markierter Satz zeigt seine Wortzahl, den Abschnittsvergleich und den Text, auf dem der Wert beruht.

Der Nutzen ist nicht ein höherer Wert oder ein „besser/schlechter“. Er ist die Prüfbarkeit. Lixity kann sagen: Hier wurden drei Wörter in einem Satz gezählt, der Abschnitt liegt unter dem Kapitelmedian. Ob das zur Szene passt, entscheidest du beim Lesen. Genau diese Trennung ist in der [Anleitung zum Interpretieren der Ergebnisse](../guides/interpretation.html) beschrieben.

Im Beispiel war weniger der Zahlenwert als die markierte Wortstelle ergiebig. Das zeigt der nächste Schritt besonders deutlich.

## 3. Motiv- und Phrasensuche: Wiederholung erhalten

In *Got the numbers mixed up* zählt Lixity 22-mal just. Fünf Treffer stehen am Schluss dicht beieinander: “If it weren’t for that word just. Just a little better, just a little more normal, just run a little faster.”

Eine einfache Regel „Wiederholungen streichen“ hätte hier das Gegenteil bewirkt. Matthias entlastet sich mit dem Wort und treibt sich zugleich damit an. Im Deutschen macht das fünfmalige „nur“ genau diese Bewegung. Die **Motiv- und Phrasensuche** liefert nicht das Urteil, sondern die Folge der Treffer. Man liest sie in Reihenfolge und erkennt die Funktion.

Das Feature findet Motive über Regex-Muster, wiederholte Wortfolgen und nahe beieinander liegende Echos. Für eigene Projekte lässt sich derselbe Schritt auf der Kommandozeile wiederholen:

```
lixity motifs manuscript.md --motif 'just=\bjust\b' --language en --json
```

**Warum dieses Feature und nicht Korrekturlesen?** Weil die Frage lautet: „Was macht dieses Wort hier?“, nicht „Wie oft kommt es vor?“. Die Zahl ist der Zugang; die Leseentscheidung bleibt bei dir.

## 4. Stilprofil: Hinweise sehen, ohne Qualitätsnote

Auf dem Rückweg in die Raucherecke stand dreimal felt in einem Absatz. Für das deutsche „was mir vertrauter schien“ steht jetzt “what seemed more familiar”. Matthias’ Unsicherheit bleibt hörbar, ohne dass der Satz auf eine Kennzahl reduziert wird.

Bei Iris zählt Lixity sogar das sense in common sense als Wahrnehmungssignal. Eine Korrektur nach Kennzahl hätte die Pointe beschädigt: Matthias erklärt gerade, wie er sich seine Angst als Vernunft verkauft.

Das **Stilprofil** arbeitet mit markierten Wortstellen und sprachspezifischen Heuristiken. Es ist absichtlich als Hinweis gebaut: Es zeigt, welche lexikalischen Signale im Text liegen, nicht ob ein Satz literarisch gelungen ist. Die Grenzen und Formeln stehen in den [Metriken und Methoden](../guides/metrics/de.html). Wer die Werte missversteht, liest eine Warnung als Bewertung – davor schützt die Kombination aus sichtbaren Belegen und klarer Sprache.

## 5. Dramaturgie: Szenen, Dialog, Figuren und Tempus

Ohne ausdrückliche Szenentrenner behandelt Lixity die 26 Kapitel einschließlich Einleitung als 26 Szenen und schlägt innerhalb der Kapitel mögliche Einschnitte vor. Das plötzlich aufflammende Putzlicht im Club findet die Heuristik. Der Sprung zu “I woke up early in the afternoon. The sofa was empty beside me” bekommt keinen eigenen Hinweis. Für die Leserin ist gerade das leere Sofa der stärkere Schnitt.

Das ist kein Fehler im Text, sondern eine Information über das Werkzeug: **Szenenerkennung** folgt erkennbaren Markern und Kohäsionsänderungen. Was dramaturgisch zählt, muss der Mensch entscheiden. Der Wert liegt darin, dass beide Sichtweisen nebeneinanderstehen.

Ähnlich beim Pflanzenangebot: Durch das eingefügte I say steigt Lixitys Dialogzählung im Kapitel von 40 auf 41, obwohl Matthias genau dasselbe Angebot macht. Das **Dialogwerkzeug** zählt erkennbare Redeanteile; es erkennt nicht automatisch, wer spricht, wenn die Markierung fehlt. Genau deshalb ist die neue Sprecherangabe eine inhaltliche Entscheidung mit sichtbarer Wirkung auf die Zahl.

Für die Prüfung stehen außerdem **Charaktere** und **Tempus** bereit. In der installierten App war die wortmusterbasierte Auswertung verfügbar; ein Grammatikmodell wäre ein bewusster, zusätzlicher Schritt. Alle diese Werkzeuge liefern Anhaltspunkte. Keines ersetzt die Lektüre.

```
lixity scenes manuscript.md --language en --json
lixity dialogue manuscript.md --language en --json
lixity characters manuscript.md --name 'Matthias|Iris' --language en --json
```

**Warum diese Kombination?** Weil ein Szenenschnitt, ein Sprecherwechsel und ein Tempuswechsel drei verschiedene Fragen sind. Wer sie in einem Wert vermischt, verliert die Adresse im Text. Wer sie getrennt prüft, kann notwendige Irritationen stehen lassen und unbeabsichtigte korrigieren.

## 6. Ergebnis sichern: Review und Dossier

In diesem Durchgang sind alle 37 deutsch-englischen Textzuordnungen in Lixity aktuell. Das Sprachstildossier enthält den geprüften Stand. Der Vorteil ist nicht nur, dass die Datei gespeichert ist, sondern dass die Entscheidungen mit dem Text verbunden bleiben.

Wer eine Markierung als *behalten*, *geändert* oder *später* erfasst, kann später nachvollziehen, warum eine Stelle so geblieben ist. Ändert sich der Text oder die Konfiguration, wird die alte Entscheidung als veraltet erkennbar, statt still weitergeltend zu sein. Dasselbe Prinzip gilt im Recherchebereich: Ein Dossier oder Claim trägt die Version, auf die er sich bezieht.

Zum Abschluss bleibt die eigentliche Lesefrage: Wann hörst du Matthias schon an seiner Ausrede an, was mit ihm los ist – und wann überrascht er dich noch? Lixity beantwortet sie nicht. Es sorgt dafür, dass du sie an den richtigen Stellen stellst.

## Was du für eigene Projekte mitnimmst

Der Durchgang ist kein Sonderfall. Die Reihenfolge lässt sich auf jedes Manuskript übertragen:

1. Erst die Passage lesen, dann die Markierung öffnen.

2. Prüfen, was gezählt wurde, bevor ein Wert als Urteil gilt.

3. Wiederholungen in ihrer Folge lesen, statt sie zu glätten.

4. Stilhinweise als Fragen behandeln, nicht als Bewertung.

5. Szenen-, Dialog- und Tempushinweise nebeneinanderlegen und die Grenze der Heuristik akzeptieren.

6. Entscheidungen im Projekt speichern, damit sie nach einer Änderung auffindbar bleiben.

Der Ausgangspunkt dafür ist dieselbe wie im [Artikel zum Prüfen eines Romankapitels](romankapitel-pruefen-de.html): Erst die Stelle im Absatz lesen, dann entscheiden. Eine Markierung ist ein Grund zum Hinschauen, kein Urteil über Prosa.
