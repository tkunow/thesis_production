from abc import ABC, abstractmethod
from data_struct import *

class DBSharedGateway(ABC):
    @abstractmethod
    def get_settings(self) -> Settings:
        """
            Returns a dictonay of the program settings

            Return:
                dict[
                    backup_path (str),
                    photo_path (str),
                    loglevel (int),
                    trigger_active (int),
                    roi_active (int),
                    stream (dict[
                        id (int),
                        source (str),
                        fps (int | None),
                        width (int),
                        height (int)
                    ]),
                    current_model (dict[
                        id (int),
                        name (str),
                        path (str),
                    ]),
                    current_tracker (dict[
                        id (int),
                        name (str),
                        path (str),
                    ]),
                    trigger (dict[
                        id (int),
                        line_start_x (int),
                        line_start_y (int),
                        line_end_x (int),
                        line_end_y (int),
                        threshold (int),
                        mechanism (int),
                    ]),
                    roi (dict[
                        int (int),
                        roi_left_up_x (int),
                        roi_left_up_y (int),
                        roi_right_down_x (int),
                        roi_right_down_y (int),
                    ])
                ]
        """

class DBFrontendGateway(DBSharedGateway):
    @abstractmethod
    def get_vehicle_count(self) -> VehicleCount:
        """ Returns a dictonary of counted vehicles
            between different time periods

            Return:
                dict[today (int), week (int), total (int)]
        """

    @abstractmethod
    def get_vehicle_events(self, limit: int, index: int) -> list[VehicleEvent]:
        """ Returns a list of dictonaries of counted vehicles
            
            Args:
                limit (int): limit the return of items
                index (int): return items at index

            Return:
                list[dict[id (int), detected_at (str), vehicle_class (str), confidence (float), path (str)]]
        """

    @abstractmethod
    def get_specific_vehicle_event(self, vehicle_id: int) -> VehicleEvent | None:
        """ Returns a dictonary of a counted vehicle
            
            Args:
                vehicle_id (int): reference id for return item

            Return:
                dict[id (int), detected_at (str), vehicle_class (str), confidence (float), path (str)] | None
        """

    @abstractmethod
    def get_backup(self) -> list[GenericItem]:
        """ Return a list of dictonaries of backups

            Return:
                list[dict[id (int), date (str), path (str)]]
        """

    @abstractmethod
    def get_models(self) -> list[GenericModel]:
        """ Return list of dictionay of all usable detection models

            Return:
                list[dict[id (int),name (str), path (str)]]
        """

    @abstractmethod
    def get_current_model(self) -> GenericModel:
        """ Return dictionay of current used detection model

            Return:
                dict[id (int),name (str), path (str)]
        """

    @abstractmethod
    def get_specific_model(self, model_id: int) -> GenericModel | None:
        """ Return dictionay of a specific detection model

            Args
                model_id (int): reference id for return item

            Return:
                dict[id (int),name (str), path (str)] | None
        """

    @abstractmethod
    def get_trackers(self) -> list[GenericModel]:
        """ Return list of dictionay of all usable tracking models

            Return:
                list[dict[id (int),name (str), path (str)]]
        """

    @abstractmethod
    def get_current_tracker(self) -> GenericModel:
        """ Return dictionay of current used tracking model

            Return:
                dict[id (int),name (str), path (str)]
        """

    @abstractmethod
    def get_specific_tracker(self, tracker_id: int) -> GenericModel | None:
        """ Return dictionay of a specific tracking model

            Args
                tracking_id (int): reference id for return item

            Return:
                dict[id (int),name (str), path (str)] | None
        """
    
    @abstractmethod
    def set_default(self) -> None:
        """ Drop all database table and rebuild them with their default values """

    @abstractmethod
    def set_stream_config(self, config: Stream) -> Stream:
        """ Set new configuration for videostream
    
            Args:
                config (dict[id (int), source (str), fps (int | None), width (int), height (int)])

            Return:
                (dict[id (int), source (str), fps (int | None), width (int), height (int)])
        """

    @abstractmethod
    def set_triggerline(self, config: LineConfig) -> TriggerLine:
        """ Set new configuration for triggerline

            Args:
                config (dict[
                    line_start_x (int),
                    line_start_y (int),
                    line_end_x (int),
                    line_end_y (int),
                    threshold (int),
                    mechanism (int)
                ])

            Return:
                (dict[
                    id (int),
                    line_start_x (int),
                    line_start_y (int),
                    line_end_x (int),
                    line_end_y (int),
                    threshold (int),
                    mechanism (int)
                ])
        """

    @abstractmethod
    def set_trigger_show(self, active: int) -> None:
        """ Set option to show triggerline

            Args:
                active (int): toggle to show in frontend
        """

    @abstractmethod
    def set_roi(self, config: RoiConfig) -> Roi:
        """ Set new configuration for roi

            Args:
                config (dict[
                    roi_left_up_x (int),
                    roi_left_up_y (int),
                    roi_right_down_x (int),
                    roi_right_down_y (int)
                ])

            Return:
                (dict[
                    id (int),
                    roi_left_up_x (int),
                    roi_left_up_y (int),
                    roi_right_down_x (int),
                    roi_right_down_y (int)
                ])
        """

    @abstractmethod
    def set_roi_show(self, active: int) -> None:
        """ Set option to show roi

            Args:
                active (int): toggle to show in frontend
        """

    @abstractmethod
    def set_model(self, model_id: int) -> GenericModel:
        """
        """

    @abstractmethod
    def set_tracker(self, tracker_id: int) -> GenericModel:
        """
        """

    @abstractmethod
    def set_loglevel(self, loglevel: int) -> None:
        """
        """

    @abstractmethod
    def set_recording_setting(self, activate: int) -> None:
        """
        """

class DBProcessingGateway(DBSharedGateway):
    # TODO: link vehicle and photo in DBMapper and only provide the save_vehicle_event() methode for VehicleCounting()
    @abstractmethod
    def save_vehicle_event(
        self, 
        session_id: str,
        track_id: int,
        vehicle_class: str,
        confidence: float | None = None,
        detected_at: str | None = None
    ) -> int:
        """ Save counting event data
            
            Args:
                session_id (str):
                track_id (int):
                vehicle_class (str):
                confidence (float | None):
                detected_at (str | None):

            Return:
                Primary Key (int)
        """

    @abstractmethod
    def record_photo(self, photo_path: str, date: str) -> int:
        """ Save photo path to of counting event

            Args:
                photo_path (str):
                date (str):

            Return
                Primary Key (int)
        """

    @abstractmethod
    def link_vehicle_to_photo(self, photo_id: int, vehicle_event_id: int) -> None:
        """ link counting event to photo path
        
            Args:
                photo_id (int):
                vehicle_id (int):
        """
