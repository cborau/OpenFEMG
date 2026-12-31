"""Grow a garden with controlled movement and a return to rest."""

from dataclasses import dataclass


@dataclass
class Garden:
    low = 0.35
    high = 0.70
    rest = 0.15
    hold_seconds = 1.0
    rest_seconds = 0.8
    flowers = 4
    score: int = 0
    progress: float = 0
    releasing: bool = False

    @property
    def finished(self):
        return self.score == self.flowers

    def step(self, dt, level):
        if self.finished:
            return
        in_band = level <= self.rest if self.releasing else self.low <= level <= self.high
        duration = self.rest_seconds if self.releasing else self.hold_seconds
        # Give partial credit across small fluctuations around the target.
        self.progress = max(0, self.progress + (dt if in_band else -dt * 0.5) / duration)
        if self.progress >= 1:
            self.progress = 0
            if self.releasing:
                self.score += 1
            self.releasing = not self.releasing
