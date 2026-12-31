"""MediaPipe inference and a bounded preview of the measured frame."""

import logging
from pathlib import Path
from threading import Condition, Thread

import numpy as np

from .metrics import REQUIRED, FramingError, Observation, measure
from .model import verify


class Detector:
    def __init__(self, path: Path):
        if not path.is_file():
            raise ValueError("Model missing. Run python -m app.face.model and reopen this mode.")
        data = path.read_bytes()
        verify(data)
        try:
            import mediapipe as mp
        except ImportError as exc:
            raise ValueError("Install requirements.txt for face tracking, then restart.") from exc

        self.mp = mp
        vision = mp.tasks.vision
        # Asking for two lets us reject ambiguous scenes instead of silently
        # switching to a second participant. The UI never tries to identify people.
        options = vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_buffer=data),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=2,
            output_facial_transformation_matrixes=True,
        )
        self.model = vision.FaceLandmarker.create_from_options(options)
        self.last_ms = -1

    def detect(self, timestamp: float, rgb: np.ndarray) -> Observation:
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        self.last_ms = max(self.last_ms + 1, int(timestamp * 1000))
        result = self.model.detect_for_video(image, self.last_ms)
        if not result.face_landmarks:
            return Observation(timestamp, None, "No face detected", recoverable=True)
        if len(result.face_landmarks) != 1:
            return Observation(timestamp, None, "Keep only one face in view")
        if not result.facial_transformation_matrixes:
            return Observation(timestamp, None, "Head pose unavailable")
        points = np.array([(p.x, p.y) for p in result.face_landmarks[0]])
        if len(points) <= max(REQUIRED):
            return Observation(timestamp, None, "Incomplete face landmarks")
        selected = points[list(REQUIRED)]
        if np.any((selected < 0) | (selected > 1)):
            return Observation(timestamp, None, "Keep the whole face in view", recoverable=True)
        h, w = rgb.shape[:2]
        try:
            pixels = points * (w, h)
            face = measure(pixels, result.facial_transformation_matrixes[0])
        except FramingError as exc:
            return Observation(timestamp, None, str(exc), recoverable=True)
        except ValueError as exc:
            return Observation(timestamp, None, str(exc))
        markers = {i: (float(pixels[i, 0]), float(pixels[i, 1])) for i in REQUIRED}
        return Observation(timestamp, face, markers=markers)

    def close(self):
        self.model.close()


class FaceWorker:
    """One pending frame and one latest result. A slow detector cannot fill RAM."""

    def __init__(self, path: Path, factory=Detector):
        self._condition = Condition()
        self._pending = None
        self._stopping = False
        self._latest = None
        self._image = None
        self.error = ""
        self._thread = Thread(
            target=self._run, args=(factory, path), name="Face tracking", daemon=True
        )
        self._thread.start()

    def submit(self, timestamp, rgb):
        with self._condition:
            if not self._stopping and not self.error:
                self._pending = (timestamp, rgb)
                self._condition.notify()

    def result(self) -> Observation | None:
        with self._condition:
            return self._latest

    def image_for(self, observation: Observation):
        """Skip a mismatched frame if inference finished again between UI reads."""
        with self._condition:
            return self._image if observation is self._latest else None

    def stop(self):
        with self._condition:
            self._stopping = True
            self._pending = self._latest = self._image = None
            self._condition.notify()
        self._thread.join(timeout=2)

    def _run(self, factory, path):
        detector = None
        try:
            detector = factory(path)
            while True:
                with self._condition:
                    self._condition.wait_for(lambda: self._stopping or self._pending is not None)
                    if self._stopping:
                        break
                    job, self._pending = self._pending, None
                result = detector.detect(*job)
                with self._condition:
                    if not self._stopping:
                        self._latest = result
                        self._image = job[1] if result.markers else None
                del job
        except Exception as exc:
            logging.getLogger(__name__).exception("Face tracking failed")
            with self._condition:
                self._pending = self._latest = self._image = None
                self.error = (
                    str(exc) if isinstance(exc, ValueError) else "Face tracking failed (see log)"
                )
        finally:
            if detector is not None:
                detector.close()
