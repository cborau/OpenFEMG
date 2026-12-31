"""CSV formats and bounded previews for EMG and face-only sessions."""

import csv
from dataclasses import dataclass, field
from pathlib import Path

from app.face.metrics import METRICS, Geometry, Reading, update_peaks
from app.processing.feedback import MAX_AGE

EMG_HEADER = (
    "elapsed_seconds",
    "host_monotonic_seconds",
    "device_seconds",
    "channel_1",
    "channel_2",
)
FACE_HEADER = (
    "elapsed_seconds",
    "host_monotonic_seconds",
    "valid",
    "reason",
    *(
        f"{metric.key}_{side}"
        for metric in METRICS
        for side in ("left", "right", "left_minus_right")
    ),
)


def emg_row(sample, origin):
    return (
        sample.host_time - origin,
        sample.host_time,
        sample.device_time,
        sample.channel_1,
        sample.channel_2,
    )


def face_row(reading: Reading, origin: float):
    values = []
    for metric in METRICS:
        if reading.movement:
            pair = reading.movement[metric.key]
            values.extend((pair.left, pair.right, pair.difference))
        else:
            values.extend((None, None, None))
    return (
        reading.host_time - origin,
        reading.host_time,
        int(bool(reading.movement)),
        reading.reason,
        *values,
    )


@dataclass
class FaceSummary:
    """Running totals over valid observations only. Never retain a landmark mesh."""

    valid: int = 0
    totals: dict = field(default_factory=dict)
    maxima: Geometry = field(default_factory=dict)
    max_gap: dict[str, float] = field(default_factory=dict)

    def update(self, reading: Reading):
        if not reading.movement:
            return
        self.valid += 1
        update_peaks(self.maxima, reading)
        for key, pair in reading.movement.items():
            self.max_gap[key] = max(self.max_gap.get(key, 0), abs(pair.difference))
            previous = self.totals.get(key, (0, 0, 0))
            self.totals[key] = tuple(
                a + b
                for a, b in zip(
                    previous, (pair.left, pair.right, abs(pair.difference)), strict=True
                )
            )

    def result(self):
        return {
            "valid": self.valid,
            "maxima": {
                key: {"left": pair.left, "right": pair.right, "absolute_gap": self.max_gap[key]}
                for key, pair in self.maxima.items()
            },
            "means": {
                key: dict(
                    zip(
                        ("left", "right", "absolute_gap"),
                        (v / self.valid for v in totals),
                        strict=True,
                    )
                )
                for key, totals in self.totals.items()
            },
        }


def preview(path: Path, metric: str | None = None, limit=10000):
    """Two passes bound memory. Never draw across invalid face frames or long gaps."""
    columns = (
        ("channel_1", "channel_2") if metric is None else (f"{metric}_left", f"{metric}_right")
    )
    with path.open(newline="", encoding="utf-8") as file:
        count = max(0, sum(1 for _ in file) - 1)
        file.seek(0)
        stride = max(1, (count + limit - 1) // limit)
        times, left, right = [], [], []
        previous = None
        gap = False
        for i, row in enumerate(csv.DictReader(file)):
            t = float(row["elapsed_seconds"])
            if metric is not None and (
                row["valid"] != "1" or (previous is not None and t - previous > MAX_AGE)
            ):
                gap = True
            previous = t
            if i % stride:
                continue
            times.append(t)
            for column, values in zip(columns, (left, right)):
                values.append(float(row[column]) if row[column] and not gap else float("nan"))
            gap = False
    return times, left, right
