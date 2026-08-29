# Meiko FV130.2 — Geschirrspüler (Programmautomat)

Tags: #meiko #geschirrspüler

Elektrischer Schaltplan (Original-Aufkleber im Gerät, abfotografiert am 2026-08-29):

![Schaltplan Meiko FV130.2](schaltplan-fv130-2.jpg)

## Typenschild / Plan-Daten

| Feld | Wert |
|---|---|
| Typ | FV130.2 |
| Anschluss | 400 V, 3~NPE, 50 Hz |
| Plan | El. Schaltplan Programmautomaten, Betriebsmittel-Nr. **9538312** |
| Hersteller | MEIKO GmbH & Co |
| Erstellt | 14. Nov. 2001 (Bearb. SCHL) |
| Letzte Änderung | 13. Mai 2003 |

> Hinweis auf dem Plan: „Leitungsquerschnitte und Bauteile sind entsprechend den Leistungen ausgelegt. Vor geplanten Änderungen muss eine Überprüfung erfolgen!"

## Steuerung

MIKE2-Steuerung. Steckerleisten laut Plan:

- **XA3** — MIKE2-E/F1 (Aktor-Ansteuerung Ventile/Schütze, Klemmen 1–8)
- **XA4 / XA5 / XA6** — MIKE2-E/A1 (Sensorik: LD, B1, B2, S1, S2)
- **XA10** — MIKE2-E/A1 (Niveau Tank B3, Drucksensor P, S3)
- **XC1** — MIKE2-NET1 (Netz/Bus, Klemmen 1–3)
- **X1** — Einspeisung L1 L2 L3 N PE, **X2** — L11/N, **F1** — Sicherung 10 A

## Sensorik

| Kürzel | Funktion |
|---|---|
| B1 | Boiler-Temperatursensor |
| B2 | Tank-Temperatursensor |
| B3 | Niveau Tank |
| LD | Leckage Dosierung |
| S1 | Türüberwachungsschalter |
| S2 | Niveau Boiler |
| S3 | Leckwasser-Wanne |

## Verbraucher 400 V (über Schütze)

| Kürzel | Funktion | Leistung / Schutz |
|---|---|---|
| E1.1 / E1.2 | Boilerheizung | 12 kW (2×6 kW) bei Kaltwasser, 6 kW bei Warmwasser — Q1.1/Q1.2 je 11 A, Schütze K1.1/K1.2 |
| E2 | Tankheizung | 6 kW — Q2 10 A, Schütz K2 |
| M1 | Waschpumpe (WP) | ~2,6 kW — Q3 5,6 A, Schütz K3 |

## Verbraucher 230 V

| Kürzel | Funktion |
|---|---|
| M2 | Drucksteigerungspumpe (DSP), ~0,55 kW |
| M3 | Klarspüler-Dosierpumpe (KP) |
| M4 | Reiniger-Dosierpumpe (RP) |
| M5 | Laugenpumpe (LP) |
| M6 | Getriebemotor (Wascharm schwenken) |
| Y1 | Füllventil |
| Y2 | Sanftanlauf SASm |
| Y3 | Druckminderungs-Ventil |

M4 ist im Plan als „(Option)" markiert; Dosierung bauseits RP/KP über X0-Klemmen möglich.

## Niveaumessung Tank (B3) — Funktionsprinzip

![Anordnung Luftfalle / B3](luftfalle-anordnung.svg)

Die Luftfalle (Druckkammer) sitzt unten am Tankboden, ein dünner Luftschlauch führt zum
Drucksensor B3 an XA10 der MIKE2. Steigendes Wasser komprimiert das Luftpolster; über den
Druck erkennt die Steuerung das Niveau und schließt Y1. Zugesetzte Kammer, undichter/geknickter
Schlauch oder Wasser im Schlauch → Steuerung sieht dauerhaft „leer" → Y1 bleibt offen.

### Ersatzteile Niveauregelung (Ersatzteilliste Abschnitt 06.07, Seite 12)

![Explosionszeichnung Niveauregelung 06.07](niveauregelung-0607.png)

| Pos | Ident-Nr. | Bezeichnung |
|---|---|---|
| 1 | 9537961 | Drucksensor (B3, „Level Switch") |
| 2 | 9500044 | Schlauchklemme silber |
| 3 | 0260006 | Schlauch klarsicht Ø5 |
| 4 | 9601265 | Schlauchhalter |
| 5 | 9500045 | Schlauchklemme gelb |
| 6 | 9515957 | Mutter 3/8" |
| 7 | 9515964 | Dichtung |
| 8 | **9515955** | **Luftfalle** („Air Trap") |

## Unterlagen

Lokal in [`unterlagen/`](unterlagen/):

- [`ersatzteilliste-fv130-2.pdf`](unterlagen/ersatzteilliste-fv130-2.pdf) — Ersatzteilliste mit Explosionszeichnungen (400V 50Hz 3P / MIKE 2, zwei Ausgaben: 2002/2004 und 2005/2012). Niveauregelung: Abschnitt 06.07 (S. 12 bzw. 35), Magnetventil/Aquastop: 04.10 (S. 11), Einbauboiler: 08.32 (S. 14)

Externe Quellen (Stand 2026-08):

- [Explosionszeichnung / Ersatzteile FV130.2 — gastroparts.com](https://www.gastroparts.com/de/pan-utensilwaschmaschinen-meiko-fv1302-zeichnung-175209)
- [Betriebsanleitung FV 130.2 / FV 250.2 (PDF, meinemeiko.ch)](https://www.meinemeiko.ch/wp-content/uploads/2021/03/FV_130_2_FV_250_2_Betriebsanleitung_kpl__ab_2002_06.pdf)
- [US-Manual FV 130.2 (PDF, meiko.com)](https://www.meiko.com/fileadmin/editor_upload/meiko.us/Downloads/Pot_and_Pan_washers/FV_130.2/Manual_FV_130-2.pdf)
- [Betriebsanleitung auf ManualsLib (online blätterbar)](https://www.manualslib.de/manual/459486/Meiko-Fv-130-2.html)
- [MEIKO Partnernet Download FV 130.2 / FV 250.2](https://partnernet.meiko-global.com/download/1230/de)

## Störungs-Log

### 2026-08-29 — Füllventil Y1 schließt nicht selbständig

**Fehlerbild:** Y1 bleibt offen, Maschine füllt weiter; schließt erst, wenn Y1 stromlos gemacht wird.

**Diagnose bisher:**
- Y1 stromlos → Ventil schließt ⇒ Ventil mechanisch i.O. (Membran/Sitz dicht),
  die MIKE2 hält Y1 aktiv bestromt.
- ⇒ Steuerung bekommt kein Niveau-Signal. Verdacht in dieser Reihenfolge:
  1. **Luftfalle B3 zugesetzt** (Kalk/Fett am Tankboden) — häufigste Ursache
  2. Luftschlauch geknickt, undicht oder Wasser darin
  3. Sensor B3 bzw. Verkabelung zu XA10 defekt
  4. Falls Überfüllung schon in der Boiler-Füllphase: S2 (Niveau Boiler, XA5) prüfen

**Nächster Schritt:** Luftfalle abschrauben und reinigen, Schlauch ausblasen (nicht spülen),
Probelauf. Sensortest: bei abgezogenem Schlauch leicht in den B3-Anschluss pusten —
Steuerung muss reagieren (Y1 fällt ab).

**Lösung:** _offen — wird nach Reparatur ergänzt._
