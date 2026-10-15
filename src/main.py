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
from database.db_mapper import DBMapper
from logger.logger_config import LoggerConfig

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
    logger = LoggerConfig(Path(PROJECT_DIR / "log"), log_level)

    database = DBMapper(Path(os.getenv("DATABASE_PATH", str(PROJECT_DIR / "data" / "tracker.db"))))
    processing = None
    try:
        logger.start()
        await asyncio.to_thread(database.start)
        settings = await asyncio.to_thread(database.get_settings)

        frames = FrameStore()
        events = ProcessService(database, frames)
        processing = await asyncio.to_thread(create_processing, settings, events)
        service = TrackerService(database, processing, frames, logger)
        await asyncio.to_thread(processing.start)
        app.state.gateway = service
        LOGGER.info("Tracker gestartet")
        yield
    finally:
        app.state.gateway = None

        try:
            try:
                if processing is not None:
                    await asyncio.to_thread(processing.stop)
            finally:
                await asyncio.to_thread(database.stop)
            LOGGER.info("Tracker beendet")
        finally:
            logger.stop()


app = create_app(
    lifespan=lifespan,
    frontend_dir=Path(os.getenv("FRONTEND_DIR", str(PROJECT_DIR / "tracker" / "build"))),
)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", "8000")))
