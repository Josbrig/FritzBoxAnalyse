# Bericht: Rechtliche Absicherung vor Veröffentlichung (Ticket #165)

**Erstellt:** 2026-07-29 im Rahmen von Ticket #165. Fortschreibung von
[`Bericht_2026-07-27_Juristische-Pruefung-Veroeffentlichung.md`](Bericht_2026-07-27_Juristische-Pruefung-Veroeffentlichung.md)
(Ticket #134) — dort blieben mehrere Punkte als Rückfrage offen, dieser
Bericht dokumentiert deren Klärung und die umgesetzten Maßnahmen.

**Wichtiger Vorbehalt vorweg:** Dieser Bericht ist juristische Sorgfalt nach
bestem Wissen — **keine Rechtsberatung**. Für eine verbindliche Beurteilung
(insbesondere zur Markennutzung und zur Reichweite des Haftungsausschlusses
gegenüber Verbrauchern) wäre ein Fachanwalt zuständig.

---

## 1. Was sich seit dem 27.07. bereits erledigt hatte

Real geprüft, nicht aus dem alten Bericht übernommen:

| Punkt | Stand 2026-07-27 | Stand 2026-07-29 |
|---|---|---|
| `LICENSE` | fehlte | **vorhanden** — Apache-2.0, „Copyright 2026 Jörg Simbrig", Anhang korrekt ausgefüllt |
| Lizenz in Paketmetadaten | nicht gesetzt | **gesetzt** — `license = "Apache-2.0"` + `license-files = ["LICENSE"]` in `pyproject.toml` |
| Ortsbezug „Eckernförde" im Code | in `gui.py` vorhanden | **bereinigt** — nur noch als Zitat im Prüfbericht selbst |
| KI-Kennzeichnung | vorhanden | **vorhanden** — README, `AUTHORS.md`, HTML-Bericht (sichtbar + `<meta>`), GUI |

## 2. Lizenzprüfung der Abhängigkeiten (real, nicht aus Doku)

Ausgelesen per `importlib.metadata` aus der tatsächlich installierten
Umgebung:

| Komponente | Version | Lizenz | Rolle |
|---|---|---|---|
| `fritzconnection` | 1.15.1 | MIT | Laufzeit (wird in die EXE kompiliert) |
| `keyring` | 25.7.0 | MIT | Laufzeit (wird in die EXE kompiliert) |
| `pytest` | 9.1.1 | MIT | nur Entwicklung |
| `ruff` | 0.15.22 | MIT | nur Entwicklung |
| `mypy` | 2.3.0 | MIT | nur Entwicklung |
| **Nuitka** | 4.1.3 | **AGPLv3** | Compiler |

**Befund zu Nuitka — Korrektur einer verbreiteten Fehlannahme.** Nuitka steht
**nicht** unter Apache-2.0 (das war die erste, falsche Annahme bei der
Erstellung der `NOTICE`), sondern unter der **AGPLv3** — verifiziert an der
Primärquelle (`LICENSE.txt` im Nuitka-Repository). Entscheidend ist jedoch:
das Nuitka-Projekt gewährt eine **ausdrückliche Ausnahme für die erzeugten
Binärdateien**. Wörtlich von der offiziellen Download-Seite
(https://nuitka.net/doc/download.html): *„There is an exception to the AGPLv3
for the created binaries, which are not bound by the AGPLv3 requirements for
the user's code."* — analog zur Situation beim GCC (GPLv3). **Konsequenz:**
Die AGPLv3 schlägt **nicht** auf die ausgelieferte `.exe` durch; die
Apache-2.0-Lizenz dieses Projekts bleibt unberührt.

**Ergebnis:** Keine Copyleft-Konflikte. Apache-2.0 ist mit allen tatsächlich
mitausgelieferten Komponenten (MIT + PSF + Tcl/Tk-Lizenz) vereinbar.

## 3. Umgesetzte Maßnahmen

### 3.1 `NOTICE` (neu)

Apache-2.0 sieht eine NOTICE-Datei für Drittanbieter-Attribution vor. Die
MIT-Lizenzen verlangen die Weitergabe ihres Copyright-Vermerks, sobald die
EXE ausgeliefert wird — Nuitka kompiliert sie mit hinein. Die Datei listet:

- die beiden Laufzeit-Abhängigkeiten (MIT),
- **CPython** (PSF-Lizenz) und **Tcl/Tk** (BSD-artig) — beide werden durch
  `--standalone --onefile` bzw. das `tk-inter`-Plugin **mit in die EXE
  eingebettet** und wurden im alten Bericht übersehen,
- die Entwicklungswerkzeuge (nicht mitausgeliefert, der Vollständigkeit
  halber),
- den vollständigen MIT-Lizenztext,
- den Nuitka-Sonderfall (AGPLv3 + Binary-Ausnahme, siehe Abschnitt 2),
- einen Markenabschnitt.

### 3.2 Haftungs- und Gewährleistungsausschluss

Apache-2.0 Abschnitt 7 und 8 decken das juristisch ab — aber auf Englisch,
im Fließtext einer 200-Zeilen-Datei. Für ein Werkzeug, dessen Berichte
Nutzende gegenüber Provider oder Mitspielern verwenden, ist das nicht
auffindbar genug. Ergänzt wurde daher eine allgemeinverständliche deutsche
Zusammenfassung, ausdrücklich als Zusammenfassung gekennzeichnet und ohne
Widerspruch zur Lizenz, in:

- `README.md` (Abschnitt „Haftungsausschluss und rechtliche Hinweise"),
- `Docs/SICHERHEIT_Was_das_Tool_mit_Ihrem_Netz_macht.md` (neuer Abschnitt 8).

Mit ausdrücklichem Vorbehalt für zwingende gesetzliche Haftung (Vorsatz,
grobe Fahrlässigkeit, Produkthaftungsgesetz) — ein pauschaler
Totalausschluss wäre gegenüber Verbrauchern ohnehin unwirksam und hätte den
Ausschluss insgesamt gefährdet.

### 3.3 Klarstellung „kein zertifiziertes Messmittel"

Die Doku bewirbt den „beweiskräftigen Nachweis, dass die eigene Seite in
Ordnung ist" (`KONZEPT.md` §1). Fachlich ist das korrekt, konnte aber die
Erwartung wecken, es handle sich um eine amtlich verwertbare Messung.
Ergänzt wurde eine Einordnung in README, SICHERHEIT-Dokument und — als
wichtigster Ort — **im generierten HTML-Bericht selbst**
(`RECHTLICHER_HINWEIS` in `bericht.py`), da dieser das Artefakt ist, das an
Dritte weitergereicht wird.

**Platzierungsentscheidung:** Der Hinweis steht am **Ende** des Berichts,
nicht im Kopf. Begründung: Der Bericht existiert laut Konzept gerade dazu,
gegenüber Dritten etwas zu belegen — ein Disclaimer im Kopf würde diese
Kernaussage entwerten, bevor sie gelesen wird. Er muss aber mitgehen, wenn
der Bericht weitergereicht wird. Der **KI-Kennzeichnungshinweis bleibt
unverändert oben** — dort ist die sichtbare Platzierung ausdrückliche
Vorgabe (`Docs/Regelwerk/uebergreifend-aus-dokuwiki/ki_kennzeichnung_eu_ai_act.md`:
„ausdrücklich nicht klein im Footer versteckt"). Ein Regressionstest hält
beide Platzierungen fest.

In `KONZEPT.md` wurde der Begriff „beweiskräftig" **nicht** gestrichen (es
ist die verbindliche fachliche Spezifikation), sondern um eine
Einordnungs-Fußnote ergänzt: gemeint ist fachliche Belegkraft gegenüber
einem Gesprächspartner, nicht eichrechtliche Anerkennung.

### 3.4 Markenhinweis AVM/FRITZ!Box

Projekt- und Programmname sowie die gesamte Dokumentation nutzen die fremde
Marke FRITZ!Box prominent. Ergänzt wurde in README und NOTICE der übliche
klarstellende Hinweis: Marken gehören AVM, **keine Verbindung, keine
Billigung, keine Prüfung durch AVM**, Nutzung rein beschreibend
(nominative Markennutzung). Das ist der Standardmechanismus, mit dem
Kompatibilitätsaussagen zulässig bleiben.

### 3.5 README-Umbau (Aushängeschild)

Vorgabe: die ohne Scrollen sichtbaren ersten Abschnitte sollen positiv sein
und das Wesentliche zeigen. Vorher stand direkt unter der Überschrift ein
zehnzeiliger KI-Disclaimer-Block, der den gesamten sichtbaren Bereich
einnahm.

**Konflikt und Auflösung:** Die KI-Kennzeichnung darf laut bindender Regel
nicht nach unten verschoben oder versteckt werden. Gelöst wurde das nicht
durch Verschieben, sondern durch **Verdichten**: Der Einstieg beginnt jetzt
mit Nutzen und Problemlösung, gefolgt von vier Stichpunkten; die
KI-Kennzeichnung folgt als **kompakter Dreizeiler mit „KI"-Label** (Form
entspricht dem in der Regel vorgeschlagenen Muster) und verlinkt auf einen
ausführlichen Abschnitt weiter unten. Sichtbarkeit bleibt damit erhalten,
die Dominanz entfällt.

Zusätzlich wurde „beweiskräftiger Nachweis" im Entwicklerteil der README zu
„Nachweis" abgeschwächt — konsistent zur neuen Einordnung.

### 3.6 Entfernung der ODT-Quelldatei

`Docs/FritzBoxAnalyse_Delta-3-Problem_bei_DAN.odt` war seit dem allerersten
Commit versioniert. Inhalt real geprüft: **keine Klarnamen, keine
E-Mail-Adressen, keine IP-Adressen** — aber der erste Absatz nennt die
Wohnorte dreier Mitspieler (Eckernförde, Bargteheide, Hannover) und
beschreibt deren jahrelanges Verbindungsproblem. Das ist ein Personenbezug
zu Dritten, die einer Veröffentlichung nie zugestimmt haben.

**Entscheidung Jörgs (2026-07-29, nach Rückfrage):** Datei aus dem aktuellen
Stand entfernen. Umgesetzt per `git rm`; zusätzlich `*.odt` in `.gitignore`
aufgenommen, damit sie nicht versehentlich zurückkehrt. Die lokale Kopie im
Arbeitsverzeichnis bleibt unberührt. Es gab keine Verweise auf die Datei,
also keine toten Links.

**Grenze dieser Maßnahme, ehrlich benannt:** In älteren Commits bleibt die
Datei über `git log`/`git show` erreichbar. Eine vollständige Tilgung
bräuchte `git filter-repo` über alle ~160 Branches, würde sämtliche
Commit-Hashes ändern und alle Branch- und MR-Referenzen invalidieren — bei
einem Projekt, dessen Kernzweck die lückenlose Nachvollziehbarkeit ist, ein
unverhältnismäßiger Eingriff. Falls vor einer GitHub-Veröffentlichung eine
vollständige Tilgung gewünscht ist, wäre das ein eigenes Ticket mit
entsprechender Tragweite.

## 4. Bewusst nicht geändert

| Punkt | Begründung |
|---|---|
| `gitserver` als Hostname in Skripten/Doku | Interner Hostname ohne Erreichbarkeit von außen, kein Secret. Teil der Demonstration („das ist die reale Arbeitsumgebung"). Empfehlung des Vorberichts übernommen. |
| `ENTWICKLUNGSRECHNER` als Rechnername in Berichten | Reiner Maschinenname ohne Zugangsweg oder IP. Verifikationshinweise („real auf ENTWICKLUNGSRECHNER getestet") sind Teil der Nachweisführung; eine Ersetzung würde die Belegkraft mindern, ohne ein reales Risiko zu senken. |
| `192.168.178.1` in `konfig.py` | Herstellerseitiger FritzBox-Standard-Gateway, bei jeder FritzBox ab Werk identisch — kein anschlussspezifischer Wert. |
| „beweiskräftig" in `KONZEPT.md` §1 | Verbindliche fachliche Spezifikation; stattdessen Einordnungs-Fußnote ergänzt (siehe 3.3). |

## 5. Verbleibende Risiken und Empfehlungen

1. **Keine anwaltliche Prüfung.** Alles hier ist Sorgfalt nach bestem Wissen.
   Vor einer öffentlichen Veröffentlichung mit größerer Reichweite wäre eine
   anwaltliche Durchsicht des Haftungsausschlusses und der Markennutzung
   sinnvoll — insbesondere, weil Verbraucherschutzrecht die Wirksamkeit
   pauschaler Ausschlüsse begrenzt.
2. **Historie der ODT-Datei** bleibt in alten Commits sichtbar (siehe 3.6).
3. **Unsignierte EXE.** Ohne Code-Signing-Zertifikat kann SmartScreen warnen.
   Das ist kein Rechts-, sondern ein Vertrauensproblem; in der README bereits
   als Troubleshooting-Punkt benannt.
4. **KI-Transparenzpflicht** (Art. 50 EU 2024/1689) gilt ab **2. August
   2026** — also unmittelbar bevorstehend. Die Kennzeichnung ist umgesetzt
   und bleibt es auch nach dem README-Umbau.
5. **Die GitHub-Veröffentlichung selbst** ist von diesem Bericht unberührt.
   Sie bleibt an die explizite Freigabe-Formel gebunden (Ticket #136, G3).
   Der Secret-Scan aus Ticket #134 wäre unmittelbar vor einem Push zu
   wiederholen, da seither viele Commits hinzugekommen sind.
