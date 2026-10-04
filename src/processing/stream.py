import logging
import asyncio
import os
import threading
import time
from uuid import uuid4
from collections.abc import Callable
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from counter import VehicleCounter, TriggerMechanism
from persistence import EventWriter, EventReader
from custom_types import Line, Point, Rectangle
from preprocessing import FrameProcessing
from model import PrepareModel
from processing_controller import ProcessingController

LOGGER = logging.getLogger("image-processing")
BASE_DIR = Path(__file__).resolve().parent


def resolve_asset_path(path: str) -> str:
    """Resolve database asset paths relative to this module, preserving absolute paths."""
    asset_path = BASE_DIR / path
    if not asset_path.exists():
        raise FileNotFoundError(f"Model or tracker asset not found: {asset_path}")
    return str(asset_path)


class StreamView(ProcessingController):
    """Reads and JPEG-encodes one camera stream."""

    def __init__(self,
                 on_frame: Callable[[bytes], None],
                 settings: dict[str, Any],
                 reconnect_delay: float = 3,
                 database_path: str | Path = "data/tracker.db",
                 ) -> None:
        self.settings = settings
        self.on_frame = on_frame
        self.jpeg_quality = 80
        self.reconnect_delay = reconnect_delay
        self.session_id = str(uuid4())
        self.event_writer = EventWriter(database_path)
        self._stop_event = threading.Event()
        self._capture: cv2.VideoCapture | None = None

        self._tracking_condition = threading.Condition()
        self._tracking_frame = None
        self._tracker_lock = threading.Lock()
        self._fps_lock = threading.Lock()
        self._tracking_fps: float | None = None
        self._tracking_fps_updated: float | None = None

        self.event_writer.start()

        self.model = PrepareModel(
            name=self.settings["current_model"]["name"],
            path=resolve_asset_path(self.settings["current_model"]["path"]),
        )

        self.frame_processing = FrameProcessing(
            imgsz=(self.settings["stream"]["height"], self.settings["stream"]["width"]),
            roi=Rectangle(
                Point(self.settings["roi"]["roi_left_up_x"], self.settings["roi"]["roi_left_up_y"]),
                Point(self.settings["roi"]["roi_right_down_x"], self.settings["roi"]["roi_right_down_y"])
            )
        )
        self.model.export_model((
            self.frame_processing.roi.get_height(),
            self.frame_processing.roi.get_width(),
        ))

        self.vehicle_counter = VehicleCounter(
            model=self.model.get_model(),
            tracker=resolve_asset_path(self.settings["current_tracker"]["path"]),
            show=False,
            imgsz=self.model.imgsz,
            verbose=False,
            conf=0.6,
            trigger_line=Line(Point(self.settings["trigger"]["line_start_x"], self.settings["trigger"]["line_start_y"]), Point(self.settings["trigger"]["line_end_x"], self.settings["trigger"]["line_end_y"])),
            recording_dir=self.settings["photo_path"],
            threshold=self.settings["trigger"]["threshold"],
            mechanism=TriggerMechanism(self.settings["trigger"]["mechanism"]),
            on_vehicle_save=self._save_vehicle,
            on_vehicle_link=self.event_writer.link_vehicle_to_photo,
            on_vehicle_record=self._record_photo,
            #classes=[2],  # VisDrone class 3 = car
        )

        self.vehicle_counter.track_add_args["rect"] = False

    def set_roi(self, roi: Rectangle) -> None:
        with self._tracker_lock:
            start, end = roi.get_up_left(), roi.get_bottom_right()
            if not (0 <= start.x < end.x and 0 <= start.y < end.y):
                raise ValueError("ROI muss positive Breite und Hoehe haben")
            frame_processing = FrameProcessing(self.frame_processing.imgsz, roi)
            self.model.export_model((roi.get_height(), roi.get_width()))

            old_counter = self.vehicle_counter
            config = {**old_counter.CFG, "model": self.model.get_model(), "imgsz": self.model.imgsz}
            vehicle_counter = VehicleCounter(
                **config,
                trigger_line=old_counter.trigger_line,
                threshold=old_counter.trigger_threshold,
                recording_dir=old_counter.recording_dir,
                recording_enable=old_counter.recording_enabled,
                on_vehicle_save=self._save_vehicle,
                on_vehicle_link=self.event_writer.link_vehicle_to_photo,
                on_vehicle_record=self._record_photo,
            )
            vehicle_counter.track_add_args["rect"] = False
            self.vehicle_counter = vehicle_counter
            self.frame_processing = frame_processing
            self.session_id = str(uuid4())
            LOGGER.info("ROI uebernommen, Modell neu exportiert: imgsz=%s", self.model.imgsz)

    def get_tracking_fps(self) -> float | None:
        with self._fps_lock:
            updated_at = self._tracking_fps_updated

            if updated_at is None:
                return None
            return self._tracking_fps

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

    def _record_photo(self, photo_path: str, date: str) -> int | None:
        try:
            return self.event_writer.record_photo(photo_path, date)
        except Exception:
            LOGGER.exception("Frame konnte nicht gespeichert werden")
            return None

    def stop(self) -> None:
        self._stop_event.set()
        with self._tracking_condition:
            self._tracking_condition.notify()
        if self._capture is not None:
            self._capture.release()

    def run_tracking(self) -> None:
        """Processes only the newest frame, so slow inference never builds a backlog."""
        fps_started_at = None
        processed_frames = 0
        while not self._stop_event.is_set():
            with self._tracking_condition:
                self._tracking_condition.wait_for(
                    lambda: self._stop_event.is_set() or self._tracking_frame is not None
                )
                if self._stop_event.is_set():
                    break
                frame = self._tracking_frame
                self._tracking_frame = None

            if fps_started_at is None:
                fps_started_at = time.monotonic()
            try:
                with self._tracker_lock:
                    roi_start = self.frame_processing.roi.get_up_left()
                    results = self.vehicle_counter(
                        self.frame_processing.process(frame),
                        original_frame=frame,
                        roi_offset=(roi_start.x, roi_start.y),
                    )
                    tracked_frame = results.plot_im

                    #".jpg", tracked_frame, [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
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
                tracking_fps = processed_frames / elapsed

                with self._fps_lock:
                    self._tracking_fps = tracking_fps
                    self._tracking_fps_updated = now

                LOGGER.info("Tracking-FPS: %.2f", tracking_fps)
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
                self._capture = cv2.VideoCapture(self.settings["stream"]["source"])
                if not self._capture.isOpened():
                    LOGGER.error("Videoquelle konnte nicht geoeffnet werden: %s", self.settings["stream"]["source"])

                LOGGER.info("Videoquelle verbunden")
                last_preview_at = float("-inf")
                while self._capture.isOpened() and not self._stop_event.is_set():
                    success, frame = self._capture.read()
                    if not success:
                        LOGGER.error("Videoquelle liefert keine Frames mehr")
                        break

                    # detection and tracking in seperate thread to not clog up stream
                    with self._tracking_condition:
                        self._tracking_frame = frame
                        self._tracking_condition.notify()

            except RuntimeError as error:
                LOGGER.warning("Stream unterbrochen: %s", error)
                self._stop_event.wait(self.reconnect_delay)
            finally:
                if self._capture is not None:
                    self._capture.release()
                    self._capture = None
        tracking_thread.join(timeout=5)
        self.event_writer.stop()
