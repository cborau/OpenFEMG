"""One asyncio loop per acquisition worker. Samples never queue Qt events."""

import asyncio
import logging
import threading
from collections import deque

from app.data.models import Sample

from .base import DataSource


class AcquisitionManager:
    def __init__(self):
        self.lock = threading.Lock()
        self.samples = deque(maxlen=25000)
        self.status = "Disconnected"
        self.thread = None
        self.loop = None
        self.task = None
        self.consumer = None

    def emit(self, sample: Sample) -> None:
        # Swapping the recorder under this same lock defines an exact cut-over.
        with self.lock:
            self.samples.append(sample)
            if self.consumer:
                self.consumer(sample)

    def start(self, source: DataSource):
        self.stop()
        self.samples.clear()
        ready = threading.Event()

        def worker():
            async def run():
                self.loop = asyncio.get_running_loop()
                self.task = asyncio.current_task()
                ready.set()
                await source.run(self.emit, lambda s: setattr(self, "status", s))

            try:
                asyncio.run(run())
            except asyncio.CancelledError:
                pass
            except Exception:
                logging.getLogger(__name__).exception("Acquisition worker failed")
                self.status = "Acquisition error (see log)"

        self.thread = threading.Thread(target=worker, daemon=True)
        self.thread.start()
        ready.wait(2)

    def stop(self):
        self.request_stop()
        if self.thread and self.thread.is_alive():
            self.thread.join(8)
            if self.thread.is_alive():
                raise RuntimeError("Acquisition worker did not stop")
        self.thread = self.loop = self.task = None
        self.status = "Disconnected"

    def request_stop(self):
        """Cancel discovery/notifications without waiting on the GUI thread."""
        if self.thread and self.thread.is_alive() and self.loop and self.task:
            try:
                self.loop.call_soon_threadsafe(self.task.cancel)
            except RuntimeError:
                pass

    def snapshot(self) -> list[Sample]:
        with self.lock:
            return list(self.samples)
