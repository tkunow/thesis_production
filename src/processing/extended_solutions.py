from __future__ import annotations
from typing import Any

import cv2
from ultralytics.solutions.solutions import SolutionResults, SolutionAnnotator

from .custom_types import Point, Line


class ExtendedSolutionResults(SolutionResults):
    """ Extend the SolutionResult class to pipe tracking information
        
        This class is designed to handle object and tracking information between the CarTracker
        and AutomaticDistance Calculation class.
        
        Attributes:
        extracted_tracks (list): Tensor of bounding boxes, track_ids, clss and confs
    """

    def __init__(self, extracted_tracks: list[Any], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.extracted_tracks = extracted_tracks

    def __str__(self) -> str:
        """Return result attributes without comparing tensors as booleans."""
        attrs = {
            key: value
            for key, value in self.__dict__.items()
            if key != "plot_im" and not self._is_empty_default(value)
        }
        return ", ".join(f"{key}={value}" for key, value in attrs.items())

    @staticmethod
    def _is_empty_default(value: Any) -> bool:
        """Match SolutionResults' default filtering using scalar-safe checks."""
        if value is None or value is False:
            return True
        if isinstance(value, dict) and not value:
            return True
        return isinstance(value, (int, float)) and value == 0

class ExtendedSolutionAnnotator(SolutionAnnotator):
    def plot_distance_and_line(
        self,
        pixels_distance: float,
        centroid: Point,
        line_point: Point,
        line_color: tuple[int, int, int] = (0,255,0),
        centroid_color: tuple[int, int, int] = (255,0,255),
        ):

        text = f"{pixels_distance:.1f} px"
        text_position = (centroid.x + 8, centroid.y - 8)
        cv2.putText(
            self.im,
            text,
            text_position,
            0,
            max(self.sf, 0.5),
            (255, 255, 255),
            self.tf,
            cv2.LINE_AA,
        )

        cv2.line(self.im, (centroid.x, centroid.y), (line_point.x, line_point.y), line_color, 3)
        cv2.circle(self.im, (centroid.x, centroid.y), 6, centroid_color, -1)
