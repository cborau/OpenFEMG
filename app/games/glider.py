"""Guide a paper glider through a sequence of rings. No collision penalties."""

from dataclasses import dataclass
from math import exp


@dataclass
class Glider:
    targets = (0.35, 0.62, 0.24, 0.53, 0.72, 0.30)
    interval = 4.0
    tolerance = 0.17
    height: float = 0.08
    index: int = 0
    phase: float = 0
    score: int = 0
    last_hit: bool | None = None

    @property
    def finished(self):
        return self.index == len(self.targets)

    def band(self):
        if self.finished:
            return None
        center = self.targets[self.index]
        return max(0, center - self.tolerance), min(1, center + self.tolerance)

    def step(self, dt, level):
        if self.finished:
            return
        self.height += (level - self.height) * (1 - exp(-dt / 0.30))
        self.phase += dt / self.interval
        if self.phase >= 1:
            self.last_hit = abs(self.height - self.targets[self.index]) <= self.tolerance
            self.score += int(self.last_hit)
            self.phase -= 1
            self.index += 1
