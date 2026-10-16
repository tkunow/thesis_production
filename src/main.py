"""Entry point: python src/main.py (owns logging and the server lifecycle)."""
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


def create_processing(settings, events, logger: LoggerConfig):
    # Import heavy inference dependencies only when starting the application.
    logger.configure_ultralytics_logging()
    from processing.stream import StreamView

    return StreamView(
        settings=settings,
        process_events=events,
        reconnect_delay=float(os.getenv("RECONNECT_DELAY", "3")),
    )


def build_app(logger: LoggerConfig):
    """Share the process-owned logger with the application services."""
    @asynccontextmanager
    async def lifespan(app):
        database = None
        processing = None
        try:
            logger.start_stream(asyncio.get_running_loop())
            database = DBMapper(Path(os.getenv("DATABASE_PATH", str(PROJECT_DIR / "data" / "tracker.db"))))
            await asyncio.to_thread(database.start)
            settings = await asyncio.to_thread(database.get_settings)

            frames = FrameStore()
            events = ProcessService(database, frames)
            processing = await asyncio.to_thread(create_processing, settings, events, logger)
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
                    if database is not None:
                        await asyncio.to_thread(database.stop)
                LOGGER.info("Tracker beendet")
            finally:
                logger.stop_stream()

    return create_app(
        lifespan=lifespan,
        frontend_dir=Path(os.getenv("FRONTEND_DIR", str(PROJECT_DIR / "tracker" / "build"))),
    )


def main() -> None:
    import uvicorn

    logger = LoggerConfig(PROJECT_DIR / "log", os.getenv("LOG_LEVEL", "INFO").upper())
    try:
        logger.start()
        app = build_app(logger)
        uvicorn.run(
            app,
            host=os.getenv("HOST", "0.0.0.0"),
            port=int(os.getenv("PORT", "8000")),
            log_config=None,
        )
    finally:
        logger.stop()


if __name__ == "__main__":
    main()
