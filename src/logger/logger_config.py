import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from enum import Enum
import asyncio

from logger.logger_config_gateway import LoggerGateway, StreamLoggerGateway
from logger.log_stream_handler import LogStreamHandler
from logger.performance import PerformanceCsvHandler, PerformanceCsvFormatter

class LoggerType(Enum):
    PROCESSING = "processing"
    ENDPOINT = "endpoint"
    DATABASE = "database"
    PERFORMANCE = "performance"

class SuppressNoTracksFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not (
            record.name == "ultralytics"
            and record.levelno == logging.WARNING
            and record.module == "solutions"
            and record.funcName == "extract_tracks"
            and record.getMessage() == "No tracks found."
        )

class LoggerNamesFilter(logging.Filter):
    def __init__(self, *names: str) -> None:
        super().__init__()
        self.names = names

    def filter(self, record: logging.LogRecord) -> bool:
        return any(
            record.name == name or record.name.startswith(name + ".")
            for name in self.names
        )
class LoggerConfig(LoggerGateway, StreamLoggerGateway):
    def __init__(self, log_dir: Path, level: str = "INFO") -> None:
        self._log_dir = log_dir
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._level = level

        self._file_format = logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s"
        )
        self._console_format ="%(asctime)s %(levelname)s [%(name)s] %(message)s"
        self._ultralytics_filter = SuppressNoTracksFilter()
        self._handlers = []
        self._init_file_logger()
        self._root = logging.getLogger()
        self._stream_handler = LogStreamHandler()

    def _init_file_logger(self) -> None:
        destination = {
            LoggerType.PROCESSING: "processing.log",
            LoggerType.ENDPOINT: "endpoint.log",
            LoggerType.DATABASE: "database.log",
            LoggerType.PERFORMANCE: "performance.csv"
        }

        try:
            for logger_name, filename in destination.items():
                handler_type = PerformanceCsvHandler if logger_name == LoggerType.PERFORMANCE else RotatingFileHandler
                handler = handler_type(
                    self._log_dir / filename,
                    maxBytes=10 * 1024 * 1024,
                    backupCount=5,
                    encoding="utf-8"
                )
                self._handlers.append(handler)
                handler.setLevel(self._level)
                handler.setFormatter(self._file_format)

                if logger_name == LoggerType.PERFORMANCE:
                    handler.setFormatter(PerformanceCsvFormatter())
                    handler.addFilter(logging.Filter(logger_name.value))
                    handler.addFilter(lambda record: hasattr(record, "performance"))
                elif logger_name == LoggerType.ENDPOINT:
                    handler.setFormatter(logging.Formatter(
                        "%(asctime)s %(levelname)s [%(name)s] %(message)s"
                    ))
                    handler.addFilter(LoggerNamesFilter(LoggerType.ENDPOINT.value, "uvicorn", "fastapi"))
                elif logger_name == LoggerType.PROCESSING:
                    handler.setFormatter(logging.Formatter(
                        "%(asctime)s %(levelname)s [%(name)s] %(message)s"
                    ))
                    handler.addFilter(LoggerNamesFilter(
                        LoggerType.PROCESSING.value, "ultralytics"
                    ))
                else:
                    handler.addFilter(logging.Filter(logger_name.value))
        except Exception:
            for handler in self._handlers:
                handler.close()
            raise

    def _configure_endpoint_logger(self) -> None:
        """ remove uvicorn and fastapi loghandler to later ad them as filters to custom log handler """
        for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"):
            logger = logging.getLogger(name)

            for handler in logger.handlers[:]:
                logger.removeHandler(handler)

            logger.propagate =True
            logger.setLevel(logging.NOTSET)

    def configure_ultralytics_logging(self) -> None:
        """Configure after Ultralytics initializes its logger, before model loading."""
        from ultralytics.utils import LOGGER as ultralytics_logger

        for handler in ultralytics_logger.handlers[:]:
            ultralytics_logger.removeHandler(handler)
        ultralytics_logger.addFilter(self._ultralytics_filter)
        ultralytics_logger.propagate = True
        ultralytics_logger.setLevel(logging.NOTSET)

    def start(self) -> None:
        """Start file and console logging before the server creates its event loop."""
        logging.basicConfig(level=self._level, format=self._console_format)
        self._root.setLevel(self._level)

        # Add log handler for file
        for handler in self._handlers:
            self._root.addHandler(handler)

        self._configure_endpoint_logger()

    def start_stream(self, loop: asyncio.AbstractEventLoop) -> None:
        """Attach the live log stream to the application's running event loop."""
        self._stream_handler.start(loop)
        self._root.addHandler(self._stream_handler)

    def stop_stream(self) -> None:
        """Detach live subscribers while leaving file logging active."""
        self._root.removeHandler(self._stream_handler)
        self._stream_handler.stop()

    def stop(self) -> None:
        self.stop_stream()
        self._stream_handler.close()

        # Remove log handler for file
        for handler in self._handlers:
            self._root.removeHandler(handler)
            handler.close()
        self._handlers.clear()

    def subscribe(self) -> tuple[asyncio.Queue, list[dict]]:
        return self._stream_handler.subscribe()

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._stream_handler.unsubscribe(queue)

    def setLevel(self, level: str) -> None:
        self._level = level

        self._root.setLevel(self._level)
        self._stream_handler.setLevel(level)
        for handler in self._handlers:
            handler.setLevel(level)
