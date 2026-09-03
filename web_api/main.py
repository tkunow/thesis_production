import asyncio
import logging
import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from stream import StreamView
from persistence import EventReader

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger("web-api")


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

    stream_view = StreamView(
        source_url=os.environ["SOURCE_URL"],
        on_frame=publish_frame,
        calibration_file=Path(__file__).parent / "matrix" / "camera_calibration.npz",
        jpeg_quality=int(os.getenv("JPEG_QUALITY", "80")),
        output_fps=float(os.getenv("OUTPUT_FPS", "15")),
        tracking_fps=float(os.getenv("TRACKING_FPS", "3")),
        reconnect_delay=float(os.getenv("RECONNECT_DELAY", "3")),
        database_path=database_path,
        distance_write_interval=float(os.getenv("DISTANCE_WRITE_INTERVAL", "1")),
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


@app.get("/api/status")
async def status() -> dict:
    age = time.time() - frames.updated_at if frames.updated_at else None
    return {
        "ready": age is not None and age < 5,
        "frame_age_seconds": age,
        "calibration_enabled": stream_view.calibration_enabled if stream_view else False,
        "tracking_enabled": stream_view.tracker_enabled if stream_view else False,
        "distance_calc_enabled": stream_view.dist_calc_enabled if stream_view else False,
    }


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/vehicles/count")
async def vehicle_count() -> dict[str, int]:
    return await asyncio.to_thread(event_reader.get_vehicle_count)

@app.get("/api/settings/triggerline")
async def get_triggerline() -> dict[str, int]:
    return await asyncio.to_thread(event_reader.get_trigger)

class LineConfig(BaseModel):
    line_start_x: int
    line_start_y: int
    line_end_x: int
    line_end_y: int
    line_width: int

@app.post("/api/settings/triggerline")
async def post_triggerline(config: LineConfig) -> dict[str, int]:
    if stream_view is None:
        raise HTTPException(status_code=503, detail="Bildverarbeitung ist nicht bereit")
    return await asyncio.to_thread(
        stream_view.event_writer.save_triggerline,
        config.model_dump(),
    )

@app.get("/api/vehicles/events")
async def vehicle_events(limit: int = 50) -> list[dict]:
    return await asyncio.to_thread(event_reader.get_recent_vehicle_events, limit)

@app.post("/api/calibration")
async def calibration() -> dict:
    enabled = stream_view.set_calibration() if stream_view is not None else False
    return {"status": "ok", "calibration_enabled": enabled}

@app.post("/api/tracking")
async def tracking() -> dict:
    enabled = stream_view.set_tracking() if stream_view is not None else False
    return {
        "status": "ok",
        "tracking_enabled": enabled,
        "distance_calc_enabled": stream_view.dist_calc_enabled if stream_view else False,
    }

@app.post("/api/distance")
async def distance_calculation() -> dict:
    enabled = stream_view.set_distance_calculation() if stream_view is not None else False
    return {"status": "ok", "distance_calc_enabled": enabled}

@app.websocket("/ws")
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
