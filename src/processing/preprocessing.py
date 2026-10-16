import logging
from logger.logger_config import LoggerType
import cv2
from math import sqrt
from ultralytics import YOLO

from .custom_types import Rectangle

LOGGER = logging.getLogger(LoggerType.PROCESSING.value)


class FrameProcessing:
    def __init__(self, imgsz: tuple[int, int], roi: Rectangle):
        self.imgsz = imgsz
        self.set_roi(roi)

    def set_roi(self, roi: Rectangle) -> None:
        if self.imgsz[1] < roi.get_width() or self.imgsz[0] < roi.get_height():
            LOGGER.warning("ROI abgelehnt: image_size=%s roi_width=%s roi_height=%s",
                           self.imgsz, roi.get_width(), roi.get_height())
            raise AttributeError("roi is bigger than image size")

        self.roi = roi
        LOGGER.debug("ROI für Vorverarbeitung gesetzt: top_left=%s bottom_right=%s",
                     roi.get_up_left(), roi.get_bottom_right())

    def _crop(self, frame: cv2.typing.MatLike) -> cv2.typing.MatLike:
        return frame[
                self.roi.get_up_left().y:self.roi.get_bottom_right().y,
                self.roi.get_up_left().x:self.roi.get_bottom_right().x
            ].copy()

        #return frame[start[1]:end[1], start[0]:end[0]].copy()

    def process(self, frame) -> cv2.typing.MatLike:
        return self._crop(frame)


