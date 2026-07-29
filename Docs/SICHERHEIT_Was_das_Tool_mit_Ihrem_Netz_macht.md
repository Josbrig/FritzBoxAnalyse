# Ist dieses Programm sicher? — Was es mit Ihrer FritzBox und Ihrem Netzwerk macht (und was nicht)

**Für wen ist dieses Dokument?** Für Sie, wenn Sie die fertige `.exe` bekommen
haben und sich zu Recht fragen: „Kann ich das gefahrlos laufen lassen?
Gefährdet das meine FritzBox oder mein Netzwerk? Was tut das eigentlich?"

Dieses Dokument beantwortet das so ehrlich und vollständig wie möglich: was
das Programm tut, was es **nicht** tut, was es theoretisch tun *könnte* aber
bewusst niemals tut, wie Sie das alles **selbst nachprüfen** können, und wie
Sie einzelne Verhaltensweisen **abstellen** können, obwohl Sie das Tool
nutzen möchten.

Stand: 2026-07-26. Dieses Dokument beschreibt den Programmstand im
Quellcode-Verzeichnis `src/fritzboxanalyse/`. Jede „tut nicht"-Aussage unten
lässt sich am Quellcode belegen — siehe Abschnitt „Wie Sie das selbst
nachprüfen".

---

## Die Kurzfassung (wenn Sie nur eine Minute haben)

- Das Programm **liest** nur — von Ihrer FritzBox und von Ihrem PC. Es
  **verändert nichts** an der FritzBox, an deren Einstellungen, an Ihrem
  WLAN oder an Ihrem Netzwerk.
- Es schickt Ihre Daten **an niemanden**. Keine Cloud, kein Konto, keine
  Übermittlung an den Autor oder an Dritte. Alles bleibt auf Ihrem Rechner.
- Die „nach außen" gehenden Kontakte sind **Ping-Tests** an zwei bekannte
  öffentliche Adressen (Cloudflare `1.1.1.1` und Quad9 `9.9.9.9`) — genau
  das, was das Windows-Kommando `ping` auch tut, wenn Sie es selbst
  eintippen — sowie, nur bei DNS-Messungen, eine Abfrage an den DNS-Server
  Ihres eigenen Providers und, nur bei einem konkreten Störungsverdacht,
  eine einzelne Standard-Anfrage an einen öffentlichen STUN-Server
  (`stun.l.google.com`), um zu prüfen, wie Ihre FritzBox vom Internet aus
  sichtbar ist. Dabei werden **keine Inhalte** übertragen, nur
  „bist du erreichbar / wie schnell antwortest du / wie siehst du von
  außen aus?".
- Ihr FritzBox-Passwort wird im **Windows-Tresor** (Credential Manager)
  gespeichert, nie im Klartext in einer Datei, nie in einem Log, nie in
  einem Bericht.
- Es braucht **keine Administratorrechte**.

Wenn Ihnen das reicht: Sie können das Tool laufen lassen. Der Rest dieses
Dokuments erklärt jeden Punkt im Detail und zeigt, wie Sie es überprüfen.

---

## 1. Was das Programm mit Ihrer FritzBox macht

### 1.1 Es meldet sich an — mit einem Benutzer, den Sie kontrollieren

Beim ersten Start fragt das Programm nach FritzBox-Benutzername und
-Passwort. Es meldet sich damit über die offizielle AVM-Schnittstelle
**TR-064** an (eine von AVM für genau solche Zwecke vorgesehene, dokumentierte
Schnittstelle). Sie können — und sollten — dafür einen **eigenen,
rechtebeschränkten FritzBox-Benutzer** anlegen, statt Ihres Hauptzugangs;
wie das geht, steht in
[`ANLEITUNG_FritzBox_Benutzer_Einrichten.md`](ANLEITUNG_FritzBox_Benutzer_Einrichten.md).
Damit begrenzen **Sie**, was das Tool überhaupt darf.

### 1.2 Es liest — und zwar ausschließlich

Über TR-064 ruft das Programm nur **lesende** Abfragen ab. Konkret:

- WAN-Verbindungsstatus und Betriebsdauer (um Verbindungsabbrüche zu
  erkennen),
- die öffentliche IP-Adresse (um einen Reconnect zu bestätigen),
- DSL-Werte: Sync-Raten, Störabstand (SNR), Dämpfung, Fehlerzähler
  (CRC/FEC) — um Leitungsprobleme zu erkennen,
- den physischen Link-Status,
- optional das FritzBox-eigene Ereignisprotokoll (nur lesen),
- ob der Anschluss hinter DS-Lite/CG-NAT hängt.

**Technisch belegbar:** Jeder einzelne Aufruf an die FritzBox im Quellcode
beginnt mit `Get…` (z. B. `GetStatusInfo`, `GetExternalIPAddress`,
`GetInfo`, `GetStatisticsTotal`, `GetDeviceLog`). Es gibt im gesamten Code
**keinen einzigen** `Set…`-, `Add…`-, `Delete…`- oder `Reboot…`-Aufruf —
also nichts, was etwas an der Box verändern würde.

### 1.3 Was es an der FritzBox NICHT tut

- Es **ändert keine Einstellung** — nicht WLAN, nicht Portfreigaben, nicht
  Kindersicherung, nicht die Firewall, gar nichts.
- Es **startet die Box nicht neu** und trennt keine Verbindung.
- Es **legt keine Benutzer an** und ändert keine Passwörter.
- Es **öffnet keine Ports** und richtet keine Weiterleitung ein.
- Es liest **nicht** Ihre Telefonbücher, Anrufliste, gespeicherte
  WLAN-Passwörter oder Ähnliches aus — es fragt ausschließlich die oben
  in 1.2 genannten Verbindungs- und Leitungswerte ab.

---

## 2. Was das Programm mit Ihrem PC und Netzwerk macht

### 2.1 Ping- und Verbindungstests (die einzigen Kontakte „nach außen")

Um zu unterscheiden, ob ein Problem an Ihrer Leitung oder außerhalb liegt,
pingt das Programm regelmäßig drei Arten von Zielen:

1. **Ihre FritzBox selbst** (das lokale Gateway) — bleibt im Haus.
2. **`1.1.1.1`** (Cloudflare) und **`9.9.9.9`** (Quad9) — zwei bekannte,
   öffentliche DNS-Server, hier nur als „ist das Internet erreichbar?"-
   Referenz. Bei IPv6 zusätzlich `2606:4700:4700::1111` (Cloudflare).

Ein Ping ist eine reine Erreichbarkeitsanfrage („bist du da?") — es werden
dabei **keine Inhalte, keine persönlichen Daten, keine Messwerte**
übertragen. Es ist exakt dasselbe, was passiert, wenn Sie in der
Eingabeaufforderung `ping 1.1.1.1` eintippen.

Bei einem **konkreten Störungsverdacht** führt das Programm zusätzlich eine
Tiefen-Analyse mit dem Windows-Bordmittel `pathping` durch (zeigt, ab
welchem Zwischenschritt eine Verbindung Pakete verliert) und misst die
Antwortzeit der Namensauflösung per `nslookup`. Dabei werden zwei
DNS-Server abgefragt:

- der Referenz-Resolver `1.1.1.1` (Cloudflare) und
- **der DNS-Server, den Ihr eigener Internet-Provider Ihrer FritzBox
  zugewiesen hat** — dessen Adresse liest das Tool aus der FritzBox aus und
  variiert je nach Anbieter. Damit lässt sich unterscheiden, ob eine
  langsame Namensauflösung an Ihrer Leitung oder am Resolver des Providers
  liegt.

Als Testname wird dabei ausschließlich `www.example.com` verwendet — ein
offiziell für Testzwecke reservierter Domainname (RFC 2606), **keine echte
Website** und bewusst **keine** Eingabe von Ihnen; damit kann über diese
Funktion niemals ein von außen bestimmter Name angefragt werden. Auch das
sind reine Diagnose-Bordmittel von Windows, es werden keine Inhalte
übertragen.

Bei diesem Tiefen-Analyse-Vorgang schickt das Programm außerdem eine
einzelne **STUN-Anfrage** (RFC 5389, ein offener Internet-Standard zur
NAT-Erkennung) an den öffentlichen Server `stun.l.google.com:19302`. Das
ist dieselbe Art von Anfrage, die z. B. auch Video-Telefonie-Software
nutzt, um herauszufinden, welche öffentliche IP-Adresse und welchen Port
Ihr Router gerade nutzt — nützlich, um zu erkennen, ob ein
Mehrfach-NAT (z. B. durch ein zusätzliches Providergerät, sogenanntes
CG-NAT) Ursache einer Verbindungsstörung ist. Übertragen wird dabei
**nichts von Ihnen** — es kommt lediglich als Antwort zurück, welche
öffentliche Adresse/Port das Programm aus Sicht dieses einen
Google-Servers gerade hat; das ist dieselbe Information, die ohnehin schon
öffentlich sichtbar ist, sobald Sie irgendeine Internetverbindung nutzen.

**Damit sind die externen Ziele des Programms vollständig:** Ihre FritzBox
(lokal), die festen Ping-Referenzen 1.1.1.1 / 9.9.9.9 (bzw. deren
IPv6-Pendant), — nur bei DNS-Messungen — der von Ihrem Provider
zugewiesene DNS-Server, und — nur bei einem konkreten Störungsverdacht —
der STUN-Server `stun.l.google.com`. Es gibt im Code **keine** Verbindung
zu einem Server des Autors, zu einer Cloud, zu einem Analyse- oder
Telemetriedienst.
(Technisch belegbar: der Code importiert keine der üblichen Bibliotheken
zum Hochladen von Daten wie `requests`, `urllib` oder `http.client` für
ausgehende Web-Aufrufe; die einzigen Netzwerkoperationen sind die genannten
Pings/DNS-Abfragen, die einzelne STUN-Anfrage über ein rohes UDP-`socket`,
ein reiner TCP-Portcheck via `socket` und die TR-064-Abfragen an Ihre
FritzBox.)

### 2.2 Es liest ein paar lokale Systemwerte (nur lesend)

Um Ihren PC als Fehlerquelle ein- oder ausschließen zu können, liest das
Programm über Windows-Bordmittel einige lokale Kennzahlen:

- verworfene Netzwerkpakete Ihrer Netzwerkkarte
  (`Get-NetAdapterStatistics`, nur lesen),
- WLAN-Signalstärke, falls Sie über WLAN verbunden sind
  (`netsh wlan show interfaces`, nur lesen),
- TCP-Statistikzähler (`netsh interface ipv4 show tcpstats`, nur lesen),
- ob ein von Ihnen konfigurierter Programm-Prozess gerade läuft
  (`tasklist`) — dazu unten mehr in Abschnitt 2.2.1 (Anwendungs-Marker).

Alle diese Aufrufe verwenden **feste, unveränderliche Befehle** ohne
Administratorrechte und ohne dass Eingaben von außen in die Befehle
gelangen. Es wird nichts an Ihrem System verändert.

#### 2.2.1 Der optionale Anwendungs-Marker im Detail

Der Anwendungs-Marker (Abschnitt 3.1 im Konzept, hier nur die sicherheits-
relevanten Details) ist eine **rein optionale** Zusatzfunktion, die einen
Nutzungszeitraum im Bericht hervorhebt — er hat **keinen Einfluss** auf die
Leitungsüberwachung oder deren Bewertung. Sie können ihn jederzeit
vollständig abschalten (Statusanzeige im Hauptfenster). Er kennt drei
Betriebsarten:

- **Aus** (Standard): keine dieser Funktionen ist aktiv.
- **Manuell**: Sie legen selbst fest, welches Programm überwacht wird —
  entweder über einen Windows-eigenen Datei-Auswahl-Dialog, per Ziehen
  einer `.exe`-Datei in das Programmfenster oder durch Einfügen eines im
  Explorer kopierten Dateipfads aus der **Windows-Zwischenablage**. Die
  Zwischenablage wird dabei **ausschließlich beim aktiven Klick auf den
  „Einfügen"-Knopf** einmalig gelesen, nicht dauerhaft im Hintergrund
  überwacht. Danach prüft das Programm per `tasklist`, ob der von Ihnen
  gewählte Prozessname gerade läuft — dieselbe Abfrage wie zuvor bereits
  für den älteren, rein textbasierten Anwendungs-Marker.
- **Automatisch**: das Programm ermittelt selbst, welche Anwendung Sie
  gerade nutzen — dafür liest es zwei zusätzliche lokale Werte:
  - **welches Fenster gerade im Vordergrund steht** (Windows-Funktionen
    `GetForegroundWindow`/`GetWindowThreadProcessId`/
    `QueryFullProcessImageNameW` — dieselbe Information, die auch der
    Task-Manager anzeigt),
  - **ob dieses Programm gerade eine bestehende Internetverbindung hat**
    (`Get-NetTCPConnection`, PowerShell-Bordmittel — zeigt nur „hat eine
    offene Verbindung: ja/nein", **keine** Inhalte, keine Ziel-Adressen
    werden gespeichert oder ausgewertet).

  Beide Werte werden **nur zur automatischen Erkennung genutzt und nicht
  dauerhaft gespeichert** — in der Datenbank landet ausschließlich der
  erkannte Programmname samt Start-/Endzeitpunkt, exakt wie beim
  manuellen Modus. Das eigene Programmfenster wird von dieser
  Automatik-Erkennung bewusst ausgeschlossen (es überwacht sich nicht
  selbst als „genutzte Anwendung").

Alle hier genannten Aufrufe sind **rein lokal** (keine der drei
Betriebsarten sendet Daten an einen Server) und **rein lesend** — es wird
nichts an Ihrem System verändert, keine Datei geöffnet außer der von
Ihnen selbst im Auswahl-Dialog gewählten.

### 2.3 Wohin Daten gespeichert werden — und nur dorthin

- **Messdaten** landen in einer einzigen SQLite-Datenbankdatei unter
  `%LOCALAPPDATA%\FritzboxAnalyse\daten.sqlite` auf Ihrem eigenen Rechner.
- **Das FritzBox-Passwort** liegt ausschließlich im **Windows Credential
  Manager** (dem Windows-eigenen, verschlüsselten Anmeldeinformations-
  Tresor), unter dem Dienstnamen `fritzboxanalyse`. Es steht **nie** im
  Klartext in einer Datei, **nie** in einem Log und **nie** in einem
  Bericht.
- **Der HTML-Bericht**, den Sie erzeugen können, enthält Ihre öffentliche
  IP nur **gekürzt** (das letzte Stück ist durch `xxx` ersetzt), damit Sie
  ihn gefahrlos weitergeben können.

---

## 3. Was es theoretisch könnte — aber niemals tut

Jedes Programm, das auf Ihrem PC läuft, *könnte* im Prinzip mehr tun. Damit
Sie einschätzen können, wo die Grenzen bewusst gezogen wurden, hier die
ehrliche Liste dessen, was dieses Tool technisch könnte, aber
**absichtlich nicht** tut:

| Könnte theoretisch … | Tut dieses Tool? | Beleg |
|---|---|---|
| FritzBox-Einstellungen ändern (die TR-064-Schnittstelle erlaubt auch Schreibzugriffe) | **Nein** | Nur `Get…`-Aufrufe im Code, kein einziger `Set/Add/Delete/Reboot` |
| Messdaten oder das Passwort ins Internet hochladen | **Nein** | Keine Upload-Bibliothek eingebunden, keine fremde Server-Adresse im Code |
| Ihren Netzwerkverkehr mitschneiden (Paket-Sniffing) | **Nein** | Kein Mitschnitt-Code, keine Treiberinstallation; das Konzept schließt das ausdrücklich aus |
| Administratorrechte anfordern | **Nein** | Läuft komplett ohne Adminrechte; nutzt nur Ihren eigenen Benutzerkontext |
| Sich tief im System verankern | **Nur** ein optionaler Autostart-Eintrag (siehe 4), abschaltbar | Ein einzelner Wert im HKCU-Run-Schlüssel Ihres eigenen Profils |
| Beliebige Programme/Befehle ausführen | **Nein** | Es ruft nur eine feste Liste von Windows-Bordmitteln mit festen Argumenten auf (ping, pathping, nslookup, tasklist, netsh, powershell mit fixem Lese-Befehl) |
| Ihre persönlichen FritzBox-Daten (Anrufe, Kontakte, WLAN-Schlüssel) auslesen | **Nein** | Es fragt nur Verbindungs-/Leitungswerte ab (Abschnitt 1.2) |

Wichtig zur Einordnung: Das Programm läuft mit **Ihren** Benutzerrechten und
mit dem **FritzBox-Benutzer, den Sie ihm geben**. Es kann also grundsätzlich
nur das, was dieser Benutzer darf. Wenn Sie (wie empfohlen) einen
rechtebeschränkten FritzBox-Benutzer anlegen, begrenzen Sie das zusätzlich
von außen — unabhängig davon, was das Programm im Code tut.

---

## 4. Der einzige „eingreifende" Punkt: der optionale Autostart

Das Einzige, was das Programm überhaupt dauerhaft an Ihrem System einträgt,
ist ein **optionaler Autostart**, damit die Überwachung nach einem Neustart
von selbst weiterläuft. Was Sie dazu wissen sollten:

- Es ist ein **einziger Eintrag** im Autostart-Schlüssel Ihres **eigenen**
  Windows-Profils
  (`HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`,
  Wertname `FritzboxAnalyse`). Das ist derselbe Ort, den auch viele andere
  normale Programme nutzen — **kein** systemweiter Eingriff, **kein**
  Dienst, **kein** Adminrecht.
- Sie können ihn **jederzeit selbst wieder entfernen** (siehe unten,
  Abschnitt 6).

---

## 5. Wie Sie das alles SELBST nachprüfen können

Sie müssen mir nichts glauben. Sie können jeden Punkt oben überprüfen:

### 5.1 Ohne technische Kenntnisse

- **Windows-Ressourcenmonitor / Task-Manager → Reiter „Netzwerk":** Sehen
  Sie sich an, mit welchen Adressen das Programm spricht. Sie werden nur
  Ihre FritzBox, die genannten Ping-Ziele (1.1.1.1, 9.9.9.9), — bei
  DNS-Messungen — den DNS-Server Ihres eigenen Providers und — nur bei
  einem Störungsverdacht — kurzzeitig `stun.l.google.com` sehen; keine
  unbekannten oder fremden Server.
- **Windows-Firewall:** Sie können dem Programm den Internetzugang ganz oder
  teilweise per Firewall-Regel entziehen (siehe 6.2) und beobachten, dass es
  weiterhin nur versucht, die bekannten Ziele zu erreichen.
- **Credential Manager (Windows-Anmeldeinformationsverwaltung):** Dort
  finden Sie unter dem Namen `fritzboxanalyse` den gespeicherten Zugang —
  der Beleg, dass das Passwort im Windows-Tresor liegt und nicht in einer
  offenen Datei.

### 5.2 Mit etwas technischem Hintergrund (oder einer Vertrauensperson)

- **Quellcode ist einsehbar:** Das Programm ist quelloffen. Wer den Code
  liest, kann jede Aussage dieses Dokuments direkt nachvollziehen. Nützliche
  Suchen im Verzeichnis `src/fritzboxanalyse/`:
  - nach schreibenden FritzBox-Aufrufen suchen (Ergebnis: keine) — z. B.
    nach `Set`, `Reboot`, `Delete` in `fritzbox.py`;
  - nach ausgehenden Web-Verbindungen suchen (Ergebnis: keine) — z. B. nach
    `requests`, `urllib`, `http`;
  - die einzigen externen Ziele stehen offen in `konfig.py`
    (`1.1.1.1`, `9.9.9.9`) und `monitor.py` (dort auch der STUN-Server
    `stun.l.google.com:19302`, als `_STUN_SERVER_HOST`/`_STUN_SERVER_PORT`);
  - die Anwendungs-Marker-Automatik-Funktionen (rein lokal, siehe 2.2.1)
    finden sich in `monitor.py` als `vordergrund_prozess_pid_und_name()`
    und `prozess_hat_aktive_netzwerkverbindung()`, die Zwischenablage- und
    Dateidialog-Funktionen in `tray.py` als
    `_zwischenablage_dateipfad_lesen()` und
    `_anwendungs_marker_pfad_dialog()`.
- **Mitschnitt auf Netzwerkebene:** Mit einem Werkzeug wie Wireshark können
  Sie den tatsächlichen Datenverkehr des Programms beobachten und
  bestätigen, dass keine Verbindungen zu unerwarteten Zielen aufgebaut
  werden.
- **Nachbauen statt vertrauen:** Da der Code offenliegt, können Sie (oder
  eine Person Ihres Vertrauens) die `.exe` selbst aus dem Quellcode bauen,
  statt einer fertigen Datei zu vertrauen. Wie der Build funktioniert und
  warum dabei ein C-Compiler zum Einsatz kommt, ist in
  [`Bericht_2026-07-23_EXE-Build-Erklaerung.md`](Bericht_2026-07-23_EXE-Build-Erklaerung.md)
  ausführlich beschrieben.

---

## 6. Wie Sie einzelne Dinge verhindern — und das Tool trotzdem nutzen

Sie müssen nicht alles akzeptieren, um das Tool zu verwenden. Sie können
gezielt einschränken:

### 6.1 Der FritzBox nur minimale Rechte geben
Legen Sie in der FritzBox einen eigenen Benutzer nur für dieses Tool an,
mit möglichst wenig Rechten. Dann kann das Tool prinzipiell nicht mehr, als
dieser Benutzer darf — egal was im Programm steht. Anleitung:
[`ANLEITUNG_FritzBox_Benutzer_Einrichten.md`](ANLEITUNG_FritzBox_Benutzer_Einrichten.md).

### 6.2 Den Internet-Kontakt einschränken
Wenn Sie die Ping-Tests an 1.1.1.1 / 9.9.9.9 oder die STUN-Anfrage bei
Störungsverdacht nicht möchten, können Sie dem Programm per
**Windows-Firewall** den ausgehenden Zugriff sperren. Die Überwachung
Ihrer FritzBox (im lokalen Netz) läuft dann weiter; nur die
Außen-Erreichbarkeitstests und die NAT-Typ-Erkennung entfallen — das
schwächt die Aussagekraft der Ortsbestimmung, macht das Tool aber nicht
unbrauchbar.

### 6.3 Den Autostart entfernen
Wenn Sie nicht möchten, dass das Programm automatisch mit Windows startet,
deaktivieren Sie den Autostart einfach im Task-Manager (Reiter „Autostart",
Eintrag `FritzboxAnalyse` → „Deaktivieren") oder im Programm selbst, falls
dort angeboten. Sie starten es dann nur noch manuell, wenn Sie es brauchen.

### 6.4 Alles wieder rückstandsfrei entfernen
Zum vollständigen Entfernen genügt:
- den Autostart-Eintrag löschen (6.3),
- den Ordner `%LOCALAPPDATA%\FritzboxAnalyse\` löschen (enthält die
  Messdatenbank),
- im Credential Manager den Eintrag `fritzboxanalyse` löschen (das
  gespeicherte FritzBox-Passwort),
- die `.exe` löschen.
Es bleiben keine Dienste, keine systemweiten Änderungen und keine
Registry-Reste außerhalb Ihres eigenen Profils zurück.

---

## 7. Ehrliche Risiko-Einschätzung

Damit Sie eine faire Gesamteinschätzung haben — ohne Schönfärberei:

- **Gegenüber Ihrer FritzBox** ist das Risiko sehr gering: reiner
  Lesezugriff über eine offizielle AVM-Schnittstelle, mit einem Benutzer
  und Rechten, die Sie selbst festlegen. Es kann dort nichts verändern.
- **Gegenüber Ihren Daten** ist das Risiko gering: alles bleibt lokal, das
  Passwort liegt im Windows-Tresor, es findet keine Übertragung an Dritte
  statt.
- **Gegenüber Ihrem System** ist der Eingriff minimal: keine Adminrechte,
  ein einziger optionaler und leicht entfernbarer Autostart-Eintrag, sonst
  nur eine Datenbankdatei im eigenen Profil.
- **Was Sie grundsätzlich mitbedenken sollten** (gilt für *jedes* Programm,
  nicht nur dieses): Sie führen ein ausführbares Programm aus. Das größte
  verbleibende Vertrauenselement ist die Frage, ob die fertige `.exe`
  wirklich dem hier beschriebenen, offenen Quellcode entspricht. Genau
  deshalb bietet dieses Tool Ihnen den Weg, es **selbst aus dem Quellcode
  zu bauen** (5.2) oder den Netzwerkverkehr **selbst zu beobachten** (5.1) —
  damit Sie nicht auf ein Versprechen angewiesen sind, sondern es
  überprüfen können.

Kurz: Wenn Sie einen rechtebeschränkten FritzBox-Benutzer verwenden und
möchten, den Netzwerkverkehr einmal beobachten, ist das Risiko, das Sie mit
diesem Tool eingehen, nach allem im Quellcode Nachprüfbaren niedrig und gut
begrenzbar.

---

## 8. Rechtliches — was dieses Tool nicht leisten kann

Zur gleichen Ehrlichkeit gehört, die Grenzen auch rechtlich zu benennen:

- **Keine Gewährleistung, keine Haftung.** Das Programm wird „wie besehen"
  bereitgestellt, ohne Zusicherung von Fehlerfreiheit oder Eignung für einen
  bestimmten Zweck. Die Nutzung erfolgt auf eigenes Risiko; eine Haftung für
  Schäden aus Nutzung oder Nichtnutzbarkeit ist im gesetzlich zulässigen
  Umfang ausgeschlossen. Maßgeblich sind Abschnitt 7 und 8 der Apache
  License 2.0 (Datei `LICENSE`). Zwingende gesetzliche Haftung (Vorsatz,
  grobe Fahrlässigkeit, Produkthaftungsgesetz) bleibt unberührt.
- **Kein zertifiziertes Messmittel.** Die Berichte sind eine nachvollziehbare
  **Eigendokumentation** mit Bordmitteln (TR-064-Abfragen, Ping-Laufzeiten,
  Windows-Systemwerte) — keine eichrechtlich, behördlich oder gerichtlich
  anerkannte Messung. Sie ersetzen weder eine Messung durch den Provider noch
  ein Sachverständigengutachten. Ob ein Provider, Vermieter oder Gericht eine
  solche Eigendokumentation berücksichtigt, liegt außerhalb des Einflusses
  dieses Projekts.
- **Was die Aussagen der Berichte tatsächlich bedeuten.** Ein Satz wie „die
  eigene Leitung war in Ordnung" beschreibt das, was die verwendeten
  Messquellen im jeweiligen Zeitraum hergaben. Systembedingt kann es Lücken
  geben — etwa wenn das Programm nicht lief, die FritzBox selbst zeitweise
  nicht erreichbar war oder ein Problem zwischen zwei Messpunkten auftrat und
  wieder verschwand. Der Bericht weist solche Lücken aus, wo er sie erkennen
  kann; er kann aber nicht ausschließen, was er nie gesehen hat.
- **Marken.** FRITZ!Box und AVM sind Marken der AVM Computersysteme Vertriebs
  GmbH, Berlin. Dieses Projekt steht in keiner Verbindung zu AVM und wird von
  AVM weder unterstützt noch geprüft oder gebilligt; die Marken werden
  ausschließlich beschreibend verwendet.
- **Zugriffsberechtigung.** Das Programm ist für die eigene FritzBox gedacht
  bzw. für eine, für die eine Zugriffserlaubnis vorliegt. Für die rechtmäßige
  Verwendung der FritzBox-Zugangsdaten ist die nutzende Person verantwortlich.

*Diese Hinweise wurden nach bestem Wissen erstellt und stellen keine
Rechtsberatung dar.*

---

*Dieses Dokument beschreibt den Programmstand, wie er im Quellcode-
Verzeichnis `src/fritzboxanalyse/` vorliegt. Sollte sich das Verhalten des
Programms in einer künftigen Version ändern (insbesondere neue
Außen-Kontakte), ist dieses Dokument entsprechend zu aktualisieren — der
Grundsatz „Außen-Kontakte werden hier vollständig und ehrlich benannt"
gilt dauerhaft.*
