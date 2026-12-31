"""Rest calibration and freshness rules shared by feedback, recordings and games."""

from dataclasses import asdict

from app.processing.feedback import MAX_AGE

from .metrics import Face, Observation, Reading, compare, neutral

CALIBRATION_SECONDS = 1.5
MIN_SAMPLES = 12


class Tracker:
    """Accept each observation once. Losing the face interrupts a rest capture."""

    def __init__(self):
        self.reference: Face | None = None
        self.reading: Reading | None = None
        self._rest: list[tuple[float, Face]] = []
        self.calibrating = False
        self.calibration_error = ""
        self.last_time = float("-inf")
        self.status = "Waiting for a face"

    def calibrate(self):
        self.reference = None
        self.reading = None
        self._rest.clear()
        self.calibrating = True
        self.calibration_error = ""
        self.status = "Relax your face, eyes comfortably open"

    def expire(self, now: float):
        if now - self.last_time > MAX_AGE:
            self.reading = None
            self._rest.clear()
            self.status = "Waiting for a fresh camera frame"

    def accept(self, observation: Observation, now: float) -> Reading | None:
        """Return a new calibrated reading or an explicit missing-data row."""
        t = observation.host_time
        if t <= self.last_time:
            return None
        if t - self.last_time > MAX_AGE:
            self._rest.clear()
        self.last_time = t
        if now - t > MAX_AGE:
            observation = Observation(t, None, "Frame too old")
        if self.reference is not None:
            self.reading = compare(observation, self.reference)
            self.status = self.reading.reason or "Tracking"
            return self.reading
        if observation.face is None:
            self._rest.clear()
            self.status = observation.reason
        elif self.calibrating:
            self._rest.append((t, observation.face))
            duration = t - self._rest[0][0]
            progress = min(duration / CALIBRATION_SECONDS, len(self._rest) / MIN_SAMPLES)
            self.status = f"Hold still, eyes open · {progress:.0%}"
            if progress >= 1:
                self.calibrating = False
                try:
                    self.reference = neutral([face for _, face in self._rest])
                    self.status = "Calibrated"
                except ValueError as exc:
                    self.calibration_error = self.status = str(exc)
                self._rest.clear()
        else:
            self.status = (
                self.calibration_error or "Ready · capture rest with eyes comfortably open"
            )
        return None

    def metadata(self):
        if self.reference is None:
            raise ValueError("Calibrate before recording")
        return {
            "source": "Face tracking",
            "schema": "face-v1",
            "reference": asdict(self.reference),
            "units": "% outer canthal distance, except closure (% of resting aperture)",
            "sides": "subject",
            "time_basis": "host perf_counter at capture",
        }
