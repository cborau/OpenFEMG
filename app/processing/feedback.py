"""Display feedback computed from full-resolution samples, independent of Qt."""

import math
import time

# A stale sensor or camera result must never look like a held contraction.
MAX_AGE = 0.5


class PeakHold:
    def __init__(self):
        self.reset()

    def reset(self, since=None):
        self.since = time.perf_counter() if since is None else since
        self.value = None

    def update(self, timestamps, values):
        for timestamp, value in zip(timestamps, values):
            if timestamp > self.since and math.isfinite(value):
                self.value = value if self.value is None else max(self.value, value)
        return self.value


def recent_average(values, count, timestamps=None):
    """Average a contiguous tail of up to N samples, stopping at a link gap."""
    if not values or not math.isfinite(values[-1]):
        return None
    if timestamps is not None:
        for i in range(1, min(count, len(timestamps))):
            if timestamps[-i] - timestamps[-i - 1] > MAX_AGE:
                count = i
                break
    recent = [v for v in values[-count:] if math.isfinite(v)]
    return sum(recent) / len(recent) if recent else None
