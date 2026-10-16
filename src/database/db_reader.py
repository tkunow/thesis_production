import sqlite3
import logging
from pathlib import Path
from contextlib import closing, contextmanager
from time import monotonic
from typing import Any

from database.schema import REQUIRED_TABLES
from data_struct import *
from logger.logger_config import LoggerType

LOGGER = logging.getLogger(LoggerType.DATABASE.value)

class EventReader:
    """Opens short-lived read-only connections for API queries."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        if not self.path.exists():
            raise FileNotFoundError(f"Datenbank nicht gefunden: {self.path}")
        connection = sqlite3.connect(f"{self.path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA query_only=ON")
            connection.execute("PRAGMA busy_timeout=5000")
        except Exception:
            connection.close()
            raise
        return connection

    @contextmanager
    def _read_connection(self, operation: str, **context: Any):
        started = monotonic()
        try:
            with closing(self._connect()) as connection:
                yield connection
        except Exception:
            LOGGER.exception("Datenbank-Lesevorgang fehlgeschlagen: operation=%s context=%s path=%s",
                             operation, context, self.path)
            raise
        else:
            LOGGER.debug("Datenbank-Lesevorgang abgeschlossen: operation=%s context=%s duration_ms=%.1f",
                         operation, context, (monotonic() - started) * 1000)

    def verify(self) -> None:
        with self._read_connection("verify") as connection:
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            missing = REQUIRED_TABLES - tables
            if missing:
                raise RuntimeError(f"Datenbanktabellen fehlen: {sorted(missing)}")

    def get_vehicle_count(self) -> VehicleCount:
        with self._read_connection("get_vehicle_count") as connection:
            row = connection.execute("SELECT total, today, week FROM vehicle_count").fetchone()
            return VehicleCount(
                today=row["today"] or 0,
                week=row["week"] or 0,
                total=row["total"] or 0
            )

    def get_vehicles(self, limit: int, index: int) -> list[VehicleEvent]:
        with self._read_connection("get_vehicles", limit=limit, index=index) as connection:
            rows = connection.execute(
                """
                    SELECT vt.id AS vehicle_id, vt.detected_at, vt.session_id, vt.track_id, vt.vehicle_class, vt.confidence,
                    p.id AS photo_id, p.path, p.date
                    FROM vehicle_events AS vt
                    LEFT JOIN photo_vehicle_events AS pve on pve.vehicle_event_id==vt.id
                    LEFT JOIN photo AS p on p.id==pve.photo_id
                    ORDER BY vt.detected_at DESC, vt.id DESC, p.id DESC
                    LIMIT ?
                    OFFSET ?
                """, (limit, index)
            ).fetchall()
            return (list([VehicleEvent(
                id=row["vehicle_id"],
                detected_at=row["detected_at"],
                session_id=row["session_id"],
                track_id=row["track_id"],
                vehicle_class=row["vehicle_class"],
                confidence=row["confidence"],
                photo=VehiclePhoto(
                    id=row["photo_id"],
                    path=row["path"],
                    date=row["date"]
                ) if row["photo_id"] is not None else None
            ) for row in rows]))

    def get_specific_vehicles(self, vehicle_id: int) -> VehicleEvent | None:
        with self._read_connection("get_specific_vehicles", vehicle_id=vehicle_id) as connection:
            row = connection.execute(
                """
                    SELECT vt.id AS vehicle_id, vt.detected_at, vt.session_id, vt.track_id, vt.vehicle_class, vt.confidence,
                    p.id AS photo_id, p.path, p.date
                    FROM vehicle_events AS vt
                    LEFT JOIN photo_vehicle_events AS pve on pve.vehicle_event_id==vt.id
                    LEFT JOIN photo AS p on p.id==pve.photo_id
                    WHERE vt.id == ?
                """, (vehicle_id,)
            ).fetchone()
            return VehicleEvent(
                id=row["vehicle_id"],
                detected_at=row["detected_at"],
                session_id=row["session_id"],
                track_id=row["track_id"],
                vehicle_class=row["vehicle_class"],
                confidence=row["confidence"],
                photo=VehiclePhoto(
                    id=row["photo_id"],
                    path=row["path"],
                    date=row["date"]
                ) if row["photo_id"] is not None else None
            ) if row is not None else None

    def get_backup(self) -> list[GenericItem]:
        with self._read_connection("get_backup") as connection:
            rows = connection.execute(
                """
                    Select *
                    FROM backup
                """
            ).fetchall()
            return (list([GenericItem(
                id=row["id"],
                path=row["path"],
                date=row["date"],
            ) for row in rows]))

    def get_settings(self) -> Settings:
        with self._read_connection("get_settings") as connection:
            setting = connection.execute(
                """
                    SELECT s.recording, s.source, s.backup_path, s.photo_path, s.loglevel, s.log_path, s.trigger_line, s.trigger_active, s.roi, s.roi_active,
                    	m.id AS model_id, m.name AS model_name, m.path AS model_path, m.class,
                    	t.id AS tracker_id, t.name AS tracker_name, t.path AS tracker_path,
                    	tg.id AS trigger_id, tg.line_start_x, tg.line_start_y, tg.line_end_x, tg.line_end_y, tg.threshold, tg.mechanism,
                    	r.id AS roi_id, r.roi_left_up_x, r.roi_left_up_y, r.roi_right_down_x, r.roi_right_down_y,
                        st.id AS source_id, st.stream_source, st.fps, st.width, st.height 
                    FROM settings AS s
                    LEFT JOIN model AS m on m.id == s.current_model
                    LEFT JOIN tracker AS t on t.id == s.current_tracker
                    LEFT JOIN trigger AS tg on tg.id == s.trigger_line
                    LEFT JOIN roi AS r on r.id == s.roi
                    LEFT JOIN stream AS st on st.id == s.source
                    WHERE s.id == 1
                """
            ).fetchone()
            return Settings(
                    recording=bool(setting["recording"]),
                    backup_path=setting["backup_path"],
                    photo_path=setting["photo_path"],
                    loglevel=setting["loglevel"],
                    log_path=setting["log_path"],
                    trigger_active=bool(setting["trigger_active"]),
                    roi_active=bool(setting["roi_active"]),
                    stream=Stream(
                        id=setting["source_id"],
                        source=setting["stream_source"],
                        fps=setting["fps"],
                        width=setting["width"],
                        height=setting["height"],
                    ),
                    current_model=DetectionModel(
                        id=setting["model_id"],
                        name=setting["model_name"],
                        path=setting["model_path"],
                        detection_class=setting["class"]
                    ),
                    current_tracker=GenericModel(
                        id=setting["tracker_id"],
                        name=setting["tracker_name"],
                        path=setting["tracker_path"]
                    ),
                    trigger=TriggerLine(
                        id=setting["trigger_id"],
                        line_start_x=setting["line_start_x"],
                        line_start_y=setting["line_start_y"],
                        line_end_x=setting["line_end_x"],
                        line_end_y=setting["line_end_y"],
                        threshold=setting["threshold"],
                        mechanism=setting["mechanism"]
                    ),
                    roi=Roi(
                        id=setting["roi_id"],
                        roi_left_up_x=setting["roi_left_up_x"],
                        roi_left_up_y=setting["roi_left_up_y"],
                        roi_right_down_x=setting["roi_right_down_x"],
                        roi_right_down_y=setting["roi_right_down_y"],
                    ),
                )

    # TODO: Lösche falls nur /api/status nutzt.
    def get_trigger_active(self) -> int:
        with self._read_connection("get_trigger_active") as connection:
            row = connection.execute(
                """ 
                    SELECT trigger_active FROM settings
                """
            ).fetchone()
            return int(dict(row)["trigger_active"])

    # TODO: Lösche falls nur /api/status nutzt.
    def get_roi_active(self) -> int:
        with self._read_connection("get_roi_active") as connection:
            row = connection.execute(
                """ 
                    SELECT roi_active FROM settings
                """
            ).fetchone()
            return int(dict(row)["roi_active"])

    def get_models(self) -> list[DetectionModel]:
        with self._read_connection("get_models") as connection:
            rows = connection.execute(
                """SELECT id, name, path, class
                    FROM model 
                """
            ).fetchall()
            return (list([DetectionModel(
                id=row["id"],
                name=row["name"],
                path=row["path"],
                detection_class=row["class"],
            ) for row in rows]))

    def get_current_model(self) -> DetectionModel:
        with self._read_connection("get_current_model") as connection:
            row = connection.execute(
                """SELECT model.id, model.name, model.path, model.class
                    FROM settings 
                    INNER JOIN model ON settings.current_model == model.id 
                    WHERE settings.id == 1
                """
            ).fetchone()
            return DetectionModel(
                id=row["id"],
                name=row["name"],
                path=row["path"],
                detection_class=row["class"],
            )

    def get_specific_model(self, model_id: int) -> DetectionModel | None:
        with self._read_connection("get_specific_model", model_id=model_id) as connection:
            row = connection.execute(
                """SELECT id, name, path , class
                    FROM model 
                    WHERE id == ?
                """, (model_id,)
            ).fetchone()
            return DetectionModel(
                id=row["id"],
                name=row["name"],
                path=row["path"],
                detection_class=row["class"],
            ) if row is not None else None

    def get_trackers(self) -> list[GenericModel]:
        with self._read_connection("get_trackers") as connection:
            rows = connection.execute(
                """SELECT id, name, path
                    FROM tracker 
                """
            ).fetchall()
            return (list([GenericModel(
                id=row["id"],
                name=row["name"],
                path=row["path"],
            ) for row in rows]))

    def get_current_tracker(self) -> GenericModel:
        with self._read_connection("get_current_tracker") as connection:
            row = connection.execute(
                """SELECT tracker.id, tracker.name, tracker.path
                    FROM settings 
                    INNER JOIN tracker ON settings.current_tracker == tracker.id
                    WHERE settings.id == 1
                """
            ).fetchone()
            return GenericModel(
                id=row["id"],
                name=row["name"],
                path=row["path"],
            )

    def get_specific_tracker(self, tracker_id: int) -> GenericModel | None:
        with self._read_connection("get_specific_tracker", tracker_id=tracker_id) as connection:
            row = connection.execute(
                """SELECT id, name, path 
                    FROM tracker 
                    WHERE id == ?
                """, (tracker_id,)
            ).fetchone()
            return GenericModel(
                id=row["id"],
                name=row["name"],
                path=row["path"],
            ) if row is not None else None

    # TODO: Prüfe ob wirklich genutz oder schon durch get_settings abgedeckt
    def get_recording_setting(self) -> dict[str, str]:
        with self._read_connection("get_recording_setting") as connection:
            row = connection.execute(
                """SELECT photo_path
                    FROM settings
                    WHERE id == 1
                """
            ).fetchone()
            return dict(row)

    # TODO: Prüfe ob wirklich genutz oder schon durch get_settings abgedeckt
    def get_loglevel(self) -> dict[str, int]:
        with self._read_connection("get_loglevel") as connection:
            row = connection.execute(
                """ SELECT loglevel
                    FROM settings
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

