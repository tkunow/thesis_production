from math import hypot
from typing import Any
import logging

import cv2
from ultralytics.solutions.solutions import SolutionResults, BaseSolution
from ultralytics.utils.plotting import colors

from custom_types import Point, Line
from extended_solutions import ExtendedSolutionAnnotator

LOGGER = logging.getLogger("image-processing")

class VehicleCounter(BaseSolution):
    """ Count vehicle after passing a triggerline.

    This class extends BaseSolution to provide functionality for placing a digital trigger in form of the line and counting
    the objects that pass it in a video stream using YOLO object detection and tracking.

    Attributes:
    trigger_line (Line): trigger to count up.
    
    Methodes:
    process: Process the video frames and check if object cross the triggerline.
    """
    def __init__(self, trigger_line: Line, **kwargs) -> None:
        super().__init__(**kwargs)
        self.trigger_line = trigger_line
        #self.obj_tracker: dict[int, dict[str: float, str: bool]] = {}
        self.obj_tracker: dict[int, Any] = {}
        self.trigger_threshold = 10
        dx = trigger_line.point2.x - trigger_line.point1.x
        dy = trigger_line.point2.y - trigger_line.point1.y
        if dx == 0 and dy == 0:
            raise ValueError("Trigger line endpoints must be different")

    def _distance_to_line(self, centroid: Point) -> tuple[float, Point]:
        """Return signed distance and perpendicular projection onto the trigger line.

        Positive values lie to the left of point1 -> point2; negative values
        lie to the right. The line is treated as infinite for this measurement.
        """
        start, end = self.trigger_line.point1, self.trigger_line.point2
        dx, dy = end.x - start.x, end.y - start.y
        fraction = ((centroid.x - start.x) * dx + (centroid.y - start.y) * dy) / (dx * dx + dy * dy)
        projected_x = start.x + fraction * dx
        projected_y = start.y + fraction * dy
        signed_distance = (dx * (centroid.y - start.y) - dy * (centroid.x - start.x)) / hypot(dx, dy)
        return signed_distance, Point(round(projected_x), round(projected_y))

    def process(self, im0, ex_tracks: list[Any] | None = None) -> SolutionResults:
        """ Process a video frame and check if the object crosses the triggerline.

        This methodes either extracts tracks from the input frames or gets pre computed tracks, annotates bounding boxes, and checks if the triggerline is crossed by any object.

        Args:
        im0: (np.ndarray): The input image from the frame to process.
        ex_tracks (list[Any]): Pre computed tracks.

        Returns:
        (SolutionResults): Contains processed image `plot_im`, `total_tracks` (int) representing the total number of tracked objects, and `distance` (float) representing
        the distance between triggerline and objects in pixel.
        """

        distance = []
        if ex_tracks is None:
            self.extract_tracks(im0)
            detections = list(zip(self.boxes, self.track_ids, self.clss, self.confs))
        else:
            # BaseSolution.__call__ always reads the tracking profiler's `dt`
            # after process() returns. Since external tracks deliberately skip
            # extract_tracks(), initialize that measurement without inference.
            with self.profilers[0]:
                pass
            detections = list(ex_tracks)
            # Keep BaseSolution's result/logging attributes in sync without
            # invoking extract_tracks() (and therefore YOLO) a second time.
            self.boxes = [detection[0] for detection in detections]
            self.track_ids = [detection[1] for detection in detections]
            self.clss = [detection[2] for detection in detections]
            self.confs = [detection[3] for detection in detections]

        annotator = ExtendedSolutionAnnotator(im0.copy(), line_width=self.line_width)
        start, end = self.trigger_line.point1, self.trigger_line.point2
        cv2.line(annotator.im, (start.x, start.y), (end.x, end.y), (0, 255, 255), 2)
        for box, track_id, cls, conf in detections:
            annotator.box_label(
                box,
                color=colors(int(cls), True),
                label=self.adjust_box_label(cls, conf, track_id),
            )

            #calculate centroids of boxes
            centroid = Point(int((box[0] + box[2]) // 2), int((box[1] + box[3]) // 2))

            # calculate distance from centroid to triggerline
            pixels_distance, line_point = self._distance_to_line(centroid)

            if track_id not in self.obj_tracker:
                LOGGER.info("Neues Fahrzeug erkannt")
                self.obj_tracker[track_id] = {
                    "distance": pixels_distance,
                    "counter": False
                }
            else:
                if self.obj_tracker[track_id]["counter"]:
                    self.obj_tracker[track_id]["distance"] = pixels_distance
                else:
                    if self.obj_tracker[track_id]["distance"] <= self.trigger_threshold:
                        LOGGER.info("Fahrzeug hat trigger überschritten")
                        self.obj_tracker[track_id]["counter"] = True
                    self.obj_tracker[track_id]["distance"] = pixels_distance

            distance.append(pixels_distance)

            annotator.plot_distance_and_line(pixels_distance, centroid, line_point)

        plot_im = annotator.result()

        return SolutionResults(
            plot_im=plot_im,
            total_tracks=len(detections),
            distance=distance,
        )
