from dataclasses import dataclass


@dataclass
class DisplayProcessor:
    baseline: float = 0
    scale: float = 1

    def process(self, value):
        return None if value is None else (value - self.baseline) * self.scale
