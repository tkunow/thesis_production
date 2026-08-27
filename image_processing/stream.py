import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from detect import CarTracker
from distance_calc import AutomaticDistanceCalculation

LOGGER = logging.getLogger("image-processing")
IMGSZ = (384,640)
BASE_DIR = Path(__file__).resolve().parent
MYTRAIN = BASE_DIR / "models" / "visdrone_ncnn_model"
PYTORCH26 = BASE_DIR / "models" / "yolo26n.pt"


class StreamView:
    """Reads, optionally calibrates and JPEG-encodes one camera stream."""

    def __init__(self, source_url: str, on_frame: Callable[[bytes], None], calibration_file: Path,
                 jpeg_quality: int = 80, output_fps: float = 15, tracking_fps: float = 3,
                 reconnect_delay: float = 3) -> None:
        self.source_url = source_url
        self.on_frame = on_frame
        self.jpeg_quality = jpeg_quality
        self.frame_interval = 1 / output_fps if output_fps > 0 else 0
        self.tracking_interval = 1 / max(2, min(5, tracking_fps))
        self.reconnect_delay = reconnect_delay
        self.calibration_enabled = False
        self.tracker_enabled = False
        self.dist_calc_enabled = False
        self._stop_event = threading.Event()
        self._capture: cv2.VideoCapture | None = None
        self._tracking_condition = threading.Condition()
        self._tracking_frame = None
        self._tracker_lock = threading.Lock()

        self.car_tracker = CarTracker(
            model=str(MYTRAIN),
            imgsz=IMGSZ,
            fps=max(2, min(5, tracking_fps)),
            show=False,
            verbose=False,
            # classes=[3],  # VisDrone class 3 = car
        )
        self.dist_calc = AutomaticDistanceCalculation(
            model=str(MYTRAIN), #Backup if CarTracker is Disabled
            show=False,
            verbose=False,
        )

        config = np.load(calibration_file)
        self.camera_matrix = config["camera_matrix"]
        self.dist_coeffs = config["dist_coeffs"]
        self._map_x = None
        self._map_y = None
        self._map_size: tuple[int, int] | None = None

    def set_calibration(self, enabled: bool | None = None) -> bool:
        if self.calibration_enabled:
            LOGGER.info("Kalibrierung aktiviert")
        else:
            LOGGER.info("Kalibrierung deaktiviert")

        self.calibration_enabled = not self.calibration_enabled if enabled is None else enabled
        return self.calibration_enabled

    def set_tracking(self, enabled: bool | None = None) -> bool:
        new_state = not self.tracker_enabled if enabled is None else enabled
        if not new_state and self.dist_calc_enabled:
            self.set_distance_calculation(False)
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

    def set_distance_calculation(self, enabled: bool | None = None) -> bool:
        if self.tracker_enabled:
            self.dist_calc_enabled = not self.dist_calc_enabled if enabled is None else enabled
        else:
            self.dist_calc_enabled = False
            LOGGER.error("Objekterkennung und Tracking muss aktiviert sein für die Distanzberechnung")

        LOGGER.info(
            "Distanzberechnung ist %s",
            "aktiviert" if self.dist_calc_enabled else "deaktiviert",
        )

        return self.dist_calc_enabled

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
                    if self.dist_calc_enabled:
                        tracked_frame = self.dist_calc(frame, results.extracted_tracks).plot_im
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
