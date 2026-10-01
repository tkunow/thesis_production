import asyncio
import logging
import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from stream import StreamView
from counter import TriggerMechanism
from persistence import EventReader
from custom_types import Line, Point, Rectangle

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger("web-api")

class StatusConfig(BaseModel):
    status: str
    msg: str

class ControllerConfig(StatusConfig):
    enabled: bool

class ControllerStatus(StatusConfig):
    ready: bool
    recording_enabled: bool
    show_trigger: bool
    show_roi: bool

class LineConfig(BaseModel):
    line_start_x: int
    line_start_y: int
    line_end_x: int
    line_end_y: int
    threshold: int
    mechanism: int

class RoiConfig(BaseModel):
    roi_left_up_x: int
    roi_left_up_y: int
    roi_right_down_x: int
    roi_right_down_y: int

class VehicleEvent(BaseModel):
    id: int
    detected_at: str
    vehicle_class: str
    confidence: float
    path: str

class VehicleCount(BaseModel):
    total: int
    today: int
    week: int

class DetectionModel(BaseModel):
    id: int
    name: str
    path: str

class TrackingModel(BaseModel):
    id: int
    name: str
    path: str

class TriggerLine(LineConfig):
    id: int

class Roi(RoiConfig):
    id: int

class Stream(BaseModel):
    id: int
    source: str
    fps: int | None
    width: int
    height: int

class Settings(BaseModel):
    backup_path: str
    photo_path: str
    loglevel: int
    trigger_active: int
    roi_active: int
    stream: Stream
    current_model: DetectionModel
    current_tracker: TrackingModel
    trigger: TriggerLine
    roi: Roi

class BackupItem(BaseModel):
    id: int
    date: str
    path: str

class WebSocketLogHandler(logging.Handler):
    """Forwards log records to bounded asyncio queues without blocking worker threads."""

    def __init__(self, history_size: int = 100, queue_size: int = 200) -> None:
        super().__init__()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.history = deque(maxlen=history_size)
        self.subscribers: set[asyncio.Queue] = set()
        self.queue_size = queue_size

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def stop(self) -> None:
        self.loop = None
        self.subscribers.clear()

    def emit(self, record: logging.LogRecord) -> None:
        if self.loop is None or self.loop.is_closed():
            return
        level = "exception" if record.exc_info else record.levelname.lower()
        message = record.getMessage()
        if record.exc_info:
            traceback = logging.Formatter().formatException(record.exc_info)
            message = f"{message}\n{traceback}"
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": level,
            "logger": record.name,
            "message": message,
        }
        self.loop.call_soon_threadsafe(self._publish, payload)

    def _publish(self, payload: dict) -> None:
        self.history.append(payload)
        for queue in self.subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(payload)

    def subscribe(self) -> tuple[asyncio.Queue, list[dict]]:
        queue = asyncio.Queue(maxsize=self.queue_size)
        self.subscribers.add(queue)
        return queue, list(self.history)

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self.subscribers.discard(queue)


log_handler = WebSocketLogHandler()
logging.getLogger().addHandler(log_handler)


class FrameStore:
    def __init__(self) -> None:
        self.frame: bytes | None = None
        self.sequence = 0
        self.updated_at: float | None = None
        self.condition = asyncio.Condition()

    async def update(self, frame: bytes) -> None:
        async with self.condition:
            self.frame = frame
            self.sequence += 1
            self.updated_at = time.time()
            self.condition.notify_all()

    async def next_frame(self, sequence: int) -> tuple[bytes, int]:
        async with self.condition:
            await self.condition.wait_for(lambda: self.sequence > sequence)
            return self.frame or b"", self.sequence


frames = FrameStore()
stream_view: StreamView | None = None
database_path = Path(os.getenv("DATABASE_PATH", "/app/data/tracker.db"))
event_reader = EventReader(database_path)

@asynccontextmanager
async def lifespan(_: FastAPI):
    global stream_view
    loop = asyncio.get_running_loop()
    log_handler.start(loop)

    def publish_frame(frame: bytes) -> None:
        asyncio.run_coroutine_threadsafe(frames.update(frame), loop)

    # TODO: use DB entry as default
    stream_view = StreamView(
        source_url="rtsp://rstpUser:1B9p27HXwgAH1H@192.168.1.64:554/Streaming/channels/102",
        on_frame=publish_frame,
        reconnect_delay=float(os.getenv("RECONNECT_DELAY", "3")),
        database_path=database_path,
    )
    processing_thread = threading.Thread(target=stream_view.run, name="image-processing", daemon=True)
    processing_thread.start()

    try:
        yield
    finally:
        stream_view.stop()
        await asyncio.to_thread(processing_thread.join, 5)
        log_handler.stop()


app = FastAPI(title="Tracker Stream API", lifespan=lifespan)

# TODO: übermittel Stream information
@app.get("/api/status", response_model=ControllerStatus)
async def status() -> ControllerStatus:
    age = time.time() - frames.updated_at if frames.updated_at else None
    return ControllerStatus(
        status="ok",
        msg="show Controller status",
        ready=age is not None and age < 5,
        recording_enabled=stream_view.vehicle_counter.recording_enabled if stream_view else False,
        show_trigger=bool(await asyncio.to_thread(event_reader.get_trigger_active)),
        show_roi=bool(await asyncio.to_thread(event_reader.get_roi_active)),
    )

# TODO: check Database, check video stream
@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}

@app.get("/api/vehicles", response_model=list[VehicleEvent])
async def get_vehicles(pageSize=25, startIndex=0) -> list[VehicleEvent]:
    return await asyncio.to_thread(event_reader.get_vehicles, pageSize, startIndex)

@app.get("/api/vehicles/count", response_model=VehicleCount)
async def get_vehicle_count() -> VehicleCount:
    return await asyncio.to_thread(event_reader.get_vehicle_count)

# TODO: improve exception handling with None type
@app.get("/api/vehicles/{vehicle_id}", response_model=VehicleEvent)
async def get_specific_vehicles(vehicle_id: int) -> VehicleEvent:
    return await asyncio.to_thread(event_reader.get_specific_vehicles, vehicle_id)

@app.get("/api/vehicles/{vehicle_id}/image")
async def get_vehicle_image(vehicle_id: int) -> FileResponse:
    vehicle = await asyncio.to_thread(event_reader.get_specific_vehicles, vehicle_id) 
    if vehicle is None:
        raise HTTPException(status_code=404, detail="Fahrzeug nicht gefunden")

    image_path = Path(vehicle["path"])
    if not await asyncio.to_thread(image_path.is_file):
        raise HTTPException(status_code=404, detail="Bilddatei nicht gefunden")

    return FileResponse(image_path, media_type="image/png")

# TODO: api/restart Restart the container

@app.get("/api/settings", response_model=Settings)
async def get_settings() -> Settings:
    return await asyncio.to_thread(event_reader.get_settings)

@app.get("/api/settings/triggerline", response_model=TriggerLine)
async def get_triggerline() -> TriggerLine:
    return await asyncio.to_thread(event_reader.get_trigger)

@app.put("/api/settings/stream", response_model=Stream)
async def update_video_source(config: Stream) -> Stream:
    if stream_view is None:
        raise HTTPException(status_code=503, detail="Bildverarbeitung ist nicht bereit")

    stream = config.model_dump()

    LOGGER.info("Stream config: %s", stream)

    # TODO: set new stream config in StreamView/ Counter/ FrameProcessing

    return await asyncio.to_thread(
        stream_view.event_writer.save_stream_config,
        stream,
    )

@app.put("/api/settings/triggerline", response_model=TriggerLine)
async def update_triggerline(config: TriggerLine) -> TriggerLine:
    if stream_view is None:
        raise HTTPException(status_code=503, detail="Bildverarbeitung ist nicht bereit")

    trigger = config.model_dump()

    LOGGER.info("Line config: %s", trigger)

    stream_view.vehicle_counter.set_trigger_line(
        Line(
            Point(trigger["line_start_x"], trigger["line_start_y"]),
            Point(trigger["line_end_x"], trigger["line_end_y"])
        ),
        trigger["threshold"],
        TriggerMechanism(trigger["mechanism"])
    )

    return await asyncio.to_thread(
        stream_view.event_writer.save_triggerline,
        trigger,
    )

@app.post("/api/settings/triggerline/show", response_model=ControllerConfig)
async def get_trigger_show() -> ControllerConfig:
    show = await asyncio.to_thread(event_reader.get_trigger_active)
    LOGGER.info("activate trigger: %s", not bool(show))
    await asyncio.to_thread(stream_view.event_writer.set_trigger_show, int(not bool(show)),)

    return ControllerConfig(status="ok", msg=f"trigger show changed to {not bool(show)}",  enabled=(not bool(show)))

@app.get("/api/settings/roi", response_model=Roi)
async def get_roi() -> Roi:
    return await asyncio.to_thread(event_reader.get_roi)

@app.put("/api/settings/roi", response_model=Roi)
async def update_roi(config: RoiConfig) -> Roi:
    if stream_view is None:
        raise HTTPException(status_code=503, detail="Bildverarbeitung ist nicht bereit")
    roi = config.model_dump()

    LOGGER.info("Roi config: %s", roi)

    await asyncio.to_thread(
        stream_view.set_roi,
        Rectangle(
            Point(roi["roi_left_up_x"], roi["roi_left_up_y"]),
            Point(roi["roi_right_down_x"], roi["roi_right_down_y"])
        )
     )

    return await asyncio.to_thread(
        stream_view.event_writer.save_roi,
        roi,
    )
@app.post("/api/settings/roi/show", response_model=ControllerConfig)
async def get_roi_show() -> ControllerConfig:
    show = await asyncio.to_thread(event_reader.get_roi_active)
    LOGGER.info("activate roi: %s", not bool(show))
    await asyncio.to_thread(stream_view.event_writer.set_roi_show, int(not bool(show)),)

    return ControllerConfig(status="ok", msg=f"roi show changed to {not bool(show)}",  enabled=(not bool(show)))

# TODO: route "api/settings/debug/show" um plot_im in LiveView zu zeigen
# TODO: route "api/settings/debug" debug info für tracking

@app.get("/api/settings/model", response_model=list[DetectionModel])
async def get_models() -> list[DetectionModel]:
    return await asyncio.to_thread(event_reader.get_models)

@app.get("/api/settings/model/current", response_model=DetectionModel)
async def get_current_model() -> DetectionModel:
    return await asyncio.to_thread(event_reader.get_current_model)

@app.get("/api/settings/model/{model_id}", response_model=DetectionModel)
async def get_specefic_model(model_id: int) -> DetectionModel:
    return await asyncio.to_thread(event_reader.get_specific_model, model_id)

@app.post("/api/settings/model/current/{model_id}", response_model=DetectionModel)
async def change_models(model_id: int) -> DetectionModel:
    if stream_view is None:
        raise HTTPException(status_code=503, detail="Bildverarbeitung ist nicht bereit")

    LOGGER.info("Set current model: %s", model_id)
    return await asyncio.to_thread(stream_view.event_writer.set_model, model_id)

@app.get("/api/settings/tracker", response_model=list[TrackingModel])
async def get_tracker() -> list[TrackingModel]:
    return await asyncio.to_thread(event_reader.get_trackers)

@app.get("/api/settings/tracker/current", response_model=TrackingModel)
async def get_current_tracker() -> TrackingModel:
    return await asyncio.to_thread(event_reader.get_current_tracker)

@app.get("/api/settings/tracker/{tracker_id}", response_model=TrackingModel)
async def get_specefic_tracker(tracker_id: int) -> TrackingModel:
    return await asyncio.to_thread(event_reader.get_specific_tracker, tracker_id)

@app.post("/api/settings/tracker/current/{tracker_id}", response_model=TrackingModel)
async def change_tracker(tracking_id: int) -> TrackingModel:
    if stream_view is None:
        raise HTTPException(status_code=503, detail="Bildverarbeitung ist nicht bereit")

    LOGGER.info("Set current model: %s", tracking_id)
    return await asyncio.to_thread(stream_view.event_writer.set_tracker, tracking_id)

@app.post("/api/settings/reset", status_code=204, response_class=Response)
async def reset() -> Response:
      if stream_view is None:
          raise HTTPException(
              status_code=503,
              detail="Bildverarbeitung ist nicht bereit",
          )

      await asyncio.to_thread(stream_view.event_writer.reset)
      return Response(status_code=204)

@app.get("/api/settings/backup", response_model=list[BackupItem])
async def show_backups() -> list[BackupItem]:
    return await asyncio.to_thread(event_reader.get_backup)

# TODO: Make Backup
@app.post("/api/settings/backup", status_code=201, response_model=StatusConfig)
async def do_backup() -> StatusConfig:
    return StatusConfig(status="ok", msg="function not implemented")

# TODO: Wende Backup an
@app.post("/api/settings/backup/{backup_id}", response_model=StatusConfig)
async def try_backups(backup_id: int) -> StatusConfig:
    return StatusConfig(status="ok", msg="function not implemented")

# TODO: Set current Loglevel
@app.post("/api/settings/loglevel", status_code=202, response_model=StatusConfig)
async def post_loglevel() -> StatusConfig:
    return StatusConfig(status="ok", msg="function not implemented")

# TODO: Implement record in backend - Setting to activate recording in settings
#@app.post("/api/settings/record", status_code=202)
#async def post_record() -> dict:
#    return {}

@app.post("/api/recording", status_code=202, response_model=ControllerConfig)
async def recording() -> ControllerConfig:
    enabled = stream_view.vehicle_counter.set_recording_state() if stream_view is not None else False
    return ControllerConfig(status="ok", msg=f"recording changed to {enabled}",  enabled=enabled)

@app.websocket("/ws/log")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    queue, history = log_handler.subscribe()
    try:
        for entry in history:
            await websocket.send_json(entry)
        while True:
            await websocket.send_json(await queue.get())
    except WebSocketDisconnect:
        pass
    finally:
        log_handler.unsubscribe(queue)

@app.websocket("/ws/frames")
async def frame_websocket(websocket: WebSocket):
    await websocket.accept()
    sequence = 0
    try:
        while True:
            frame, sequence = await frames.next_frame(sequence)
            await websocket.send_bytes(frame)
    except WebSocketDisconnect:
        pass

frontend = Path(__file__).parent / "static"
if frontend.exists():
    if (frontend / "static").exists():
        app.mount("/static", StaticFiles(directory=frontend / "static"), name="static")

    @app.get("/{path:path}", include_in_schema=False)
    async def react_app(path: str) -> FileResponse:
        requested = (frontend / path).resolve()
        if path and requested.is_relative_to(frontend.resolve()) and requested.is_file():
            return FileResponse(requested)
        return FileResponse(frontend / "index.html")

#@app.get("/api/status")
#async def status() -> dict:
#    age = time.time() - frames.updated_at if frames.updated_at else None
#    return {
#        "ready": age is not None and age < 5,
#        "frame_age_seconds": age,
#        "tracking_enabled": stream_view.tracker_enabled if stream_view else False,
#    }
