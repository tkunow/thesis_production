import math
from typing import Any
import logging

import cv2
from ultralytics import solutions
from ultralytics.solutions.solutions import SolutionAnnotator, SolutionResults
from ultralytics.utils.plotting import colors
import numpy as np


LOGGER = logging.getLogger("image-processing")
VIDEO = "hickvision_process.mp4"
URL = "rtsp://rstpUser:1B9p27HXwgAH1H@192.168.1.64:554/Streaming/channels/102"


class AutomaticDistanceCalculation(solutions.DistanceCalculation):
    """Calculate pixel distance
    
    This class extends DistanceCalculation to automaticly select two objects with the highest confidence score and calculate
    the distance between them in a video stream using YOLO object detection and tracking

    Attributes:
    selected_boxes (dict[int, Any]): Dictonary to store selected bounding boxes keyed by track ID.
    centroids (list[list[int]]): List to store centroids of selected bounding boxes.

    Methodes:
    process: Process video frames and calculate the distance between selected objects.
    """

    def __init__(self, distance_mode: str = "closest", **kwargs) -> None:
        super().__init__(**kwargs)
        if distance_mode not in {"centroid", "closest"}:
            raise ValueError("distance_mode must be 'centroid' or 'closest'")
        self.distance_mode = distance_mode

    @staticmethod
    def distance_points(box_a, box_b):
        """Return the two points used for the distance measurement."""
        if box_a[2] < box_b[0]:
            ax, bx = box_a[2], box_b[0]
        elif box_b[2] < box_a[0]:
            ax, bx = box_a[0], box_b[2]
        else:  # The boxes overlap horizontally.
            ax = bx = (max(box_a[0], box_b[0]) + min(box_a[2], box_b[2])) / 2

        if box_a[3] < box_b[1]:
            ay, by = box_a[3], box_b[1]
        elif box_b[3] < box_a[1]:
            ay, by = box_a[1], box_b[3]
        else:  # The boxes overlap vertically.
            ay = by = (max(box_a[1], box_b[1]) + min(box_a[3], box_b[3])) / 2

        return [[int(ax), int(ay)], [int(bx), int(by)]]

    def process(self, im0, ex_tracks: list[Any] | None = None, conversion: float | None = None) -> SolutionResults:
        """Calculate the distance using existing tracks when supplied."""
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

        annotator = SolutionAnnotator(im0, line_width=self.line_width)
        for box, track_id, cls, conf in detections:
            annotator.box_label(
                box,
                color=colors(int(cls), True),
                label=self.adjust_box_label(cls, conf, track_id),
            )

        # If more than two objects are present, measure the two most confident.
        selected = sorted(
            detections,
            key=lambda detection: float(detection[3]),
            reverse=True,
        )[:2]
        pixels_distance = 0.0

        if len(selected) == 2:
            boxes = [box for box, _, _, _ in selected]
            if self.distance_mode == "centroid":
                points = [
                    [int((box[0] + box[2]) / 2), int((box[1] + box[3]) / 2)]
                    for box in boxes
                ]
            else:
                points = self.distance_points(*boxes)

            pixels_distance = math.dist(points[0], points[1])
            LOGGER.info(f"Pixeldistanz zwischen {selected[0][1]}, {selected[1][1]} = {pixels_distance}")

            meter_distance = None
            if conversion is not None:
                meter_distance = pixels_distance * conversion
            LOGGER.info(f"Distanz Meter zwischen {selected[0][1]}, {selected[1][1]} = {meter_distance}")
            annotator.plot_distance_and_line(pixels_distance, points)

        selected_track_ids = tuple(int(item[1]) for item in selected)
        plot_im = annotator.result()
        self.display_output(plot_im)

        meter_distance = None
        if conversion is not None:
            meter_distance = pixels_distance * conversion

        result = SolutionResults(
            plot_im=plot_im,
            pixels_distance=pixels_distance,
            meter_distance= meter_distance,
            total_tracks=len(detections),
        )
        result.selected_track_ids = selected_track_ids
        return result
