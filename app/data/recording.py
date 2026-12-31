"""One asynchronous writer per session. Producers never wait for disk I/O."""

import csv
import logging
import queue
import threading
import time

from .session_files import EMG_HEADER, FACE_HEADER, FaceSummary, emg_row, face_row


class Recorder:
    def __init__(self, path, *, face=False):
        self.origin = time.perf_counter()
        self.queue = queue.Queue(maxsize=100000)
        self.count = 0
        self.error = None
        self.summary = FaceSummary() if face else None
        self._encode = face_row if face else emg_row
        # Fail synchronously on creation, then transfer ownership to the worker.
        self.file = open(path, "x", newline="", encoding="utf-8")  # noqa: SIM115
        try:
            self.writer = csv.writer(self.file)
            self.writer.writerow(FACE_HEADER if face else EMG_HEADER)
            self.file.flush()
            self.thread = threading.Thread(target=self._write, name="CSV writer", daemon=True)
            self.thread.start()
        except Exception:
            self.file.close()
            raise

    def accept(self, sample):
        # The first completed inference can belong to a frame from before Start.
        if sample.host_time < self.origin or self.error:
            return
        try:
            self.queue.put_nowait(sample)
        except queue.Full:
            self.error = "Recording queue overflow. Recording is incomplete."

    def _write(self):
        try:
            with self.file:
                while True:
                    sample = self.queue.get()
                    if sample is None:
                        break
                    self.writer.writerow(self._encode(sample, self.origin))
                    if self.summary is not None:
                        self.summary.update(sample)
                    self.count += 1
                    if self.count % 100 == 0:
                        self.file.flush()
        except Exception as exc:
            logging.getLogger(__name__).exception("Recording writer failed")
            self.error = str(exc)

    def stop(self):
        """Call after detaching the producer so the sentinel is the final item."""
        while self.thread.is_alive():
            try:
                self.queue.put(None, timeout=0.1)
                break
            except queue.Full:
                continue
        self.thread.join()
