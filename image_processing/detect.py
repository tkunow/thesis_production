from typing import Any, Callable
from collections import deque
from datetime import datetime
from pathlib import Path
import logging
from time import perf_counter

import cv2
from PIL import Image
from ultralytics import YOLO
from ultralytics.utils import plotting
from ultralytics.solutions.solutions import BaseSolution, SolutionResults, SolutionAnnotator

from extended_solutions import ExtendedSolutionResults

LOGGER = logging.getLogger("image-processing")

class CarTracker(BaseSolution):
    """A class to track cars and record them in a real-time video stream.

    Attributes:
        trk_frame_ids (dict): Mas track IDs to their first frame index
        trk_hist (dict): Maps track IDs to deque of position history
        max_hist (int): Required frame history before recording
        frame_count (int): Global frame counter for tracking temporal information
        locked_ids (set): Track IDs who have entered the video stream
        rec_path (Path): save location
    """


    def __init__(self, recording_dir: str | Path = "tracked", fps: float = 25.0,
                 min_track_observations: int = 1,
                 on_vehicle_counted: Callable[[int, str, float], int | None] | None = None,
                 on_video_started: Callable[[str], int | None] | None = None,
                 on_video_finished: Callable[[int], None] | None = None,
                 on_vehicle_linked: Callable[[int, int], None] | None = None,
                 **kwargs: Any) -> None:
        # ``width`` and ``height`` used to be passed by the caller.  The frame
        # itself is the authoritative source, but accept them for compatibility.
        kwargs.pop("width", None)
        kwargs.pop("height", None)
        super().__init__(**kwargs)
        self.trk_frame_ids = {}
        self.trk_hist = {}
        # Tracking is deliberately executed at only 2-5 FPS. The Ultralytics
        # default of five observations can therefore require several seconds
        # and short-lived tracks would never produce an event.
        self.max_hist = max(1, int(min_track_observations))
        self.frame_count = 0
        self.locked_ids = set()
        self.rec_path = Path(recording_dir)
        self.rec_path.mkdir(parents=True, exist_ok=True)
        self.fps = fps if fps > 0 else 25.0
        self.video_writer: cv2.VideoWriter | None = None
        self.filename: Path | None = None
        self.video_id: int | None = None
        self.vehicle_event_ids: dict[int, int] = {}
        self.on_vehicle_counted = on_vehicle_counted
        self.on_video_started = on_video_started
        self.on_video_finished = on_video_finished
        self.on_vehicle_linked = on_vehicle_linked

    def forget_tracks(self, track_ids):
        super().forget_tracks(track_ids)
        for track_id in track_ids:
            self.trk_hist.pop(track_id, None)
            self.trk_frame_ids.pop(track_id, None)
            self.locked_ids.discard(track_id)
            self.vehicle_event_ids.pop(int(track_id), None)

        # A recording is shared by all qualified tracks, so close it only after
        # the tracker has retired the final qualified ID.
        if not self.locked_ids:
            self.reset()

    def start_recording(self, frame) -> None:
        """Open a new MP4 file for the current group of tracked objects."""
        LOGGER.info("Fahrzeug in Bild, starte Aufnahme")
        height, width = frame.shape[:2]
        self.filename = self.rec_path / f"objects_{datetime.now():%Y-%m-%d_%H-%M-%S_%f}.mp4"
        self.video_writer = cv2.VideoWriter(
            str(self.filename),
            cv2.VideoWriter_fourcc(*"mp4v"),
            self.fps,
            (width, height),
        )
        if not self.video_writer.isOpened():
            self.video_writer.release()
            self.video_writer = None
            raise RuntimeError(f"Could not open recording file: {self.filename}")
        if self.on_video_started:
            self.video_id = self.on_video_started(str(self.filename))
            if self.video_id is not None and self.on_vehicle_linked:
                for event_id in self.vehicle_event_ids.values():
                    self.on_vehicle_linked(self.video_id, event_id)

    def stop_recording(self) -> None:
        """Finalize the current recording, if one is open."""
        if self.video_writer is not None:
            self.video_writer.release()
            self.video_writer = None
        if self.video_id is not None and self.on_video_finished:
            self.on_video_finished(self.video_id)
        self.video_id = None

    def reset(self) -> None:
        self.stop_recording()
        self.trk_frame_ids.clear()
        self.trk_hist.clear()
        self.locked_ids.clear()
        self.vehicle_event_ids.clear()
        self.frame_count = 0

    def process(self, im0) -> ExtendedSolutionResults:
        """Process an input frame to track object

        Args:
            im0 (np.ndarray): Input image for processing with shape (H, W, C) in openCV BGR format.

        Returns:
            (SolutionResults): Contains processed image `plot_im` and `total_tracks` (number of tracked objects)
        """
        self.frame_count += 1

        track_t0 = perf_counter()
        self.extract_tracks(im0)
        track_t1 = perf_counter()

        annotator = SolutionAnnotator(im0, line_width=self.line_width)
        track_t2 = perf_counter()

        detection = list(zip(self.boxes, self.track_ids, self.clss, self.confs))

        for box, track_id, cls, confidence in detection:
            track_id = int(track_id)
            self.store_tracking_history(track_id, box)

            if track_id not in self.trk_hist:   # Initialize history if new track is found
                self.trk_hist[track_id] = deque(maxlen=self.max_hist)
                self.trk_frame_ids[track_id] = self.frame_count

            if track_id not in self.locked_ids: # Update history until car is more in video stream
                trk_hist = self.trk_hist[track_id]
                trk_hist.append(self.track_line[-1])

                if len(trk_hist) == self.max_hist:
                    self.locked_ids.add(track_id)
                    self.trk_hist.pop(track_id, None)
                    self.trk_frame_ids.pop(track_id, None)
                    vehicle_class = self.names[int(cls)]
                    if self.on_vehicle_counted and vehicle_class in {"car", "van", "truck", "bus"}:
                        LOGGER.info(
                            "Fahrzeug-Track bestätigt: %s, Track-ID %d, Beobachtungen %d",
                            vehicle_class, track_id, self.max_hist,
                        )
                        event_id = self.on_vehicle_counted(track_id, vehicle_class, float(confidence))
                        if event_id is not None:
                            self.vehicle_event_ids[track_id] = event_id
                            if self.video_id is not None and self.on_vehicle_linked:
                                self.on_vehicle_linked(self.video_id, event_id)
                    else:
                        LOGGER.debug("Track-ID %d mit Klasse %s wird nicht gezählt", track_id, vehicle_class)

            label = f"{self.names[int(cls)]} ID {track_id}"
            annotator.box_label(box, label=label, color=plotting.colors(track_id, True))

        plot_im = annotator.result()
        track_t3 = perf_counter()

        if self.locked_ids:
            if self.video_writer is None:
                self.start_recording(plot_im)
            self.video_writer.write(plot_im)

        track_t4 = perf_counter()
        self.display_output(plot_im)

        #LOGGER.info(f"inference + tracking ={(track_t1-track_t0)*1000:.1f} ms")
        #LOGGER.info(f"init SolutionAnnotator={(track_t2-track_t1)*1000:.1f} ms")
        #LOGGER.info(f"determine track history={(track_t3-track_t2)*1000:.1f} ms")
        #LOGGER.info(f"encode for recording={(track_t4-track_t3)*1000:.1f} ms")
        

        return ExtendedSolutionResults(
            extracted_tracks=detection,
            plot_im=plot_im,
            total_tracks=len(self.track_ids),
        )
