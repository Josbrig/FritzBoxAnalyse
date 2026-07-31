# KI-Inhalte kennzeichnen (EU AI Act, Art. 50)

> **Herkunft:** DokuWiki-Seite `claude:regeln:ki_kennzeichnung_eu_ai_act`
> auf `wiki.example.invalid/dokuwiki`, real per XML-RPC abgerufen am 2026-07-27.
> Erstellt 2026-06-22, recherchiert und verifiziert (Web). Momentaufnahme
> — bei Widerspruch ist das Wiki maßgeblich.
>
> **Relevanz für FritzBoxAnalyse:** Diese Regel war bisher in keinem
> projektinternen Konzeptdokument berücksichtigt, ist aber für die
> geplante GitHub-Veröffentlichung (EPIC #127, Ticket #135/#136) direkt
> einschlägig — sowohl der Code als auch das komplette generierte Wiki
> sind KI-generierte Inhalte. Die Pflicht tritt am **2. August 2026** in
> Kraft, also unmittelbar bevorstehend. Sollte vor der GitHub-Phase
> geprüft werden, ob und wie eine Kennzeichnung im Repository/Wiki
> umgesetzt wird — bisher nicht Teil der Akzeptanzkriterien von
> Ticket #134/#135/#136.

## Regel

KI-generierte Artefakte für Jörg (Dokumente, Webseiten, PDFs)
**sichtbar UND maschinenlesbar als KI-generiert kennzeichnen** — im
Sinne von **Artikel 50 der KI-Verordnung (EU) 2024/1689**, anwendbar
**ab 2. August 2026**.

## Was die Vorgabe verlangt

- **Sichtbar, klar und unterscheidbar** — ausdrücklich **nicht** klein
  im Footer versteckt, **nicht** vage. (Draft-Guidelines der
  EU-Kommission nennen "kleiner Schnipsel im Footer" und "vage Labels"
  als unzureichend.)
- Der EU-Verhaltenskodex (10.06.2026) schlägt das kurze Label **"KI"**
  vor (lokalisiert; engl. "AI").
- **Maschinenlesbar** (Art. 50 Abs. 2 — synthetische Inhalte inkl.
  Text).
- **Ausnahme** (Art. 50 Abs. 4): Pflicht entfällt bei **substanzieller
  menschlicher redaktioneller Kontrolle** mit benannter Verantwortung.
  Greift v. a. bei Texten, die "die Öffentlichkeit über Angelegenheiten
  von öffentlichem Interesse informieren". Reine private/geschützte
  Seiten fallen oft nicht zwingend darunter; **freiwillig kennzeichnen
  schadet nie**.

## Umsetzungsmuster (real erprobt, nicht nur theoretisch)

**HTML — sichtbar, ganz oben (nicht Footer):**

```html
<div class="ai-badge">
  <span class="tag">KI</span>
  <p><strong>Mit Künstlicher Intelligenz erstellt.</strong> ... Kennzeichnung im Sinne der
  EU-Transparenzpflicht (Verordnung (EU) 2024/1689, Artikel 50; ab 2. August 2026).
  Inhaltliche Verantwortung: <Name>.</p>
</div>
```

**HTML — maschinenlesbar (im `<head>`):**

```html
<meta name="ai-generated" content="true">
<meta name="generator" content="KI / AI — <Agent> (EU 2024/1689 Art. 50)">
```

## Quellen

- https://artificialintelligenceact.eu/article/50/
- https://artificialintelligenceact.eu/transparency-rules-article-50/
- https://digital-strategy.ec.europa.eu/en/policies/code-practice-ai-generated-content
