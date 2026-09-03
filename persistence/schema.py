import sqlite3


SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_path TEXT NOT NULL UNIQUE,
    started_at TEXT NOT NULL,
    ended_at TEXT
);
CREATE TABLE IF NOT EXISTS vehicle_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    detected_at TEXT NOT NULL,
    session_id TEXT NOT NULL,
    track_id INTEGER NOT NULL,
    vehicle_class TEXT NOT NULL,
    confidence REAL,
    UNIQUE (session_id, track_id)
);
CREATE TABLE IF NOT EXISTS video_vehicle_events (
    video_id INTEGER NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
    vehicle_event_id INTEGER NOT NULL REFERENCES vehicle_events(id) ON DELETE CASCADE,
    PRIMARY KEY (video_id, vehicle_event_id)
);
CREATE TABLE IF NOT EXISTS distances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    measured_at TEXT NOT NULL,
    vehicle_one_event_id INTEGER NOT NULL REFERENCES vehicle_events(id) ON DELETE CASCADE,
    vehicle_two_event_id INTEGER NOT NULL REFERENCES vehicle_events(id) ON DELETE CASCADE,
    pixel_distance REAL NOT NULL CHECK (pixel_distance >= 0),
    meter_distance REAL CHECK (meter_distance IS NULL OR meter_distance >= 0),
    video_id INTEGER REFERENCES videos(id) ON DELETE SET NULL,
    CHECK (vehicle_one_event_id <> vehicle_two_event_id)
);
CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    line_start_x INTEGER NOT NULL DEFAULT 10,
    line_start_y INTEGER NOT NULL DEFAULT 10,
    line_end_x INTEGER NOT NULL DEFAULT 30,
    line_end_y INTEGER NOT NULL DEFAULT 10,
    line_width INTEGER NOT NULL DEFAULT 5
);
CREATE INDEX IF NOT EXISTS idx_vehicle_events_detected_at ON vehicle_events(detected_at);
CREATE INDEX IF NOT EXISTS idx_distances_measured_at ON distances(measured_at);
DROP VIEW IF EXISTS vehicle_count;
CREATE VIEW vehicle_count AS
SELECT
    COUNT(*) AS total,
    SUM(CASE WHEN date(detected_at, 'localtime') = date('now', 'localtime') THEN 1 ELSE 0 END) AS today,
    SUM(CASE WHEN date(detected_at, 'localtime') >=
                  date('now', 'localtime', 'weekday 0', '-6 days') THEN 1 ELSE 0 END) AS week
FROM vehicle_events;
INSERT OR IGNORE INTO settings (id) VALUES (1);
"""

REQUIRED_TABLES = {"videos", "vehicle_events", "video_vehicle_events", "distances", "settings"}


def configure_connection(connection: sqlite3.Connection) -> None:
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA synchronous=NORMAL")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=5000")


def initialize_schema(connection: sqlite3.Connection) -> None:
    configure_connection(connection)
    connection.executescript(SCHEMA)
    connection.execute("PRAGMA user_version=1")
    connection.commit()
