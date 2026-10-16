import logging
from pathlib import Path

from database.db_writer import EventWriter
from database.db_reader import EventReader
from database.db_gateway import DBFrontendGateway, DBProcessingGateway
from data_struct import *
from logger.logger_config import LoggerType

LOGGER = logging.getLogger(LoggerType.DATABASE.value)

class DBMapper(DBFrontendGateway, DBProcessingGateway):
    def __init__(self, path: str | Path) -> None:
        self.writer = EventWriter(path)
        self.reader = EventReader(path)

    def start(self) -> None:
        self.writer.start()

    def stop(self) -> None:
        self.writer.stop()

    def get_settings(self) -> Settings:
        return self.reader.get_settings()

    def get_vehicle_count(self) -> VehicleCount:
        return self.reader.get_vehicle_count()

    def get_vehicle_events(self, limit: int, index: int) -> list[VehicleEvent]:
        if limit == 0:
            return []
        if index < 0:
            LOGGER.debug("Fahrzeugabfrage mit ungültigem Offset: index=%s", index)
            return []
        return self.reader.get_vehicles(limit, index)

    def get_specific_vehicle_event(self, vehicle_id: int) -> VehicleEvent | None:
        if vehicle_id < 0:
            LOGGER.debug("Abfrage mit ungültiger ID: vehicle_id=%s", vehicle_id)
            return None
        return self.reader.get_specific_vehicles(vehicle_id)

    def get_backup(self) -> list[GenericItem]:
        return self.reader.get_backup()

    def get_models(self) -> list[DetectionModel]:
        return self.reader.get_models()

    def get_current_model(self) -> DetectionModel:
        return self.reader.get_current_model()

    def get_specific_model(self, model_id: int) -> DetectionModel | None:
        if model_id < 0:
            LOGGER.debug("Abfrage mit ungültiger ID: model_id=%s", model_id)
            return None
        return self.reader.get_specific_model(model_id)

    def get_trackers(self) -> list[GenericModel]:
        return self.reader.get_trackers()

    def get_current_tracker(self) -> GenericModel:
        return self.reader.get_current_tracker()

    def get_specific_tracker(self, tracker_id: int) -> GenericModel | None:
        if tracker_id < 0:
            LOGGER.debug("Abfrage mit ungültiger ID: tracker_id=%s", tracker_id)
            return None
        return self.reader.get_specific_tracker(tracker_id)

    def set_default(self) -> None:
        self.writer.reset()

    def set_stream_config(self, config: Stream) -> Stream:
        if (len(config.source)) < 1:
            raise ValueError("Es muss eine Videoquelle angebene sein")
        if config.height < 1:
            raise ValueError("Bildgröße darf nicht kleiner 1 sein")
        if config.width < 1:
            raise ValueError("Bildhöhe darf nicht kleiner 1 sein")

        return self.writer.save_stream_config(config)

    def set_triggerline(self, config: LineConfig) -> TriggerLine:
        if config.threshold < 1:
            raise ValueError("Threshold muss größer 0 sein")
        if config.mechanism < 1 or config.mechanism > 2:
            raise ValueError("trigger mechanism nicht vorhanden")
        if config.line_start_x == config.line_end_x and config.line_start_y == config.line_end_y:
            raise ValueError("Trigger Linie kann nicht gleichen Start und Endpunkt haben")

        return self.writer.save_triggerline(config)

    def set_trigger_show(self, active: int) -> None:
        self.writer.set_trigger_show(active)

    def set_roi(self, config: RoiConfig) -> Roi:
        # TODO: Check if Rectangle Area > (32x32) 1024
        return self.writer.save_roi(config)

    def set_roi_show(self, active: int) -> None:
        self.writer.set_roi_show(active)

    def set_model(self, model_id: int) -> DetectionModel:
        if model_id < 0:
            raise SyntaxError("model_id muss größer 0 sein")
        return self.writer.set_model(model_id)

    def set_tracker(self, tracker_id: int) -> GenericModel:
        if tracker_id < 0:
            raise SyntaxError("tracjer_id muss größer 0 sein")
        return self.writer.set_tracker(tracker_id)

    def set_loglevel(self, loglevel: int) -> None:
        # TODO: Loglevel definieren und checken
        self.writer.set_loglevel(loglevel)

    def set_recording_setting(self, activate: int) -> None:
        self.writer.set_recording_setting(activate)

    def save_vehicle_event(
        self, 
        session_id: str,
        track_id: int,
        vehicle_class: str,
        confidence: float,
        detected_at: str | None = None
    ) -> int:
        return self.writer.record_vehicle(
            session_id, 
            track_id,
            vehicle_class,
            confidence,
            detected_at
        )

    def record_photo(self, photo_path: str, date: str) -> int:
        return self.writer.record_photo(photo_path, date)

    def link_vehicle_to_photo(self, photo_id: int, vehicle_event_id: int) -> None:
        self.writer.link_vehicle_to_photo(photo_id, vehicle_event_id)
