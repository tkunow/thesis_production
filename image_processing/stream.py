import logging
import asyncio
import os
import threading
import time
from uuid import uuid4
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from counter import VehicleCounter
from persistence import EventWriter, EventReader
from custom_types import Line, Point

LOGGER = logging.getLogger("image-processing")
IMGSZ = (384,640)
BASE_DIR = Path(__file__).resolve().parent


def resolve_asset_path(path: str) -> str:
    """Resolve database asset paths relative to this module, preserving absolute paths."""
    asset_path = BASE_DIR / path
    if not asset_path.exists():
        raise FileNotFoundError(f"Model or tracker asset not found: {asset_path}")
    return str(asset_path)


class StreamView:
    """Reads, optionally calibrates and JPEG-encodes one camera stream."""

    def __init__(self,
                 source_url: str,
                 on_frame: Callable[[bytes], None],
                 calibration_file: Path,
                 jpeg_quality: int = 80,
                 output_fps: float = 15,
                 reconnect_delay: float = 3,
                 database_path: str | Path = "data/tracker.db",
                 ) -> None:
        self.source_url = source_url
        self.on_frame = on_frame
        self.jpeg_quality = jpeg_quality
        self.frame_interval = 1 / output_fps if output_fps > 0 else 0
        self.reconnect_delay = reconnect_delay
        self.session_id = str(uuid4())
        self.event_writer = EventWriter(database_path)
        self.calibration_enabled = False
        self.tracker_enabled = False
        self.counter_enabled = False
        self._stop_event = threading.Event()
        self._capture: cv2.VideoCapture | None = None
        self._tracking_condition = threading.Condition()
        self._tracking_frame = None
        self._tracker_lock = threading.Lock()

        self._event_reader = EventReader(database_path)
        self.event_writer.start()

        trigger = self._event_reader.get_trigger()

        self.vehicle_counter = VehicleCounter(
            model=resolve_asset_path(self._event_reader.get_current_model()["path"]),
            tracker=resolve_asset_path(self._event_reader.get_current_tracker()["path"]),
            show=False,
            imgsz=IMGSZ,
            verbose=False,
            conf=0.6,
            trigger_line=Line(Point(trigger["line_start_x"], trigger["line_start_y"]), Point(trigger["line_end_x"], trigger["line_end_y"])),
            recording_dir=self._event_reader.get_recording_setting()["photo_path"],
            on_vehicle_save=self._save_vehicle,
            on_vehicle_link=self.event_writer.link_vehicle_to_photo,
            on_vehicle_record=self._record_photo,
            # classes=[3],  # VisDrone class 3 = car
        )

        config = np.load(calibration_file)
        self.camera_matrix = config["camera_matrix"]
        self.dist_coeffs = config["dist_coeffs"]
        self.conversion = config["conversion"]
        self._map_x = None
        self._map_y = None
        self._map_size: tuple[int, int] | None = None

    def _save_vehicle(self, track_id: int, vehicle_class: str, confidence: float) -> int | None:
        try:
            event_id = self.event_writer.record_vehicle(
                self.session_id, track_id, vehicle_class, confidence
            )
            LOGGER.info("Fahrzeug gespeichert: %s, Track-ID %d", vehicle_class, track_id)
            return event_id
        except Exception:
            LOGGER.exception("Fahrzeugereignis konnte nicht gespeichert werden")
            return None

    def _record_photo(self, photo_path: str) -> int | None:
        try:
            return self.event_writer.record_photo(photo_path)
        except Exception:
            LOGGER.exception("Frame konnte nicht gespeichert werden")
            return None

    def set_calibration(self, enabled: bool | None = None) -> bool:
        if self.calibration_enabled:
            LOGGER.info("Kalibrierung aktiviert")
        else:
            LOGGER.info("Kalibrierung deaktiviert")

        self.calibration_enabled = not self.calibration_enabled if enabled is None else enabled
        return self.calibration_enabled

    def set_tracking(self, enabled: bool | None = None) -> bool:
        new_state = not self.tracker_enabled if enabled is None else enabled
        self.tracker_enabled = new_state
        if self.tracker_enabled:
            LOGGER.info("Objekterkennung und Tracking aktiviert")
        else:
            LOGGER.info("Objekterkennung und Tracking deaktiviert")
        with self._tracking_condition:
            self._tracking_condition.notify()
        return self.tracker_enabled

    def stop(self) -> None:
        self._stop_event.set()
        with self._tracking_condition:
            self._tracking_condition.notify()
        if self._capture is not None:
            self._capture.release()

    def calibrate(self, frame):
        height, width = frame.shape[:2]
        size = (width, height)
        if self._map_size != size:
            self._map_x, self._map_y = cv2.initUndistortRectifyMap(
                self.camera_matrix,
                self.dist_coeffs,
                None,
                self.camera_matrix,
                size,
                cv2.CV_16SC2,
            )
            self._map_size = size
        return cv2.remap(frame, self._map_x, self._map_y, cv2.INTER_LINEAR)

    def run_tracking(self) -> None:
        """Processes only the newest frame, so slow inference never builds a backlog."""
        fps_started_at = None
        processed_frames = 0
        while not self._stop_event.is_set():
            with self._tracking_condition:
                if not self.tracker_enabled:
                    fps_started_at = None
                    processed_frames = 0
                self._tracking_condition.wait_for(
                    lambda: self._stop_event.is_set()
                    or (self.tracker_enabled and self._tracking_frame is not None)
                )
                if self._stop_event.is_set():
                    break
                frame = self._tracking_frame
                self._tracking_frame = None

            if fps_started_at is None:
                fps_started_at = time.monotonic()
            try:
                with self._tracker_lock:
                    results = self.vehicle_counter(frame)
                    tracked_frame = results.plot_im

                if self.tracker_enabled:
                    success, encoded = cv2.imencode(
                        ".jpg", tracked_frame, [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
                    )
                    if success:
                        self.on_frame(encoded.tobytes())
                processed_frames += 1
            except Exception:
                LOGGER.exception("Tracking eines Frames fehlgeschlagen")

            now = time.monotonic()
            elapsed = now - fps_started_at
            if elapsed >= 1:
                LOGGER.info("Tracking-FPS: %.2f", processed_frames / elapsed)
                fps_started_at = now
                processed_frames = 0

    def run(self) -> None:
        self.event_writer.start()
        tracking_thread = threading.Thread(
            target=self.run_tracking, name="object-tracking", daemon=True
        )
        tracking_thread.start()
        while not self._stop_event.is_set():
            try:
                self._capture = cv2.VideoCapture(self.source_url)
                if not self._capture.isOpened():
                    LOGGER.error("Videoquelle konnte nicht geoeffnet werden: %s", self.source_url)

                LOGGER.info("Videoquelle verbunden")
                last_preview_at = float("-inf")
                while self._capture.isOpened() and not self._stop_event.is_set():
                    success, frame = self._capture.read()
                    if not success:
                        LOGGER.error("Videoquelle liefert keine Frames mehr")
                        break

                    if self.calibration_enabled:
                        frame = self.calibrate(frame)

                    if self.tracker_enabled:
                        with self._tracking_condition:
                            self._tracking_frame = frame
                            self._tracking_condition.notify()
                    elif time.monotonic() - last_preview_at >= self.frame_interval:
                        last_preview_at = time.monotonic()
                        success, encoded = cv2.imencode(
                            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
                        )
                        if success:
                            self.on_frame(encoded.tobytes())

            except RuntimeError as error:
                LOGGER.warning("Stream unterbrochen: %s", error)
                self._stop_event.wait(self.reconnect_delay)
            finally:
                if self._capture is not None:
                    self._capture.release()
                    self._capture = None
        tracking_thread.join(timeout=5)
        self.event_writer.stop()
