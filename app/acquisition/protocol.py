"""Newline-delimited BLE payloads. Device timestamps are seconds, when supplied."""

import logging
import math
import time

from app.data.models import Sample

MAX_BYTES = 8192


class LineDecoder:
    def __init__(self, mode="single"):
        if mode not in ("single", "dual", "timestamped"):
            raise ValueError(f"Unknown message format {mode}")
        self.mode = mode
        self.buffer = bytearray()
        self.discarding = False

    def feed(self, data):
        """One notification can contain an incomplete line or several samples."""
        samples = []
        self.buffer.extend(data)
        while b"\n" in self.buffer:
            line, _, self.buffer = self.buffer.partition(b"\n")
            if self.discarding or len(line) > MAX_BYTES or not line.strip():
                self.discarding = False
                continue
            try:
                fields = line.decode("ascii").strip().split(",")
                if self.mode == "single":
                    (value,) = fields
                    sample = Sample(time.perf_counter(), float(int(value)))
                elif self.mode == "dual":
                    a, b = map(float, fields)
                    sample = Sample(time.perf_counter(), a, b)
                else:
                    t, a, b = map(float, fields)
                    sample = Sample(time.perf_counter(), a, b, t)
                if any(
                    v is not None and not math.isfinite(v)
                    for v in (sample.channel_1, sample.channel_2, sample.device_time)
                ):
                    raise ValueError("Non-finite reading")
                samples.append(sample)
            except (ValueError, OverflowError):
                # Serial payloads may contain personal data. Do not copy them into logs.
                logging.getLogger(__name__).warning("Rejected malformed %s message", self.mode)
        if len(self.buffer) > MAX_BYTES:
            self.buffer.clear()
            self.discarding = True
            logging.getLogger(__name__).warning("Discarded oversized incomplete line")
        return samples
