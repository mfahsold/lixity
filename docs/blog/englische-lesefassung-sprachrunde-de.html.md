# 14 Stellen in 13 Kapiteln: Eine englische Lesefassung mit Lixity prüfen

Von [Matthias Fahsold](https://github.com/mfahsold) · Veröffentlicht am 2. Dezember 2026 · 8 Minuten

In kürzester Zeit ist eine vollständige englische Lesefassung meines Romans *I Never Really Get Angry* (*„Eigentlich werde ich nie wütend“*) entstanden, und ihre Sprachqualität hat mich selbst überrascht. Gerade weil sich das Englische schon beim ersten Durchblättern flüssig las, lag die Tücke an einer unauffälligeren Stelle: Man verstand mehrere Sätze auf Anhieb – leider ein klein wenig anders, als Matthias es im Deutschen erzählt.

Um diesen blinden Fleck aufzuspüren, habe ich das englische Manuskript auf drei unabhängige KI-Lesedurchgänge verteilt, jeweils frisch und ohne bisherigen Gesprächsverlauf. Für alle drei galt dieselbe Arbeitsregel: Lies zuerst ausschließlich den englischen Text und halte genau den Augenblick fest, in dem du den Sprecher verlierst, zeitlich falsch abbiegst oder ein unfreiwilliges Bild vor dir siehst. Schlage erst danach im Deutschen nach, und lass eine Irritation ruhig stehen, wenn sie zu Matthias gehört. Parallel dazu habe ich die Kapitelübergänge im Zusammenhang gegengelesen.

Am Ende dieser Runde waren 14 Stellen in 13 Kapiteln überarbeitet. Nach solchen Lesedurchgängen fängt die eigentliche Textarbeit erst an, und für sie habe ich Lixity gebaut: flüchtige Lesestolperer fest im Kapitel verankern, Wortmuster über die volle Strecke nachprüfen, dramaturgische Schnitte abwägen und bewusste Entscheidungen dokumentieren. Lixity läuft als lokale Open-Source-Arbeitsumgebung im Browser oder als Desktop-App vollständig offline auf dem eigenen Rechner, ergänzt um eine Kommandozeile für wiederholbare Abfragen. Kein einziger Manuskriptsatz verlässt das Gerät, und das Sprachprofil steht ausdrücklich auf `en`, weil das Programm die Analysesprache niemals stillschweigend errät.

<a id="ueberblick"></a>

## Welches Werkzeug an welcher Stelle hilft

Wer ein übersetztes oder frisch überarbeitetes Manuskript prüft, hat selten ein einziges großes Problem vor sich. Meist wechseln sich ganz unterschiedliche Lektoratsfragen ab: Stimmt der Bezug im Absatz, trägt eine Wiederholung über fünf Seiten hinweg, häufen sich Wahrnehmungsverben aus Gewohnheit, kippt das Tempus im Erzählertext? In Lixity hat jede dieser Fragen einen eigenen Ort, damit Beobachtungen überprüfbar bleiben und Heuristiken ihre Grenzen offen zeigen.

| Frage am Manuskript | Ansicht in Lixity und CLI | Konkreter Gewinn im Lektorat |
| --- | --- | --- |
| Wo kippt ein Bild, die Zeit oder der Sprecher? | **Manuskript** · **Im Text prüfen** · **Fassungen vergleichen** (`lixity diff`) | Die Beobachtung bleibt im Absatzkontext verankert, und Entwürfe lassen sich gegen den gespeicherten Stand testen. |
| Ist ein wiederkehrendes Wort Übersetzungstick oder Dramaturgie? | **Motive und Wiederholungen** (`lixity motifs`) | Alle Fundstellen erscheinen in Lesereihenfolge samt lokalen Wortechos, bevor vorschnell geglättet wird. |
| Wo schleichen sich Filterwörter ein, und wo gehört das Wort zum Witz? | **Oberflächensignale** · **Stilprofil** (`lixity profile`, `lixity style`) | Gezählte Wortstellen werden im Satz unterstrichen und am Maßstab des eigenen Buchs gespiegelt statt benotet. |
| Wie wirken Szenenschnitte, Redeanteile, Figurenpräsenz und Zeitformen? | **Szenen und Stilregister** · **Zitate und markierte Rede** · **Namensnennungen** · **Zeitformhinweise** | Strukturhinweise machen Übergänge, Sprecherwechsel und Tempusmuster sichtbar, ohne stumme Dramaturgie zu überstimmen. |
| Wie weiß ich in drei Wochen noch, warum eine Stelle so geblieben ist? | **Prüfentscheidungen** · **Dossier daneben** · **Textanker** (`lixity analysis-review`, `lixity research`) | Entscheidungen, die 37 Textzuordnungen und das Sprachstildossier bleiben versionsfest am Manuskript und melden Änderungen. |

<a id="textstellen"></a>

## Warum jede Irritation eine Adresse im Kapitel braucht

Lose Notizzettel aus einem Testlesedurchgang altern erstaunlich schnell. Sobald man am nächsten Abend ein Kapitel aufschlägt, fehlt der Takt der vorangehenden Absätze, und aus einem präzisen Stolpermoment ist ein vages Bauchgefühl geworden. In Lixitys Ansicht **Manuskript** bleibt deshalb der fortlaufende Lesetext die Hauptbühne. Beim ersten Lesen lassen sich sämtliche Analysemarkierungen ausblenden, und sobald eine Stelle zur Prüfung ansteht, öffnet man sie samt den Absätzen davor und danach. Über **Im Text prüfen** und die **Absatzdetails** zeigt Lixity auf Wunsch die unterstrichenen Wörter und Sätze, aus denen ein Messwert entsteht, und stellt sie in der **Kapitelmatrix** neben den übrigen Verlauf des Buchs.

[Video walkthrough](../videos/editorial-loop.mp4)

*21 Sekunden am fiktiven englischen Beispielprojekt The Crate at Warehouse 4 (stumm, englische Oberfläche): Eine Beobachtung wird unmittelbar unter dem ausgewählten Absatz festgehalten, während rechts die Absatzdetails, verknüpften Dossiers und Messwerte griffbereit bleiben.*

Wie entscheidend dieser unmittelbare Absatzkontext ist, zeigten in der Sprachrunde vor allem drei Passagen, die auf den ersten Blick grammatisch völlig unauffällig wirkten.

Im Kapitel *Does that count as a date?* sitzt Matthias nach dem Training verschwitzt auf dem Bordstein vor der Box und trinkt warmes Dosenbier. In der bisherigen englischen Fassung war der Bezug im Satz so verrutscht, dass für den Bruchteil einer Sekunde die Bierdose selbst dort zu sitzen und zu schwitzen schien. Überarbeitet lautet die Stelle nun: “Sitting there sweating on the kerb outside the box, drinking warm beer from a can. That’s part of the memory too.” Jetzt sitzt Matthias auf dem Bordstein. Von den anderen ist ihm vor allem das eine gemeinsame Bier in Erinnerung geblieben.

Eine ganz ähnliche Verschiebung trat in *The Spanish woman* bei der Therapeutensuche auf. Dort klang die englische Formulierung kurz so, als hätte Matthias in der Erzählgegenwart bereits einen Platz ergattert, während er sich mitten im Suchen lediglich an ein lange zurückliegendes Erstgespräch erinnert. Jetzt steht dort: “That consultation years ago was in a lovely old building.” Zwei ergänzte Wörter rücken die Zeitebene zurecht und halten die Suche in der Gegenwart offen.

Die dritte Stelle lag in *New Year’s Eve – putting it into practice*. An Silvester lacht der Nachbar, und unmittelbar im Satz darauf bietet jemand an, seine Pflanzen zu zeigen. Ohne klaren Fingerzeig las sich das im Englischen wie ein nahtloser Folgesatz des Nachbarn. In der neuen Fassung heißt es: “Give me a shout,” I say. “I can show you my plants.” Sofort hört man, wie Matthias sich einen Ruck gibt und das Gespräch übernimmt.

Wenn ich solche Eingriffe ausprobiere, öffne ich in Lixity **Schreiben → Fassungen vergleichen**. Dort lässt sich der geänderte Absatz direkt neben den gespeicherten Stand legen, während die Manuskriptdatei selbst unangetastet bleibt. Wer seine Textdateien im Editor bearbeitet, holt sich denselben Fassungsvergleich auf der Kommandozeile:

```
lixity diff before.md after.md --language en --json
```

<a id="motive"></a>

## Wiederholungen in ihrer Bewegung lesen: Motiv- und Phrasensuche

Bei einer Übersetzung geraten kleine Füll- und Abtönungswörter schnell unter Generalverdacht. Taucht ein englisches *just* oder *actually* auffällig oft auf, liegt im Lektorat der Rotstift nahe, um den Ausdruck rasch wegzuvariieren. Bevor ich solche Wörter streiche, öffne ich in Lixity **Motive und Wiederholungen**: Das Werkzeug lohnt sich immer dann, wenn ein Wort, ein Leitmotiv oder eine mehrteilige Wendung häufig wiederkehrt und sich erst über das ganze Kapitel zeigt, was diese Kette erzählerisch tut.

Das Werkzeug durchsucht das Manuskript nach hinterlegten Regex-Motiven, wiederkehrenden Wortfolgen und dicht beieinander liegenden Wortechos innerhalb desselben Absatzes. Der praktische Vorteil liegt in der geordneten Liste aller Fundstellen: Mit einem Klick auf **Zur Fundstelle** geht man die Treffer der Reihe nach im Textzusammenhang durch.

![Ausschnitt aus einer fiktiven englischen Hafenszene mit drei nacheinander hervorgehobenen Fundstellen des Worts hall über angrenzende Absätze hinweg](../assets/comparison/lixity-hall-matches.png)

*Ausschnitt aus der fiktiven englischen Browser-Übung: Drei dicht aufeinanderfolgende Treffer von „hall“ bleiben im Satzfluss markiert, damit sich ihre Bewegung vor jeder Streichung in Lesereihenfolge prüfen lässt.*

In *Got the numbers mixed up* lieferte dieser Blick den besten Grund, eine massive Häufung unangetastet zu lassen. Lixity zählt in diesem Kapitel 22-mal *just*, davon fünf Treffer eng gedrängt am Kapitelschluss. Liest man die Kette von vorn nach hinten, sieht man die Bewegung sofort: Erst redet Matthias seinen Zahlendreher mit dem Wörtchen klein, dann hört er sich plötzlich selbst beim Reden zu: “If it weren’t for that word just. Just a little better, just a little more normal, just run a little faster.” Dasselbe Wort, mit dem er sich eben noch herausgeredet hat, treibt ihn im nächsten Atemzug vor sich her – exakt wie das fünfmalige „nur“ im deutschen Original. Eine mechanische Glättung nach Trefferzahl hätte den Kipppunkt des Kapitels zerstört.

Auf der Kommandozeile lässt sich dieselbe Abfrage samt Drei-Wort-Phrasen für jedes englische Manuskript ausführen:

```
lixity motifs manuscript.md --motif 'just=\bjust\b' --phrases 3 --language en --json
```

<a id="stilprofil"></a>

## Oberflächensignale und Stilprofil: Unterstrichene Wörter statt Schulnoten

Ein zweites klassisches Übersetzungsrisiko steckt in den Wahrnehmungs- und Filterverben. Wo im Deutschen ein kurzes „wohl“, „eigentlich“ oder „schien mir“ mitschwingt, landen im Englischen rasch mehrere *felt*, *seemed* oder *sensed* im selben Absatz. Öffnet man dafür in Lixity die **Oberflächensignale** (insbesondere die Ebene **Perzeptionsfilter**) zusammen mit dem **Stilprofil**, vergleicht das Programm die Kapitel am eigenen Maßstab des Manuskripts. Wichtiger als jede Verhältniszahl je tausend Wörter ist dabei die Funktion **Gezählte Stellen unterstreichen**: Sie hebt im Absatz exakt die Wortformen hervor, die in die Messung eingeflossen sind.

![Stil-Fingerabdruck am fiktiven Beispielprojekt Warehouse 4: Selbstvergleich der sechs Kapitel bei Satzlängen, Redeanteilen, Funktionswörtern, Perzeptionsfiltern und Modalverben](../screenshots/dashboard-heatmap.png)

*Kapitel-Selbstvergleich an den sechs erfundenen Kapiteln von Warehouse 4: Spalten wie Perception filters und Words in quotes and marked speech zeigen Abweichungen vom eigenen Durchschnitt des Buchs und führen per Klick in das betreffende Kapitel.*

Wie unterschiedlich zwei identisch gezählte Signale ausfallen können, ließ sich in dieser Runde an zwei Stellen studieren. Auf dem Rückweg in die Raucherecke unterstrich Lixity dreimal *felt* innerhalb eines einzigen Absatzes. Die Häufung klang im Englischen tatsächlich schwerfällig, und für das deutsche „was mir vertrauter schien“ steht dort jetzt “what seemed more familiar”. Der Absatz atmet freier, während Matthias’ vorsichtiges Tasten hörbar bleibt.

Ganz anders lag der Fall bei Iris im Kapitel *Culture date II + III*. Weil die Heuristik bewusst auf klaren Wortmustern arbeitet, markiert sie selbst das Nomen *sense* mitten in der festen Wendung *common sense* als Wahrnehmungssignal. Wer hier den Zähler drücken wollte, würde die ganze Stelle ruinieren: Matthias legt sich in diesem Moment zurecht, wie er sich seine eigene Angst als abgeklärte Vernunft verkauft, und die Pointe hängt an diesem Begriff.

Dieses Zusammenspiel aus sichtbarem Textbeleg und dokumentierter Grenze zieht sich durch alle Stilwerkzeuge in Lixity. Wie die einzelnen Indikatoren rechnen, steht in den [deutschen Erläuterungen zu Metriken und Methoden](../guides/metrics/de.html#showing). Im Terminal liefert `lixity profile` dieselben markierten Absätze mitsamt den gezählten Wortbelegen:

```
lixity profile manuscript.md --language en --layer filter --only-notable --evidence
lixity style manuscript.md --language en --json
```

<a id="dramaturgie"></a>

## Szenen, Dialog, Figuren und Tempus: Wo die Heuristik bewusst endet

Wer einzelne Sätze schärft und Kapitelübergänge im Zusammenhang liest, will am Ende wissen, ob die größeren Proportionen tragen: Wo sitzen die spürbaren Einschnitte innerhalb langer Kapitel, wie verteilen sich Redeanteile und Figurenauftritte, und bleibt die Erzählzeit stabil? Dafür bündelt Lixity vier Strukturansichten, deren größter Nutzen oft gerade dort entsteht, wo ihre Heuristik auf eine dramatische Leseentscheidung trifft.

Ohne ausdrückliche Szenentrenner im Markdown behandelt **Szenen und Stilregister** die 26 Kapitel einschließlich Einleitung zunächst als 26 Szenen und schlägt innerhalb der Kapitel mögliche Übergänge vor, sobald sich Zeitmarker oder die lexikalische Kohäsion zwischen Folgesätzen deutlich verschieben. Als im Club plötzlich das grelle Putzlicht aufflammt, schlägt die Heuristik folgerichtig an. Beim späteren Sprung zu “I woke up early in the afternoon. The sofa was empty beside me” setzt sie dagegen keinen eigenen Hinweis, obwohl für mich beim Lesen gerade dieses leere Sofa am Nachmittag der weitaus härtere Schnitt ist. Beide Ebenen nebeneinander zu sehen schärft den Blick dafür, wo der Text einen Umbruch sprachlich ankündigt und wo er ihn lakonisch ausstellt.

Genauso transparent reagiert **Zitate und markierte Rede**. Durch das eingefügte *I say* beim Silvester-Pflanzenangebot klettert Lixitys Zählung der Redeabschnitte in diesem Kapitel von 40 auf 41, obwohl Matthias inhaltlich dasselbe vorschlägt wie zuvor. Das Werkzeug zählt erkannte Anführungszeichen und Redebegleitformeln, rät aber keine unmarkierten Sprecher hinzu. Man sieht sofort, wie eine rein erzählerische Klärung der Gesprächsübernahme die Statistik verändert.

Ergänzend habe ich die **Namensnennungen** (also Präsenz und längste Lücken wiederkehrender Figuren wie Matthias und Iris über die Kapitel hinweg) sowie die **Zeitformhinweise** gegengeprüft. In der installierten Desktop-App arbeitet die Tempusprüfung standardmäßig offline mit ihrer wortmusterbasierten Auswertung: Sie hebt Absätze hervor, in denen Vergangenheits- und Präsensformen aufeinandertreffen, ohne im Hintergrund ungefragt ein Sprachmodell nachzuladen (ein lokales Syntaxmodell lässt sich bei Bedarf gezielt zuschalten). Die Zahlen liefern verlässliche Wegweiser zu prüfenswerten Absätzen, ersetzen aber an keiner Stelle das hörende Lesen. Was die einzelnen Hinweise leisten und wo sie bewusst schweigen, erläutert der Leitfaden [Ergebnisse interpretieren](../guides/interpretation.html).

```
lixity scenes manuscript.md --language en --json
lixity dialogue manuscript.md --language en --json
lixity characters manuscript.md --name 'Matthias|Iris' --language en --json
```

<a id="dossier"></a>

## Entscheidungen festhalten: Textzuordnungen, Prüfstatus und Sprachstildossier

Wer schon einmal ein längeres Buch in zwei Sprachen oder über mehrere Lektoratsrunden betreut hat, kennt das Gedächtnisproblem: Drei Wochen später fällt einem beim Durchblättern erneut das fünffache *just* oder eine vermeintlich schiefe Zeitform ins Auge, und niemand weiß mehr sicher, ob die Stelle übersehen oder nach reiflicher Überlegung genau so belassen wurde.

Deshalb endet ein Durchgang in Lixity erst, wenn die getroffenen Entscheidungen am Projekt gesichert sind. Direkt an einer Beobachtung oder einem Tempushinweis lässt sich der Prüfstatus auf **Bewusst so gelassen**, **Von mir geändert** oder **Später prüfen** setzen. Lixity speichert diese **Prüfentscheidungen** lokal im Projektverzeichnis, sodass das eigentliche Manuskript frei von Kommentarmarkern bleibt. Sobald sich später der Absatz oder eine Analyseeinstellung ändert, stuft das Programm die alte Notiz automatisch als **Frühere Entscheidung veraltet** ein, damit kein überholtes Häkchen still weiterläuft.

Dieselbe Versionsfestigkeit gilt im Bereich **Recherche**. Öffnet man **Dossier daneben** direkt neben dem Manuskript, bleiben Quellen, Thesen, gespeicherte **Textanker** und Dossiers fest an den jeweiligen Textstand gekoppelt. Nach dieser Sprachrunde sind sämtliche 37 deutsch-englischen Textzuordnungen in Lixity auf dem aktuellen Stand, und das **Sprachstildossier** dokumentiert die geprüften Übersetzungsentscheidungen für die englische Fassung. Auch dieser Stand lässt sich jederzeit über die Kommandozeile abfragen:

```
lixity analysis-review --project ./novel --language en --json
lixity research dossier --project ./novel --format text
```

![Ansicht Recherche und Dossiers am fiktiven Beispielprojekt Warehouse 4 mit versionsnummerierten Dossiers, Verknüpfungsprüfung und der Schaltfläche Dossier alongside](../screenshots/dashboard-research-dossiers.png)

*Recherchebereich in der englischen Demo zu Warehouse 4: Jedes Dossier trägt seine Versionsnummer, meldet ausstehende Abgleiche über Comparison pending und bündelt über Review links die Prüfung sämtlicher Textverknüpfungen.*

<a id="ausblick"></a>

## Bereit für die durchgehende Lektüre

Mit den 14 überarbeiteten Stellen in 13 Kapiteln, den abgeglichenen 37 Textzuordnungen und dem aktualisierten Sprachstildossier ist für mich der Punkt erreicht, an dem die Einzelstellenarbeit ruhen darf. Ich würde die englische Lesefassung jetzt aus der Hand geben und von der ersten bis zur letzten Seite am Stück lesen lassen.

Die offene literarische Frage beantwortet kein Zählwerkzeug, weil sie sich erst über die ganze Strecke entscheidet: Wann hörst du Matthias schon an seiner Ausrede an, was eigentlich mit ihm los ist – und wann überrascht er dich noch?

Wer diese Arbeitsweise direkt im Browser an einem englischen Beispielprojekt ausprobieren möchte, findet in der schreibgeschützten Demo sechs Hafenkapitel samt verknüpftem Dossier: Man liest dort im Zusammenhang, öffnet den gezählten Textbeleg und entscheidet erst danach. Wie derselbe Dreischritt bei der Arbeit an einem einzelnen Kapitel aussieht, zeigt der Begleitartikel [Ein Romankapitel prüfen, ohne seine Stimme glattzubügeln](romankapitel-pruefen-de.html).

[Die Lixity-Demo öffnen](../demo/report.html) [Deutschsprachiger Einstieg](../guides/first-look-de.html) [Metriken und Methoden](../guides/metrics/de.html)

[Alle Leitfäden](../index-de.html#guides)[Artikel](index.html)[Quellcode](https://github.com/mfahsold/lixity)[Lizenz](https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md)[Website-Messung](../index-de.html#website-measurement)[Impressum](../index-de.html#impressum)
