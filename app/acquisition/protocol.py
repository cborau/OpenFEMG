"""Transport-independent decoders. Device timestamps are seconds, when enabled."""
import logging
import time
from app.data.models import Sample

class LineDecoder:
    def __init__(self, mode="single"):
        self.mode = mode
        self.buffer = bytearray()

    def feed(self, data):
        self.buffer.extend(data)
        samples = []
        while b"\n" in self.buffer:
            line, _, self.buffer = self.buffer.partition(b"\n")
            if not line.strip():
                continue
            try:
                fields = line.decode("utf-8").strip().split(",")
                if self.mode == "single" and len(fields) == 1:
                    samples.append(Sample(time.perf_counter(), float(int(fields[0]))))
                elif self.mode == "dual" and len(fields) == 2:
                    samples.append(Sample(time.perf_counter(), *map(float, fields)))
                elif self.mode == "timestamped" and len(fields) == 3:
                    t, a, b = map(float, fields)
                    samples.append(Sample(time.perf_counter(), a, b, t))
                else:
                    raise ValueError("Unexpected field count")
            except (ValueError, UnicodeError):
                logging.getLogger(__name__).warning("Rejected EMG line: %r", line[:120])
        if len(self.buffer) > 8192:
            self.buffer.clear()
            logging.getLogger(__name__).warning("Discarded oversized incomplete line")
        return samples
