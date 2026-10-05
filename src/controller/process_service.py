import asyncio
import logging
from concurrent.futures import Future

from controller.controller_gateway import ProcessingEvents
from controller.frame_store import FrameStore
from database.db_gateway import DBProcessingGateway
from data_struct import VehicleEvent

LOGGER = logging.getLogger("controller")


class ProcessService(ProcessingEvents):
    def __init__(
        self,
        database: DBProcessingGateway,
        frame_store: FrameStore,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> None:
        self._database = database
        self._frame_store = frame_store
        # Construct in the API lifespan, or explicitly pass its event loop.
        self._loop = loop if loop is not None else asyncio.get_running_loop()

    def set_vehicle_events(self, event: VehicleEvent) -> None:
        """Persist an event and optional photo using database-generated IDs.

        Synchronous database work: call from the processing thread. Errors
        propagate to the caller. The gateway currently uses separate transactions
        for the event, photo and link.
        """
        event_id = self._database.save_vehicle_event(
            session_id=event.session_id,
            track_id=event.track_id,
            vehicle_class=event.vehicle_class,
            confidence=event.confidence,
            detected_at=event.detected_at,
        )
        if event.photo is not None:
            photo_id = self._database.record_photo(event.photo.path, event.photo.date)
            self._database.link_vehicle_to_photo(photo_id, event_id)

    def on_frame(self, frame: bytes) -> None:
        """Schedule publication on the API loop without blocking processing."""
        if not self._loop.is_running() or self._loop.is_closed():
            raise RuntimeError("Der Frame-Event-Loop läuft nicht")
        update = self._frame_store.update(frame)
        try:
            future = asyncio.run_coroutine_threadsafe(update, self._loop)
        except Exception:
            update.close()
            raise
        future.add_done_callback(self._frame_published)

    @staticmethod
    def _frame_published(future: Future) -> None:
        if future.cancelled():
            return
        try:
            future.result()
        except Exception:
            LOGGER.exception("Frame konnte nicht veröffentlicht werden")
