"""Geometry in the subject's frame, independent of Qt, inference and storage.

Coordinates are in hundredths of the outer eye-corner distance. A
horizontal reflection would swap sides, so only pass unmirrored camera images.
"""

from dataclasses import dataclass
from math import hypot, isfinite
from statistics import median

import numpy as np


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    rest_label: str
    description: str
    unit: str = "% eye span"


METRICS = (
    Metric(
        "brow", "Brow lift", "Brow height", "Mean height of three brow points above the eye line."
    ),
    Metric(
        "closure",
        "Lid narrowing",
        "Lid gap",
        "Mean of three upper-to-lower lid gaps per eye.",
        "% rest",
    ),
    Metric(
        "nose",
        "Nasal widening",
        "Nasal half-width",
        "Outward distance from the nasal base to each wing. Exploratory.",
    ),
    Metric(
        "smile",
        "Corner lift",
        "Corner height",
        "Height of each lip corner relative to the eye line. Below the line is negative.",
    ),
    Metric(
        "spread",
        "Corner spread",
        "Corner offset",
        "Outward distance of each lip corner from the midpoint of the eye line.",
    ),
)
SIDE_NAMES = ("left", "right")


@dataclass(frozen=True)
class Pair:
    left: float
    right: float

    @property
    def difference(self) -> float:
        """Signed gap in the original units. Still defined at rest."""
        return self.left - self.right

    def values(self):
        return self.left, self.right


Geometry = dict[str, Pair]
Markers = dict[int, tuple[float, float]]


@dataclass(frozen=True)
class Face:
    measurements: Geometry
    # Camera-facing components of the head's forward vector, for quality checks.
    yaw: float
    pitch: float


@dataclass(frozen=True)
class Observation:
    host_time: float
    face: Face | None
    reason: str = ""
    # Pixel coordinates for the live preview only. Never copied into a Reading.
    markers: Markers | None = None
    recoverable: bool = False


@dataclass(frozen=True)
class Reading:
    host_time: float
    movement: Geometry | None
    reason: str = ""
    # Only a framing or pose issue can clear without explicit resumption.
    recoverable: bool = False


class FramingError(ValueError):
    """The frame is unusable, but may be valid again when the subject moves back."""


# Left, right from the subject's perspective. Brow, lid pairs, ala and lip corner.
SIDES = (
    ((334, 296, 336), ((386, 374), (385, 380), (387, 373)), 327, 291),
    ((105, 66, 107), ((159, 145), (158, 153), (160, 144)), 98, 61),
)
REQUIRED = {33, 263, 2}
for brows, lids, nose, mouth in SIDES:
    REQUIRED.update((*brows, nose, mouth))
    for upper, lower in lids:
        REQUIRED.update((upper, lower))


def measure(points: np.ndarray, rotation: np.ndarray) -> Face:
    """Convert pixel coordinates and a MediaPipe pose matrix into paired measures.

    Raise ValueError on an unusable observation. Subtracting the eye midpoint,
    rotating onto the canthal line and scaling by its length removes translation,
    in-plane roll and uniform resizing. It cannot undo perspective or occlusion.
    """
    if points.ndim != 2 or points.shape[1] != 2 or len(points) <= max(REQUIRED):
        raise ValueError("Incomplete face landmarks")
    if not np.isfinite(points[list(REQUIRED)]).all():
        raise ValueError("Invalid landmarks")
    if rotation.shape != (4, 4) or not np.isfinite(rotation).all():
        raise ValueError("Head pose unavailable")
    yaw, pitch = float(rotation[0, 2]), float(rotation[1, 2])
    if hypot(yaw, pitch) > 0.26 or rotation[2, 2] < 0.95:
        raise FramingError("Look straight at the camera")
    axis = points[263] - points[33]
    span = float(np.linalg.norm(axis))
    if span < 60 or axis[0] <= 0:
        raise FramingError("Move closer and keep both eyes in frame")
    horizontal = axis / span
    vertical = np.array([-horizontal[1], horizontal[0]])
    centered = (points - (points[33] + points[263]) / 2) * (100 / span)
    x, y = centered @ horizontal, centered @ vertical

    sides = []
    for sign, (brows, lids, ala, corner) in zip((1, -1), SIDES):
        sides.append(
            (
                -float(np.mean(y[list(brows)])),
                max(0.0, float(np.mean([y[b] - y[a] for a, b in lids]))),
                sign * float(x[ala] - x[2]),
                -float(y[corner]),
                sign * float(x[corner]),
            )
        )
    geometry = {metric.key: Pair(a, b) for metric, a, b in zip(METRICS, *sides, strict=True)}
    return Face(geometry, yaw, pitch)


def neutral(faces: list[Face]) -> Face:
    """The median limits the influence of a brief blink or a single bad fit."""

    def center(key, side):
        return median(getattr(face.measurements[key], side) for face in faces)

    measurements = {m.key: Pair(*(center(m.key, side) for side in SIDE_NAMES)) for m in METRICS}
    if min(measurements["closure"].values()) < 1:
        raise ValueError("Keep eyes comfortably open during calibration")
    for metric in METRICS:
        for side in SIDE_NAMES:
            mid = getattr(measurements[metric.key], side)
            deviations = [abs(getattr(f.measurements[metric.key], side) - mid) for f in faces]
            if median(deviations) > 1:
                raise ValueError("Movement during calibration. Hold still and retry")
    return Face(measurements, median(f.yaw for f in faces), median(f.pitch for f in faces))


def compare(observation: Observation, reference: Face) -> Reading:
    """Positive movement means lift, narrowing or outward motion respectively."""
    face = observation.face
    if face is None:
        return Reading(observation.host_time, None, observation.reason, observation.recoverable)
    if hypot(face.yaw - reference.yaw, face.pitch - reference.pitch) > 0.12:
        return Reading(
            observation.host_time, None, "Return to the calibrated head position", recoverable=True
        )
    output = {}
    for key, base in reference.measurements.items():
        values = [
            100 * (1 - value / rest) if key == "closure" else value - rest
            for value, rest in zip(face.measurements[key].values(), base.values(), strict=True)
        ]
        if not all(map(isfinite, values)):
            return Reading(observation.host_time, None, "Invalid movement")
        output[key] = Pair(*values)
    return Reading(observation.host_time, output)


def update_peaks(peaks: Geometry, reading: Reading) -> None:
    """Keep the highest signed value per side, even for an all-negative trace."""
    for key, pair in (reading.movement or {}).items():
        old = peaks.get(key, pair)
        peaks[key] = Pair(max(old.left, pair.left), max(old.right, pair.right))
