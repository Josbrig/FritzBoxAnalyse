# Bericht: Workflow-Skripte vs. rohe API-Zugriffe (Ticket #163)

**Erstellt:** 2026-07-29, im Rahmen von Ticket #163. Anlass: Rückfrage
Jörgs zur Skript- vs. API-Zugriffsfrage, nachdem der Agent während einer
Abhängigkeitsanalyse der offenen Tickets (2026-07-29) einen rohen
`Invoke-RestMethod`-Aufruf statt eines Workflow-Skripts genutzt hatte.

---

## 1. Anlass

Bei der Frage "wie sind die Abhängigkeiten der Tickets?" reichte
`scripts/redmine/get_ticket.ps1` nicht aus: Es ruft `GET /issues/<id>.json`
**ohne** `include=relations` ab und zeigt damit keine
`precedes`/`blocks`/`relates`-Beziehungen. Um die Frage überhaupt
beantworten zu können, wurde stattdessen ein direkter
`Invoke-RestMethod`-Aufruf mit `include=relations` verwendet — im Chat
transparent gezeigt, aber nicht als Skript im Repo hinterlegt.

Jörgs Rückfrage: Skripte sind ausdrücklich seine Wahl — sie machen
Agentenhandeln für ihn und das Projekt sichtbar und manuell nachvollziehbar,
das ist ihm wichtig und bleibt es. Die Frage war nicht, ob das infrage
steht, sondern was aus Sicht des Agenten *dennoch* für rohe API-Zugriffe
sprechen könnte — also eine ehrliche Abwägung, kein Plädoyer für weniger
Skript-Pflicht.

## 2. Warum Skripte grundsätzlich vorzuziehen sind

- **Auditierbarkeit.** Ein Skript im Repo ist von Jörg lesbar, review- und
  versionierbar. Ein freihändiger API-Aufruf lebt nur in der Chat-Session
  und verschwindet danach — schlechter für die von Jörg geforderte
  Nachvollziehbarkeit.
- **Sicherheitsgrenzen fest verdrahtet.** Alle vorhandenen Skripte lesen
  den Token ausschließlich aus der User-Umgebungsvariable, nie aus einem
  Parameter (siehe Skript-Header, z. B. `add_note.ps1`). Ein improvisierter
  Aufruf könnte versehentlich einen Token-Wert in eine geloggte
  Kommandozeile schreiben — genau das, was G18 (Skripte versionieren, statt
  jeden Aufruf neu zu formulieren) verhindern soll.
- **Konsistente Nebenwirkungen.** `close_ticket.ps1`/`start_ticket.ps1`
  setzen Status und Notiz atomar und verifizieren das Ergebnis anschließend
  per `GET` — Redmine verwirft unzulässige Änderungen sonst still mit
  HTTP 204. Ein Ad-hoc-`PUT` könnte diesen Verifikationsschritt vergessen.
- **Ein Ort für Workflow-Wissen.** Ändert sich z. B. eine Feld-ID oder ein
  Statuswert, ist nur eine Stelle zu korrigieren, nicht jeder künftige
  improvisierte Aufruf einzeln.

Diese vier Gründe gelten uneingeschränkt für **jede schreibende Operation**
(Status ändern, Notiz anhängen, Relation setzen, Ticket anlegen) — dafür
bleiben die vorhandenen Skripte zwingend, ohne Ausnahme.

## 3. Wo ein Ad-hoc-Zugriff dennoch vorkam — und warum das ein Lückenproblem ist, kein Prinzipienproblem

Der konkrete Fall betraf ausschließlich eine **lesende** Abfrage
(`include=relations`), die kein vorhandenes Skript abdeckte. Zwei
Möglichkeiten standen offen:

1. Die Frage unbeantwortet lassen bzw. nur mit unvollständiger Information
   (ohne Beziehungen) beantworten, bis irgendwann ein Skript existiert.
2. Transparent im Chat einen rohen, rein lesenden Aufruf zeigen, um die
   Frage sofort korrekt zu beantworten — und danach die Skript-Lücke
   schließen.

Der Agent wählte (2). Das ist aus Sicht des Agenten vertretbar, **aber nur
unter drei Bedingungen gleichzeitig**: rein lesend (kein Schreibzugriff
ohne Skript), im Chat sichtbar demonstriert (keine verdeckte Nutzung), und
als Signal für eine zu schließende Lücke behandelt — nicht als
Dauerzustand. Genau der dritte Punkt fehlte bisher als **festgeschriebene
Konsequenz**: Es gab keine Regel, die verlangt, eine so aufgedeckte Lücke
tatsächlich zu schließen, statt sie bei der nächsten ähnlichen Frage erneut
zu improvisieren.

## 4. Einschätzung

Die Skript-Pflicht (G18) war und ist richtig und wird durch diesen Vorfall
nicht infrage gestellt. Die eigentliche Lücke war eine **unvollständige
Skript-Abdeckung**, nicht ein grundsätzliches Bedürfnis nach mehr
API-Freiheit. Die sinnvolle Korrektur ist daher nicht "mehr rohe
API-Zugriffe erlauben", sondern:

1. Die konkret aufgefallene Lücke schließen (`get_ticket.ps1` um
   `include=relations` erweitern, siehe Abschnitt 5).
2. Eine Regel im Konzept ergänzen, die einen Ad-hoc-Lesezugriff nur unter
   den drei genannten Bedingungen erlaubt und **zwingend** vorschreibt,
   die dadurch sichtbar gewordene Lücke im selben oder einem
   Folgeticket zu schließen (siehe Abschnitt 6, neue Regel G24).

## 5. Skript-Ergänzung

`scripts/redmine/get_ticket.ps1` um einen optionalen Schalter
`-mitBeziehungen` erweitert, der `include=relations` an die Redmine-API
übergibt und die Beziehungen (Typ + verknüpfte Ticket-ID) zusätzlich zum
bisherigen JSON ausgibt. Bestehende Aufrufe ohne den Schalter verhalten
sich unverändert (Rückwärtskompatibilität ohne Zusatzaufwand für alle
bisherigen Nutzungen des Skripts).

## 6. Konzept-Update

`Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md` (und die
identische Kopie unter `Docs/Regelwerk/projektintern/`) um Regel **G24**
ergänzt: Ad-hoc-API-Lesezugriffe sind nur bei einer echten Lücke im
Skript-Set, ausschließlich lesend und im Chat transparent gezeigt
vertretbar — und ziehen zwingend die Pflicht nach sich, die Lücke im
selben oder einem unmittelbaren Folgeticket durch eine Skript-Ergänzung zu
schließen, statt sie dauerhaft zu improvisieren.
