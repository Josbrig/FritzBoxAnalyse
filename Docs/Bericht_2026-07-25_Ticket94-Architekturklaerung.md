# Bericht: Von Ticket #94 zur Architekturklärung §5.4/§5.5 (2026-07-25)

**Anlass:** Ticket #94 ("Bericht: Verdikt-Text überzeichnet Beweisstärke bei
bloßem Ping-Verlust-Verdacht") sollte zunächst als einfache Textkorrektur in
`korrelation.py` umgesetzt werden. Die Bearbeitung deckte dabei eine
tiefere fachliche Lücke im bisherigen Konzept auf.

## Ursprünglicher Ticket-Befund

Im simulierten Feldtest (Power-Cycle-Test, Ticket #37, 2026-07-24) erhielten
drei frühe `stoerung_vermutet`-Marker (14:07:26–14:07:29, ausgelöst durch
reinen Ping-Verlust) im Bericht denselben harten Text „ist ein Fall für
deinen Internetanbieter" wie der erst 77 Sekunden später eintretende,
TR-064-bestätigte Reconnect (14:08:43) — obwohl zum frühen Zeitpunkt noch
kein bestätigter Reconnect vorlag.

## Verlauf der Klärung

1. **Erster Lösungsversuch** (verworfen): Unterscheidung nach zeitlicher
   Reihenfolge Marker→Reconnect. Verworfen, weil ein bestehender Test
   (`test_prioritaet_reconnect_schlaegt_pingverlust`, Reconnect 1s nach dem
   Marker) laut Akzeptanzkriterium (b) weiterhin harten Text erwarten muss.
2. **Zweiter Lösungsversuch** (verworfen): Unterscheidung nach Marker-Typ
   (`stoerung_manuell` vs. `stoerung_vermutet`). Verworfen nach Rückfrage:
   Der reale Ticket-Fall betraf bereits `stoerung_vermutet` (automatisch,
   zeitlich exakt) — eine Sonderbehandlung nach Marker-Typ hätte diesen
   Fall gar nicht erfasst.
3. **Grundsatzklärung durch Jörg:** Der `stoerung_manuell`-Button (Klick auf
   „Störung jetzt markieren") ist **kein zuverlässiger Zeitanker**. Der
   Nutzer sitzt in aller Regel nicht durchgehend am PC, wird durch das
   Problem bei einer anderen Tätigkeit gestört, versucht zunächst selbst zu
   reagieren/das Problem zu beheben, und markiert erst mit unbestimmtem,
   variablem Abstand. Der Marker bedeutet nur: „hier vermutet ein Mensch
   rückblickend eine Störung" — mehr nicht.
4. **Weiterführende Grundsatzentscheidung:** Das Tool ist als **autonomes**
   Leitungsüberwachungstool konzipiert — der Nutzer soll gerade nicht
   dauerhaft davor sitzen müssen, um Probleme zu erkennen; würde er das
   wollen, bräuchte er das Tool nicht. Die automatische Erkennung/Bewertung
   der Leitungsqualität muss deshalb **vollständig unabhängig von jedem
   Marker** funktionieren — auch von `stoerung_vermutet`, das bislang
   ebenfalls als Ausgangspunkt der Korrelation diente. Marker (beide Typen)
   werden auf eine **rein visuelle Annotation** im Bericht zurückgestuft,
   ohne jeden Einfluss auf Ampel/Klartext.

## Ist-Zustand des Codes vor dem Umbau (verifiziert 2026-07-25)

Diese Bestandsaufnahme wurde nach einer Prüfung nachgetragen (siehe
[`Pruefnotiz_2026-07-25_Konzept-v210-Aenderung.md`](Pruefnotiz_2026-07-25_Konzept-v210-Aenderung.md)),
weil der ursprüngliche Berichtstext den Umfang des Umbaus ungenau darstellte.

- **Die geforderte Autonomie besteht funktional bereits — über einen
  Zwischenschritt.** `monitor.py:822-825` erzeugt bei jedem auslösenden
  Leitungs-Ereignis automatisch ein `STOERUNG_VERMUTET`, ausdrücklich
  unabhängig von menschlichem Zutun. Die Formulierung, `korrelieren()` sei
  „komplett markerzentriert aufgebaut", ist daher ungenau: Die Iteration
  läuft zwar über `_STOERUNGS_TYPEN`, aber `stoerung_vermutet` ist technisch
  bereits ein automatischer Analyse-Trigger, kein menschlicher Hinweis. Der
  Umbau ist damit **kleiner als zunächst dargestellt** — er ersetzt ein
  Proxy-Ereignis durch die direkte Auswertung der Leitungs-Ereignisse.
- **Echte Ist-Lücke, die der Umbau schließt:** `STOERUNGSVERDACHT_TYPEN`
  (`ereignisse.py:58-64`) enthält nur `RECONNECT`, `PING_VERLUST_WAN` und
  `PING_VERLUST_LAN`. **`RESYNC` und `FEHLERBURST` fehlen**, obwohl beide in
  §5.5 eigene Verdikt-Zeilen besitzen. Konsequenz heute: Ein Resync ohne
  begleitenden Reconnect erzeugt keinen Vorfall und erscheint nie in der
  Verdikt-Tabelle; dasselbe gilt für einen Fehler-Burst. Das ist der
  konkrete, belegbare Nutzen des Umbaus.
- **`bericht.py` ist mitbetroffen.** `bericht.py:955-961` dokumentiert
  ausdrücklich, dass Vorfall-Marker *nicht* in die Leitungs-Ereignis-Reihe
  des Zeitstrahls gehören, „da sie bereits über `verdikt.einzelverdikte`
  abgedeckt sind". Nach dem Umbau kehrt sich diese Beziehung um: Marker
  werden zur eigenständigen visuellen Annotation, Einzelverdikte entstehen
  aus den Leitungs-Ereignissen.

## Ergebnis

- **KONZEPT.md §5.4/§5.5 überarbeitet** (Stand v2.10): Störungs-Marker sind
  reiner visueller Hinweis auf der Zeitachse des Berichts. Die
  Leitungsbewertung läuft durchgehend, ereignisgetrieben über den gesamten
  Auswertungszeitraum — jedes Leitungs-Ereignis erzeugt eigenständig einen
  bewerteten Vorfall-Abschnitt, unabhängig von jedem Marker.
- **Kausalitätsprüfung neu gefasst:** Der harte „Leitung/Provider"-Text ist
  nur Ereignissen vorbehalten, bei denen ein Resync/Reconnect **zeitlich
  unmittelbar** demselben Ping-Verlust-Ereignis zuzuordnen ist (technische
  Kausalität), nicht bereits dann, wenn irgendwo im weiteren
  Auswertungszeitraum zusätzlich ein Resync/Reconnect auftrat.
- **Ticket #94 (Text-Korrektur) ist damit durch einen größeren
  Architektur-Umbau abgelöst.** Die konkrete Umsetzung
  (`korrelation.py`-Umbau: ereignisgetriebene statt markergetriebene
  Vorfall-Erzeugung, Marker-Annotation im Bericht) folgt als eigenes
  Ticket/Epic in Redmine, mit expliziter Relation zu #94.

## Lehre für künftige Ticket-Bearbeitung

Eine als reine Text-/Formulierungskorrektur eingestufte Aufgabe kann bei
genauer Betrachtung der Akzeptanzkriterien eine tiefere Konzept-Lücke
offenlegen. Bei mehreren aufeinanderfolgenden verworfenen Lösungsansätzen
(hier: drei Anläufe) lohnt sich die Zwischenfrage „ist das noch ein
Implementierungsdetail oder bereits eine Architekturfrage?", bevor am
Symptom weitergearbeitet wird — passend zu G16/der Drei-Stufen-Reaktion aus
`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md` (Abschnitt 0a,
dritte Retrospektive), hier erstmals auf eine fachliche statt eine
technische Ticket-Text-vs-Realität-Abweichung angewendet.
