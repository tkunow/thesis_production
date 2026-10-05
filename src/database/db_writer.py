import logging
import queue
import sqlite3
import threading
from concurrent.futures import Future
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .schema import initialize_schema, TABLES
from data_struct import GenericModel, LineConfig, Roi, RoiConfig, Stream, TriggerLine, DetectionModel


LOGGER = logging.getLogger("database")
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
                        result = operation(connection)
                    future.set_result(result)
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

    # TODO: Löschen und Anlegen in einer Transaktion (atomarer Reset)
    def reset(self) -> None:
        def operation(connection):
            for table in TABLES:
                LOGGER.info("Drop Table %s from DB", table)
                connection.execute(f"DROP TABLE IF EXISTS {table}")
            LOGGER.info("Baue Datenbank neu")
            initialize_schema(connection)
        return self._execute(operation)

    def save_stream_config(self, config: Stream) -> Stream:
        def operation(connection):
            try:
                row = connection.execute(
                    """ UPDATE stream
                        SET 
                            stream_source=?,
                            height=?,
                            width=?,
                            fps=?
                        WHERE id == 1
                        RETURNING id, stream_source AS source, width, height, fps
                    """,
                    (config.source, config.height, config.width, config.fps)
                ).fetchone()
                LOGGER.info("Neu Stream Konfiguration gespeichert")
                return Stream(
                    id=row["id"],
                    source=row["source"],
                    fps=row["fps"] if row["fps"] is not None else None,
                    width=row["width"],
                    height=row["height"],
                )
            except Exception:
                LOGGER.exception("Stream Konfiguration konnte nicht gespeichert werden")
                raise
        return self._execute(operation)

    def save_triggerline(self, config: LineConfig) -> TriggerLine:
        def operation(connection):
            try:
                row = connection.execute(
                    """ UPDATE trigger
                        SET 
                            line_start_x=?, 
                            line_start_y=?, 
                            line_end_x=?, 
                            line_end_y=?,
                            threshold=?,
                            mechanism=?
                        WHERE id == (SELECT trigger_line FROM settings WHERE id=1)
                        RETURNING *
                    """,
                    (config.line_start_x, config.line_start_y, config.line_end_x, config.line_end_y, config.threshold, config.mechanism)
                ).fetchone()
                LOGGER.info("Neue Triggerlinie bei Start (%s, %s) Ende (%s, %s)", row["line_start_x"], row["line_start_y"], row["line_end_x"], row["line_end_y"])
                return TriggerLine(
                    id=row["id"],
                    line_start_x=row["line_start_x"],
                    line_start_y=row["line_start_y"],
                    line_end_x=row["line_end_x"],
                    line_end_y=row["line_end_y"],
                    threshold=row["threshold"],
                    mechanism=row["mechanism"],
            )
            except Exception:
                LOGGER.exception("TriggerLinie konnte nicht gespeichert werden")
                raise
        return self._execute(operation)

    def set_trigger_show(self, active: int) -> None:
        def operation(connection):
            row = connection.execute(
                """Update settings
                    SET trigger_active=?
                    WHERE id == 1
                """,(active,),
            )
        return self._execute(operation)

    def set_roi_show(self, active: int) -> None:
        def operation(connection):
            row = connection.execute(
                """Update settings
                    SET roi_active=?
                    WHERE id == 1
                """,(active,),
            )
        return self._execute(operation)

    def save_roi(self, config: RoiConfig) -> Roi:
        def operation(connection):
            try:
                row = connection.execute(
                    """UPDATE roi
                        SET roi_left_up_x=?,
                            roi_left_up_y=?,
                            roi_right_down_x=?,
                            roi_right_down_y=?
                        WHERE id == (SELECT roi FROM settings WHERE id=1)
                        RETURNING *
                    """,
                    (config.roi_left_up_x, config.roi_left_up_y, config.roi_right_down_x, config.roi_right_down_y)
                ).fetchone()
                LOGGER.info("Neue Region of Interest bei Start (%s, %s) Ende (%s, %s)", config.roi_left_up_x, config.roi_left_up_y, config.roi_right_down_x, config.roi_right_down_y)
                return Roi(
                    id=row["id"],
                    roi_left_up_x=row["roi_left_up_x"],
                    roi_left_up_y=row["roi_left_up_y"],
                    roi_right_down_x=row["roi_right_down_x"],
                    roi_right_down_y=row["roi_right_down_y"],

                )
            except Exception:
                LOGGER.exception("Region of Interest konnten nicht gespeichert werden")
                raise
        return self._execute(operation)

    def set_model(self, model_id: int) -> DetectionModel:
        def operation(connection):
            row = connection.execute(
                "SELECT id, name, path, class FROM model WHERE id = ?",
                (model_id,),
            ).fetchone()

            if row is None:
                raise ValueError(f"Modell {model_id} existiert nicht")

            connection.execute(
                """ UPDATE settings
                    SET current_model=?
                    WHERE id=1
                """,
                (model_id,)
            )
            return DetectionModel(
                id=row["id"],
                name=row["name"],
                path=row["path"],
                detection_class=row["class"],
            )
        return self._execute(operation)

    def set_tracker(self, tracker_id: int) -> GenericModel:
        def operation(connection):
            row = connection.execute(
                "SELECT id, name, path FROM tracker WHERE id = ?",
                (tracker_id,),
            ).fetchone()

            if row is None:
                raise ValueError(f"Tracker {tracker_id} existiert nicht")

            connection.execute(
                """ UPDATE settings
                    SET current_tracker=?
                    WHERE id=1
                """,
                (tracker_id,)
            )
            return GenericModel(
                id=row["id"],
                name=row["name"],
                path=row["path"],
            )
        return self._execute(operation)

    def set_loglevel(self, loglevel: int) -> None:
        def operation(connection):
            connection.execute(
                """UPDATE settings
                    SET loglevel=?
                    WHERE id=1
                """,
                (loglevel,)
            )
        return self._execute(operation)

    def set_recording_setting(self, activate: int) -> int:
        def operation(connection):
            connection.execute(
                """UPDATE settings
                    SET recording=?
                    WHERE id=1
                """,
                (activate,)
            )
            return activate
        return self._execute(operation)

    def record_vehicle(self, session_id: str, track_id: int, vehicle_class: str,
                       confidence: float, detected_at: str | None = None) -> int:
        timestamp = detected_at or utc_now()

        def operation(connection):
            connection.execute(
                """INSERT INTO vehicle_events
                   (detected_at, session_id, track_id, vehicle_class, confidence)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(session_id, track_id) DO NOTHING""",
                (timestamp, session_id, track_id, vehicle_class, confidence,),
            )
            row = connection.execute(
                "SELECT id FROM vehicle_events WHERE session_id=? AND track_id=?",
                (session_id, track_id),
            ).fetchone()
            return int(row["id"])

        return self._execute(operation)

    def record_photo(self, photo_path: str, date: str) -> int:
        def operation(connection):
            connection.execute(
                "INSERT INTO photo(path, date) VALUES (?, ?) ON CONFLICT(path) DO NOTHING",
                (photo_path, date,),
            )
            row = connection.execute(
                "SELECT id FROM photo WHERE path=?", (photo_path,)
            ).fetchone()
            return int(row["id"])
        return self._execute(operation)

    def link_vehicle_to_photo(self, photo_id: int, vehicle_event_id: int) -> None:
        self._execute(lambda connection: connection.execute(
            "INSERT OR IGNORE INTO photo_vehicle_events(photo_id, vehicle_event_id) VALUES (?, ?)",
            (photo_id, vehicle_event_id),
        ))

    def stop(self) -> None:
        if not self._started:
            return
        self._commands.put((None, None))
        if self._thread is not None:
            self._thread.join(timeout=10)
        self._thread = None
        self._started = False
        LOGGER.info("Event-Writer beendet")
