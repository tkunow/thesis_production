import time
import asyncio

class FrameStore:
    def __init__(self) -> None:
        self.frame: bytes | None = None
        self.sequence = 0
        self.updated_at: float | None = None
        self.condition = asyncio.Condition()

    async def update(self, frame: bytes) -> None:
        async with self.condition:
            self.frame = frame
            self.sequence += 1
            self.updated_at = time.time()
            self.condition.notify_all()

    async def next_frame(self, sequence: int) -> tuple[bytes, int]:
        async with self.condition:
            await self.condition.wait_for(lambda: self.sequence > sequence)
            return self.frame or b"", self.sequence

