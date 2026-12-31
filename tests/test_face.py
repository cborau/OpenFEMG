"""Known synthetic landmarks. No camera, model or personal recordings required."""

import math
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from app.face.detector import Detector, FaceWorker
from app.face.metrics import (
    METRICS,
    REQUIRED,
    SIDES,
    Face,
    Observation,
    Pair,
    compare,
    measure,
    neutral,
)
from app.face.model import install, verify
from app.face.tracking import Tracker


def landmarks():
    points = np.full((478, 2), 150.0)
    points[33], points[263] = (100, 100), (200, 100)
    for sign, (brows, lids, ala, corner) in zip((1, -1), SIDES):
        for index in brows:
            points[index] = (150 + sign * 35, 80)
        for upper, lower in lids:
            points[upper] = (150 + sign * 35, 95)
            points[lower] = (150 + sign * 35, 105)
        points[ala] = (150 + sign * 18, 140)
        points[corner] = (150 + sign * 30, 175)
    return points


def rest():
    return measure(landmarks(), np.eye(4))


class GeometryTests(unittest.TestCase):
    def test_anatomical_sides_independent_of_camera_mirror(self):
        points = landmarks()
        # In a raw frontal frame the subject's left lies to the viewer's right.
        points[[334, 296, 336], 1] -= 6
        points[[159, 158, 160], 1] += 5
        points[327, 0] += 2
        points[61, 1] -= 8
        points[291, 0] += 3
        observed = measure(points, np.eye(4))
        metrics = compare(Observation(1, observed), rest()).movement
        self.assertEqual(metrics["brow"], Pair(6, 0))
        self.assertEqual(metrics["closure"], Pair(0, 50))
        self.assertEqual(metrics["nose"], Pair(2, 0))
        self.assertEqual(metrics["smile"].difference, -8)
        self.assertEqual(metrics["spread"].difference, 3)

    def test_scale_roll_translation_and_signed_change(self):
        points = landmarks()
        angle = 0.2
        c, s = math.cos(angle), math.sin(angle)
        transformed = (points @ np.array([[c, -s], [s, c]])) * 1.6 + (83, 110)
        moved = compare(Observation(1, measure(transformed, np.eye(4))), rest()).movement
        for metric in METRICS:
            for v in moved[metric.key].values():
                self.assertAlmostEqual(v, 0)
        points[[386, 385, 387], 1] -= 1
        self.assertAlmostEqual(
            compare(Observation(2, measure(points, np.eye(4))), rest()).movement["closure"].left,
            -10,
        )

    def test_quality_gates(self):
        points = landmarks()
        rotation = np.eye(4)
        rotation[0, 2] = 0.4
        with self.assertRaises(ValueError):
            measure(points, rotation)
        for invalid in (points[:30], points * 0.4, np.full_like(points, np.nan)):
            with self.assertRaises(ValueError):
                measure(invalid, np.eye(4))
        self.assertIsNone(compare(Observation(1, replace(rest(), pitch=0.16)), rest()).movement)
        self.assertIsNone(compare(Observation(1, None, "No face"), rest()).movement)

    def test_calibration_rejects_closed_eyes_and_unsteady_reference(self):
        base = rest()
        closed = Face({**base.measurements, "closure": Pair(0.1, 10)}, 0, 0)
        with self.assertRaises(ValueError):
            neutral([closed] * 15)
        with self.assertRaises(ValueError):
            neutral([closed, base] * 10)
        self.assertEqual(neutral([closed, base, base]), base)

    def test_calibration_restarts_after_invalid_frame_and_expires(self):
        tracker = Tracker()
        tracker.calibrate()
        for i in range(10):
            tracker.accept(Observation(i / 10, rest()), i / 10)
        tracker.accept(Observation(1, None, "No face"), 1)
        for i in range(11, 26):
            tracker.accept(Observation(i / 10, rest()), i / 10)
        self.assertIsNone(tracker.reference)
        tracker.accept(Observation(2.6, rest()), 2.6)
        self.assertEqual(tracker.reference, rest())
        self.assertIsNone(tracker.accept(Observation(2.6, rest()), 2.7))
        self.assertIsNotNone(tracker.accept(Observation(2.7, rest()), 2.8).movement)
        tracker.expire(3.21)
        self.assertIsNone(tracker.reading)
        self.assertIsNone(tracker.accept(Observation(2.8, rest()), 4).movement)
        tracker.calibrate()
        with self.assertRaises(ValueError):
            tracker.metadata()


class WorkerTests(unittest.TestCase):
    def test_detector_returns_only_measurement_points_and_rejects_ambiguous_faces(self):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        points = [SimpleNamespace(x=x / 320, y=y / 240) for x, y in landmarks()]
        result = SimpleNamespace(
            face_landmarks=[points], facial_transformation_matrixes=[np.eye(4)]
        )
        detector = Detector.__new__(Detector)
        detector.mp = SimpleNamespace(
            Image=lambda **kwargs: None, ImageFormat=SimpleNamespace(SRGB=1)
        )
        detector.model = SimpleNamespace(detect_for_video=lambda image, t: result)
        detector.last_ms = -1
        accepted = detector.detect(1, frame)
        self.assertEqual(set(accepted.markers), REQUIRED)
        self.assertEqual(accepted.markers[263], (200.0, 100.0))
        self.assertEqual(accepted.face, rest())
        self.assertFalse(hasattr(compare(accepted, rest()), "markers"))
        for faces, recoverable in (([], True), ([points, points], False), ([points[:20]], False)):
            result.face_landmarks = faces
            missing = detector.detect(2, frame)
            self.assertIsNone(missing.markers)
            self.assertIsNone(missing.face)
            self.assertEqual(compare(missing, rest()).recoverable, recoverable)

    def test_preview_frame_matches_only_the_latest_observation(self):
        class Fake:
            def __init__(self, path):
                pass

            def detect(self, t, rgb):
                return Observation(t, rest(), markers={1: (20.0, 30.0)})

            def close(self):
                pass

        worker = FaceWorker(Path("unused"), Fake)
        first = None
        try:
            for stamp in (1, 2):
                frame = object()
                worker.submit(stamp, frame)
                end = time.monotonic() + 2
                while time.monotonic() < end:
                    current = worker.result()
                    if current and current.host_time == stamp:
                        break
                    time.sleep(0.005)
                self.assertIs(worker.image_for(current), frame)
                if first:
                    self.assertIsNone(worker.image_for(first))
                first = current
        finally:
            worker.stop()
        self.assertIsNone(worker.image_for(first))

    def test_model_digest_and_no_download_on_existing_file(self):
        with self.assertRaises(ValueError):
            verify(b"wrong file")
        with patch("app.face.model.urlopen") as network:
            with self.assertRaises(ValueError):
                install(Path(__file__))
            network.assert_not_called()

    def test_drops_pending_frames_and_releases_model(self):
        entered, release, second, closed = (threading.Event() for _ in range(4))
        calls = []

        class Fake:
            def __init__(self, path):
                pass

            def detect(self, t, rgb):
                calls.append(t)
                if len(calls) == 1:
                    entered.set()
                    release.wait(2)
                else:
                    second.set()
                return Observation(t, None, "No face")

            def close(self):
                closed.set()

        worker = FaceWorker(Path("unused"), Fake)
        try:
            worker.submit(1, None)
            self.assertTrue(entered.wait(2))
            worker.submit(2, None)
            worker.submit(3, None)
            release.set()
            self.assertTrue(second.wait(2))
        finally:
            release.set()
            worker.stop()
        self.assertTrue(closed.is_set())
        self.assertEqual(calls, [1, 3])
        self.assertIsNone(worker.result())

    def test_model_missing_does_not_require_mediapipe(self):
        with self.assertLogs("app.face.detector", level="ERROR"):
            worker = FaceWorker(Path("missing.task"))
            end = time.monotonic() + 2
            while not worker.error and time.monotonic() < end:
                time.sleep(0.005)
            worker.stop()
        self.assertIn("python -m app.face.model", worker.error)
