# Camera Tracker

`StreamView` liest innerhalb des Web-API-Containers einen von OpenCV unterstützten
Stream (z. B. RTSP) und legt immer nur das neueste JPEG im Arbeitsspeicher ab.
Die API sendet die Frames per WebSocket an das Canvas im React-Frontend und liefert
außerdem den React-Build aus.

Das Tracking verarbeitet ohne FPS-Limit immer den neuesten verfügbaren Frame.
Währenddessen eintreffende Frames ersetzen den wartenden Frame, sodass keine
Warteschlange entsteht. `OUTPUT_FPS` begrenzt nur die Vorschau ohne Tracking.
Die tatsächlich erreichten Tracking-FPS werden über Messfenster von mindestens
einer Sekunde berechnet und als `Tracking-FPS` im Log ausgegeben; die Messung
schließt Wartezeit auf Kameraframes sowie JPEG-Ausgabe ein.

## Start

Eine `.env` im Verzeichnis `production` anlegen:

```env
SOURCE_URL=rtsp://user:password@camera:554/stream
JPEG_QUALITY=80
OUTPUT_FPS=15
TRACKER_CONFIG=bytetrack.yaml
MIN_TRACK_OBSERVATIONS=1
DISTANCE_WRITE_INTERVAL=1
```

Danach `docker compose up --build` ausführen. Das Frontend ist unter
<http://localhost:8000> erreichbar.

Standalone-Aufruf im Container ohne Frontend:
`docker compose run --rm web_api python stream.py`

### Raspberry Pi 4

Ein 64-Bit-Betriebssystem (`uname -m`: `aarch64`) verwenden. Das Dockerfile
installiert das zusammenpassende Versionspaar `torch==2.9.1` und
`torchvision==0.24.1`, für das Python-3.12-ARM64-Pakete verfügbar sind.
Nach Änderungen am Dockerfile das Image mit `docker compose build web_api`
neu bauen und anschließend mit `docker compose up -d` starten.

Falls der Pi selbst die Paketserver erreicht, der Build aber mit
`Network is unreachable` scheitert, kann er das Host-Netzwerk verwenden:

```sh
BUILD_NETWORK=host docker compose build web_api
docker compose up -d
```

Alternativ `BUILD_NETWORK=host` in der `.env` setzen. Diese Einstellung gilt
nur für den Build; die Portfreigabe des laufenden Containers bleibt gleich.


## API

Die folgenden Beispiele gehen von `http://localhost:8000` als Basis-URL aus.
Die POST-Endpunkte erwarten keinen Request-Body.

### HTTP-Endpunkte

#### `GET /api/status`

Liefert den Zustand des Kamera-Streams und der Bildverarbeitung.

```json
{
  "ready": true,
  "frame_age_seconds": 0.04,
  "calibration_enabled": false,
  "tracking_enabled": true,
  "distance_calc_enabled": false
}
```

`ready` ist `true`, wenn innerhalb der letzten fünf Sekunden ein Frame empfangen
wurde. Solange noch kein Frame vorliegt, ist `frame_age_seconds` gleich `null`.

#### `POST /api/calibration`

Schaltet die Kamerakalibrierung ein oder aus und liefert den neuen Zustand.

```json
{
  "status": "ok",
  "calibration_enabled": true
}
```

#### `POST /api/tracking`

Schaltet Objekterkennung und Tracking ein oder aus. Beim Ausschalten des Trackings
wird auch die Distanzberechnung deaktiviert.

```json
{
  "status": "ok",
  "tracking_enabled": true,
  "distance_calc_enabled": false
}
```

#### `POST /api/distance`

Schaltet die Distanzberechnung ein oder aus. Sie kann nur aktiviert werden, wenn
das Tracking eingeschaltet ist.

```json
{
  "status": "ok",
  "distance_calc_enabled": true
}
```

#### `GET /api/vehicles/count`

Liefert die persistierten Fahrzeuganzahlen insgesamt, für den aktuellen Tag und
für die aktuelle Woche.

```json
{
  "total": 120,
  "today": 14,
  "week": 63
}
```

#### `GET /api/vehicles/events`

Liefert die zuletzt erkannten Fahrzeuge in absteigender zeitlicher Reihenfolge.
Der optionale Query-Parameter `limit` legt die maximale Anzahl fest. Der
Standardwert ist `50`; serverseitig wird der Wert auf den Bereich `1` bis `500`
begrenzt.

```text
GET /api/vehicles/events?limit=10
```

```json
[
  {
    "id": 42,
    "detected_at": "2026-09-03T12:34:56+00:00",
    "session_id": "c68882d7-925e-46ac-a415-d8c2259946bc",
    "track_id": 7,
    "vehicle_class": "car",
    "confidence": 0.91
  }
]
```

#### `GET /api/settings/triggerline`

Liefert die aktuell gespeicherte Konfiguration der Trigger-Linie.

```json
{
  "line_start_x": 10,
  "line_start_y": 10,
  "line_end_x": 30,
  "line_end_y": 10,
  "line_width": 5
}
```

#### `POST /api/settings/triggerline`

Speichert eine neue Konfiguration der Trigger-Linie. Alle fünf Felder werden als
Ganzzahlen erwartet. Die gespeicherte Konfiguration wird zurückgegeben.

```json
{
  "line_start_x": 125,
  "line_start_y": 240,
  "line_end_x": 680,
  "line_end_y": 245,
  "line_width": 5
}
```

#### `GET /health`

Healthcheck des Containers.

```json
{
  "status": "ok"
}
```

### WebSocket-Endpunkte

#### `WS /ws/frames`

Sendet jedes verarbeitete Kamera-Frame als binäre JPEG-Nachricht. Direkt nach
dem Verbindungsaufbau wird das aktuellste verfügbare Frame gesendet; anschließend
folgt bei jeder Aktualisierung eine weitere Nachricht. Das React-Frontend
dekodiert diese Nachrichten und zeichnet sie in das Canvas.

Lokale WebSocket-URL: `ws://localhost:8000/ws/frames`. Bei HTTPS muss entsprechend
das Protokoll `wss://` verwendet werden.

#### `WS /ws`

Sendet strukturierte Logeinträge als JSON. Neue Verbindungen erhalten zunächst
bis zu 100 gepufferte Einträge und danach alle neuen Nachrichten.

```json
{
  "timestamp": "2026-09-03T12:34:56.789000+00:00",
  "level": "info",
  "logger": "image-processing",
  "message": "Videoquelle verbunden"
}
```

Mögliche Log-Level sind unter anderem `debug`, `info`, `warning`, `error`,
`critical` und `exception`.

### Frontend und API-Schema

- `GET /` und alle nicht anderweitig belegten Pfade liefern das React-Frontend
  beziehungsweise vorhandene statische Dateien aus.
- `GET /docs` stellt die interaktive Swagger-UI von FastAPI bereit.
- `GET /redoc` stellt die ReDoc-Dokumentation bereit.
- `GET /openapi.json` liefert das OpenAPI-Schema der HTTP-API.
