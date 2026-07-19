# Anleitung: FritzBox-Benutzer für LeitungsWächter (FritzBoxAnalyse)

**Zweck:** Beschreibt, welchen Zugriff das Tool auf der FritzBox braucht
und wie ein Benutzer dafür eingerichtet wird — entweder ein vorhandener
Benutzer wird angepasst, oder ein neuer, eigens fürs Tool angelegt.
Letzteres ist die empfohlene **Minimalkonfiguration**: nur das Recht, das
das Tool tatsächlich nutzt, nicht mehr.

*Wird später Teil der Benutzeranleitung des Tools selbst (siehe
Redmine-Ticket zur Nutzerdokumentation). Hier zunächst als eigenständiges
Dokument, damit es unabhängig von der GUI schon nutzbar ist.*

---

## 1. Was das Tool tatsächlich braucht

LeitungsWächter liest ausschließlich über **TR-064** (rein lesend, siehe
[`KONZEPT.md`](KONZEPT.md) Abschnitt 3.2 — „keine Änderungen an der
FritzBox") folgende Werte:

- WAN-Verbindungsstatus, Uptime, öffentliche IP
- DSL-Status, Sync-Raten, CRC-/FEC-Fehlerzähler
- physischer Link-Status

Dafür sind auf der FritzBox **zwei getrennte Dinge** nötig, die leicht
verwechselt werden:

1. **„Zugriff für Apps erlauben"** — eine **globale** Einstellung der
   FritzBox (nicht benutzerbezogen), die TR-064 überhaupt erst zulässt.
   Ab Werk aktiv bei aktuellen FritzOS-Versionen.
2. **Das Recht „FRITZ!Box-Einstellungen"** — eine **benutzerbezogene**
   Berechtigung, ohne die TR-064-Abfragen mit `FritzSecurityError`
   scheitern (real geprüft am Projekt, siehe Abschnitt 3).

Beide zusammen sind notwendig und hinreichend — real verifiziert: mit
genau diesem einen Recht funktionieren alle vom Tool benötigten Abfragen
fehlerfrei, kein weiteres Recht war nötig.

## 2. Schritt 1: Globalen Anwendungszugriff prüfen/aktivieren

FritzBox-Oberfläche (`http://fritz.box` oder `http://192.168.178.1`):

**Heimnetz → Netzwerk → Netzwerkeinstellungen → „Zugriff für Apps
erlauben"** — Häkchen muss gesetzt sein.

![Zugriff für Apps erlauben](screenshots/zugriff-fuer-apps.png)

Ist das deaktiviert, scheitert bereits der Verbindungsaufbau
(`FritzboxNichtErreichbar` im Tool) — unabhängig vom Benutzerkonto.

## 3. Schritt 2: Benutzer mit dem richtigen Recht

FritzBox-Oberfläche: **System → FRITZ!Box-Benutzer**.

Die FritzBox kennt mehrere Rechte-Kategorien pro Benutzer (Stand
FritzOS, am Beispiel FRITZ!Box 7590 geprüft):

| Recht | Für das Tool nötig? |
|---|---|
| Zugang aus dem Internet | **Nein** |
| **FRITZ!Box-Einstellungen** | **Ja — einziges benötigtes Recht** |
| Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste | Nein |
| Smart Home | Nein |
| VPN | Nein |

![FRITZ!Box-Benutzerrechte](screenshots/benutzerrechte.png)

### Option A: Vorhandenen Benutzer anpassen

1. System → FRITZ!Box-Benutzer → gewünschten Benutzer öffnen.
2. Häkchen bei **„FRITZ!Box-Einstellungen"** setzen.
3. Alle anderen Häkchen unverändert lassen (weder zusätzlich setzen noch
   entfernen, falls sie für andere Zwecke gebraucht werden).
4. Speichern.

**Nachteil:** Das Tool bekommt dann automatisch auch alle sonstigen
Rechte dieses Benutzers (z. B. VPN, Smart Home) — für ein Tool, das rein
lesend arbeitet, unnötig breiter Zugriff als nötig.

### Option B: Eigenen Benutzer nur für das Tool anlegen (empfohlen)

Minimalkonfiguration — der Benutzer bekommt **ausschließlich** das eine
benötigte Recht:

1. System → FRITZ!Box-Benutzer → „Benutzer hinzufügen".
2. Benutzername vergeben, z. B. `leitungswaechter` (frei wählbar — das
   Tool fragt beim ersten Start danach, siehe
   [`README.md`](../README.md)).
3. Ein Passwort vergeben (wird **nicht** im Tool im Klartext gespeichert,
   sondern nur im Windows Credential Manager, siehe `KONZEPT.md`
   Abschnitt 4).
4. Rechte-Häkchen:
   - **„FRITZ!Box-Einstellungen": setzen**
   - „Zugang aus dem Internet": **nicht** setzen (Tool läuft nur im
     Heimnetz)
   - „Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste":
     **nicht** setzen
   - „Smart Home": **nicht** setzen
   - „VPN": **nicht** setzen
5. Speichern.

**Vorteil:** Selbst wenn das Passwort dieses Benutzers kompromittiert
würde, könnte damit nichts an der FritzBox geändert werden außer
Lesezugriff auf Statuswerte — kein Zugriff auf Telefonie, Smart Home,
VPN oder Fernzugriff.

## 4. Verifikation

Nach der Einrichtung: Tool starten (`python -m fritzboxanalyse`, siehe
[`README.md`](../README.md)), Benutzername und Passwort eingeben. Das
Tool testet die Verbindung live, bevor es die Zugangsdaten speichert
(siehe `KONZEPT.md` Abschnitt 6.1) — ein Fehlschlag mit Hinweis auf
fehlende Rechte zeigt automatisch diese beiden Screenshots als Hilfe.

## 5. Woher diese Anleitung stammt

Alle Angaben real am Projekt verifiziert, nicht aus der FritzOS-Doku
übernommen ohne Prüfung: Das Rechte-Problem trat bei der
Erst-Inbetriebnahme des Tools auf (Redmine-Ticket #22, Fehlerbild
`FritzSecurityError`), wurde durch gezieltes Setzen von genau diesem
einen Recht behoben und danach mit einem realen 40-Sekunden-Testlauf
gegen die FRITZ!Box 7590 bestätigt (alle Poll-Zyklen erfolgreich,
Messwerte korrekt in der Datenbank).
