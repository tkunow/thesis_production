from math import hypot
from typing import Any, Callable
import logging
from datetime import datetime
from pathlib import Path
from abc import abstractmethod

import cv2
from ultralytics.solutions.solutions import SolutionResults, BaseSolution
from ultralytics.utils.plotting import colors

from custom_types import Point, Line
from extended_solutions import ExtendedSolutionAnnotator

LOGGER = logging.getLogger("image-processing")

class TriggerLine(Line):
    def __init__(self, start: Point, end: Point) -> None:
        super().__init__(start, end)

    def _distance_to_line(self, centroid: Point) -> float:
        """Return signed distance and perpendicular projection onto the trigger line.

        Positive values lie to the left of point1 -> point2; negative values
        lie to the right. The line is treated as infinite for this measurement.
        """
        start, end = self.point1, self.point2
        dx, dy = end.x - start.x, end.y - start.y
        signed_distance = (dx * (centroid.y - start.y) - dy * (centroid.x - start.x)) / hypot(dx, dy)
        return signed_distance

    def _closest_to_line(self, centroid: Point) -> Point:
        """
        Return the intersection of triggerline and the perpendicular line from a point to the triggerline

        Paramater:
            centroid (Point): start point of perpendicular line to triggerline
        """
        dx , dy = self.point2.x - self.point1.x, self.point2.y - self.point1.y
        fraction = ((centroid.x - self.point1.x) * dx + (centroid.y - self.point1.y) * dy) / (dx * dx + dy * dy)
        return Point(
            round(self.point1.x + fraction * dx),
            round(self.point1.y + fraction * dx)
        )

    @abstractmethod
    def trigger(self, centroid: Point) -> bool:
        pass

class TriggerArea(TriggerLine):
    def __init__(self, start: Point, end: Point, threshold:int) -> None:
        super().__init__(start, end)
        self.threshold = threshold

    def trigger(self, centroid: Point) -> bool:
        return True

class TriggerOriantation(TriggerLine):
    def __init__(self, start: Point, end: Point, threshold: int) -> None:
        super().__init__(start, end)
        self.threshold = threshold

    def trigger(self, centroid: Point) -> bool:
        s = (self.point1.x - centroid.x) * (self.point2.y - centroid.y) - (self.point2.x - centroid.x) * (self.point1.y - centroid.y)
        if s > 0:
            return True
        else: 
            return False

class VehicleCounter(BaseSolution):
    """ Count vehicle after passing a triggerline.

    This class extends BaseSolution to provide functionality for placing a digital trigger in form of the line and counting
    the objects that pass it in a video stream using YOLO object detection and tracking.

    Attributes:
    trigger_line (Line): trigger to count up.
    recording_enable (bool): enable recording of vehicle after passing the trigger.
    
    Methodes:
    process: Process the video frames and check if object cross the triggerline.
    """
    def __init__(self, trigger_line: Line,
                 recording_dir: str | Path,
                 recording_enable: bool = True,
                 threshold: int = 20,
                 on_vehicle_save: Callable[[int, str, float], int | None] | None = None,
                 on_vehicle_link: Callable[[int, int], int | None] | None = None,
                 on_vehicle_record: Callable[[str, str], int | None] | None = None,
                 **kwargs: Any
                 ) -> None:
        super().__init__(**kwargs)
        self.trigger_line = trigger_line
        self.recording_dir = recording_dir
        self.recording_enabled = recording_enable
        self.on_vehicle_link = on_vehicle_link
        self.on_vehicle_save = on_vehicle_save
        self.on_vehicle_record = on_vehicle_record
        self.trigger_threshold = threshold

        self.obj_tracker: dict[int, Any] = {}
        #dx = trigger_line.point2.x - trigger_line.point1.x
        #dy = trigger_line.point2.y - trigger_line.point1.y
        #if dx == 0 and dy == 0:
        #    raise ValueError("Trigger line endpoints must be different")

    def set_trigger_line(self, trigger_line: Line) -> None:
        self.trigger_line = trigger_line
        LOGGER.info("Änderung in Trigger gespeichert")

    def set_recording_state(self, enabled: bool | None = None) -> bool:
        new_state = not self.recording_enabled if enabled is None else enabled
        self.recording_enabled = new_state
        if self.recording_enabled:
            LOGGER.info("Fahrzeugaufnahme aktiviert")
        else:
            LOGGER.info("Fahrzeugaufnahme deaktiviert")
        return self.recording_enabled

    def forget_tracks(self, track_ids):
        super().forget_tracks(track_ids)
        for track_id in  track_ids:
            LOGGER.info("Entferne track %s", track_id)
            self.obj_tracker.pop(int(track_id), None)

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

    def _trigger_area(self) -> bool:
        return True

    def _trigger_section(self) -> bool:
        return True

    def process(self, im0, *, original_frame=None, roi_offset: tuple[int, int] = (0, 0)) -> SolutionResults:
        """ Process a video frame and check if the object crosses the triggerline.

        This methodes either extracts tracks from the input frames or gets pre computed tracks, annotates bounding boxes, and checks if the triggerline is crossed by any object.

        Args:
        im0: (np.ndarray): The input image from the frame to process.
        original_frame: Optional full frame used for drawing the annotations.
        roi_offset: Crop origin (x, y) in the original frame. The trigger line
            uses the same full-frame coordinates as the translated detections.

        Returns:
        (SolutionResults): Contains processed image `plot_im`, `total_tracks` (int) representing the total number of tracked objects, and `distance` (float) representing
        the distance between triggerline and objects in pixel.
        """

        self.extract_tracks(im0)

        annotator = ExtendedSolutionAnnotator(
            original_frame if original_frame is not None else im0,
            line_width=self.line_width,
        )
        #annotator = ExtendedSolutionAnnotator(im0.copy(), line_width=self.line_width)
        start, end = self.trigger_line.point1, self.trigger_line.point2

        detections = list(zip(self.boxes, self.track_ids, self.clss, self.confs))

        # TODO Draw line in annotator
        #cv2.line(annotator.im, (start.x, start.y), (end.x, end.y), (0, 255, 255), 2)

        distance = []
        for box, track_id, clss, conf in detections:
            offset_x, offset_y = roi_offset
            box = [
                float(box[0]) + offset_x, float(box[1]) + offset_y,
                float(box[2]) + offset_x, float(box[3]) + offset_y,
            ]

            #calculate centroids of boxes
            centroid = Point(int((box[0] + box[2]) // 2), int((box[1] + box[3]) // 2))

            # calculate distance from centroid to triggerline
            pixels_distance, line_point = self._distance_to_line(centroid)

            if track_id not in self.obj_tracker:
                LOGGER.info("Neues Fahrzeug erkannt %s", track_id)
                self.obj_tracker[track_id] = {
                    "distance": pixels_distance,
                    "counter": False,
                }
            else:
                if self.obj_tracker[track_id]["counter"]:
                    self.obj_tracker[track_id]["distance"] = pixels_distance
                else:
                    if abs(pixels_distance) <= self.trigger_threshold:
                        LOGGER.info("Fahrzeug %s ist nahe der Triggerlinie", track_id)

                        if self.on_vehicle_save:
                            event_vehicle_id = self.on_vehicle_save(track_id, self.names[int(clss)], float(conf))
                            if event_vehicle_id is None:
                                LOGGER.error("Fehler beim speichern von Fahrzeug %s", track_id)
                                continue

                            self.obj_tracker[track_id]["counter"] = True
                            if self.recording_enabled:
                                date = f"{datetime.now():%Y-%m-%d_%H-%M-%S_%f}"
                                filename = Path(self.recording_dir) / (f"{date}_{track_id}.png")
                                if cv2.imwrite(str(filename), im0):
                                    LOGGER.info("Fahrzeug aufgenommen: %s", filename)
                                    if self.on_vehicle_record:
                                        event_photo_id = self.on_vehicle_record(str(filename), date)
                                        if event_photo_id is None:
                                            LOGGER.error("Fehler beim anlegen des speicherpfades in Datenbank %s", filename)
                                        elif self.on_vehicle_link:
                                            self.on_vehicle_link(event_photo_id, event_vehicle_id)
                                else:
                                    LOGGER.error("Felhler Bild konnte nicht gespeichert werden unter: %s", filename)

                        else:
                            self.obj_tracker[track_id]["counter"] = True

                    self.obj_tracker[track_id]["distance"] = pixels_distance

            distance.append(pixels_distance)
            annotator.box_label(
                box,
                color=colors(int(clss), True),
                label=self.adjust_box_label(clss, conf, track_id),
            )
            annotator.plot_distance_and_line(pixels_distance, centroid, line_point)

        plot_im = annotator.result()

        return SolutionResults(
            plot_im=plot_im,
            total_tracks=len(detections),
            distance=distance,
        )
