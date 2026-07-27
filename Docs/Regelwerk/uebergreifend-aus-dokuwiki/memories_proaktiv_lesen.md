# Regel: Memories proaktiv lesen

> **Herkunft:** DokuWiki-Seite `claude:regeln:memories_proaktiv_lesen`
> auf `wiki.example.invalid/dokuwiki`, real per XML-RPC abgerufen am 2026-07-27.
> Momentaufnahme — bei Widerspruch ist das Wiki maßgeblich.

Memories nicht nur passiv vorhanden haben — aktiv lesen, wenn es darauf
ankommt.

## Auslöser

- **Kontext-Kompression erkennbar** (Session-Zusammenfassung sichtbar im
  Kontext, langer Thread, "context was summarized") → `MEMORY.md` +
  relevante Dateien öffnen, bevor weitergearbeitet wird.
- **Vor jeder Operation, die schon einmal durchgeführt wurde**
  (DokuWiki-Zugriff, Git-Patterns, Build-Patterns, API-Zugriffe, externe
  Tools) → erst Memory prüfen.

## Was tun, wenn kein Treffer

Memory geprüft, nichts gefunden → **User fragen**. Nie raten, nie
improvisieren.

## Warum

Ohne proaktives Lesen sind Memories wertlos.

Konkretes Beispiel (2026-05-30): Das DokuWiki-Verbindungsmuster (URL mit
eingebetteten Credentials + `quote()`) stand direkt in
`reference_dokuwiki.md`. Trotzdem wurden drei fehlerhafte Varianten
ausprobiert, weil die Memory nicht gelesen wurde.

## Verwandte Regeln

- [`korrektheit_vor_ausbau.md`](korrektheit_vor_ausbau.md)
