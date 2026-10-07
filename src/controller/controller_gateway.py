from abc import ABC, abstractmethod
from typing import Callable, Any
import asyncio

from data_struct import *

class ProcessingEvents(ABC):
    """ Interface to expose setter for vehicle saving and frame distribution to processing unit """

    @abstractmethod
    def set_vehicle_events(self, event: VehicleEvent) -> None:
        """ Call when new vehcle is detected
    
            Args:
                event (VehicleEvent):
        """

    @abstractmethod
    def on_frame(self, frame: bytes) -> None:
        """ store frame
    
            Args: 
                frame (bytes):
        """

class TrackerGateway(ABC):
    """ Interface to tie together image processing and database for REST api """

    @abstractmethod
    def get_vehicles(self, pageSize: int = 0, startIndex: int = 0) -> list[VehicleEvent]:
        """ Return list of VehicleEvent

            Args:
                pageSize (int):
                startIndex (int):

            Return:
                VehicleEvent
        """

    @abstractmethod
    def get_vehicle_count(self) -> VehicleCount:
        """ Return VehicleCount element 
        
            Return:
                VehicleCount
        """

    @abstractmethod
    def get_specific_vehicles(self, vehicle_id: int) -> VehicleEvent | None:
        """ Return specific VehicleEvent 

            Args:
                vehicle_id (int):

            Return:
                VehicleEvent
        """

    @abstractmethod
    def get_settings(self) -> Settings:
        """ Return Settings """
    
    @abstractmethod
    def update_video_stream(self, config: Stream) -> Stream:
        """ Update video stream information

            Args:
                config (Stream):

            Return:
                Stream
        """

    @abstractmethod
    def update_triggerline(self, config: TriggerLine) -> TriggerLine:
        """ save and set triggerline """

    @abstractmethod
    def change_trigger_show(self, active: int) -> int:
        """ Change option to display triggerline

            Return:
                updated trigger display option
        """

    @abstractmethod
    def update_roi(self, config: RoiConfig) -> Roi:
        """ save and set roi """

    @abstractmethod
    def change_roi_show(self, active: int) -> int:
        """ Change option to display roi

            Return:
                updated roi display option
        """

    @abstractmethod
    def get_models(self) -> list[DetectionModel]:
        """ Return list of detection models """

    @abstractmethod
    def get_current_model(self) -> DetectionModel:
        """ Return currently used detection model """

    @abstractmethod
    def get_specific_model(self, model_id: int) -> DetectionModel | None:
        """ Return specific detection model """

    @abstractmethod
    def set_current_model(self, model_id) -> DetectionModel:
        """ Set new detection model in VehicleCounter and save it in Database 

            Args:
                model_id (int)

            Return:
                DetetionModel
        """

    @abstractmethod
    def get_tracker(self) -> list[GenericModel]:
        """ Return list of tracking models """

    @abstractmethod
    def get_current_tracker(self) -> GenericModel:
        """ Return currently used tracking model """

    @abstractmethod
    def get_specific_tracker(self, tracking_id: int) -> GenericModel | None:
        """ Return specific tracking model """

    @abstractmethod
    def set_current_tracker(self, tracker_id) -> GenericModel:
        """ Set new tracker model in VehicleCounter and save it in Database 

            Args:
                tracker_id (int)

            Return:
                GenericModel
        """

    @abstractmethod
    def get_tracking_fps(self) -> float | None:
        """ Return FPS from ProcessingController 
    
            Return:
                float
        """

    @abstractmethod
    def reset(self) -> None:
        """ Reset database and saved vehicles, backups, logs """

    @abstractmethod
    def get_backups(self) -> list[GenericItem]:
        """ Return list of backups """

    @abstractmethod
    def do_backup(self) -> None:
        """ make backup of current configuration """

    @abstractmethod
    def use_backup(self, backup_id: int) -> None:
        """ use backup """

    @abstractmethod
    def enable_recording(self, activate) -> int:
        """ change if counted vehicles should get saved """

    @abstractmethod
    def subscribe_to_log(self) -> tuple[asyncio.Queue, list[dict]]:
        """ Subscribe to log handler to receice messages """

    @abstractmethod
    def unsubscribe_from_log(self, queue: asyncio.Queue) -> None:
        """ unsubcribe from log handler """

    @abstractmethod
    async def next_frame(self, sequence: int) -> tuple[bytes, int]:
        """ Return next frame in Framestore """

    @abstractmethod
    def get_updated_frame(self) -> float | None:
        """ Return time the frame got uppdated """
