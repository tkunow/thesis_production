import logging
import queue
import sqlite3
import threading
from concurrent.futures import Future
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from typing import Any, Callable

from .schema import initialize_schema, TABLES
from data_struct import GenericModel, LineConfig, Roi, RoiConfig, Stream, TriggerLine, DetectionModel
from logger.logger_config import LoggerType
from logger.performance import PERFORMANCE

LOGGER = logging.getLogger(LoggerType.DATABASE.value)

Operation = Callable[[sqlite3.Connection], Any]
Command = tuple[Operation | None, Future | None, dict[str, Any], float]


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
        LOGGER.debug("Datenbank-Writer startet: path=%s", self.path)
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
                operation, future, context, queued_at = self._commands.get()
                if operation is None:
                    break
                operation_name = operation.__qualname__.split(".<locals>")[0]
                started = monotonic()
                PERFORMANCE.observe("db_queue", (started - queued_at) * 1000)
                try:
                    try:
                        with connection:
                            result = operation(connection)
                    finally:
                        PERFORMANCE.observe("db_write", (monotonic() - started) * 1000)
                    level = logging.DEBUG if operation_name.rsplit(".", 1)[-1] in {
                        "record_vehicle", "record_photo", "link_vehicle_to_photo"
                    } else logging.INFO
                    LOGGER.log(level,
                               "Datenbank-Schreibvorgang abgeschlossen: operation=%s context=%s duration_ms=%.1f",
                               operation_name, context, (monotonic() - started) * 1000)
                    future.set_result(result)
                except Exception as error:
                    if isinstance(error, ValueError):
                        LOGGER.warning("Datenbank-Schreibvorgang abgelehnt: operation=%s context=%s grund=%s",
                                       operation_name, context, error)
                    else:
                        LOGGER.exception("Datenbank-Schreibvorgang fehlgeschlagen: operation=%s context=%s path=%s",
                                         operation_name, context, self.path)
                    future.set_exception(error)
        except Exception as error:
            LOGGER.exception("Datenbank-Writer fehlgeschlagen: path=%s phase=%s",
                             self.path, "Betrieb" if ready.done() else "Start")
            if not ready.done():
                ready.set_exception(error)
        finally:
            if connection is not None:
                connection.close()
                LOGGER.debug("Datenbank-Schreibverbindung geschlossen: path=%s", self.path)

    def _execute(self, operation: Operation, **context: Any) -> Any:
        if not self._started:
            LOGGER.error("Schreibvorgang ohne gestarteten Writer: operation=%s path=%s",
                         operation.__qualname__, self.path)
            raise RuntimeError("EventWriter wurde nicht gestartet")
        future: Future = Future()
        self._commands.put((operation, future, context, monotonic()))
        try:
            return future.result(timeout=10)
        except TimeoutError:
            LOGGER.error("Wartezeit auf Schreibvorgang überschritten; Ergebnis noch unklar: operation=%s context=%s path=%s",
                         operation.__qualname__, context, self.path)
            raise

    # TODO: Löschen und Anlegen in einer Transaktion (atomarer Reset)
    def reset(self) -> None:
        LOGGER.warning("Datenbank-Reset angefordert: path=%s", self.path)
        def operation(connection):
            for table in TABLES:
                LOGGER.debug("Tabelle wird entfernt: table=%s", table)
                connection.execute(f"DROP TABLE IF EXISTS {table}")
            LOGGER.debug("Datenbankschema wird neu erstellt")
            initialize_schema(connection)
        return self._execute(operation)

    def save_stream_config(self, config: Stream) -> Stream:
        def operation(connection):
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
            return Stream(
                id=row["id"],
                source=row["source"],
                fps=row["fps"] if row["fps"] is not None else None,
                width=row["width"],
                height=row["height"],
            )
        return self._execute(operation, width=config.width, height=config.height, fps=config.fps)

    def save_triggerline(self, config: LineConfig) -> TriggerLine:
        def operation(connection):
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
            return TriggerLine(
                id=row["id"],
                line_start_x=row["line_start_x"],
                line_start_y=row["line_start_y"],
                line_end_x=row["line_end_x"],
                line_end_y=row["line_end_y"],
                threshold=row["threshold"],
                mechanism=row["mechanism"],
            )
        return self._execute(operation, start=(config.line_start_x, config.line_start_y), end=(config.line_end_x, config.line_end_y), threshold=config.threshold, mechanism=config.mechanism)

    def set_trigger_show(self, active: int) -> None:
        def operation(connection):
            row = connection.execute(
                """Update settings
                    SET trigger_active=?
                    WHERE id == 1
                """,(active,),
            )
        return self._execute(operation, active=active)

    def set_roi_show(self, active: int) -> None:
        def operation(connection):
            row = connection.execute(
                """Update settings
                    SET roi_active=?
                    WHERE id == 1
                """,(active,),
            )
        return self._execute(operation, active=active)

    def save_roi(self, config: RoiConfig) -> Roi:
        def operation(connection):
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
            return Roi(
                id=row["id"],
                roi_left_up_x=row["roi_left_up_x"],
                roi_left_up_y=row["roi_left_up_y"],
                roi_right_down_x=row["roi_right_down_x"],
                roi_right_down_y=row["roi_right_down_y"],

            )
        return self._execute(operation, top_left=(config.roi_left_up_x, config.roi_left_up_y), bottom_right=(config.roi_right_down_x, config.roi_right_down_y))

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
        return self._execute(operation, model_id=model_id)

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
        return self._execute(operation, tracker_id=tracker_id)

    def set_loglevel(self, loglevel: int) -> None:
        def operation(connection):
            connection.execute(
                """UPDATE settings
                    SET loglevel=?
                    WHERE id=1
                """,
                (loglevel,)
            )
        return self._execute(operation, loglevel=loglevel)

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
        return self._execute(operation, activate=activate)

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

        return self._execute(operation, session_id=session_id, track_id=track_id, vehicle_class=vehicle_class)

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
        return self._execute(operation, photo_path=photo_path)

    def link_vehicle_to_photo(self, photo_id: int, vehicle_event_id: int) -> None:
        self._execute(lambda connection: connection.execute(
            "INSERT OR IGNORE INTO photo_vehicle_events(photo_id, vehicle_event_id) VALUES (?, ?)",
            (photo_id, vehicle_event_id),
        ), photo_id=photo_id, vehicle_event_id=vehicle_event_id)

    def stop(self) -> None:
        if not self._started:
            return
        LOGGER.debug("Datenbank-Writer wird beendet: path=%s pending=%s", self.path, self._commands.qsize())
        self._commands.put((None, None, {}, monotonic()))
        if self._thread is not None:
            self._thread.join(timeout=10)
        if self._thread is not None and self._thread.is_alive():
            LOGGER.error("Datenbank-Writer nach 10 Sekunden noch aktiv: path=%s", self.path)
            return
        self._thread = None
        self._started = False
        LOGGER.info("Datenbank-Writer beendet: path=%s", self.path)
