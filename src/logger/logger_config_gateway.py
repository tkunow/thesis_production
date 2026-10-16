from abc import ABC, abstractmethod
import asyncio

class LoggerGateway(ABC):
    @abstractmethod
    def start(self) -> None:
        """ start all logging relevant services """

    @abstractmethod
    def stop(self) -> None:
        """ start all logging relevant services """

class StreamLoggerGateway(ABC):
    @abstractmethod
    def setLevel(self, level: str) -> None:
        """ Set level for logger

            Args:
                level (str):
        """

    @abstractmethod
    def subscribe(self) -> tuple[asyncio.Queue, list[dict]]:
        """ Subscribe to log handler to receice messages """

    @abstractmethod
    def unsubscribe(self, queue: asyncio.Queue) -> None:
        """ unsubcribe from log handler """
