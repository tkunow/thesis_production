import sqlite3
from pathlib import Path
from typing import Any

from .schema import REQUIRED_TABLES


class EventReader:
    """Opens short-lived read-only connections for API queries."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        if not self.path.exists():
            raise FileNotFoundError(f"Datenbank nicht gefunden: {self.path}")
        connection = sqlite3.connect(f"{self.path.resolve().as_uri()}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only=ON")
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    def verify(self) -> None:
        with self._connect() as connection:
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            missing = REQUIRED_TABLES - tables
            if missing:
                raise RuntimeError(f"Datenbanktabellen fehlen: {sorted(missing)}")

    def get_vehicle_count(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute("SELECT total, today, week FROM vehicle_count").fetchone()
            return {key: int(row[key] or 0) for key in ("total", "today", "week")}

    def get_recent_vehicle_events(self, limit: int = 50) -> list[dict]:
        safe_limit = max(1, min(limit, 500))
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT id, detected_at, session_id, track_id, vehicle_class, confidence
                   FROM vehicle_events ORDER BY detected_at DESC LIMIT ?""",
                (safe_limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_vehicles(self, limit: int, index: int) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                    SELECT * 
                    FROM vehicle_events
                    LIMIT ? 
                    OFFSET ?
                """, (limit, index)
            ).fetchall()
            return (list([dict(row) for row in rows]))

    def get_specific_vehicles(self, vehicle_id: int) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """
                    SELECT * 
                    FROM vehicle_events
                    WHERE id == ?
                """, (vehicle_id,)
            ).fetchone()
            return dict(row)

    def get_backup(self) -> list[dict[str, str | int]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                    Select *
                    FROM backup
                """
            ).fetchall()
            return [dict(row) for row in rows]

    def get_settings(self) -> dict[str, Any]:
        with self._connect() as connection:
            setting = connection.execute(
                """
                    SELECT s.source, s.backup_path, s.photo_path, s.loglevel, s.log_path, s.trigger_line, s.trigger_active, s.roi, s.roi_active,
                    	m.id AS model_id, m.name AS model_name, m.path AS model_path,
                    	t.id AS tracker_id, t.name AS tracker_name, t.path AS tracker_path,
                    	tg.id AS trigger_id, tg.line_start_x, tg.line_start_y, tg.line_end_x, tg.line_end_y, tg.threshold,
                    	r.id AS roi_id, r.roi_left_up_x, r.roi_left_up_y, r.roi_right_down_x, r.roi_right_down_y
                    FROM settings AS s
                    LEFT JOIN model AS m on m.id == s.current_model
                    LEFT JOIN tracker AS t on t.id == s.current_tracker
                    LEFT JOIN trigger AS tg on tg.id == s.trigger_line
                    LEFT JOIN roi AS r on r.id == s.roi
                    WHERE s.id == 1
                """
            ).fetchone()
            return {
                    "source": setting["source"],
                    "backup_path": setting["backup_path"],
                    "photo_path": setting["photo_path"],
                    "loglevel": setting["loglevel"],
                    "log_path": setting["log_path"],
                    "trigger_active": setting["trigger_active"],
                    "roi_active": setting["roi_active"],
                    "current_model": {
                        "id": setting["model_id"],
                        "name": setting["model_name"],
                        "path": setting["model_path"]
                    },
                    "current_tracker": {
                        "id": setting["tracker_id"],
                        "name": setting["tracker_name"],
                        "path": setting["tracker_path"]
                    },
                    "trigger": {
                        "id": setting["trigger_id"],
                        "line_start_x": setting["line_start_x"],
                        "line_start_y": setting["line_start_y"],
                        "line_end_x": setting["line_end_x"],
                        "line_end_y": setting["line_end_y"],
                        "threshold": setting["threshold"]
                    },
                    "roi": {
                        "id": setting["roi_id"],
                        "roi_left_up_x": setting["roi_left_up_x"],
                        "roi_left_up_y": setting["roi_left_up_y"],
                        "roi_right_down_x": setting["roi_right_down_x"],
                        "roi_right_down_y": setting["roi_right_down_y"],
                    },
                }

    def get_trigger(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """ SELECT t.id, t.line_start_x, t.line_start_y, t.line_end_x, t.line_end_y, t.threshold
                    FROM settings
                    LEFT JOIN trigger AS t on settings.trigger_line = t.id
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

    def get_trigger_active(self) -> int:
        with self._connect() as connection:
            row = connection.execute(
                """ 
                    SELECT trigger_active FROM settings
                """
            ).fetchone()
            return int(dict(row)["trigger_active"])

    def get_roi(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """ SELECT r.id, r.roi_left_up_x, r.roi_left_up_y, r.roi_right_down_x, r.roi_right_down_y
                    FROM settings
                    INNER JOIN roi AS r on settings.roi = r.id
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

    def get_roi_active(self) -> int:
        with self._connect() as connection:
            row = connection.execute(
                """ 
                    SELECT roi_active FROM settings
                """
            ).fetchone()
            return int(dict(row)["roi_active"])

    def get_models(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT id, name, path
                    FROM model 
                """
            ).fetchall()
            return [dict(row) for row in rows]

    def get_current_model(self) -> dict[str, Any]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT model.id, model.name, model.path
                    FROM settings 
                    INNER JOIN model ON settings.current_model == model.id 
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

    def get_specific_model(self, model_id: int) -> dict[str, Any]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT id, name, path 
                    FROM model 
                    WHERE id == ?
                """, (model_id,)
            ).fetchone()
            return dict(row)

    def get_trackers(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT id, name, path
                    FROM tracker 
                """
            ).fetchall()
            return [dict(row) for row in rows]

    def get_current_tracker(self) -> dict[str, Any]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT tracker.id, tracker.name, tracker.path
                    FROM settings 
                    INNER JOIN tracker ON settings.current_tracker == tracker.id
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

    def get_specific_tracker(self, tracker_id: int) -> dict[str, Any]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT id, name, path 
                    FROM tracker 
                    WHERE id == ?
                """, (tracker_id,)
            ).fetchone()
            return dict(row)

    def get_recording_setting(self) -> dict[str, str]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT photo_path
                    FROM settings
                    WHERE id == 1
                """
            ).fetchone()
            return dict(row)

    def get_source_setting(self) -> dict[str, str]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT source
                    FROM settings
                    WHERE id == 1
                """
            ).fetchone()
            return dict(row)

    def get_loglevel(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """ SELECT loglevel
                    FROM settings
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)
