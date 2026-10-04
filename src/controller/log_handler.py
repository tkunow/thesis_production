from collections import deque
import asyncio
from datetime import datetime, timezone
import logging

class WebSocketLogHandler(logging.Handler):
    """Forwards log records to bounded asyncio queues without blocking worker threads."""

    def __init__(self, history_size: int = 100, queue_size: int = 200) -> None:
        super().__init__()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.history = deque(maxlen=history_size)
        self.subscribers: set[asyncio.Queue] = set()
        self.queue_size = queue_size

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def stop(self) -> None:
        self.loop = None
        self.subscribers.clear()

    def emit(self, record: logging.LogRecord) -> None:
        if self.loop is None or self.loop.is_closed():
            return
        level = "exception" if record.exc_info else record.levelname.lower()
        message = record.getMessage()
        if record.exc_info:
            traceback = logging.Formatter().formatException(record.exc_info)
            message = f"{message}\n{traceback}"
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": level,
            "logger": record.name,
            "message": message,
        }
        self.loop.call_soon_threadsafe(self._publish, payload)

    def _publish(self, payload: dict) -> None:
        self.history.append(payload)
        for queue in self.subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(payload)

    def subscribe(self) -> tuple[asyncio.Queue, list[dict]]:
        queue = asyncio.Queue(maxsize=self.queue_size)
        self.subscribers.add(queue)
        return queue, list(self.history)

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self.subscribers.discard(queue)

