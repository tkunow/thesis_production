import logging
import os
import threading
import time
from pathlib import Path
from uuid import uuid4

import cv2

from controller.controller_gateway import ProcessingEvents
from data_struct import Settings
from .counter import VehicleCounter, TriggerMechanism
from .custom_types import Line, Point, Rectangle
from .preprocessing import FrameProcessing
from .model import PrepareModel
from .processing_controller import ProcessingController
from logger.logger_config import LoggerType
from logger.performance import PERFORMANCE

LOGGER = logging.getLogger(LoggerType.PROCESSING.value)
PERFORMANCE_LOGGER = logging.getLogger(LoggerType.PERFORMANCE.value)

BASE_DIR = Path(__file__).resolve().parent


def resolve_asset_path(path: str) -> str:
    asset = Path(path)
    root = Path(os.getenv("ASSET_DIR", str(BASE_DIR.parents[1] / "models")))
    candidates = [asset] if asset.is_absolute() else [BASE_DIR / asset, root / asset]
    for candidate in candidates:
        if candidate.is_file():
            LOGGER.debug("Asset gefunden: path=%s", candidate.resolve())
            return str(candidate.resolve())
    LOGGER.error("Modell- oder Trackerdatei fehlt: path=%s", path)
    raise FileNotFoundError(f"Model or tracker asset not found: {path}")


class StreamView(ProcessingController):
    """Own capture/tracking workers and keep only the latest pending frame.

    The capture thread alone opens, reads and releases VideoCapture. Every
    settings update advances a generation; frames read or dequeued under an
    older generation must never reach the new counter.
    """

    def __init__(self, process_events: ProcessingEvents, settings: Settings,
                 reconnect_delay: float = 3) -> None:
        self.process_events = process_events
        self.jpeg_quality = 80
        self.reconnect_delay = reconnect_delay
        self._stop_event = threading.Event()
        self._tracking_condition = threading.Condition()
        self._tracking_frame = None
        self._generation = 0
        self._tracker_lock = threading.Lock()
        self._lifecycle_lock = threading.Lock()
        self._fps_lock = threading.Lock()
        self._tracking_fps = None
        self._tracking_fps_updated = None
        self._last_frame_at = None
        self._capture = None
        self._thread = None
        self.settings = None
        self.model = None
        self.apply_settings(settings)

    def apply_settings(self, settings: Settings) -> None:
        settings = Settings.model_validate(settings).model_copy(deep=True)
        stream, roi, line = settings.stream, settings.roi, settings.trigger
        if not stream.source.strip() or stream.width < 1 or stream.height < 1:
            raise ValueError("Videoquelle und positive Bildgröße erforderlich")
        if stream.fps is not None and stream.fps <= 0:
            raise ValueError("FPS müssen positiv oder None sein")
        if not (0 <= roi.roi_left_up_x < roi.roi_right_down_x <= stream.width
                and 0 <= roi.roi_left_up_y < roi.roi_right_down_y <= stream.height):
            raise ValueError("ROI muss mit positiver Größe innerhalb des Bildes liegen")
        if (line.line_start_x, line.line_start_y) == (line.line_end_x, line.line_end_y):
            raise ValueError("Triggerlinie benötigt verschiedene Endpunkte")
        if line.threshold < 1:
            raise ValueError("Threshold muss positiv sein")
        mechanism = TriggerMechanism(line.mechanism)

        with self._tracker_lock:
            # Build replacements first. On failure the current objects stay valid.
            processing = FrameProcessing(
                (stream.height, stream.width),
                Rectangle(Point(roi.roi_left_up_x, roi.roi_left_up_y),
                          Point(roi.roi_right_down_x, roi.roi_right_down_y)),
            )
            size = (processing.roi.get_height(), processing.roi.get_width())
            reuse_model = (self.model is not None and
                           settings.current_model == self.settings.current_model and
                           size == (self.frame_processing.roi.get_height(), self.frame_processing.roi.get_width()))
            model = self.model if reuse_model else PrepareModel(
                settings.current_model.name, resolve_asset_path(settings.current_model.path))
            LOGGER.debug("Verarbeitung wird konfiguriert: model_id=%s tracker_id=%s roi_size=%s reuse_model=%s",
                         settings.current_model.id, settings.current_tracker.id, size, reuse_model)
            try:
                if not reuse_model:
                    if size == (640, 640):
                        model.imgsz = size
                    else:
                        model.export_model(size)
                session_id = str(uuid4())
                counter = VehicleCounter(
                    model=model.get_model(),
                    tracker=resolve_asset_path(settings.current_tracker.path),
                    show=False,
                    imgsz=model.imgsz,
                    verbose=False,
                    conf=0.5,
                    classes=[settings.current_model.detection_class],
                    trigger_line=Line(Point(line.line_start_x, line.line_start_y),
                                      Point(line.line_end_x, line.line_end_y)),
                    threshold=line.threshold,
                    mechanism=mechanism,
                    recording_dir=settings.photo_path,
                    recording_enable=settings.recording,
                    session_id=session_id,
                    on_vehicle_event=self.process_events.set_vehicle_events,
                    nms=False
                )
                counter.track_add_args["rect"] = False
            except Exception:
                LOGGER.exception("Verarbeitungskonfiguration fehlgeschlagen: model_id=%s tracker_id=%s",
                                 settings.current_model.id, settings.current_tracker.id)
                if not reuse_model:
                    self._cleanup_model(model)
                raise

            previous_model = self.model
            with self._tracking_condition:
                self.settings = settings
                self.model, self.frame_processing, self.vehicle_counter = model, processing, counter
                self.session_id = session_id
                self._generation += 1
                PERFORMANCE.reset(session_id, self._generation)
                self._tracking_frame = None
                self._tracking_condition.notify_all()
            with self._fps_lock:
                self._tracking_fps = self._tracking_fps_updated = self._last_frame_at = None
            if previous_model is not None and previous_model is not model:
                self._cleanup_model(previous_model)
            LOGGER.info("Verarbeitung konfiguriert: session_id=%s generation=%s model_id=%s tracker_id=%s width=%s height=%s fps=%s roi_size=%s recording=%s",
                        session_id, self._generation, settings.current_model.id, settings.current_tracker.id,
                        stream.width, stream.height, stream.fps, size, settings.recording)

    @staticmethod
    def _cleanup_model(model) -> None:
        try:
            model._cleanup_model()
        except OSError:
            LOGGER.exception("Modellexport konnte nicht entfernt werden: path=%s", model.updated_model)

    def get_tracking_fps(self) -> float | None:
        with self._fps_lock:
            if self._tracking_fps_updated is None or time.monotonic() - self._tracking_fps_updated > 5:
                return None
            return self._tracking_fps

    def get_status(self) -> dict[str, object]:
        with self._fps_lock:
            ready = self._last_frame_at is not None and time.monotonic() - self._last_frame_at < 5
        with self._tracking_condition:
            recording = self.settings.recording
        return {"ready": ready and not self._stop_event.is_set(),
                "recording_enabled": recording, "tracking_fps": self.get_tracking_fps()}

    def start(self) -> None:
        with self._lifecycle_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(target=self.run, name="video-capture", daemon=True)
            self._thread.start()
            LOGGER.info("Videoverarbeitung gestartet: session_id=%s", self.session_id)

    def stop(self) -> None:
        with self._lifecycle_lock:
            LOGGER.debug("Videoverarbeitung wird beendet: session_id=%s", self.session_id)
            self._stop_event.set()
            with self._tracking_condition:
                self._tracking_frame = None
                self._tracking_condition.notify_all()
            if self._thread is not None:
                self._thread.join(timeout=15)
                if self._thread.is_alive():
                    LOGGER.error("Videoverarbeitung nach 15 Sekunden noch aktiv: session_id=%s", self.session_id)
                    raise RuntimeError("Videostream oder Tracking blockiert beim Beenden")
                self._thread = None
            with self._fps_lock:
                self._last_frame_at = self._tracking_fps = self._tracking_fps_updated = None
            LOGGER.info("Videoverarbeitung beendet: session_id=%s", self.session_id)

    def _publish_capture(self, generation, frame) -> None:
        received_at = time.monotonic()
        with self._tracking_condition:
            if generation != self._generation or self._stop_event.is_set():
                return
            PERFORMANCE.capture(dropped=self._tracking_frame is not None)
            self._tracking_frame = (generation, frame, received_at)
            self._tracking_condition.notify_all()

    def _process_frame(self, generation, frame, received_at) -> bool:
        with self._tracker_lock:
            if generation != self._generation or self._stop_event.is_set():
                return False
            stream = self.settings.stream
            if frame.shape[:2] != (stream.height, stream.width):
                frame = cv2.resize(frame, (stream.width, stream.height))
            roi_start = self.frame_processing.roi.get_up_left()
            results = self.vehicle_counter(
                self.frame_processing.process(frame), original_frame=frame,
                roi_offset=(roi_start.x, roi_start.y),
            )
            encode_started = time.monotonic()
            success, encoded = cv2.imencode(".jpg", results.plot_im,
                                           [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality])
            PERFORMANCE.observe("jpeg_encode", (time.monotonic() - encode_started) * 1000)
            if success:
                self.process_events.on_frame(encoded.tobytes())
                with self._fps_lock:
                    self._last_frame_at = time.monotonic()
            else:
                LOGGER.warning("Frame konnte nicht als JPEG kodiert werden: generation=%s", generation)
            PERFORMANCE.observe("frame_age", (time.monotonic() - received_at) * 1000)
            PERFORMANCE.processed(len(self.vehicle_counter._pending_events))
            return True

    def run_tracking(self) -> None:
        generation_seen = None
        started = time.monotonic()
        processed = 0
        while not self._stop_event.is_set():
            with self._tracking_condition:
                self._tracking_condition.wait_for(
                    lambda: self._stop_event.is_set() or self._tracking_frame is not None, timeout=1.0
                )
                if self._stop_event.is_set():
                    break
                pending_frame = self._tracking_frame
                self._tracking_frame = None
            if pending_frame is None:
                with self._tracker_lock:
                    PERFORMANCE.log_if_due(PERFORMANCE_LOGGER)
                continue
            generation, frame, received_at = pending_frame
            if generation != generation_seen:
                generation_seen, started, processed = generation, time.monotonic(), 0
            try:
                if self._process_frame(generation, frame, received_at):
                    processed += 1
            except Exception:
                LOGGER.exception("Tracking eines Frames fehlgeschlagen: generation=%s", generation)
            now = time.monotonic()
            elapsed = now - started
            if elapsed >= 1:
                with self._tracker_lock:
                    if generation == self._generation:
                        tracking_fps = processed / elapsed
                        with self._fps_lock:
                            self._tracking_fps = tracking_fps
                            self._tracking_fps_updated = now
                started, processed = now, 0
            with self._tracker_lock:
                PERFORMANCE.log_if_due(PERFORMANCE_LOGGER)

    def _open_capture(self, stream):
        capture = cv2.VideoCapture(stream.source)
        try:
            if not capture.isOpened():
                raise RuntimeError("Videoquelle konnte nicht geöffnet werden")
            # Some stream backends ignore these properties. _process_frame also
            # resizes frames, and run() limits the rate at which they are read.
            for prop, value in ((cv2.CAP_PROP_FRAME_WIDTH, stream.width),
                                (cv2.CAP_PROP_FRAME_HEIGHT, stream.height),
                                (cv2.CAP_PROP_FPS, stream.fps)):
                if value is not None:
                    capture.set(prop, value)
            return capture
        except Exception:
            capture.release()
            raise

    def run(self) -> None:
        tracking = threading.Thread(target=self.run_tracking, name="object-tracking", daemon=True)
        tracking.start()
        try:
            while not self._stop_event.is_set():
                with self._tracking_condition:
                    generation, stream = self._generation, self.settings.stream.model_copy(deep=True)
                try:
                    LOGGER.debug("Videoverbindung wird geöffnet: generation=%s", generation)
                    self._capture = self._open_capture(stream)
                    LOGGER.info("Videoverbindung geöffnet: generation=%s width=%s height=%s fps=%s",
                                generation, stream.width, stream.height, stream.fps)
                    while not self._stop_event.is_set():
                        with self._tracking_condition:
                            if generation != self._generation:
                                break
                        started = time.monotonic()
                        success, frame = self._capture.read()
                        if not success:
                            if not self._stop_event.is_set() and generation == self._generation:
                                LOGGER.warning("Videostream liefert keine Frames: generation=%s retry_in_s=%s",
                                               generation, self.reconnect_delay)
                            break
                        self._publish_capture(generation, frame)
                        if stream.fps is not None:
                            with self._tracking_condition:
                                self._tracking_condition.wait_for(
                                    lambda: self._stop_event.is_set() or generation != self._generation,
                                    timeout=max(0, 1 / stream.fps - (time.monotonic() - started)),
                                )
                except Exception:
                    LOGGER.exception("Videoverbindung fehlgeschlagen: generation=%s retry_in_s=%s",
                                     generation, self.reconnect_delay)
                finally:
                    if self._capture is not None:
                        self._capture.release()
                        self._capture = None
                        LOGGER.debug("Videoverbindung geschlossen: generation=%s", generation)
                with self._tracking_condition:
                    self._tracking_condition.wait_for(
                        lambda: self._stop_event.is_set() or generation != self._generation,
                        timeout=self.reconnect_delay,
                    )
        finally:
            self._stop_event.set()
            with self._tracking_condition:
                self._tracking_frame = None
                self._tracking_condition.notify_all()
            tracking.join()
