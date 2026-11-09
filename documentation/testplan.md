# Testplan: Fahrzeugzählung an Parkraumeinfahrten

## Umfang und Ziel

Ziel ist die Untersuchung, wie zuverlässig die entwickelte kamerabasierte Lösung Fahrzeuge an einer Parkraumeinfahrt auf einem Raspberry Pi erkennt, verfolgt und zählt. Im Mittelpunkt stehen typische Fahrverhalten sowie erschwerte Situationen durch geringe Fahrzeugabstände, unterschiedliche Geschwindigkeiten und zeitweise Verdeckungen. Neben der Zählqualität wird die Verarbeitungsleistung auf Raspberry Pi 4B und Raspberry Pi 5 untersucht.

## Testumgebung

Die Tests finden auf einer gestellten Parkanlage bei Designa in Kiel statt. Der Versuchsbereich wird für die Messungen isoliert genutzt, sodass zufälliger Verkehr die geplanten Abläufe möglichst nicht beeinflusst. Unvorhergesehene Einflüsse werden dennoch protokolliert.

Die Durchführung erfolgt tagsüber im Freien bei normalen Lichtverhältnissen. Pro Messblock werden Uhrzeit, Bewölkung, Schattenwurf, Blendung und Zustand der Fahrbahn dokumentiert. Kameraposition und Bildausschnitt bleiben während einer Messreihe unverändert.

Die Konfiguration der Einfahrt erfolgt durch Designa und wieder nachträglich angefügt.

### Hardware

- Kamera: Hikvision DS-2CD2423G2-I
- Raspberry Pi 4B.
- Raspberry Pi 5.

Für beide Rechner sind RAM-Ausstattung, Betriebssystem, Speichermedium, Netzteil und Kühlung festzuhalten. Für die Kamera werden Montagehöhe, Blickwinkel, Abstand zur Referenzlinie sowie Streamauflösung und Bildrate dokumentiert. Eine Skizze oder ein Foto zeigt Fahrspur, Kameraposition, Erfassungsbereich und Referenzlinie.

### Software

Die entwickelte Software basiert auf Python 3, OpenCV und dem YOLO-Framework von Ultralytics.

Vor der Messung werden folgende Angaben gesichert:

- Softwarestand, Python-, Ultralytics- und OpenCV-Version.
- YOLO-Modell, Exportformat.
- Tracker und dessen Konfiguration.
- Konfidenz-Schwellenwert, Position der Zähllinie und Erfassungsbereich (ROI).
- Streamauflösung und Bildrate sowie Aufnahme-, Vorschau- und Logging-Einstellungen.

Die Konfiguration bleibt innerhalb eines Messblocks unverändert. Kalibrierungsfahrten werden getrennt von der Hauptmessung durchgeführt.

## Testanforderungen

### Infrastruktur und Gegenstände

- Stromversorgung
    - passende Netzteile für Kamera und Raspberry Pis
    - erforderliche Verlängerungskabel
- Netzwerk-Switch und Patchkabel für Kamera und Raspberry Pis
- Stativ und Kamera Kamerahalterung
- Bedienrechner Konfiguration, Überwachung und Dokumentation
- Mindestens drei Fahrzeuge mit Fahrpersonal
- Maßband und Bodenmarkierungen
- Referenzaufzeichnung

## Testaufbau

Der Testaufbau umfasst eine einzelne Einfahrtsspur mit einer Schrankenanlage. Die Fahrzeuge nähern sich der Schranke innerhalb der Fahrspur und setzen ihre Fahrt nach dem Passieren der Schranke in Richtung der Parkanlage fort. Der untersuchte Bereich umfasst sowohl die Zufahrt vor der Schranke als auch den anschließenden Fahrbahnabschnitt hinter der Schranke.

Die Kamera wird auf einem Stativ in etwa 2 m Höhe über der Fahrbahn montiert. Ihre Blickrichtung verläuft horizontal, also parallel zum Boden. Die Kamera befindet sich seitlich außerhalb der Fahrspur und erfasst die Einfahrt einschließlich der Schrankenanlage. 

Der Bildausschnitt wird so gewählt, dass die Schrankenanlage sowie die Fahrbahn vor und hinter der Schranke sichtbar sind. Etwa zwei Drittel des erfassten Fahrbahnabschnitts liegen vor der Schranke, etwa ein Drittel dahinter. 

Die folgende Abbildung zeigt die grundsätzliche räumliche Anordnung

![Kameraposition zu Einfahrt](testaufbau_einfahrtzaehlung.svg)

## Testfälle

### Hauptmessung: 130 Einfahrten

Die Geschwindigkeitsbereiche sind zunächst mit etwa 5 km/h (langsam), 10 km/h (normal) und bis zu 15 km/h (zügig) angesetzt.

| ID | Testfall und Ablauf | Umfang | Erwartetes Ergebnis |
| --- | --- | --- | --- |
| T01 | Normale Einzelfahrt: Ein Fahrzeug fährt mittig mit normaler Geschwindigkeit ein. Das nächste startet erst, wenn das vorherige den Erfassungsbereich verlassen hat. | 20 Einzelfahrten = 20 Durchfahrten | Genau ein gespeichertes Zählereignis je Fahrzeug. |
| T02 | Langsame Einzelfahrt: Wie T01, jedoch mit langsamer Geschwindigkeit ohne Halt. | 20 Einzelfahrten = 20 Durchfahrten | Genau eine Zählung auch bei langer Sichtbarkeit. |
| T03 | Zügige Einzelfahrt: Wie T01 mit der höchsten vor Ort vereinbarten Testgeschwindigkeit. | 20 Einzelfahrten = 20 Durchfahrten | Keine ausgelassenen Fahrzeuge durch kurze Sichtbarkeit. |
| T04 | Fahrzeugfolge mit deutlichem Abstand: Drei Fahrzeuge fahren mit gleicher, normaler Geschwindigkeit nacheinander ein und sind zeitweise gleichzeitig im Bild. | 5 Folgen mit 3 Fahrzeuge = 15 Durchfahrten | Drei getrennte Zählereignisse je Folge. |
| T05 | Dichte Fahrzeugfolge: Drei Fahrzeuge fahren langsam und mit geringem Abstand hintereinander ein. Den Stoßstangenabstand protokolieren| 5 Folgen mit 3 Fahrzeuge = 15 Durchfahrten | Jedes Fahrzeug wird trotz Nähe getrennt und genau einmal gezählt. |
| T06 | Stop-and-go: Ein Fahrzeug hält etwa 5 Sekunden vor der Zähllinie, fährt an, hält im Bereich der Linie erneut etwa 5 Sekunden und setzt die Einfahrt fort. | 15 Einzelfahrten = 15 Durchfahrten | Genau eine Zählung je abgeschlossener Einfahrt; keine Mehrfachzählung durch Stillstand oder Anfahren. |
| T07 | Seitlich versetzte Einfahrt: Fahrzeuge durchfahren die Spur innerhalb ihrer Grenzen links beziehungsweise rechts versetzt und gegebenenfalls leicht schräg. | 10 Einzelfahrten, je 5 links/rechts = 10 Durchfahrten | Genau eine Zählung unabhängig von der Position innerhalb der Spur. |
| T08 | Teilverdeckung: Ein Fahrzeug fährt mit normaler Geschwindigkeit ein. Teile des Fahrzeuges sind stellenweise verdeckt. Verdeckung dokumentieren. | 10 Einzelfahrten = 10 Durchfahrten | Zwei getrennte Zählereignisse je Folge trotz Teilverdeckung. |
| T09 | Annäherung mit Abbruch : Ein Fahrzeug nähert sich der Linie, hält davor, setzt zurück und fährt dann ein | 5 Einzelfahrten = 5 Durchfahrten | Keine Zählung beim Abbruch |
| **Summe** | | **130 Durchfahrten** | **130 zuordenbare Ereignisse, ohne zusätzliche Fehlzählungen.** |

### Ergänzende Negativ- und Grenztests

Diese Tests enthalten keine regulären Einfahrten. Sie prüfen insbesondere, ob das System Ereignisse ohne vollständige Einfahrt erzeugt.

| ID | Ablauf und Umfang | Fachlich erwartetes Ergebnis |
| --- | --- | --- |
| N01 | Leere Einfahrt mindestens 5 Minuten beobachten. | Keine Fahrzeugzählung. |
| N02 | 5-mal an die Linie heranfahren, davor halten und zurücksetzen, ohne sie zu überqueren. | Keine Einfahrt zählen. |
| N03 | Ein Fahrzeug mindestens 60 Sekunden nahe der Linie abstellen, ohne sie zu überqueren. | Keine Zählung allein durch Stillstand oder schwankende Erkennungsboxen. |
