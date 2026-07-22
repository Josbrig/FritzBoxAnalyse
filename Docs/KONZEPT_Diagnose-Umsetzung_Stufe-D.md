# Umsetzungskonzept Stufe D — grenzwertig / bewusst zurückgestellt

**Stand:** 2026-07-22
**Reihenfolge:** [A](KONZEPT_Diagnose-Umsetzung_Stufe-A.md) →
[B](KONZEPT_Diagnose-Umsetzung_Stufe-B.md) →
[C](KONZEPT_Diagnose-Umsetzung_Stufe-C.md) → Stufe **D** (dieses Dokument).
**Voraussetzung:** **Stufe A, B und C sind vollständig umgesetzt.** Erst nach C
ist das Tool diagnostisch so vollständig, dass die D-Methoden überhaupt einen
Rest-Nutzen bringen können — vorher wären sie Aufwand ohne Fundament.
**Grundlage:** [`KONZEPT_Verbindungsdiagnose_Methodenkatalog.md`](KONZEPT_Verbindungsdiagnose_Methodenkatalog.md).
**Detailtiefe:** Architektur/Reihenfolge/Abhängigkeiten (Nutzervorgabe); keine
Ticket-Anlage hier.

> **Ziel Stufe D:** die mit Machbarkeit **D** bewerteten Methoden — *grenzwertig,
> Aufwand/Nutzen oder Risiko sprechen dagegen*. Der ehrliche Zweck dieser Stufe
> ist **doppelt:** (1) für die wenigen D-Methoden mit Rest-Nutzen einen
> minimal-invasiven Weg zu beschreiben, und (2) für die **verworfenen** klar zu
> dokumentieren, **warum** — damit die Überlegung nicht in einer späteren Session
> erneut angestellt wird (das ist selbst ein Ergebnis, kein Versäumnis).

---

## 0. Der Charakter von Stufe D

Nach A+B+C ist die Kernfrage aus KONZEPT.md §1 **beantwortbar**: Leitung
(SNR/CRC/Resync, A), Auslastung (Online-Monitor, B), Provider/Routing
(Pfadanalyse, B), NAT (STUN/DS-Lite, A/B), Funk (DFS, C), IPv6 (C), PC/Treiber
(A/C), Server (C). Was in D übrig bleibt, ist **entweder** großflächige
Backbone-Sicht, die nur grobe Aussagen liefert, **oder** ein Eingriff, der über
Diagnose hinausgeht (Konfigurationsänderung), **oder** eine schnittstellen-
bedingte Sackgasse (DOCSIS). Für alle gilt: **niedrige Priorität, klare Grenzen,
nie automatischer Dauerbetrieb.**

**Enthaltene D-Methoden** (aus Katalog/Soll-Ist-Vergleich):
- §6.6 Backbone-Sicht via Looking Glass / RIPE Atlas (**extern**)
- §5.4 DOCSIS-Werte bei Kabel — schnittstellenbedingte Sackgasse
- §5.5 DSL-Störsicherheit/Interleaving anpassen — [AKTIVIEREND], Handlungs-
  empfehlung statt Diagnose
- (Sammelplatz für weitere aktivierende FritzBox-Eingriffe, die im Katalog
  bewusst außerhalb des Diagnose-Scopes stehen)

---

## 1. Backbone-Sicht: Looking Glass / RIPE Atlas (§6.6) — Rest-Nutzen, minimal-invasiv

**Was es bringt:** die Frage „liegt eine Störung großflächig im Backbone/Peering
(nicht nur bei uns)?" — die einzige, die die lokalen Methoden aus A-C **nicht**
beantworten können, weil sie nur den eigenen Pfad sehen.

**Warum trotzdem D:** setzt Anfragen an **externe Dienste** voraus (Ansage-/
Freigabepflicht, nutzt das B.4/C-Muster) und liefert nur grobe „ja/nein
Backbone"-Aussagen ohne Handlungshebel für einen Laien.

**Minimal-invasiver Weg (empfohlen statt Vollintegration):** **kein**
automatischer Abruf. Stattdessen im Bericht — **nur wenn** die lokale Pfadanalyse
(B §6.3) ein Problem **jenseits des Providers** verortet — ein **Texthinweis** mit
dem konkreten Looking-Glass-Link/AS, den der versierte Empfänger des Berichts
(KONZEPT.md §2: der technische Freund) selbst prüfen kann. Das verlagert die
externe Anfrage bewusst zum Menschen und hält das Tool datensparsam.

**Architektur:** rein additive Bericht-Textzeile, gespeist aus dem B-Pfadanalyse-
Ergebnis. Kein neuer Poll, keine automatische externe Anfrage → kein
Dauerbetrieb-Risiko.

## 2. DOCSIS bei Kabel (§5.4) — dokumentierte Sackgasse, nicht umsetzen

**Befund (nicht Hypothese):** DOCSIS-Signalwerte (Pegel, SNR pro Kanal,
Codewort-Fehler) sind über **TR-064 praktisch nicht verfügbar** — sie stehen nur
in der Weboberfläche/`docsInformation.lua`. Weboberflächen-Scraping widerspricht
der Konzept-Leitlinie (KONZEPT.md §3.2 lehnt die fragile Lua-/Session-API
bewusst ab).

**Entscheidung: nicht umsetzen.** Stattdessen die **ehrliche Ausweisung** der
Lücke im Bericht (bereits als Anforderung in A/C verankert): steht am jeweiligen Anschluss
eine Kabel-Box, ist die Leitungsdiagnose auf WAN-Status + Ping beschränkt, und
der Bericht sagt das klar („kein DSL-Detail verfügbar — Kabelanschluss"), damit
„wenig Detail" nicht als „Leitung ok" missverstanden wird.

**Bedingter Wiederaufgriff:** nur falls (a) am Anschluss tatsächlich Kabel
steht (#8) **und** (b) AVM in einer künftigen FritzOS-Version DOCSIS-Werte über
TR-064 freigibt. Beides ist zu prüfen, bevor hier erneut Aufwand investiert wird.

## 3. Aktivierende Eingriffe: Interleaving & Co. (§5.5) — Handlungsempfehlung, nicht Diagnose

**§5.5 DSL-Störsicherheit/Interleaving umstellen** ist **keine Diagnose**, sondern
eine **Reaktion** auf eine bereits gestellte Diagnose (grenzwertige Leitung). Es
verändert die Leitungskonfiguration und ist eher Sache des Providers.

**Entscheidung:** außerhalb des Diagnose-Scopes dieses Tools. Wenn A die
grenzwertige SNR-Marge nachgewiesen hat, gehört die Interleaving-Empfehlung in
den **Handlungsempfehlungs-Text** des Berichts (KONZEPT.md §6.3), an den
Menschen gerichtet — **nicht** als automatischer Eingriff des Tools. Dasselbe
Prinzip gilt für alle weiteren [AKTIVIEREND]-FritzBox-Konfigurationsänderungen:
das Tool **diagnostiziert und empfiehlt**, es **ändert nicht selbst** (bleibt bei
der MVP-Leitplanke „reiner Lesezugriff", KONZEPT.md §3.2).

## 4. Umsetzungsreihenfolge innerhalb Stufe D

```
1. DOCSIS-Lücke sauber im Bericht ausweisen (§5.4)        ← reine Ehrlichkeits-Textzeile, kein Aufwand
2. Interleaving als Handlungsempfehlung formulieren (§5.5) ← Text im Empfehlungs-Abschnitt
3. Looking-Glass-Hinweis im Bericht bei Backbone-Verdacht (§6.6) ← additive, bedingte Textzeile
```

Alle drei sind **bewusst leichtgewichtig** — Textzeilen/Empfehlungen, keine neuen
Poll-Zweige, keine automatischen externen Anfragen. Das ist die konsequente
Umsetzung der D-Bewertung: dokumentieren und ehrlich ausweisen statt schwer
integrieren.

## 5. Abschluss: was nach D erreicht ist — und die bleibenden Grenzen

**Erreicht (nach A+B+C+D):** das Tool deckt die gesamte Verbindungskette
[A]-[F] mit lesenden Primärmethoden ab, trennt die konkurrierenden Ursachen des
Vorfall-Musters sauber, löst bei Verdacht gezielte Tiefenanalysen aus, respektiert
durchgängig die Trennung lesend/aktivierend und die Ansagepflicht für externe
Dienste, und weist seine eigenen Grenzen im Bericht ehrlich aus.

**Bleibende, bewusst akzeptierte Grenzen:**
- **DOCSIS/Kabel** bleibt eine Schnittstellen-Sackgasse (§2) — nicht durch
  Aufwand lösbar, nur durch eine künftige AVM-Freigabe.
- **Backbone jenseits des ersten Peerings** ist nur grob und nur über externe
  Dienste sichtbar (§1) — bewusst an den Menschen delegiert.
- **Aktive Konfigurationseingriffe** an der FritzBox bleiben außerhalb des Tools
  (§3) — es diagnostiziert und empfiehlt, es ändert nicht.
- **Übertragbarkeit auf den Zielanschluss** hängt weiter an den [MENSCH]-Tickets
  (#8 Anschlusstyp/Endgerät, #35/#36 Feldtest) — der reale Testaufbau (7590,
  DSL, Dual-Stack) ist nicht automatisch repräsentativ.

**Gesamtreihenfolge über alle Stufen (Zusammenfassung):**
```
A: Fundament (Poll-Robustheit) → Leitungsphysik (SNR) → DS-Lite → Box-Log
   → PC-Mess-Kanal (NIC/WLAN) → Ping-Topologie
B: Windows-Tiefendiagnose → Online-Monitor → Trigger+Pfadanalyse
   → WLAN/Provider → NAT/STUN(extern) → IP-Gegenprobe/Doppel-NAT
C: Zeitzonen-Ehrlichkeit → IPv6/DFS-Korrelation → Treiber → bedingte Heimnetz-
   Diagnose → Server-Status(extern) → Paketspur(aktivierend)
D: DOCSIS-Lücke ausweisen → Interleaving-Empfehlung → Looking-Glass-Hinweis
```
