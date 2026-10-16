from math import sqrt
from typing import Any, Callable
import logging
from time import monotonic
from logger.performance import PERFORMANCE
from datetime import datetime, timezone
from uuid import uuid4
from data_struct import VehicleEvent, VehiclePhoto
from pathlib import Path
from enum import Enum
from abc import abstractmethod

import cv2
from ultralytics.solutions.solutions import SolutionResults, BaseSolution
from ultralytics.utils.plotting import colors

from .custom_types import Point, Line
from .extended_solutions import ExtendedSolutionAnnotator
from logger.logger_config import LoggerType

LOGGER = logging.getLogger(LoggerType.PROCESSING.value)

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
                 on_vehicle_event: Callable[[VehicleEvent], None] | None = None,
                 session_id: str | None = None,
                 nms: bool = True,
                 **kwargs: Any
                 ) -> None:

        super().__init__(**kwargs)

        self.track_add_args.update({"nms": nms})
        self.trigger_line = trigger_line
        self.recording_dir = recording_dir
        self.recording_enabled = recording_enable
        self.on_vehicle_event = on_vehicle_event
        self.session_id = session_id or str(uuid4())
        self._pending_events: dict[int, VehicleEvent] = {}
        self.trigger_threshold = threshold

        self.vehicle_trigger = TriggerContext(self._set_trigger_mechanism(mechanism))
        self.obj_tracker: dict[int, Any] = {}
        LOGGER.debug("Fahrzeugzähler initialisiert: session_id=%s mechanism=%s threshold=%s recording=%s",
                     self.session_id, mechanism.name, threshold, recording_enable)

    def _queue_vehicle_event(self, track_id: int, vehicle_class: str, confidence: float, frame) -> None:
        if self.on_vehicle_event is None:
            return
        now = datetime.now(timezone.utc)
        detected_at = now.isoformat()
        photo = None
        if self.recording_enabled:
            try:
                directory = Path(self.recording_dir)
                directory.mkdir(parents=True, exist_ok=True)
                filename = directory / f"{now:%Y-%m-%d_%H-%M-%S_%f}_{track_id}_{uuid4().hex}.png"
                if cv2.imwrite(str(filename), frame):
                    photo = VehiclePhoto(id=0, path=str(filename), date=detected_at)
                    LOGGER.debug("Fahrzeugbild gespeichert: session_id=%s track_id=%s path=%s",
                                 self.session_id, track_id, filename)
                else:
                    LOGGER.error("Fahrzeugbild konnte nicht gespeichert werden: session_id=%s track_id=%s path=%s",
                                 self.session_id, track_id, filename)
            except (OSError, cv2.error):
                LOGGER.exception("Fahrzeugbild konnte nicht gespeichert werden: session_id=%s track_id=%s directory=%s",
                                 self.session_id, track_id, self.recording_dir)
        # IDs are assigned by ProcessService/DBMapper, not by the counter.
        self._pending_events[track_id] = VehicleEvent(
            id=0, detected_at=detected_at, session_id=self.session_id,
            track_id=track_id, vehicle_class=vehicle_class, confidence=confidence, photo=photo,
        )

        LOGGER.debug("Fahrzeugereignis vorgemerkt: session_id=%s track_id=%s vehicle_class=%s confidence=%.3f photo=%s pending=%s",
                     self.session_id, track_id, vehicle_class, confidence, photo is not None, len(self._pending_events))

    def _save_pending_events(self) -> None:
        for track_id, event in list(self._pending_events.items()):
            try:
                self.on_vehicle_event(event)
            except Exception:
                LOGGER.exception("Fahrzeugereignis konnte nicht gespeichert werden; erneuter Versuch beim nächsten Frame: session_id=%s track_id=%s pending=%s",
                                 self.session_id, track_id, len(self._pending_events))
            else:
                del self._pending_events[track_id]
                LOGGER.debug("Fahrzeugereignis übergeben: session_id=%s track_id=%s", self.session_id, track_id)

    def _set_trigger_mechanism(self, mechanism: TriggerMechanism) -> TriggerLine:
        if mechanism is TriggerMechanism.AREA:
            return TriggerArea(self.trigger_line, self.trigger_threshold)
        elif mechanism is TriggerMechanism.ORIENTATION:
            return TriggerOriantation(self.trigger_line)
        else:
            LOGGER.error("Unbekannter Triggermechanismus: mechanism=%s", mechanism)

    def forget_tracks(self, track_ids):
        super().forget_tracks(track_ids)
        for track_id in  track_ids:
            LOGGER.debug("Track entfernt: session_id=%s track_id=%s", self.session_id, track_id)
            self.obj_tracker.pop(int(track_id), None)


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

        extraction_started = monotonic()
        self.extract_tracks(im0)
        PERFORMANCE.observe("track_extract", (monotonic() - extraction_started) * 1000)
        PERFORMANCE.observe("inference", self.tracks.speed.get("inference"))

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
                LOGGER.debug("Neuer Track erkannt: session_id=%s track_id=%s vehicle_class=%s confidence=%.3f",
                             self.session_id, track_id, self.names[int(clss)], float(conf))
                self.obj_tracker[track_id] = {
                    "distance": self.vehicle_trigger.triggerline.get_distance_to_line(centroid),
                    "line_point": self.vehicle_trigger.triggerline.get_point_on_line(centroid),
                    "counter": False,
                }
                self.vehicle_trigger.check_position(centroid, self.obj_tracker[track_id])
            else:
                pre_counter = self.obj_tracker[track_id]["counter"]
                self.vehicle_trigger.check_position(centroid, self.obj_tracker[track_id])

                if self.obj_tracker[track_id]["counter"] and pre_counter is False:
                    LOGGER.debug("Zähllinie ausgelöst: session_id=%s track_id=%s vehicle_class=%s",
                                 self.session_id, track_id, self.names[int(clss)])
                    self._queue_vehicle_event(int(track_id), self.names[int(clss)], float(conf), im0)

            distance.append(self.obj_tracker[track_id]["distance"])
            annotator.box_label(
                box,
                color=colors(int(clss), True),
                label=self.adjust_box_label(clss, conf, track_id),
            )
            annotator.plot_distance_and_line(self.obj_tracker[track_id]["distance"], centroid, self.obj_tracker[track_id]["line_point"])

        self._save_pending_events()
        PERFORMANCE.pending(len(self._pending_events))
        plot_im = annotator.result()

        return SolutionResults(
            plot_im=plot_im,
            total_tracks=len(detections),
            distance=distance,
        )
