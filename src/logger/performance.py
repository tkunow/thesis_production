"""Bounded, thread-safe performance aggregates and rotating CSV output."""
import csv
import io
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from threading import Lock
from time import monotonic

TIMINGS = ("frame_age", "inference", "track_extract", "jpeg_encode", "db_write", "db_queue")
FIELDS = (
    "timestamp_utc", "session_id", "generation", "interval_s",
    "processing_fps", "capture_fps", "processed_frames", "captured_frames",
    "dropped_frames", "pending_events",
    *(field for name in TIMINGS for field in (f"{name}_samples", f"{name}_avg_ms", f"{name}_max_ms")),
)


class PerformanceCsvFormatter(logging.Formatter):
    def format(self, record):
        output = io.StringIO(newline="")
        csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n").writerow(record.performance)
        return output.getvalue().rstrip("\n")


class PerformanceCsvHandler(RotatingFileHandler):
    """Write a header when opening an empty file, including after rotation."""
    def _open(self):
        stream = super()._open()
        if stream.tell() == 0:
            csv.writer(stream, lineterminator="\n").writerow(FIELDS)
            stream.flush()
        return stream


class PerformanceMetrics:
    def __init__(self, interval=10.0, clock=monotonic):
        self.interval = interval
        self.clock = clock
        self._lock = Lock()
        self.session_id = ""
        self.generation = 0
        self.started = clock()
        self._clear()

    def _clear(self):
        self.counts = {"processed_frames": 0, "captured_frames": 0, "dropped_frames": 0}
        self.timings = {name: [0, 0.0, 0.0] for name in TIMINGS}
        self.pending_events = 0

    def reset(self, session_id, generation):
        with self._lock:
            self.session_id, self.generation = session_id, generation
            self.started = self.clock()
            self._clear()

    def capture(self, dropped=False):
        with self._lock:
            self.counts["captured_frames"] += 1
            self.counts["dropped_frames"] += int(dropped)

    def processed(self, pending_events):
        with self._lock:
            self.counts["processed_frames"] += 1
            self.pending_events = pending_events

    def pending(self, count):
        with self._lock:
            self.pending_events = count

    def observe(self, name, milliseconds):
        if milliseconds is None:
            return
        with self._lock:
            aggregate = self.timings[name]
            aggregate[0] += 1
            aggregate[1] += milliseconds
            aggregate[2] = max(aggregate[2], milliseconds)

    def snapshot_if_due(self):
        with self._lock:
            now = self.clock()
            elapsed = now - self.started
            if elapsed < self.interval:
                return None
            row = dict(timestamp_utc=datetime.now(timezone.utc).isoformat(),
                       session_id=self.session_id, generation=self.generation,
                       interval_s=round(elapsed, 3),
                       processing_fps=round(self.counts["processed_frames"] / elapsed, 3),
                       capture_fps=round(self.counts["captured_frames"] / elapsed, 3),
                       pending_events=self.pending_events, **self.counts)
            for name, (count, total, maximum) in self.timings.items():
                row[f"{name}_samples"] = count
                row[f"{name}_avg_ms"] = round(total / count, 3) if count else None
                row[f"{name}_max_ms"] = round(maximum, 3) if count else None
            pending = self.pending_events
            self._clear()
            self.pending_events = pending
            self.started = now
            return row

    def log_if_due(self, logger):
        row = self.snapshot_if_due()
        if row is not None:
            logger.info("Performance: %s", row, extra={"performance": row})


PERFORMANCE = PerformanceMetrics()
