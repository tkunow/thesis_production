import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS photo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    date TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS vehicle_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    detected_at TEXT NOT NULL,
    session_id TEXT NOT NULL,
    track_id INTEGER NOT NULL,
    vehicle_class TEXT NOT NULL,
    confidence REAL NOT NULL,
    UNIQUE (session_id, track_id)
);
CREATE TABLE IF NOT EXISTS photo_vehicle_events (
    photo_id INTEGER NOT NULL REFERENCES photo(id) ON DELETE CASCADE,
    vehicle_event_id INTEGER NOT NULL REFERENCES vehicle_events(id) ON DELETE CASCADE,
    PRIMARY KEY (photo_id, vehicle_event_id)
);
CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    source INTEGER NOT NULL REFERENCES stream(id) DEFAULT 1,
    current_model INTEGER NOT NULL REFERENCES model(id) DEFAULT 1,
    current_tracker INTEGER NOT NULL REFERENCES tracker(id) DEFAULT 2,
    backup_path TEXT NOT NULL DEFAULT backup,
    photo_path TEXT NOT NULL DEFAULT photo,
    loglevel INTEGER NOT NULL DEFAULT 1,
    recording INTEGER NOT NULL DEFAULT 1,
    log_path TEXT NOT NULL DEFAULT log,
    trigger_line INTEGER NOT NULL REFERENCES  trigger(id) DEFAULT 1,
    trigger_active INTEGER NOT NULL DEFAULT 1,
    roi INTEGER NOT NULL REFERENCES  roi(id) DEFAULT 1,
    roi_active INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS backup (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL,
    date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trigger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    line_start_x INTEGER NOT NULL DEFAULT 10,
    line_start_y INTEGER NOT NULL DEFAULT 10,
    line_end_x INTEGER NOT NULL DEFAULT 310,
    line_end_y INTEGER NOT NULL DEFAULT 110,
    threshold INTEGER NOT NULL DEFAULT 10,
    mechanism INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS roi (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    roi_left_up_x INTEGER NOT NULL DEFAULT 0,
    roi_left_up_y INTEGER NOT NULL DEFAULT 0,
    roi_right_down_x INTEGER NOT NULL DEFAULT 320,
    roi_right_down_y INTEGER NOT NULL DEFAULT 320
);
CREATE TABLE IF NOT EXISTS model (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    path TEXT NOT NULL,
    class INTEGER NOT NULL,
    UNIQUE(name, path)
);
CREATE TABLE IF NOT EXISTS tracker (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    path TEXT NOT NULL,
    UNIQUE(name, path)
);
CREATE TABLE IF NOT EXISTS stream (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    stream_source TEXT NOT NULL DEFAULT 'rtsp://rstpUser:1B9p27HXwgAH1H@192.168.1.64:554/Streaming/channels/102',
    fps INTEGER,
    width INTEGER NOT NULL DEFAULT 640,
    height INTEGER NOT NULL DEFAULT 384
);
CREATE INDEX IF NOT EXISTS idx_vehicle_events_detected_at ON vehicle_events(detected_at);
DROP VIEW IF EXISTS vehicle_count;
CREATE VIEW vehicle_count AS
SELECT
    COUNT(*) AS total,
    SUM(CASE WHEN date(detected_at, 'localtime') = date('now', 'localtime') THEN 1 ELSE 0 END) AS today,
    SUM(CASE WHEN date(detected_at, 'localtime') >=
                  date('now', 'localtime', 'weekday 0', '-6 days') THEN 1 ELSE 0 END) AS week
FROM vehicle_events;
DROP VIEW IF EXISTS vehicle_tracker;
CREATE VIEW  vehicle_tracker AS
SELECT v.id, v.detected_at, v.vehicle_class, v.confidence, p.path FROM vehicle_events AS v
LEFT JOIN photo_vehicle_events AS pve ON pve.vehicle_event_id == v.id
LEFT JOIN photo AS p ON p.id == pve.photo_id
ORDER BY v.detected_at DESC;
INSERT OR REPLACE INTO model (id, name, path, class) 
VALUES 
    (1, "visdrone", "detection/visdrone.pt", 3),
    (2, "default", "detection/yolo26n.pt", 2);
INSERT OR REPLACE INTO tracker (id, name, path) 
VALUES 
    (1, "deepocsort", "tracking/deepocsort.yaml"),
    (2, "bytetrack", "tracking/bytetrack.yaml"),
    (3, "botsort", "tracking/botsort.yaml"),
    (4, "fasttrack", "tracking/fasttrack.yaml"),
    (5, "ocsort", "tracking/ocsort.yaml"),
    (6, "tracktrack", "tracking/tracktrack.yaml");
INSERT OR IGNORE INTO trigger (id) VALUES (1);
INSERT OR IGNORE INTO roi (id) VALUES (1);
INSERT OR IGNORE INTO stream (id) VALUES (1);
INSERT OR IGNORE INTO settings (id) VALUES (1);
"""

REQUIRED_TABLES = {"photo", "vehicle_events", "photo_vehicle_events", "settings", "model", "tracker", "trigger", "roi", "backup", "stream"}
TABLES = ("photo_vehicle_events", "settings", "photo", "vehicle_events", "model", "tracker", "trigger", "roi", "stream", "backup")



def configure_connection(connection: sqlite3.Connection) -> None:
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA synchronous=NORMAL")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=5000")


def initialize_schema(connection: sqlite3.Connection) -> None:
    configure_connection(connection)
    connection.executescript(SCHEMA)
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(settings)")}
    if "recording" not in columns:
        connection.execute("ALTER TABLE settings ADD COLUMN recording INTEGER NOT NULL DEFAULT 1")
    connection.execute("PRAGMA user_version=1")
    connection.commit()
