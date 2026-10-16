# Performance-Messungen

`log/performance.csv` enthält UTF-8-CSV mit Komma als Trennzeichen, Dezimalpunkt
und einer Kopfzeile. Rotierte Dateien (`performance.csv.1` usw.) besitzen jeweils
eine eigene Kopfzeile. Die bisherige `performance.log` wird nicht verändert.

Während die Verarbeitung läuft, wird frühestens alle zehn Sekunden ein Datensatz
auf Level INFO ausgegeben. Bei langen Verarbeitungsschritten kann das Intervall
länger sein; `interval_s` enthält die tatsächliche Dauer. Auch bei fehlenden Frames
werden die Zähler ausgegeben, solange der Tracking-Thread seine Warteschleife
weiter ausführt. Bei Konfigurationswechsel beginnt ein neues Messfenster; ein
unvollständiges Fenster wird verworfen. Beim Stoppen gibt es keine zusätzliche
Teilintervall-Zeile. LOG_LEVEL=WARNING oder höher unterdrückt die Ausgabe.

## Spalten

- `timestamp_utc`: Ende des Messfensters, ISO-8601 in UTC.
- `session_id`, `generation`: Zuordnung zur Verarbeitungskonfiguration.
- `interval_s`: Tatsächliche Fensterdauer in Sekunden.
- `processing_fps`: Erfolgreich durchlaufene `_process_frame()`-Aufrufe pro Sekunde,
  einschließlich Vorverarbeitung, Tracking, Zeichnen, JPEG-Kodierung und
  Frame-Übergabe. Dies ersetzt `tracking_fps` im Performance-Log. Das API-Feld
  `tracking_fps` wird weiterhin wie bisher separat etwa jede Sekunde aktualisiert.
  Ein JPEG-Fehlschlag ohne Exception zählt wie bisher als verarbeiteter Frame.
- `capture_fps`, `captured_frames`: Empfangene Frames der aktuellen Generation.
- `processed_frames`: Anzahl verarbeiteter Frames im Fenster.
- `dropped_frames`: Noch nicht verarbeitete Frames, die im Übergabepuffer durch
  neuere ersetzt wurden. Keine Netzwerkverluste und keine Verwerfungen beim
  Konfigurationswechsel.
- `pending_events`: Zuletzt gemessene Anzahl noch ausstehender Fahrzeugereignisse.

Für jede folgende Zeitmessung gibt es `<name>_samples`, `<name>_avg_ms` und
`<name>_max_ms`. Ohne Messung ist die Anzahl null; Mittelwert und Maximum sind leer.
Die Aggregate benötigen konstanten Speicher, unabhängig von der Frameanzahl.

| Name | Gemessener Abschnitt |
| --- | --- |
| `frame_age` | Empfang im Programm bis Ende von `_process_frame()`, inklusive Warten im Übergabepuffer. Ohne Kamera-/Netzwerkpuffer und ohne Transport zum Browser. |
| `inference` | Ultralytics `Results.speed['inference']`, reine Modellinferenz. |
| `track_extract` | Gesamter `extract_tracks()`-Aufruf, inklusive Inferenz, Vor-/Nachverarbeitung und Tracker. Keine reine Tracker-Zuordnungszeit. |
| `jpeg_encode` | Aufruf von `cv2.imencode()`. |
| `db_queue` | Einreihen eines Schreibauftrags bis zur Übernahme durch den Writer. |
| `db_write` | Ausführen des Schreibauftrags inklusive Commit/Rollback, ohne Queue-Wartezeit und Logausgabe. Auch fehlgeschlagene Aufträge werden gemessen. |

Messungen werden dem Fenster zugeordnet, in dem sie abgeschlossen werden.
Datenbankwerte umfassen alle Schreibaufträge im Fenster, auch Konfigurationsänderungen.

## Auswertung

```python
import pandas as pd

data = pd.read_csv('log/performance.csv', parse_dates=['timestamp_utc'])
print(data[['timestamp_utc', 'processing_fps', 'capture_fps', 'frame_age_avg_ms']])
```

Beim Zusammenfassen mehrerer Fenster Durchsätze aus der Summe der Framezahlen
geteilt durch die Summe von `interval_s` berechnen. Zeitmittelwerte nach der
jeweiligen Anzahl `<name>_samples` gewichten.
