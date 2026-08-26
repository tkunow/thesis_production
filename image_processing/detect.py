from typing import Any
from collections import deque
from datetime import datetime
from pathlib import Path
import logging

import cv2
from PIL import Image
from ultralytics import YOLO
from ultralytics.utils import plotting
from ultralytics.solutions.solutions import BaseSolution, SolutionResults, SolutionAnnotator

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


    def __init__(self, recording_dir: str | Path = "tracked", fps: float = 25.0, **kwargs: Any) -> None:
        # ``width`` and ``height`` used to be passed by the caller.  The frame
        # itself is the authoritative source, but accept them for compatibility.
        kwargs.pop("width", None)
        kwargs.pop("height", None)
        super().__init__(**kwargs)
        self.trk_frame_ids = {}
        self.trk_hist = {}
        self.max_hist = self.CFG["max_hist"]
        self.frame_count = 0
        self.locked_ids = set()
        self.rec_path = Path(recording_dir)
        self.rec_path.mkdir(parents=True, exist_ok=True)
        self.fps = fps if fps > 0 else 25.0
        self.video_writer: cv2.VideoWriter | None = None
        self.filename: Path | None = None

    def forget_tracks(self, track_ids):
        super().forget_tracks(track_ids)
        for track_id in track_ids:
            self.trk_hist.pop(track_id, None)
            self.trk_frame_ids.pop(track_id, None)
            self.locked_ids.discard(track_id)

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

    def stop_recording(self) -> None:
        """Finalize the current recording, if one is open."""
        if self.video_writer is not None:
            self.video_writer.release()
            self.video_writer = None

    def reset(self) -> None:
        self.stop_recording()
        self.trk_frame_ids.clear()
        self.trk_hist.clear()
        self.locked_ids.clear()
        self.frame_count = 0

    def process(self, im0) -> SolutionResults:
        """Process an input frame to track object

        Args:
            im0 (np.ndarray): Input image for processing with shape (H, W, C) in openCV BGR format.

        Returns:
            (SolutionResults): Contains processed image `plot_im` and `total_tracks` (number of tracked objects)
        """
        self.frame_count += 1

        self.extract_tracks(im0)

        annotator = SolutionAnnotator(im0, line_width=self.line_width)

        for box, track_id, cls, _ in zip(self.boxes, self.track_ids, self.clss, self.confs):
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

            label = f"{self.names[int(cls)]} ID {track_id}"
            annotator.box_label(box, label=label, color=plotting.colors(track_id, True))

        plot_im = annotator.result()

        if self.locked_ids:
            if self.video_writer is None:
                self.start_recording(plot_im)
            self.video_writer.write(plot_im)

        self.display_output(plot_im)

        return SolutionResults(plot_im=plot_im, total_tracks=len(self.track_ids))
