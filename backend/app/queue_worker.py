import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import logging

logger = logging.getLogger("iot.archive_worker")


@dataclass
class ArchiveTask:
    """Deferred background job for telemetry archival & statistics rollup."""

    device_id: str
    event_id: str
    vibration_raw: int
    engine_state: str
    enqueued_at: datetime


class DeferredArchiveQueue:
    """Non-blocking asyncio queue separating real-time alerts from deferred archival."""

    def __init__(self, maxsize: int = 5000) -> None:
        self._queue: asyncio.Queue[ArchiveTask] = asyncio.Queue(maxsize=maxsize)
        self._worker_task: asyncio.Task | None = None
        self.processed_count: int = 0

    def start(self) -> None:
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

    def enqueue(self, device_id: str, event_id: str, vibration_raw: int, engine_state: str) -> bool:
        """Enqueue a non-critical archival job without blocking the HTTP response."""
        task = ArchiveTask(
            device_id=device_id,
            event_id=event_id,
            vibration_raw=vibration_raw,
            engine_state=engine_state,
            enqueued_at=datetime.now(timezone.utc),
        )
        try:
            self._queue.put_nowait(task)
            return True
        except asyncio.QueueFull:
            logger.warning("Archive queue full, dropping deferred job for %s", event_id)
            return False

    async def _run(self) -> None:
        while True:
            task = await self._queue.get()
            try:
                # Simulate lightweight asynchronous rollup / cold-storage export
                await asyncio.sleep(0)
                self.processed_count += 1
            finally:
                self._queue.task_done()

    @property
    def pending_count(self) -> int:
        return self._queue.qsize()


archive_queue = DeferredArchiveQueue()
