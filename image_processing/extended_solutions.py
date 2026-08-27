from __future__ import annotations
from typing import Any

from ultralytics.solutions.solutions import SolutionResults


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
