import logging
import queue
import sqlite3
import threading
from concurrent.futures import Future
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .schema import initialize_schema


LOGGER = logging.getLogger("database-writer")
Operation = Callable[[sqlite3.Connection], Any]
Command = tuple[Operation | None, Future | None]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventWriter:
    """Serializes all image-processing writes through one SQLite connection."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._commands: queue.Queue[Command] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._started = False

    def start(self) -> None:
        if self._started:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        ready: Future = Future()
        self._thread = threading.Thread(target=self._run, args=(ready,), name="event-writer", daemon=True)
        self._thread.start()
        ready.result(timeout=10)
        self._started = True
        LOGGER.info("Event-Writer für %s gestartet", self.path)

    def _run(self, ready: Future) -> None:
        connection = None
        try:
            connection = sqlite3.connect(self.path)
            initialize_schema(connection)
            ready.set_result(None)
            while True:
                operation, future = self._commands.get()
                if operation is None:
                    break
                try:
                    with connection:
                        future.set_result(operation(connection))
                except Exception as error:
                    future.set_exception(error)
                    LOGGER.exception("Event konnte nicht gespeichert werden")
        except Exception as error:
            if not ready.done():
                ready.set_exception(error)
            LOGGER.exception("Event-Writer konnte nicht gestartet werden")
        finally:
            if connection is not None:
                connection.close()

    def _execute(self, operation: Operation) -> Any:
        if not self._started:
            raise RuntimeError("EventWriter wurde nicht gestartet")
        future: Future = Future()
        self._commands.put((operation, future))
        return future.result(timeout=10)

    def save_triggerline(self, config: dict[str, int]) -> dict[str, int]:
        def operation(connection):
            connection.execute(
                """UPDATE settings
                    SET line_start_x=?,
                        line_start_y=?,
                        line_end_x=?,
                        line_end_y=?,
                        line_width=?
                    WHERE id=1
                """,
                (config["line_start_x"], config["line_start_y"], config["line_end_x"], config["line_end_y"], config["line_width"])
            )
            return config
        return self._execute(operation)

    def record_vehicle(self, session_id: str, track_id: int, vehicle_class: str,
                       confidence: float | None = None, detected_at: str | None = None) -> int:
        timestamp = detected_at or utc_now()

        def operation(connection):
            connection.execute(
                """INSERT INTO vehicle_events
                   (detected_at, session_id, track_id, vehicle_class, confidence)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(session_id, track_id) DO NOTHING""",
                (timestamp, session_id, track_id, vehicle_class, confidence),
            )
            row = connection.execute(
                "SELECT id FROM vehicle_events WHERE session_id=? AND track_id=?",
                (session_id, track_id),
            ).fetchone()
            return int(row["id"])

        return self._execute(operation)

    def record_video(self, video_path: str, started_at: str | None = None) -> int:
        timestamp = started_at or utc_now()
        return self._execute(lambda connection: int(connection.execute(
            "INSERT INTO videos(video_path, started_at) VALUES (?, ?)",
            (video_path, timestamp),
        ).lastrowid))

    def finish_video(self, video_id: int, ended_at: str | None = None) -> None:
        timestamp = ended_at or utc_now()
        self._execute(lambda connection: connection.execute(
            "UPDATE videos SET ended_at=? WHERE id=?", (timestamp, video_id)
        ))

    def link_vehicle_to_video(self, video_id: int, vehicle_event_id: int) -> None:
        self._execute(lambda connection: connection.execute(
            "INSERT OR IGNORE INTO video_vehicle_events(video_id, vehicle_event_id) VALUES (?, ?)",
            (video_id, vehicle_event_id),
        ))

    def record_distance(self, vehicle_one_event_id: int, vehicle_two_event_id: int,
                        pixel_distance: float, meter_distance: float | None = None,
                        video_id: int | None = None, measured_at: str | None = None) -> int:
        if vehicle_one_event_id == vehicle_two_event_id:
            raise ValueError("Eine Distanzmessung benötigt zwei verschiedene Fahrzeuge")
        timestamp = measured_at or utc_now()

        def operation(connection):
            cursor = connection.execute(
                """INSERT INTO distances
                   (measured_at, vehicle_one_event_id, vehicle_two_event_id,
                    pixel_distance, meter_distance, video_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (timestamp, vehicle_one_event_id, vehicle_two_event_id,
                 pixel_distance, meter_distance, video_id),
            )
            return int(cursor.lastrowid)

        return self._execute(operation)

    def stop(self) -> None:
        if not self._started:
            return
        self._commands.put((None, None))
        if self._thread is not None:
            self._thread.join(timeout=10)
        self._thread = None
        self._started = False
        LOGGER.info("Event-Writer beendet")
