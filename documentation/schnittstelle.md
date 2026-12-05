# API documentation

Based on `src/api/endpoint.py` and the models in `src/data_struct.py`.
All values in examples are illustrative. Paths in responses refer to the server filesystem.
HTTP responses use `application/json` unless stated otherwise. Requests with a JSON body must use `Content-Type: application/json`.

Common errors for endpoints using the tracker gateway:

- `503 Service Unavailable`: `{"detail": "TrackerService ist nicht bereit"}` when no gateway is available.
- `422 Unprocessable Entity`: invalid path/query/body parameters return FastAPI validation details as an array in `detail`; service `ValueError` exceptions return their message as a string in `detail`.
- `501 Not Implemented`: `{"detail": "Funktion ist noch nicht implementiert"}` if a called gateway method raises `NotImplementedError`.

These gateway errors do not apply to `/health` or the reset/backup placeholders. WebSocket errors are described separately.

## GET /health

### Description

Check API liveness. This does not check database or camera readiness. The implemented route is `/health`, not `/api/health`.

### Parameter

None.

#### Request

```http
GET /health
```

No request body.

#### Response

`200 OK`.

```json
{
  "status": "ok"
}
```

## GET /api/status

### Description

Get processing readiness and tracking FPS. `ready` is true when the last frame update is less than five seconds old. Separate calibration, tracking or trigger mode flags are not returned.

### Parameter

None.

#### Request

```http
GET /api/status
```

No request body.

#### Response

`200 OK` — `ControllerStatus`.

```json
{
  "status": "ok",
  "msg": "show app status",
  "ready": true,
  "tracking_fps": 24.5
}
```

`tracking_fps` is a number or `null`. Without a frame update, `ready` is `false`.

## GET /api/vehicles

### Description

Get vehicle events, newest first, with offset-based pagination.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| pageSize | Query | integer | No | Maximum number of entries; default `25`, minimum `0`. `0` returns an empty list. |
| startIndex | Query | integer | No | Offset; default `0`, minimum `0`. |

#### Request

```http
GET /api/vehicles?pageSize=25&startIndex=0
```

No request body.

#### Response

`200 OK` — `list[VehicleEvent]`.

```json
[
  {
    "id": 1,
    "detected_at": "2026-11-11T10:00:00+00:00",
    "session_id": "example-session",
    "track_id": 42,
    "vehicle_class": "car",
    "confidence": 0.95,
    "photo": {
      "id": 1,
      "path": "photo/vehicle_1.jpg",
      "date": "2026-11-11T10:00:00+00:00"
    }
  }
]
```

An empty result is `[]`. Each event contains integer `id` and `track_id`, string `detected_at`, `session_id` and `vehicle_class`, numeric `confidence`, and `photo` (an object with integer `id`, string `path` and `date`, or `null`).

## GET /api/vehicles/count

### Description

Get integer vehicle counts: `total` for all events, `today` for the current local date, and `week` since Monday of the current week (server local time).

### Parameter

None.

#### Request

```http
GET /api/vehicles/count
```

No request body.

#### Response

`200 OK` — `VehicleCount`.

```json
{
  "total": 150,
  "today": 12,
  "week": 54
}
```

## GET /api/vehicles/{vehicle_id}

### Description

Get one vehicle event by ID.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| vehicle_id | Path | integer | Yes | ID of the requested resource. |

#### Request

```http
GET /api/vehicles/1
```

No request body.

#### Response

`200 OK` — `VehicleEvent`.

```json
{
  "id": 1,
  "detected_at": "2026-11-11T10:00:00+00:00",
  "session_id": "example-session",
  "track_id": 42,
  "vehicle_class": "car",
  "confidence": 0.95,
  "photo": {
    "id": 1,
    "path": "photo/vehicle_1.jpg",
    "date": "2026-11-11T10:00:00+00:00"
  }
}
```

`photo` can be `null`. Returns `404 Not Found` with `{"detail": "Fahrzeug nicht gefunden"}` if the event does not exist.

## GET /api/vehicles/{vehicle_id}/image

### Description

Download the image associated with a vehicle event.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| vehicle_id | Path | integer | Yes | ID of the requested resource. |

#### Request

```http
GET /api/vehicles/1/image
```

No request body.

#### Response

`200 OK`.

Returns the binary image file, not JSON. The content type is inferred from the filename (for example `image/jpeg`).

`404 Not Found` returns a JSON object with one of these `detail` strings:

- `Fahrzeug nicht gefunden`
- `Kein Bild für dieses Fahrzeug vorhanden`
- `Bilddatei nicht gefunden`

## GET /api/settings

### Description

Get the current application settings.

### Parameter

None.

#### Request

```http
GET /api/settings
```

No request body.

#### Response

`200 OK` — `Settings`.

```json
{
  "recording": true,
  "backup_path": "backup",
  "photo_path": "photo",
  "loglevel": 1,
  "log_path": "log",
  "trigger_active": true,
  "roi_active": false,
  "stream": {
    "id": 1,
    "source": "rtsp://camera.example/stream",
    "fps": 25,
    "width": 640,
    "height": 384
  },
  "current_model": {
    "id": 1,
    "name": "visdrone",
    "path": "detection/visdrone.pt"
  },
  "current_tracker": {
    "id": 2,
    "name": "bytetrack",
    "path": "tracking/bytetrack.yaml"
  },
  "trigger": {
    "id": 1,
    "line_start_x": 10,
    "line_start_y": 10,
    "line_end_x": 310,
    "line_end_y": 110,
    "threshold": 10,
    "mechanism": 1
  },
  "roi": {
    "id": 1,
    "roi_left_up_x": 0,
    "roi_left_up_y": 0,
    "roi_right_down_x": 320,
    "roi_right_down_y": 320
  }
}
```

`recording`, `trigger_active` and `roi_active` are booleans; `loglevel` is an integer; the path fields are strings. The nested configurations match the corresponding endpoints below. `current_model` and `current_tracker` use `GenericModel` (`id`, `name`, `path`); `current_model` does not include `detection_class` here. `stream.fps` can be `null`.

## PUT /api/settings/stream

### Description

Save the video stream configuration.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| id | Body | integer | Yes | Required by the request model; the stored stream configuration is updated. |
| source | Body | string | Yes | Nonempty video source. |
| fps | Body | integer or null | Yes | Requested FPS; use `null` when unspecified. |
| width | Body | integer | Yes | Frame width, at least `1`. |
| height | Body | integer | Yes | Frame height, at least `1`. |

#### Request

```http
PUT /api/settings/stream
Content-Type: application/json
```

```json
{
  "id": 1,
  "source": "rtsp://camera.example/stream",
  "fps": 25,
  "width": 640,
  "height": 384
}
```

#### Response

`200 OK` — `Stream`.

```json
{
  "id": 1,
  "source": "rtsp://camera.example/stream",
  "fps": 25,
  "width": 640,
  "height": 384
}
```

All fields, including `fps` and `id`, must be present. Returns the saved configuration. Invalid source or dimensions result in `422`.

## PUT /api/settings/triggerline

### Description

Save the trigger line configuration.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| id | Body | integer | Yes | Required by the request model; the currently selected trigger line is updated. |
| line_start_x | Body | integer | Yes | Start point x-coordinate. |
| line_start_y | Body | integer | Yes | Start point y-coordinate. |
| line_end_x | Body | integer | Yes | End point x-coordinate. |
| line_end_y | Body | integer | Yes | End point y-coordinate. |
| threshold | Body | integer | Yes | Trigger threshold, greater than `0`. |
| mechanism | Body | integer | Yes | `1` = ORIENTATION, `2` = AREA. |

#### Request

```http
PUT /api/settings/triggerline
Content-Type: application/json
```

```json
{
  "id": 1,
  "line_start_x": 10,
  "line_start_y": 10,
  "line_end_x": 310,
  "line_end_y": 110,
  "threshold": 10,
  "mechanism": 1
}
```

#### Response

`200 OK` — `TriggerLine`.

```json
{
  "id": 1,
  "line_start_x": 10,
  "line_start_y": 10,
  "line_end_x": 310,
  "line_end_y": 110,
  "threshold": 10,
  "mechanism": 1
}
```

Start and end points must differ. Invalid threshold, mechanism or identical points result in `422`.

## POST /api/settings/triggerline/show

### Description

Toggle trigger line visibility in the live view. Each call inverts the current state.

### Parameter

None.

#### Request

```http
POST /api/settings/triggerline/show
```

No request body.

#### Response

`200 OK` — `ControllerConfig`.

```json
{
  "status": "ok",
  "msg": "trigger show changed to True",
  "enabled": true
}
```

`enabled` is the new state. When disabled, `msg` is `trigger show changed to False`.

## PUT /api/settings/roi

### Description

Save the region of interest (ROI).

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| roi_left_up_x | Body | integer | Yes | Top-left x-coordinate. |
| roi_left_up_y | Body | integer | Yes | Top-left y-coordinate. |
| roi_right_down_x | Body | integer | Yes | Bottom-right x-coordinate. |
| roi_right_down_y | Body | integer | Yes | Bottom-right y-coordinate. |

#### Request

```http
PUT /api/settings/roi
Content-Type: application/json
```

```json
{
  "roi_left_up_x": 0,
  "roi_left_up_y": 0,
  "roi_right_down_x": 320,
  "roi_right_down_y": 320
}
```

#### Response

`200 OK` — `Roi`.

```json
{
  "id": 1,
  "roi_left_up_x": 0,
  "roi_left_up_y": 0,
  "roi_right_down_x": 320,
  "roi_right_down_y": 320
}
```

The request uses `RoiConfig` without an `id`; the response additionally contains the stored integer `id`.

## POST /api/settings/roi/show

### Description

Toggle ROI visibility in the live view. Each call inverts the current state.

### Parameter

None.

#### Request

```http
POST /api/settings/roi/show
```

No request body.

#### Response

`200 OK` — `ControllerConfig`.

```json
{
  "status": "ok",
  "msg": "roi show changed to True",
  "enabled": true
}
```

`enabled` is the new state. When disabled, `msg` is `roi show changed to False`.

## GET /api/settings/model

### Description

Get all available detection models.

### Parameter

None.

#### Request

```http
GET /api/settings/model
```

No request body.

#### Response

`200 OK` — `list[DetectionModel]`.

```json
[
  {
    "id": 1,
    "name": "visdrone",
    "path": "detection/visdrone.pt",
    "detection_class": 3
  }
]
```

`id` is an integer; `name` and `path` are strings. `detection_class` is an integer class ID. An empty result is `[]`.

## GET /api/settings/model/current

### Description

Get the currently selected detection model.

### Parameter

None.

#### Request

```http
GET /api/settings/model/current
```

No request body.

#### Response

`200 OK` — `DetectionModel`.

```json
{
  "id": 1,
  "name": "visdrone",
  "path": "detection/visdrone.pt",
  "detection_class": 3
}
```

`id` is an integer; `name` and `path` are strings. `detection_class` is an integer class ID.

## GET /api/settings/model/{model_id}

### Description

Get one detection model by ID.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| model_id | Path | integer | Yes | ID of the requested resource. |

#### Request

```http
GET /api/settings/model/1
```

No request body.

#### Response

`200 OK` — `DetectionModel`.

```json
{
  "id": 1,
  "name": "visdrone",
  "path": "detection/visdrone.pt",
  "detection_class": 3
}
```

Returns `404 Not Found` with `{"detail": "Modell nicht gefunden"}` if the resource does not exist.

## POST /api/settings/model/current/{model_id}

### Description

Select and save the current detection model.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| model_id | Path | integer | Yes | ID of the requested resource. |

#### Request

```http
POST /api/settings/model/current/1
```

No request body.

#### Response

`200 OK` — `DetectionModel`.

```json
{
  "id": 1,
  "name": "visdrone",
  "path": "detection/visdrone.pt",
  "detection_class": 3
}
```

Returns the selected detection model. A nonexistent nonnegative ID results in `422` with `{"detail": "Modell <id> existiert nicht"}`.

## GET /api/settings/tracker

### Description

Get all available trackers.

### Parameter

None.

#### Request

```http
GET /api/settings/tracker
```

No request body.

#### Response

`200 OK` — `list[GenericModel]`.

```json
[
  {
    "id": 2,
    "name": "bytetrack",
    "path": "tracking/bytetrack.yaml"
  }
]
```

`id` is an integer; `name` and `path` are strings. An empty result is `[]`.

## GET /api/settings/tracker/current

### Description

Get the currently selected tracker.

### Parameter

None.

#### Request

```http
GET /api/settings/tracker/current
```

No request body.

#### Response

`200 OK` — `GenericModel`.

```json
{
  "id": 2,
  "name": "bytetrack",
  "path": "tracking/bytetrack.yaml"
}
```

`id` is an integer; `name` and `path` are strings.

## GET /api/settings/tracker/{tracker_id}

### Description

Get one tracker by ID.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| tracker_id | Path | integer | Yes | ID of the requested resource. |

#### Request

```http
GET /api/settings/tracker/2
```

No request body.

#### Response

`200 OK` — `GenericModel`.

```json
{
  "id": 2,
  "name": "bytetrack",
  "path": "tracking/bytetrack.yaml"
}
```

Returns `404 Not Found` with `{"detail": "Tracker nicht gefunden"}` if the resource does not exist.

## POST /api/settings/tracker/current/{tracker_id}

### Description

Select and save the current tracker.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| tracker_id | Path | integer | Yes | ID of the requested resource. |

#### Request

```http
POST /api/settings/tracker/current/2
```

No request body.

#### Response

`200 OK` — `GenericModel`.

```json
{
  "id": 2,
  "name": "bytetrack",
  "path": "tracking/bytetrack.yaml"
}
```

Returns the selected tracker. A nonexistent nonnegative ID results in `422` with `{"detail": "Tracker <id> existiert nicht"}`.

## POST /api/settings/reset

### Description

Reset settings. This operation is not implemented.

### Parameter

None.

#### Request

```http
POST /api/settings/reset
```

No request body.

#### Response

`501 Not Implemented`.

```json
{
  "detail": "Reset ist noch nicht implementiert"
}
```

## GET /api/settings/backup

### Description

List backups. This operation is not implemented.

### Parameter

None.

#### Request

```http
GET /api/settings/backup
```

No request body.

#### Response

`501 Not Implemented`.

```json
{
  "detail": "Backup-Abfrage ist noch nicht implementiert"
}
```

## POST /api/settings/backup

### Description

Create a backup. This operation is not implemented.

### Parameter

None.

#### Request

```http
POST /api/settings/backup
```

No request body.

#### Response

`501 Not Implemented`.

```json
{
  "detail": "Backup ist noch nicht implementiert"
}
```

## POST /api/settings/backup/{backup_id}

### Description

Restore a backup. This operation is not implemented.

### Parameter

| Name | Location | Type | Required | Description |
| --- | --- | --- | --- | --- |
| backup_id | Path | integer | Yes | ID of the requested resource. |

#### Request

```http
POST /api/settings/backup/1
```

No request body.

#### Response

`501 Not Implemented`.

```json
{
  "detail": "Backup-Wiederherstellung ist noch nicht implementiert"
}
```

## POST /api/settings/recording

### Description

Toggle whether counted vehicle events are saved. Each call inverts the current recording state.

### Parameter

None.

#### Request

```http
POST /api/settings/recording
```

No request body.

#### Response

`202 Accepted` — `ControllerConfig`.

```json
{
  "status": "ok",
  "msg": "trigger show changed to True",
  "enabled": true
}
```

`enabled` is the new recording state. The current implementation also uses the text `trigger show changed to True` / `trigger show changed to False` for this endpoint.

## WebSocket /ws/log

### Description

Stream log entries. After connecting, the server sends the available log history, followed by new entries, one JSON message per entry.

### Parameter

None.

#### Request

Open a WebSocket connection to `ws://<host>/ws/log` (or `wss://` with TLS). No client message or request body is required.

#### Response

JSON text messages with string fields `timestamp` (UTC ISO 8601), `level`, `logger` and `message`:

```json
{
  "timestamp": "2026-11-11T10:00:00+00:00",
  "level": "info",
  "logger": "endpoint",
  "message": "Example log entry"
}
```

`level` is the lowercase logging level, or `exception` for entries with exception information. If the tracker gateway is unavailable, the server closes the accepted connection with code `1013` and reason `TrackerService ist nicht bereit`.

## WebSocket /ws/frames

### Description

Stream live video frames as binary WebSocket messages.

### Parameter

None.

#### Request

Open a WebSocket connection to `ws://<host>/ws/frames` (or `wss://` with TLS). No client message or request body is required.

#### Response

Each binary message contains one frame. The current processing implementation encodes frames as JPEG. There is no JSON wrapper or Base64 encoding.

If the tracker gateway is unavailable, the server closes the accepted connection with code `1013` and reason `TrackerService ist nicht bereit`.
