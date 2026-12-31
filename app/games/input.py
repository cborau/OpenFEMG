"""Adapt either feedback source to a single adjustable, unitless game control."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite

from app.face.metrics import METRICS, Pair, Reading
from app.processing.feedback import MAX_AGE


@dataclass(frozen=True)
class Level:
    value: float
    timestamp: float


@dataclass(frozen=True)
class Control:
    label: str
    unit: str
    rest: float
    reach: float
    read: Callable[[], Level | None]
    cue: str = "Move the white mark with your chosen input."
    metric: str | None = None
    side: str | None = None
    allow_recovery: Callable[[], bool] = lambda: False

    def sample(self, now: float) -> Level | None:
        sample = self.read()
        if (
            sample is None
            or not isfinite(sample.value)
            or not 0 <= now - sample.timestamp <= MAX_AGE
        ):
            return None
        return sample

    def current(self, now: float) -> float | None:
        sample = self.sample(now)
        return sample.value if sample else None


def normalize(value: float, rest: float, reach: float) -> float:
    """Clamp at a comfortable target. A larger movement provides no extra lift."""
    if not all(map(isfinite, (value, rest, reach))) or reach <= rest:
        raise ValueError("Choose a comfortable level above rest")
    return max(0.0, min(1.0, (value - rest) / (reach - rest)))


def _mean(pair: Pair):
    return (pair.left + pair.right) / 2


def face_controls(latest: Callable[[], Reading | None]) -> list[Control]:
    # The games require sight. Never make closing the eyes a game control.
    targets = {
        "brow": (5.0, "Gently lift your eyebrows."),
        "smile": (5.0, "Gently lift the corners of your mouth."),
        "spread": (4.0, "Move the corners of your mouth outward."),
        "nose": (2.0, "Gently widen your nostrils."),
    }
    controls = []

    def allow_recovery():
        reading = latest()
        return bool(reading and reading.recoverable)

    for metric in METRICS:
        if metric.key not in targets:
            continue
        reach, cue = targets[metric.key]
        for label, select in (
            ("average", _mean),
            ("left", lambda p: p.left),
            ("right", lambda p: p.right),
        ):

            def read(key=metric.key, select=select):
                reading = latest()
                if reading is None or reading.movement is None:
                    return None
                return Level(select(reading.movement[key]), reading.host_time)

            controls.append(
                Control(
                    f"{metric.label} · {label}",
                    metric.unit,
                    0,
                    reach,
                    read,
                    cue=cue,
                    metric=metric.key,
                    side=None if label == "average" else label,
                    allow_recovery=allow_recovery,
                )
            )
    return controls


def emg_controls(
    latest: Callable[[int], Level | None], limits: list[tuple[float, float]]
) -> list[Control]:
    """The live panel already applies its channel assignment, scale and smoothing."""
    controls = []
    for side, (lower, upper) in enumerate(limits):
        controls.append(
            Control(
                ("Left EMG", "Right EMG")[side],
                "display units",
                lower,
                lower + (upper - lower) * 0.5,
                lambda i=side: latest(i),
                "Use the muscle assigned to this channel, then relax.",
            )
        )
    return controls
