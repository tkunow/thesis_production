from controller.controller_gateway import ProcessingEvents
from controller.frame_store import FrameStore
from database.db_gateway import DBProcessingGateway

class ProcessService(ProcessingEvents):
    def __init__(self, database: DBProcessingGateway, frame_store: FrameStore) -> None:
        self._database = database
        self._frame_store = frame_store

    def set_vehicle_events(self, event: VehicleEvent) -> None:
        pass

    def on_frame(self, frame: bytes) -> None:
        pass
