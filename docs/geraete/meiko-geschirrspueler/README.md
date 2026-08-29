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
