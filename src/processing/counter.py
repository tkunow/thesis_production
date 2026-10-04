from math import sqrt
from typing import Any, Callable
import logging
from datetime import datetime
from pathlib import Path
from enum import Enum
from abc import abstractmethod

import cv2
from ultralytics.solutions.solutions import SolutionResults, BaseSolution
from ultralytics.utils.plotting import colors

from custom_types import Point, Line
from extended_solutions import ExtendedSolutionAnnotator

LOGGER = logging.getLogger("image-processing")

class TriggerMechanism(Enum):
    ORIENTATION = 1
    AREA = 2

class TriggerLine(Line):
    """ An extended Line class for managing different trigger methodes

    This class provides core functionality for different trigger mechanism such as distance vehicle to triggerline 
    and nearest point on triggerline to vehicle. It serves as the foundation for implementing specific trigger mechanism.

    Attributes:
    start (Point): Defines the start of a line
    end (Point): Defines the end of a line

    Methodes:
        get_distance_to_line: Distance between vehicle and trigger
        get_point_on_line: Nearest point on triggerline to vehicle
        trigger: Trigger methode to be implemented by each subclass
    """
    def __init__(self, start: Point, end: Point) -> None:
        super().__init__(start, end)

    def get_distance_to_line(self, centroid: Point) -> float:
        """Calculate the distance between a vehicle and triggerline.

        Args:
            centroid (Point): Vehicle position in frame

        Return:
            (float): Distance in pixles vehicle and triggerline
        """
        point_on_line = self.get_point_on_line(centroid)
        return sqrt((point_on_line.x - centroid.x)**2 + (point_on_line.y - centroid.y)**2)

    def get_point_on_line(self, centroid: Point) -> Point:
        """Calculate the intersection of triggerline and the perpendicular line from vehicle to triggerline

        Args:
            centroid (Point): Vehicle position in frame

        Return:
            (Point): Nearest Point on triggerline and vehicle
        """
        dx , dy = self.point2.x - self.point1.x, self.point2.y - self.point1.y
        fraction = ((centroid.x - self.point1.x) * dx + (centroid.y - self.point1.y) * dy) / (dx * dx + dy * dy)
        return Point(
            round(self.point1.x + fraction * dx),
            round(self.point1.y + fraction * dy)
        )

    @abstractmethod
    def trigger(self, centroid: Point) -> bool:
        """Trigger methode should be implemented by each TriggerLine subclass"""
        pass

class TriggerArea(TriggerLine):
    """ A class to trigger if a vehicle is in a specific area

    This class extends the TriggerLine class and implements a vehicle trigger that check if a vehicle is in Area
    around the specified triggerline

    Attributes:
        line (Line): Registered triggerline
        threshold (int): Area around triggerline
    
    Methodes:
        trigger: returns True if vehicle in area
    """
    def __init__(self, line: Line, threshold: int) -> None:
        super().__init__(line.point1, line.point2)
        self.threshold = threshold

    def trigger(self, centroid: Point) -> bool:
        """Check if a vehicle is in an area around the triggerline

        Args:
            centroid (Point): Vehicle position in frame

        Return:
            (bool): True if in area else False
        """
        if self.get_distance_to_line(centroid) <= self.threshold:
            return True
        return False

class TriggerOriantation(TriggerLine):
    """ A class that checks if on which side of a triggerline a vehicle is

    This class extends the TriggerLine class and implements a vehicle trigger that check on which side of a triggerline a vehicle is.

    Attributes:
        line (Line): Registered triggerline
    
    Methodes:
        trigger: returns True if vehicle is "left" and False if "right" of the triggerline
    """
    def __init__(self, line: Line) -> None:
        super().__init__(line.point1, line.point2)

    def trigger(self, centroid: Point) -> bool:
        """Check on which side of triggerline a vehicle is

        Args:
            centroid (Point): Vehicle position in frame

        Return:
            (bool): True if vehicle is "left" and False if "right" of the triggerline
        """
        s = (self.point1.x - centroid.x) * (self.point2.y - centroid.y) - (self.point2.x - centroid.x) * (self.point1.y - centroid.y)
        if s > 0:
            return True
        return False

class TriggerContext():
    """ A class to trigger if a vehicle is in a specific area

    This class extends the TriggerLine class and implements a vehicle trigger that check if a vehicle is in Area
    around the specified triggerline

    Attributes:
        triggerline (triggerLine): currently set triggerline
    
    Methodes:
        trigger: Get / Set current trigger
        check_position: Use trigger on vehicle and triggerline
    """
    def __init__(self, triggerline: TriggerLine):
        self._triggerline = triggerline

    @property
    def triggerline(self) -> TriggerLine:
        return self._triggerline
    
    @triggerline.setter
    def triggerline(self, triggerline: TriggerLine) -> None:
        self._triggerline = triggerline

    def check_position(self, vehicle: Point, obj: dict) -> bool:
        """ Check trigger and update object_tracker

        Args:
            vehicle (Point): Vehicle position in frame
            obj (dict): Update trigger information

        Return:
            (bool): Trigger event
        """
        current = self._triggerline.trigger(vehicle)
        previous = obj.get("_previous_trigger")

        if obj["counter"] is False and previous is not None and current != previous:
            obj["counter"] = True

        obj["_previous_trigger"] = current
        obj["distance"] = self._triggerline.get_distance_to_line(vehicle)
        obj["line_point"] = self._triggerline.get_point_on_line(vehicle)
        return current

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
                 mechanism: TriggerMechanism = TriggerMechanism.ORIENTATION,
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

        self.vehicle_trigger = TriggerContext(self._set_trigger_mechanism(mechanism))
        self.obj_tracker: dict[int, Any] = {}

    def set_trigger_line(self, trigger_line: Line, threshold: int, mechanism: TriggerMechanism) -> None:
        self.trigger_line = trigger_line
        self.trigger_threshold = threshold
        self.vehicle_trigger.triggerline = self._set_trigger_mechanism(mechanism)
        LOGGER.info("Änderung in Trigger gespeichert")

    def _set_trigger_mechanism(self, mechanism: TriggerMechanism) -> TriggerLine:
        if mechanism is TriggerMechanism.AREA:
            return TriggerArea(self.trigger_line, self.trigger_threshold)
        elif mechanism is TriggerMechanism.ORIENTATION:
            return TriggerOriantation(self.trigger_line)
        else:
            LOGGER.error("Trigger konnte nicht getauscht werden, unbekannter Trigger")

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

    def set_trigger_mechanism(self, mechanism: TriggerMechanism) -> None:
        if mechanism is TriggerMechanism.AREA:
            self.vehicle_trigger.triggerline = TriggerArea(self.trigger_line, self.trigger_threshold)
        elif mechanism is TriggerMechanism.ORIENTATION:
            self.vehicle_trigger.triggerline = TriggerOriantation(self.trigger_line)
        else:
            LOGGER.error("Trigger konnte nicht getauscht werden, unbekannter Trigger")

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

            if track_id not in self.obj_tracker:
                LOGGER.info("Neues Fahrzeug erkannt %s", track_id)
                self.obj_tracker[track_id] = {
                    "distance": self.vehicle_trigger.triggerline.get_distance_to_line(centroid),
                    "line_point": self.vehicle_trigger.triggerline.get_point_on_line(centroid),
                    "counter": False,
                }
            else:
                pre_counter = self.obj_tracker[track_id]["counter"]
                self.vehicle_trigger.check_position(centroid, self.obj_tracker[track_id])

                if self.obj_tracker[track_id]["counter"] and pre_counter is False:
                    if self.on_vehicle_save:
                        event_vehicle_id = self.on_vehicle_save(track_id, self.names[int(clss)], float(conf))
                        if event_vehicle_id is None:
                            LOGGER.error("Fehler beim speichern von Fahrzeug %s", track_id)
                            continue
                        LOGGER.info("Fahrzeug %s gezählt", track_id)
                            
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

            distance.append(self.obj_tracker[track_id]["distance"])
            annotator.box_label(
                box,
                color=colors(int(clss), True),
                label=self.adjust_box_label(clss, conf, track_id),
            )
            annotator.plot_distance_and_line(self.obj_tracker[track_id]["distance"], centroid, self.obj_tracker[track_id]["line_point"])

        plot_im = annotator.result()

        return SolutionResults(
            plot_im=plot_im,
            total_tracks=len(detections),
            distance=distance,
        )
