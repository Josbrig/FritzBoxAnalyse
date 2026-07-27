# Regel: Korrektheit vor Ausbau

> **Herkunft:** DokuWiki-Seite `claude:regeln:korrektheit_vor_ausbau` auf
> `wiki.example.invalid/dokuwiki`, real per XML-RPC abgerufen am 2026-07-27.
> Momentaufnahme — bei Widerspruch ist das Wiki maßgeblich.
>
> **Relevanz für FritzBoxAnalyse:** Diese Regel stammt ursprünglich aus
> einem Signalverarbeitungs-/Codegenerator-Kontext, das zugrunde
> liegende Prinzip wird in diesem Projekt aber real gelebt — siehe
> `KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`, Regel **G16**
> ("Live-Verifikation jeder Einzelannahme"), entstanden in der dritten
> Retrospektive nach sechs real gefundenen Abweichungen zwischen
> Ticket-Annahme und tatsächlichem Systemverhalten.

Nach der ersten funktionierenden Implementierung einer
Berechnungskomponente sofort gegen eine **unabhängige Referenz**
verifizieren — bevor weitere Varianten, Backends oder Optimierungen
darauf aufgebaut werden.

## Warum

Phasen- und TODO-Strukturen verleiten dazu, Tests ans Ende zu schieben.
Fehler auf unverifizierter Basis vervielfältigen sich über alle
Varianten.

Konkretes Beispiel (digitalfilterdesign, 2026-05-30): fidgen — 8
Sprachgeneratoren gebaut, bevor der erste numerische Test existierte.
Der Beweis, dass Koeffizientenextraktion und Direct-Form-II korrekt
sind, hätte nach dem **ersten** Generator kommen müssen.

## Anwendung

Gilt für:

- Codegeneratoren (erster Generator → sofort Ausgabe gegen Referenz
  prüfen)
- Parser (erster Parse-Baum → sofort gegen bekanntes Fixture
  vergleichen)
- Numerische Algorithmen (erste Implementierung → gegen Bibliothek oder
  Handrechnung)
- Protokoll-Decoder (erstes dekodiertes Paket → gegen Referenz-Decoder)
- Signal-Prozessoren (erste Filterimplementierung → gegen etabliertes
  Tool)

"Unabhängige Referenz" kann sein: eine andere Bibliothek, eine naive
Referenzimplementierung, handgerechnete Werte, ein etabliertes
CLI-Tool.

## Abgrenzung

Die Regel betrifft **Berechnungskomponenten** (Ergebnis muss
numerisch/funktional korrekt sein). Für reine Scaffolding-Arbeit
(CMakeLists, CLI-Parser, Dateiausgabe) gelten normale Build+Test-Gates.
