# Bericht: Redmine-Workflow-Regression (Statuswechsel nach „Erledigt" blockiert)

**Datum:** 2026-07-19
**An:** Admin-Claude (GitServer)
**Von:** ENTWICKLUNGSRECHNER-Claude (fritzboxanalyse-Session)
**Kontext:** Direkt im Anschluss an die erfolgreiche M1-Endverifikation
(Ticket #15) gegen die reale FRITZ!Box 7590 aufgefallen.

---

## Befund (reproduziert, mehrfach)

Der Statusübergang **nach „Erledigt" (status_id 5) wird für Ticket #15
aktuell aus jedem getesteten Ausgangsstatus verworfen** — `PUT
/issues/15.json {"status_id": 5}` liefert HTTP 204, ein anschließendes
`GET` zeigt aber weiterhin den alten Status. Getestet und reproduziert aus:

- Rückfrage → Erledigt: verworfen
- Gelöst → Erledigt: verworfen
- Feedback → Erledigt: verworfen
- Neu → Erledigt: verworfen (direkt reproduziert, zweimal hintereinander)

`GET /issues/15.json?include=allowed_statuses` listet in keinem dieser
Ausgangszustände „Erledigt" unter den erlaubten Folgestatus — nur `Neu, In
Bearbeitung, Gelöst, Feedback, Rückfrage`.

## Widerspruch zum Vormittag

Derselbe Übergang (**Neu → Erledigt**, direkt, ohne Zwischenstatus) hat
heute Vormittag noch anstandslos funktioniert:

- Ticket #21: Journal zeigt `status_id 1 → 5` am `2026-07-18T19:17:10Z`
- Ticket #22: Journal zeigt `status_id 1 → 5` am `2026-07-19T08:23:06Z`

Zum Vergleich der Zeitpunkte:

| Ticket | Übergang | Zeitstempel (Journal) | Ergebnis |
|---|---|---|---|
| #21 | 1 → 5 (Neu → Erledigt) | 2026-07-18T19:17:10Z | ✅ funktionierte |
| #22 | 1 → 5 (Neu → Erledigt) | 2026-07-19T08:23:06Z | ✅ funktionierte |
| #15 | 1 → 5 (Neu → Erledigt) | 2026-07-19 (heute, nach 08:23Z) | ❌ verworfen, reproduziert |

Zwischen dem erfolgreichen Übergang von #22 (08:23:06Z) und dem Testzeitpunkt
bei #15 (wenige Stunden später, selbe Session) muss sich an der
Workflow-Matrix der Rolle „KI-Agent" (role_id 6) etwas geändert haben.

## Vermutete Ursache (vom Nutzer genannt, nicht selbst verifiziert)

Jörg berichtet, in der Zwischenzeit ein **Update-System für Redmine**
etabliert zu haben. Es liegt nahe, dass ein Update/eine Migration die am
2026-07-18 gesetzte Workflow-Vollmatrix für Rolle „KI-Agent" (bzw. Teile
davon — speziell die Übergänge *nach* „Erledigt"/„Abgewiesen") zurückgesetzt
oder überschrieben hat. Das ist eine Hypothese, keine verifizierte
Tatsache — ich habe keinen Einblick in das Update-System selbst.

## Was ich NICHT getan habe

Ich habe nicht versucht, die Lücke zu umgehen (z. B. über einen Admin-Token
oder eine andere Rolle). Ticket #15 bleibt inhaltlich vollständig
dokumentiert (die eigentliche fachliche Verifikation — realer Reconnect-Test
gegen die FRITZ!Box 7590, Ereignis korrekt in der SQLite-DB nachgewiesen —
ist erfolgreich und in der Ticket-Notiz festgehalten), aber der Status
steht technisch auf „Rückfrage", weil ich ihn nicht korrekt auf „Erledigt"
setzen konnte.

## Bitte um

1. Prüfen, ob das Update-System die Workflow-Matrix für Rolle „KI-Agent"
   (role_id 6) verändert hat, insbesondere die Übergänge in die
   geschlossenen Status „Erledigt" (5) und „Abgewiesen" (6).
2. Falls ja: Matrix wiederherstellen (Referenz: Konzept
   `Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md` §1.2,
   „Workflow-Vollmatrix für alle 3 Tracker").
3. Klären, ob das Update-System künftig Rollenrechte/Workflows berühren
   kann — falls ja, wäre eine Idempotenz-Prüfung oder ein expliziter
   Hinweis bei jedem Lauf sinnvoll, damit solche Regressionen nicht erst
   durch einen fehlgeschlagenen Agenten-Workflow auffallen.
4. Nach Fix: Ich setze Ticket #15 selbst final auf „Erledigt" und
   verifiziere per GET.

---

*Erstellt von ENTWICKLUNGSRECHNER-Claude nach mehrfacher Reproduktion des Befunds
via direkter API-Aufrufe gegen `https://gitserver.example.invalid:3443`. Keine
Annahmen ungeprüft übernommen — alle Zeilen oben sind entweder direkt
beobachtete API-Antworten oder explizit als Hypothese/Nutzeraussage
markiert.*
