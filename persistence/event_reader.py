import sqlite3
from pathlib import Path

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

    def get_trigger(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """ Select line_start_x, line_start_y, line_end_x, line_end_y
                    FROM settings
                    INNER JOIN trigger on settings.trigger_line = trigger.id
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

    def get_roi(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """ SELECT roi_left_up_x, roi_left_up_y, roi_right_down_x, roi_right_down_y
                    FROM settings
                    INNER JOIN roi on settings.roi = roi.id
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

    def get_current_model(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT model.name AS model_name, model.path as model_path
                    FROM settings 
                    INNER JOIN model ON settings.current_model == model.id 
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

    def get_all_model(self) -> list[dict[str, int]]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT * 
                    FROM model 
                    ORDER BY id
                """
            ).fetchall()
            return [dict(row) for row in rows]

    def get_current_tracker(self) -> dict[str, int]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT tracker.name AS tracker_name, tracker.path AS tracker_path
                    FROM settings 
                    INNER JOIN tracker ON settings.current_tracker == tracker.id
                    WHERE settings.id == 1
                """
            ).fetchone()
            return dict(row)

    def get_all_tracker(self) -> list[dict[str, int]]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT * 
                    FROM tracker 
                    ORDER BY id
                """
            ).fetchall()
            return [dict(row) for row in rows]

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
