# Manuskriptanalyse für Romane: vier Werkzeuge im Textvergleich

Wähle das Werkzeug nach der Frage, die du mit deinem Manuskript beantworten möchtest. Teste dafür dieselbe Textstelle und prüfe, ob du vom Ergebnis zurück zu den konkreten Wörtern gelangst.

**Kurzantwort:** Prüfe in jedem Werkzeug dieselbe Wiederholung und öffne ihre Fundstellen. Lixity verbindet solche Textbelege mit dem Vergleich von Kapiteln und gespeicherten Fassungen.

[Read the English guide](manuscript-analysis-tools.html)

Wenn du eine Alternative zur Stilanalyse in Papyrus Autor suchst, probiere zuerst den [deutschen Ausschnitt aus *Effi Briest*](../sandbox/index.html?lang=de&preset=effi-briest). Öffne die markierte Stelle und entscheide, ob die Satzlänge zur Szene passt. Für die Übung unten gibt es einen englischen Absatz als gemeinsame Vorlage.

<a id="same-passage"></a>

## Dieselbe Textstelle in vier Werkzeugen ausprobieren

Wir haben die Übung mit Lixity und novelWriter durchgeführt. Die Schritte für ProWritingAid und AutoCrit stammen aus der jeweiligen Dokumentation. Die Tabelle zu den verfügbaren Ausgaben beruht auf einer separaten Sichtung der Anbieterangaben.

Öffne den [englischen Szenenentwurf](../sandbox/index.html?lang=en&preset=rough-draft-en) und verwende in jedem Werkzeug denselben Absatz. Suche nach `hall`. Prüfe, ob du alle drei Fundstellen im Zusammenhang öffnen kannst und welche Rolle die Wiederholung für die räumliche Orientierung spielt.

- **Lixity** Wähle im Browser den Szenenentwurf und dann **hall ×3** für die drei Fundstellen. Öffne im [Warehouse-4-Kapitelvergleich](first-look-de.html#vergleichen) die gezählten Sätze. Die Browser-Übung verwendet einfachere Regeln als der Manuskript-Arbeitsraum. [Übung öffnen](../sandbox/index.html?lang=en&preset=rough-draft-en)

- **ProWritingAid** Öffne den Echoes-Bericht unter Repeats und prüfe markierte Stellen. Einstellungen zu Abstand, Wortgruppenlänge und Häufigkeit beeinflussen die Markierungen. [Dokumentierter Ablauf](https://help.prowritingaid.com/article/296-getting-started-with-prowritingaid)

- **AutoCrit** Öffne Repeated Words und prüfe nahe beieinanderliegende Treffer. Word Frequency beantwortet die separate Frage, wie oft ein Wort im gesamten Manuskript vorkommt. [Dokumentierter Ablauf](https://help.autocrit.com/en/articles/4052492-repeated-words)

- **novelWriter** Suche im Editor oder im Projekt nach dem konkreten Wort und öffne einen Treffer im Kontext. Damit findest du Vorkommen des eingegebenen Wortes. [Dokumentierter Ablauf](https://novelwriter.io/docs/user_interface/main_window.html#project-search)

Am 30. November 2026 fand die Lixity-Sandbox **hall** dreimal automatisch. Die Projektsuche von novelWriter 2026.3 fand dieselben drei ganzen Wörter nach Eingabe des Suchbegriffs. Der erste Treffer öffnete und markierte das Wort im Editor. Im gemeinfreien [Austen-Ausschnitt](../sandbox/index.html?lang=en&preset=pride-prejudice) lieferten beide Werkzeuge außerdem drei Treffer für **want**. Die beiden Läufe bestätigen die genannten Fundstellen. Vergleichbare Bearbeitungszeiten liegen nicht vor. [Methoden](https://github.com/mfahsold/lixity/blob/main/docs/METHODS.md) · [Grenzen der Messung](https://github.com/mfahsold/lixity/blob/main/docs/STABILITY.md)

![Drei markierte Vorkommen von hall in der Lixity-Sandbox](../assets/comparison/lixity-hall-matches.png)

*Die Sandbox zeigt die Wiederholung im Szenentext.*

![Drei Vorkommen von hall in der novelWriter-Projektsuche](../assets/comparison/novelwriter-search.png)

*Die Projektsuche von novelWriter zeigt jede Fundstelle mit ihrem Umfeld.*

<a id="opensource"></a>

## Open-Source-Werkzeuge für ein Buchprojekt

- **Lixity** verbindet den Markdown-Editor, die Manuskriptanalyse und Recherche-Dossiers in einem lokalen Projekt. Schreibe eine Szene, vergleiche Satzlängen oder Fassungen, öffne den Originalbeleg zu einer Textstelle und exportiere ein PDF oder eine Lesewebsite. [Am Manuskriptbeispiel ausprobieren](#beispiel)

- **novelWriter** eignet sich für Entwürfe aus vielen einzelnen Szenen- und Kapiteldateien. Stelle daraus ein Manuskript zusammen und exportiere es etwa als DOCX oder Markdown. [Export in novelWriter](https://novelwriter.io/docs/user_interface/manuscript.html)

- **Zotero und LibreOffice Writer** eignen sich für ein Sachbuch mit dynamischen Zitaten und Literaturverzeichnis oder für eine DOCX-Abgabe. Lixity verknüpft Recherchebelege mit Textstellen und exportiert Lesefassungen als PDF oder Website. Für DOCX und EPUB brauchst du ein separates Exportwerkzeug. [Zotero in LibreOffice](https://www.zotero.org/support/word_processor_integration)

<a id="vergleichstabelle"></a>

## Aufgaben, Lizenz und Einsatz im Direktvergleich

Lizenz-, Preis- und Funktionsangaben wurden anhand der öffentlichen Herstellerseiten geprüft (Stand Dezember 2026; aktuelle Aktionspreise oder regionale Steuern bitte direkt beim Anbieter prüfen).

| Werkzeug | Offline / lokal | Kapitel-gegen-Manuskript-Abweichung | Quellen- & Beleg-Dossiers | Lizenz & Preis (Stand Dez. 2026) | Zusammenspiel mit Lixity |
| --- | --- | --- | --- | --- | --- |
| **Lixity** | Ja (Analyse, Projektstand und PDF-/Web-Exporte laufen lokal; optionaler Sprachdienst nur bei Einrichtung) | Ja (selbstkalibrierender Kapitelkorridor + Fassungsvergleich mit Sprung zur Textstelle) | Ja (gespeicherte Quellenstände, Aussagen, Entscheidungen und Dossier-PDFs) | Open Source (`AGPL-3.0-or-later`), kostenlos für Schreiben, Recherche und Selfpublishing; kommerzielle Lizenz verfügbar | Direkter lokaler Überarbeitungs- und Recherche-Arbeitsraum oder Ergänzung per Markdown-/`.docx`-Import. |
| **[Papyrus](https://papyrus.de/pricing)** (Version 12, früher Papyrus Autor) | Lokale Desktop-App (Windows, macOS; gelegentliche Online-Lizenzprüfung) | Stil- und Lesbarkeitsanalyse sowie Kapitelstatistik im Vergleich zum Dokumentdurchschnitt | Organizer, Figurenblätter und Denkbrett (kein versioniertes Quellenarchiv) | Einmalkauf ohne Abo: 349 € Vollversion (bis 3 Geräte), 279 € Education, 149 € Upgrade; kostenlose Testversion | Für Schreiben und Duden-Korrektorat in Papyrus bleiben; Kapitel bei Bedarf für Kapitelkorridore oder Quellen-Dossiers in Lixity prüfen. |
| **[ProWritingAid](https://prowritingaid.com/pricing)** | Nein (Cloud-Analyse erfordert Internetverbindung) | Über 25 Grammatik-, Stil- und Echo-Berichte; optionale KI-Kapitelkritiken | Nein (Fokus auf Satzkorrektur und Stilberichte) | Kostenlose Basisstufe. Euro-Preisliste: Premium 30 €/Monat, 120 €/Jahr oder einmalig 399 €. Premium Pro 36 €/Monat, 144 €/Jahr oder einmalig 699 €. | Stark für englische Grammatik und Satzumformulierungen; Lixity ergänzt lokale Kapitelvergleiche und gespeicherte Belege. |
| **[AutoCrit](https://www.autocrit.com/pricing/)** | Nein (Web-Plattform erfordert Internetverbindung) | Über 25 Belletristik-Berichte (Wiederholungen, Tempo, Dialog) + Genre-Vergleiche | Digitale Pinnwände und Planungskarten (kein versioniertes Quellenarchiv) | Kostenlose Basisstufe (ausgewählte Prüfungen); Pro 30 US-$/Monat oder 180 US-$/Jahr (15 US-$/Monat bei Jahreszahlung) | Fokus auf englische Genre-Benchmarks und Workshops; Lixity übernimmt Offline-Analyse auf Deutsch/Mehrsprachig und Quellenbelege. |
| **[novelWriter](https://novelwriter.io/)** | Ja (lokale Klartext-/Markdown-Dateien unter Linux, macOS, Windows) | Projektsuche, Wortzahlen und Gliederungsstatistik (keine statistische Stilabweichung) | Strukturierte Figuren-, Plot- und Weltnotizen mit Querverweisen | Kostenlos und Open Source (`GPL-3.0`); freiwillige Spenden | Szenen in novelWriter schreiben und als DOCX/Markdown zusammenstellen; Kopie in Lixity für Stilkorridor und Fassungsvergleich öffnen. |

<a id="aufgaben"></a>

## Welches Werkzeug passt zu welcher Aufgabe?

| Aufgabe | Werkzeug | Was du testen kannst |
| --- | --- | --- |
| Stilhinweise im Romanentwurf prüfen | [Papyrus Autor](https://papyrus.de/features/style-analysis) | Öffne eine markierte Wortwiederholung und prüfe, ob sie im Absatz beabsichtigt ist. |
| Szenen verschieben und einen Entwurf exportieren | [Scrivener](https://www.literatureandlatte.com/scrivener/overview) | Ordne zwei Szenen neu und kontrolliere ihre Reihenfolge im exportierten Dokument. |
| Verwendungen eines Wortes in einer Textsammlung untersuchen | [AntConc](https://www.laurenceanthony.net/software/antconc/) | Rufe die Treffer im Satzumfeld auf und vergleiche die Verwendung in mehreren Texten. |
| Ein Manuskript schreiben, analysieren und mit Recherchebelegen verbinden | [Lixity](#opensource) | Öffne die Satzlängen zweier Kapitel und lies die Textstellen hinter den Werten. Rufe bei einem Recherchebezug die gespeicherte Quellenfassung auf. |

<a id="beispiel"></a>

## Eine konkrete Textstelle prüfen

![Die Satzlängenkarte zählt vier Wörter in ‚Ein Brett gab nach.‘](../screenshots/dashboard-measurement-focus-de.png)

*In *Die Kiste an Schuppen 4* beginnt das zweite Kapitel mit einem Satz aus vier Wörtern.*

Auf die ausführliche Hafenbeschreibung folgen zwei knappe Sätze. „Ein Brett gab nach. Mara fuhr herum.“ Im [Rundgang zum Kapitelvergleich](first-look-de.html#vergleichen) stehen die Schritte zur Kapitelmatrix und zur Zählung im Absatz. Beim Lesen lässt sich prüfen, ob der kürzere Rhythmus zur Handlung passt.

Im installierten Projekt kannst du danach im Editor weiterschreiben und die Fassung mit dem gespeicherten Entwurf vergleichen. Wer in Scrivener entwirft, bleibt dort: Kapitel exportieren und in Lixity Fassungen vergleichen, statt den Entwurf umzuziehen. Mit einem Absatz und einfacheren Regeln geht das auch [direkt im Browser](../sandbox/index.html?lang=de). Der [Recherche- und PDF-Leitfaden auf Englisch](research-pdf.html) zeigt, wie du Quellenbelege festhältst und ein Dossier exportierst.

[Manuskriptbeispiel ohne Installation öffnen](../demo/de/report.html)

<a id="lokal"></a>

## Welche Daten bleiben lokal?

Die installierte Anwendung analysiert das Manuskript, speichert den Projektstand und erzeugt PDFs auf deinem Gerät. Ein optional eingerichteter Sprachdienst erhält den Text der angeforderten Vertonung. Für gemeinsame Kommentare und gleichzeitiges Schreiben brauchst du einen dafür vorgesehenen Editor. Beim Schlusslektorat helfen dir Stilhinweise und Messwerte, Stellen für die eigene Prüfung auszuwählen.

[Installation und aktuelle Download-Optionen](installation-de.html)

<a id="faq"></a>

## Häufige Fragen

**Kann ich das neben Scrivener oder novelWriter nutzen?**

Ja. Exportiere eine Kapitelkopie und prüfe darin Textmuster oder vergleiche sie mit einer früheren Fassung.

**Muss ich Lixity für die Übung installieren?**

Die Browser-Übung funktioniert ohne Installation. Der lokale Arbeitsraum verarbeitet ganze Manuskripte und gespeicherte Fassungen.

**Wird jede Wiederholung als Fehler gewertet?**

Die Fundstellen zeigen dir, wo die Wörter stehen. Ob eine Wiederholung Tempo, Orientierung oder Stimme stärkt, entscheidest du im Zusammenhang.

[Alle Anleitungen](../index-de.html#guides) [Artikel](../blog/index.html) [Quellcode](https://github.com/mfahsold/lixity) [Lizenz](https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md) [Website-Messung](../index-de.html#website-measurement) [Impressum](../index-de.html#impressum)
