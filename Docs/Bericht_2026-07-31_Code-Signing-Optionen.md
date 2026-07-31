# Bericht: Code-Signing-Optionen für die veröffentlichte EXE (Ticket #219)

**Erstellt:** 2026-07-31, im Rahmen von Ticket #219 (EPIC #127). Anlass:
`Bericht_2026-07-29_Rechtliche-Absicherung.md` Abschnitt 5, Punkt 3 — die
per Nuitka erzeugte EXE ist unsigniert, Windows SmartScreen kann bei
Endnutzern warnen.

**Diese Recherche entscheidet nichts.** Sie stellt Optionen mit Kosten,
Aufwand und Voraussetzungen gegenüber und legt die Wahl Jörg vor
(Akzeptanzkriterium (a) des Tickets: Kostenpunkt = Rückfrage, kein
Agent-Alleingang). Es wurde bewusst **keine** Registrierung bei einem
externen Anbieter vorgenommen — dafür wäre eine gesonderte Ansage
(externe Datenübertragung, ggf. Ausweisdokument) nötig.

---

## 1. Wichtige Vorkorrektur: EV verschafft seit 2024 keine sofortige SmartScreen-Reputation mehr

Der ursprüngliche Bericht ging implizit von der älteren Annahme aus, ein
(insbesondere EV-)Zertifikat löse das SmartScreen-Problem sofort. Das
stimmt seit 2024 nicht mehr: Microsoft hat den automatischen
Reputationsbonus für EV-Zertifikate entfernt. OV und EV bauen Reputation
inzwischen identisch auf — organisch, über Downloadzahlen und
Vertrauenssignale über Zeit, nicht durch die Signatur allein. Eine frisch
signierte, neue Binary kann also **trotz gültiger Signatur** weiterhin
kurzzeitig eine SmartScreen-Warnung zeigen, bis sich Reputation aufgebaut
hat.

**Konsequenz für die Entscheidung:** Ein Zertifikat verbessert die Lage
(glaubwürdige Signatur, Integritätsnachweis, weniger technische
Warnmeldungen mancher Antivirus-Heuristiken), löst das SmartScreen-Problem
aber nicht vollständig und nicht sofort. Der README-Troubleshooting-Hinweis
sollte diesen Umstand nach einer Entscheidung entsprechend präzisieren,
nicht überversprechen.

## 2. Optionen im Vergleich

| Option | Kosten | Voraussetzungen | Aufwand | Eignung hier |
|---|---|---|---|---|
| **A: Unsigniert lassen** | 0 € | keine | keiner | Status quo, README-Hinweis bleibt wie er ist |
| **B: SignPath Foundation (kostenlos für OSS)** | 0 € | OSI-Lizenz (Apache-2.0 erfüllt), rein Open-Source ohne proprietäre/dual-lizenzierte Komponenten, verifizierbarer Build aus dem öffentlichen Quellcode, jede Freigabe manuell bestätigt | mittel-hoch: Bewerbungsprozess bei der SignPath Foundation, CI-Pipeline muss reproduzierbaren Build liefern (aktuell: lokaler Nuitka-Build, kein CI) | grundsätzlich passend (Lizenz erfüllt Kriterium), aber setzt einen öffentlichen CI-Build voraus, den es noch nicht gibt |
| **C: Azure Trusted Signing / Artifact Signing (Einzelperson)** | 9,99 $/Monat (Basic, bis 5.000 Signaturen) | Azure-Konto mit Abrechnungstyp „Individual", Identitätsprüfung über Microsoft Entra Verified ID (Ausweisdokument + Adressnachweis, Prüfung durch Drittanbieter), Rechnungsdaten müssen exakt zum Zertifikatsprofil passen | gering-mittel: Einrichtung + monatliches Abo, danach Signieren per `signtool`/Azure-CLI in den Build integrierbar | technisch am einfachsten in ein bestehendes Windows-Build-Skript zu integrieren; laufende Kosten, KYC-Pflicht |
| **D: Klassisches OV-Zertifikat (z. B. Sectigo Individual Validation)** | ab ca. 219 $/Jahr | Identitätsprüfung als Einzelperson bei der Zertifizierungsstelle | mittel: einmalige Beantragung + Validierung, danach jährliche Erneuerung (max. Gültigkeit seit 1.3.2026 nur noch 460 Tage statt vormals bis zu 39 Monate) | funktioniert, aber laufende Kosten ohne den früheren EV-Vorteil |
| **E: EV-Zertifikat** | ab ca. 249–500 $/Jahr | wie D, zusätzlich strengere Validierung (teils Hardware-Token/HSM) | höher als D | seit Wegfall des Reputationsbonus (Abschnitt 1) kein klarer Mehrwert gegenüber D für dieses Projekt |

## 3. Einordnung für dieses Projekt

- **Option A (Status quo)** ist weiterhin vertretbar: Das Projekt ist laut
  Konzept ein privates Diagnosewerkzeug mit überschaubarer Nutzerzahl,
  kein kommerzielles Produkt. Der bestehende SHA256-Checksummen-Nachweis
  im Build-Skript (`nuitka_build.ps1`) bietet bereits einen
  Integritätsnachweis, nur eben ohne Signatur-Vertrauenskette.
- **Option B (SignPath Foundation)** wäre die einzige kostenlose Variante
  mit echter Zertifikatssignatur und passt zur Apache-2.0-Lizenz, setzt
  aber eine öffentliche, reproduzierbare CI-Build-Pipeline voraus (aktuell
  wird lokal auf ENTWICKLUNGSRECHNER gebaut) — das wäre zusätzlicher Vorlauf, kein
  Ticket-Zusatz „nur mal eben anmelden".
- **Option C (Azure Trusted Signing)** ist die pragmatischste Variante,
  falls eine Signatur gewünscht ist: geringe, planbare monatliche Kosten,
  einfache Integration in ein PowerShell-Build-Skript, aber mit
  Identitätsprüfung (Ausweisdokument) und laufender Abo-Bindung.
- **Option D (klassisches OV)** ist eine Alternative zu C ohne
  Abo-Bindung, aber teurer pro Jahr und mit demselben
  Identitätsprüfungs-Aufwand.
- **Option E (EV)** wird nicht empfohlen — der historische Vorteil
  (sofortige SmartScreen-Reputation) existiert seit 2024 nicht mehr, der
  Mehrpreis gegenüber OV/Trusted Signing hat damit keine fachliche
  Rechtfertigung mehr für dieses Projekt.

## 4. Empfehlung

Keine der Optionen ist ohne Kosten- oder Identitätsprüfungs-Aufwand außer
Option A. Empfehlung als Ausgangspunkt für Jörgs Entscheidung:

- Falls Signatur gewünscht **und** laufende Kleinkosten akzeptabel:
  **Option C (Azure Trusted Signing)** — einfachste Integration, keine
  Zertifikatsverwaltung, monatlich kündbar.
- Falls keine laufenden Kosten gewünscht **und** Bereitschaft, eine
  CI-Pipeline für reproduzierbare Builds aufzusetzen: **Option B
  (SignPath Foundation)** als mittelfristiges Ziel, kein Sofort-Ergebnis.
- Andernfalls: **Option A beibehalten**, README-Hinweis unverändert
  lassen, da er bereits korrekt als Troubleshooting-Punkt formuliert ist.

## 5. Offene Rückfrage an Jörg

1. Soll überhaupt signiert werden, oder bleibt es bei Option A
   (Status quo)?
2. Falls ja: Option B (kostenlos, aber CI-Pipeline-Vorlauf nötig) oder
   Option C (sofort umsetzbar, ~10 $/Monat, Identitätsprüfung per
   Ausweisdokument bei Microsoft)?
3. Bei Option C: Identitätsprüfung läuft über einen Drittanbieter im
   Auftrag von Microsoft (Verified ID) — das ist eine echte
   Datenübertragung eines Ausweisdokuments an Dritte und müsste vor
   Durchführung gesondert bestätigt werden (nicht Teil dieser Recherche).

## 6. Nicht durchgeführt

Keine Kontoregistrierung, keine Bewerbung, keine Zahlung, kein Ausweis-
dokument wurde in dieser Recherche übertragen oder vorbereitet — reine
Web-Recherche zu öffentlich einsehbaren Preisen/Bedingungen.

---

**Quellen:**
- [SignPath Foundation conditions for Open Source projects](https://signpath.org/terms.html)
- [SignPath — free code signing for Open Source](https://signpath.io/solutions/open-source-community)
- [SSL Insights — Best Code Signing Certificate Providers 2026](https://sslinsights.com/best-code-signing-certificate-providers/)
- [CodeSignCert — Code Signing Certificate Cost](https://codesigncert.com/blog/code-signing-certificate-cost)
- [Microsoft Learn — Trusted Signing / Artifact Signing FAQ](https://learn.microsoft.com/en-us/azure/artifact-signing/faq)
- [Azure Artifact Signing Pricing](https://azure.microsoft.com/en-in/pricing/details/trusted-signing/)
- [Microsoft Learn — Identity validation for individuals](https://learn.microsoft.com/en-us/answers/questions/2238411/how-do-i-do-trusted-signing-identity-verification)
- [ToDesktop — EV certs do not grant immediate reputation anymore](https://www.todesktop.com/blog/posts/windows-apps-psa-ev-certs-do-not-grant-immediate-reputation-anymore)
- [Microsoft Learn — SmartScreen reputation for Windows app developers](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)
