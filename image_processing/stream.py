import logging
import os
import threading
import time
from uuid import uuid4
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from detect import CarTracker
from counter import VehicleCounter
from persistence import EventWriter
from custom_types import Line, Point

LOGGER = logging.getLogger("image-processing")
IMGSZ = (384,640)
BASE_DIR = Path(__file__).resolve().parent
MYTRAIN = BASE_DIR / "models" / "visdrone_ncnn_model"
PYTORCH26 = BASE_DIR / "models" / "yolo26n.pt"


class StreamView:
    """Reads, optionally calibrates and JPEG-encodes one camera stream."""

    def __init__(self, source_url: str, on_frame: Callable[[bytes], None], calibration_file: Path,
                 jpeg_quality: int = 80, output_fps: float = 15, tracking_fps: float = 3,
                 reconnect_delay: float = 3, database_path: str | Path = "data/tracker.db",
                 ) -> None:
        self.source_url = source_url
        self.on_frame = on_frame
        self.jpeg_quality = jpeg_quality
        self.frame_interval = 1 / output_fps if output_fps > 0 else 0
        self.tracking_interval = 1 / max(2, min(5, tracking_fps))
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

        self.car_tracker = CarTracker(
            model=str(MYTRAIN),
            imgsz=IMGSZ,
            fps=max(2, min(5, tracking_fps)),
            tracker=os.getenv("TRACKER_CONFIG", "bytetrack.yaml"),
            min_track_observations=int(os.getenv("MIN_TRACK_OBSERVATIONS", "1")),
            show=False,
            verbose=False,
            conf=0.6,
            recording_dir=os.getenv("RECORDING_DIR", "tracked"),
            on_vehicle_counted=self._record_vehicle,
            on_video_started=self._record_video,
            on_video_finished=self.event_writer.finish_video,
            on_vehicle_linked=self.event_writer.link_vehicle_to_video,
            # classes=[3],  # VisDrone class 3 = car
        )
        self.vehicle_counter = VehicleCounter(
            trigger_line=Line(Point(322, 342), Point(330, 36))
        )

        config = np.load(calibration_file)
        self.camera_matrix = config["camera_matrix"]
        self.dist_coeffs = config["dist_coeffs"]
        self.conversion = config["conversion"]
        self._map_x = None
        self._map_y = None
        self._map_size: tuple[int, int] | None = None

    def _record_vehicle(self, track_id: int, vehicle_class: str, confidence: float) -> int | None:
        try:
            event_id = self.event_writer.record_vehicle(
                self.session_id, track_id, vehicle_class, confidence
            )
            LOGGER.info("Fahrzeug gespeichert: %s, Track-ID %d", vehicle_class, track_id)
            return event_id
        except Exception:
            LOGGER.exception("Fahrzeugereignis konnte nicht gespeichert werden")
            return None

    def _record_video(self, video_path: str) -> int | None:
        try:
            return self.event_writer.record_video(video_path)
        except Exception:
            LOGGER.exception("Videoereignis konnte nicht gespeichert werden")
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
            with self._tracker_lock:
                self.car_tracker.stop_recording()
        with self._tracking_condition:
            self._tracking_condition.notify()
        return self.tracker_enabled

    def set_counter(self, enabled: bool | None = None) -> bool:
        new_state = not self.counter_enabled if enabled is None else enabled
        self.counter_enabled = new_state
        if self.counter_enabled:
            LOGGER.info("Digitaler Trigger aktiviert")
        else:
            LOGGER.info("Digitaler Trigger deaktiviert")
        return self.counter_enabled

    def stop(self) -> None:
        self._stop_event.set()
        with self._tracking_condition:
            self._tracking_condition.notify()
        with self._tracker_lock:
            self.car_tracker.stop_recording()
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
        while not self._stop_event.is_set():
            with self._tracking_condition:
                self._tracking_condition.wait_for(
                    lambda: self._stop_event.is_set()
                    or (self.tracker_enabled and self._tracking_frame is not None)
                )
                if self._stop_event.is_set():
                    break
                frame = self._tracking_frame
                self._tracking_frame = None

            started_at = time.monotonic()
            try:
                with self._tracker_lock:
                    results = self.car_tracker(frame)
                    tracked_frame = results.plot_im

                    if self.counter_enabled:
                        distance_result = self.vehicle_counter(frame, results.extracted_tracks)
                        tracked_frame = distance_result.plot_im

                if self.tracker_enabled:
                    success, encoded = cv2.imencode(
                        ".jpg", tracked_frame, [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
                    )
                    if success:
                        self.on_frame(encoded.tobytes())
            except Exception:
                LOGGER.exception("Tracking eines Frames fehlgeschlagen")

            remaining = self.tracking_interval - (time.monotonic() - started_at)
            if remaining > 0:
                self._stop_event.wait(remaining)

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
                    raise RuntimeError("Videoquelle konnte nicht geoeffnet werden")

                LOGGER.info("Videoquelle verbunden")
                while self._capture.isOpened() and not self._stop_event.is_set():
                    started_at = time.monotonic()
                    success, frame = self._capture.read()
                    if not success:
                        raise RuntimeError("Videoquelle liefert keine Frames mehr")

                    if self.calibration_enabled:
                        frame = self.calibrate(frame)

                    if self.tracker_enabled:
                        with self._tracking_condition:
                            self._tracking_frame = frame
                            self._tracking_condition.notify()
                    else:
                        success, encoded = cv2.imencode(
                            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
                        )
                        if success:
                            self.on_frame(encoded.tobytes())

                    remaining = self.frame_interval - (time.monotonic() - started_at)
                    if remaining > 0:
                        self._stop_event.wait(remaining)
            except RuntimeError as error:
                LOGGER.warning("Stream unterbrochen: %s", error)
                self._stop_event.wait(self.reconnect_delay)
            finally:
                if self._capture is not None:
                    self._capture.release()
                    self._capture = None
        tracking_thread.join(timeout=5)
        self.event_writer.stop()


def main() -> None:
    """Run image processing without FastAPI while still persisting events."""
    view = StreamView(
        source_url=os.environ["SOURCE_URL"],
        on_frame=lambda _: None,
        calibration_file=BASE_DIR / "matrix" / "camera_calibration.npz",
        jpeg_quality=int(os.getenv("JPEG_QUALITY", "80")),
        output_fps=float(os.getenv("OUTPUT_FPS", "15")),
        tracking_fps=float(os.getenv("TRACKING_FPS", "3")),
        reconnect_delay=float(os.getenv("RECONNECT_DELAY", "3")),
        database_path=os.getenv("DATABASE_PATH", "data/tracker.db"),
    )
    view.set_tracking(True)
    try:
        view.run()
    except KeyboardInterrupt:
        view.stop()


if __name__ == "__main__":
    main()
