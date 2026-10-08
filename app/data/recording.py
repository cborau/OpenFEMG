import csv
import queue
import threading
import time

class Recorder:
    def __init__(self, path):
        self.origin = time.perf_counter()
        self.queue = queue.Queue(maxsize=100000)
        self.count = 0
        self.error = None
        self.file = open(path, "w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.file)
        self.writer.writerow(["elapsed_seconds", "host_monotonic_seconds", "device_seconds", "channel_1", "channel_2"])
        self.thread = threading.Thread(target=self._write, daemon=True)
        self.thread.start()
    def accept(self, sample):
        try:
            self.queue.put_nowait(sample)
        except queue.Full:
            self.error = "Recording queue overflow; recording is incomplete"
    def _write(self):
        try:
            while True:
                sample = self.queue.get()
                if sample is None:
                    break
                self.writer.writerow([sample.host_time-self.origin, sample.host_time, sample.device_time,
                                      sample.channel_1, sample.channel_2])
                self.count += 1
                if self.count % 100 == 0:
                    self.file.flush()
        except Exception as exc:
            self.error = str(exc)
        finally:
            self.file.close()
    def stop(self):
        while self.thread.is_alive():
            try:
                self.queue.put(None, timeout=.1)
                break
            except queue.Full:
                continue
        self.thread.join()
