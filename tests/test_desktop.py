"""Offscreen interaction checks with a synthetic camera and mocked BLE."""

import csv
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from app.acquisition.ble_emg import CHAR_UUID
from app.data.database import Database
from app.data.models import Sample
from app.data.repositories import Repository
from app.face.metrics import METRICS, REQUIRED, Face, Observation, Pair, Reading
from app.games.input import Level, emg_controls, face_controls
from app.games.registry import GameSpec
from app.main import parse_args
from app.ui.game_dialog import GameDialog
from app.ui.main_window import MainWindow
from app.ui.session_dialog import SessionDialog
from app.widgets.face_overlay import project
from examples.lantern import Lantern, draw_lantern


class FakeWorker:
    def __init__(self, path):
        self.error = ""
        self.observation = None
        self.rgb = None
        self.brows = Pair(6, 5)
        self.reject = ""
        self.markers = None

    def submit(self, t, rgb):
        self.rgb = rgb
        values = {m.key: Pair(6, 5) for m in METRICS}
        values["brow"] = self.brows
        self.observation = (
            Observation(t, None, self.reject, recoverable=self.reject == "No face detected")
            if self.reject
            else Observation(t, Face(values, 0, 0), markers=self.markers)
        )

    def image_for(self, observation):
        return self.rgb if self.observation is observation else None

    def result(self):
        return self.observation

    def stop(self):
        self.observation = None


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = Repository(Database(self.root / "profiles"))
        self.uid = self.repo.save_user("Example")
        self.enterContext(patch("app.widgets.face_panel.FaceWorker", FakeWorker))
        self.enterContext(patch("app.camera.camera_manager.CameraManager.start", return_value=True))
        self.warning = self.enterContext(patch.object(QMessageBox, "warning"))
        self.w = MainWindow(self.repo, {"id": self.uid, "name": "Example"}, "face", True)
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.timer.stop()
        self.app.processEvents()

    def frame(self, stamp=None):
        array = np.zeros((200, 320, 3), dtype=np.uint8)
        array[:, 0] = 255
        self.w.camera.latest = (stamp or time.perf_counter(), array)
        self.w.refresh()
        self.assertIs(self.w.face.worker.rgb, array)

    def calibrated(self):
        self.w.face.capture_rest()
        start = time.perf_counter() - 2
        for i in range(18):
            t = start + 0.1 * i
            self.w.face.tracker.accept(
                Observation(t, Face({m.key: Pair(5, 5) for m in METRICS}, 0, 0)), t
            )
        self.frame()
        self.assertTrue(self.w.face.ready)

    def test_face_only_record_review_compare_export(self):
        w = self.w
        self.assertIsNone(w.acquisition.thread)
        self.assertTrue(w.sides[0].isHidden())
        self.assertFalse(w.record_button.isEnabled())
        self.calibrated()
        w.mirror.toggle()
        self.frame()
        self.assertEqual(w.face.tracker.reading.movement["brow"], Pair(1, 0))
        w.record_button.click()
        self.assertFalse(w.source.isEnabled())
        self.assertFalse(w.face.calibrate.isEnabled())
        self.assertFalse(w.camera_enabled.isEnabled())
        self.frame()
        w.refresh()
        w.stop_button.click()
        self.warning.assert_not_called()
        row = self.repo.sessions(self.uid)[0]
        self.assertEqual(row["samples"], 1)
        self.assertNotIn("channels", json.loads(row["metadata"]))
        self.assertEqual(row["state"], "saved")
        dialog = SessionDialog(self.repo, self.uid, w)
        dialog.show()
        dialog.list.setCurrentRow(0)
        dialog.related.setCurrentIndex(2)
        self.app.processEvents()
        self.assertFalse(dialog.grab().isNull())
        self.assertEqual(len(dialog.second.listDataItems()), 2)
        self.assertEqual(dialog.table.rowCount(), 1)
        self.assertEqual(dialog.table.item(0, 5).text(), "1.00")
        self.assertEqual(dialog.table.item(0, 6).text(), "1.00")
        self.assertEqual(dialog.table.item(0, 7).text(), "0.00")
        self.assertEqual(dialog.table.item(0, 8).text(), "1.00")
        del dialog.metadata[0]["summary"]["maxima"]
        dialog.review(0)
        self.assertEqual(dialog.table.item(0, 6).text(), "—")
        destination = self.root / "export.csv"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(destination), "")):
            dialog.export_button.click()
        with destination.open(newline="") as stream:
            sample = next(csv.DictReader(stream))
        self.assertEqual(float(sample["brow_left"]), 1)
        self.assertNotIn("channel_1", sample)
        dialog.close()
        w.camera_enabled.click()
        self.assertIsNone(w.face.tracker.reference)
        self.assertIsNone(w.face.worker)
        self.assertIsNone(w.camera.latest)

    def test_face_peaks_reset_independently_of_the_saved_session(self):
        self.calibrated()
        w = self.w
        worker = w.face.worker
        worker.brows = Pair(8, 9)
        self.frame()
        self.assertEqual(w.face.peaks["brow"], Pair(3, 4))
        w.start_recording()
        self.assertEqual(w.face.peaks, {})
        worker.brows = Pair(7, 6)
        self.frame()
        w.face.reset_button.click()
        w.refresh()
        self.assertFalse(w.face.peaks)
        worker.brows = Pair(4, 8)
        self.frame()
        worker.reject = "No face detected"
        self.frame()
        self.assertEqual([x.text() for x in w.face.cells[0]], ["—", "—", "—", "-1.0", "+3.0"])
        w.stop_recording()
        row = self.repo.sessions(self.uid)[0]
        saved = json.loads(row["metadata"])["summary"]
        self.assertEqual(saved["maxima"]["brow"], {"left": 2, "right": 3, "absolute_gap": 4})
        self.assertEqual(saved["valid"], 2)
        w.face.capture_rest()
        self.assertFalse(w.face.peaks)

    def test_markers_are_anatomical_synchronized_and_display_only(self):
        w = self.w
        points = {i: (160.0, 90.0) for i in REQUIRED}
        points[33], points[263] = (110.0, 80.0), (210.0, 80.0)
        w.face.worker.markers = points
        self.calibrated()
        self.assertIs(w.preview.markers, points)
        self.assertTrue(w.markers.isChecked())
        rect = QRectF(20, 40, 640, 400)
        for mirror, x in ((False, 440.0), (True, 240.0)):
            w.mirror.setChecked(mirror)
            w.refresh()
            display = project(points, 320, rect, mirror)
            self.assertEqual((display[263].x(), display[263].y()), (x, 200.0))
            for index, metric in enumerate(METRICS):
                w.face.metric_choice.setCurrentIndex(index)
                self.assertEqual(w.camera_widget.focus, (metric.key, None))
                self.assertFalse(w.camera_widget.grab().isNull())
                self.assertIn("≈", w.face.baseline.text())
        w.markers.click()
        w.refresh()
        self.assertIsNone(w.preview.markers)
        self.assertEqual(self.repo.setting("markers"), "false")
        self.assertEqual(w.face.tracker.reading.movement["brow"], Pair(1, 0))
        self.assertNotIn("markers", json.dumps(w._metadata()))
        w.markers.click()
        w.face.worker.reject = "No face detected"
        self.frame()
        self.assertIsNone(w.preview.markers)
        self.assertFalse(w.face.ready)
        w.camera_enabled.click()
        self.assertTrue(w.preview.image.isNull())

    def test_game_guides_calibration_level_setup_and_recovery(self):
        w = self.w
        w.camera_enabled.click()
        self.assertTrue(w.games.isEnabled())

        def verify(dialog):
            dialog.show()
            dialog.timer.stop()
            dialog.resize(1040, 630)
            self.app.processEvents()
            self.assertFalse(dialog.toggle.isEnabled())
            self.assertIn("Turn on Camera", dialog.feedback.text())
            dialog.camera.camera.click()
            self.frame()
            dialog.refresh()
            self.assertIn("Capture rest", dialog.feedback.text())
            self.assertIs(w.preview, dialog.camera.view.preview)
            dialog.camera.markers.click()
            self.assertFalse(w.markers.isChecked())
            dialog.camera.capture.click()
            self.assertTrue(w.face.tracker.calibrating)
            origin = time.perf_counter()

            def tick(delta):
                with patch("time.perf_counter", return_value=origin + delta):
                    self.frame(origin + delta)
                    dialog.refresh()

            for i in range(18):
                tick(0.1 * i)
            self.assertTrue(dialog.toggle.isEnabled())
            self.assertIn("Start game", dialog.feedback.text())
            dialog.signal.setCurrentIndex(1)
            self.assertEqual(dialog.camera.view.focus, ("brow", "left"))
            dialog.adjust.click()
            with patch("time.perf_counter", return_value=origin + 1.71):
                dialog.refresh()
                self.assertTrue(dialog.capture[0].isEnabled())
                dialog.capture[0].click()
                dialog.capture[1].click()
                self.assertFalse(dialog.toggle.isEnabled())
                self.assertIn("above", dialog.feedback.text())
            w.face.worker.brows = Pair(10, 5)
            tick(1.8)
            with patch("time.perf_counter", return_value=origin + 1.81):
                dialog.capture[1].click()
                self.assertEqual(dialog.meter.value(), 100)
                dialog.toggle.click()
            self.assertFalse(dialog.camera.capture.isEnabled())
            tick(1.9)
            elapsed = dialog.play.elapsed
            self.assertGreater(elapsed, 0)
            w.face.worker.reject = "No face detected"
            tick(2)
            self.assertTrue(dialog.play.waiting)
            self.assertIn("No face detected", dialog.feedback.text())
            w.face.worker.reject = ""
            tick(2.1)
            self.assertTrue(dialog.play.running)
            self.assertEqual(elapsed, dialog.play.elapsed)
            w.face.worker.reject = "Keep only one face in view"
            tick(2.2)
            self.assertFalse(dialog.play.waiting)
            self.assertFalse(dialog.play.running)
            w.face.worker.reject = ""
            tick(2.3)
            self.assertIn("Resume", dialog.feedback.text())
            self.assertFalse(dialog.play.running)
            self.assertFalse(dialog.grab().isNull())
            self.assertLess(dialog.camera.x(), dialog.stage.x())
            dialog.close()

        with patch.object(GameDialog, "exec", verify):
            w.open_games()

    def test_emg_game_can_use_camera_without_loading_the_face_model(self):
        w = self.w
        w.source.setCurrentIndex(0)
        w.sides[0].channel.setCurrentIndex(2)
        w.acquisition.emit(Sample(time.perf_counter(), 1, 2))
        w.refresh()

        def verify(dialog):
            self.assertIsNone(w.face.worker)
            self.assertIsNotNone(dialog.camera)
            self.assertTrue(dialog.camera.markers.isHidden())
            self.assertTrue(dialog.camera.capture.isHidden())
            self.assertEqual(dialog.control.label, "Right EMG")
            dialog.signal.setCurrentIndex(0)
            self.assertIn("disabled", dialog.feedback.text())
            self.assertFalse(dialog.toggle.isEnabled())
            dialog.close()

        with patch.object(GameDialog, "exec", verify):
            w.open_games()

    def test_profile_switch_forgets_calibration_and_notes(self):
        self.calibrated()
        self.w.notes.setText("Only for this profile")
        other = self.repo.save_user("Second")
        with patch("app.ui.main_window.UserDialog") as dialog:
            dialog.return_value.exec.return_value = True
            dialog.return_value.user = {"id": other, "name": "Second"}
            self.w.change_user()
        self.assertEqual(self.w.notes.text(), "")
        self.assertFalse(self.w.face.ready)
        self.assertIsNone(self.w.face.tracker.reference)

    def test_worker_failure_stops_recording_with_error(self):
        self.calibrated()
        self.w.start_recording()
        self.frame()
        self.w.face.worker.error = "Inference error"
        self.w.refresh()
        self.assertIsNone(self.w.recorder)
        self.assertEqual(self.repo.sessions(self.uid)[0]["state"], "error")
        self.warning.assert_called_once()

    def test_metadata_failure_does_not_claim_success_or_keep_writer_attached(self):
        self.calibrated()
        self.w.start_recording()
        self.frame()
        with (
            patch.object(self.repo, "finish", side_effect=sqlite3.OperationalError("Write failed")),
            self.assertLogs("app.ui.main_window", level="ERROR"),
        ):
            self.w.stop_recording()
        self.assertIsNone(self.w.recorder)
        self.assertIn("Incomplete", self.w.record_status.text())
        self.warning.assert_called_once()

    def test_modes_release_workers_and_simulator_records_emg_only(self):
        w = self.w
        w.source.setCurrentIndex(0)
        self.assertIsNone(w.face.worker)
        self.assertFalse(w.protocol.isEnabled())
        w.start_recording()
        w.acquisition.emit(Sample(time.perf_counter(), 1, 2))
        w.refresh()
        self.assertIsNotNone(w.sides[0].level)
        w.stop_recording()
        w.source.setCurrentIndex(2)
        w.acquisition.thread.join(2)
        w.refresh()
        self.assertIsNone(w.acquisition.thread)
        self.assertFalse(w.stopping_source)
        row = self.repo.sessions(self.uid)[0]
        self.assertIn("channels", json.loads(row["metadata"]))
        self.assertGreaterEqual(row["samples"], 1)
        path = self.repo.recording_path(row["id"], self.uid)
        with path.open(newline="") as stream:
            self.assertEqual(
                list(csv.DictReader(stream).fieldnames)[-2:], ["channel_1", "channel_2"]
            )

    def test_each_scene_works_with_both_adapters_and_freezes_on_loss(self):
        self.calibrated()
        for controls in (
            face_controls(lambda: self.w.face.tracker.reading),
            emg_controls(lambda side: Level(1, self.w.last_frame), [(0, 10)] * 2),
        ):
            dialog = GameDialog(controls, "Test", self.w)
            dialog.show()
            for index in range(dialog.games.count()):
                self.frame()
                dialog.games.setCurrentIndex(index)
                dialog.refresh()
                self.assertTrue(dialog.toggle.isEnabled())
                dialog.toggle.click()
                self.assertTrue(dialog.play.running)
                self.assertFalse(dialog.grab().isNull())
                with patch(
                    "app.ui.game_dialog.time.perf_counter", return_value=time.perf_counter() + 2
                ):
                    dialog.refresh()
                self.assertFalse(dialog.play.running)
                dialog.reset.click()
                self.assertEqual(dialog.play.game.score, 0)
            dialog.close()

    def test_smoke_never_contacts_devices(self):
        args = parse_args(["--smoke", "--source", "ble"])
        self.assertEqual(args.source, "simulator")
        self.assertTrue(args.no_camera)

    def test_both_game_dialogs_can_finish_and_score_with_face_and_emg(self):
        # Feed the middle of the visible target at 10 Hz. The different input
        # units must lead to the same level, completed scene and final score.
        now = 100.0
        desired = 0.0

        def face():
            return Reading(now, {"brow": Pair(5 * desired, 5 * desired)})

        def emg(index):
            return Level(40 + desired * 500, now)

        with patch("app.ui.game_dialog.time.perf_counter", side_effect=lambda: now):
            for controls in (face_controls(face), emg_controls(emg, [(40, 1040)] * 2)):
                dialog = GameDialog(controls, "Test", self.w)
                dialog.timer.stop()
                for index, expected in enumerate((6, 4)):
                    dialog.games.setCurrentIndex(index)
                    dialog.toggle.click()
                    self.assertTrue(dialog.play.running)
                    for _ in range(300):
                        if dialog.play.game.finished:
                            break
                        low, high = dialog.stage.spec.target(dialog.play.game)
                        desired = (low + high) / 2
                        now += 0.1
                        dialog.refresh()
                    self.assertTrue(dialog.play.game.finished)
                    self.assertEqual(dialog.play.game.score, expected)
                    self.assertFalse(dialog.toggle.isEnabled())
                    self.assertIn("Round complete", dialog.feedback.text())
                    dialog.reset.click()
                    self.assertEqual(dialog.play.game.score, 0)
                    self.assertTrue(dialog.toggle.isEnabled())
                dialog.close()

    def test_fragmented_ble_notifications_drive_both_games_and_pause_on_loss(self):
        connected = threading.Event()
        callbacks = []

        class Client:
            is_connected = True

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                self.is_connected = False

            async def start_notify(self, uuid, callback):
                callbacks.append((uuid, callback))
                connected.set()

        w = self.w
        w.camera_enabled.click()
        w.ble_name = "Bench"
        scanner = AsyncMock(return_value=[SimpleNamespace(name="Bench UART")])
        self.enterContext(patch("app.acquisition.ble_emg.BleakScanner.discover", scanner))
        self.enterContext(patch("app.acquisition.ble_emg.BleakClient", return_value=Client()))
        w.source.setCurrentIndex(1)
        self.assertTrue(connected.wait(2))
        uuid, receive = callbacks[0]
        self.assertEqual(uuid, CHAR_UUID)
        receive(None, b"24")
        receive(None, b"0\r\n260\n")
        w.refresh()
        self.assertEqual(w.sides[0].level.value, 250)
        self.assertIsNone(w.sides[1].level)
        self.assertTrue(w.record_button.isEnabled())
        w.sides[0].baseline.setValue(50)
        w.sides[0].scale.setValue(2)
        w.refresh()
        self.assertEqual(w.sides[0].level.value, 400)

        def verify_dialog(dialog):
            for index in range(dialog.games.count()):
                w.acquisition.status = "BLE: connected"
                receive(None, b"250\n")
                w.refresh()
                dialog.games.setCurrentIndex(index)
                dialog.refresh()
                self.assertEqual(dialog.control.current(time.perf_counter()), 400)
                dialog.toggle.click()
                self.assertTrue(dialog.play.running)
                w.acquisition.status = "BLE: disconnected · retrying"
                w.refresh()
                dialog.refresh()
                self.assertFalse(dialog.play.running)
                self.assertIsNone(w.sides[0].level)
                dialog.reset.click()

        with patch.object(GameDialog, "exec", verify_dialog):
            w.open_games()
        w.stop_source()
        w.acquisition.thread.join(2)
        w.refresh()
        self.assertIsNone(w.acquisition.thread)
        self.assertFalse(w.record_button.isEnabled())

    def test_contributor_example_uses_the_same_dialog(self):
        self.calibrated()
        spec = GameSpec("Lantern", "Follow the band.", Lantern, draw_lantern, Lantern.band)
        dialog = GameDialog(
            face_controls(lambda: self.w.face.tracker.reading), "Test", self.w, catalog=(spec,)
        )
        self.assertIsInstance(dialog.play.game, Lantern)
        self.assertFalse(dialog.grab().isNull())
        dialog.close()
