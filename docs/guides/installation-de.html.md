![Lixity-Logo](../assets/mark.svg)

# Lixity auf deinem Rechner installieren

Lade die Desktop-Vorschau für dein Betriebssystem. Sie bringt alles für die eingebaute Textanalyse mit. Dein Manuskript und die Analyse bleiben auf deinem Rechner.

<a id="desktop"></a>

<a id="desktop-title"></a>

## Desktop-App herunterladen

<a id="macos"></a>

### Mac

macOS 12 oder neuer

[**Herunterladen · Mac mit Apple-Chip**Vorschau · Lixity_0.9.4_aarch64.dmg · 32,8 MiB](https://github.com/mfahsold/lixity/releases/download/desktop-preview-v0.9.4-46491657206/Lixity_0.9.4_aarch64.dmg)

[**Herunterladen · Mac mit Intel-Prozessor**Vorschau · Lixity_0.9.4_x64.dmg · 43,2 MiB](https://github.com/mfahsold/lixity/releases/download/desktop-preview-v0.9.4-46491657206/Lixity_0.9.4_x64.dmg)

[Installation auf Mac](#macos-setup)

<a id="windows"></a>

### Windows

64-Bit-Rechner mit Intel- oder AMD-Prozessor

[**Herunterladen · Windows-Installationsprogramm**Vorschau · Lixity_0.9.4_x64-setup.exe · 20,3 MiB](https://github.com/mfahsold/lixity/releases/download/desktop-preview-v0.9.4-46491657206/Lixity_0.9.4_x64-setup.exe)

[**Herunterladen · Windows MSI (Deutsch)**Vorschau · Lixity_0.9.4_x64_de-DE.msi · 26,7 MiB](https://github.com/mfahsold/lixity/releases/download/desktop-preview-v0.9.4-46491657206/Lixity_0.9.4_x64_de-DE.msi)

[**Herunterladen · Windows MSI (Englisch)**Vorschau · Lixity_0.9.4_x64_en-US.msi · 26,7 MiB](https://github.com/mfahsold/lixity/releases/download/desktop-preview-v0.9.4-46491657206/Lixity_0.9.4_x64_en-US.msi)

[Installation auf Windows](#windows-setup)

<a id="linux"></a>

### Linux

64-Bit-Rechner mit Intel- oder AMD-Prozessor

[**Herunterladen · Ubuntu und Debian**Vorschau · Lixity_0.9.4_amd64.deb · 51,7 MiB](https://github.com/mfahsold/lixity/releases/download/desktop-preview-v0.9.4-46491657206/Lixity_0.9.4_amd64.deb)

[**Herunterladen · Linux AppImage**Vorschau · Lixity_0.9.4_amd64.AppImage · 123,3 MiB](https://github.com/mfahsold/lixity/releases/download/desktop-preview-v0.9.4-46491657206/Lixity_0.9.4_amd64.AppImage)

[Installation auf Linux](#linux-setup)

Die Vorschau ist ohne GitHub-Konto verfügbar. Mac-Dateien sind ohne Apple-Zertifikat signiert, Windows-Dateien sind unsigniert. Prüfe die Datei vor dem Öffnen.

<a id="installer-check"></a>

<a id="installer-check-heading"></a>

### Installationsdatei prüfen

Wähle die heruntergeladene Datei aus. Wenn du eine ZIP-Datei geladen hast, entpacke sie zuerst. Die Prüfung findet in deinem Browser statt.

Heruntergeladene Installationsdatei auswählen

[Prüfsummen für alle Dateien](https://github.com/mfahsold/lixity/releases/download/desktop-preview-v0.9.4-46491657206/SHA256SUMS-desktop.txt) · [Dateien auf GitHub ansehen](https://github.com/mfahsold/lixity/releases/tag/desktop-preview-v0.9.4-46491657206)

Eine Prüfsumme ist ein digitaler Fingerabdruck der Datei. Wenn die Prüfung im Browser nicht angeboten wird, kannst du den Fingerabdruck mit der veröffentlichten Liste vergleichen. [Technische Anleitung auf Englisch](https://github.com/mfahsold/lixity/blob/main/docs/INSTALLATION.md)

<a id="macos-setup"></a>

## Auf dem Mac installieren

1. Wähle im Apple-Menü **Über diesen Mac**. Steht dort ein Apple-Chip wie M1, M2 oder M3, lade die Apple-Chip-Datei. Steht dort Intel, lade die Intel-Datei.

2. Prüfe die geladene DMG-Datei mit [der Dateiprüfung im Downloadbereich](#desktop). Öffne sie im Finder und ziehe **Lixity.app** in den Ordner **Programme**.

3. Wirf das Disk-Image aus und öffne Lixity aus **Programme**.

macOS kann bei der Vorschau einen Sicherheitshinweis anzeigen, weil ihr ein Apple-Zertifikat fehlt. Wenn du sie auf deinem Rechner nicht öffnen darfst, nutze [die lokale Browser-App](#install).

<a id="windows-setup"></a>

## Unter Windows installieren

1. Öffne **Einstellungen → System → Info**. Wähle das Installationsprogramm, wenn dein Systemtyp einen x64-Prozessor angibt. Die MSI-Dateien sind für die Verteilung mit Installationswerkzeugen gedacht.

2. Prüfe die EXE-Datei mit [der Dateiprüfung im Downloadbereich](#desktop). Öffne sie und folge den Schritten im Installationsfenster.

3. Öffne Lixity im Startmenü. Wenn Windows WebView2 nachinstallieren muss, benötigt die Einrichtung eine Internetverbindung.

Windows kann bei der unsignierten Vorschau einen unbekannten Herausgeber melden. Wenn die Installation auf deinem Rechner gesperrt ist, nutze [die lokale Browser-App](#install).

<a id="linux-setup"></a>

## Unter Linux installieren

1. Wähle für Debian oder Ubuntu die DEB-Datei. Auf anderen unterstützten x86-64-Systemen kannst du das AppImage versuchen.

2. Prüfe die Datei mit [der Dateiprüfung im Downloadbereich](#desktop). Öffne das DEB-Paket über deine Paketverwaltung. Beim AppImage erlaube in den Dateieigenschaften das Ausführen und öffne die Datei.

Bei einer Fehlermeldung zu FUSE oder Systembibliotheken findest du weitere Hilfe in der [englischen Linux-Anleitung](installation.html#linux-setup).

<a id="install"></a>

## Lixity im lokalen Browser einrichten

Diese Variante installiert Lixity auf deinem Rechner und öffnet die Oberfläche im Browser. Die Installation benötigt Internet. Danach läuft die eingebaute Analyse offline. Du brauchst ein Terminal. Öffne unter Windows die App **Terminal** oder **PowerShell**, auf dem Mac **Terminal**.

Installiere zuerst [uv](https://docs.astral.sh/uv/getting-started/installation/), falls es noch fehlt. uv richtet für Lixity Python 3.12 ein. Führe nacheinander diese Befehle aus:

```
uv tool install --python 3.12 --managed-python lixity
uv tool run lixity service start --open
```

Mit `uv tool run lixity --version` prüfst du die installierte Version. Für den direkten Befehl `lixity` führe einmal `uv tool update-shell` aus und öffne ein neues Terminal.

**Ich verwende bereits pipx**

Mit Python 3.10 oder neuer kannst du bei pipx bleiben:

```
pipx install lixity
lixity service start --open
```

Wird `lixity` nicht gefunden, führe `pipx ensurepath` aus und öffne ein neues Terminal.

<a id="restart"></a>

## Wenn der Browser Lixity nicht öffnet

Öffne das Terminal, in dem du Lixity gestartet hast, und prüfe mit den folgenden Befehlen den Dienst und starte ihn bei Bedarf. Läuft Lixity bereits, öffne die bei `status` angezeigte Adresse. Bei einer pipx-Installation beginnen dieselben Befehle direkt mit `lixity`.

```
uv tool run lixity service status
uv tool run lixity service start --open
```

[Weitere Dienstbefehle auf Englisch](installation.html#restart).

Zeigt der Browser eine unerwartete Version, prüfe den Port aus der angezeigten Adresse, zum Beispiel mit `uv tool run lixity doctor --port 8765`. Das [technische Handbuch](https://github.com/mfahsold/lixity/blob/main/docs/INSTALLATION.md#refresh-a-checkout-or-a-packaged-service) erklärt den Vergleich und den Neustart nach einem Update.

<a id="first-dashboard"></a>

## Beim ersten Start

1. Wähle **Beispiel offline ausprobieren** (in der englischen Oberfläche **Try the example offline**). Lixity legt eine bearbeitbare Kopie des englischen Warehouse-4-Manuskripts mit seinem Recherchearchiv an.

2. Öffne einen markierten Satz und prüfe, welche Wörter gezählt wurden. Mit **Schreiben** kannst du eine Änderung ausprobieren.

3. Für deinen eigenen Text wähle **Manuskript importieren** und prüfe in der Vorschau den Zielordner. Wähle für ein deutsches Manuskript **Deutsch** als Analysesprache.

[Schritt für Schritt eine markierte Stelle prüfen](first-look-de.html#beleg)

[Alle Anleitungen](../index-de.html#guides)[Website-Messung](../index-de.html#website-measurement)[Impressum](../index-de.html#impressum)
