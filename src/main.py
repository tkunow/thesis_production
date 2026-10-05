"""Entry point: python src/main.py or uvicorn main:app --app-dir src."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from api.endpoint import create_app
from controller.frame_store import FrameStore
from controller.process_service import ProcessService
from controller.tracker_service import TrackerService
from controller.log_handler import LogStreamHandler
from database.db_mapper import DBMapper

LOGGER = logging.getLogger("tracker")
PROJECT_DIR = Path(__file__).resolve().parent.parent


def create_processing(settings, events):
    # Import heavy inference dependencies only when starting the application.
    from processing.stream import StreamView

    return StreamView(
        settings=settings,
        process_events=events,
        reconnect_delay=float(os.getenv("RECONNECT_DELAY", "3")),
    )


@asynccontextmanager
async def lifespan(app):
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(level=log_level,
                        format="%(asctime)s %(levelname)s %(message)s")
    # basicConfig does nothing when handlers already exist (e.g. under a runner).
    logging.getLogger().setLevel(log_level)
    database = DBMapper(Path(os.getenv("DATABASE_PATH", str(PROJECT_DIR / "data" / "tracker.db"))))
    processing = None
    log_handler = LogStreamHandler()
    try:
        await asyncio.to_thread(database.start)
        settings = await asyncio.to_thread(database.get_settings)

        log_handler.start(asyncio.get_running_loop())
        logging.getLogger().addHandler(log_handler)

        frames = FrameStore()
        events = ProcessService(database, frames)
        processing = await asyncio.to_thread(create_processing, settings, events)
        service = TrackerService(database, processing, frames, log_handler)
        await asyncio.to_thread(processing.start)
        app.state.gateway = service
        LOGGER.info("Tracker gestartet")
        yield
    finally:
        app.state.gateway = None

        logging.getLogger().removeHandler(log_handler)
        log_handler.stop()
        log_handler.close()

        try:
            if processing is not None:
                await asyncio.to_thread(processing.stop)
        finally:
            await asyncio.to_thread(database.stop)
        LOGGER.info("Tracker beendet")


app = create_app(
    lifespan=lifespan,
    frontend_dir=Path(os.getenv("FRONTEND_DIR", str(PROJECT_DIR / "tracker" / "build"))),
)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", "8000")))
