# Glossar / Terminologie — FritzBoxAnalyse (LeitungsWächter)

Alphabetisch sortierte Sammlung aller Fach- und projektspezifischen
Begriffe, die im Programm, im Bericht oder in der Projektdokumentation
vorkommen. Jeder Begriff ist gegen eine reale Fundstelle im Projekt
belegt — keine erfundenen Definitionen.

**Gestufte Tiefe je nach Bedeutungsschwere:**

- **Glossar-Einträge** (kurz): eine präzise, allgemeinverständliche
  Erklärung reicht.
- **Lexikon-Einträge** (📖, ausführlicher): zentrale, oft
  missverstandene oder mehrdeutige Begriffe — mit zusätzlichem Kontext,
  Abgrenzung zu verwandten Begriffen und Verweis auf den zuständigen
  [`KONZEPT.md`](KONZEPT.md)-Abschnitt.

Für den nicht-technischen Bericht-Leser: das Programm selbst erklärt die
wichtigsten Begriffe bereits ohne Fachvokabular im **Hilfe-Dialog**
(Hauptfenster oder Tray-Menü → „Hilfe"). Dieses Dokument richtet sich an
alle, die mehr Tiefe wollen — Nachnutzer, Entwickler, oder Leser, die
einen bestimmten Begriff aus dem Bericht nachschlagen möchten.

---

## A

**Abriss-Zeitpunkt (zurückgerechnet)** 📖
Der Moment, in dem eine WAN-Verbindung tatsächlich abgerissen ist, wird
nicht direkt gemessen, sondern aus der von der FritzBox gemeldeten
**Uptime** zum Zeitpunkt der nächsten Messung zurückgerechnet
(`Abriss-Zeitpunkt = Messzeitpunkt − gemeldete Uptime`). Damit lässt
sich ein Verbindungsabriss zeitlich viel genauer einem beobachteten
**Ping-Verlust** zuordnen, als es das bloße Poll-Intervall erlauben
würde. Diese Rückrechnung wurde real gegen einen gezielt ausgelösten
FritzBox-Neustart verifiziert (siehe
[`Bericht_2026-07-28_Realverifikation-Uptime-Rueckrechnung.md`](Bericht_2026-07-28_Realverifikation-Uptime-Rueckrechnung.md)).
Sie ist die Grundlage dafür, dass ein **Vorfall-Verdikt** einen
Ping-Verlust als „durch Reconnect/Resync bestätigt" statt nur als
zeitlichen Zufall einstufen kann. → KONZEPT.md §5.5.

**Ampel / Ampelfarbe** 📖
Die zusammenfassende Statusanzeige im Tray-Icon und Hauptfenster:
**Grün** = alles in Ordnung, **Gelb** = gerade eine Auffälligkeit,
**Rot** = der Poll-Thread ist tot (keine Messung mehr möglich), **Grau**
= die FritzBox ist gerade nicht erreichbar (die Messung ist dann
„blind", das ist bei kurzer Dauer kein Grund zur Sorge). Wichtig: Grau
bedeutet *keine Aussage*, nicht *Störung* — eine **Überwachungslücke**
ist etwas anderes als ein erkanntes Problem. → KONZEPT.md §2, §5.5.

**Anwendungs-Marker** 📖
Ein vom Nutzer gesetzter Hinweis „hier habe ich gerade eine bestimmte
Anwendung benutzt" (z. B. Videocall, Online-Spiel), unabhängig davon,
ob dabei eine Störung auftrat. Es gibt drei Betriebsarten: aus, manuell
per Knopf, oder automatisch anhand erkannter Anwendungsfenster. Zu
unterscheiden vom **Störungs-Marker**: der Anwendungs-Marker hält fest,
*was* gerade lief, der Störungs-Marker hält fest, *dass* der Nutzer ein
Problem bemerkte. Beide sind rein informativ und fließen nicht in die
Ampel-Bewertung ein. → KONZEPT.md §3.1, §5.3.

## B

**Backbone-Verdacht** 📖
Eine Einstufung der Tiefenanalyse (**Pathping**), wenn Paketverluste
sich erst jenseits des eigenen Providernetzes zeigen — also im
Kernnetz eines Transit-Providers, nicht mehr direkt beim eigenen
Anbieter. Der Bericht verweist in diesem Fall zusätzlich auf einen
**Looking-Glass-Dienst**, mit dem der Nutzer die Route unabhängig
gegenprüfen kann. → `bericht.py`.

## C

**CG-NAT** (Carrier-Grade NAT)
Der Internetanbieter vergibt keine öffentliche IPv4-Adresse direkt an
den Anschluss, sondern teilt sich eine öffentliche Adresse unter
mehreren Kunden. Erkennbar u. a. daran, dass die von der FritzBox
gemeldete WAN-Adresse in einem privaten Adressbereich liegt. Nicht zu
verwechseln mit **DS-Lite** (das ist eine von mehreren Techniken, mit
denen CG-NAT umgesetzt werden kann). → KONZEPT.md §1, §3.1.

**CRC-Fehler** 📖
Ein Prüfsummenfehler auf der DSL-Leitung — ein Datenblock kam beschädigt
an. Einzelne CRC-Fehler sind normal und werden von **FEC** meist
automatisch korrigiert. Erst ein **Fehler-Burst** (viele CRC-Fehler in
kurzer Zeit, ab einer festgelegten Schwelle) gilt als eigenständiges
Ereignis. Abgrenzung zu FEC: CRC zählt *erkannte, nicht korrigierte*
Fehler, FEC-Zähler erfasst *korrigierte* Fehler — ein steigender
FEC-Trend ohne CRC-Anstieg ist ein Frühwarnsignal, noch bevor sich das
in echten Aussetzern zeigt. → KONZEPT.md §5.1, §5.6.

## D

**Dämpfung (Attenuation)**
Der Signalverlust auf der DSL-Leitung zwischen FritzBox und Vermittlungsstelle,
getrennt für Down- und Upstream gemessen. Ein Rohwert, der zusammen mit
der **SNR-Marge** die Leitungsqualität beschreibt.

**Datenpfad (Fast / Interleaved)** 📖
Die DSL-Leitung kann in zwei Betriebsarten laufen: **Fast Path**
(geringere Latenz, empfindlicher gegenüber kurzen Störimpulsen) oder
**Interleaved Path** (mehr Verzögerung durch zusätzliche
Fehlerkorrektur, dafür störsicherer). Der Bericht nennt den aktuell
aktiven Pfad und erklärt den Kompromiss, bewertet ihn aber bewusst
**nicht** mit einer Ampelfarbe — welcher Pfad „besser" ist, hängt vom
Nutzungszweck ab (siehe auch **Interleaving**). → KONZEPT.md §5.6.

**DFS** (Dynamic Frequency Selection, Radarerkennung)
Eine gesetzlich vorgeschriebene Funktion im **5-GHz**-WLAN-Band: erkennt
das Gerät ein Radarsignal, muss es den Kanal automatisch wechseln — das
kann zu einer kurzen, technisch normalen WLAN-Trennung führen. Betrifft
ausschließlich das 5-GHz-Band, nicht 2,4 GHz.

**DOCSIS**
Der Übertragungsstandard für Kabelanschlüsse (Kabel-FritzBoxen), analog
zu DSL bei klassischen Telefonanschlüssen. → KONZEPT.md §5.1.

**DS-Lite** (Dual-Stack Lite)
Eine Technik, bei der der Internetanbieter kein natives IPv4 mehr
bereitstellt, sondern IPv4-Verkehr über einen Tunnel durch IPv6
weiterleitet. Für den Nutzer meist gleichbedeutend mit „ich habe keine
eigene öffentliche IPv4-Adresse" — eine Unterart von **CG-NAT**. →
KONZEPT.md §1, §3.1.

## E

**Ereignisprotokoll (FritzBox-eigenes)**
Das von der FritzBox selbst geführte Systemprotokoll (z. B. „Internet
getrennt", „DSL-Synchronisierung wiederhergestellt"), das über TR-064
ausgelesen wird. Wichtig für die Duplikat-Erkennung: die FritzBox
verwendet eine fortlaufende `RecordId`, mit der bereits verarbeitete
Einträge sicher wiedererkannt werden (Ticket #95). → KONZEPT.md §3.2, §9.

**Ereignisunabhängiger Status- und Qualitätsbericht** 📖
Ein zweiter, eigenständiger Berichtstyp (`statusbericht.py`) neben dem
klassischen Störungsbericht: er fasst die aktuelle Leitungsqualität
(Sync-Rate, SNR-Marge, Fehlerzähler-Trend, Datenpfad) zusammen, *ohne*
dass ein konkreter Vorfall vorliegen muss. Abgrenzung: der
Störungsbericht beantwortet „was ist passiert?", der Statusbericht
beantwortet „wie steht die Leitung gerade da?". → KONZEPT.md §5.6, §6.3.

## F

**Fehler-Burst** 📖
Viele **CRC-Fehler** in kurzer Zeit (ab einer festgelegten Schwelle,
`CRC_BURST_SCHWELLE`) — ein eigenständiger Ereignistyp, zu unterscheiden
von **Reconnect** (die Verbindung wird komplett neu aufgebaut) und
**Resync** (die DSL-Synchronisierung wird neu ausgehandelt). Ein
Fehler-Burst kann auftreten, ohne dass Reconnect oder Resync folgen —
er zeigt eine kurze Störung, die die Leitung selbst „weggesteckt" hat.
→ KONZEPT.md §5.1, §5.5.

**FEC-Fehler** (Forward Error Correction)
Von der Leitung automatisch korrigierte Übertragungsfehler. Siehe
Abgrenzung unter **CRC-Fehler**.

**Fehlerzähler-Trend**
Die Entwicklung von CRC- und FEC-Fehlerzählern über die Zeit, nicht nur
ihr Momentanwert — ein steigender Trend kann auf eine sich anbahnende
Leitungsverschlechterung hindeuten, bevor sie sich in Reconnects zeigt.

## G

**Gegenstelle**
Das Gerät am anderen Ende der DSL-Leitung, in der Vermittlungsstelle des
Anbieters (DSLAM).

**Geräte-Neustart** 📖
Ein Neustart der FritzBox selbst (Strom-/Software-Neustart), erkennbar
an einem Rücksprung der **Geräte-Uptime**. Zu unterscheiden von einem
reinen **Reconnect** (nur die WAN-Verbindung wird neu aufgebaut, die
FritzBox selbst läuft durch) — ein Geräte-Neustart ist der
schwerwiegendere Fall, weil währenddessen auch das Heimnetz (WLAN, LAN)
kurzzeitig ausfällt.

**Gesamt-Verdikt** 📖
Die Zusammenfassung aller **Einzel-Verdikte** eines Beobachtungszeitraums
zu einer einzigen Gesamtaussage nach Mehrheitsbild — z. B. „Die Leitung
war überwiegend stabil" oder „Mehrheitlich Hinweise auf ein
Provider-Problem". Steht ganz oben im Bericht, damit ein Laie sofort das
Kernergebnis sieht, ohne die Zeitleiste im Detail lesen zu müssen. →
KONZEPT.md §5.5, §6.3.

## H

**Herzschlag-Messwert** (`poll_erfolg`) 📖
Ein bei jedem Messzyklus gespeicherter Wert, der unabhängig von
konkreten Ereignissen festhält: „die Messung selbst hat funktioniert".
Er ist die Grundlage dafür, dass der Bericht **Überwachungslücken**
(„hier wurde nicht gemessen") von echten Störungen unterscheiden kann —
ohne ihn ließe sich eine lange Pause im Diagramm nicht von einer langen
störungsfreien Zeit unterscheiden. → KONZEPT.md §5.1 (Ticket #54).

**Homeplug / Powerline**
Netzwerkübertragung über die Stromleitung im Haus, als Alternative zu
WLAN/LAN-Kabel. Die FritzBox kann angeschlossene Powerline-Geräte
auflisten (Name, Modell, Aktiv-Status) — eine tatsächliche
Datenrate liefert die FritzBox-Schnittstelle dafür nicht.

## I

**Interleaving**
Siehe **Datenpfad (Fast/Interleaved)** — Interleaving ist der Mechanismus,
der beim „Interleaved Path" zusätzliche Störsicherheit auf Kosten von
Latenz schafft.

**IPv4 / IPv6**
Die beiden Protokollversionen des Internetprotokolls. Das Programm prüft
Erreichbarkeit über beide getrennt, da sie unabhängig voneinander
gestört sein können (z. B. bei **DS-Lite**-Anschlüssen).

## K

**Kabel-Fallback / reduzierter Modus**
Bei einer Kabel-FritzBox (kein DSL) laufen manche DSL-spezifischen
Messungen (Sync-Rate, SNR-Marge, Dämpfung) ins Leere — das Programm
erkennt das automatisch und schaltet in einen reduzierten Modus, statt
Fehler zu erzeugen; der Bericht weist entsprechend darauf hin. →
KONZEPT.md §5.1.

**Korrelationsfenster** 📖
Der Zeitraum, innerhalb dessen mehrere einzelne Messwerte/Ereignisse
(z. B. ein Ping-Verlust und ein anschließender Reconnect) als
zusammengehöriger **Vorfall** gebündelt werden, statt als unabhängige
Einzelmeldungen im Bericht zu erscheinen. Das Fenster ist bewusst eng
genug gewählt, um nicht versehentlich unabhängige Ereignisse
zusammenzuwerfen. → `korrelation.py::KORRELATIONSFENSTER_S`.

## L

**Leitungs-Ereignis** 📖
Ein vom Programm selbst *automatisch erkanntes* technisches Ereignis auf
Basis von Messwerten (Reconnect, Resync, Fehler-Burst, Ping-Verlust,
SNR-Einbruch, WLAN-Kanalwechsel, Geräte-Neustart). Abzugrenzen von zwei
verwandten, aber unterschiedlichen Begriffen:
- **Störungs-Marker** — vom *Nutzer* gesetzt, rein informativ, fließt
  nicht in die Bewertung ein.
- **Vorfall-Verdikt** — die *Bewertung*, die aus einem oder mehreren
  Leitungs-Ereignissen abgeleitet wird (z. B. „durch Reconnect
  bestätigt").

Ein Leitungs-Ereignis ist also der Rohbefund, ein Vorfall-Verdikt die
daraus gezogene Schlussfolgerung. → KONZEPT.md §3.1, §5.5, §6.3.

**Link-Status / Link-Down**
Der physische Verbindungsstatus der Leitung (Trägersignal vorhanden oder
nicht) — die unterste, rein physikalische Ebene, noch vor einer
erfolgreichen Synchronisierung.

**Looking-Glass-Dienst**
Ein von manchen Netzbetreibern öffentlich angebotener Dienst, mit dem
sich Routing-Informationen unabhängig von der eigenen Verbindung
abfragen lassen — wird im Bericht bei **Backbone-Verdacht** als
Prüfmöglichkeit genannt.

## M

**Mehrheitsbild**
Die Regel, nach der aus mehreren Einzel-Verdikten eines Zeitraums ein
**Gesamt-Verdikt** gebildet wird: die häufigste Einstufung gewinnt.

## N

**NAT-Typ / STUN-Bindung** 📖
Über eine STUN-Abfrage (Ticket zur Analyse von Verbindungsproblemen bei
Online-Spielen/Videocalls) lässt sich ermitteln, ob und wie stark der
Anschluss durch NAT eingeschränkt ist. **Wichtig:** diese Abfrage
kontaktiert einen externen STUN-Server im Internet — anders als der Rest
des Programms, das ausschließlich lokal gegen die FritzBox misst. Das
Programm kommuniziert das beim Einsatz der Funktion aktiv, nicht nur
versteckt in einer Ja/Nein-Abfrage. → KONZEPT.md §1.

## P

**Pathping (Tiefenanalyse)** 📖
Eine auf Anforderung ausgelöste, tiefergehende Netzwerkanalyse, die die
komplette Route zu einem Ziel samt Paketverlust pro Zwischenstation
prüft. Auswertungsregel: nur ein Verlust *bis zum eigentlichen Ziel*
zählt als relevant — ein hoher Verlustwert auf einer Zwischenstation,
die selbst nicht antwortet (aber Pakete trotzdem korrekt weiterleitet),
ist ein bekanntes, unbedenkliches Artefakt vieler Router-Konfigurationen.
→ KONZEPT.md §8 (Diagnose-Stufe C).

**Ping-Monitor**
Die kontinuierliche Hintergrundmessung, die in festen Abständen prüft,
ob bestimmte Ziele (LAN-Gerät, öffentliches Internetziel) erreichbar
sind — die Grundlage für die Erkennung von **Ping-Verlust**.

**Ping-Verlust (LAN/WAN)** 📖
Ein fehlgeschlagener Ping. Wichtig ist die Unterscheidung nach Ziel: ein
Verlust nur beim WAN-Ziel (außerhalb) bei gleichzeitig erreichbarem
LAN-Ziel deutet auf ein Problem außerhalb des Heimnetzes hin; fallen
beide gleichzeitig aus, deutet das eher auf ein Problem im eigenen Netz
oder einen kompletten Verbindungsabriss hin. Diese Kombination ist eine
der Grundlagen der **Vorfall-Verdikt**-Logik. → KONZEPT.md §5.2, §5.5.

**Poll / Poll-Intervall**
Ein einzelner Messzyklus bzw. der feste zeitliche Abstand zwischen zwei
Messzyklen, in denen das Programm die FritzBox und die Netzwerkziele
abfragt.

**Problembericht-Prinzip**
Das durchgängige Gestaltungsprinzip des Berichts: primär wird gezeigt,
*was nicht in Ordnung war* (Ereignisse, Auffälligkeiten), nicht jeder
einzelne unauffällige Messwert — damit der Bericht auch bei langen
Beobachtungszeiträumen übersichtlich und für Dritte (z. B. den
Internetanbieter) auf den Punkt bleibt.

## Q

**Qualitätsempfehlung**
Ein aus den Qualitätswerten (SNR-Marge, Sync-Rate-Reserve,
Fehlerzähler-Trend) automatisch erzeugter Empfehlungstext im
Statusbericht, z. B. ein Hinweis auf Interleaving bei niedriger
SNR-Marge.

**Qualitätsstufe**
Die dreistufige Einordnung eines Qualitätswerts: gut / grenzwertig /
kritisch.

## R

**Reconnect** 📖
Die WAN-Verbindung wird komplett neu aufgebaut (typischerweise mit neuer
öffentlicher IP-Adresse) — der klassische, vom Provider oft täglich
erzwungene „Zwangstrennung"-Vorgang oder ein durch eine echte Störung
ausgelöster Abriss. Abzugrenzen von **Resync**: beim Reconnect bleibt
die physische DSL-Synchronisierung meist bestehen, nur die
Internetverbindung selbst wird neu aufgebaut; beim Resync muss die
Leitung selbst neu „einrasten". Beide sind neben **Fehler-Burst** und
**Geräte-Neustart** die vier möglichen technischen Kernursachen eines
Vorfalls im Bericht. → KONZEPT.md §1, §3.1, §5.1, §5.5.

**Resync (Neusynchronisation)** 📖
Die physische DSL-Leitung verliert ihre Synchronisierung und muss sich
neu „einrasten" (deutlich einschneidender als ein reiner
**Reconnect**, da währenddessen keinerlei Datenverbindung möglich ist,
auch nicht kurzzeitig). Häufig ein deutlicheres Warnsignal für ein
tatsächliches Leitungsproblem als ein reiner Reconnect. → KONZEPT.md
§1, §3.1, §5.1, §5.5.

**Rückrechnung**
Siehe **Abriss-Zeitpunkt (zurückgerechnet)**.

## S

**SNR-Marge (Störabstand-Marge)** 📖
Der „Sicherheitsabstand" des Empfangssignals zum Rauschpegel, in dB —
je größer, desto stabiler die Leitung gegenüber Störungen. Wird
dreistufig bewertet (gut/grenzwertig/kritisch) und ist die fachliche
Grundlage für die **Interleaving**-Empfehlung: bei niedriger Marge kann
der störsicherere **Datenpfad** sinnvoll sein. Ein plötzlicher
**SNR-Einbruch** wird zusätzlich als eigenständiges Ereignis erkannt. →
KONZEPT.md §5.6.

**Störungs-Marker (manuell / vermutet)** 📖
Ein vom *Nutzer* gesetzter Hinweis „hier habe ich ein Problem bemerkt"
(roter Knopf „Störung jetzt markieren" — optional, da das Programm die
meisten Probleme auch automatisch erkennt). Rein visuell im Bericht
markiert, **ohne jeden Einfluss** auf die automatische Bewertung
(Ampel, Vorfall-Verdikt) — er hilft ausschließlich dabei, den genauen
Zeitpunkt eines subjektiv bemerkten Problems festzuhalten. Nicht zu
verwechseln mit dem **Leitungs-Ereignis** (automatisch erkannt) oder
dem **Anwendungs-Marker** (hält fest, welche Anwendung lief, nicht dass
ein Problem auftrat). → KONZEPT.md §3.1, §5.4, §6.3.

**Sync-Rate / Sync-Rate-Reserve** 📖
Die tatsächlich ausgehandelte Übertragungsgeschwindigkeit der
DSL-Leitung sowie der Abstand zur maximal möglichen Rate. Eine niedrige
Reserve kann sowohl an der Leitungsqualität liegen als auch an einer
bewussten Drosselung durch den Provider — das Programm bewertet die
Reserve, lässt die Ursachenfrage aber bewusst offen, weil sie von außen
nicht sicher unterscheidbar ist. → KONZEPT.md §5.1, §5.6.

## T

**TCP-Port-Erreichbarkeit**
Eine Diagnosefunktion, die prüft, ob ein bestimmter TCP-Port an einem
Ziel erreichbar ist — ergänzend zu reinen Ping-Tests, z. B. für Dienste,
die ICMP blockieren.

**TR-064** 📖
Das standardisierte Fernsteuerungs-/Abfrageprotokoll, über das die
FritzBox ausgelesen wird (Sync-Rate, Fehlerzähler, Ereignisprotokoll
usw.). Rein internes Implementierungsdetail — im Bericht selbst taucht
der Begriff bewusst nicht auf, da er für den Laien-Adressaten des
Berichts ohne Erklärungswert wäre. → KONZEPT.md §2, §4, §5.1.

**Treiber-Aussetzer**
Eine im Windows-Ereignisprotokoll erkannte kurze Aussetzung des
Netzwerktreibers, die zeitlich mit FritzBox-Ereignissen korreliert
werden kann, um zu klären, ob eine beobachtete Störung eher am eigenen
PC als an der Leitung lag.

## U

**Uptime (WAN / Geräte)** 📖
Zwei unterschiedliche, beide von der FritzBox gemeldete Laufzeiten:
die **WAN-Uptime** (seit wann die Internetverbindung ohne Unterbrechung
steht) und die **Geräte-Uptime** (seit wann die FritzBox selbst läuft,
ohne Neustart). Ein Rücksprung der WAN-Uptime allein bedeutet
**Reconnect**, ein Rücksprung *beider* Werte gemeinsam bedeutet
**Geräte-Neustart**. Die WAN-Uptime ist außerdem die Grundlage der
**Abriss-Zeitpunkt**-Rückrechnung. → KONZEPT.md §5.1.

**Überwachungslücke** 📖
Ein Zeitraum, in dem keine verlässliche Messung stattfand (z. B. weil
die FritzBox selbst nicht erreichbar war oder der PC im Ruhezustand
war) — erkennbar am fehlenden **Herzschlag-Messwert**. Wichtige
Abgrenzung: eine Überwachungslücke ist *keine* Aussage über den Zustand
der Leitung während dieser Zeit, sondern eine Aussage über die Messung
selbst — „wir wissen es hier schlicht nicht", nicht „hier war alles in
Ordnung". Der Bericht kennzeichnet Lücken deshalb ausdrücklich getrennt
von störungsfreien Zeiträumen. → KONZEPT.md §5.1, §6.2, §6.3.

## V

**Vorfall / Vorfall-Abschnitt**
Ein im Bericht zusammengefasster Abschnitt, der ein oder mehrere
zeitlich zusammengehörige **Leitungs-Ereignisse** innerhalb eines
**Korrelationsfensters** bündelt und dazu ein **Vorfall-Verdikt**
ausweist.

**Vorfall-Verdikt / Einzel-Verdikt** 📖
Die aus einem **Vorfall** abgeleitete Bewertung — die eigentliche
fachliche Kernaussage des Programms. Mögliche Kategorien reichen von
„Leitung/Provider" (härteste Stufe, erfordert eine Bestätigung z. B.
durch die **Abriss-Zeitpunkt**-Rückrechnung) über „Leitung
grenzwertig" und „Provider-Netz (Verdacht)" bis „Heimnetz". Mehrere
Einzel-Verdikte eines Beobachtungszeitraums werden zu einem
**Gesamt-Verdikt** zusammengefasst. Abgrenzung zum **Leitungs-Ereignis**
siehe dort. → KONZEPT.md §5.5, §6.3.

## W

**WAN / LAN**
WAN (Wide Area Network) bezeichnet die Verbindung nach außen zum
Internetanbieter, LAN (Local Area Network) das eigene Heimnetz
(kabelgebunden oder WLAN). Die Unterscheidung, ob ein Problem WAN- oder
LAN-seitig liegt, ist zentral für die **Vorfall-Verdikt**-Einstufung.

**WLAN-Kanalwechsel**
Ein von der FritzBox selbst ausgelöster Wechsel des WLAN-Kanals,
typischerweise durch **DFS** verursacht (nur 5-GHz-Band) — wird als
eigenständiges, in der Regel unbedenkliches Ereignis erkannt.

---

## Governance- und Projektbegriffe (kurz)

Diese Begriffe betreffen nicht die Fachlogik des Programms, sondern die
Arbeitsweise, mit der es entwickelt wird (siehe
[`Regelwerk/README.md`](Regelwerk/README.md) für das vollständige
Regelwerk).

**EPIC (-Muster)**
Ein grobes Sammelticket für Vorausplanung über mehrere Meilensteine
hinweg, das später — sobald Details bekannt sind — in konkrete
Kind-Tickets zerlegt wird (z. B. EPIC #108, #120, #127).

**G-Regel**
Eine nummerierte, verbindliche Projektregel für die Zusammenarbeit
zwischen Mensch und KI-Agent (z. B. G3 „nie direkt auf main pushen",
G19 „EXE-Realtest bei prozessnahen Änderungen") — festgehalten in
[`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md).

**Meilenstein**
Ein klar abgegrenzter Entwicklungsabschnitt des Projekts (aktuell 11,
siehe KONZEPT.md §8), dem Tickets zugeordnet werden.

**Retrospektive**
Ein dokumentierter Rückblick nach einem oder mehreren Meilensteinen:
was hat sich bewährt, was musste angepasst werden — mündet jeweils in
neue oder präzisierte G-Regeln.

**Ticket / Branch / MR (Merge Request)**
Der Standard-Entwicklungsworkflow dieses Projekts: jede Änderung
entsteht in einem eigenen Redmine-Ticket, auf einem eigenen
Git-Feature-Branch, und wird über eine GitLab-Merge-Request in den
Hauptzweig übernommen.
