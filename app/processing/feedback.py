"""Display feedback computed from full-resolution samples, independent of Qt."""
import math
import time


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


def recent_average(values, count):
    """Average the latest N samples; a missing latest channel stays unavailable."""
    if not values or not math.isfinite(values[-1]):
        return None
    recent = [v for v in values[-count:] if math.isfinite(v)]
    return sum(recent) / len(recent) if recent else None
