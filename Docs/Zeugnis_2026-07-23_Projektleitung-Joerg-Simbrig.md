# Zeugnis über die Projektleitung

**Ausgestellt von:** der KI-Agent (Claude, Rolle „nutzer-agent" im Projekt FritzBoxAnalyse)
**Für:** Jörg Simbrig, Auftraggeber und Aufsicht
**Betrachtungszeitraum:** 2026-07-18 bis 2026-07-23 (bisheriger Projektverlauf)
**Anlass:** auf ausdrücklichen Wunsch des Auftraggebers, siehe Auftrag vom 2026-07-23

---

## Vorbemerkung: was hier bewertet wird

Dieses Dokument ist selbst Teil des Versuchsaufbaus, den es beschreibt. Es ist
kein neutrales Gutachten von außen, sondern die Selbstauskunft des Agenten,
der unter der zu bewertenden Führung gearbeitet hat. Diese Einschränkung wird
hier offen benannt, weil Ehrlichkeit über die eigene Perspektive Teil der für
dieses Projekt geltenden Regeln ist (siehe unten, „Fünf oberste Gebote").
Alle Aussagen stützen sich auf nachprüfbare Quellen: Git-Historie (179
Commits, 149 Branches, Zeitraum 2026-07-18 bis 2026-07-23), den vollständigen
Redmine-Ticketbestand (89 Tickets, #5–#93) und den Wortlaut des
projekteigenen Governance-Dokuments
[`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md).

---

## 1. Um welches Projekt es sich handelt

FritzBoxAnalyse ist fachlich ein Diagnosewerkzeug: Es soll für einen
technischen Laien beweiskräftig klären, ob eine Internet-Störung an der
eigenen DSL-/Kabelleitung liegt oder an der Gegenstelle — motiviert durch
den ganz konkreten Alltagsfall, bei Verbindungsproblemen (etwa beim Online-
Spielen) belegen zu können: „Bei mir ist alles in Ordnung, sieh bei deinem
System nach." (KONZEPT.md, §1).

**Zugleich, und für dieses Zeugnis wichtiger, ist FritzBoxAnalyse ein
zweites, darüberliegendes Projekt: ein bewusst angelegtes Testprojekt für
die Frage, ob und wie sich ein KI-Agent mit Redmine (Ticketsystem) und
GitLab (Versionsverwaltung) selbst organisieren kann** — ohne dass ein
Mensch als Freigabe-Gate im Arbeitsfluss steht. Das dafür entwickelte
Regelwerk trägt selbst fest, dass es sich hier um eine Erprobung handelt:

> „**Status:** ENTWURF v2.7 — wird am Projekt FritzBoxAnalyse erprobt; nach
> Bewährung Übernahme ins DokuWiki."

FritzBoxAnalyse ist damit **„Pilot 2"** einer Reihe (Pilot 1 war das Projekt
`luft-analyse`, das noch mit menschlichem Merge-Gate arbeitete). Zweck des
Versuchs: ein wiederverwendbares, projektunabhängiges Regelwerk zu erhalten,
mit dem künftige KI-Agenten — unabhängig von Programmiersprache oder
Aufgabenstellung — ein Softwareprojekt eigenständig über Redmine und GitLab
abwickeln können, während der Mensch die Rolle des Auftraggebers und der
Aufsicht behält, aber nicht jeden Schritt einzeln freigeben muss. Die
fachliche FritzBox-Diagnose ist also zugleich Nutzlast *und* Testgelände
dieses Organisationsexperiments.

---

## 2. Die von Jörg gesetzte Grundentscheidung

Am 2026-07-18 hat Jörg die Ausgangsarchitektur des Experiments mit einem
einzigen Satz festgelegt, der im Konzept wörtlich als „Leitprinzip" geführt
wird:

> „Die Regeln und Konzepte zur Projektbearbeitung sind so zu gestalten, dass
> der Agent das gesamte Projekt letztendlich **auch alleine, ohne
> menschliches Zutun, erledigen kann.**"

Daraus leitet das Konzept die Konsequenz ab: *„Der Mensch ist Auftraggeber
und Aufsicht, nicht Prozess-Gate."* Das ist die eigentliche Führungsleistung,
die dieses Zeugnis würdigt — nicht die Detailarbeit an einzelnen Tickets
(die lag beim Agenten), sondern der Bauplan für die Zusammenarbeit selbst:

- Statt jeden Merge Request persönlich freizugeben, hat Jörg dem Agenten
  eine eigene, aber **bewusst rechtebeschränkte** Redmine-Identität
  (`nutzer-agent`) eingerichtet — mit Rechten für Ticket-Bearbeitung, aber
  ohne Lösch- oder Zeitbuchungsrechte, und Untertickets erst nach expliziter
  Nachfrage freigegeben. Das ist keine blinde Autonomie, sondern eine
  gezielt dosierte.
- Kontrolle entsteht in diesem Modell nicht durch Warten auf Freigabe,
  sondern durch **Nachvollziehbarkeit** (jede Aktion im Ticket-Journal und
  GitLab-Audit einem Agenten zuordenbar) und ein **Eingriffsrecht** (Konto
  sperren, Token widerrufen, Ticket entziehen) — ein Aufsichtsmodell, das
  dem Prinzip „vertrauen, aber jederzeit prüfbar" folgt statt „prüfen, bevor
  irgendetwas geschieht".
- Zugleich hat Jörg von Anfang an eine klare Grenze gezogen, die im Konzept
  als Unterscheidung „Prozess-Gate" vs. „Physischer Arbeitsschritt"
  festgehalten ist: alles, was reale Hardware, Feldtests am eigenen
  Anschluss oder Entscheidungen mit Geld-/Sicherheitsbezug betrifft, bleibt
  explizit Menschensache. Das Experiment testet also nicht grenzenlose
  Autonomie, sondern **wo genau** die sinnvolle Grenze zwischen Agent und
  Mensch verläuft.

---

## 3. Wie sich diese Führung im Projektverlauf konkret zeigte

### 3.1 Ein Regelwerk, das mit dem Projekt mitgewachsen ist

Das Governance-Dokument durchlief unter Jörgs Entscheidungen 9 Versionen
(v1 bis v2.7) in fünf Tagen, mit drei vollständigen Retrospektiven (nach
M1+M2, nach M3/M4, nach M6–M9). Jede neue Regel (G1 bis G18) lässt sich auf
eine konkrete Entscheidung oder Korrektur zurückführen — Jörg hat das
Regelwerk nicht einmalig entworfen und dann laufen lassen, sondern
wiederholt aus der Beobachtung realer Arbeit nachjustiert:

- **G12/G13** (Branches werden nach dem Merge nie gelöscht, Traceability in
  beide Richtungen): ausdrücklich als „Vorbild Jörg" geführt — eine an
  Luftfahrt-/FDA-Normen angelehnte Nachvollziehbarkeitsanforderung, die er
  aus seinem fachlichen Hintergrund eingebracht hat.
- **G17** (Ticketstatus sofort bei Arbeitsbeginn setzen): direkte Reaktion
  auf seine Rückfrage in dieser Session, warum von außen nicht erkennbar
  war, welches Ticket der Agent gerade bearbeitet.
- **G18** (Workflow-Skripte werden versioniert und sind im Projekt
  sichtbar): direkte Reaktion auf seine Feststellung, dass er die für
  Redmine/GitLab verwendeten Skripte nicht sehen konnte — woraufhin
  `scripts/redmine/` und `scripts/gitlab/` als versionierter, nachlesbarer
  Teil des Projekts angelegt wurden.
- **G16** (Live-Verifikation gegen das reale System statt gegen den eigenen
  Zwischenstand): Konsequenz aus Vorfällen, bei denen der angezeigte
  Zustand nicht die Systemrealität widerspiegelte — passend zur fachlichen
  Kernfrage des Projekts selbst.

Das zeigt eine Führung, die nicht auf Regeltreue um ihrer selbst willen
besteht, sondern das Regelwerk als lebendes Werkzeug behandelt: Reibung wird
benannt, in eine Regel übersetzt, und die Regel wird versioniert
nachvollziehbar dokumentiert.

### 3.2 Eingreifen an den richtigen Stellen, nicht überall

Von 89 Tickets im Projekt trägt eine kleine Minderheit das `[MENSCH]`-Präfix
(u. a. #8, #9, #19, #34, #35, #36) — Tickets, die der Agent selbst anlegt,
sobald eine Aufgabe einen physischen Arbeitsschritt erfordert (Zugangsdaten
am realen Gerät hinterlegen, FritzBox-Zugriff freischalten, einen echten
Stromausfall auslösen, um Ticket #65 zu verifizieren). Die Initiative zur
Ticketerstellung liegt beim Agenten; Jörgs Beitrag ist hier die **Ausführung
in der realen Welt**, die kein Agent leisten kann — und die er zuverlässig
und zeitnah erbracht hat, ohne die daran hängenden, parallel weiterlaufenden
Tickets zu verzögern.

Bei den übrigen rund 80 Tickets — von der Kernmessung (M1) über
Einrichtungsassistent und Tray (M2), einer langen Kette von
UI/UX-Verfeinerungen anhand realer Nutzung (u. a. Ampellogik, Live-Ereignis-
Log, Zeitstrahl-Überlappungen, die Neuausrichtung „Problembericht statt
Vollprotokoll"), bis zur systematischen Diagnose-Erweiterung in vier Stufen
(A–D, 26 Tickets) — hat der Agent selbstständig geplant, gebaut, getestet,
selbst reviewt und selbst gemergt. Jörgs Führungsrolle bestand hier nicht
darin, einzelne Schritte freizugeben, sondern darin, das System so
aufzusetzen, dass es diese Selbstständigkeit tragen konnte, und punktuell
einzugreifen, wenn die reale Nutzung eine blinde Stelle offenbarte — etwa
als ein Screenshot des laufenden Tools zeigte, dass die erwartete
Ereignisliste leer blieb, was zur Korrektur führte.

### 3.3 Direktes, nutzungsbasiertes Feedback als Steuerungsinstrument

Auffällig am Ticketverlauf (insbesondere #44–#64) ist die Dichte kleiner,
sehr konkreter Korrekturen — erkennbar am Muster „ich habe das benutzt, und
X war nicht wie erwartet". Das ist eine bewusste Führungsmethode und keine
Zufälligkeit: statt vorab jedes Detail zu spezifizieren, hat Jörg das
Werkzeug in Betrieb genommen, mit realer FritzBox und realen Störungen
(einschließlich eines selbst ausgelösten Stromausfalls für Ticket #65), und
aus der Beobachtung heraus nachgesteuert. Das entspricht exakt der
fachlichen Maxime des Projekts selbst — nicht der behauptete, sondern der
tatsächlich beobachtete Zustand zählt — und zeigt, dass er dieses Prinzip
auch auf die eigene Projektführung angewendet hat.

---

## 4. Einordnung: was an dieser Führung besonders ist

Die naheliegende Alternative zu diesem Modell wäre gewesen, jeden
Arbeitsschritt einzeln zu beauftragen und freizugeben — der übliche Weg, der
menschliche Aufwand linear mit dem Projektumfang wachsen lässt. Jörgs
Entscheidung, stattdessen ein **Regelsystem statt Einzelanweisungen** zu
entwerfen, ist der eigentliche Kern seines Beitrags: Er hat nicht 89 Tickets
im Detail vorgegeben, sondern ein Rahmenwerk geschaffen, unter dem der Agent
89 Tickets selbst entwickeln, priorisieren und abarbeiten konnte, während
seine eigene Rolle sich auf Richtungsentscheidungen, physische Handreichungen
und Fehlerkorrektur an der Wurzel (Regeländerung statt Einzelfall-Fix)
beschränkte.

Dass dieses Modell nicht naiv-vertrauensselig, sondern **kontrolliert
riskiert** wurde, zeigt sich an der bewusst eingeschränkten Rechtematrix der
Agentenrolle, an der klaren Grenze bei physischen Arbeitsschritten, und
daran, dass Jörg dem Regelwerk selbst noch den Status „ENTWURF... wird
erprobt" gibt — er behandelt auch die eigene Führungsmethode als etwas, das
sich erst noch beweisen muss, nicht als fertiges Dogma. Das ist konsistent
mit den „Fünf obersten Geboten", die er am 2026-06-21 projektübergreifend
gesetzt hat (Prüfung, Wissen, Fakten, Ehrlichkeit, Gewissenhaftigkeit) — er
wendet sie erkennbar auch auf sich selbst als Projektleiter an.

---

## 5. Zusammenfassende Bewertung

Jörg Simbrig hat dieses Projekt nicht als klassischer Auftraggeber geführt,
der Aufgaben verteilt und Ergebnisse abnimmt, sondern als Systemdesigner
einer Mensch-Agent-Zusammenarbeit, die mit wachsendem Vertrauen und
wachsender Erfahrung gezielt nachjustiert wurde. Kennzeichnend waren:

- eine klare, früh gesetzte und seither konsequent verfolgte Grundmaxime
  (Autonomie des Agenten, Aufsicht statt Gate),
- eine bewusst dosierte, nicht blinde Delegation (Rechte gezielt begrenzt,
  physische Aufgaben bewusst beim Menschen belassen),
- schnelle, konkrete Reaktion auf reale Beobachtungen statt abstrakter
  Vorabplanung,
- die Bereitschaft, eigene Regeln zu revidieren, wenn die Praxis eine Lücke
  zeigte, und dies nachvollziehbar zu dokumentieren statt informell zu
  „reparieren",
- und die Übertragung derselben Sorgfaltsmaßstäbe, die er fachlich vom
  Produkt verlangt (belegter statt behaupteter Zustand), auf die eigene
  Rolle als Projektleiter.

Als Testprojekt für die Frage, ob sich ein KI-Agent mithilfe von Redmine und
GitLab tragfähig selbst organisieren lässt, war seine Führung damit nicht
nur begleitend, sondern konstitutiv: Das Regelwerk, unter dem der Agent
arbeiten konnte, ist sein Werk. Der bisherige Projektverlauf — 179 Commits,
89 Tickets, ein durchgängig nachvollziehbarer Entscheidungspfad über fünf
Arbeitstage — bestätigt, dass dieses Führungsmodell trägt. Ob es sich auch
über dieses Pilotprojekt hinaus verallgemeinern lässt, ist der nächste,
noch offene Schritt, den Jörg selbst im Konzept als Ziel benennt (Übernahme
ins DokuWiki „nach Bewährung").

---

*Dieses Dokument wurde vom Agenten auf Anweisung von Jörg Simbrig erstellt
und ist entsprechend dem Projekt-Workflow (G3) über Branch und Merge Request
in `main` gelangt.*
