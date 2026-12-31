"""Clock and signal handling common to every game. No Qt or hardware imports."""

from dataclasses import dataclass
from math import exp
from typing import Protocol


class Game(Protocol):
    @property
    def score(self) -> int: ...

    @property
    def finished(self) -> bool: ...

    def step(self, dt: float, level: float) -> None:
        """Advance by dt seconds of active play using a level in [0,1]."""
        ...


@dataclass
class Round:
    game: Game
    running: bool = False
    level: float = 0.0
    elapsed: float = 0.0
    started: bool = False
    _last: float | None = None
    _recover_by: float | None = None

    @property
    def waiting(self):
        return self._recover_by is not None

    def start(self):
        if not self.game.finished:
            self.started = True
            self.running = True
            self._last = None
            self._recover_by = None

    def pause(self):
        self.running = False
        self._last = None
        self._recover_by = None

    def tick(self, now: float, level: float | None, *, recover_by: float | None = None):
        """Freeze on signal loss or a blocked UI instead of simulating lost time."""
        if self.waiting:
            # A brief missed face fit can recover, but never extend its deadline.
            if now > self._recover_by or (level is None and recover_by is None):
                self.pause()
                return
            if level is None:
                return
            self.start()
        if not self.running:
            return
        if level is None:
            self.pause()
            if recover_by is not None and now < recover_by:
                self._recover_by = recover_by
            return
        if self._last is None:
            self._last = now
            self.level = level
            return
        dt = now - self._last
        self._last = now
        if dt <= 0:
            return
        if dt > 0.5:
            self.pause()
            return
        # A time-based low-pass filter gives the same feel at different frame rates.
        self.level += (level - self.level) * (1 - exp(-dt / 0.12))
        self.game.step(dt, self.level)
        self.elapsed += dt
        if self.game.finished:
            self.pause()
