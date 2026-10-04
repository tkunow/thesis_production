from abc import ABC, abstractmethod
from data_struct import Settings

class ProcessingController(ABC):
    
    @abstractmethod
    def apply_settings(self, settings: Settings) -> None:
        """ apply  settings for frame processing """

    # TODO: implement status check parameter like performance
    @abstractmethod
    def get_status(self) -> dict[str, object]:
        """ get status information """

    @abstractmethod
    def get_tracking_fps(self) -> float | None:
        """ Return fps for processing the frame """


    @abstractmethod
    def start(self) -> None:
        """ start frame processing """

    @abstractmethod
    def stop(self) -> None:
        """ stop frame processing """


